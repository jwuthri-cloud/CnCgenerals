// Map loader (play-spec section 11): the pure part, from parsed JSON, hashes and decoded pixels to MapRender, with
// every check. A hand-made 4 x 4 map, and the real maps/spike-crossing/ decoded with the project's PNG codec.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { buildMapRender, type DecodedImage, type MapFiles } from '../src/render/match/map-loader.ts';

type PngImage = { width: number; height: number; channels: number; data: Uint8Array };
// The codec is plain JavaScript under tools/; load it by URL so that the type-check skips it.
const PNG_MODULE_URL = new URL('../tools/lib/png.mjs', import.meta.url).href;
const { decodePng } = (await import(PNG_MODULE_URL)) as { decodePng(bytes: Uint8Array): PngImage };

const SIDE = 4;
const WATER_LEVEL = 10;
/** Row-major, row 0 = tileY 0. Tile (2, 1) lies under water; no step is steeper than maxSlope. */
const HEIGHTS = [
  20, 21, 22, 23,
  24, 25, 5, 26,
  27, 28, 29, 30,
  31, 32, 33, 34,
];
const PASSABLE = HEIGHTS.map((height) => (height < WATER_LEVEL ? 0 : 1));
const HASHES = { 'height.png': 'a'.repeat(64), 'blend.png': 'b'.repeat(64), 'entities.json': 'c'.repeat(64) };

function grayImage(values: readonly number[], width = SIDE, height = SIDE): DecodedImage {
  const data = new Uint8ClampedArray(width * height * 4);
  values.forEach((value, i) => data.set([value, value, value, 255], i * 4));
  return { width, height, data };
}

function blendImage(): DecodedImage {
  const data = new Uint8ClampedArray(SIDE * SIDE * 4);
  for (let tile = 0; tile < SIDE * SIDE; tile++) data.set([255 - tile * 10, tile * 10, 0, 255], tile * 4);
  return { width: SIDE, height: SIDE, data };
}

function files(): MapFiles {
  return {
    mapJson: {
      format: 1,
      name: 'tiny',
      width: SIDE,
      height: SIDE,
      passable: Buffer.from(PASSABLE).toString('base64'),
      players: [
        { tileX: 0, tileY: 0 },
        { tileX: 3, tileY: 3 },
      ],
      resources: [],
      sources: { ...HASHES },
    },
    entitiesJson: { name: 'tiny', waterLevel: WATER_LEVEL, maxSlope: 30, players: [], resources: [] },
    sourceHashes: { ...HASHES },
    heightImage: grayImage(HEIGHTS),
    blendImage: blendImage(),
  };
}

test('builds the MapRender: heights from the red channel, blend weights, passable tiles and water level, row 0 = tileY 0', () => {
  const input = files();
  const render = buildMapRender(input);
  assert.equal(render.width, SIDE);
  assert.equal(render.height, SIDE);
  assert.deepEqual(Array.from(render.heights), HEIGHTS);
  assert.deepEqual(Array.from(render.passable), PASSABLE);
  assert.deepEqual(Array.from(render.blend), Array.from(input.blendImage.data));
  assert.equal(render.waterLevel, WATER_LEVEL);
  assert.equal(render.heights[1 * SIDE + 2], 5, 'tile (2, 1) is pixel (2, 1)');
});

test('the red channel alone gives the height', () => {
  const input = files();
  for (let tile = 0; tile < SIDE * SIDE; tile++) input.heightImage.data[tile * 4 + 1] = 0;
  assert.deepEqual(Array.from(buildMapRender(input).heights), HEIGHTS);
});

test('a source file whose hash differs from map.json throws and names the bake tool', () => {
  for (const file of Object.keys(HASHES)) {
    const input = files();
    input.sourceHashes = { ...HASHES, [file]: 'd'.repeat(64) };
    assert.throws(() => buildMapRender(input), new RegExp(`${file.replace('.', '\\.')} has SHA-256 d{64}.*run tools/bake-map\\.mjs`));
  }
});

test('a missing hash throws', () => {
  const input = files();
  input.sourceHashes = { 'height.png': HASHES['height.png'], 'blend.png': HASHES['blend.png'] };
  assert.throws(() => buildMapRender(input), /entities\.json has SHA-256 undefined/);
});

test('a picture whose size differs from the map throws', () => {
  const tall = files();
  tall.heightImage = grayImage([...HEIGHTS, 1, 2, 3, 4], SIDE, SIDE + 1);
  assert.throws(() => buildMapRender(tall), /height\.png is 4 x 5 pixels, the map is 4 x 4 tiles/);
  const wide = files();
  wide.blendImage = { width: SIDE + 1, height: SIDE, data: new Uint8ClampedArray((SIDE + 1) * SIDE * 4) };
  assert.throws(() => buildMapRender(wide), /blend\.png is 5 x 4 pixels/);
});

test('pixel data of the wrong length throws', () => {
  const input = files();
  input.heightImage = { width: SIDE, height: SIDE, data: new Uint8ClampedArray(SIDE * SIDE) };
  assert.throws(() => buildMapRender(input), /height\.png has 16 bytes of pixels, expected 64 \(RGBA\)/);
});

test('a blend pixel that is not opaque or has no weight throws', () => {
  const transparent = files();
  transparent.blendImage.data[5 * 4 + 3] = 254;
  assert.throws(() => buildMapRender(transparent), /blend\.png pixel 5 has alpha 254, expected 255/);
  const empty = files();
  empty.blendImage.data.set([0, 0, 0, 255], 7 * 4);
  assert.throws(() => buildMapRender(empty), /blend\.png pixel 7 has no weight/);
});

test('heights that do not give the passable tiles of map.json throw (a decode with colour conversion)', () => {
  const input = files();
  input.heightImage = grayImage(HEIGHTS.map((height) => (height === 5 ? 12 : height)));
  assert.throws(() => buildMapRender(input), /height\.png gives tile \(2, 1\) passable, map\.json says otherwise/);
  const steep = files();
  steep.entitiesJson = { name: 'tiny', waterLevel: WATER_LEVEL, maxSlope: 3, players: [], resources: [] };
  assert.throws(() => buildMapRender(steep), /gives tile \(\d, \d\) impassable/);
});

test('entities.json: wrong name, bad water level or slope, not an object', () => {
  const cases: [unknown, RegExp][] = [
    [{ name: 'other', waterLevel: 10, maxSlope: 30 }, /entities\.json names map "other", map\.json names "tiny"/],
    [{ name: 'tiny', waterLevel: 10.5, maxSlope: 30 }, /"waterLevel" must be an integer in \[0, 255\], got 10\.5/],
    [{ name: 'tiny', waterLevel: 256, maxSlope: 30 }, /"waterLevel" must be an integer/],
    [{ name: 'tiny', waterLevel: '10', maxSlope: 30 }, /"waterLevel" must be an integer/],
    [{ name: 'tiny', waterLevel: 10 }, /"maxSlope" must be an integer in \[0, 255\], got undefined/],
    [null, /entities\.json must hold an object/],
    [[1, 2], /entities\.json must hold an object/],
  ];
  for (const [entitiesJson, error] of cases) {
    const input = files();
    input.entitiesJson = entitiesJson;
    assert.throws(() => buildMapRender(input), error);
  }
});

test('an invalid map.json throws the error of parseMapFile', () => {
  const input = files();
  input.mapJson = { ...(input.mapJson as object), width: 0 };
  assert.throws(() => buildMapRender(input), /invalid map file at width/);
});

test('the checked-in map spike-crossing loads with its real hashes and pictures', () => {
  const folder = join(import.meta.dirname, '..', 'maps', 'spike-crossing');
  const read = (file: string): Buffer => readFileSync(join(folder, file));
  const sha256 = (file: string): string => createHash('sha256').update(read(file)).digest('hex');
  const toRgba = (image: PngImage): DecodedImage => {
    const data = new Uint8ClampedArray(image.width * image.height * 4);
    for (let pixel = 0; pixel < image.width * image.height; pixel++) {
      for (let channel = 0; channel < 4; channel++) {
        // Grayscale expands to r = g = b with alpha 255, as the browser decodes it.
        data[pixel * 4 + channel] = image.channels === 1 ? (channel === 3 ? 255 : image.data[pixel]) : image.data[pixel * 4 + channel];
      }
    }
    return { width: image.width, height: image.height, data };
  };
  const render = buildMapRender({
    mapJson: JSON.parse(read('map.json').toString('utf8')),
    entitiesJson: JSON.parse(read('entities.json').toString('utf8')),
    sourceHashes: { 'height.png': sha256('height.png'), 'blend.png': sha256('blend.png'), 'entities.json': sha256('entities.json') },
    heightImage: toRgba(decodePng(read('height.png'))),
    blendImage: toRgba(decodePng(read('blend.png'))),
  });
  assert.equal(render.width, 128);
  assert.equal(render.height, 128);
  assert.equal(render.waterLevel, 48);
  assert.equal(render.heights.length, 128 * 128);
  assert.equal(render.blend.length, 128 * 128 * 4);
});
