// Match rules: defeat, removal of units, isMatchOver, winnerTeam, the draw case and worlds
// without structures (match-spec sections 4.8 and 4.10). Hand-made worlds; no dependency on src/data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  FP_ONE,
  countAlive,
  createWorld,
  hashWorld,
  isMatchOver,
  issueCommand,
  spawnStructure,
  spawnUnit,
  step,
  winnerTeam,
  type MapData,
  type SimConfig,
  type UnitTypeDef,
  type World,
} from '../src/sim/index.ts';
import { toState } from '../src/sim/world.ts';

const TILE = FP_ONE;
const HALF = FP_ONE >> 1;

const T_HQ = 0;
const T_SOLDIER = 1;
const T_RUNNER = 2;

const UNIT_TYPES: readonly UnitTypeDef[] = [
  {
    id: 'hq',
    armorClass: 1,
    maxHp: 1000,
    radius: TILE,
    speed: 0,
    sight: 0,
    weapon: null,
    structure: { footprint: 2, dropOff: true, produces: [] },
    build: { cost: 100, ticks: 20, requires: [] },
  },
  {
    id: 'soldier',
    armorClass: 0,
    maxHp: 100,
    radius: TILE >> 2,
    speed: 64,
    sight: 6 * TILE,
    weapon: { damage: 10, damageType: 0, targets: 3, range: 3 * TILE, cooldownTicks: 4 },
  },
  { id: 'runner', armorClass: 0, maxHp: 100, radius: TILE >> 2, speed: 128, sight: 0, weapon: null },
];

function openMap(width: number, height: number): MapData {
  return { width, height, passable: new Uint8Array(width * height).fill(1) };
}

function makeConfig(playerTeams: number[], extra: Partial<SimConfig> = {}): SimConfig {
  return { seed: 5, map: openMap(32, 32), unitTypes: UNIT_TYPES, armorTable: [[100, 100]], playerTeams, ...extra };
}

function centre(tile: number): number {
  return tile * TILE + HALF;
}

/** Each player p gets an HQ at (2 + 8 p, 2) and a runner below it. Returns the HQ indices. */
function bases(world: World, players: number): number[] {
  const hqs: number[] = [];
  for (let p = 0; p < players; p++) {
    hqs.push(spawnStructure(world, T_HQ, p, 2 + 8 * p, 2));
    spawnUnit(world, T_RUNNER, p, centre(2 + 8 * p), centre(10));
  }
  return hqs;
}

test('a player that loses its last structure is defeated at the end of that tick; its units are removed', () => {
  const world = createWorld(makeConfig([0, 1]));
  const [, hq1] = bases(world, 2);
  const extra = spawnUnit(world, T_RUNNER, 1, centre(20), centre(20));
  step(world);
  assert.equal(isMatchOver(world), false);
  assert.equal(winnerTeam(world), -1);
  world.hp[hq1] = 0;
  step(world);
  assert.deepEqual(Array.from(world.defeated), [0, 1]);
  assert.equal(countAlive(world, 1), 0);
  assert.equal(world.alive[extra], 0);
  assert.equal(countAlive(world, 0), 2, 'the winner keeps its HQ and runner');
  assert.equal(isMatchOver(world), true);
  assert.equal(winnerTeam(world), 0);
  // The freed indices are reused, the highest first.
  assert.equal(spawnUnit(world, T_RUNNER, 0, centre(25), centre(25)), extra);
});

test('defeat follows deaths in the same tick: a shot that kills the last structure ends the match', () => {
  const world = createWorld(makeConfig([0, 1]));
  const [, hq1] = bases(world, 2);
  world.hp[hq1] = 10;
  const soldier = spawnUnit(world, T_SOLDIER, 0, 11 * TILE + 3 * TILE, 3 * TILE); // 3 tiles from the HQ centre
  // The soldier (index 4) searches on ticks where (4 + tick) % 8 == 0: tick 4.
  for (let t = 0; t < 4; t++) step(world);
  assert.equal(world.defeated[1], 0);
  step(world);
  assert.equal(world.alive[hq1], 0);
  assert.equal(world.defeated[1], 1);
  assert.equal(world.tick, 5);
  assert.equal(toState(world).target[soldier], -1, 'targets of removed entities are cleared');
});

test('units aiming at a defeated player\'s units lose their targets', () => {
  const world = createWorld(makeConfig([0, 1]));
  const [, hq1] = bases(world, 2);
  const victim = spawnUnit(world, T_RUNNER, 1, centre(20), centre(20));
  const soldier = spawnUnit(world, T_SOLDIER, 0, centre(20) + 5 * TILE, centre(20));
  // The soldier (index 5) searches at tick 3.
  for (let t = 0; t < 4; t++) step(world);
  assert.equal(toState(world).target[soldier], victim);
  world.hp[hq1] = 0;
  step(world);
  assert.equal(world.alive[victim], 0);
  assert.equal(toState(world).target[soldier], -1);
});

test('a structure under construction keeps its owner alive', () => {
  const world = createWorld(makeConfig([0, 1], { startCredits: 500 }));
  const [, hq1] = bases(world, 2);
  issueCommand(world, { tick: 0, player: 1, seq: 0, type: 'build', typeIndex: T_HQ, tileX: 14, tileY: 2 });
  step(world);
  const building = world.highWater - 1;
  assert.equal(world.constructionLeft[building], 19);
  world.hp[hq1] = 0;
  step(world);
  assert.equal(world.defeated[1], 0);
  assert.equal(isMatchOver(world), false);
  // Below what one construction tick adds (step 2 runs before the death step).
  world.hp[building] = -100;
  step(world);
  assert.equal(world.alive[building], 0);
  assert.equal(world.defeated[1], 1);
  assert.equal(winnerTeam(world), 0);
});

test('both last structures fall in the same tick: a draw', () => {
  const world = createWorld(makeConfig([0, 1]));
  const [hq0, hq1] = bases(world, 2);
  world.hp[hq0] = 0;
  world.hp[hq1] = 0;
  step(world);
  assert.deepEqual(Array.from(world.defeated), [1, 1]);
  assert.equal(isMatchOver(world), true);
  assert.equal(winnerTeam(world), -1);
  assert.equal(countAlive(world, 0) + countAlive(world, 1), 0);
});

test('a player that never owned a structure is never defeated', () => {
  const world = createWorld(makeConfig([0, 1, 2]));
  const [hq0, hq1] = bases(world, 2);
  const roamer = spawnUnit(world, T_RUNNER, 2, centre(28), centre(28));
  world.hp[hq1] = 0;
  step(world);
  assert.deepEqual(Array.from(world.defeated), [0, 1, 0]);
  assert.equal(isMatchOver(world), false, 'teams 0 and 2 are both undefeated');
  assert.equal(winnerTeam(world), -1);
  world.hp[hq0] = 0;
  step(world);
  assert.deepEqual(Array.from(world.defeated), [1, 1, 0]);
  assert.equal(world.alive[roamer], 1);
  assert.equal(isMatchOver(world), true);
  assert.equal(winnerTeam(world), 2);
});

test('teams: the match ends when one team is left, and winnerTeam returns the team id', () => {
  const world = createWorld(makeConfig([5, 5, 9]));
  const [hq0, , hq2] = bases(world, 3);
  world.hp[hq0] = 0;
  step(world);
  assert.deepEqual(Array.from(world.defeated), [1, 0, 0]);
  assert.equal(isMatchOver(world), false, 'player 1 still holds team 5');
  world.hp[hq2] = 0;
  step(world);
  assert.equal(isMatchOver(world), true);
  assert.equal(winnerTeam(world), 5);
});

test('the commands of a defeated player are ignored', () => {
  const world = createWorld(makeConfig([0, 1], { startCredits: 500 }));
  const [, hq1] = bases(world, 2);
  const runner1 = 3;
  issueCommand(world, { tick: 3, player: 1, seq: 0, type: 'move', units: [runner1], x: centre(20), y: centre(20) });
  issueCommand(world, { tick: 3, player: 1, seq: 1, type: 'build', typeIndex: T_HQ, tileX: 10, tileY: 8 });
  world.hp[hq1] = 0;
  step(world);
  // Player 0 gets the freed index of player 1's runner before the old command runs.
  const reused = spawnUnit(world, T_RUNNER, 0, centre(5), centre(20));
  assert.equal(reused, runner1);
  for (let t = 0; t < 4; t++) step(world);
  assert.equal(toState(world).order[reused], 0, 'the foreign command does not move player 0\'s unit');
  assert.equal(world.credits[1], 500, 'the build did not run');
  assert.equal(world.rejected[1], 1, 'a build of a defeated player fails check 1');
  assert.equal(countAlive(world, 1), 0);
});

test('a unit command of a defeated player is ignored even for a unit it gets back', () => {
  const world = createWorld(makeConfig([0, 1]));
  const [, hq1] = bases(world, 2);
  world.hp[hq1] = 0;
  step(world);
  assert.equal(world.defeated[1], 1);
  const runner = spawnUnit(world, T_RUNNER, 1, centre(20), centre(20));
  issueCommand(world, { tick: world.tick, player: 1, seq: 0, type: 'move', units: [runner], x: centre(25), y: centre(20) });
  step(world);
  assert.equal(toState(world).order[runner], 0);
  assert.equal(world.x[runner], centre(20));
});

test('one team only: the match is not over before a player is defeated', () => {
  const world = createWorld(makeConfig([0, 0]));
  const [hq0] = bases(world, 2);
  step(world);
  assert.equal(isMatchOver(world), false, 'no player is defeated yet');
  assert.equal(winnerTeam(world), -1);
  world.hp[hq0] = 0;
  step(world);
  assert.deepEqual(Array.from(world.defeated), [1, 0]);
  assert.equal(isMatchOver(world), true);
  assert.equal(winnerTeam(world), 0);
});

test('a world without structures: nobody is defeated, the match is never over', () => {
  const world = createWorld(makeConfig([0, 1]));
  spawnUnit(world, T_SOLDIER, 0, centre(10), centre(10));
  const victim = spawnUnit(world, T_RUNNER, 1, centre(12), centre(10));
  for (let t = 0; t < 200; t++) step(world);
  assert.equal(world.alive[victim], 0, 'the runner was shot');
  assert.deepEqual(Array.from(world.defeated), [0, 0]);
  assert.equal(isMatchOver(world), false);
  assert.equal(winnerTeam(world), -1);
});

test('a world without match features keeps the match state out of the hash', () => {
  const world = createWorld({ ...makeConfig([0, 1]), unitTypes: UNIT_TYPES.slice(1) });
  spawnUnit(world, 0, 0, centre(10), centre(10));
  spawnUnit(world, 1, 1, centre(14), centre(10));
  for (let t = 0; t < 20; t++) step(world);
  const original = hashWorld(world);
  world.credits[0] += 1;
  world.rejected[1] += 1;
  assert.equal(hashWorld(world), original);
  // A build command is a match feature: from then on the match state is hashed.
  issueCommand(world, { tick: world.tick, player: 1, seq: 0, type: 'build', typeIndex: 0, tileX: 3, tileY: 3 });
  step(world);
  assert.equal(world.rejected[1], 2, 'type 0 is not a structure in this world');
  const withMatchState = hashWorld(world);
  world.credits[0] += 1;
  assert.notEqual(hashWorld(world), withMatchState);
});

test('the hash covers defeat and the has-owned-a-structure flags', () => {
  const world = createWorld(makeConfig([0, 1]));
  bases(world, 2);
  step(world);
  const state = toState(world);
  const original = hashWorld(world);
  state.ownedStructure[1] ^= 1;
  assert.notEqual(hashWorld(world), original, 'ownedStructure');
  state.ownedStructure[1] ^= 1;
  state.defeated[1] ^= 1;
  assert.notEqual(hashWorld(world), original, 'defeated');
  state.defeated[1] ^= 1;
  assert.equal(hashWorld(world), original);
});
