// Movement (tick step 8): plan each unit's move, add separation pushes computed from the
// positions at the start of the step, then apply all moves without entering blocked tiles.
// Structures never move and take no part in separation. Aircraft (milestone-1 section 3.5) fly
// straight on the air layer: no flow field, no blocked tiles, and only other aircraft push them;
// a docked jet stands still on its pad and takes no part in separation.
import {
  AIR_DOCKED,
  AIR_RETURNING,
  CHASE_PATIENCE_TICKS,
  ENGAGE_CHASE,
  ENGAGE_HOLD,
  FP_SHIFT,
  NO_CHASE,
  NO_ENTITY,
  NO_POINT,
  ORDER_ATTACK,
  ORDER_ATTACK_MOVE,
  ORDER_GUARD,
  ORDER_HOLD,
  ORDER_MOVE,
  ORDER_NONE,
  ORDER_PATROL,
  SEPARATION_MAX_PUSH,
  SEPARATION_SHIFT,
  STATE_ATTACKING,
  STATE_IDLE,
  STATE_MOVING,
} from './constants.ts';
import { ANGLE_PER_DIRECTION, DIR_DX, DIR_DY, NO_PATH, axisStep } from './directions.ts';
import { angleOf, distSq, divTrunc, isqrt, isqrtSmall } from './intmath.ts';
import { startNextWaypoint, turnPatrol } from './orders.ts';
import { firstColumn, firstRow, lastColumn, lastRow } from './spatial.ts';
import { axisTile, isFarPoint } from './symmetry.ts';
import type { MapData } from './types.ts';
import { returnPoint } from './air.ts';
import { speedOf } from './upgrades.ts';
import { clearOrder, setTarget, tileOf } from './world.ts';
import type { WorldState } from './world.ts';

// Result of the slide test: which part of a move can be applied.
const SLIDE_NONE = 0;
const SLIDE_BOTH = 1;
const SLIDE_X = 2;
const SLIDE_Y = 3;
// Scratch for the point a returning jet flies to.
const returnTo = new Int32Array(2);

export function moveUnits(state: WorldState): void {
  planMoves(state);
  addSeparation(state);
  applyMoves(state);
}

/**
 * Writes each unit's intended move into deltaX/deltaY, updates facing and state, handles arrival.
 * A move or attack-move ends at its goal and a patrol turns back; a unit without an order then
 * starts its next queued order. Hold position never moves; a guard at its point stands; an
 * attack order chases its target without giving up.
 */
function planMoves(state: WorldState): void {
  const { alive, typeIndex, types, order, engagement, x, y, goalX, goalY, arriveRadius, deltaX, deltaY, chaseBest, chaseStall } =
    state;
  for (let i = 0; i < state.highWater; i++) {
    deltaX[i] = 0;
    deltaY[i] = 0;
    if (alive[i] !== 1) continue;
    if (types.isStructure[typeIndex[i]] === 1) {
      planStructure(state, i);
      continue;
    }
    if (state.airState[i] === AIR_DOCKED || state.airState[i] === AIR_RETURNING) {
      planJetHome(state, i);
      continue;
    }
    const kind = order[i];
    if (kind === ORDER_MOVE || kind === ORDER_ATTACK_MOVE || kind === ORDER_PATROL) {
      const radius = arriveRadius[i];
      if (distSq(x[i], y[i], goalX[i], goalY[i]) <= radius * radius) {
        if (kind === ORDER_PATROL) turnPatrol(state, i);
        else clearOrder(state, i);
      }
    }
    if (order[i] === ORDER_NONE && state.wpCount[i] > 0 && state.capturePoint[i] === NO_POINT) startNextWaypoint(state, i);
    const engagementKind = engagement[i];
    if (engagementKind !== ENGAGE_CHASE) {
      chaseBest[i] = NO_CHASE;
      chaseStall[i] = 0;
    }
    if (engagementKind === ENGAGE_HOLD) {
      state.state[i] = STATE_ATTACKING;
      continue;
    }
    if (order[i] === ORDER_HOLD) {
      state.state[i] = STATE_IDLE;
      continue;
    }
    if (engagementKind === ENGAGE_CHASE && planChase(state, i)) {
      state.state[i] = STATE_MOVING;
      continue;
    }
    if (order[i] === ORDER_GUARD && distSq(x[i], y[i], goalX[i], goalY[i]) <= arriveRadius[i] * arriveRadius[i]) {
      state.state[i] = STATE_IDLE;
      continue;
    }
    if (order[i] !== ORDER_NONE) planFlowMove(state, i);
    state.state[i] = order[i] === ORDER_NONE ? STATE_IDLE : STATE_MOVING;
  }
}

/** A docked jet stands still; a returning one flies straight to its pad (air.ts), and docks there. */
function planJetHome(state: WorldState, i: number): void {
  state.chaseBest[i] = NO_CHASE;
  state.chaseStall[i] = 0;
  if (state.airState[i] === AIR_DOCKED || !returnPoint(state, i, returnTo)) {
    state.state[i] = STATE_IDLE;
    return;
  }
  const dx = returnTo[0] - state.x[i];
  const dy = returnTo[1] - state.y[i];
  if (dx !== 0 || dy !== 0) steerAlong(state, i, dx, dy, isqrt(dx * dx + dy * dy));
  state.state[i] = STATE_MOVING;
}

/**
 * Plans a straight move toward the target in sight. Returns false when the unit follows its
 * order instead: when it has an order and terrain blocks any part of the straight move (the
 * order's flow field leads around obstacles), or when it gave up the target after
 * CHASE_PATIENCE_TICKS without getting closer to it.
 */
function planChase(state: WorldState, i: number): boolean {
  const { x, y } = state;
  const victim = state.target[i];
  const dx = x[victim] - x[i];
  const dy = y[victim] - y[i];
  // The target is out of weapon range (at least 1), so the distance is not 0.
  const distance = isqrt(dx * dx + dy * dy);
  // An attack order never gives its target up: when blocked it follows its flow field to it.
  if (state.order[i] !== ORDER_ATTACK && !keepChasing(state, i, distance)) return false;
  steerAlong(state, i, dx, dy, distance);
  if (state.order[i] === ORDER_NONE || state.types.isAir[state.typeIndex[i]] === 1 || isClear(state, i)) return true;
  state.deltaX[i] = 0;
  state.deltaY[i] = 0;
  return false;
}

/**
 * Chase bookkeeping: records the distance to the target; after CHASE_PATIENCE_TICKS without
 * getting closer, the unit gives the target up and returns false.
 */
function keepChasing(state: WorldState, i: number, distance: number): boolean {
  const { chaseBest, chaseStall } = state;
  if (distance < chaseBest[i]) {
    chaseBest[i] = distance;
    chaseStall[i] = 0;
    return true;
  }
  chaseStall[i] += 1;
  if (chaseStall[i] < CHASE_PATIENCE_TICKS) return true;
  state.ignoredTarget[i] = state.target[i];
  setTarget(state, i, NO_ENTITY);
  return false;
}

/**
 * A structure stands still. Like a unit that cannot get closer, an armed structure gives up a
 * target in sight but out of range after CHASE_PATIENCE_TICKS, so that it can pick another.
 */
function planStructure(state: WorldState, i: number): void {
  const engagementKind = state.engagement[i];
  if (engagementKind === ENGAGE_CHASE) {
    const victim = state.target[i];
    keepChasing(state, i, isqrt(distSq(state.x[i], state.y[i], state.x[victim], state.y[victim])));
  } else {
    state.chaseBest[i] = NO_CHASE;
    state.chaseStall[i] = 0;
  }
  state.state[i] = engagementKind === ENGAGE_HOLD ? STATE_ATTACKING : STATE_IDLE;
}

/** Follows the flow field of the unit's order; on the goal tile, heads straight for the goal point. */
function planFlowMove(state: WorldState, i: number): void {
  const { flow, fieldSlot, x, y } = state;
  const slot = fieldSlot[i];
  const tile = tileOf(state, x[i], y[i]);
  // An aircraft's order has no flow field: it heads straight for the goal point.
  if (state.types.isAir[state.typeIndex[i]] === 1 || tile === flow.goalTiles[slot]) {
    const dx = state.goalX[i] - x[i];
    const dy = state.goalY[i] - y[i];
    if (dx !== 0 || dy !== 0) steerAlong(state, i, dx, dy, isqrt(dx * dx + dy * dy));
    return;
  }
  const direction = flow.directions[slot][tile];
  if (direction === NO_PATH) {
    // The goal cannot be reached from here: give up the order.
    clearOrder(state, i);
    return;
  }
  const step = axisStep(direction, speedOf(state, i));
  state.deltaX[i] = DIR_DX[direction] * step;
  state.deltaY[i] = DIR_DY[direction] * step;
  state.facing[i] = direction * ANGLE_PER_DIRECTION;
}

/** Plans a straight move along (dx, dy), whose length is `distance` (> 0), at most `speed` long, and faces it. */
function steerAlong(state: WorldState, i: number, dx: number, dy: number, distance: number): void {
  const step = Math.min(speedOf(state, i), distance);
  state.deltaX[i] = divTrunc(dx * step, distance);
  state.deltaY[i] = divTrunc(dy * step, distance);
  state.facing[i] = angleOf(dx, dy);
}

/** The whole planned move is allowed, without sliding. */
function isClear(state: WorldState, i: number): boolean {
  return slideKind(state.ground, state.x[i], state.y[i], state.deltaX[i], state.deltaY[i]) === SLIDE_BOTH;
}

/**
 * Adds to each unit's move a push away from every overlapping neighbor: a quarter of the
 * overlap along the line between centers, summed and capped per axis. Pushes read only
 * start-of-step positions, so the result does not depend on the processing order. The push
 * of a pair on one unit is the exact negation of the push on the other (truncated division
 * is odd-symmetric), so each pair is evaluated once, from its lower index.
 */
function addSeparation(state: WorldState): void {
  const { alive, typeIndex, x, y, grid, types, deltaX, deltaY, pushX, pushY } = state;
  const { bucketStart, entities, columns } = grid;
  const highWater = state.highWater;
  pushX.fill(0, 0, highWater);
  pushY.fill(0, 0, highWater);
  const { airState } = state;
  for (let i = 0; i < highWater; i++) {
    if (alive[i] !== 1 || types.isStructure[typeIndex[i]] === 1 || airState[i] === AIR_DOCKED) continue;
    const radius = types.radius[typeIndex[i]];
    const air = types.isAir[typeIndex[i]];
    const reach = radius + types.maxRadius;
    const px = x[i];
    const py = y[i];
    const col0 = firstColumn(grid, px, reach);
    const col1 = lastColumn(grid, px, reach);
    const row1 = lastRow(grid, py, reach);
    for (let row = firstRow(grid, py, reach); row <= row1; row++) {
      for (let col = col0; col <= col1; col++) {
        const cell = row * columns + col;
        for (let k = bucketStart[cell]; k < bucketStart[cell + 1]; k++) {
          const j = entities[k];
          if (j <= i || types.isAir[typeIndex[j]] !== air || airState[j] === AIR_DOCKED) continue;
          const minDistance = radius + types.radius[typeIndex[j]];
          const dx = px - x[j];
          const dy = py - y[j];
          if (Math.abs(dx) >= minDistance || Math.abs(dy) >= minDistance) continue;
          const d2 = dx * dx + dy * dy;
          if (d2 >= minDistance * minDistance) continue;
          let pairX: number;
          let pairY: number;
          if (d2 === 0) {
            const direction = coincidentPushDirection(i, j, isFarPoint(px, py, state.map.width, state.map.height));
            const step = axisStep(direction, minDistance >> SEPARATION_SHIFT);
            pairX = DIR_DX[direction] * step;
            pairY = DIR_DY[direction] * step;
          } else {
            // d2 < (2 * MAX_RADIUS)^2 = 2^30, inside the range of isqrtSmall.
            const distance = isqrtSmall(d2);
            const amount = (minDistance - distance) >> SEPARATION_SHIFT;
            pairX = divTrunc(dx * amount, distance);
            pairY = divTrunc(dy * amount, distance);
          }
          pushX[i] += pairX;
          pushY[i] += pairY;
          pushX[j] -= pairX;
          pushY[j] -= pairY;
        }
      }
    }
  }
  for (let i = 0; i < highWater; i++) {
    // A unit holding position is not pushed; its neighbours still move away from it.
    if (alive[i] !== 1 || types.isStructure[typeIndex[i]] === 1 || airState[i] === AIR_DOCKED || state.order[i] === ORDER_HOLD) continue;
    deltaX[i] += clampPush(pushX[i]);
    deltaY[i] += clampPush(pushY[i]);
  }
}

/**
 * Units on the same point split in opposite directions; the lower index i of the pair (i, j)
 * gets this one. On the far half of the map the direction turns by half a turn (+4), so the
 * same pair at the half-turned point splits the half-turned way.
 */
function coincidentPushDirection(low: number, high: number, farHalf: boolean): number {
  return (low * 5 + high * 3 + (farHalf ? 4 : 0)) & 7;
}
function clampPush(push: number): number {
  return Math.max(-SEPARATION_MAX_PUSH, Math.min(SEPARATION_MAX_PUSH, push));
}

function applyMoves(state: WorldState): void {
  const { alive, x, y, deltaX, deltaY, ground, types, typeIndex } = state;
  const lengthX = state.map.width << FP_SHIFT;
  const lengthY = state.map.height << FP_SHIFT;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1) continue;
    const dx = deltaX[i];
    const dy = deltaY[i];
    if (dx === 0 && dy === 0) continue;
    if (types.isAir[typeIndex[i]] === 1) {
      // The air layer: any point strictly inside the map, each axis on its own.
      if (x[i] + dx > 0 && x[i] + dx < lengthX) x[i] += dx;
      if (y[i] + dy > 0 && y[i] + dy < lengthY) y[i] += dy;
      continue;
    }
    const kind = slideKind(ground, x[i], y[i], dx, dy);
    if (kind === SLIDE_BOTH || kind === SLIDE_X) x[i] += dx;
    if (kind === SLIDE_BOTH || kind === SLIDE_Y) y[i] += dy;
  }
}

/**
 * Which part of the move (dx, dy) from (x, y) is allowed: all of it, else the larger axis
 * alone, else the other axis alone (sliding along a wall), else nothing.
 */
function slideKind(map: MapData, x: number, y: number, dx: number, dy: number): number {
  if (canOccupy(map, x, y, x + dx, y + dy)) return SLIDE_BOTH;
  const xFirst = Math.abs(dx) >= Math.abs(dy);
  if (xFirst && dx !== 0 && canOccupy(map, x, y, x + dx, y)) return SLIDE_X;
  if (dy !== 0 && canOccupy(map, x, y, x, y + dy)) return SLIDE_Y;
  if (!xFirst && dx !== 0 && canOccupy(map, x, y, x + dx, y)) return SLIDE_X;
  return SLIDE_NONE;
}

/**
 * A unit may move from one point to another if the destination is strictly inside the map and
 * on a tile that is not blocked, and a diagonal tile change does not cut past a blocked corner.
 * Moves are shorter than one tile per axis, so only these tiles can be crossed. Both map edges
 * are outside and tiles come from axisTile, so the test is point-symmetric.
 */
function canOccupy(map: MapData, fromX: number, fromY: number, toX: number, toY: number): boolean {
  const { width, height, passable } = map;
  if (toX <= 0 || toY <= 0 || toX >= width << FP_SHIFT || toY >= height << FP_SHIFT) return false;
  const toTileX = axisTile(toX, width, toY, height);
  const toTileY = axisTile(toY, height, toX, width);
  if (passable[toTileY * width + toTileX] !== 1) return false;
  const fromTileX = axisTile(fromX, width, fromY, height);
  const fromTileY = axisTile(fromY, height, fromX, width);
  if (fromTileX === toTileX || fromTileY === toTileY) return true;
  return passable[fromTileY * width + toTileX] === 1 && passable[toTileY * width + fromTileX] === 1;
}
