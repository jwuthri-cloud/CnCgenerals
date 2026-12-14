// Harvesters (match contract, section 4.7): the automatic gather cycle, tick step 4.
import {
  BOOST_HARVEST,
  FP_ONE,
  FP_SHIFT,
  HARVEST_ARRIVE_RADIUS,
  HARVEST_COMMANDED,
  HARVEST_GATHER,
  HARVEST_REACH,
  HARVEST_RETRY_INTERVAL,
  HARVEST_RETURN_WAIT,
  HARVEST_SEEK,
  HARVEST_SEEK_WAIT,
  HARVEST_TO_DOCK,
  HARVEST_TO_NODE,
  INT32_MAX,
  NO_ENTITY,
  NO_NODE,
  NO_TILE,
  ORDER_MOVE,
  ORDER_NONE,
} from './constants.ts';
import { acquireField } from './flowfield.ts';
import { distSq } from './intmath.ts';
import { isCompleteStructure, nearestRingTile } from './structures.ts';
import { isFarPoint } from './symmetry.ts';
import { boostOf, deliveryOf } from './upgrades.ts';
import { setOrder, tileOf } from './world.ts';
import type { WorldState } from './world.ts';

const HALF_TILE = FP_ONE >> 1;

/** Runs the cycle of every harvester, by ascending entity index. */
export function advanceHarvesters(state: WorldState): void {
  if (!state.types.anyHarvester) return;
  const { alive, typeIndex, types, order, harvestState } = state;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1 || types.isHarvester[typeIndex[i]] !== 1) continue;
    const orderEnded = order[i] === ORDER_NONE;
    switch (harvestState[i]) {
      case HARVEST_SEEK:
        seek(state, i);
        break;
      case HARVEST_SEEK_WAIT:
        if (isRetryTick(state, i)) seek(state, i);
        break;
      case HARVEST_TO_NODE:
        if (orderEnded) arriveAtNode(state, i);
        break;
      case HARVEST_GATHER:
        gather(state, i);
        break;
      case HARVEST_RETURN_WAIT:
        if (isRetryTick(state, i)) startReturn(state, i);
        break;
      case HARVEST_TO_DOCK:
        if (orderEnded) arriveAtDock(state, i);
        break;
      case HARVEST_COMMANDED:
        if (orderEnded) seek(state, i);
        break;
      default:
        throw new Error(`harvester ${i} has an unknown state ${harvestState[i]}`);
    }
  }
}

/** A player's command replaces the automatic order; the harvester seeks again when it ends. */
export function takeHarvesterCommand(state: WorldState, i: number): void {
  state.harvestState[i] = HARVEST_COMMANDED;
  state.harvestTimer[i] = 0;
  state.harvestNode[i] = NO_NODE;
  state.harvestDock[i] = NO_ENTITY;
}

function isRetryTick(state: WorldState, i: number): boolean {
  return (i + state.tick) % HARVEST_RETRY_INTERVAL === 0;
}

function capacityOf(state: WorldState, i: number): number {
  return state.types.harvestCapacity[state.typeIndex[i]];
}

/** Seek: a full harvester returns; else it moves to the nearest node with credits, or waits. */
function seek(state: WorldState, i: number): void {
  if (state.cargo[i] >= capacityOf(state, i)) {
    startReturn(state, i);
    return;
  }
  const node = nearestNode(state, i);
  if (node === NO_NODE) {
    state.harvestState[i] = HARVEST_SEEK_WAIT;
    return;
  }
  state.harvestNode[i] = node;
  state.harvestState[i] = HARVEST_TO_NODE;
  moveTo(state, i, tileCentre(state.resourceTileX[node]), tileCentre(state.resourceTileY[node]));
}

/** To node, after the move ended: gather when close to a node that still has credits, else seek. */
function arriveAtNode(state: WorldState, i: number): void {
  const node = state.harvestNode[i];
  const d = distSq(state.x[i], state.y[i], tileCentre(state.resourceTileX[node]), tileCentre(state.resourceTileY[node]));
  if (d <= HARVEST_REACH * HARVEST_REACH && state.resourceAmount[node] > 0) {
    state.harvestState[i] = HARVEST_GATHER;
    state.harvestTimer[i] = state.types.gatherTicks[state.typeIndex[i]];
    return;
  }
  state.harvestNode[i] = NO_NODE;
  seek(state, i);
}

/**
 * Gather: when the timer reaches 0, take what fits from the node, then return or seek. A harvest
 * boost (rank powers, section 3.4) of N percent counts the timer down 1 + N / 100 ticks per tick.
 */
function gather(state: WorldState, i: number): void {
  state.harvestTimer[i] -= 1 + Math.trunc(boostOf(state, state.owner[i], BOOST_HARVEST) / 100);
  if (state.harvestTimer[i] > 0) return;
  const node = state.harvestNode[i];
  const taken = Math.min(capacityOf(state, i) - state.cargo[i], state.resourceAmount[node]);
  state.resourceAmount[node] -= taken;
  state.cargo[i] += taken;
  state.harvestNode[i] = NO_NODE;
  if (state.cargo[i] > 0) startReturn(state, i);
  else seek(state, i);
}

/** Return: move to the dock tile of the nearest complete drop-off of the owner, or wait. */
function startReturn(state: WorldState, i: number): void {
  const dropOff = nearestDropOff(state, i);
  const dock = dropOff === NO_ENTITY ? NO_TILE : nearestRingTile(state, dropOff, 1, state.x[i], state.y[i]);
  if (dock === NO_TILE) {
    state.harvestState[i] = HARVEST_RETURN_WAIT;
    return;
  }
  const width = state.ground.width;
  state.harvestDock[i] = dropOff;
  state.harvestState[i] = HARVEST_TO_DOCK;
  moveTo(state, i, tileCentre(dock % width), tileCentre(Math.floor(dock / width)));
}

/**
 * Return, after the move ended: unload when close to a drop-off that is still complete; then seek.
 * "Close" is `radius + HARVEST_REACH` per axis from the structure's centre (a square, not a
 * circle): a move that ends within one tile of any dock tile always lands inside it, also near
 * a corner of a large footprint, where a circle of that radius would miss the dock tile itself.
 */
function arriveAtDock(state: WorldState, i: number): void {
  const dropOff = state.harvestDock[i];
  if (dropOff !== NO_ENTITY && isOwnDropOff(state, i, dropOff)) {
    const reach = state.types.radius[state.typeIndex[dropOff]] + HARVEST_REACH;
    if (Math.abs(state.x[i] - state.x[dropOff]) <= reach && Math.abs(state.y[i] - state.y[dropOff]) <= reach) {
      const player = state.owner[i];
      // Credits are 32-bit: they stop at the largest value instead of wrapping.
      state.credits[player] = Math.min(INT32_MAX, state.credits[player] + deliveryOf(state, player, state.cargo[i]));
      state.cargo[i] = 0;
    }
  }
  state.harvestDock[i] = NO_ENTITY;
  seek(state, i);
}

function isOwnDropOff(state: WorldState, i: number, s: number): boolean {
  return isCompleteStructure(state, s) && state.types.isDropOff[state.typeIndex[s]] === 1 && state.owner[s] === state.owner[i];
}

/**
 * Nearest node with credits left, from the harvester to the node's tile centre. Ties go to the
 * node on the lower tile index when the harvester is on the near half of the map and on the
 * higher one on the far half (isFarPoint); node list order plays no part.
 */
function nearestNode(state: WorldState, i: number): number {
  const { resourceTileX, resourceTileY, resourceAmount } = state;
  const { width, height } = state.map;
  const farHalf = isFarPoint(state.x[i], state.y[i], width, height);
  let best = NO_NODE;
  let bestDistSq = 0;
  let bestTile = 0;
  for (let n = 0; n < state.resourceCount; n++) {
    if (resourceAmount[n] <= 0) continue;
    const d = distSq(state.x[i], state.y[i], tileCentre(resourceTileX[n]), tileCentre(resourceTileY[n]));
    const tile = resourceTileY[n] * width + resourceTileX[n];
    if (best === NO_NODE || d < bestDistSq || (d === bestDistSq && (farHalf ? tile > bestTile : tile < bestTile))) {
      best = n;
      bestDistSq = d;
      bestTile = tile;
    }
  }
  return best;
}

/** Nearest complete drop-off structure of the harvester's owner (centre distance); ties to the lower index. */
function nearestDropOff(state: WorldState, i: number): number {
  let best = NO_ENTITY;
  let bestDistSq = 0;
  for (let s = 0; s < state.highWater; s++) {
    if (!isOwnDropOff(state, i, s)) continue;
    const d = distSq(state.x[i], state.y[i], state.x[s], state.y[s]);
    if (best === NO_ENTITY || d < bestDistSq) {
      best = s;
      bestDistSq = d;
    }
  }
  return best;
}

/** Fixed-point centre of a tile column or row. */
function tileCentre(tile: number): number {
  return (tile << FP_SHIFT) + HALF_TILE;
}

/** Orders a move to (x, y), the centre of a tile that is not blocked, with an arrival radius of 1 tile. */
function moveTo(state: WorldState, i: number, x: number, y: number): void {
  const slot = acquireField(state.flow, tileOf(state, x, y));
  setOrder(state, i, ORDER_MOVE, slot, x, y, HARVEST_ARRIVE_RADIUS);
}
