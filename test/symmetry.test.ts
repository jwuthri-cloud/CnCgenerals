// Half-turn symmetry of the tie rules (match-spec section 10): on a point-symmetric map the
// half turn of a situation must give the half turn of the result.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { FP_ONE } from '../src/sim/constants.ts';
import { acquireField, createFlowCache, resolveGoalTile } from '../src/sim/flowfield.ts';
import { axisTile, isFarPoint, isFarTile } from '../src/sim/symmetry.ts';
import type { MapData } from '../src/sim/types.ts';
import { blockTile, openMap } from './helpers/tiny-world.ts';

const SIDE = 12;
const LENGTH = SIDE * FP_ONE;

/** A SIDE x SIDE map whose blocked tiles are point-symmetric and not mirror-symmetric. */
function pointSymmetricMap(): MapData {
  const map = openMap(SIDE, SIDE);
  const blocked = [[3, 3], [4, 3], [5, 3], [3, 4], [4, 4], [5, 4], [3, 5], [4, 5], [5, 5], [8, 1], [9, 1], [1, 7], [6, 9]];
  for (const [x, y] of blocked) {
    blockTile(map, x, y);
    blockTile(map, SIDE - 1 - x, SIDE - 1 - y);
  }
  return map;
}

test('a point and its half turn are on opposite halves, except the exact map centre', () => {
  const half = LENGTH / 2;
  for (const p of [0, 1, FP_ONE, half - 1, half, half + 1, LENGTH - 1]) {
    for (const q of [0, 512, half - 1, half, half + 1, LENGTH - FP_ONE]) {
      if (p === half && q === half) continue;
      assert.notEqual(isFarPoint(p, q, SIDE, SIDE), isFarPoint(LENGTH - p, LENGTH - q, SIDE, SIDE), `(${p}, ${q})`);
    }
  }
  for (let tile = 0; tile < SIDE * SIDE; tile++) {
    assert.notEqual(isFarTile(tile, SIDE * SIDE), isFarTile(SIDE * SIDE - 1 - tile, SIDE * SIDE), `tile ${tile}`);
  }
});

test('axisTile is p >> 10 inside a tile and puts a tile boundary on the side of the nearer map edge', () => {
  assert.equal(axisTile(3 * FP_ONE + 1, SIDE, 0, SIDE), 3);
  assert.equal(axisTile(3 * FP_ONE, SIDE, 0, SIDE), 3, 'near half: the tile on the + side');
  assert.equal(axisTile(9 * FP_ONE, SIDE, 0, SIDE), 8, 'far half: the tile on the - side');
  assert.equal(axisTile(6 * FP_ONE, SIDE, 3 * FP_ONE, SIDE), 6, 'centre line, other coordinate near: + side');
  assert.equal(axisTile(6 * FP_ONE, SIDE, 9 * FP_ONE, SIDE), 5, 'centre line, other coordinate far: - side');
});

test('axisTile commutes with the half turn for every point but the exact map centre', () => {
  const half = LENGTH / 2;
  for (let p = 1; p < LENGTH; p += 128) {
    for (const q of [1, FP_ONE, half - FP_ONE, half, half + 512, LENGTH - FP_ONE]) {
      if (p === half && q === half) continue;
      assert.equal(axisTile(LENGTH - p, SIDE, LENGTH - q, SIDE), SIDE - 1 - axisTile(p, SIDE, q, SIDE), `p ${p}, other ${q}`);
    }
  }
});

test('an impassable goal and its half turn resolve to half-turned tiles', () => {
  const map = pointSymmetricMap();
  const last = SIDE * SIDE - 1;
  for (let tile = 0; tile <= last; tile++) {
    assert.equal(resolveGoalTile(map, last - tile), last - resolveGoalTile(map, tile), `tile ${tile}`);
  }
});

test('the flow field toward the half-turned goal is the half-turned field, ties included', () => {
  const map = pointSymmetricMap();
  const last = SIDE * SIDE - 1;
  for (const goal of [0, 13, 26, 70, 100]) {
    const cache = createFlowCache(map);
    const near = Array.from(cache.directions[acquireField(cache, goal)]);
    const turned = createFlowCache(map);
    const far = Array.from(turned.directions[acquireField(turned, last - goal)]);
    for (let tile = 0; tile <= last; tile++) {
      const expected = near[tile] === 255 ? 255 : (near[tile] + 4) & 7;
      assert.equal(far[last - tile], expected, `goal ${goal}, tile ${tile}`);
    }
  }
});
