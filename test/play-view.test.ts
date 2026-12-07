// Page logic: fixed-point conversions and the match view (play-spec sections 4 and 8, "View").
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { facingToRadians, toFixedPoint, toWorld } from '../src/play/convert.ts';
import { createMatchView } from '../src/play/view.ts';
import type { GroundPoint } from '../src/play/types.ts';
import { fixed, makeSnapshot, type EntitySpec } from './helpers/snapshots.ts';

const RIFLE = 4;

function unit(id: number, x: number, y: number, serial = 1): EntitySpec {
  return { id, serial, typeIndex: RIFLE, owner: 0, x: fixed(x), y: fixed(y) };
}

test('toWorld divides by 1024; facingToRadians turns 1024 steps into a full turn', () => {
  assert.equal(toWorld(1536), 1.5);
  assert.equal(facingToRadians(0), 0);
  assert.equal(facingToRadians(256), Math.PI / 2);
  assert.equal(facingToRadians(512), Math.PI);
});

test('toFixedPoint floors and clamps to an integer inside the map', () => {
  assert.equal(toFixedPoint(1.5, 64), 1536);
  assert.equal(toFixedPoint(2.0009, 64), 2048);
  assert.equal(toFixedPoint(-3, 64), 0);
  assert.equal(toFixedPoint(64, 64), 64 * 1024 - 1);
  assert.equal(toFixedPoint(1000, 64), 64 * 1024 - 1);
  for (const world of [0.0001, 3.14159, 63.99999]) assert.ok(Number.isInteger(toFixedPoint(world, 64)));
  assert.throws(() => toFixedPoint(Number.NaN, 64), /finite/);
  assert.throws(() => toFixedPoint(1, 0), /positive integer/);
});

test('push moves latest to previous; a tick that does not grow throws', () => {
  const view = createMatchView(1);
  assert.equal(view.latest, null);
  const first = makeSnapshot({ tick: 10 });
  const second = makeSnapshot({ tick: 12 });
  view.push(first, 0);
  assert.equal(view.latest, first);
  assert.equal(view.previous, null);
  view.push(second, 50);
  assert.equal(view.latest, second);
  assert.equal(view.previous, first);
  assert.throws(() => view.push(makeSnapshot({ tick: 12 }), 60), /does not grow/);
  assert.throws(() => view.push(makeSnapshot({ tick: 11 }), 60), /does not grow/);
  assert.equal(view.latest, second);
});

test('alpha is 1 without a previous snapshot', () => {
  const view = createMatchView(1);
  assert.equal(view.alpha(0), 1);
  view.push(makeSnapshot({ tick: 3 }), 100);
  assert.equal(view.alpha(100), 1);
});

test('alpha runs from the arrival of latest over the tick interval at the current speed, clamped', () => {
  const view = createMatchView(1);
  view.push(makeSnapshot({ tick: 10 }), 0);
  view.push(makeSnapshot({ tick: 12 }), 1000); // interval at speed 1: 2 ticks = 66.67 ms
  assert.equal(view.alpha(900), 0);
  assert.equal(view.alpha(1000), 0);
  assert.ok(Math.abs(view.alpha(1000 + 100 / 3) - 0.5) < 1e-12);
  assert.equal(view.alpha(1100), 1);
  view.speed = 2;
  view.push(makeSnapshot({ tick: 14 }), 2000); // interval 33.33 ms
  assert.ok(Math.abs(view.alpha(2000 + 50 / 3) - 0.5) < 1e-12);
  view.speed = 4;
  view.push(makeSnapshot({ tick: 16 }), 3000); // interval 16.67 ms
  assert.ok(Math.abs(view.alpha(3000 + 25 / 3) - 0.5) < 1e-12);
  view.speed = 4;
  assert.ok(Math.abs(view.alpha(3000 + 25 / 3) - 0.5) < 1e-12, 'setting the same speed changes nothing');
});

test('alpha is 1 at speed max', () => {
  const view = createMatchView('max');
  view.push(makeSnapshot({ tick: 1 }), 0);
  view.push(makeSnapshot({ tick: 40 }), 10);
  assert.equal(view.alpha(10), 1);
});

test('after a speed change alpha is 1 until the next snapshot: the pair was made at the old speed', () => {
  const view = createMatchView('max');
  view.push(makeSnapshot({ tick: 100, entities: [unit(1, 1, 1)] }), 1000);
  view.push(makeSnapshot({ tick: 500, entities: [unit(1, 41, 1)] }), 1012);
  view.speed = 1;
  assert.equal(view.alpha(1028), 1, 'not (1028 - 1012) / (400 ticks at speed 1)');
  const out: GroundPoint = { x: 0, z: 0 };
  assert.equal(view.positionOf(0, view.alpha(1028), out).x, 41, 'drawn where it is now, not 400 ticks back');
  view.push(makeSnapshot({ tick: 501, entities: [unit(1, 41.5, 1)] }), 1040);
  assert.equal(view.alpha(1040), 0);
  view.speed = 2;
  assert.equal(view.alpha(1041), 1);
});

test('an unknown speed throws', () => {
  assert.throws(() => createMatchView(3 as never), /unknown speed/);
  const view = createMatchView(1);
  assert.throws(() => {
    view.speed = 0 as never;
  }, /unknown speed/);
  assert.equal(view.speed, 1);
});

test('rowOf matches entities by index and serial', () => {
  const view = createMatchView(1);
  assert.equal(view.rowOf({ id: 3, serial: 1 }), -1);
  view.push(makeSnapshot({ entities: [unit(2, 1, 1), unit(3, 2, 2, 4), unit(9, 3, 3)] }), 0);
  assert.equal(view.rowOf({ id: 2, serial: 1 }), 0);
  assert.equal(view.rowOf({ id: 3, serial: 4 }), 1);
  assert.equal(view.rowOf({ id: 9, serial: 1 }), 2);
  assert.equal(view.rowOf({ id: 3, serial: 3 }), -1, 'same index, older serial');
  assert.equal(view.rowOf({ id: 4, serial: 1 }), -1, 'index not in the snapshot');
});

test('previousRow matches by index and serial; a new entity or a reused index has none', () => {
  const view = createMatchView(1);
  view.push(makeSnapshot({ tick: 1, entities: [unit(1, 1, 1), unit(2, 2, 2), unit(5, 5, 5)] }), 0);
  assert.equal(view.previousRow(0), -1, 'no previous snapshot');
  view.push(makeSnapshot({ tick: 2, entities: [unit(2, 2, 2), unit(4, 4, 4), unit(5, 5, 5, 2)] }), 33);
  assert.equal(view.previousRow(0), 1, 'index 2 moved from row 1 to row 0');
  assert.equal(view.previousRow(1), -1, 'index 4 is new');
  assert.equal(view.previousRow(2), -1, 'index 5 now has another serial');
  assert.throws(() => view.previousRow(3), /outside/);
});

test('positionOf interpolates by alpha, writes into out, and uses latest for a new entity', () => {
  const view = createMatchView(1);
  view.push(makeSnapshot({ tick: 1, entities: [unit(1, 2, 4), unit(2, 0, 0)] }), 0);
  view.push(makeSnapshot({ tick: 2, entities: [unit(1, 4, 8), unit(2, 6, 6, 2), unit(3, 7, 9)] }), 33);
  const out: GroundPoint = { x: -1, z: -1 };
  assert.equal(view.positionOf(0, 0.25, out), out);
  assert.deepEqual(out, { x: 2.5, z: 5 });
  view.positionOf(0, 1, out);
  assert.deepEqual(out, { x: 4, z: 8 });
  view.positionOf(1, 0.5, out);
  assert.deepEqual(out, { x: 6, z: 6 }, 'reused index: no interpolation from the old entity');
  view.positionOf(2, 0, out);
  assert.deepEqual(out, { x: 7, z: 9 });
});
