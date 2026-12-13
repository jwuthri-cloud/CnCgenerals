// Rally points: the rally command, the order a trained unit gets from it, a harvester that ignores
// it, a rally lost with its structure, and hashes that do not change without rallies. Hand-made worlds.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  FP_ONE,
  NO_RALLY,
  createWorld,
  hashWorld,
  issueCommand,
  spawnStructure,
  step,
  type SimConfig,
  type UnitTypeDef,
  type World,
} from '../src/sim/index.ts';
import { ORDER_MOVE, ORDER_NONE } from '../src/sim/constants.ts';
import { toState } from '../src/sim/world.ts';

const HALF = FP_ONE >> 1;
const SIDE = 24;
const T_HQ = 0; // trains soldiers and harvesters
const T_LAB = 1; // trains nothing
const T_SOLDIER = 2;
const T_HARVESTER = 3;

function structure(id: string, produces: number[]): UnitTypeDef {
  return { id, armorClass: 1, maxHp: 1000, radius: FP_ONE, speed: 0, sight: 0, weapon: null, structure: { footprint: 2, dropOff: true, produces } };
}

function unit(id: string, extra: Partial<UnitTypeDef> = {}): UnitTypeDef {
  return { id, armorClass: 0, maxHp: 100, radius: FP_ONE >> 2, speed: 64, sight: 0, weapon: null, build: { cost: 10, ticks: 2, requires: [] }, ...extra };
}

const UNIT_TYPES: readonly UnitTypeDef[] = [
  structure('hq', [T_SOLDIER, T_HARVESTER]),
  structure('lab', []),
  unit('soldier'),
  unit('harvester', { harvester: { capacity: 100, gatherTicks: 10 } }),
];

function config(): SimConfig {
  return {
    seed: 3,
    map: { width: SIDE, height: SIDE, passable: new Uint8Array(SIDE * SIDE).fill(1) },
    unitTypes: UNIT_TYPES,
    armorTable: [[100, 100]],
    playerTeams: [0, 1],
    startCredits: 1000,
  };
}

let seq = 0;
const RALLY_X = 15 * FP_ONE + HALF;
const RALLY_Y = 9 * FP_ONE + 100;

function rally(world: World, player: number, structureIndex: number, x = RALLY_X, y = RALLY_Y): void {
  issueCommand(world, { tick: world.tick, player, seq: seq++, type: 'rally', structure: structureIndex, x, y });
}

function train(world: World, structureIndex: number, typeIndex: number): void {
  issueCommand(world, { tick: world.tick, player: 0, seq: seq++, type: 'train', structure: structureIndex, typeIndex });
}

/** Steps until a new entity appears; returns its index. */
function trainOne(world: World, hq: number, typeIndex: number): number {
  const before = world.highWater;
  train(world, hq, typeIndex);
  for (let k = 0; k < 10 && world.highWater === before; k++) step(world);
  assert.equal(world.highWater, before + 1, 'one unit trained');
  return before;
}

test('a rally sets the move goal of every unit the structure trains', () => {
  const world = createWorld(config());
  const hq = spawnStructure(world, T_HQ, 0, 2, 2);
  rally(world, 0, hq);
  step(world);
  assert.deepEqual([world.rallyX[hq], world.rallyY[hq]], [RALLY_X, RALLY_Y]);
  assert.equal(world.rejected[0], 0);
  const soldier = trainOne(world, hq, T_SOLDIER);
  const state = toState(world);
  assert.equal(state.order[soldier], ORDER_MOVE);
  assert.deepEqual([state.goalX[soldier], state.goalY[soldier]], [RALLY_X, RALLY_Y]);
});

test('without a rally a trained unit stays idle', () => {
  const world = createWorld(config());
  const hq = spawnStructure(world, T_HQ, 0, 2, 2);
  const soldier = trainOne(world, hq, T_SOLDIER);
  assert.equal(toState(world).order[soldier], ORDER_NONE);
});

test('a harvester ignores the rally point', () => {
  const world = createWorld(config());
  const hq = spawnStructure(world, T_HQ, 0, 2, 2);
  rally(world, 0, hq);
  const harvester = trainOne(world, hq, T_HARVESTER);
  const state = toState(world);
  assert.notDeepEqual([state.goalX[harvester], state.goalY[harvester]], [RALLY_X, RALLY_Y]);
});

test('the rally point is cleared when its structure dies, and a new structure on the index has none', () => {
  const world = createWorld(config());
  const hq = spawnStructure(world, T_HQ, 0, 2, 2);
  spawnStructure(world, T_HQ, 1, 18, 18);
  rally(world, 0, hq);
  step(world);
  world.hp[hq] = 0;
  step(world);
  assert.equal(world.alive[hq], 0);
  assert.equal(world.rallyX[hq], NO_RALLY);
  const again = spawnStructure(world, T_HQ, 0, 2, 2);
  assert.equal(again, hq, 'the freed index is reused');
  assert.equal(world.rallyX[again], NO_RALLY);
});

test('a rally on a structure that trains nothing, a foreign one or a dead one is rejected', () => {
  const world = createWorld(config());
  const hq = spawnStructure(world, T_HQ, 0, 2, 2);
  const lab = spawnStructure(world, T_LAB, 0, 6, 2);
  const enemy = spawnStructure(world, T_HQ, 1, 18, 18);
  rally(world, 0, lab);
  rally(world, 0, enemy);
  rally(world, 0, 40);
  step(world);
  assert.equal(world.rejected[0], 3);
  assert.equal(world.rallyX[lab], NO_RALLY);
  assert.equal(world.rallyX[enemy], NO_RALLY);
  assert.equal(world.rallyX[hq], NO_RALLY);
});

test('the rally point is in the hash; a world without rallies hashes as before', () => {
  const a = createWorld(config());
  const b = createWorld(config());
  for (const world of [a, b]) spawnStructure(world, T_HQ, 0, 2, 2);
  assert.equal(hashWorld(a), hashWorld(b));
  rally(a, 0, 0);
  assert.notEqual(hashWorld(a), hashWorld(b), 'a pending rally is hashed');
  step(a);
  step(b);
  assert.notEqual(hashWorld(a), hashWorld(b), 'a set rally is hashed');
});

test('the command checks its structure index and point', () => {
  const world = createWorld(config());
  assert.throws(() => rally(world, 0, -1), /command\.structure/);
  assert.throws(() => rally(world, 0, 0, SIDE * FP_ONE, 0), /command\.x/);
  assert.throws(() => rally(world, 0, 0, 0, -1), /command\.y/);
});
