import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  FP_ONE,
  STATE_ATTACKING,
  STATE_IDLE,
  STATE_MOVING,
  createWorld,
  issueCommand,
  spawnUnit,
  step,
  type World,
} from '../src/sim/index.ts';
import {
  GUNNER_RANGE_TILES,
  GUNNER_SIGHT_TILES,
  TYPE_GUNNER,
  TYPE_RUNNER,
  TYPE_TARGET_INFANTRY,
  openMap,
  testConfig,
  tileCenter,
  wallWithGap,
} from './helpers/tiny-world.ts';

function spawnAtTile(world: World, typeIndex: number, owner: number, tileX: number, tileY: number): number {
  return spawnUnit(world, typeIndex, owner, tileCenter(tileX), tileCenter(tileY));
}

function distanceBetween(world: World, a: number, b: number): number {
  return Math.hypot(world.x[a] - world.x[b], world.y[a] - world.y[b]);
}

/** A 32 x 16 map with a wall at column 5 that is open only at row 1. */
function wallWorld(): World {
  const map = openMap(32, 16);
  wallWithGap(map, 5, 1, 1);
  return createWorld(testConfig(map));
}

/** Steps until tick `until` and returns the positions and states seen in the last `window` ticks. */
function settleAndWatch(world: World, unit: number, until: number, window: number): Set<string> {
  while (world.tick < until - window) step(world);
  const seen = new Set<string>();
  while (world.tick < until) {
    step(world);
    seen.add(`${world.x[unit]},${world.y[unit]},${world.state[unit]}`);
  }
  return seen;
}

test('an idle unit gives up a target that terrain keeps out of reach, and then stays idle', () => {
  const world = wallWorld();
  const gunner = spawnAtTile(world, TYPE_GUNNER, 0, 4, 11);
  const enemy = spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, 9, 12); // in sight, out of range, behind the wall

  let movedTowardEnemy = false;
  for (let i = 0; i < 20; i++) {
    step(world);
    movedTowardEnemy ||= world.state[gunner] === STATE_MOVING;
  }
  assert.ok(movedTowardEnemy, 'the gunner first chases the enemy in sight');

  const seen = settleAndWatch(world, gunner, 2000, 1000);
  assert.deepEqual([...seen].map((s) => s.split(',')[2]), [String(STATE_IDLE)], 'idle at the end');
  assert.equal(seen.size, 1, `the gunner stays still once it gave up: ${[...seen].slice(0, 3).join(' | ')}`);
  assert.equal(world.hp[enemy], 1000, 'the enemy was never in range');
});

test('an attackMove unit with a blocked chase completes its order instead of oscillating', () => {
  const world = wallWorld();
  const gunner = spawnAtTile(world, TYPE_GUNNER, 0, 4, 8);
  const enemy = spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, 9, 12);
  issueCommand(world, { tick: 0, player: 0, seq: 0, type: 'attackMove', units: [gunner], x: tileCenter(4), y: tileCenter(14) });

  let reachedGoalAt = -1;
  while (world.tick < 2000) {
    step(world);
    const nearGoal = Math.hypot(world.x[gunner] - tileCenter(4), world.y[gunner] - tileCenter(14)) <= FP_ONE;
    if (nearGoal && reachedGoalAt < 0) reachedGoalAt = world.tick;
  }
  // The goal is 6 tiles away at 1/16 tile per tick. A chase that slides along the wall instead
  // of following the order's flow field would hold the gunner up for its whole patience.
  assert.ok(reachedGoalAt > 0 && reachedGoalAt <= 120, `the gunner reached its goal at tick ${reachedGoalAt}`);
  const seen = settleAndWatch(world, gunner, 4000, 1000);
  assert.equal(seen.size, 1, `the gunner settles: ${[...seen].slice(0, 3).join(' | ')}`);
  assert.equal(world.state[gunner], STATE_IDLE);
  assert.equal(world.hp[enemy], 1000, 'the enemy was never in range');
});

test('a unit that gave up a target fires at it once it comes into weapon range', () => {
  const world = wallWorld();
  const gunner = spawnAtTile(world, TYPE_GUNNER, 0, 4, 11);
  const enemy = spawnAtTile(world, TYPE_RUNNER, 1, 9, 11);
  while (world.tick < 300) step(world);
  assert.equal(world.state[gunner], STATE_IDLE, 'the gunner gave up the chase');
  assert.equal(world.hp[enemy], 100);

  // The enemy walks along the wall's far side to a tile within weapon range of the gunner.
  issueCommand(world, { tick: world.tick, player: 1, seq: 0, type: 'move', units: [enemy], x: tileCenter(6), y: tileCenter(11) });
  while (world.tick < 600 && world.hp[enemy] === 100) step(world);
  assert.ok(world.hp[enemy] < 100, 'the gunner fired at the enemy it had ignored');
  assert.ok(distanceBetween(world, gunner, enemy) <= GUNNER_RANGE_TILES * FP_ONE);
});

test('a target given up is forgotten once it leaves sight: back in sight and reachable, it is chased again', () => {
  const world = wallWorld();
  const gunner = spawnAtTile(world, TYPE_GUNNER, 0, 4, 11);
  const enemy = spawnAtTile(world, TYPE_RUNNER, 1, 9, 11);
  while (world.tick < 300) step(world);
  assert.equal(world.state[gunner], STATE_IDLE, 'the gunner gave up the chase');

  // The enemy leaves sight, then comes through the gap to a tile on the gunner side that is in
  // sight but out of weapon range.
  issueCommand(world, { tick: world.tick, player: 1, seq: 0, type: 'move', units: [enemy], x: tileCenter(20), y: tileCenter(11) });
  while (world.tick < 450) step(world);
  assert.ok(distanceBetween(world, gunner, enemy) > GUNNER_SIGHT_TILES * FP_ONE, 'the enemy left sight');
  issueCommand(world, { tick: world.tick, player: 1, seq: 1, type: 'move', units: [enemy], x: tileCenter(1), y: tileCenter(7) });
  while (world.tick < 1200 && world.hp[enemy] === 100) step(world);
  assert.ok(world.hp[enemy] < 100, 'the gunner chased the enemy again and fired');
});

test('an enemy in sight but out of range is chased, then fired at', () => {
  const world = createWorld(testConfig(openMap(16, 16)));
  const gunner = spawnAtTile(world, TYPE_GUNNER, 0, 4, 8);
  const enemy = spawnAtTile(world, TYPE_TARGET_INFANTRY, 1, 9, 8); // 5 tiles: sight 6, range 4
  const startX = world.x[gunner];

  step(world);
  assert.equal(world.state[gunner], STATE_MOVING, 'the gunner moves toward the enemy');
  assert.ok(world.x[gunner] > startX);
  while (world.tick < 60 && world.hp[enemy] === 1000) step(world);
  assert.ok(world.hp[enemy] < 1000, 'the gunner fired once in range');
  assert.equal(world.state[gunner], STATE_ATTACKING);
  assert.ok(distanceBetween(world, gunner, enemy) <= GUNNER_RANGE_TILES * FP_ONE);
});

test('a target that leaves sight is dropped at once: no more hits and the unit goes idle', () => {
  const world = createWorld(testConfig(openMap(64, 16)));
  const gunner = spawnAtTile(world, TYPE_GUNNER, 0, 4, 8);
  const runner = spawnAtTile(world, TYPE_RUNNER, 1, 7, 8); // 3 tiles: in range
  issueCommand(world, { tick: 0, player: 1, seq: 0, type: 'move', units: [runner], x: tileCenter(60), y: tileCenter(8) });

  const sight = GUNNER_SIGHT_TILES * FP_ONE;
  let droppedAtTick = -1;
  while (world.tick < 200) {
    const outOfSight = distanceBetween(world, gunner, runner) > sight;
    const hpBefore = world.hp[runner];
    step(world);
    if (outOfSight) {
      // Acquisition at this tick saw the runner outside sight.
      assert.equal(world.state[gunner], STATE_IDLE, `tick ${world.tick - 1}: the gunner stopped chasing`);
      assert.equal(world.hp[runner], hpBefore, 'no hit after the target left sight');
      if (droppedAtTick < 0) droppedAtTick = world.tick - 1;
    }
  }
  assert.ok(droppedAtTick > 0, 'the runner left the gunner sight');
  assert.ok(world.hp[runner] < 100, 'the runner was hit while in range');
});
