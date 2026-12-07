// Mock unit feed for the render benchmark (docs/spike/render-spec.md, section 5 "Mock feed").
//
// Two armies are split into formation blocks. Block p of player 0 and block p of player 1 form a pair
// that shares one lane: they march from opposite sides of the map, meet in the middle and then sway
// back and forth together, so the scene never becomes static. Pairs fill the front rank lane by lane,
// further pairs wait in ranks behind it. Each unit follows its slot in its block, picks targets in the
// paired enemy block and fights when one is in range.
//
// Angle convention (facing, aim): radians around Y, atan2(dz, dx), so 0 points to +x and PI/2 to +z, as in the
// simulation (src/sim/directions.ts) and the unit parts.
import type { BenchOptions, UnitFeed } from '../types.ts';
import {
  KIND_INFANTRY_RIFLE,
  KIND_INFANTRY_ROCKET,
  KIND_VEHICLE_SCOUT,
  KIND_VEHICLE_TANK,
  MAP_SIZE,
  UNIT_STATE_ATTACKING,
  UNIT_STATE_IDLE,
  UNIT_STATE_MOVING,
} from '../types.ts';
import { createRng } from './rng.ts';
import type { Rng } from './rng.ts';

const TICK_MS = 1000 / 30;
const TICK_S = 1 / 30;
/** After a long stall (hidden tab, debugger) the feed skips time instead of running a burst of ticks. */
const MAX_TICKS_PER_UPDATE = 8;

const CENTER = MAP_SIZE / 2;
const MAP_EDGE = 8;
const MAP_MIN = MAP_EDGE;
const MAP_MAX = MAP_SIZE - MAP_EDGE;

const BLOCK_CAPACITY = 16;
const BLOCK_COLUMNS = 4;
const INFANTRY_SPACING = 2.4;
const VEHICLE_SPACING = 3.4;
/** Random offset of a unit from its slot, as a fraction of the slot spacing. */
const SLOT_JITTER = 0.35;

const MAX_LANES = 8;
const LANE_SPAN = 160;
const MAX_LANE_SPACING = 24;
const RANK_DEPTH = 18;

/** Short march: the armies meet after about 8 s, so most of a benchmark run (5 s warm-up first) has combat. */
const MARCH_DISTANCE = 24;
const MARCH_SECONDS = 6;
/** Half the distance between two paired blocks: base value and sway amplitude. */
const CONTACT_GAP = 5;
const CONTACT_SWAY = 3;
const LINE_SWAY_X = 6;
const LINE_SWAY_Z = 5;
const UNIT_WOBBLE = 0.7;

const TYPE_INFANTRY = 0;
const TYPE_VEHICLE = 1;
/** The two kinds of each type, used in turn so that both kinds appear in every block. */
const KINDS_OF_TYPE = [
  [KIND_INFANTRY_RIFLE, KIND_INFANTRY_ROCKET],
  [KIND_VEHICLE_SCOUT, KIND_VEHICLE_TANK],
];

/** Per-kind tables, indexed by KIND_*. */
const SPEED = [3, 2.6, 7, 4.5]; // tiles per second
const TURN_RATE = [6, 6, 3.5, 2.2]; // radians per second, hull or body
const RANGE = [10, 12, 14, 16]; // tiles
const AIM_RATE = 6; // radians per second, turret or weapon
const ATTACK_SPEED_FACTOR = 0.4;
const MOVING_MIN_SPEED = 0.3; // tiles per second

const RETARGET_TICKS = 10;
const TARGET_SAMPLES = 3;

const HP_MAX = 255;
const HP_REINFORCE_BELOW = 20;
const HP_DAMAGE_MAX_PER_TICK = 16 * TICK_S;
const HP_REGEN_PER_TICK = 1.5 * TICK_S;
const HP_FULL_SHARE_AT_START = 0.3;
const HP_MIN_AT_START = 60;

type Layout = {
  pairCount: number;
  /** Per pair. */
  laneZ: Float32Array;
  rank: Uint8Array;
  phase: Float32Array; // 3 per pair
  /** Per block, block = owner * pairCount + pair. */
  blockStart: Int32Array;
  blockSize: Int32Array;
  /** Per unit. */
  unitPair: Int32Array;
  slotBack: Float32Array;
  slotSide: Float32Array;
  unitPhase: Float32Array;
};

type Split = { infantry: [number, number]; vehicles: [number, number] };

export function createMockFeed(options: BenchOptions): UnitFeed {
  const units = options.units;
  if (!Number.isInteger(units) || units < 0) throw new Error(`units must be a non-negative integer, got ${units}`);
  if (!(options.infantryShare >= 0 && options.infantryShare <= 1)) {
    throw new Error(`infantryShare must be in [0, 1], got ${options.infantryShare}`);
  }

  const rng = createRng(options.seed);
  const kind = new Uint8Array(units);
  const owner = new Uint8Array(units);
  const layout = buildLayout(splitArmies(units, options.infantryShare), kind, owner, rng);

  const state = new Uint8Array(units);
  const hp = new Uint8Array(units);
  const hpValue = new Float32Array(units);
  const prevX = new Float32Array(units);
  const prevZ = new Float32Array(units);
  const x = new Float32Array(units);
  const z = new Float32Array(units);
  const facing = new Float32Array(units);
  const aim = new Float32Array(units);
  const target = new Int32Array(units).fill(-1);
  const blockX = new Float32Array(2 * layout.pairCount);
  const blockZ = new Float32Array(2 * layout.pairCount);

  let tick = 0;
  let lastMs = -1;
  let accumulatedMs = 0;

  function placeBlocks(timeS: number): void {
    const settle = smoothstep(timeS / MARCH_SECONDS);
    for (let p = 0; p < layout.pairCount; p++) {
      const rankOffset = layout.rank[p] * RANK_DEPTH;
      const gap = CONTACT_GAP + CONTACT_SWAY * Math.sin(0.35 * timeS + layout.phase[3 * p]);
      const lineX = LINE_SWAY_X * Math.sin(0.09 * timeS + layout.phase[3 * p + 1]);
      const lineZ = LINE_SWAY_Z * Math.sin(0.13 * timeS + layout.phase[3 * p + 2]);
      for (let o = 0; o < 2; o++) {
        const side = o === 0 ? -1 : 1;
        const holdX = CENTER + side * (gap + rankOffset) + lineX;
        const startX = clamp(CENTER + side * (CONTACT_GAP + rankOffset + MARCH_DISTANCE), MAP_MIN, MAP_MAX);
        blockX[o * layout.pairCount + p] = startX + (holdX - startX) * settle;
        blockZ[o * layout.pairCount + p] = layout.laneZ[p] + lineZ * settle;
      }
    }
  }

  function slotX(i: number, timeS: number): number {
    const side = owner[i] === 0 ? -1 : 1;
    const wobble = UNIT_WOBBLE * Math.sin(0.6 * timeS + layout.unitPhase[i]);
    return clamp(blockX[owner[i] * layout.pairCount + layout.unitPair[i]] + side * layout.slotBack[i] + wobble, MAP_MIN, MAP_MAX);
  }

  function slotZ(i: number, timeS: number): number {
    const wobble = UNIT_WOBBLE * Math.cos(0.45 * timeS + 1.3 * layout.unitPhase[i]);
    return clamp(blockZ[owner[i] * layout.pairCount + layout.unitPair[i]] + layout.slotSide[i] + wobble, MAP_MIN, MAP_MAX);
  }

  function distanceSq(a: number, b: number): number {
    const dx = x[b] - x[a];
    const dz = z[b] - z[a];
    return dx * dx + dz * dz;
  }

  /** Keeps the current target unless a sampled member of the paired enemy block is closer. */
  function pickTarget(i: number): void {
    const enemyBlock = (1 - owner[i]) * layout.pairCount + layout.unitPair[i];
    const size = layout.blockSize[enemyBlock];
    if (size === 0) return;
    const start = layout.blockStart[enemyBlock];
    let best = target[i];
    let bestSq = best < 0 ? Infinity : distanceSq(i, best);
    for (let s = 0; s < TARGET_SAMPLES; s++) {
      const candidate = start + rng.int(size);
      const candidateSq = distanceSq(i, candidate);
      if (candidateSq < bestSq) {
        best = candidate;
        bestSq = candidateSq;
      }
    }
    target[i] = best;
  }

  function stepUnit(i: number, timeS: number): void {
    const k = kind[i];
    const t = target[i];
    const range = RANGE[k];
    const inRange = t >= 0 && distanceSq(i, t) <= range * range;

    const maxStep = SPEED[k] * TICK_S * (inRange ? ATTACK_SPEED_FACTOR : 1);
    let dx = slotX(i, timeS) - x[i];
    let dz = slotZ(i, timeS) - z[i];
    const distance = Math.hypot(dx, dz);
    if (distance > maxStep) {
      dx *= maxStep / distance;
      dz *= maxStep / distance;
    }
    x[i] += dx;
    z[i] += dz;
    const moved = Math.min(distance, maxStep);

    const aimGoal = inRange ? Math.atan2(z[t] - z[i], x[t] - x[i]) : facing[i];
    const isInfantry = k === KIND_INFANTRY_RIFLE || k === KIND_INFANTRY_ROCKET;
    if (inRange && isInfantry) {
      facing[i] = turnToward(facing[i], aimGoal, TURN_RATE[k] * TICK_S);
    } else if (moved > MOVING_MIN_SPEED * TICK_S) {
      facing[i] = turnToward(facing[i], Math.atan2(dz, dx), TURN_RATE[k] * TICK_S);
    }
    aim[i] = isInfantry ? facing[i] : turnToward(aim[i], aimGoal, AIM_RATE * TICK_S);

    if (inRange) state[i] = UNIT_STATE_ATTACKING;
    else state[i] = moved > MOVING_MIN_SPEED * TICK_S ? UNIT_STATE_MOVING : UNIT_STATE_IDLE;

    let health = inRange ? hpValue[i] - rng.next() * HP_DAMAGE_MAX_PER_TICK : hpValue[i] + HP_REGEN_PER_TICK;
    if (health < HP_REINFORCE_BELOW) health = HP_MAX;
    hpValue[i] = Math.min(health, HP_MAX);
    hp[i] = Math.round(hpValue[i]);
  }

  function step(): void {
    tick++;
    const timeS = tick * TICK_S;
    placeBlocks(timeS);
    prevX.set(x);
    prevZ.set(z);
    for (let i = 0; i < units; i++) {
      if ((tick + i) % RETARGET_TICKS === 0) pickTarget(i);
      stepUnit(i, timeS);
    }
  }

  function initialise(): void {
    placeBlocks(0);
    for (let i = 0; i < units; i++) {
      x[i] = slotX(i, 0);
      z[i] = slotZ(i, 0);
      facing[i] = owner[i] === 0 ? 0 : Math.PI;
      aim[i] = facing[i];
      hpValue[i] = rng.next() < HP_FULL_SHARE_AT_START ? HP_MAX : HP_MIN_AT_START + rng.int(HP_MAX - HP_MIN_AT_START);
      hp[i] = hpValue[i];
      pickTarget(i);
    }
    prevX.set(x);
    prevZ.set(z);
  }

  function update(nowMs: number): number {
    if (lastMs < 0) {
      lastMs = nowMs;
      return 0;
    }
    accumulatedMs += Math.max(0, nowMs - lastMs);
    lastMs = nowMs;
    let ticks = 0;
    while (accumulatedMs >= TICK_MS && ticks < MAX_TICKS_PER_UPDATE) {
      step();
      accumulatedMs -= TICK_MS;
      ticks++;
    }
    if (accumulatedMs >= TICK_MS) accumulatedMs %= TICK_MS;
    return accumulatedMs / TICK_MS;
  }

  initialise();
  return { capacity: units, count: units, kind, owner, state, hp, prevX, prevZ, x, z, facing, aim, update };
}

/** Infantry and vehicle counts per owner. Totals of the two owners differ by at most one. */
function splitArmies(units: number, infantryShare: number): Split {
  const infantry = Math.round(units * infantryShare);
  const vehicles = units - infantry;
  const infantryFirst = Math.ceil(infantry / 2);
  const vehiclesFirst = infantry % 2 === 1 ? Math.floor(vehicles / 2) : Math.ceil(vehicles / 2);
  return {
    infantry: [infantryFirst, infantry - infantryFirst],
    vehicles: [vehiclesFirst, vehicles - vehiclesFirst],
  };
}

/** Assigns every unit a kind, an owner, a block and a slot. Units of one block get contiguous indices. */
function buildLayout(split: Split, kind: Uint8Array, owner: Uint8Array, rng: Rng): Layout {
  const infantryBlocks = Math.ceil(Math.max(split.infantry[0], split.infantry[1]) / BLOCK_CAPACITY);
  const vehicleBlocks = Math.ceil(Math.max(split.vehicles[0], split.vehicles[1]) / BLOCK_CAPACITY);
  const pairCount = infantryBlocks + vehicleBlocks;
  const lanes = Math.min(pairCount, MAX_LANES);
  const laneSpacing = lanes > 1 ? Math.min(MAX_LANE_SPACING, LANE_SPAN / (lanes - 1)) : 0;
  const units = kind.length;

  const layout: Layout = {
    pairCount,
    laneZ: new Float32Array(pairCount),
    rank: new Uint8Array(pairCount),
    phase: new Float32Array(3 * pairCount),
    blockStart: new Int32Array(2 * pairCount),
    blockSize: new Int32Array(2 * pairCount),
    unitPair: new Int32Array(units),
    slotBack: new Float32Array(units),
    slotSide: new Float32Array(units),
    unitPhase: new Float32Array(units),
  };

  // Next block index and next unit index within each (owner, type), used to spread units and alternate kinds.
  const blockOfType = [0, 0];
  const unitOfType = [
    [0, 0],
    [0, 0],
  ];
  let next = 0;
  for (let p = 0; p < pairCount; p++) {
    layout.laneZ[p] = CENTER + ((p % lanes) - (lanes - 1) / 2) * laneSpacing;
    layout.rank[p] = Math.floor(p / lanes);
    for (let n = 0; n < 3; n++) layout.phase[3 * p + n] = rng.next() * 2 * Math.PI;

    const type = spreadsVehicle(p, pairCount, vehicleBlocks) ? TYPE_VEHICLE : TYPE_INFANTRY;
    const typeBlocks = type === TYPE_VEHICLE ? vehicleBlocks : infantryBlocks;
    const block = blockOfType[type]++;
    for (let o = 0; o < 2; o++) {
      const total = type === TYPE_VEHICLE ? split.vehicles[o] : split.infantry[o];
      const size = Math.floor((total * (block + 1)) / typeBlocks) - Math.floor((total * block) / typeBlocks);
      layout.blockStart[o * pairCount + p] = next;
      layout.blockSize[o * pairCount + p] = size;
      for (let s = 0; s < size; s++, next++) {
        kind[next] = KINDS_OF_TYPE[type][unitOfType[o][type]++ % 2];
        owner[next] = o;
        placeInSlot(layout, next, p, s, type === TYPE_VEHICLE ? VEHICLE_SPACING : INFANTRY_SPACING, rng);
      }
    }
  }
  if (next !== units) throw new Error(`mock feed layout placed ${next} of ${units} units`);
  return layout;
}

/** Spreads vehicle blocks evenly among all pairs so that every rank mixes infantry and vehicles. */
function spreadsVehicle(pair: number, pairCount: number, vehicleBlocks: number): boolean {
  return Math.floor(((pair + 1) * vehicleBlocks) / pairCount) > Math.floor((pair * vehicleBlocks) / pairCount);
}

function placeInSlot(layout: Layout, unit: number, pair: number, slot: number, spacing: number, rng: Rng): void {
  const column = slot % BLOCK_COLUMNS;
  const row = Math.floor(slot / BLOCK_COLUMNS);
  const jitter = SLOT_JITTER * spacing;
  layout.unitPair[unit] = pair;
  layout.slotBack[unit] = row * spacing + (rng.next() * 2 - 1) * jitter;
  layout.slotSide[unit] = (column - (BLOCK_COLUMNS - 1) / 2) * spacing + (rng.next() * 2 - 1) * jitter;
  layout.unitPhase[unit] = rng.next() * 2 * Math.PI;
}

function clamp(value: number, min: number, max: number): number {
  return value < min ? min : value > max ? max : value;
}

function smoothstep(t: number): number {
  const c = clamp(t, 0, 1);
  return c * c * (3 - 2 * c);
}

function wrapAngle(angle: number): number {
  const turn = 2 * Math.PI;
  return angle - turn * Math.floor((angle + Math.PI) / turn);
}

function turnToward(current: number, goal: number, maxStep: number): number {
  const diff = wrapAngle(goal - current);
  if (Math.abs(diff) <= maxStep) return wrapAngle(goal);
  return wrapAngle(current + Math.sign(diff) * maxStep);
}
