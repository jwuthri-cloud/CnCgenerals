// Capture points (milestone-1 section 3.7): neutral map objects that infantry captures. They
// cannot be attacked and do not count for survival. Tick step 14, after the repairs and before
// the defeat check, so it reads this tick's hit points, deaths and movement.
import {
  CAPTURE_ENEMY_TICKS,
  CAPTURE_NEUTRAL_TICKS,
  CAPTURE_PAUSE_RANGE,
  CAPTURE_RANGE,
  FP_ONE,
  FP_SHIFT,
  NEUTRAL,
  NO_ENTITY,
  NO_POINT,
  POINT_PUMP,
  PUMP_FIRST_BONUS,
  PUMP_INCOME,
  PUMP_INCOME_TICKS,
  STATE_MOVING,
} from './constants.ts';
import type { World } from './types.ts';
import { requireInt } from './validate.ts';
import { toState } from './world.ts';
import type { WorldState } from './world.ts';

/** One capture point, as the HUD and the computer player read it. */
export type PointStatus = {
  readonly kind: number;
  readonly tileX: number;
  readonly tileY: number;
  /** A player, or NEUTRAL (-1). */
  readonly owner: number;
  /** Capture ticks so far, and how many the capture needs; 0 and 0 while nobody captures it. */
  readonly progress: number;
  readonly needed: number;
  /** The player whose unit captures it now, or NEUTRAL. */
  readonly captor: number;
};

/** Fixed-point centre of the tile at this coordinate. */
export function pointCentre(tile: number): number {
  return (tile << FP_SHIFT) + (FP_ONE >> 1);
}

/** Infantry: a unit that is neither a structure nor a vehicle (harvesters and power units are vehicles). */
export function isInfantry(state: WorldState, i: number): boolean {
  const type = state.typeIndex[i];
  return state.types.isStructure[type] === 0 && state.types.isVehicle[type] === 0;
}

/**
 * For each point, in config order: a captor that died, got another order, moves, took damage or
 * left the range loses its progress. A point without a captor takes the first unit (by index)
 * ordered onto it that stands still within CAPTURE_RANGE and whose team does not own it; a unit
 * ordered onto a point its team owns has nothing to do and drops the order. A captor gains one
 * tick of progress unless an enemy infantry unit is within CAPTURE_PAUSE_RANGE; at 10 s (neutral
 * point) or 20 s (enemy point) the point is its owner's, and the first capture of a point pays
 * PUMP_FIRST_BONUS. Then, every PUMP_INCOME_TICKS, each Pump Station pays its owner.
 */
export function advanceCapture(state: WorldState): void {
  if (state.pointCount === 0) return;
  for (let k = 0; k < state.pointCount; k++) advancePoint(state, k);
  if (state.tick % PUMP_INCOME_TICKS !== 0) return;
  for (let k = 0; k < state.pointCount; k++) {
    const owner = state.pointOwner[k];
    if (owner === NEUTRAL || state.pointKind[k] !== POINT_PUMP) continue;
    state.credits[owner] += pumpIncome(state, owner);
  }
}

/** What a Pump Station pays `player` each time: PUMP_INCOME plus the faction's contracts percent. */
export function pumpIncome(state: WorldState, player: number): number {
  return PUMP_INCOME + Math.trunc((PUMP_INCOME * state.playerFaction[player].contractsPercent) / 100);
}

function advancePoint(state: WorldState, k: number): void {
  const x = pointCentre(state.pointTileX[k]);
  const y = pointCentre(state.pointTileY[k]);
  let captor = state.pointCaptor[k];
  if (captor !== NO_ENTITY && !keepsCapturing(state, k, captor, x, y)) {
    captor = NO_ENTITY;
    state.pointCaptor[k] = NO_ENTITY;
    state.pointProgress[k] = 0;
  }
  if (captor === NO_ENTITY) {
    captor = findCaptor(state, k, x, y);
    if (captor === NO_ENTITY) return;
    state.pointCaptor[k] = captor;
    state.pointProgress[k] = 0;
  }
  state.pointCaptorHp[k] = state.hp[captor];
  if (enemyInfantryNear(state, state.owner[captor], x, y)) return;
  state.pointProgress[k] += 1;
  if (state.pointProgress[k] < neededTicks(state, k)) return;
  state.pointOwner[k] = state.owner[captor];
  state.pointCaptor[k] = NO_ENTITY;
  state.pointProgress[k] = 0;
  state.capturePoint[captor] = NO_POINT;
  if (state.pointClaimed[k] === 0) {
    state.pointClaimed[k] = 1;
    state.credits[state.owner[captor]] += PUMP_FIRST_BONUS;
  }
}

function keepsCapturing(state: WorldState, k: number, captor: number, x: number, y: number): boolean {
  return (
    state.alive[captor] === 1 &&
    state.capturePoint[captor] === k &&
    state.state[captor] !== STATE_MOVING &&
    state.hp[captor] >= state.pointCaptorHp[k] &&
    inRange(state, captor, x, y, CAPTURE_RANGE)
  );
}

function findCaptor(state: WorldState, k: number, x: number, y: number): number {
  const teams = state.config.playerTeams;
  const owner = state.pointOwner[k];
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] !== 1 || state.capturePoint[i] !== k) continue;
    if (owner !== NEUTRAL && teams[state.owner[i]] === teams[owner]) {
      state.capturePoint[i] = NO_POINT;
      continue;
    }
    if (state.state[i] !== STATE_MOVING && inRange(state, i, x, y, CAPTURE_RANGE)) return i;
  }
  return NO_ENTITY;
}

function enemyInfantryNear(state: WorldState, player: number, x: number, y: number): boolean {
  const teams = state.config.playerTeams;
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] !== 1 || teams[state.owner[i]] === teams[player] || !isInfantry(state, i)) continue;
    if (inRange(state, i, x, y, CAPTURE_PAUSE_RANGE)) return true;
  }
  return false;
}

function inRange(state: WorldState, i: number, x: number, y: number, range: number): boolean {
  const dx = state.x[i] - x;
  const dy = state.y[i] - y;
  return dx * dx + dy * dy <= range * range;
}

function neededTicks(state: WorldState, k: number): number {
  return state.pointOwner[k] === NEUTRAL ? CAPTURE_NEUTRAL_TICKS : CAPTURE_ENEMY_TICKS;
}

/** Capture point `point` as of the last tick. */
export function pointStatus(world: World, point: number): PointStatus {
  const state = toState(world);
  requireInt(point, 0, state.pointCount - 1, 'pointStatus point');
  const captor = state.pointCaptor[point];
  return {
    kind: state.pointKind[point],
    tileX: state.pointTileX[point],
    tileY: state.pointTileY[point],
    owner: state.pointOwner[point],
    progress: state.pointProgress[point],
    needed: captor === NO_ENTITY ? 0 : neededTicks(state, point),
    captor: captor === NO_ENTITY ? NEUTRAL : state.owner[captor],
  };
}
