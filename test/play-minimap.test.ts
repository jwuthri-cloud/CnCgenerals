// Page logic: minimap geometry and base picture (play-spec section 10).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { minimapBase, minimapToWorld, worldToMinimap, type MinimapLayout } from '../src/play/minimap-model.ts';
import { mapRender } from './helpers/snapshots.ts';

const LAYOUT: MinimapLayout = { size: 200, mapWidth: 128, mapHeight: 64 };

test('worldToMinimap: +x to the right, +z up', () => {
  assert.deepEqual(worldToMinimap(LAYOUT, 0, 0), [0, 200]);
  assert.deepEqual(worldToMinimap(LAYOUT, 128, 64), [200, 0]);
  assert.deepEqual(worldToMinimap(LAYOUT, 64, 16), [100, 150]);
});

test('minimapToWorld inverts worldToMinimap and clamps to the map', () => {
  const [px, py] = worldToMinimap(LAYOUT, 37.5, 21.25);
  const point = minimapToWorld(LAYOUT, px, py);
  assert.ok(Math.abs(point.x - 37.5) < 1e-9 && Math.abs(point.z - 21.25) < 1e-9);
  assert.deepEqual(minimapToWorld(LAYOUT, -10, 250), { x: 0, z: 0 });
  assert.deepEqual(minimapToWorld(LAYOUT, 300, -1), { x: 128, z: 64 });
  assert.throws(() => minimapToWorld({ ...LAYOUT, size: 0 }, 1, 1), /positive/);
  assert.throws(() => minimapToWorld(LAYOUT, Number.NaN, 1), /finite/);
});

function pixel(pixels: Uint8ClampedArray, width: number, column: number, row: number): number[] {
  const i = (row * width + column) * 4;
  return [...pixels.subarray(i, i + 4)];
}

test('minimapBase: water blue, impassable dark grey, row 0 is the top row of the map', () => {
  // 2 x 2: tile (0,0) water, tile (1,0) impassable, row 1 passable grass.
  const map = mapRender(2, 2, [5, 40, 40, 40], 10);
  map.passable[1] = 0;
  map.passable[0] = 0;
  const pixels = minimapBase(map);
  assert.equal(pixels.length, 16);
  const water = pixel(pixels, 2, 0, 1);
  const rock = pixel(pixels, 2, 1, 1);
  const grass = pixel(pixels, 2, 0, 0);
  assert.ok(water[2] > water[0] && water[2] > water[1], `water is blue: ${water}`);
  assert.ok(rock[0] === rock[1] && Math.abs(rock[1] - rock[2]) < 8 && rock[0] < 80, `impassable is dark grey: ${rock}`);
  assert.ok(grass[1] > grass[0] && grass[1] > grass[2], `grass is green: ${grass}`);
  assert.deepEqual(pixel(pixels, 2, 0, 0), pixel(pixels, 2, 1, 0));
  for (let i = 3; i < 16; i += 4) assert.equal(pixels[i], 255);
});

test('minimapBase: the colour follows the blend weights and gets lighter with height', () => {
  const map = mapRender(3, 1, [20, 20, 200], 0);
  map.blend.set([0, 0, 255, 255], 4); // tile 1: rock only
  const pixels = minimapBase(map);
  const grassLow = pixel(pixels, 3, 0, 0);
  const rockLow = pixel(pixels, 3, 1, 0);
  const grassHigh = pixel(pixels, 3, 2, 0);
  assert.notDeepEqual(grassLow, rockLow);
  for (let c = 0; c < 3; c++) assert.ok(grassHigh[c] > grassLow[c], `channel ${c} lighter with height`);
});

test('minimapBase: invalid maps throw', () => {
  const zero = mapRender(1, 1, [20], 0);
  zero.blend.set([0, 0, 0, 255]);
  assert.throws(() => minimapBase(zero), /blend weights/);
  assert.throws(() => minimapBase({ ...mapRender(2, 2, [1, 1, 1, 1]), passable: new Uint8Array(3) }), /do not match/);
});
