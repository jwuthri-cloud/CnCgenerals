// Unit orders: attack one target, shift-queued waypoints, hold position, guard, patrol and
// force-fire (attack ground, attack an own unit). Hand-made worlds.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  FP_ONE,
  NO_POINT,
  ORDER_ATTACK,
  ORDER_ATTACK_MOVE,
  ORDER_GUARD,
  ORDER_HOLD,
  ORDER_MOVE,
  ORDER_NONE,
  ORDER_PATROL,
  WAYPOINT_ATTACK,
  WAYPOINT_LIMIT,
  WAYPOINT_MOVE,
  createWorld,
  hashWorld,
  issueCommand,
  spawnUnit,
  step,
  type AnyCommand,
  type UnitTypeDef,
  type World,
} from '../src/sim/index.ts';
import { TEST_UNIT_TYPES, TYPE_GUNNER, TYPE_RUNNER, TYPE_TARGET_INFANTRY, openMap, testConfig, tileCenter } from './helpers/tiny-world.ts';

const TYPE_MORTAR = TEST_UNIT_TYPES.length;
const MORTAR: UnitTypeDef = {
  ...TEST_UNIT_TYPES[TYPE_GUNNER],
  id: 'test_mortar',
  weapon: { damage: 50, damageType: 0, targets: 15, range: 6 * FP_ONE, cooldownTicks: 10, splash: FP_ONE },
};

const TYPE_HELICOPTER = TEST_UNIT_TYPES.length + 1;
const HELICOPTER: UnitTypeDef = { ...TEST_UNIT_TYPES[TYPE_GUNNER], id: 'test_helicopter', air: { jet: false, clip: 0, rearmTicks: 0, runSpacing: 0 } };

function world(width = 40, height = 16): World {
  return createWorld({ ...testConfig(openMap(width, height)), unitTypes: [...TEST_UNIT_TYPES, MORTAR, HELICOPTER] });
}

function at(w: World, type: number, owner: number, tileX: number, tileY: number): number {
  return spawnUnit(w, type, owner, tileCenter(tileX), tileCenter(tileY));
}

let seq = 0;
type Body<T> = T extends AnyCommand ? Omit<T, 'tick' | 'player' | 'seq'> : never;
function order(w: World, body: Body<AnyCommand>, player = 0): void {
  issueCommand(w, { tick: w.tick, player, seq: seq++, ...body } as AnyCommand);
}

function run(w: World, ticks: number, each?: () => void): void {
  for (let k = 0; k < ticks; k++) {
    step(w);
    each?.();
  }
}

function tilesBetween(w: World, a: number, x: number, y: number): number {
  return Math.hypot(w.x[a] - x, w.y[a] - y) / FP_ONE;
}

test('attack-target chases its target, never switches to a nearer enemy, and stops when the target dies', () => {
  const w = world();
  const gunner = at(w, TYPE_GUNNER, 0, 2, 8);
  const decoy = at(w, TYPE_TARGET_INFANTRY, 1, 3, 9); // in range from the start
  const prey = at(w, TYPE_RUNNER, 1, 12, 8); // 10 tiles away: out of the gunner's sight
  at(w, TYPE_TARGET_INFANTRY, 0, 12, 6); // an own spotter keeps the prey seen
  run(w, 2);
  const decoyHp = w.hp[decoy];
  order(w, { type: 'attack', units: [gunner], target: prey });
  let preyDiedAt = -1;
  run(w, 400, () => {
    if (preyDiedAt < 0 && w.alive[prey] !== 1) preyDiedAt = w.tick;
    if (preyDiedAt < 0) {
      assert.equal(w.hp[decoy], decoyHp, `no shot at the decoy while the prey lives (tick ${w.tick})`);
      assert.equal(w.order[gunner], ORDER_ATTACK);
    }
  });
  assert.ok(preyDiedAt > 0, 'the prey died');
  assert.equal(w.order[gunner], ORDER_NONE, 'the order ended with the target');
  assert.equal(w.attackTarget[gunner], -1);
  assert.ok(w.hp[decoy] < decoyHp, 'afterwards the idle gunner fights the decoy');
});

test('attack-target ends when its unit target is lost in the fog, and does not pick another', () => {
  const w = world(64, 16);
  const gunner = at(w, TYPE_GUNNER, 0, 2, 8);
  const prey = at(w, TYPE_RUNNER, 1, 7, 8); // in sight (6), out of range (4)
  run(w, 2);
  order(w, { type: 'attack', units: [gunner], target: prey });
  order(w, { type: 'move', units: [prey], x: tileCenter(62), y: tileCenter(8) }, 1);
  run(w, 300);
  assert.equal(w.alive[prey], 1, 'the runner outruns the gunner');
  assert.equal(w.order[gunner], ORDER_NONE, 'the order ended once the runner was out of sight');
  assert.equal(w.attackTarget[gunner], -1);
  assert.ok(w.x[gunner] > tileCenter(3), 'it chased first');
});

test('force-fire: attack on an own unit damages it; units that cannot hit the target ignore the order', () => {
  const w = world();
  const gunner = at(w, TYPE_GUNNER, 0, 2, 8);
  const friend = at(w, TYPE_TARGET_INFANTRY, 0, 4, 8);
  const unarmed = at(w, TYPE_RUNNER, 0, 2, 10);
  order(w, { type: 'attack', units: [gunner, unarmed], target: friend });
  run(w, 20);
  assert.ok(w.hp[friend] < 1000, 'the own unit is hit');
  assert.equal(w.order[unarmed], ORDER_NONE, 'an unarmed unit ignores it');
  assert.throws(() => order(w, { type: 'attack', units: [gunner], target: w.capacity }), /command.target/);
});

test('force-fire on the ground: the shooter walks into range, fires at the point, and its splash hits any owner there', () => {
  const w = world();
  const mortar = at(w, TYPE_MORTAR, 0, 2, 8);
  const friend = at(w, TYPE_TARGET_INFANTRY, 0, 14, 8);
  const enemyFar = at(w, TYPE_TARGET_INFANTRY, 1, 14, 2); // outside the splash
  order(w, { type: 'attackGround', units: [mortar], x: tileCenter(14), y: tileCenter(8) });
  run(w, 300);
  assert.ok(w.hp[friend] < 1000, 'the splash at the point hits the own unit');
  assert.equal(w.hp[enemyFar], 1000, 'nothing outside the splash is hit, and the mortar takes no target');
  const distance = tilesBetween(w, mortar, tileCenter(14), tileCenter(8));
  assert.ok(distance <= 6 && distance > 5, `it stopped at weapon range, ${distance} tiles away`);
  const x = w.x[mortar];
  run(w, 30);
  assert.equal(w.x[mortar], x, 'it stands while it fires');
});

test('hold position never moves: not to chase, not when pushed; it fires at what comes in range', () => {
  const w = world();
  const gunner = at(w, TYPE_GUNNER, 0, 10, 8);
  const pusher = at(w, TYPE_TARGET_INFANTRY, 0, 6, 8);
  const enemy = at(w, TYPE_TARGET_INFANTRY, 1, 15, 8); // in sight, out of range
  order(w, { type: 'hold', units: [gunner] });
  order(w, { type: 'move', units: [pusher], x: tileCenter(14), y: tileCenter(8) }); // walks through the gunner
  const x = w.x[gunner];
  const y = w.y[gunner];
  run(w, 120, () => assert.deepEqual([w.x[gunner], w.y[gunner]], [x, y], `tick ${w.tick}`));
  assert.equal(w.hp[enemy], 1000, 'out of range: no chase, no shot');
  assert.equal(w.order[gunner], ORDER_HOLD);
  order(w, { type: 'move', units: [enemy], x: tileCenter(12), y: tileCenter(8) }, 1);
  run(w, 120, () => assert.deepEqual([w.x[gunner], w.y[gunner]], [x, y], `tick ${w.tick}`));
  assert.ok(w.hp[enemy] < 1000, 'in range: it fires');
});

test('stop is not hold: a stopped unit chases an enemy in sight', () => {
  const w = world();
  const gunner = at(w, TYPE_GUNNER, 0, 10, 8);
  at(w, TYPE_TARGET_INFANTRY, 1, 15, 8);
  order(w, { type: 'stop', units: [gunner], x: 0, y: 0 });
  run(w, 60);
  assert.ok(w.x[gunner] > tileCenter(10), 'it moved toward the enemy');
});

test('patrol loops between where the unit stood and the point', () => {
  const w = world();
  const runner = at(w, TYPE_RUNNER, 0, 2, 8);
  order(w, { type: 'patrol', units: [runner], x: tileCenter(10), y: tileCenter(8) });
  const ends: string[] = [];
  run(w, 400, () => {
    const end = w.x[runner] > tileCenter(8) ? 'far' : w.x[runner] < tileCenter(4) ? 'near' : null; // it turns one arrival radius early
    if (end !== null && ends[ends.length - 1] !== end) ends.push(end);
  });
  assert.equal(w.order[runner], ORDER_PATROL);
  assert.ok(ends.length >= 4, `at least two round trips: ${ends.join(' ')}`);
  assert.deepEqual(ends.slice(0, 4), ['near', 'far', 'near', 'far']);
});

test('patrol fights on the way, as an attack-move', () => {
  const w = world();
  const gunner = at(w, TYPE_GUNNER, 0, 2, 8);
  const enemy = at(w, TYPE_TARGET_INFANTRY, 1, 9, 12);
  order(w, { type: 'patrol', units: [gunner], x: tileCenter(14), y: tileCenter(8) });
  run(w, 300);
  assert.ok(w.hp[enemy] < 1000);
});

test('guard engages enemies within its radius of the point, ignores those beyond, and comes back', () => {
  const w = world(48, 16);
  const gunner = at(w, TYPE_GUNNER, 0, 10, 8);
  const near = at(w, TYPE_TARGET_INFANTRY, 1, 15, 8); // 5 tiles from the point: in sight, out of range
  order(w, { type: 'guard', units: [gunner], x: tileCenter(10), y: tileCenter(8) });
  run(w, 200);
  assert.ok(w.hp[near] < 1000, 'it chased and fought the enemy inside the radius');
  // The enemy walks away beyond the guard radius; the guard gives it up and returns.
  order(w, { type: 'move', units: [near], x: tileCenter(30), y: tileCenter(8) }, 1);
  run(w, 400);
  assert.equal(w.order[gunner], ORDER_GUARD);
  assert.ok(tilesBetween(w, gunner, tileCenter(10), tileCenter(8)) <= 1.5, 'back at the point');
});

test('shift waypoints run in order; shift appends, a plain order replaces the queue; at most WAYPOINT_LIMIT', () => {
  const w = world();
  const runner = at(w, TYPE_RUNNER, 0, 2, 2);
  const points = [
    [10, 2],
    [10, 12],
    [2, 12],
  ];
  order(w, { type: 'move', units: [runner], x: tileCenter(points[0][0]), y: tileCenter(points[0][1]) });
  for (const [x, y] of points.slice(1)) {
    order(w, { type: 'waypoint', units: [runner], order: WAYPOINT_MOVE, x: tileCenter(x), y: tileCenter(y), target: 0 });
  }
  step(w);
  assert.equal(w.wpCount[runner], 2);
  const visited: number[] = [];
  run(w, 600, () => {
    points.forEach(([x, y], k) => {
      if (tilesBetween(w, runner, tileCenter(x), tileCenter(y)) < 1.2 && visited[visited.length - 1] !== k) visited.push(k);
    });
  });
  assert.deepEqual(visited, [0, 1, 2], 'in queue order');
  assert.equal(w.order[runner], ORDER_NONE);

  for (let k = 0; k < WAYPOINT_LIMIT + 3; k++) {
    order(w, { type: 'waypoint', units: [runner], order: WAYPOINT_MOVE, x: tileCenter(20 + k), y: tileCenter(5), target: 0 });
  }
  step(w);
  assert.equal(w.order[runner], ORDER_MOVE, 'an idle unit starts the first waypoint at once');
  assert.equal(w.wpCount[runner], WAYPOINT_LIMIT, 'the queue is capped');
  order(w, { type: 'move', units: [runner], x: tileCenter(3), y: tileCenter(3) });
  step(w);
  assert.equal(w.wpCount[runner], 0, 'a plain order replaces the queue');
  assert.equal(w.goalX[runner], tileCenter(3));
});

test('a queued attack waits its turn and is skipped when its target died first', () => {
  const w = world();
  const gunner = at(w, TYPE_GUNNER, 0, 2, 2);
  const prey = at(w, TYPE_TARGET_INFANTRY, 1, 12, 2);
  at(w, TYPE_TARGET_INFANTRY, 0, 12, 4); // spotter
  run(w, 2);
  order(w, { type: 'move', units: [gunner], x: tileCenter(2), y: tileCenter(12) });
  order(w, { type: 'waypoint', units: [gunner], order: WAYPOINT_ATTACK, x: 0, y: 0, target: prey });
  step(w);
  assert.equal(w.order[gunner], ORDER_MOVE);
  run(w, 400);
  assert.ok(w.hp[prey] < 1000 || w.alive[prey] !== 1, 'the queued attack ran after the move');

  const w2 = world();
  const g2 = at(w2, TYPE_GUNNER, 0, 2, 2);
  const p2 = at(w2, TYPE_FRAGILE_INDEX(), 1, 12, 2);
  const killer = at(w2, TYPE_GUNNER, 0, 12, 4);
  run(w2, 2);
  order(w2, { type: 'move', units: [g2], x: tileCenter(2), y: tileCenter(12) });
  order(w2, { type: 'waypoint', units: [g2], order: WAYPOINT_ATTACK, x: 0, y: 0, target: p2 });
  run(w2, 20);
  assert.equal(w2.alive[p2], 0, 'another unit killed the target');
  at(w2, TYPE_TARGET_INFANTRY, 1, 30, 14); // may take the freed index
  run(w2, 300);
  assert.equal(w2.order[g2], ORDER_NONE, 'the attack entry was skipped');
  assert.equal(w2.wpCount[g2], 0);
  assert.ok(killer >= 0);
});

test('a queued capture names a point; worlds without the new orders hash as before', () => {
  const w = world();
  const runner = at(w, TYPE_RUNNER, 0, 2, 2);
  assert.throws(() => order(w, { type: 'waypoint', units: [runner], order: 4, x: 0, y: 0, target: 0 }), /no capture points/);
  assert.throws(() => order(w, { type: 'waypoint', units: [runner], order: 9, x: 0, y: 0, target: 0 }), /command.order/);
  const a = world();
  const b = world();
  at(a, TYPE_RUNNER, 0, 2, 2);
  at(b, TYPE_RUNNER, 0, 2, 2);
  run(a, 5);
  run(b, 5);
  assert.equal(hashWorld(a), hashWorld(b));
  assert.equal(a.capturePoint[0], NO_POINT);
});

test('aircraft: an attack order is an attack-move to the target; hold, guard, patrol, attack ground and waypoints ignore them', () => {
  const w = world();
  const helicopter = at(w, TYPE_HELICOPTER, 0, 2, 8);
  const enemy = at(w, TYPE_TARGET_INFANTRY, 1, 20, 8);
  run(w, 2);
  order(w, { type: 'attack', units: [helicopter], target: enemy });
  step(w);
  assert.equal(w.order[helicopter], ORDER_ATTACK_MOVE);
  assert.deepEqual([w.goalX[helicopter], w.goalY[helicopter]], [w.x[enemy], w.y[enemy]]);
  order(w, { type: 'hold', units: [helicopter] });
  order(w, { type: 'patrol', units: [helicopter], x: tileCenter(5), y: tileCenter(5) });
  order(w, { type: 'waypoint', units: [helicopter], order: WAYPOINT_MOVE, x: tileCenter(5), y: tileCenter(5), target: 0 });
  step(w);
  assert.equal(w.order[helicopter], ORDER_ATTACK_MOVE, 'still its attack-move');
  assert.equal(w.wpCount[helicopter], 0);
});

function TYPE_FRAGILE_INDEX(): number {
  return TEST_UNIT_TYPES.findIndex((type) => type.id === 'test_fragile');
}
