// Match rules: the build and train commands with every check and the rejected counter, queue
// order and limit, the exit tile rule, the unit cap, a queue lost with its structure
// (match-spec sections 4.4, 4.5 and 4.11). Hand-made worlds; no dependency on src/data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  FP_ONE,
  STATE_IDLE,
  createWorld,
  hashWorld,
  issueCommand,
  productionQueueLength,
  spawnStructure,
  spawnUnit,
  step,
  type AnyCommand,
  type MapData,
  type SimConfig,
  type UnitTypeDef,
  type World,
} from '../src/sim/index.ts';
import { toState } from '../src/sim/world.ts';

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

function structure(id: string, footprint: number, produces: number[], build?: UnitTypeDef['build']): UnitTypeDef {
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

function unit(id: string, cost: number, ticks: number, requires: number[]): UnitTypeDef {
  return {
    id,
    armorClass: 0,
    maxHp: 100,
    radius: TILE >> 2,
    speed: 64,
    sight: 0,
    weapon: null,
    build: { cost, ticks, requires },
  };
}

const UNIT_TYPES: readonly UnitTypeDef[] = [
  structure('hq', 2, [T_WORKER, T_SOLDIER], { cost: 300, ticks: 10, requires: [] }),
  structure('barracks', 2, [T_SOLDIER, T_ELITE], { cost: 200, ticks: 5, requires: [T_HQ] }),
  structure('lab', 1, [], { cost: 100, ticks: 3, requires: [T_BARRACKS] }),
  structure('monument', 1, []),
  unit('worker', 50, 3, []),
  unit('soldier', 40, 2, []),
  unit('elite', 60, 4, [T_LAB]),
];

function openMap(): MapData {
  return { width: MAP_SIDE, height: MAP_SIDE, passable: new Uint8Array(MAP_SIDE * MAP_SIDE).fill(1) };
}

function makeConfig(extra: Partial<SimConfig> = {}): SimConfig {
  return {
    seed: 11,
    map: openMap(),
    unitTypes: UNIT_TYPES,
    armorTable: [[100, 100]],
    playerTeams: [0, 1],
    startCredits: 1000,
    ...extra,
  };
}

function centre(tile: number): number {
  return tile * TILE + HALF;
}

let nextSeq = 0;

function build(world: World, player: number, typeIndex: number, tileX: number, tileY: number): void {
  issueCommand(world, { tick: world.tick, player, seq: nextSeq++, type: 'build', typeIndex, tileX, tileY });
}

function train(world: World, player: number, structureIndex: number, typeIndex: number): void {
  issueCommand(world, { tick: world.tick, player, seq: nextSeq++, type: 'train', structure: structureIndex, typeIndex });
}

/** Runs one tick and checks that it rejected exactly one command and changed neither credits nor entities. */
function assertRejectedOnce(world: World, player: number, reason: string): void {
  const rejected = world.rejected[player];
  const credits = world.credits[player];
  const highWater = world.highWater;
  const queues = Array.from({ length: highWater }, (_, i) => productionQueueLength(world, i));
  step(world);
  assert.equal(world.rejected[player], rejected + 1, reason);
  assert.equal(world.credits[player], credits, `${reason}: credits unchanged`);
  assert.equal(world.highWater, highWater, `${reason}: nothing placed`);
  assert.deepEqual(Array.from({ length: highWater }, (_, i) => productionQueueLength(world, i)), queues, `${reason}: queues unchanged`);
}

/** Player 0: complete HQ at (2, 2); player 1: complete HQ at (18, 18). */
function twoBases(extra: Partial<SimConfig> = {}): { world: World; hq0: number; hq1: number } {
  const world = createWorld(makeConfig(extra));
  const hq0 = spawnStructure(world, T_HQ, 0, 2, 2);
  const hq1 = spawnStructure(world, T_HQ, 1, 18, 18);
  return { world, hq0, hq1 };
}

// ------------------------------------------------------------ build

test('build: success pays the cost and starts construction in the command tick', () => {
  const { world } = twoBases();
  build(world, 0, T_BARRACKS, 6, 2);
  step(world);
  const barracks = 2;
  assert.equal(world.credits[0], 800);
  assert.equal(world.typeIndex[barracks], T_BARRACKS);
  assert.equal(world.owner[barracks], 0);
  assert.equal(world.constructionLeft[barracks], 4, '5 ticks, one of them in the command tick');
  assert.equal(world.hp[barracks], 100 + Math.floor(900 / 5));
  assert.deepEqual(Array.from(world.rejected), [0, 0]);
});

test('build check 1: a defeated player is rejected', () => {
  const { world, hq1 } = twoBases();
  world.hp[hq1] = 0;
  step(world);
  assert.equal(world.defeated[1], 1);
  build(world, 1, T_HQ, 18, 18);
  assertRejectedOnce(world, 1, 'defeated');
});

test('check 1 of build and train decides alone: a defeated player that gets a structure back is still rejected', () => {
  // Without check 1, build check 5 (build range) and train check 2 (a structure of the player)
  // would also reject a defeated player. Giving it a complete HQ again isolates check 1.
  const { world, hq1 } = twoBases();
  world.hp[hq1] = 0;
  step(world);
  assert.equal(world.defeated[1], 1);
  const revived = spawnStructure(world, T_HQ, 1, 18, 18);
  build(world, 1, T_HQ, 14, 18);
  assertRejectedOnce(world, 1, 'build of a defeated player');
  train(world, 1, revived, T_WORKER);
  assertRejectedOnce(world, 1, 'train of a defeated player');
});

test('build check 2: the type must be a structure with a build block', () => {
  const { world } = twoBases();
  build(world, 0, T_WORKER, 6, 2);
  assertRejectedOnce(world, 0, 'a unit type');
  build(world, 0, T_MONUMENT, 6, 2);
  assertRejectedOnce(world, 0, 'a structure without a build block');
});

test('build check 3: the player owns a complete structure of every required type', () => {
  const { world } = twoBases();
  build(world, 0, T_LAB, 6, 2);
  assertRejectedOnce(world, 0, 'no barracks');
  build(world, 0, T_BARRACKS, 6, 2);
  step(world);
  build(world, 0, T_LAB, 9, 2);
  assertRejectedOnce(world, 0, 'barracks under construction');
  for (let t = 0; t < 3; t++) step(world);
  build(world, 0, T_LAB, 9, 2);
  step(world);
  assert.equal(world.typeIndex[world.highWater - 1], T_LAB);
  assert.equal(world.credits[0], 1000 - 200 - 100);
  // An enemy's barracks does not satisfy the requirement.
  build(world, 1, T_LAB, 16, 18);
  assertRejectedOnce(world, 1, 'only the enemy owns barracks');
});

test('build check 4: credits must cover the cost; an exact amount is enough', () => {
  const { world } = twoBases();
  world.credits[0] = 199;
  build(world, 0, T_BARRACKS, 6, 2);
  assertRejectedOnce(world, 0, '199 credits for a 200 building');
  world.credits[0] = 200;
  build(world, 0, T_BARRACKS, 6, 2);
  step(world);
  assert.equal(world.credits[0], 0);
  assert.equal(world.rejected[0], 1);
});

test('build check 5: the placement rule', () => {
  const { world } = twoBases();
  build(world, 0, T_BARRACKS, 3, 3);
  assertRejectedOnce(world, 0, 'overlaps the HQ');
  build(world, 0, T_BARRACKS, 17, 2);
  assertRejectedOnce(world, 0, 'centre 15 tiles from the HQ');
  build(world, 0, T_BARRACKS, 23, 10);
  assertRejectedOnce(world, 0, 'leaves the map');
  spawnUnit(world, T_WORKER, 1, centre(7), centre(3));
  build(world, 0, T_BARRACKS, 6, 2);
  assertRejectedOnce(world, 0, 'a unit centre is on the footprint');
});

test('build: commands of one tick run by (player, seq); the second spends credits the first left', () => {
  const { world } = twoBases();
  world.credits[0] = 300;
  issueCommand(world, { tick: 0, player: 0, seq: 501, type: 'build', typeIndex: T_BARRACKS, tileX: 9, tileY: 2 });
  issueCommand(world, { tick: 0, player: 0, seq: 500, type: 'build', typeIndex: T_BARRACKS, tileX: 6, tileY: 2 });
  step(world);
  assert.equal(world.credits[0], 100);
  assert.equal(world.rejected[0], 1);
  assert.equal(world.x[2], 6 * TILE + TILE, 'seq 500 ran first and placed at (6, 2)');
});

// ------------------------------------------------------------ train

test('train check 1: a defeated player is rejected', () => {
  const { world, hq0, hq1 } = twoBases();
  world.hp[hq1] = 0;
  step(world);
  train(world, 1, hq0, T_WORKER);
  assertRejectedOnce(world, 1, 'defeated');
});

test('train check 2: a live, complete structure of the player', () => {
  const { world, hq0, hq1 } = twoBases();
  const worker = spawnUnit(world, T_WORKER, 0, centre(10), centre(10));
  train(world, 0, hq1, T_WORKER);
  assertRejectedOnce(world, 0, 'the enemy HQ');
  train(world, 0, worker, T_WORKER);
  assertRejectedOnce(world, 0, 'a unit');
  train(world, 0, 100, T_WORKER);
  assertRejectedOnce(world, 0, 'an index never used');
  build(world, 0, T_BARRACKS, 6, 2);
  step(world);
  const barracks = world.highWater - 1;
  train(world, 0, barracks, T_SOLDIER);
  assertRejectedOnce(world, 0, 'barracks under construction');
  world.hp[barracks] = 0;
  step(world);
  train(world, 0, barracks, T_SOLDIER);
  assertRejectedOnce(world, 0, 'a dead structure');
  train(world, 0, hq0, T_WORKER);
  step(world);
  assert.equal(productionQueueLength(world, hq0), 1);
});

test('train check 3: the type is listed in the structure\'s produces', () => {
  const { world, hq0 } = twoBases();
  train(world, 0, hq0, T_ELITE);
  assertRejectedOnce(world, 0, 'the HQ does not train elites');
  train(world, 0, hq0, T_LAB);
  assertRejectedOnce(world, 0, 'a structure type');
});

test('train check 4: the requirements of the unit type', () => {
  const world = createWorld(makeConfig());
  spawnStructure(world, T_HQ, 0, 2, 2);
  const barracks = spawnStructure(world, T_BARRACKS, 0, 6, 2);
  train(world, 0, barracks, T_ELITE);
  assertRejectedOnce(world, 0, 'no lab');
  spawnStructure(world, T_LAB, 0, 9, 2);
  train(world, 0, barracks, T_ELITE);
  step(world);
  assert.equal(productionQueueLength(world, barracks), 1);
  assert.equal(world.credits[0], 940);
});

test('train check 5: credits must cover the cost', () => {
  const { world, hq0 } = twoBases();
  world.credits[0] = 49;
  train(world, 0, hq0, T_WORKER);
  assertRejectedOnce(world, 0, '49 credits for a 50 worker');
  world.credits[0] = 50;
  train(world, 0, hq0, T_WORKER);
  step(world);
  assert.equal(world.credits[0], 0);
});

test('train check 6: a queue holds at most 5 entries', () => {
  const { world, hq0 } = twoBases();
  for (let k = 0; k < 5; k++) train(world, 0, hq0, T_WORKER);
  step(world);
  assert.equal(productionQueueLength(world, hq0), 5);
  assert.equal(world.credits[0], 750);
  train(world, 0, hq0, T_WORKER);
  assertRejectedOnce(world, 0, 'the sixth entry');
});

test('train check 7: live units plus queued entries stay below maxUnitsPerPlayer; structures do not count', () => {
  const { world, hq0 } = twoBases({ maxUnitsPerPlayer: 3 });
  spawnUnit(world, T_WORKER, 0, centre(10), centre(10));
  spawnUnit(world, T_WORKER, 1, centre(12), centre(12)); // the enemy's units do not count
  train(world, 0, hq0, T_WORKER);
  train(world, 0, hq0, T_SOLDIER);
  step(world);
  assert.equal(productionQueueLength(world, hq0), 2);
  train(world, 0, hq0, T_SOLDIER);
  assertRejectedOnce(world, 0, '1 unit + 2 entries = 3');
  for (let t = 0; t < 10; t++) step(world);
  assert.equal(productionQueueLength(world, hq0), 0);
  train(world, 0, hq0, T_SOLDIER);
  assertRejectedOnce(world, 0, '3 live units');
});

test('createWorld rejects maxUnitsPerPlayer below 1', () => {
  assert.throws(() => createWorld(makeConfig({ maxUnitsPerPlayer: 0 })), /maxUnitsPerPlayer/);
  assert.doesNotThrow(() => createWorld(makeConfig({ maxUnitsPerPlayer: 1 })));
});

// ------------------------------------------------------------ queue order and timing

test('queue: entries come out in order, each after its own build ticks, idle on the exit tile', () => {
  const { world, hq0 } = twoBases();
  train(world, 0, hq0, T_WORKER); // 3 ticks
  train(world, 0, hq0, T_SOLDIER); // 2 ticks
  train(world, 0, hq0, T_WORKER); // 3 ticks
  const appeared: [number, number][] = [];
  for (let t = 0; t < 12; t++) {
    const before = world.highWater;
    step(world);
    for (let i = before; i < world.highWater; i++) appeared.push([world.tick - 1, world.typeIndex[i]]);
    if (t === 2) {
      const first = before;
      assert.deepEqual([world.x[first], world.y[first]], [centre(4), centre(4)], 'exit tile (4, 4)');
      assert.equal(world.state[first], STATE_IDLE);
      assert.equal(world.owner[first], 0);
      assert.equal(productionQueueLength(world, hq0), 2);
    }
  }
  assert.deepEqual(appeared, [
    [2, T_WORKER],
    [4, T_SOLDIER],
    [7, T_WORKER],
  ]);
  assert.equal(productionQueueLength(world, hq0), 0);
  assert.equal(world.credits[0], 1000 - 140);
});

// ------------------------------------------------------------ exit tile

/** HQ of player 0 at (2, 2) on a 24 x 24 map with `blocked` tiles impassable; one worker queued. */
function exitWorld(blocked: [number, number][]): { world: World; hq: number } {
  const map = openMap();
  for (const [tx, ty] of blocked) map.passable[ty * MAP_SIDE + tx] = 0;
  const world = createWorld(makeConfig({ map }));
  const hq = spawnStructure(world, T_HQ, 0, 2, 2);
  return { world, hq };
}

/** Tiles at Chebyshev distance `ring` from the footprint (2..3, 2..3), inside the map. */
function ring(distance: number): [number, number][] {
  const tiles: [number, number][] = [];
  for (let ty = 2 - distance; ty <= 3 + distance; ty++) {
    for (let tx = 2 - distance; tx <= 3 + distance; tx++) {
      const onRing = Math.max(2 - tx, tx - 3, 2 - ty, ty - 3) === distance;
      if (onRing && tx >= 0 && ty >= 0) tiles.push([tx, ty]);
    }
  }
  return tiles;
}

function firstUnitTile(world: World, hq: number): [number, number] {
  train(world, 0, hq, T_SOLDIER);
  const index = world.highWater;
  step(world);
  step(world);
  assert.equal(world.highWater, index + 1, 'the soldier appeared');
  return [world.x[index] >> 10, world.y[index] >> 10];
}

test('exit tile: the free ring-1 tile nearest to the map centre', () => {
  const { world, hq } = exitWorld([]);
  assert.deepEqual(firstUnitTile(world, hq), [4, 4]);
});

test('exit tile: equal distances go to the lower tile index', () => {
  // (4, 3) and (3, 4) are equally far from the centre; (4, 3) has the lower index.
  const { world, hq } = exitWorld([[4, 4]]);
  assert.deepEqual(firstUnitTile(world, hq), [4, 3]);
});

test('exit tile: ring 2 when ring 1 is blocked, ring 3 when rings 1 and 2 are', () => {
  const second = exitWorld(ring(1));
  assert.deepEqual(firstUnitTile(second.world, second.hq), [5, 5]);
  const third = exitWorld([...ring(1), ...ring(2)]);
  assert.deepEqual(firstUnitTile(third.world, third.hq), [6, 6]);
});

test('exit tile: with no free tile in rings 1 to 3 the entry waits and comes out on the next tick a tile frees', () => {
  const rings = [...ring(1), ...ring(2), ...ring(3)].filter(([tx, ty]) => tx !== 6 || ty !== 6);
  const { world, hq } = exitWorld(rings);
  const lab = spawnStructure(world, T_LAB, 0, 6, 6); // the last free tile, covered
  train(world, 0, hq, T_SOLDIER);
  for (let t = 0; t < 6; t++) step(world);
  assert.equal(productionQueueLength(world, hq), 1, 'waits');
  const before = world.highWater;
  world.hp[lab] = 0;
  step(world); // the lab dies in the death step, after production
  assert.equal(world.alive[lab], 0);
  assert.equal(productionQueueLength(world, hq), 1);
  step(world);
  assert.equal(productionQueueLength(world, hq), 0);
  const soldier = lab; // the freed index is reused
  assert.equal(world.highWater, before);
  assert.equal(world.typeIndex[soldier], T_SOLDIER);
  assert.deepEqual([world.x[soldier], world.y[soldier]], [centre(6), centre(6)]);
});

// ------------------------------------------------------------ queue lost

test('a full world: a trained entry waits for a free index, a build is rejected, the tick never throws', () => {
  const world = createWorld(makeConfig({ maxEntities: 2 }));
  const hq0 = spawnStructure(world, T_HQ, 0, 2, 2);
  const worker = spawnUnit(world, T_WORKER, 0, centre(10), centre(10));
  assert.throws(() => spawnUnit(world, T_WORKER, 0, centre(12), centre(10)), /spawnUnit: world is full \(capacity 2\)/);
  assert.throws(() => spawnStructure(world, T_HQ, 1, 18, 18), /spawnStructure: world is full/);
  train(world, 0, hq0, T_SOLDIER);
  step(world);
  step(world);
  assert.equal(world.tick, 2, 'the timer reached 0 at tick 1 with no free index');
  assert.equal(productionQueueLength(world, hq0), 1);
  assert.equal(world.credits[0], 960, 'the entry was paid when accepted');
  build(world, 0, T_BARRACKS, 6, 2);
  assertRejectedOnce(world, 0, 'no free index for the structure');
  world.hp[worker] = 0;
  step(world); // tick 3: the worker dies; its index is free from then on
  assert.equal(world.alive[worker], 0);
  step(world); // tick 4: the soldier appears on the freed index
  assert.equal(productionQueueLength(world, hq0), 0);
  assert.deepEqual([world.alive[worker], world.typeIndex[worker]], [1, T_SOLDIER]);
});

test('a structure that dies loses its queue without refund', () => {
  const { world } = twoBases();
  const barracks = spawnStructure(world, T_BARRACKS, 0, 6, 2);
  train(world, 0, barracks, T_SOLDIER);
  train(world, 0, barracks, T_SOLDIER);
  step(world);
  assert.equal(world.credits[0], 920);
  world.hp[barracks] = 0;
  step(world);
  assert.equal(productionQueueLength(world, barracks), 0);
  const highWater = world.highWater;
  for (let t = 0; t < 10; t++) step(world);
  assert.equal(world.highWater, highWater, 'no soldier appears');
  assert.equal(world.credits[0], 920);
});

// ------------------------------------------------------------ command validation and hash

test('issueCommand validates build and train commands', () => {
  const { world, hq0 } = twoBases();
  const base = { tick: 0, player: 0, seq: 0 };
  const invalid: [string, AnyCommand][] = [
    ['build typeIndex out of range', { ...base, type: 'build', typeIndex: 7, tileX: 1, tileY: 1 }],
    ['build tileX outside the map', { ...base, type: 'build', typeIndex: T_HQ, tileX: MAP_SIDE, tileY: 1 }],
    ['build tileY negative', { ...base, type: 'build', typeIndex: T_HQ, tileX: 1, tileY: -1 }],
    ['build tileX not an integer', { ...base, type: 'build', typeIndex: T_HQ, tileX: 1.5, tileY: 1 }],
    ['train structure beyond capacity', { ...base, type: 'train', structure: 8192, typeIndex: T_WORKER }],
    ['train typeIndex negative', { ...base, type: 'train', structure: hq0, typeIndex: -1 }],
    ['train in the past', { ...base, tick: -1, type: 'train', structure: hq0, typeIndex: T_WORKER }],
  ];
  for (const [reason, command] of invalid) assert.throws(() => issueCommand(world, command), Error, reason);
  assert.throws(
    () => issueCommand(world, { ...base, type: 'sell' } as unknown as AnyCommand),
    /must be one of move, attackMove, stop, build, train/,
  );
});

test('pending build and train commands are part of the hash', () => {
  const make = (tileX: number): World => {
    const { world, hq0 } = twoBases();
    issueCommand(world, { tick: 5, player: 0, seq: 0, type: 'build', typeIndex: T_BARRACKS, tileX, tileY: 2 });
    issueCommand(world, { tick: 5, player: 0, seq: 1, type: 'train', structure: hq0, typeIndex: T_WORKER });
    return world;
  };
  assert.equal(hashWorld(make(6)), hashWorld(make(6)));
  assert.notEqual(hashWorld(make(6)), hashWorld(make(7)));
});

test('the hash covers construction time and the production queue with its timer', () => {
  const { world, hq0 } = twoBases();
  train(world, 0, hq0, T_WORKER);
  train(world, 0, hq0, T_SOLDIER);
  build(world, 0, T_BARRACKS, 6, 2);
  step(world);
  const original = hashWorld(world);
  world.constructionLeft[2] += 1;
  assert.notEqual(hashWorld(world), original, 'constructionLeft');
  world.constructionLeft[2] -= 1;
  const state = toState(world);
  const queueFields = [
    ['queueTimer', state.queueTimer, hq0],
    ['queueLength', state.queueLength, hq0],
    ['first queue entry', state.queueType, hq0 * 5],
    ['second queue entry', state.queueType, hq0 * 5 + 1],
  ] as const;
  for (const [name, values, at] of queueFields) {
    values[at] ^= 1;
    assert.notEqual(hashWorld(world), original, name);
    values[at] ^= 1;
  }
  assert.equal(hashWorld(world), original);
  // A different queue: the same first entry, another second entry.
  const other = twoBases();
  train(other.world, 0, other.hq0, T_WORKER);
  train(other.world, 0, other.hq0, T_WORKER);
  build(other.world, 0, T_BARRACKS, 6, 2);
  other.world.credits[0] += 10; // same credits as the first world after paying
  step(other.world);
  assert.equal(other.world.credits[0], world.credits[0]);
  assert.notEqual(hashWorld(other.world), original, 'queue entries');
});
