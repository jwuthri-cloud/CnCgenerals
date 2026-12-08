// Oracle of the part "ground" (docs/unity/unity-layer.md, section 7.7): the ground mesh of ground-geometry.ts, the
// baked colours and the water quad of map-terrain.ts, and the fog mask of fog-texture.ts. The C# test is
// dotnet/Rts.Port.Tests/RunGroundTest.cs.
//
// map-terrain.ts and fog-texture.ts keep their bytes inside Babylon.js textures, so this file runs them on Babylon's
// NullEngine and wraps RawTexture.CreateRGBATexture, RawTexture.CreateRTexture and RawTexture.prototype.update to copy
// the bytes they get. The wrappers call the original and are removed when write() ends.
//
// Line formats (the C# test writes the same text):
// - "map <name> width= height= water= heights= blend= passable=" defines a map (play-lines.mjs);
//   "map spike-crossing file=maps/spike-crossing" is the checked-in map. Each map's ground is createHeightfield(map).
// - "counts <map> => vertices=<n> indices=<n>" of groundGeometry.
// - "<array> <map> list => <values>" and "<array> <map> sha256 => <hex>" with <array> one of positions, normals, uvs
//   (each value R(x)) or indices (decimal): the list, or the SHA-256 of the UTF-8 text of that list.
// - "colours <map> <ground map> list => width= height= aniso= pixels=<bytes>" and
//   "colours <map> <ground map> sha256 => width= height= aniso= sha256=<hex of the bytes> row0=<bytes of row 0>":
//   the RGBA bytes of the colour texture, row 0 first.
// - "water <map> => positions=<R list> normals=<R list> indices=<list>": the water quad as float32 values; the
//   indices in the TypeScript's winding.
// - "fog create <width> <height> tiles=<states> => mask=<runs>": the mask bytes (0, 128, 255) at creation.
// - "fog step <dtMs> tiles=<states> => uploaded=false" or "uploaded=true mask=<runs>": the tiles are written into the
//   sight, then update(dtMs) runs; uploaded tells whether the texture got new bytes.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { NullEngine } from '@babylonjs/core/Engines/nullEngine.js';
import { Scene } from '@babylonjs/core/scene.js';
import { RawTexture } from '@babylonjs/core/Materials/Textures/rawTexture.js';
import { VertexBuffer } from '@babylonjs/core/Buffers/buffer.js';
import { R, Text, list, runs, sampler } from './lib/format.mjs';
import { mapLine } from './lib/play-lines.mjs';
import { decodePng } from '../../lib/png.mjs';
import { createHeightfield } from '../../../src/play/heightfield.ts';
import { groundGeometry } from '../../../src/render/match/ground-geometry.ts';
import { createMapTerrain } from '../../../src/render/match/map-terrain.ts';
import { createFogTexture } from '../../../src/render/match/fog-texture.ts';
import { buildMapRender } from '../../../src/render/match/map-loader.ts';

export const name = 'ground';

const root = fileURLToPath(new URL('../../..', import.meta.url));
const SPIKE = 'spike-crossing';
const SPIKE_FOLDER = 'maps/spike-crossing';

function sha256(data) {
  return createHash('sha256').update(data).digest('hex');
}

/** Blend weights and passable flags from a sampler, as randomMap of write-play-oracles.mjs. */
function randomMap(s, width, height, heights, waterLevel) {
  const tiles = width * height;
  const blend = new Uint8Array(tiles * 4);
  for (let tile = 0; tile < tiles; tile++) {
    blend[tile * 4] = s.below(256);
    blend[tile * 4 + 1] = s.below(3) === 0 ? 0 : s.below(256);
    blend[tile * 4 + 2] = s.below(256);
    blend[tile * 4 + 3] = 255;
    if (blend[tile * 4] + blend[tile * 4 + 1] + blend[tile * 4 + 2] === 0) blend[tile * 4] = 1;
  }
  const passable = Uint8Array.from({ length: tiles }, () => (s.below(5) === 0 ? 0 : 1));
  return { width, height, heights: Uint8Array.from(heights), blend, passable, waterLevel };
}

function fixedMap(width, height, heights, blend, passable, waterLevel) {
  return { width, height, heights: Uint8Array.from(heights), blend: Uint8Array.from(blend), passable: Uint8Array.from(passable), waterLevel };
}

/** The maps of the sections; spike-crossing is decoded as test/play-map-loader.test.ts does. */
function maps() {
  const rough = sampler(0x5eed0101);
  const random = sampler(0x5eed0102);
  const row = sampler(0x5eed0103);
  return {
    small: fixedMap(2, 2, [10, 20, 30, 40], [255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 100, 100, 55, 255], [1, 1, 0, 1], 25),
    one: fixedMap(1, 1, [255], [10, 20, 30, 255], [1], 0.5),
    row: randomMap(row, 5, 1, [0, 60, 120, 180, 240], 100),
    column: fixedMap(1, 4, [200, 10, 90, 255], [0, 0, 9, 255, 40, 200, 0, 255, 7, 7, 7, 255, 255, 255, 255, 255], [1, 1, 0, 1], 50.5),
    // The rough ground of test/play-ground-geometry.test.ts on 6 x 6 tiles.
    rough: randomMap(rough, 6, 6, Array.from({ length: 36 }, (_, i) => (i * 97 + ((i * i) % 13) * 31) % 251), 60),
    random16: randomMap(random, 16, 16, Array.from({ length: 256 }, () => random.below(256)), 100),
    // Tile 0 lies exactly at the water level and is impassable: it is dry, so it is full rock. Tile 2 is wet and
    // impassable: its rock share comes from the slope.
    shore: fixedMap(2, 2, [50, 50, 49, 51], [255, 0, 0, 255, 255, 0, 0, 255, 255, 0, 0, 255, 255, 0, 0, 255], [0, 1, 0, 0], 50),
    // One step in the middle: the highest corner is 0.025, below HEIGHT_SCALE, so the lightness is 1 / HEIGHT_SCALE.
    low: fixedMap(3, 3, [0, 0, 0, 0, 1, 0, 0, 0, 0], Array.from({ length: 36 }, (_, i) => (i % 4 === 1 || i % 4 === 3 ? 255 : 0)), [1, 1, 1, 1, 1, 1, 1, 1, 1], 0),
  };
}

function spikeCrossing() {
  const read = (file) => readFileSync(`${root}/${SPIKE_FOLDER}/${file}`);
  const toRgba = (image) => {
    const data = new Uint8ClampedArray(image.width * image.height * 4);
    for (let pixel = 0; pixel < image.width * image.height; pixel++) {
      for (let channel = 0; channel < 4; channel++) {
        // Grayscale expands to r = g = b with alpha 255, as the browser decodes it.
        data[pixel * 4 + channel] = image.channels === 1 ? (channel === 3 ? 255 : image.data[pixel]) : image.data[pixel * 4 + channel];
      }
    }
    return { width: image.width, height: image.height, data };
  };
  return buildMapRender({
    mapJson: JSON.parse(read('map.json').toString('utf8')),
    entitiesJson: JSON.parse(read('entities.json').toString('utf8')),
    sourceHashes: { 'height.png': sha256(read('height.png')), 'blend.png': sha256(read('blend.png')), 'entities.json': sha256(read('entities.json')) },
    heightImage: toRgba(decodePng(read('height.png'))),
    blendImage: toRgba(decodePng(read('blend.png'))),
  });
}

/** Writes the map line and returns the map. */
function defineMap(t, mapName, all) {
  if (mapName === SPIKE) {
    t.line(`map ${SPIKE} file=${SPIKE_FOLDER}`);
    return all[SPIKE];
  }
  return mapLine(t, mapName, all[mapName]);
}

function geometrySection(t, mapName, all, form) {
  t.section(`geometry ${mapName}`);
  const map = defineMap(t, mapName, all);
  const geometry = groundGeometry(createHeightfield(map));
  t.run(`counts ${mapName}`, () => `vertices=${geometry.positions.length / 3} indices=${geometry.indices.length}`);
  const arrays = [
    ['positions', list(geometry.positions, R)],
    ['normals', list(geometry.normals, R)],
    ['uvs', list(geometry.uvs, R)],
    ['indices', list(geometry.indices)],
  ];
  for (const [array, text] of arrays) t.run(`${array} ${mapName} ${form}`, () => (form === 'list' ? text : sha256(text)));
}

/** Runs createMapTerrain and returns the scene's water mesh and the bytes given to CreateRGBATexture. */
function bake(scene, captured, map, ground) {
  captured.length = 0;
  const terrain = createMapTerrain({ scene }, map, ground);
  if (captured.length !== 1) throw new Error(`ground oracle: expected one colour texture, captured ${captured.length}`);
  const water = scene.getMeshByName('match-water');
  const result = { ...captured[0], water };
  return { result, dispose: () => terrain.dispose() };
}

function coloursText(bytes, form) {
  const head = `width=${bytes.width} height=${bytes.height} aniso=${bytes.texture.anisotropicFilteringLevel}`;
  if (form === 'list') return `${head} pixels=${list(bytes.data)}`;
  return `${head} sha256=${sha256(bytes.data)} row0=${list(bytes.data.subarray(0, bytes.width * 4))}`;
}

function coloursSection(t, scene, captured, mapName, all, form) {
  t.section(`colours ${mapName}`);
  const map = defineMap(t, mapName, all);
  t.run(`colours ${mapName} ${mapName} ${form}`, () => {
    const baked = bake(scene, captured, map, createHeightfield(map));
    baked.dispose();
    return coloursText(baked.result, form);
  });
}

function waterSection(t, scene, captured, all, sectionName, mapNames) {
  t.section(sectionName);
  for (const mapName of mapNames) {
    const map = defineMap(t, mapName, all);
    t.run(`water ${mapName}`, () => {
      const baked = bake(scene, captured, map, createHeightfield(map));
      const water = baked.result.water;
      // The engine keeps the vertex data in float32 buffers.
      const positions = Float32Array.from(water.getVerticesData(VertexBuffer.PositionKind));
      const normals = Float32Array.from(water.getVerticesData(VertexBuffer.NormalKind));
      const indices = Array.from(water.getIndices());
      baked.dispose();
      return `positions=${list(positions, R)} normals=${list(normals, R)} indices=${list(indices)}`;
    });
  }
}

function coloursErrors(t, scene, captured, all) {
  t.section('colours errors');
  const small = defineMap(t, 'small', all);
  const row = defineMap(t, 'row', all);
  const column = defineMap(t, 'column', all);
  const cases = [
    ['small', 'row', small, row],
    ['row', 'column', row, column],
    ['column', 'small', column, small],
  ];
  for (const [mapName, groundName, map, groundMap] of cases) {
    t.run(`colours ${mapName} ${groundName} list`, () => {
      const baked = bake(scene, captured, map, createHeightfield(groundMap));
      baked.dispose();
      return coloursText(baked.result, 'list');
    });
  }
}

/** The fog cases share one fog texture per "fog create" line, as the C# test does. */
function fogLines(t, scene, fogCapture, lines) {
  let sight = null;
  let fog = null;
  for (const line of lines) {
    const [kind, ...rest] = line;
    if (kind === 'create') {
      const [width, height, tiles] = rest;
      if (fog !== null) fog.dispose();
      sight = { tiles: Uint8Array.from(tiles) };
      fog = null;
      t.run(`fog create ${width} ${height} tiles=${list(tiles)}`, () => {
        fogCapture.created = null;
        fog = createFogTexture({ scene }, sight, { width, height });
        if (fogCapture.created === null) throw new Error('ground oracle: the fog texture was not captured');
        return `mask=${runs(fogCapture.created)}`;
      });
      continue;
    }
    const [dtMs, tiles] = rest;
    sight.tiles.set(tiles);
    t.run(`fog step ${String(dtMs)} tiles=${list(tiles)}`, () => {
      fogCapture.updated = null;
      fog.update(dtMs);
      return fogCapture.updated === null ? 'uploaded=false' : `uploaded=true mask=${runs(fogCapture.updated)}`;
    });
  }
  if (fog !== null) fog.dispose();
}

function fogSections(t, scene, fogCapture) {
  t.section('fog cadence');
  fogLines(t, scene, fogCapture, [
    ['create', 3, 2, [0, 0, 0, 0, 0, 0]],
    ['step', 50, [2, 0, 0, 0, 0, 0]],
    ['step', 49.999, [2, 0, 0, 0, 0, 0]],
    ['step', 0.001, [2, 0, 0, 0, 0, 0]],
    ['step', 100, [2, 0, 0, 0, 0, 0]],
    ['step', 250, [1, 1, 2, 0, 0, 0]],
    ['step', 30, [0, 0, 0, 0, 0, 0]],
    ['step', 70, [0, 0, 0, 0, 0, 0]],
    ['step', 0, [2, 2, 2, 2, 2, 2]],
    ['step', 99.99999999999999, [2, 2, 2, 2, 2, 2]],
    ['step', 1e-14, [2, 2, 2, 2, 2, 2]],
  ]);
  t.section('fog errors');
  fogLines(t, scene, fogCapture, [
    ['create', 3, 2, [0, 0, 0, 0, 0]],
    ['create', 3, 2, [0, 0, 0, 0, 0, 0, 0]],
    ['create', 3, 2, [0, 0, 3, 0, 0, 0]],
    ['create', 3, 2, [0, 0, 4, 0, 0, 0]],
    ['create', 3, 2, [1, 1, 1, 1, 1, 1]],
    // The tile before the unknown state is written, and the sum starts again from 0.
    ['step', 100, [0, 3, 1, 1, 1, 1]],
    ['step', 99, [0, 1, 1, 1, 1, 1]],
    ['step', 1, [0, 1, 1, 1, 1, 1]],
    ['step', 100, [2, 2, 2, 2, 2, 255]],
    ['step', 100, [0, 0, 0, 0, 0, 0]],
  ]);
}

/** The sum restarts from 0 before the tiles are copied, so a step that throws still restarts it. */
function fogReset(t, scene, fogCapture) {
  t.section('fog reset before copy');
  fogLines(t, scene, fogCapture, [
    ['create', 3, 2, [1, 1, 1, 1, 1, 1]],
    ['step', 100, [0, 3, 1, 1, 1, 1]],
    // 99 ms after the restart: no upload, though tile 0 changed. Without the restart the sum would be 199.
    ['step', 99, [2, 1, 1, 1, 1, 1]],
    ['step', 1, [2, 1, 1, 1, 1, 1]],
    // A step that is not a number makes the sum NaN, which is not below the interval: the tiles are copied.
    ['step', Number.NaN, [0, 0, 0, 0, 0, 0]],
  ]);
}

export function write() {
  const engine = new NullEngine();
  const scene = new Scene(engine);
  const captured = [];
  const fogCapture = { created: null, updated: null };
  const originalRgba = RawTexture.CreateRGBATexture;
  const originalR = RawTexture.CreateRTexture;
  const originalUpdate = RawTexture.prototype.update;
  RawTexture.CreateRGBATexture = function (data, width, height, ...rest) {
    const texture = originalRgba.call(this, data, width, height, ...rest);
    captured.push({ data: Uint8Array.from(data), width, height, texture });
    return texture;
  };
  RawTexture.CreateRTexture = function (data, ...rest) {
    fogCapture.created = Uint8Array.from(data);
    return originalR.call(this, data, ...rest);
  };
  RawTexture.prototype.update = function (data) {
    fogCapture.updated = Uint8Array.from(data);
    return originalUpdate.call(this, data);
  };
  try {
    const t = new Text();
    const all = { ...maps(), [SPIKE]: spikeCrossing() };
    for (const mapName of ['small', 'one', 'row', 'column', 'rough']) geometrySection(t, mapName, all, 'list');
    for (const mapName of ['random16', SPIKE]) geometrySection(t, mapName, all, 'sha256');
    for (const mapName of ['small', 'one', 'row', 'column', 'rough']) coloursSection(t, scene, captured, mapName, all, 'list');
    for (const mapName of ['random16', SPIKE]) coloursSection(t, scene, captured, mapName, all, 'sha256');
    coloursErrors(t, scene, captured, all);
    waterSection(t, scene, captured, all, 'water', ['small', 'one', 'rough']);
    fogSections(t, scene, fogCapture);
    // Added cases: each reaches a branch or a value that the sections above leave open.
    for (const mapName of ['shore', 'low']) coloursSection(t, scene, captured, mapName, all, 'list');
    // Maps that are not square: the quad's x reaches the width and its z the height.
    waterSection(t, scene, captured, all, 'water oblong', ['row', 'column']);
    fogReset(t, scene, fogCapture);
    return t.toString();
  } finally {
    RawTexture.CreateRGBATexture = originalRgba;
    RawTexture.CreateRTexture = originalR;
    RawTexture.prototype.update = originalUpdate;
    scene.dispose();
    engine.dispose();
  }
}
