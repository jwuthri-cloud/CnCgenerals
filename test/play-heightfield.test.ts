// Page logic: tile-corner heights and bilinear ground height (play-spec section 8, "Ground").
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHeightfield } from '../src/play/heightfield.ts';
import { mapRender } from './helpers/snapshots.ts';

function near(actual: number, expected: number, message?: string): void {
  assert.ok(Math.abs(actual - expected) < 1e-6, `${message ?? ''} expected ${expected}, got ${actual}`);
}

// 2 x 2 tiles: row 0 = [10, 20], row 1 = [30, 40].
const SMALL = mapRender(2, 2, [10, 20, 30, 40], 25);

test('a corner is the mean of the 1, 2 or 4 tiles that touch it, times HEIGHT_SCALE', () => {
  const ground = createHeightfield(SMALL);
  assert.equal(ground.corners.length, 9);
  const expected = [1, 1.5, 2, 2, 2.5, 3, 3, 3.5, 4];
  expected.forEach((value, i) => near(ground.corners[i], value, `corner ${i}`));
  near(ground.maxHeight, 4);
  near(ground.waterHeight, 2.45);
  assert.equal(ground.width, 2);
  assert.equal(ground.height, 2);
});

test('heightAt interpolates the four corners of the tile bilinearly', () => {
  const ground = createHeightfield(SMALL);
  near(ground.heightAt(0, 0), 1);
  near(ground.heightAt(1, 1), 2.5);
  near(ground.heightAt(2, 2), 4);
  near(ground.heightAt(0.5, 0.5), 1.75);
  near(ground.heightAt(0.25, 0), 1.125);
  near(ground.heightAt(0, 0.75), 1.75);
  near(ground.heightAt(1.5, 0.5), (1.5 + 2 + 2.5 + 3) / 4);
});

test('heightAt clamps positions outside the map to its edge', () => {
  const ground = createHeightfield(SMALL);
  near(ground.heightAt(-5, -5), 1);
  near(ground.heightAt(9, 9), 4);
  near(ground.heightAt(0.5, -3), 1.25);
  assert.throws(() => ground.heightAt(Number.NaN, 0), /finite/);
});

test('a flat map has its maximum height equal to its ground', () => {
  const ground = createHeightfield(mapRender(3, 3, new Array(9).fill(7)));
  assert.equal(ground.maxHeight, ground.heightAt(1.3, 2.2));
});

test('invalid maps throw', () => {
  assert.throws(() => createHeightfield(mapRender(0, 2, [])), /positive integers/);
  assert.throws(() => createHeightfield(mapRender(2, 2, [1, 2, 3])), /tile heights/);
  assert.throws(() => createHeightfield({ ...SMALL, waterLevel: Number.NaN }), /waterLevel/);
});
