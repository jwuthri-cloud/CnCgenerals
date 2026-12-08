// The oracle of the part "overlay" of Rts.Run, sections footprint, rings, ghost and markers
// (docs/unity/unity-layer.md, section 7.7). The C# twin is dotnet/Rts.Port.Tests/RunOverlayTest.cs.
//
// The footprint section calls footprintGround of src/render/match/footprint.ts. The other sections run the real
// drawing code of the browser build (rings.ts, ghost.ts, markers.ts) under Babylon.js's NullEngine, with no window
// and no WebGL, and read the values from the meshes that the code fills:
// - rings and markers: the thin-instance matrices (16 floats per instance) and the instance colours (4 floats per
//   instance). These are internal fields of Babylon.js 9.35; the file stops with a clear error when they are missing.
// - ghost: the mesh position and scaling and the material's emissive colour and alpha (doubles).
//
// Line formats, the same on both sides:
//   map <name> ...                                       a MapRender (lib/play-lines.mjs); both sides build its heightfield
//   footprint <map> <x0> <z0> <side> => <min>,<max>
//   rings <map> <item>;<item>... => <mark>;<mark>...     item ring:<x>:<z>:<size> or square:<x>:<z>:<size>, "-" for none;
//                                                        mark ring:<m0>:<m12>:<m13>:<m14> or square:<m0>:<m12>:<m13>:<m14>
//                                                        (size, x, y, z) in the order of the items, "-" for none
//   ghost <map> <tileX> <tileY> <footprint> <state> => <x>,<y>,<z>,<side>,<r>,<g>,<b>,<alpha>
//   ghost <map> null => -
//   add <x> <z> <kind> => ok                             one marker pool for the whole section
//   update <map> <dtMs> => <marker>;<marker>...          x:y:z:diameter:r:g:b:a per live slot in slot order, "-" for none
// A value read from a Float32Array prints with R; the C# casts its double to float first. A double prints with R.
import { NullEngine } from '@babylonjs/core/Engines/nullEngine.js';
import { Scene } from '@babylonjs/core/scene.js';
import { createHeightfield } from '../../../src/play/heightfield.ts';
import { footprintGround } from '../../../src/render/match/footprint.ts';
import { createGhost } from '../../../src/render/match/ghost.ts';
import { createMarkers } from '../../../src/render/match/markers.ts';
import { createRings } from '../../../src/render/match/rings.ts';
import { mapRender } from '../../../test/helpers/snapshots.ts';
import { R, Text, sampler } from './lib/format.mjs';
import { mapLine } from './lib/play-lines.mjs';

export const name = 'overlay';

const MATRIX_STRIDE = 16;
const COLOR_STRIDE = 4;

/** "-" for an empty list, else the items joined by ";" (the items hold ":" and ","). */
function marks(items) {
  return items.length === 0 ? '-' : items.join(';');
}

/** The thin-instance matrices of a mesh. Throws a plain Error before any case runs (never inside a case). */
function matrixData(mesh) {
  const data = mesh?._thinInstanceDataStorage?.matrixData;
  if (!(data instanceof Float32Array)) {
    throw new Error(`overlay oracle: mesh ${mesh?.name} has no _thinInstanceDataStorage.matrixData; the Babylon.js internals changed`);
  }
  return data;
}

/** The thin-instance colour buffer of a mesh (Babylon.js keeps the kind "color" as "instanceColor"). Same rule as matrixData. */
function colorData(mesh) {
  const data = mesh?._userThinInstanceBuffersStorage?.data?.instanceColor;
  if (!(data instanceof Float32Array)) {
    throw new Error(`overlay oracle: mesh ${mesh?.name} has no _userThinInstanceBuffersStorage.data.instanceColor; the Babylon.js internals changed`);
  }
  return data;
}

/** The render context that rings.ts, ghost.ts and markers.ts read: the scene and heightAt. */
function contextOf(engine, scene, ground) {
  return { engine, scene, camera: null, shadows: null, options: { bench: false }, heightAt: ground.heightAt };
}

/** An 8 x 8 map with heights from a fixed sampler: hills and steps, so that corners differ. */
function hillyMap(seed) {
  const s = sampler(seed);
  const heights = [];
  for (let k = 0; k < 64; k++) heights.push(s.below(60));
  return mapRender(8, 8, heights);
}

function footprintSection(t) {
  t.section('footprint');
  const map = mapLine(t, 'mixed', mapRender(3, 3, [0, 10, 20, 5, 15, 25, 30, 0, 7]));
  const ground = createHeightfield(map);
  const cases = [
    [0, 0, 1],
    [1, 1, 2],
    [0.5, 0.5, 1],
    [-2, -2, 1],
    [2, 2, 1],
    [0, 0, 3],
    [1, 1, 0],
    [0, 0, -1],
    [1.25, 0.75, 2],
  ];
  for (const [x0, z0, side] of cases) {
    t.run(`footprint mixed ${String(x0)} ${String(z0)} ${side}`, () => {
      const out = footprintGround(ground.heightAt, x0, z0, side, { min: 0, max: 0 });
      return `${R(out.min)},${R(out.max)}`;
    });
  }
}

function ringItemText(item) {
  return `${item.square ? 'square' : 'ring'}:${String(item.x)}:${String(item.z)}:${String(item.size)}`;
}

function ringsSection(t, engine) {
  t.section('rings');
  const map = mapLine(t, 'hills', hillyMap(0x0e010001));
  const ground = createHeightfield(map);
  const ring = (x, z, size) => ({ x, z, size, square: false });
  const square = (x, z, size) => ({ x, z, size, square: true });
  const many = [];
  for (let k = 0; k < 257; k++) many.push(ring(0.5 + (k % 16) * 0.5, 0.5 + Math.floor(k / 16) * 0.5, 1.015625));
  const cases = [
    [],
    [ring(2.5, 3.25, 1.015625)],
    [square(3, 4, 2)],
    [square(5.5, 5.5, 3)],
    [ring(1, 1, 1.6), ring(6.75, 2.125, 2.275), ring(7.9, 7.9, 0.8125)],
    [ring(4.2, 1.3, 1.6), square(2.5, 2.5, 1), ring(0.1, 6.6, 2.275), square(6, 6, 4)],
    many,
  ];
  for (const items of cases) {
    const scene = new Scene(engine);
    const rings = createRings(contextOf(engine, scene, ground));
    const ringMatrices = matrixData(scene.getMeshByName('match-rings'));
    const squareMatrices = matrixData(scene.getMeshByName('match-squares'));
    const input = `rings hills ${items.length === 0 ? '-' : items.map(ringItemText).join(';')}`;
    t.run(input, () => {
      rings.update(items);
      const out = [];
      let ringCount = 0;
      let squareCount = 0;
      for (const item of items) {
        const data = item.square ? squareMatrices : ringMatrices;
        const m = (item.square ? squareCount++ : ringCount++) * MATRIX_STRIDE;
        out.push(`${item.square ? 'square' : 'ring'}:${R(data[m])}:${R(data[m + 12])}:${R(data[m + 13])}:${R(data[m + 14])}`);
      }
      return marks(out);
    });
    rings.dispose();
    scene.dispose();
  }
}

function ghostSection(t, engine) {
  t.section('ghost');
  const map = mapLine(t, 'hills', hillyMap(0x0e010002));
  const ground = createHeightfield(map);
  const cases = [
    null,
    [2, 3, 2, 'ok'],
    [2, 3, 2, 'blocked'],
    [2, 3, 2, 'pending'],
    [0, 0, 1, 'ok'],
    [1, 4, 3, 'blocked'],
    [3, 1, 4, 'pending'],
    [6, 6, 3, 'ok'],
    [-1, -1, 2, 'blocked'],
    // tileX and tileY differ, and the footprint at (tileY, tileX) has another highest corner: a swapped pair of
    // arguments in the call of footprintGround gives another height.
    [5, 1, 2, 'ok'],
    [1, 5, 2, 'pending'],
    [4, 0, 1, 'blocked'],
    [2, 2, 0, 'ok'],
    [2, 2, -2, 'ok'],
    [2, 2, 2, 'maybe'],
  ];
  for (const ghostCase of cases) {
    const scene = new Scene(engine);
    const ghost = createGhost(contextOf(engine, scene, ground));
    const mesh = scene.getMeshByName('placement-ghost');
    const state = ghostCase === null ? null : { tileX: ghostCase[0], tileY: ghostCase[1], footprint: ghostCase[2], state: ghostCase[3] };
    const input = state === null ? 'ghost hills null' : `ghost hills ${state.tileX} ${state.tileY} ${state.footprint} ${state.state}`;
    t.run(input, () => {
      ghost.update(state);
      if (!mesh.isVisible) return '-';
      const color = mesh.material.emissiveColor;
      return [mesh.position.x, mesh.position.y, mesh.position.z, mesh.scaling.x, color.r, color.g, color.b, mesh.material.alpha].map(R).join(',');
    });
    ghost.dispose();
    scene.dispose();
  }
}

function markersSection(t, engine) {
  t.section('markers');
  const map = mapLine(t, 'hills', hillyMap(0x0e010003));
  const ground = createHeightfield(map);
  const scene = new Scene(engine);
  const markers = createMarkers(contextOf(engine, scene, ground));
  const mesh = scene.getMeshByName('order-markers');
  const matrices = matrixData(mesh);
  const colors = colorData(mesh);
  const add = (x, z, kind) => t.run(`add ${String(x)} ${String(z)} ${kind}`, () => {
    markers.add(x, z, kind);
    return 'ok';
  });
  const update = (dtMs) => t.run(`update hills ${String(dtMs)}`, () => {
    markers.update(dtMs);
    const out = [];
    for (let k = 0; k < mesh.thinInstanceCount; k++) {
      const m = k * MATRIX_STRIDE;
      const c = k * COLOR_STRIDE;
      out.push([matrices[m + 12], matrices[m + 13], matrices[m + 14], matrices[m], colors[c], colors[c + 1], colors[c + 2], colors[c + 3]].map(R).join(':'));
    }
    return marks(out);
  });
  update(0);
  add(3, 4, 'move');
  update(0);
  update(16.7);
  update(150);
  add(5.25, 6, 'attack');
  update(300);
  // The first marker passes 600 ms here and is drawn once more, with alpha 0.
  update(200);
  update(1);
  update(120);
  update(5);
  // 17 markers in a pool of 16: the oldest gives way.
  for (let k = 0; k < 17; k++) add(0.375 + k * 0.4375, 7.5 - k * 0.3125, k % 3 === 0 ? 'attack' : 'move');
  update(10);
  update(33.3);
  add(Number.NaN, 4, 'move');
  add(1, Number.POSITIVE_INFINITY, 'attack');
  update(0);
  markers.dispose();
  scene.dispose();
}

export function write() {
  const t = new Text();
  // One engine for the file, made before any matrix work, with Babylon.js's default (float) matrix precision.
  const engine = new NullEngine();
  footprintSection(t);
  ringsSection(t, engine);
  ghostSection(t, engine);
  markersSection(t, engine);
  engine.dispose();
  return t.toString();
}
