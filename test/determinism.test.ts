import { test } from 'node:test';
import assert from 'node:assert/strict';
import { FP_ONE, createWorld, issueCommand, spawnUnit, type Command, type World } from '../src/sim/index.ts';
import { buildScenario, startScenario, type Scenario } from '../src/scenario/index.ts';
import { HASH_INTERVAL_TICKS, collectHashes } from '../src/scenario/hash-sequence.ts';

const UNITS_PER_SIDE = 250;
const TICKS = 1500;
const EXPECTED_HASH_COUNT = TICKS / HASH_INTERVAL_TICKS + 1;

function hashesForSeed(seed: number): number[] {
  const world = startScenario(buildScenario({ seed, unitsPerSide: UNITS_PER_SIDE }));
  return collectHashes(world, TICKS);
}

/** Same as startScenario, but issues the commands in the order given. */
function startWithCommandOrder(scenario: Scenario, commands: readonly Command[]): World {
  const world = createWorld(scenario.config);
  for (const spawn of scenario.spawns) spawnUnit(world, spawn.typeIndex, spawn.owner, spawn.x, spawn.y);
  for (const command of commands) issueCommand(world, command);
  return world;
}

function liveUnitsOf(world: World, owner: number): number[] {
  const units: number[] = [];
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] === 1 && world.owner[i] === owner) units.push(i);
  }
  return units;
}

function assertUniquePlayerSeq(commands: readonly Command[]): void {
  const keys = new Set(commands.map((c) => `${c.player}:${c.seq}`));
  assert.equal(keys.size, commands.length, 'every command has a unique (player, seq)');
}

test('the same seed gives the same hash sequence on two runs', () => {
  const first = hashesForSeed(1);
  const second = hashesForSeed(1);
  assert.equal(first.length, EXPECTED_HASH_COUNT);
  assert.deepEqual(second, first);
  assert.ok(new Set(first).size > 1, 'the hash changes while the match runs');
});

test('a different seed gives a different final hash', () => {
  const seedOne = hashesForSeed(1);
  const seedTwo = hashesForSeed(2);
  assert.notEqual(seedTwo.at(-1), seedOne.at(-1));
});

test('scenario commands issued in reverse call order give the same hashes', () => {
  const scenario = buildScenario({ seed: 3, unitsPerSide: UNITS_PER_SIDE });
  assertUniquePlayerSeq(scenario.commands);
  assert.ok(scenario.commands.length >= 2);

  const reference = collectHashes(startScenario(scenario), TICKS);
  const reversed = collectHashes(startWithCommandOrder(scenario, scenario.commands.toReversed()), TICKS);
  assert.deepEqual(reversed, reference);
});

test('conflicting commands at the same tick run in (player, seq) order, whatever the call order', () => {
  const scenario = buildScenario({ seed: 4, unitsPerSide: UNITS_PER_SIDE });
  assertUniquePlayerSeq(scenario.commands);
  const conflictTick = 90;
  const nextSeq = Math.max(...scenario.commands.map((c) => c.seq)) + 1;

  // Player 0 sends its whole army home, then (higher seq) on an attack-move to the map centre.
  // Player 1 stops half its army. Only the (player, seq) order decides which order wins.
  const homeSpawn = scenario.spawns.find((s) => s.owner === 0);
  if (homeSpawn === undefined) throw new Error('scenario has no spawns for player 0');
  const centre = (scenario.config.map.width * FP_ONE) >> 1;
  const conflictCommands = (world: World, firstSeq: number, secondSeq: number): Command[] => {
    const blue = liveUnitsOf(world, 0);
    const red = liveUnitsOf(world, 1);
    return [
      { tick: conflictTick, player: 0, seq: firstSeq, type: 'move', units: blue, x: homeSpawn.x, y: homeSpawn.y },
      { tick: conflictTick, player: 0, seq: secondSeq, type: 'attackMove', units: blue, x: centre, y: centre },
      { tick: conflictTick, player: 1, seq: nextSeq + 2, type: 'stop', units: red.slice(0, red.length >> 1), x: 0, y: 0 },
    ];
  };
  const run = (firstSeq: number, secondSeq: number, callOrder: (commands: Command[]) => Command[]): number[] => {
    const world = startScenario(scenario);
    for (const command of callOrder(conflictCommands(world, firstSeq, secondSeq))) issueCommand(world, command);
    return collectHashes(world, TICKS);
  };

  const inOrder = run(nextSeq, nextSeq + 1, (commands) => commands);
  const reversed = run(nextSeq, nextSeq + 1, (commands) => commands.toReversed());
  const rotated = run(nextSeq, nextSeq + 1, ([a, b, c]) => [c, a, b]);
  assert.deepEqual(reversed, inOrder);
  assert.deepEqual(rotated, inOrder);

  // Control: swapping the seq numbers changes which order wins. Compare the final hash only:
  // before tick 90 the scheduled commands themselves may be part of the hash.
  const swappedSeq = run(nextSeq + 1, nextSeq, (commands) => commands);
  assert.notEqual(swappedSeq.at(-1), inOrder.at(-1), 'the winning order changes the outcome');
});
