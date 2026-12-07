// Zoom step of the match camera (src/render/match/camera.ts): one wheel tick of 100 pixels changes
// the radius by about 12%, about 7 ticks go from the start radius 45 to the closest radius 18, and
// the radius stays from 18 to 95.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { WHEEL_TICK_PIXELS, wheelEventPixels, zoomedRadius } from '../src/render/match/camera.ts';

const START_RADIUS = 45;

function ticksInFrom(radius: number, ticks: number): number {
  let current = radius;
  for (let tick = 0; tick < ticks; tick++) current = zoomedRadius(current, -WHEEL_TICK_PIXELS);
  return current;
}

test('one wheel tick of 100 pixels changes the radius by about 12%', () => {
  assert.equal(WHEEL_TICK_PIXELS, 100);
  const closer = zoomedRadius(START_RADIUS, -WHEEL_TICK_PIXELS) / START_RADIUS;
  const farther = zoomedRadius(START_RADIUS, WHEEL_TICK_PIXELS) / START_RADIUS;
  assert.ok(closer > 0.86 && closer < 0.9, `one tick in: x ${closer}`);
  assert.ok(farther > 1.1 && farther < 1.16, `one tick out: x ${farther}`);
  assert.ok(Math.abs(closer * farther - 1) < 1e-12, 'a tick out undoes a tick in');
});

test('seven ticks go from the start radius 45 to the closest radius 18', () => {
  assert.ok(ticksInFrom(START_RADIUS, 6) > 20, 'six ticks are not enough');
  assert.ok(Math.abs(ticksInFrom(START_RADIUS, 7) - 18) < 1e-9);
});

test('the radius stays from 18 to 95', () => {
  assert.equal(zoomedRadius(18.5, -10 * WHEEL_TICK_PIXELS), 18);
  assert.equal(zoomedRadius(90, 10 * WHEEL_TICK_PIXELS), 95);
  assert.equal(zoomedRadius(30, 0), 30);
});

test('one wheel event zooms at most one tick; small events count as they come', () => {
  assert.equal(wheelEventPixels(300), WHEEL_TICK_PIXELS);
  assert.equal(wheelEventPixels(-800), -WHEEL_TICK_PIXELS);
  assert.equal(wheelEventPixels(-4), -4);
  assert.equal(wheelEventPixels(100), 100);
  assert.throws(() => wheelEventPixels(Number.NaN), /invalid zoom NaN/);
  assert.throws(() => wheelEventPixels(Number.POSITIVE_INFINITY), /invalid zoom/);
});
