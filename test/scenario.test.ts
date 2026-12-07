import { test } from 'node:test';
import assert from 'node:assert/strict';
import { FP_ONE, countAlive, step, type World } from '../src/sim/index.ts';
import { buildScenario, startScenario } from '../src/scenario/index.ts';

const UNITS_PER_SIDE = 250;
const SEEDS = [1, 2, 3];
const PLAYERS = [0, 1];

type Point = { x: number; y: number };

function meanPosition(world: World, owner: number): Point {
  let sumX = 0;
  let sumY = 0;
  let count = 0;
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] === 1 && world.owner[i] === owner) {
      sumX += world.x[i];
      sumY += world.y[i];
      count++;
    }
  }
  if (count === 0) throw new Error(`player ${owner} has no live units`);
  return { x: sumX / count, y: sumY / count };
}

function distance(a: Point, b: Point): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

for (const seed of SEEDS) {
  test(`seed ${seed}: spawn counts match unitsPerSide with the same four-type mix per side`, () => {
    const scenario = buildScenario({ seed, unitsPerSide: UNITS_PER_SIDE });
    assert.equal(scenario.spawns.length, 2 * UNITS_PER_SIDE);
    assert.equal(scenario.config.playerTeams.length, 2);
    assert.notEqual(scenario.config.playerTeams[0], scenario.config.playerTeams[1], 'the two players are enemies');
    assert.equal(scenario.config.unitTypes.length, 4);

    const mix = PLAYERS.map((owner) => {
      const counts = new Array<number>(scenario.config.unitTypes.length).fill(0);
      for (const spawn of scenario.spawns) if (spawn.owner === owner) counts[spawn.typeIndex]++;
      return counts;
    });
    for (const owner of PLAYERS) {
      assert.equal(mix[owner].reduce((a, b) => a + b, 0), UNITS_PER_SIDE, `player ${owner} unit count`);
      assert.ok(mix[owner].every((n) => n > 0), `player ${owner} has all four types: ${mix[owner].join(', ')}`);
    }
    assert.deepEqual(mix[1], mix[0], 'both sides have the same mix');

    const world = startScenario(scenario);
    for (const owner of PLAYERS) assert.equal(countAlive(world, owner), UNITS_PER_SIDE);
  });

  test(`seed ${seed}: all spawns are inside the map on passable tiles`, () => {
    const scenario = buildScenario({ seed, unitsPerSide: UNITS_PER_SIDE });
    const { width, height, passable } = scenario.config.map;
    assert.equal(width, 256, 'default map size');
    assert.equal(height, 256, 'default map size');
    for (const spawn of scenario.spawns) {
      assert.ok(spawn.x >= 0 && spawn.x < width * FP_ONE, `spawn x ${spawn.x} inside the map`);
      assert.ok(spawn.y >= 0 && spawn.y < height * FP_ONE, `spawn y ${spawn.y} inside the map`);
      const tile: number = Math.floor(spawn.y / FP_ONE) * width + Math.floor(spawn.x / FP_ONE);
      assert.equal(passable[tile], 1, `spawn at (${spawn.x}, ${spawn.y}) is on a passable tile`);
    }
  });

  test(`seed ${seed}: each army gets attackMove orders at tick 0 in at least 3 groups`, () => {
    const scenario = buildScenario({ seed, unitsPerSide: UNITS_PER_SIDE });
    const world = startScenario(scenario);
    for (const owner of PLAYERS) {
      const own = scenario.commands.filter((c) => c.player === owner);
      for (const command of own) {
        assert.equal(command.type, 'attackMove');
        assert.equal(command.tick, 0);
        for (const unit of command.units) assert.equal(world.owner[unit], owner, `unit ${unit} belongs to player ${owner}`);
      }
      const goalTiles = new Set(own.map((c) => `${Math.floor(c.x / FP_ONE)},${Math.floor(c.y / FP_ONE)}`));
      assert.ok(goalTiles.size >= 3, `player ${owner} has ${goalTiles.size} distinct goal tiles`);
      const ordered = own.flatMap((c) => c.units);
      assert.equal(new Set(ordered).size, ordered.length, `player ${owner}: no unit is in two groups`);
      assert.equal(ordered.length, UNITS_PER_SIDE, `player ${owner}: every unit has an order`);
    }
  });
}

test('both armies meet: alive counts of both sides fall within 2,000 ticks', () => {
  const world = startScenario(buildScenario({ seed: 1, unitsPerSide: UNITS_PER_SIDE }));
  while (world.tick < 2000 && PLAYERS.some((owner) => countAlive(world, owner) === UNITS_PER_SIDE)) step(world);
  for (const owner of PLAYERS) {
    assert.ok(
      countAlive(world, owner) < UNITS_PER_SIDE,
      `player ${owner} lost no unit by tick ${world.tick}`,
    );
  }
});

test('the match makes progress: each army moves toward the other and most units move', () => {
  const world = startScenario(buildScenario({ seed: 1, unitsPerSide: UNITS_PER_SIDE }));
  const startMeans = PLAYERS.map((owner) => meanPosition(world, owner));
  const startX = Int32Array.from(world.x);
  const startY = Int32Array.from(world.y);
  const total = world.highWater;

  for (let i = 0; i < 450; i++) step(world);

  for (const owner of PLAYERS) {
    const enemyStart = startMeans[1 - owner];
    const before = distance(startMeans[owner], enemyStart);
    const after = distance(meanPosition(world, owner), enemyStart);
    assert.ok(
      before - after >= 8 * FP_ONE,
      `player ${owner} mean closed ${((before - after) / FP_ONE).toFixed(1)} tiles toward the enemy start in 450 ticks`,
    );
  }
  let moved = 0;
  for (let i = 0; i < total; i++) {
    if (world.alive[i] === 1 && Math.hypot(world.x[i] - startX[i], world.y[i] - startY[i]) >= FP_ONE) moved++;
  }
  assert.ok(moved >= total >> 1, `${moved} of ${total} units moved at least one tile`);
});
