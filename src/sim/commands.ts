// Command validation, scheduling and execution (tick step 1).
import {
  FP_ONE,
  FP_SHIFT,
  INT32_MAX,
  NO_ENTITY,
  NO_FIELD,
  NO_POINT,
  ORDER_ATTACK_MOVE,
  ORDER_MOVE,
  QUEUE_LIMIT,
  WAYPOINT_ATTACK,
  WAYPOINT_CAPTURE,
  WAYPOINT_MOVE,
} from './constants.ts';
import { acquireField, resolveGoalTile } from './flowfield.ts';
import { takeHarvesterCommand } from './harvesters.ts';
import { airOrder, arrivalRadius, executeAttack, executeHold, executePointOrder, executeWaypoint, isCommandable } from './orders.ts';
import { executeBuild, executeCancel, executeTrain } from './production.ts';
import { isInfantry, pointCentre } from './capture.ts';
import { executeBuy, executeCast } from './powers.ts';
import { executeFire } from './superweapons.ts';
import type {
  AnyCommand,
  AttackCommand,
  BuildCommand,
  BuyPowerCommand,
  CastCommand,
  CancelCommand,
  CaptureCommand,
  Command,
  FireCommand,
  HoldCommand,
  PointOrderCommand,
  RallyCommand,
  TrainCommand,
  WaypointCommand,
  World,
} from './types.ts';
import { requireInt } from './validate.ts';
import { clearOrder, setOrder, setTarget, tileOf, toState } from './world.ts';
import type { WorldState } from './world.ts';

const UINT32_MAX = 4294967295;
// The order fixes the hash codes: new types go at the end.
const COMMAND_TYPES: readonly AnyCommand['type'][] = [
  'move',
  'attackMove',
  'stop',
  'build',
  'train',
  'capture',
  'cancel',
  'rally',
  'fire',
  'attack',
  'hold',
  'guard',
  'patrol',
  'attackGround',
  'waypoint',
  'buyPower',
  'cast',
];

export function commandTypeCode(type: AnyCommand['type']): number {
  return COMMAND_TYPES.indexOf(type);
}

/** Validates a command of any kind and schedules a copy of it. */
export function issueCommand(world: World, command: AnyCommand): void {
  const state = toState(world);
  const scheduled = validateCommand(state, command);
  const pending = state.pending;
  const at = insertionIndex(pending, scheduled);
  if (at < pending.length && compareCommands(pending[at], scheduled) === 0) {
    throw new Error(
      `issueCommand: a command for tick ${scheduled.tick}, player ${scheduled.player}, seq ${scheduled.seq} is already scheduled`,
    );
  }
  pending.splice(at, 0, scheduled);
  // A build or train command makes the world use the match rules, so its match state is hashed (section 4.10).
  if (
    scheduled.type === 'build' ||
    scheduled.type === 'train' ||
    scheduled.type === 'cancel' ||
    scheduled.type === 'fire' ||
    scheduled.type === 'buyPower' ||
    scheduled.type === 'cast'
  ) {
    state.matchRules = true;
  }
}

function validateCommand(state: WorldState, command: AnyCommand): AnyCommand {
  if (typeof command !== 'object' || command === null) throw new Error('issueCommand: command must be an object');
  const { playerTeams } = state.config;
  const tick = requireInt(command.tick, state.tick, INT32_MAX, 'command.tick (must not be in the past)');
  const player = requireInt(command.player, 0, playerTeams.length - 1, 'command.player');
  const seq = requireInt(command.seq, 0, UINT32_MAX, 'command.seq');
  if (commandTypeCode(command.type) < 0) {
    throw new Error(`command.type must be one of ${COMMAND_TYPES.join(', ')}, got ${String(command.type)}`);
  }
  if (command.type === 'build') return validateBuild(state, command, tick, player, seq);
  if (command.type === 'train') return validateTrain(state, command, tick, player, seq);
  if (command.type === 'capture') return validateCapture(state, command, tick, player, seq);
  if (command.type === 'cancel') return validateCancel(state, command, tick, player, seq);
  if (command.type === 'rally') return validateRally(state, command, tick, player, seq);
  if (command.type === 'fire') return validateFire(state, command, tick, player, seq);
  if (command.type === 'attack') return validateAttack(state, command, tick, player, seq);
  if (command.type === 'hold') return { tick, player, seq, type: 'hold', units: validateUnitList(state, command.units) };
  if (isPointOrder(command)) return validatePointOrder(state, command, tick, player, seq);
  if (command.type === 'waypoint') return validateWaypoint(state, command, tick, player, seq);
  if (command.type === 'buyPower') return { tick, player, seq, type: 'buyPower', power: validatePower(state, command.power) };
  if (command.type === 'cast') return validateCast(state, command, tick, player, seq);
  return validateUnitCommand(state, command, tick, player, seq);
}

function validateUnitCommand(state: WorldState, command: Command, tick: number, player: number, seq: number): Command {
  const { map } = state;
  const units = validateUnitList(state, command.units);
  if (command.type === 'stop') return { tick, player, seq, type: command.type, units, x: 0, y: 0 };
  const x = requireInt(command.x, 0, (map.width << FP_SHIFT) - 1, 'command.x');
  const y = requireInt(command.y, 0, (map.height << FP_SHIFT) - 1, 'command.y');
  return { tick, player, seq, type: command.type, units, x, y };
}

function validateBuild(state: WorldState, command: BuildCommand, tick: number, player: number, seq: number): BuildCommand {
  const { map } = state;
  const typeIndex = requireInt(command.typeIndex, 0, state.config.unitTypes.length - 1, 'command.typeIndex');
  const tileX = requireInt(command.tileX, 0, map.width - 1, 'command.tileX');
  const tileY = requireInt(command.tileY, 0, map.height - 1, 'command.tileY');
  return { tick, player, seq, type: 'build', typeIndex, tileX, tileY };
}

function validateTrain(state: WorldState, command: TrainCommand, tick: number, player: number, seq: number): TrainCommand {
  const structure = requireInt(command.structure, 0, state.capacity - 1, 'command.structure');
  // Codes from unitTypes.length on research an upgrade (section 3.3).
  const typeIndex = requireInt(command.typeIndex, 0, state.config.unitTypes.length + state.upgradeCount - 1, 'command.typeIndex');
  return { tick, player, seq, type: 'train', structure, typeIndex };
}

function validateCancel(state: WorldState, command: CancelCommand, tick: number, player: number, seq: number): CancelCommand {
  const structure = requireInt(command.structure, 0, state.capacity - 1, 'command.structure');
  const slot = requireInt(command.slot, 0, QUEUE_LIMIT - 1, 'command.slot');
  return { tick, player, seq, type: 'cancel', structure, slot };
}

function validateCapture(state: WorldState, command: CaptureCommand, tick: number, player: number, seq: number): CaptureCommand {
  const units = validateUnitList(state, command.units);
  if (state.pointCount === 0) throw new Error('command.point: the world has no capture points');
  const point = requireInt(command.point, 0, state.pointCount - 1, 'command.point');
  return { tick, player, seq, type: 'capture', units, point };
}

function validateRally(state: WorldState, command: RallyCommand, tick: number, player: number, seq: number): RallyCommand {
  const { map } = state;
  const structure = requireInt(command.structure, 0, state.capacity - 1, 'command.structure');
  const x = requireInt(command.x, 0, (map.width << FP_SHIFT) - 1, 'command.x');
  const y = requireInt(command.y, 0, (map.height << FP_SHIFT) - 1, 'command.y');
  return { tick, player, seq, type: 'rally', structure, x, y };
}

function validateFire(state: WorldState, command: FireCommand, tick: number, player: number, seq: number): FireCommand {
  const { map } = state;
  const structure = requireInt(command.structure, 0, state.capacity - 1, 'command.structure');
  const x = requireInt(command.x, 0, (map.width << FP_SHIFT) - 1, 'command.x');
  const y = requireInt(command.y, 0, (map.height << FP_SHIFT) - 1, 'command.y');
  return { tick, player, seq, type: 'fire', structure, x, y };
}

function validatePower(state: WorldState, power: number): number {
  if (state.powerCount === 0) throw new Error('command.power: the world has no powers');
  return requireInt(power, 0, state.powerCount - 1, 'command.power');
}

function validateCast(state: WorldState, command: CastCommand, tick: number, player: number, seq: number): CastCommand {
  const { map } = state;
  const power = validatePower(state, command.power);
  const x = requireInt(command.x, 0, (map.width << FP_SHIFT) - 1, 'command.x');
  const y = requireInt(command.y, 0, (map.height << FP_SHIFT) - 1, 'command.y');
  return { tick, player, seq, type: 'cast', power, x, y, units: validateUnitList(state, command.units) };
}

function isPointOrder(command: AnyCommand): command is PointOrderCommand {
  return command.type === 'guard' || command.type === 'patrol' || command.type === 'attackGround';
}

function validateAttack(state: WorldState, command: AttackCommand, tick: number, player: number, seq: number): AttackCommand {
  const units = validateUnitList(state, command.units);
  const target = requireInt(command.target, 0, state.capacity - 1, 'command.target');
  return { tick, player, seq, type: 'attack', units, target };
}

function validatePointOrder(state: WorldState, command: PointOrderCommand, tick: number, player: number, seq: number): PointOrderCommand {
  const { map } = state;
  const units = validateUnitList(state, command.units);
  const x = requireInt(command.x, 0, (map.width << FP_SHIFT) - 1, 'command.x');
  const y = requireInt(command.y, 0, (map.height << FP_SHIFT) - 1, 'command.y');
  return { tick, player, seq, type: command.type, units, x, y };
}

/** A move or attack-move waypoint names a point (target 0); an attack names an entity, a capture a point index (x = y = 0). */
function validateWaypoint(state: WorldState, command: WaypointCommand, tick: number, player: number, seq: number): WaypointCommand {
  const { map } = state;
  const units = validateUnitList(state, command.units);
  const order = requireInt(command.order, WAYPOINT_MOVE, WAYPOINT_CAPTURE, 'command.order');
  if (order === WAYPOINT_ATTACK || order === WAYPOINT_CAPTURE) {
    requireInt(command.x, 0, 0, 'command.x');
    requireInt(command.y, 0, 0, 'command.y');
    const last = order === WAYPOINT_ATTACK ? state.capacity - 1 : state.pointCount - 1;
    if (last < 0) throw new Error('command.target: the world has no capture points');
    const target = requireInt(command.target, 0, last, 'command.target');
    return { tick, player, seq, type: 'waypoint', units, order, x: 0, y: 0, target };
  }
  const x = requireInt(command.x, 0, (map.width << FP_SHIFT) - 1, 'command.x');
  const y = requireInt(command.y, 0, (map.height << FP_SHIFT) - 1, 'command.y');
  requireInt(command.target, 0, 0, 'command.target');
  return { tick, player, seq, type: 'waypoint', units, order, x, y, target: 0 };
}

function validateUnitList(state: WorldState, units: readonly number[]): number[] {
  if (!Array.isArray(units)) throw new Error('command.units must be an array of entity indices');
  for (let k = 0; k < units.length; k++) {
    const index = units[k];
    if (typeof index !== 'number' || !Number.isInteger(index) || index < 0 || index >= state.capacity) {
      throw new Error(`command.units[${k}] must be an entity index in [0, ${state.capacity - 1}], got ${String(index)}`);
    }
  }
  const copy = units.slice();
  const mark = state.commandMark;
  let duplicate = NO_ENTITY;
  for (const index of copy) {
    if (mark[index] === 1) duplicate = index;
    mark[index] = 1;
  }
  for (const index of copy) mark[index] = 0;
  if (duplicate !== NO_ENTITY) throw new Error(`command.units lists entity ${duplicate} twice`);
  // The order of the units has no effect on the result; sorting makes the scheduled command
  // (and so the world hash) the same for every order the caller lists them in.
  return copy.sort((a, b) => a - b);
}

function compareCommands(a: AnyCommand, b: AnyCommand): number {
  if (a.tick !== b.tick) return a.tick - b.tick;
  if (a.player !== b.player) return a.player - b.player;
  return a.seq - b.seq;
}

/** Index at which `command` keeps `pending` sorted in descending order. */
function insertionIndex(pending: readonly AnyCommand[], command: AnyCommand): number {
  let low = 0;
  let high = pending.length;
  while (low < high) {
    const mid = (low + high) >> 1;
    if (compareCommands(pending[mid], command) > 0) low = mid + 1;
    else high = mid;
  }
  return low;
}

/** Runs the commands scheduled for the current tick, ordered by (player, seq). */
export function runCommands(state: WorldState): void {
  const pending = state.pending;
  while (pending.length > 0 && pending[pending.length - 1].tick === state.tick) {
    const command = pending.pop();
    if (command === undefined) throw new Error('runCommands: pending queue is inconsistent');
    executeCommand(state, command);
  }
}

function executeCommand(state: WorldState, command: AnyCommand): void {
  if (command.type === 'build') executeBuild(state, command);
  else if (command.type === 'train') executeTrain(state, command);
  else if (command.type === 'cancel') executeCancel(state, command);
  else if (command.type === 'rally') executeRally(state, command);
  else if (command.type === 'fire') executeFire(state, command);
  else if (command.type === 'buyPower') executeBuy(state, command);
  else if (command.type === 'cast') executeCast(state, command);
  // The units of a defeated player were removed; its unit commands are ignored.
  else if (state.defeated[command.player] === 1) return;
  else if (command.type === 'capture') executeCapture(state, command);
  else if (command.type === 'attack') executeAttack(state, command);
  else if (command.type === 'hold') executeHold(state, command);
  else if (isPointOrder(command)) executePointOrder(state, command);
  else if (command.type === 'waypoint') executeWaypoint(state, command);
  else executeUnitCommand(state, command);
}

function executeUnitCommand(state: WorldState, command: Command): void {
  const units = command.units;
  if (command.type === 'stop') {
    for (let k = 0; k < units.length; k++) {
      const i = units[k];
      if (!isCommandable(state, i, command.player)) continue;
      takeCommandIfHarvester(state, i);
      clearOrder(state, i);
      state.capturePoint[i] = NO_POINT;
      state.wpCount[i] = 0;
      state.running[i] = 0;
      setTarget(state, i, NO_ENTITY);
      state.ignoredTarget[i] = NO_ENTITY;
    }
    return;
  }
  let groupSize = 0;
  let groundUnits = 0;
  for (let k = 0; k < units.length; k++) {
    if (!isCommandable(state, units[k], command.player)) continue;
    groupSize += 1;
    if (state.types.isAir[state.typeIndex[units[k]]] !== 1) groundUnits += 1;
  }
  if (groupSize === 0) return;
  const width = state.map.width;
  let slot = NO_FIELD;
  let goalX = command.x;
  let goalY = command.y;
  // Ground units follow a flow field; aircraft fly straight to the point itself (section 3.5).
  if (groundUnits > 0) {
    const requestedTile = tileOf(state, command.x, command.y);
    const goalTile = resolveGoalTile(state.ground, requestedTile);
    slot = acquireField(state.flow, goalTile);
    // An impassable goal tile is replaced by the nearest passable one; aim at that tile's center.
    goalX = goalTile === requestedTile ? command.x : tileCenter(goalTile % width);
    goalY = goalTile === requestedTile ? command.y : tileCenter(Math.floor(goalTile / width));
  }
  const order = command.type === 'move' ? ORDER_MOVE : ORDER_ATTACK_MOVE;
  for (let k = 0; k < units.length; k++) {
    const i = units[k];
    if (!isCommandable(state, i, command.player)) continue;
    if (state.types.isAir[state.typeIndex[i]] === 1) {
      airOrder(state, i, order, command.x, command.y, arrivalRadius(state, i, groupSize));
      continue;
    }
    takeCommandIfHarvester(state, i);
    setOrder(state, i, order, slot, goalX, goalY, arrivalRadius(state, i, groupSize));
    state.capturePoint[i] = NO_POINT;
    state.wpCount[i] = 0;
    // A new command may lead the unit to where a target it gave up on can be reached.
    state.ignoredTarget[i] = NO_ENTITY;
    if (order === ORDER_MOVE) setTarget(state, i, NO_ENTITY);
  }
}

/**
 * Sets the rally point of a live production structure of the player (one that trains units; a
 * tech building does not); any other structure, or a defeated player, drops it and counts it in `rejected`.
 */
function executeRally(state: WorldState, command: RallyCommand): void {
  const s = command.structure;
  const type = state.typeIndex[s];
  const valid =
    state.defeated[command.player] !== 1 &&
    state.alive[s] === 1 &&
    state.owner[s] === command.player &&
    state.types.isStructure[type] === 1 &&
    state.types.produces[type].length > 0;
  if (!valid) {
    state.rejected[command.player] += 1;
    return;
  }
  state.rallyX[s] = command.x;
  state.rallyY[s] = command.y;
}

/**
 * Each infantry unit of the list moves to the point's centre, without fighting on the way, and
 * captures it once there (capture.ts); other units ignore the command.
 */
function executeCapture(state: WorldState, command: CaptureCommand): void {
  const units = command.units;
  let groupSize = 0;
  for (let k = 0; k < units.length; k++) {
    if (isCapturer(state, units[k], command.player)) groupSize += 1;
  }
  if (groupSize === 0) return;
  const x = pointCentre(state.pointTileX[command.point]);
  const y = pointCentre(state.pointTileY[command.point]);
  const slot = acquireField(state.flow, resolveGoalTile(state.ground, tileOf(state, x, y)));
  for (let k = 0; k < units.length; k++) {
    const i = units[k];
    if (!isCapturer(state, i, command.player)) continue;
    setOrder(state, i, ORDER_MOVE, slot, x, y, arrivalRadius(state, i, groupSize));
    state.capturePoint[i] = command.point;
    state.wpCount[i] = 0;
    state.ignoredTarget[i] = NO_ENTITY;
    setTarget(state, i, NO_ENTITY);
  }
}

function isCapturer(state: WorldState, i: number, player: number): boolean {
  return isCommandable(state, i, player) && isInfantry(state, i);
}

function takeCommandIfHarvester(state: WorldState, i: number): void {
  if (state.types.isHarvester[state.typeIndex[i]] === 1) takeHarvesterCommand(state, i);
}

function tileCenter(tileCoordinate: number): number {
  return (tileCoordinate << FP_SHIFT) + (FP_ONE >> 1);
}
