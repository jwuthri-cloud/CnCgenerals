// The oracle of the part "bars" (docs/unity/unity-layer.md, section 7.7): the health bars of units
// (src/render/overlay/health-bars.ts, fed by src/render/match/feed.ts) and the bars of structures
// (src/render/match/structures.ts, src/render/match/bar-quads.ts). The C# test is dotnet/Rts.Port.Tests/RunBarsTest.cs.
//
// The real drawing code runs on Babylon.js's NullEngine (no window, no WebGL). The text holds the numbers of each
// thin instance: the matrix entries m0, m1, m2 (right axis x width), m4, m5, m6 (up axis x height), m12, m13, m14
// (centre) and the colour r, g, b. These are internal fields of Babylon.js 9.35; the file stops with a clear error
// when they are missing.
//
// Line formats, the same on both sides:
//   map <name> ...                  mapLine of lib/play-lines.mjs (C#: Lines.ParseMap)
//   snapshot <name> ...             snapshotLine of lib/play-lines.mjs (C#: Lines.ParseSnapshot)
//   camera right=<x>,<y>,<z> up=<x>,<y>,<z>   String() of view[0], view[4], view[8] and view[1], view[5], view[9]
//                                   of the camera's view matrix
//   heights <typeIndex>=<String(height)>,...  the height of each structure type's built-in model
//   bars <previous|-> <latest> viewer=<player|null> alpha=<String(a)> => <quads>
//   structures <s>;<s>... => <quads>, a structure typeIndex:owner:tileX:tileY:hp:constructionLeft:current; "-" for none
//   A quad is R of m0:m1:m2:m4:m5:m6:m12:m13:m14:r:g:b; the quads are comma-separated in instance order, "-" for none.
import { NullEngine } from '@babylonjs/core/Engines/nullEngine.js';
import { Scene } from '@babylonjs/core/scene.js';
import { ArcRotateCamera } from '@babylonjs/core/Cameras/arcRotateCamera.js';
import { Vector3 } from '@babylonjs/core/Maths/math.vector.js';
import { FP_ONE, STATE_ATTACKING } from '../../../src/sim/index.ts';
import { MATCH_UNIT_TYPES } from '../../../src/data/match-data.ts';
import { createHeightfield } from '../../../src/play/heightfield.ts';
import { createMatchView } from '../../../src/play/view.ts';
import { createSight } from '../../../src/play/sight.ts';
import { createMatchFeed } from '../../../src/render/match/feed.ts';
import { createHealthBars } from '../../../src/render/overlay/health-bars.ts';
import { createStructures } from '../../../src/render/match/structures.ts';
import { STRUCTURE_MODELS } from '../../../src/render/match/structure-models.ts';
import { mapRender } from '../../../test/helpers/snapshots.ts';
import { R, Text, list } from './lib/format.mjs';
import { mapLine, snapshotLine } from './lib/play-lines.mjs';

export const name = 'bars';

const RIFLE = 4;
const ROCKET = 5;
const SCOUT = 6;
const TANK = 7;
const HARVESTER = 3;
const HEADQUARTERS = 0;
const BARRACKS = 1;
const FACTORY = 2;
const FEED_CAPACITY = 192;

/** A world position in tiles as fixed point. */
const fixed = (world) => Math.round(world * FP_ONE);

/** A 24 x 24 map with slopes and steps, so that every bar has its own ground height. */
function barsMap() {
  const width = 24;
  const height = 24;
  const heights = [];
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) heights.push((x * 7 + y * 13 + ((x * y) % 5) * 9) % 60);
  }
  return mapRender(width, height, heights);
}

/** The Babylon.js context of the drawing code. The engine comes first: it sets the matrix precision (float32). */
function context(map) {
  const engine = new NullEngine({ useHighPrecisionMatrix: false });
  const scene = new Scene(engine);
  const camera = new ArcRotateCamera('c', 1, 0.8, 30, new Vector3(10, 0, 10), scene);
  const ground = createHeightfield(map);
  return { engine, scene, camera, sun: null, shadows: null, options: { bench: false }, heightAt: ground.heightAt };
}

function cameraLine(t, ctx) {
  const view = ctx.camera.getViewMatrix().m;
  t.line(`camera right=${[view[0], view[4], view[8]].map(String).join(',')} up=${[view[1], view[5], view[9]].map(String).join(',')}`);
}

/** The matrix and colour buffers of the thin instances of the mesh `meshName`; throws when they are not found. */
function instanceBuffers(scene, meshName) {
  const mesh = scene.getMeshByName(meshName);
  if (mesh === null) throw new Error(`bars oracle: no mesh "${meshName}"`);
  const matrices = mesh._thinInstanceDataStorage?.matrixData;
  // thinInstanceSetBuffer('color', ...) keeps the buffer under the kind "instanceColor".
  const colors = mesh._userThinInstanceBuffersStorage?.data?.instanceColor;
  if (!(matrices instanceof Float32Array) || !(colors instanceof Float32Array)) {
    throw new Error('bars oracle: the thin instance buffers of Babylon.js are not where this file reads them (Babylon.js 9.35)');
  }
  return { mesh, matrices, colors };
}

/**
 * Throws, outside any case, when the buffers of a new part's mesh are not found. Inside a case the error would only
 * give the output "throws".
 */
function checkBuffers(ctx, meshName, makePart) {
  const part = makePart();
  try {
    instanceBuffers(ctx.scene, meshName);
  } finally {
    part.dispose();
  }
}

/** The thin instances of the mesh `meshName`, as quads. */
function quadsOf(scene, meshName) {
  const { mesh, matrices, colors } = instanceBuffers(scene, meshName);
  const quads = [];
  for (let quad = 0; quad < mesh.thinInstanceCount; quad++) {
    const m = quad * 16;
    const c = quad * 4;
    const values = [m, m + 1, m + 2, m + 4, m + 5, m + 6, m + 12, m + 13, m + 14].map((k) => matrices[k]);
    values.push(colors[c], colors[c + 1], colors[c + 2]);
    quads.push(values.map(R).join(':'));
  }
  return list(quads);
}

function unitBars(t) {
  t.section('unit bars');
  const map = mapLine(t, 'slopes', barsMap());
  const ctx = context(map);
  checkBuffers(ctx, 'health-bars', () => {
    const empty = createMatchView(1);
    return createHealthBars(ctx, createMatchFeed(empty, createSight({ width: map.width, height: map.height }, MATCH_UNIT_TYPES, null), MATCH_UNIT_TYPES, FEED_CAPACITY));
  });
  cameraLine(t, ctx);
  const unit = (id, typeIndex, owner, x, y, hp, extra = {}) => ({ id, typeIndex, owner, x: fixed(x), y: fixed(y), hp, ...extra });
  const beforeEntities = [
    unit(1, RIFLE, 0, 3.5, 4.5, 60, { state: STATE_ATTACKING, targetRow: 6 }),
    unit(2, ROCKET, 0, 5.25, 4.5, 90),
    unit(3, SCOUT, 0, 6, 8, 1),
    unit(4, TANK, 0, 8, 6, 399, { facing: 300 }),
    unit(5, HARVESTER, 0, 2, 10, 150),
    { id: 6, typeIndex: BARRACKS, owner: 0, x: fixed(11.5), y: fixed(3.5), hp: 600 },
    unit(7, TANK, 1, 21.5, 21.5, 200),
    unit(9, RIFLE, 1, 7.5, 5.5, 50),
  ];
  const before = snapshotLine(t, 'before', { tick: 10, entities: beforeEntities });
  const after = snapshotLine(t, 'after', {
    tick: 11,
    entities: [
      unit(1, RIFLE, 0, 3.75, 4.625, 1, { state: STATE_ATTACKING, targetRow: 7 }),
      unit(2, ROCKET, 0, 5.25, 4.75, 90),
      unit(3, SCOUT, 0, 6.5, 8.25, 1),
      unit(4, TANK, 0, 8.125, 6, 399, { facing: 300 }),
      unit(5, HARVESTER, 0, 2, 10, 299, { serial: 2 }),
      { id: 6, typeIndex: BARRACKS, owner: 0, x: fixed(11.5), y: fixed(3.5), hp: 600 },
      unit(7, TANK, 1, 21.25, 21.5, 200),
      unit(9, RIFLE, 1, 7.25, 5.5, 37),
      unit(12, RIFLE, 0, 10, 3, 10),
    ],
  });
  // The entities of "before" behind one more rifle that is gone from "after": it died, so each row of "after" has its
  // previous position one row further down.
  const earlier = snapshotLine(t, 'earlier', {
    tick: 9,
    entities: [
      unit(0, RIFLE, 1, 15.5, 15.5, 20),
      ...beforeEntities.map((entity) => (entity.targetRow === undefined ? entity : { ...entity, targetRow: entity.targetRow + 1 })),
    ],
  });
  // A damaged rocket (its own bar size), and a rifle whose hit point byte is 255 x 30 / 100 = 76.5: JavaScript rounds
  // it up to 77. Both stand at other rows than in "after".
  const hurt = snapshotLine(t, 'hurt', {
    tick: 12,
    entities: [
      unit(2, ROCKET, 0, 5.5, 4.875, 45),
      unit(12, RIFLE, 0, 10.25, 3.5, 30),
    ],
  });
  const snapshots = { before, after, earlier, hurt };
  const cases = [
    ['before', 'after', null, 0],
    ['before', 'after', null, 0.5],
    ['before', 'after', null, 1],
    ['before', 'after', 0, 0.5],
    ['before', 'after', 1, 0.25],
    ['-', 'after', null, 1],
    ['-', 'before', 0, 0],
    ['earlier', 'after', null, 0.5],
    ['after', 'hurt', null, 0.5],
    ['after', 'hurt', 0, 0],
  ];
  for (const [previousName, latestName, viewer, alpha] of cases) {
    t.run(`bars ${previousName} ${latestName} viewer=${viewer === null ? 'null' : viewer} alpha=${String(alpha)}`, () => {
      const view = createMatchView(1);
      if (previousName !== '-') view.push(snapshots[previousName], 0);
      view.push(snapshots[latestName], 100);
      const sight = createSight({ width: map.width, height: map.height }, MATCH_UNIT_TYPES, viewer);
      sight.update(view.latest);
      const feed = createMatchFeed(view, sight, MATCH_UNIT_TYPES, FEED_CAPACITY);
      feed.update(0);
      const bars = createHealthBars(ctx, feed);
      try {
        bars.update(feed, alpha, 0);
        return quadsOf(ctx.scene, 'health-bars');
      } finally {
        bars.dispose();
      }
    });
  }
  ctx.engine.dispose();
}

function structureBars(t) {
  t.section('structure bars');
  const map = mapLine(t, 'slopes', barsMap());
  const ctx = context(map);
  checkBuffers(ctx, 'structure-bars', () => createStructures(ctx, MATCH_UNIT_TYPES, { width: map.width, height: map.height }));
  cameraLine(t, ctx);
  const heights = [];
  MATCH_UNIT_TYPES.forEach((type, typeIndex) => {
    if (type.structure !== undefined) heights.push(`${typeIndex}=${String(STRUCTURE_MODELS[type.id]().height)}`);
  });
  t.line(`heights ${heights.join(',')}`);
  const cases = [
    [],
    [[HEADQUARTERS, 0, 2, 2, 3000, 0, true]],
    [[BARRACKS, 0, 8, 3, 600, 0, true]],
    [[FACTORY, 1, 12, 12, 180, 750, true]],
    [[BARRACKS, 0, 4, 10, 600, 225, true]],
    [[BARRACKS, 0, 4, 10, 100, 500, true]],
    [[FACTORY, 1, 15, 4, 900, 0, false]],
    [
      [HEADQUARTERS, 0, 2, 2, 2999, 0, true],
      [FACTORY, 0, 16, 16, 1800, 100, true],
    ],
    [[BARRACKS, 1, 19, 1, 1, 449, false]],
    [[RIFLE, 0, 1, 1, 50, 0, true]],
  ];
  cases.forEach((entries) => {
    const input = entries.length === 0 ? '-' : entries.map((entry) => entry.map(String).join(':')).join(';');
    t.run(`structures ${input}`, () => {
      const seen = entries.map(([typeIndex, owner, tileX, tileY, hp, constructionLeft, current], k) => ({
        ref: { id: k, serial: 1 },
        typeIndex,
        owner,
        tileX,
        tileY,
        hp,
        constructionLeft,
        current,
        row: current ? k : -1,
      }));
      const structures = createStructures(ctx, MATCH_UNIT_TYPES, { width: map.width, height: map.height });
      try {
        structures.update(seen);
        return quadsOf(ctx.scene, 'structure-bars');
      } finally {
        structures.dispose();
      }
    });
  });
  ctx.engine.dispose();
}

export function write() {
  const t = new Text();
  unitBars(t);
  structureBars(t);
  return t.toString();
}
