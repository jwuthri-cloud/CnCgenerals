// Read-only inspect functions of the simulation (play-spec section 5): buildRefusal and
// trainRefusal give each refusal of match-spec 4.4 and 4.5 in its order and agree with what the
// command then does; the queue and target readers. Hand-made worlds; no dependency on src/data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  FP_ONE,
  buildRefusal,
  createWorld,
  entityTarget,
  hashWorld,
  issueCommand,
  productionQueueEntry,
  productionQueueLength,
  productionTicksLeft,
  spawnStructure,
  spawnUnit,
  step,
  trainRefusal,
  type BuildRefusal,
  type MapData,
  type SimConfig,
  type TrainRefusal,
  type UnitTypeDef,
  type World,
} from '../src/sim/index.ts';

const TILE = FP_ONE;
const HALF = FP_ONE >> 1;
const MAP_SIDE = 24;

const T_HQ = 0; // 2 x 2, trains workers and soldiers
const T_BARRACKS = 1; // 2 x 2, requires an HQ, trains soldiers and elites
const T_LAB = 2; // 1 x 1, requires barracks
const T_MONUMENT = 3; // 1 x 1, no build block
const T_WORKER = 4; // 50 credits, 3 ticks
const T_SOLDIER = 5; // 40 credits, 2 ticks
const T_ELITE = 6; // 60 credits, 4 ticks, requires a lab
const T_GUNNER = 7; // armed, no build block

function structureType(id: string, footprint: number, produces: number[], build?: UnitTypeDef['build']): UnitTypeDef {
  const def: UnitTypeDef = {
    id,
    armorClass: 1,
    maxHp: 1000,
    radius: footprint * HALF,
    speed: 0,
    sight: 0,
    weapon: null,
    structure: { footprint, dropOff: false, produces },
  };
  if (build !== undefined) def.build = build;
  return def;
}

function unitType(id: string, cost: number, ticks: number, requires: number[]): UnitTypeDef {
  return { id, armorClass: 0, maxHp: 100, radius: TILE >> 2, speed: 64, sight: 0, weapon: null, build: { cost, ticks, requires } };
}

const UNIT_TYPES: readonly UnitTypeDef[] = [
  structureType('hq', 2, [T_WORKER, T_SOLDIER], { cost: 300, ticks: 10, requires: [] }),
  structureType('barracks', 2, [T_SOLDIER, T_ELITE], { cost: 200, ticks: 5, requires: [T_HQ] }),
  structureType('lab', 1, [], { cost: 100, ticks: 3, requires: [T_BARRACKS] }),
  structureType('monument', 1, []),
  unitType('worker', 50, 3, []),
  unitType('soldier', 40, 2, []),
  unitType('elite', 60, 4, [T_LAB]),
  {
    id: 'gunner',
    armorClass: 0,
    maxHp: 1000,
    radius: TILE >> 2,
    speed: 64,
    sight: 6 * TILE,
    weapon: { damage: 1, damageType: 0, targets: 3, range: 4 * TILE, cooldownTicks: 3 },
  },
];

function openMap(): MapData {
  return { width: MAP_SIDE, height: MAP_SIDE, passable: new Uint8Array(MAP_SIDE * MAP_SIDE).fill(1) };
}

function makeConfig(extra: Partial<SimConfig> = {}): SimConfig {
  return {
    seed: 5,
    map: openMap(),
    unitTypes: UNIT_TYPES,
    armorTable: [[100, 100]],
    playerTeams: [0, 1],
    startCredits: 1000,
    ...extra,
  };
}

/** Player 0: complete HQ at (2, 2); player 1: complete HQ at (18, 18). */
function twoBases(extra: Partial<SimConfig> = {}): { world: World; hq0: number; hq1: number } {
  const world = createWorld(makeConfig(extra));
  const hq0 = spawnStructure(world, T_HQ, 0, 2, 2);
  const hq1 = spawnStructure(world, T_HQ, 1, 18, 18);
  return { world, hq0, hq1 };
}

let nextSeq = 0;

/** buildRefusal gives `expected`; the build command then is rejected exactly when it is not null. */
function assertBuildAgrees(world: World, player: number, typeIndex: number, tileX: number, tileY: number, expected: BuildRefusal | null): void {
  assert.equal(buildRefusal(world, player, typeIndex, tileX, tileY), expected);
  const rejected = world.rejected[player];
  issueCommand(world, { tick: world.tick, player, seq: nextSeq++, type: 'build', typeIndex, tileX, tileY });
  step(world);
  assert.equal(world.rejected[player], rejected + (expected === null ? 0 : 1), `build refusal ${String(expected)}`);
}

/** trainRefusal gives `expected`; the train command then is rejected exactly when it is not null. */
function assertTrainAgrees(world: World, player: number, structure: number, typeIndex: number, expected: TrainRefusal | null): void {
  assert.equal(trainRefusal(world, player, structure, typeIndex), expected);
  const rejected = world.rejected[player];
  issueCommand(world, { tick: world.tick, player, seq: nextSeq++, type: 'train', structure, typeIndex });
  step(world);
  assert.equal(world.rejected[player], rejected + (expected === null ? 0 : 1), `train refusal ${String(expected)}`);
}

/** Player 1 loses its HQ, is defeated, and gets a complete HQ back, so that only check 1 fails. */
function defeatPlayerOne(world: World, hq1: number): number {
  world.hp[hq1] = 0;
  step(world);
  assert.equal(world.defeated[1], 1);
  return spawnStructure(world, T_HQ, 1, 18, 18);
}

// ------------------------------------------------------------ buildRefusal

test('buildRefusal: each check of section 4.4 in its order, in agreement with the command', () => {
  const { world, hq1 } = twoBases();
  defeatPlayerOne(world, hq1);
  // A defeated player is refused first, even for a type that is not buildable.
  assert.equal(buildRefusal(world, 1, T_MONUMENT, 6, 0), 'defeated');
  assertBuildAgrees(world, 1, T_HQ, 14, 18, 'defeated');
  // Check 2 comes before check 3 (requires) and 5 (placement).
  assertBuildAgrees(world, 0, T_WORKER, 6, 2, 'not-buildable');
  assertBuildAgrees(world, 0, T_MONUMENT, 6, 2, 'not-buildable');
  // Check 3 before check 5: (2, 2) overlaps the HQ, but the lab needs a barracks first.
  assertBuildAgrees(world, 0, T_LAB, 2, 2, 'requires');
  assertBuildAgrees(world, 0, T_BARRACKS, 2, 2, 'placement');
  assertBuildAgrees(world, 0, T_BARRACKS, 6, 2, null);
  assert.equal(world.credits[0], 800);
});

test('buildRefusal: credits come before placement, and a barracks under construction satisfies no requirement', () => {
  const { world } = twoBases({ startCredits: 250 });
  assertBuildAgrees(world, 0, T_BARRACKS, 6, 2, null);
  assert.equal(world.credits[0], 50);
  assertBuildAgrees(world, 0, T_LAB, 9, 2, 'requires');
  for (let k = 0; k < 4; k++) step(world);
  assert.equal(buildRefusal(world, 0, T_LAB, 9, 2), 'credits');
  assertBuildAgrees(world, 0, T_BARRACKS, 2, 2, 'credits');
});

test('buildRefusal: placement covers the map edge, units on the footprint and the build range', () => {
  const { world } = twoBases();
  spawnUnit(world, T_WORKER, 1, 6 * TILE + HALF, 6 * TILE + HALF);
  assert.equal(buildRefusal(world, 0, T_BARRACKS, MAP_SIDE - 1, 2), 'placement', 'footprint leaves the map');
  assert.equal(buildRefusal(world, 0, T_BARRACKS, 5, 5), 'placement', 'a unit stands on the footprint');
  assert.equal(buildRefusal(world, 0, T_BARRACKS, 16, 3), 'placement', 'out of build range');
  assertBuildAgrees(world, 0, T_BARRACKS, 16, 3, 'placement');
});

test('buildRefusal changes nothing: the world hash stays the same', () => {
  const { world, hq0 } = twoBases();
  const before = hashWorld(world);
  buildRefusal(world, 0, T_BARRACKS, 6, 2);
  trainRefusal(world, 0, hq0, T_SOLDIER);
  entityTarget(world, hq0);
  productionTicksLeft(world, hq0);
  assert.equal(hashWorld(world), before);
});

test('buildRefusal validates its arguments like issueCommand', () => {
  const { world } = twoBases();
  assert.throws(() => buildRefusal(world, 2, T_BARRACKS, 6, 2), /buildRefusal player/);
  assert.throws(() => buildRefusal(world, 0, UNIT_TYPES.length, 6, 2), /buildRefusal typeIndex/);
  assert.throws(() => buildRefusal(world, 0, T_BARRACKS, -1, 2), /buildRefusal tileX/);
  assert.throws(() => buildRefusal(world, 0, T_BARRACKS, 6, MAP_SIDE), /buildRefusal tileY/);
  assert.throws(() => buildRefusal(world, 0, T_BARRACKS, 6.5, 2), /buildRefusal tileX/);
  assert.throws(() => buildRefusal({} as World, 0, T_BARRACKS, 6, 2), /createWorld/);
});

// ------------------------------------------------------------ trainRefusal

test('trainRefusal: each check of section 4.5 in its order, in agreement with the command', () => {
  const { world, hq0, hq1 } = twoBases({ startCredits: 140, maxUnitsPerPlayer: 4 });
  const revived = defeatPlayerOne(world, hq1);
  assertTrainAgrees(world, 1, revived, T_WORKER, 'defeated');
  // Check 2: an enemy structure, a unit, a free index, a structure under construction.
  assertTrainAgrees(world, 0, revived, T_WORKER, 'structure');
  const worker = spawnUnit(world, T_WORKER, 0, 10 * TILE + HALF, 10 * TILE + HALF);
  assertTrainAgrees(world, 0, worker, T_WORKER, 'structure');
  assertTrainAgrees(world, 0, 200, T_WORKER, 'structure');
  // Check 3: not in the list of the HQ, or a type without a build block.
  assertTrainAgrees(world, 0, hq0, T_ELITE, 'not-produced');
  assertTrainAgrees(world, 0, hq0, T_GUNNER, 'not-produced');
  assertTrainAgrees(world, 0, hq0, T_HQ, 'not-produced');
  // Check 5: 140 credits pay for three soldiers; a fourth is refused.
  assertTrainAgrees(world, 0, hq0, T_SOLDIER, null);
  assertTrainAgrees(world, 0, hq0, T_SOLDIER, null);
  assertTrainAgrees(world, 0, hq0, T_SOLDIER, null);
  assert.equal(world.credits[0], 20);
  assertTrainAgrees(world, 0, hq0, T_SOLDIER, 'credits');
});

test('trainRefusal: requires before credits; the unit cap counts live units and queued entries', () => {
  const { world, hq0 } = twoBases({ startCredits: 1000, maxUnitsPerPlayer: 5 });
  assertBuildAgrees(world, 0, T_BARRACKS, 6, 2, null);
  for (let k = 0; k < 4; k++) step(world);
  const barracks = 2;
  assert.equal(world.constructionLeft[barracks], 0);
  world.credits[0] = 0;
  assertTrainAgrees(world, 0, barracks, T_ELITE, 'requires');
  world.credits[0] = 1000;
  // One worker on the map, then four queued workers: the first appears in the third tick, so
  // the player has 2 units and 3 entries, which is the cap of 5.
  spawnUnit(world, T_WORKER, 0, 10 * TILE + HALF, 10 * TILE + HALF);
  for (let k = 0; k < 4; k++) assertTrainAgrees(world, 0, hq0, T_WORKER, null);
  assertTrainAgrees(world, 0, barracks, T_SOLDIER, 'unit-cap');
  assert.equal(productionQueueLength(world, hq0), 4 - 1, 'the first worker has appeared');
});

test('trainRefusal: a full queue is refused before the unit cap', () => {
  // Five entries fill the queue and also reach the cap of 5: check 6 decides.
  const { world, hq0 } = twoBases({ startCredits: 10_000, maxUnitsPerPlayer: 5 });
  for (let k = 0; k < 5; k++) {
    issueCommand(world, { tick: world.tick, player: 0, seq: nextSeq++, type: 'train', structure: hq0, typeIndex: T_WORKER });
  }
  step(world);
  assert.equal(productionQueueLength(world, hq0), 5);
  assert.equal(trainRefusal(world, 0, hq0, T_WORKER), 'queue-full');
  assertTrainAgrees(world, 0, hq0, T_WORKER, 'queue-full');
  const { world: capped, hq0: cappedHq } = twoBases({ startCredits: 10_000, maxUnitsPerPlayer: 2 });
  assertTrainAgrees(capped, 0, cappedHq, T_WORKER, null);
  assertTrainAgrees(capped, 0, cappedHq, T_WORKER, null);
  assertTrainAgrees(capped, 0, cappedHq, T_WORKER, 'unit-cap');
});

test('trainRefusal validates its arguments like issueCommand', () => {
  const { world, hq0 } = twoBases();
  assert.throws(() => trainRefusal(world, -1, hq0, T_WORKER), /trainRefusal player/);
  assert.throws(() => trainRefusal(world, 0, world.capacity, T_WORKER), /trainRefusal structure/);
  assert.throws(() => trainRefusal(world, 0, hq0, -1), /trainRefusal typeIndex/);
  assert.throws(() => trainRefusal(world, 0, hq0, Number.NaN), /trainRefusal typeIndex/);
});

// ------------------------------------------------------------ queue and target readers

test('productionQueueEntry and productionTicksLeft read the queue in order', () => {
  const { world, hq0 } = twoBases();
  assert.equal(productionTicksLeft(world, hq0), 0, 'empty queue');
  assert.throws(() => productionQueueEntry(world, hq0, 0), /queue of entity 0 is empty/);
  issueCommand(world, { tick: world.tick, player: 0, seq: nextSeq++, type: 'train', structure: hq0, typeIndex: T_WORKER });
  issueCommand(world, { tick: world.tick, player: 0, seq: nextSeq++, type: 'train', structure: hq0, typeIndex: T_SOLDIER });
  step(world);
  assert.equal(productionQueueEntry(world, hq0, 0), T_WORKER);
  assert.equal(productionQueueEntry(world, hq0, 1), T_SOLDIER);
  assert.throws(() => productionQueueEntry(world, hq0, 2), /productionQueueEntry slot/);
  assert.throws(() => productionQueueEntry(world, hq0, -1), /productionQueueEntry slot/);
  assert.throws(() => productionQueueEntry(world, world.capacity, 0), /productionQueueEntry structure/);
  // The worker takes 3 ticks; the command tick is the first of them.
  assert.equal(productionTicksLeft(world, hq0), 2);
  step(world);
  assert.equal(productionTicksLeft(world, hq0), 1);
  step(world);
  // The worker appeared; the soldier (2 ticks) is now first.
  assert.equal(productionQueueLength(world, hq0), 1);
  assert.equal(productionQueueEntry(world, hq0, 0), T_SOLDIER);
  assert.equal(productionTicksLeft(world, hq0), 2);
  assert.throws(() => productionTicksLeft(world, -1), /productionTicksLeft structure/);
});

test('productionTicksLeft is 0 while a finished entry waits for a free exit tile', () => {
  // Only the HQ footprint is passable: the three exit rings are all blocked.
  const map = openMap();
  map.passable.fill(0);
  for (let ty = 2; ty < 4; ty++) for (let tx = 2; tx < 4; tx++) map.passable[ty * MAP_SIDE + tx] = 1;
  const world = createWorld(makeConfig({ map }));
  const hq = spawnStructure(world, T_HQ, 0, 2, 2);
  issueCommand(world, { tick: world.tick, player: 0, seq: nextSeq++, type: 'train', structure: hq, typeIndex: T_SOLDIER });
  for (let k = 0; k < 5; k++) step(world);
  assert.equal(productionQueueLength(world, hq), 1);
  assert.equal(productionTicksLeft(world, hq), 0);
});

test('entityTarget gives the target index, or -1', () => {
  const world = createWorld(makeConfig());
  const a = spawnUnit(world, T_GUNNER, 0, 5 * TILE, 5 * TILE);
  const b = spawnUnit(world, T_GUNNER, 1, 8 * TILE, 5 * TILE);
  const far = spawnUnit(world, T_GUNNER, 1, 20 * TILE, 20 * TILE);
  assert.equal(entityTarget(world, a), -1);
  for (let k = 0; k < 10; k++) step(world);
  assert.equal(entityTarget(world, a), b);
  assert.equal(entityTarget(world, b), a);
  assert.equal(entityTarget(world, far), -1);
  assert.equal(entityTarget(world, 100), -1, 'a free index has no target');
  assert.throws(() => entityTarget(world, world.capacity), /entityTarget entity/);
});
