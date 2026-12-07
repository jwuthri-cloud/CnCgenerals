import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createFrameTimes } from '../src/web/play/frame-times.ts';

test('no frame gives no stats and a frame rate of 0', () => {
  const times = createFrameTimes(4);
  assert.equal(times.stats(), null);
  assert.equal(times.frameRate(10), 0);
});

test('stats cover only the last `capacity` frames', () => {
  const times = createFrameTimes(4);
  times.add(100, 50, true); // pushed out by the four frames below
  for (const interval of [10, 20, 30, 40]) times.add(interval, interval / 10, false);
  assert.deepEqual(times.stats(), { p50Ms: 20, p95Ms: 40, maxMs: 40, cpuP95Ms: 4, samples: 4, hidden: false });
});

test('one hidden frame in the window marks the stats hidden', () => {
  const times = createFrameTimes(3);
  times.add(16, 2, false);
  times.add(500, 2, true);
  assert.equal(times.stats()?.hidden, true);
  times.add(16, 2, false);
  times.add(16, 2, false);
  times.add(16, 2, false);
  assert.equal(times.stats()?.hidden, false);
});

test('the frame rate uses the most recent frames', () => {
  const times = createFrameTimes(8);
  times.add(100, 1, false);
  times.add(10, 1, false);
  times.add(10, 1, false);
  assert.equal(times.frameRate(2), 100);
  assert.equal(Math.round(times.frameRate(50)), 25);
});

test('invalid samples throw', () => {
  const times = createFrameTimes(2);
  assert.throws(() => times.add(Number.NaN, 1, false), /interval must be a finite number/);
  assert.throws(() => times.add(1, -1, false), /CPU time must be a finite number/);
  assert.throws(() => createFrameTimes(0), /capacity must be a positive integer/);
  assert.throws(() => times.frameRate(0), /recent must be a positive integer/);
});
