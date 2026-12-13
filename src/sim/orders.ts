// Unit orders beyond move and attack-move (commands.ts): attack one entity, hold position, guard,
// patrol, attack the ground, and the queue of shift-orders (waypoints).
import {
  FP_ONE,
  FP_SHIFT,
  NO_ENTITY,
  NO_FIELD,
  NO_POINT,
  ORDER_ATTACK,
  ORDER_ATTACK_MOVE,
  ORDER_GROUND,
  ORDER_GUARD,
  ORDER_HOLD,
  ORDER_MOVE,
  ORDER_PATROL,
  WAYPOINT_ATTACK,
  WAYPOINT_ATTACK_MOVE,
  WAYPOINT_CAPTURE,
  WAYPOINT_LIMIT,
  WAYPOINT_MOVE,
} from './constants.ts';
import { launchJet, startRun } from './air.ts';
import { pointCentre, isInfantry } from './capture.ts';
import { acquireField, resolveGoalTile } from './flowfield.ts';
import { takeHarvesterCommand } from './harvesters.ts';
import { isqrt } from './intmath.ts';
import type { AttackCommand, HoldCommand, PointOrderCommand, WaypointCommand } from './types.ts';
import { seesUnitNow } from './vision.ts';
import { clearOrder, setOrder, setTarget, tileOf } from './world.ts';
import type { WorldState } from './world.ts';

/** A live unit of the player; structures never move, so unit commands ignore them. */
export function isCommandable(state: WorldState, i: number, player: number): boolean {
  return state.alive[i] === 1 && state.owner[i] === player && state.types.isStructure[state.typeIndex[i]] !== 1;
}

/**
 * A live ground unit of the player: the orders of this file are for ground units; aircraft keep
 * move, attack-move and stop (section 3.5), and an attack sends them as an attack-move.
 */
function isGroundUnit(state: WorldState, i: number, player: number): boolean {
  return isCommandable(state, i, player) && state.types.isAir[state.typeIndex[i]] !== 1;
}

/**
 * A move or attack-move for aircraft `i` (section 3.5): straight to (x, y), without a flow field.
 * A docked jet takes off; a returning jet with an empty clip ignores it. A bomber's attack-move is a
 * bomb run from (x, y) (air.ts startRun); its move ends any run.
 */
export function airOrder(state: WorldState, i: number, order: number, x: number, y: number, radius: number): void {
  if (!launchJet(state, i)) return;
  state.running[i] = 0;
  state.ignoredTarget[i] = NO_ENTITY;
  if (state.types.runSpacing[state.typeIndex[i]] > 0 && order === ORDER_ATTACK_MOVE) {
    setOrder(state, i, ORDER_MOVE, NO_FIELD, x, y, 0);
    startRun(state, i, x, y);
    setTarget(state, i, NO_ENTITY);
    return;
  }
  setOrder(state, i, order, NO_FIELD, x, y, radius);
  if (order === ORDER_MOVE) setTarget(state, i, NO_ENTITY);
}

/** Unit i's weapon can hit live entity j: i is armed, j is not i, and j's armour class is in its target mask. */
export function canAttack(state: WorldState, i: number, j: number): boolean {
  const { types, typeIndex } = state;
  const type = typeIndex[i];
  return i !== j && state.alive[j] === 1 && types.hasWeapon[type] === 1 && ((types.targets[type] >> types.armorClass[typeIndex[j]]) & 1) === 1;
}

/**
 * A group of n bodies of radius r packs into a disc whose radius is a little more than r
 * times the root of n; the root of 2 n r^2 leaves slack for the gaps. Never less than one tile.
 */
export function arrivalRadius(state: WorldState, i: number, groupSize: number): number {
  const radius = state.types.radius[state.typeIndex[i]];
  return Math.max(FP_ONE, isqrt(2 * groupSize * radius * radius));
}

function tileCenter(tileCoordinate: number): number {
  return (tileCoordinate << FP_SHIFT) + (FP_ONE >> 1);
}

/** Gives unit i an order of `kind` to (x, y): an impassable goal tile is replaced by the nearest passable one, aimed at its centre. */
function startPointOrder(state: WorldState, i: number, kind: number, x: number, y: number, radius: number): void {
  const width = state.map.width;
  const requested = tileOf(state, x, y);
  const goalTile = resolveGoalTile(state.ground, requested);
  const slot = acquireField(state.flow, goalTile);
  const goalX = goalTile === requested ? x : tileCenter(goalTile % width);
  const goalY = goalTile === requested ? y : tileCenter(Math.floor(goalTile / width));
  setOrder(state, i, kind, slot, goalX, goalY, radius);
}

/** Every new order without shift drops the unit's queue, its capture and the target it gave up. */
function resetForOrder(state: WorldState, i: number): void {
  state.wpCount[i] = 0;
  state.capturePoint[i] = NO_POINT;
  state.ignoredTarget[i] = NO_ENTITY;
}

// --- Attack one entity ------------------------------------------------------------------------

/** Unit i attacks live entity j: its order follows j and j is its target. */
function startAttack(state: WorldState, i: number, j: number): void {
  startPointOrder(state, i, ORDER_ATTACK, state.x[j], state.y[j], 0);
  state.attackTarget[i] = j;
  state.capturePoint[i] = NO_POINT;
  state.ignoredTarget[i] = NO_ENTITY;
  setTarget(state, i, j);
}

/** Ground units that can hit the target attack it; aircraft attack-move to where it stands (the order of a right click before). */
export function executeAttack(state: WorldState, command: AttackCommand): void {
  const j = command.target;
  let groupSize = 0;
  for (const i of command.units) if (isCommandable(state, i, command.player)) groupSize += 1;
  for (const i of command.units) {
    if (!isCommandable(state, i, command.player)) continue;
    if (state.types.isAir[state.typeIndex[i]] === 1) {
      if (state.alive[j] === 1) airOrder(state, i, ORDER_ATTACK_MOVE, state.x[j], state.y[j], arrivalRadius(state, i, groupSize));
      continue;
    }
    if (!canAttack(state, i, j)) continue;
    resetForOrder(state, i);
    startAttack(state, i, j);
  }
}

/**
 * Targeting step for a unit on an attack order: the order ends when the target died or, for a unit
 * target, the owner no longer sees it (milestone-1 section 3.8: moving units are never remembered;
 * a structure stays known while it stands). Else the target stays, and the order's goal follows it.
 */
export function updateAttack(state: WorldState, i: number): void {
  const j = state.attackTarget[i];
  const lost = state.alive[j] !== 1 || (state.types.isStructure[state.typeIndex[j]] !== 1 && !seesUnitNow(state, state.owner[i], j));
  if (lost) {
    clearOrder(state, i);
    setTarget(state, i, NO_ENTITY);
    return;
  }
  setTarget(state, i, j);
  if (tileOf(state, state.x[j], state.y[j]) !== tileOf(state, state.goalX[i], state.goalY[i])) startAttack(state, i, j);
}

// --- Hold, guard, patrol, attack ground --------------------------------------------------------

export function executeHold(state: WorldState, command: HoldCommand): void {
  for (const i of command.units) {
    if (!isGroundUnit(state, i, command.player)) continue;
    if (state.types.isHarvester[state.typeIndex[i]] === 1) takeHarvesterCommand(state, i);
    clearOrder(state, i);
    state.order[i] = ORDER_HOLD;
    resetForOrder(state, i);
    setTarget(state, i, NO_ENTITY);
  }
}

/** Guard, patrol and attack-ground: one flow field for the group, as for a move. Attack-ground takes armed units only. */
export function executePointOrder(state: WorldState, command: PointOrderCommand): void {
  const ground = command.type === 'attackGround';
  const eligible = (i: number): boolean =>
    isGroundUnit(state, i, command.player) && (!ground || state.types.hasWeapon[state.typeIndex[i]] === 1);
  let groupSize = 0;
  for (const i of command.units) if (eligible(i)) groupSize += 1;
  if (groupSize === 0) return;
  const kind = command.type === 'guard' ? ORDER_GUARD : command.type === 'patrol' ? ORDER_PATROL : ORDER_GROUND;
  const width = state.map.width;
  const requested = tileOf(state, command.x, command.y);
  const goalTile = resolveGoalTile(state.ground, requested);
  const slot = acquireField(state.flow, goalTile);
  const goalX = goalTile === requested ? command.x : tileCenter(goalTile % width);
  const goalY = goalTile === requested ? command.y : tileCenter(Math.floor(goalTile / width));
  for (const i of command.units) {
    if (!eligible(i)) continue;
    if (state.types.isHarvester[state.typeIndex[i]] === 1) takeHarvesterCommand(state, i);
    state.patrolX[i] = state.x[i];
    state.patrolY[i] = state.y[i];
    // Attack-ground fires at the exact point: it never arrives.
    setOrder(state, i, kind, slot, goalX, goalY, ground ? 0 : arrivalRadius(state, i, groupSize));
    resetForOrder(state, i);
    if (ground) setTarget(state, i, NO_ENTITY);
  }
}

/** A patrol at its goal turns back toward its other end. */
export function turnPatrol(state: WorldState, i: number): void {
  const x = state.patrolX[i];
  const y = state.patrolY[i];
  state.patrolX[i] = state.goalX[i];
  state.patrolY[i] = state.goalY[i];
  startPointOrder(state, i, ORDER_PATROL, x, y, state.arriveRadius[i]);
}

// --- Waypoints (shift) -------------------------------------------------------------------------

/**
 * Hold, guard, patrol and attack-ground never end, so a queued order replaces them; any other
 * order, or a capture under way, makes the unit append it.
 */
function isBusy(state: WorldState, i: number): boolean {
  const order = state.order[i];
  if (order === ORDER_HOLD || order === ORDER_GUARD || order === ORDER_PATROL || order === ORDER_GROUND) return false;
  return order !== 0 || state.capturePoint[i] !== NO_POINT || state.wpCount[i] > 0;
}

function canTake(state: WorldState, i: number, command: WaypointCommand): boolean {
  if (!isGroundUnit(state, i, command.player)) return false;
  if (command.order === WAYPOINT_ATTACK) return canAttack(state, i, command.target);
  if (command.order === WAYPOINT_CAPTURE) return isInfantry(state, i);
  return true;
}

export function executeWaypoint(state: WorldState, command: WaypointCommand): void {
  let groupSize = 0;
  for (const i of command.units) if (canTake(state, i, command)) groupSize += 1;
  if (groupSize === 0) return;
  let x = command.x;
  let y = command.y;
  if (command.order === WAYPOINT_ATTACK) {
    // An attack entry keeps the target's serial, so that a dead target's reused index is not attacked.
    x = state.serial[command.target];
    y = 0;
  } else if (command.order === WAYPOINT_CAPTURE) {
    x = pointCentre(state.pointTileX[command.target]);
    y = pointCentre(state.pointTileY[command.target]);
  }
  for (const i of command.units) {
    if (!canTake(state, i, command)) continue;
    const ref = command.order === WAYPOINT_MOVE || command.order === WAYPOINT_ATTACK_MOVE ? arrivalRadius(state, i, groupSize) : command.target;
    if (!isBusy(state, i)) {
      if (state.types.isHarvester[state.typeIndex[i]] === 1) takeHarvesterCommand(state, i);
      resetForOrder(state, i);
      startWaypoint(state, i, command.order, x, y, ref);
      continue;
    }
    const count = state.wpCount[i];
    if (count === WAYPOINT_LIMIT) continue;
    const at = i * WAYPOINT_LIMIT + count;
    state.wpOrder[at] = command.order;
    state.wpX[at] = x;
    state.wpY[at] = y;
    state.wpRef[at] = ref;
    state.wpCount[i] = count + 1;
  }
}

/** Movement step: a unit without an order or a capture under way starts its next queued order; an attack on a gone target is skipped. */
export function startNextWaypoint(state: WorldState, i: number): void {
  const { wpOrder, wpX, wpY, wpRef } = state;
  const base = i * WAYPOINT_LIMIT;
  while (state.wpCount[i] > 0 && state.order[i] === 0 && state.capturePoint[i] === NO_POINT) {
    const kind = wpOrder[base];
    const x = wpX[base];
    const y = wpY[base];
    const ref = wpRef[base];
    const count = state.wpCount[i] - 1;
    for (let k = 0; k < count; k++) {
      wpOrder[base + k] = wpOrder[base + k + 1];
      wpX[base + k] = wpX[base + k + 1];
      wpY[base + k] = wpY[base + k + 1];
      wpRef[base + k] = wpRef[base + k + 1];
    }
    state.wpCount[i] = count;
    startWaypoint(state, i, kind, x, y, ref);
  }
}

function startWaypoint(state: WorldState, i: number, kind: number, x: number, y: number, ref: number): void {
  if (kind === WAYPOINT_ATTACK) {
    if (state.serial[ref] === x && canAttack(state, i, ref)) startAttack(state, i, ref);
    return;
  }
  startPointOrder(state, i, kind === WAYPOINT_ATTACK_MOVE ? ORDER_ATTACK_MOVE : ORDER_MOVE, x, y, kind === WAYPOINT_CAPTURE ? capturerRadius(state, i) : ref);
  state.ignoredTarget[i] = NO_ENTITY;
  if (kind === WAYPOINT_ATTACK_MOVE) return;
  setTarget(state, i, NO_ENTITY);
  if (kind === WAYPOINT_CAPTURE) state.capturePoint[i] = ref;
}

/** A queued capture is walked to alone: the radius of a group of one. */
function capturerRadius(state: WorldState, i: number): number {
  return arrivalRadius(state, i, 1);
}
