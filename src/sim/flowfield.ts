// Flow fields: one per goal tile, built by a bucket-queue Dijkstra (costs 10 straight, 14
// diagonal) and cached with least-recently-used eviction of fields that no unit uses.
import { FLOW_CACHE_SIZE } from './constants.ts';
import { DIR_COST, DIR_DX, DIR_DY, DIRECTION_COUNT, NO_PATH, isDiagonal } from './directions.ts';
import { isFarTile } from './symmetry.ts';
import type { MapData } from './types.ts';

// Ring size of the bucket queue: larger than the largest step cost (14).
const BUCKET_COUNT = 16;
const BUCKET_MASK = BUCKET_COUNT - 1;
const NONE = -1;
const UNSEEN = 0;
const QUEUED = 1;
const SETTLED = 2;

export type FlowCache = {
  /** Per slot: the goal tile of the field (always passable), or NONE for a forgotten field. */
  readonly goalTiles: number[];
  /** Per slot: one direction (0 to 7) per tile toward the goal; NO_PATH at the goal and where unreachable. */
  readonly directions: Uint8Array[];
  /** Per slot: value of `useClock` when a command last used the field. */
  readonly lastUse: number[];
  /** Per slot: number of units whose order uses the field. */
  readonly refs: number[];
  useClock: number;
  /** Per tile: bit d is set when a step in direction d is allowed (see canStep). */
  readonly stepMask: Uint8Array;
  /** Per direction: tile index offset of one step. */
  readonly stepOffset: Int32Array;
  // Scratch for building, shared by all fields.
  readonly cost: Int32Array;
  readonly mark: Uint8Array;
  readonly next: Int32Array;
  readonly prev: Int32Array;
  readonly bucketHead: Int32Array;
};

export function createFlowCache(map: MapData): FlowCache {
  const tiles = map.width * map.height;
  return {
    goalTiles: [],
    directions: [],
    lastUse: [],
    refs: [],
    useClock: 0,
    stepMask: buildStepMask(map),
    stepOffset: Int32Array.from(DIR_DX, (dx, d) => DIR_DY[d] * map.width + dx),
    cost: new Int32Array(tiles),
    mark: new Uint8Array(tiles),
    next: new Int32Array(tiles),
    prev: new Int32Array(tiles),
    bucketHead: new Int32Array(BUCKET_COUNT),
  };
}

/**
 * The tile itself if passable, otherwise the nearest passable tile by square rings
 * (Chebyshev distance); ties go to the lowest tile index when `tile` is on the near half of
 * the map and to the highest on the far half (isFarTile), so the rule commutes with a half turn.
 */
export function resolveGoalTile(map: MapData, tile: number): number {
  const { width, height, passable } = map;
  if (passable[tile] === 1) return tile;
  const tx = tile % width;
  const ty = Math.floor(tile / width);
  const maxRing = Math.max(width, height);
  const farHalf = isFarTile(tile, width * height);
  for (let ring = 1; ring < maxRing; ring++) {
    // Scanning rows top to bottom and columns left to right meets tiles by ascending index:
    // the near half keeps the first passable tile of the ring, the far half the last.
    let found = -1;
    for (let y = ty - ring; y <= ty + ring; y++) {
      if (y < 0 || y >= height) continue;
      const fullRow = y === ty - ring || y === ty + ring;
      const step = fullRow ? 1 : 2 * ring;
      for (let x = tx - ring; x <= tx + ring; x += step) {
        if (x < 0 || x >= width || passable[y * width + x] !== 1) continue;
        if (!farHalf) return y * width + x;
        found = y * width + x;
      }
    }
    if (found !== -1) return found;
  }
  throw new Error('resolveGoalTile: the map has no passable tile');
}

/** Slot of the field toward `goalTile` (passable), building it if needed. Marks it as used. */
export function acquireField(cache: FlowCache, goalTile: number): number {
  cache.useClock += 1;
  let slot = cache.goalTiles.indexOf(goalTile);
  if (slot === NONE) {
    slot = chooseSlot(cache);
    cache.goalTiles[slot] = goalTile;
    buildField(cache, goalTile, cache.directions[slot]);
  }
  cache.lastUse[slot] = cache.useClock;
  return slot;
}

export function addFieldRef(cache: FlowCache, slot: number): void {
  cache.refs[slot] += 1;
}

export function releaseFieldRef(cache: FlowCache, slot: number): void {
  if (cache.refs[slot] <= 0) throw new Error(`releaseFieldRef: flow field slot ${slot} has no reference`);
  cache.refs[slot] -= 1;
}

/**
 * Recomputes the allowed steps of the tiles in [x0, x1] x [y0, y1] and of their neighbours,
 * after the passable tiles of `map` changed inside that rectangle.
 */
export function updateStepMask(cache: FlowCache, map: MapData, x0: number, y0: number, x1: number, y1: number): void {
  const fromX = Math.max(0, x0 - 1);
  const toX = Math.min(map.width - 1, x1 + 1);
  const toY = Math.min(map.height - 1, y1 + 1);
  for (let ty = Math.max(0, y0 - 1); ty <= toY; ty++) {
    for (let tx = fromX; tx <= toX; tx++) cache.stepMask[ty * map.width + tx] = stepBits(map, tx, ty);
  }
}

/**
 * After a change of the step mask: rebuilds every field that an order uses and forgets the
 * others, so that they are built again with the new mask when a command next asks for them.
 */
export function rebuildFieldsInUse(cache: FlowCache): void {
  for (let slot = 0; slot < cache.goalTiles.length; slot++) {
    if (cache.refs[slot] > 0) {
      buildField(cache, cache.goalTiles[slot], cache.directions[slot]);
    } else {
      cache.goalTiles[slot] = NONE;
      cache.lastUse[slot] = 0;
    }
  }
}

/**
 * A forgotten slot if there is one (the lowest); else a new slot while the cache holds fewer
 * than FLOW_CACHE_SIZE fields; otherwise the least recently used field that no unit uses.
 * When every field is in use the cache grows, because evicting a field that units still
 * follow would leave them without directions.
 */
function chooseSlot(cache: FlowCache): number {
  const forgotten = cache.goalTiles.indexOf(NONE);
  if (forgotten !== NONE) return forgotten;
  const slots = cache.goalTiles.length;
  if (slots >= FLOW_CACHE_SIZE) {
    let victim = NONE;
    for (let s = 0; s < slots; s++) {
      if (cache.refs[s] === 0 && (victim === NONE || cache.lastUse[s] < cache.lastUse[victim])) victim = s;
    }
    if (victim !== NONE) return victim;
  }
  cache.goalTiles.push(NONE);
  cache.directions.push(new Uint8Array(cache.cost.length));
  cache.lastUse.push(0);
  cache.refs.push(0);
  return slots;
}

/** The allowed steps of every tile; updateStepMask keeps them current when tiles get blocked or free. */
function buildStepMask(map: MapData): Uint8Array {
  const mask = new Uint8Array(map.width * map.height);
  for (let ty = 0; ty < map.height; ty++) {
    for (let tx = 0; tx < map.width; tx++) mask[ty * map.width + tx] = stepBits(map, tx, ty);
  }
  return mask;
}

function stepBits(map: MapData, x: number, y: number): number {
  let bits = 0;
  for (let d = 0; d < DIRECTION_COUNT; d++) {
    if (canStep(map, x, y, d)) bits |= 1 << d;
  }
  return bits;
}

/** Moving from (x, y) along `direction` stays on the map, enters a passable tile and cuts no corner. */
function canStep(map: MapData, x: number, y: number, direction: number): boolean {
  const { width, height, passable } = map;
  const nx = x + DIR_DX[direction];
  const ny = y + DIR_DY[direction];
  if (nx < 0 || ny < 0 || nx >= width || ny >= height) return false;
  if (passable[ny * width + nx] !== 1) return false;
  if (!isDiagonal(direction)) return true;
  return passable[y * width + nx] === 1 && passable[ny * width + x] === 1;
}

function buildField(cache: FlowCache, goalTile: number, out: Uint8Array): void {
  computeCosts(cache, goalTile);
  writeDirections(cache, goalTile, out);
}

function computeCosts(cache: FlowCache, goalTile: number): void {
  const { cost, mark, bucketHead, stepMask, stepOffset } = cache;
  mark.fill(UNSEEN);
  bucketHead.fill(NONE);
  cost[goalTile] = 0;
  mark[goalTile] = QUEUED;
  linkTile(cache, goalTile, 0);
  let queued = 1;
  for (let current = 0; queued > 0; current++) {
    const bucket = current & BUCKET_MASK;
    while (bucketHead[bucket] !== NONE) {
      const tile = bucketHead[bucket];
      unlinkTile(cache, tile, bucket);
      queued -= 1;
      mark[tile] = SETTLED;
      const steps = stepMask[tile];
      for (let d = 0; d < DIRECTION_COUNT; d++) {
        if ((steps & (1 << d)) === 0) continue;
        const neighbor = tile + stepOffset[d];
        if (mark[neighbor] === SETTLED) continue;
        const candidate = current + DIR_COST[d];
        if (mark[neighbor] === QUEUED) {
          if (candidate >= cost[neighbor]) continue;
          unlinkTile(cache, neighbor, cost[neighbor] & BUCKET_MASK);
        } else {
          mark[neighbor] = QUEUED;
          queued += 1;
        }
        cost[neighbor] = candidate;
        linkTile(cache, neighbor, candidate & BUCKET_MASK);
      }
    }
  }
}

/**
 * Each reachable tile points to the neighbor with the lowest cost-to-goal plus step cost. Ties
 * go to the first direction counted from 0 when the goal is on the near half of the map and
 * from 4 when it is on the far half (isFarTile), so the field toward the half-turned goal is
 * the half-turned field.
 */
function writeDirections(cache: FlowCache, goalTile: number, out: Uint8Array): void {
  const { cost, mark, stepMask, stepOffset } = cache;
  const firstDirection = isFarTile(goalTile, out.length) ? DIRECTION_COUNT >> 1 : 0;
  for (let tile = 0; tile < out.length; tile++) {
    if (mark[tile] !== SETTLED || tile === goalTile) {
      out[tile] = NO_PATH;
      continue;
    }
    const steps = stepMask[tile];
    let best = NO_PATH;
    let bestCost = 0;
    for (let k = 0; k < DIRECTION_COUNT; k++) {
      const d = (k + firstDirection) & (DIRECTION_COUNT - 1);
      if ((steps & (1 << d)) === 0) continue;
      const total = cost[tile + stepOffset[d]] + DIR_COST[d];
      if (best === NO_PATH || total < bestCost) {
        best = d;
        bestCost = total;
      }
    }
    out[tile] = best;
  }
}

function linkTile(cache: FlowCache, tile: number, bucket: number): void {
  const { next, prev, bucketHead } = cache;
  const head = bucketHead[bucket];
  next[tile] = head;
  prev[tile] = NONE;
  if (head !== NONE) prev[head] = tile;
  bucketHead[bucket] = tile;
}

function unlinkTile(cache: FlowCache, tile: number, bucket: number): void {
  const { next, prev, bucketHead } = cache;
  if (prev[tile] !== NONE) next[prev[tile]] = next[tile];
  else bucketHead[bucket] = next[tile];
  if (next[tile] !== NONE) prev[next[tile]] = prev[tile];
}
