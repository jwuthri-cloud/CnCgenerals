// Page logic: the ground point under a ray (play-spec section 8, "Ground").
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHeightfield } from '../src/play/heightfield.ts';
import { pickGround } from '../src/play/picking.ts';
import { mapRender } from './helpers/snapshots.ts';

const FLAT = createHeightfield(mapRender(8, 8, new Array(64).fill(20))); // ground at 2.0
// Heights grow with x: tile x has height 10 * x.
const SLOPE = createHeightfield(mapRender(16, 16, Array.from({ length: 256 }, (_, tile) => 10 * (tile % 16))));

test('flat ground: the exact point where the ray meets it', () => {
  const point = pickGround([3.3, 10, 2.7], [0.5, -1, 0.25], FLAT);
  assert.ok(point !== null);
  assert.ok(Math.abs(point.x - 7.3) < 1e-9, `x ${point.x}`);
  assert.ok(Math.abs(point.z - 4.7) < 1e-9, `z ${point.z}`);
  assert.deepEqual(pickGround([5, 3, 5], [0, -1, 0], FLAT), { x: 5, z: 5 });
});

test('a slope: the point lies on the ground and the ray is above the ground just before it', () => {
  const origin = [1, 30, 8] as const;
  const direction = [1, -1.5, 0.2] as const;
  const point = pickGround(origin, direction, SLOPE);
  assert.ok(point !== null);
  const t = (point.x - origin[0]) / direction[0];
  const rayHeight = origin[1] + direction[1] * t;
  assert.ok(Math.abs(rayHeight - SLOPE.heightAt(point.x, point.z)) < 0.01, `ray ${rayHeight}, ground ${SLOPE.heightAt(point.x, point.z)}`);
  assert.ok(Math.abs(point.z - (origin[2] + direction[2] * t)) < 1e-9, 'the point is on the ray');
  for (const before of [0, t * 0.5, t - 0.01]) {
    const x = origin[0] + direction[0] * before;
    const z = origin[2] + direction[2] * before;
    assert.ok(origin[1] + direction[1] * before > SLOPE.heightAt(x, z), `above the ground at t = ${before}`);
  }
});

test('the direction need not be normalised', () => {
  const short = pickGround([1, 30, 8], [1, -1.5, 0.2], SLOPE);
  const long = pickGround([1, 30, 8], [10, -15, 2], SLOPE);
  assert.ok(short !== null && long !== null);
  assert.ok(Math.abs(short.x - long.x) < 0.01 && Math.abs(short.z - long.z) < 0.01);
});

test('a ray that starts above and outside the map enters its box and hits', () => {
  const point = pickGround([-10, 50, -10], [1, -3, 1], FLAT);
  assert.ok(point !== null);
  assert.ok(Math.abs(point.x - 6) < 1e-9 && Math.abs(point.z - 6) < 1e-9, `${point.x}, ${point.z}`);
});

test('a ray that misses the map gives null', () => {
  assert.equal(pickGround([-5, 10, 4], [0, -1, 0], FLAT), null, 'straight down beside the map');
  assert.equal(pickGround([20, 10, 4], [1, -1, 0], FLAT), null, 'away from the map');
  assert.equal(pickGround([4, 10, 4], [10, -0.5, 0], FLAT), null, 'leaves the map before it reaches the ground');
});

test('a ray that points up gives null', () => {
  assert.equal(pickGround([4, 10, 4], [0.1, 1, 0], FLAT), null, 'from above the box');
  assert.equal(pickGround([4, 2.5, 4], [0.1, 1, 0], FLAT), null, 'from inside the box, above the ground');
});

test('a ray that starts below the ground inside the map hits at once', () => {
  assert.deepEqual(pickGround([4, 1, 4], [0, 1, 0], FLAT), { x: 4, z: 4 });
});

test('a zero or non-finite vector throws', () => {
  assert.throws(() => pickGround([4, 10, 4], [0, 0, 0], FLAT), /must not be zero/);
  assert.throws(() => pickGround([4, Number.NaN, 4], [0, -1, 0], FLAT), /origin/);
  assert.throws(() => pickGround([4, 10, 4], [0, -Infinity, 0], FLAT), /direction/);
});
