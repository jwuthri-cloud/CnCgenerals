// Writes the two demo models of the asset pipeline (docs/spike/asset-spec.md, section 8) and their ledger entries.
// The output depends only on this file and its libraries: the same arguments give byte-identical files (the PNG
// inside the tank goes through zlib, so a different zlib version may change those bytes and the recorded hash).
// Usage: node tools/make-demo-models.mjs [assets-dir]   (default: public/assets)

import { createHash } from 'node:crypto';
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { createGlbWriter } from './lib/glb-writer.mjs';
import { updateLedgerFile } from './lib/ledger-file.mjs';
import { encodePng } from './lib/png.mjs';

const projectRoot = join(dirname(fileURLToPath(import.meta.url)), '..');
const GENERATOR = 'tools/make-demo-models.mjs';

// ---------------------------------------------------------------------------------------------
// Geometry: boxes with flat faces, in glTF axes (right-handed, +Y up, the model's front is +Z)

/**
 * The six faces of a box: outward normal and two in-face axes with u x v = normal, so the corners
 * (-u -v), (+u -v), (+u +v), (-u +v) run counter-clockwise seen from outside: glTF's front face.
 */
const BOX_FACES = [
  { normal: [1, 0, 0], u: [0, 0, -1], v: [0, 1, 0] },
  { normal: [-1, 0, 0], u: [0, 0, 1], v: [0, 1, 0] },
  { normal: [0, 1, 0], u: [1, 0, 0], v: [0, 0, -1] },
  { normal: [0, -1, 0], u: [1, 0, 0], v: [0, 0, 1] },
  { normal: [0, 0, 1], u: [1, 0, 0], v: [0, 1, 0] },
  { normal: [0, 0, -1], u: [-1, 0, 0], v: [0, 1, 0] },
];
const FACE_CORNERS = [
  [-1, -1],
  [1, -1],
  [1, 1],
  [-1, 1],
];
const FACE_TRIANGLES = [0, 1, 2, 0, 2, 3];

/** Joint indices and weights of one vertex: 4 each. */
const rigid = (joint) => () => ({ joints: [joint, 0, 0, 0], weights: [1, 0, 0, 0] });

/**
 * Vertex lists of one primitive. `uvs` and `skin` say which optional attributes it has.
 * @param {{ uvs?: boolean, skin?: boolean }} attributes
 */
function createPrimitiveData({ uvs = false, skin = false } = {}) {
  return {
    positions: [],
    normals: [],
    uvs: uvs ? [] : null,
    joints: skin ? [] : null,
    weights: skin ? [] : null,
    indices: [],
  };
}

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const absolute = (a) => a.map(Math.abs);

/**
 * Appends an axis-aligned box: 4 vertices per face (flat normals), texture coordinates 0..1 per face with glTF's
 * top-left origin. `skinOf(position)` gives the joints and weights of a vertex, for skinned primitives.
 */
function appendBox(data, center, size, skinOf) {
  if ((data.joints !== null) !== (skinOf !== undefined)) throw new Error('appendBox: a skinned primitive needs skinOf, and only it');
  for (const face of BOX_FACES) {
    const first = data.positions.length / 3;
    const halfU = dot(absolute(face.u), size) / 2;
    const halfV = dot(absolute(face.v), size) / 2;
    const halfN = dot(absolute(face.normal), size) / 2;
    for (const [su, sv] of FACE_CORNERS) {
      const position = [0, 1, 2].map((c) => center[c] + face.u[c] * su * halfU + face.v[c] * sv * halfV + face.normal[c] * halfN);
      data.positions.push(...position);
      data.normals.push(...face.normal);
      data.uvs?.push((su + 1) / 2, (1 - sv) / 2);
      if (skinOf !== undefined) {
        const { joints, weights } = skinOf(position);
        data.joints.push(...joints);
        data.weights.push(...weights);
      }
    }
    data.indices.push(...FACE_TRIANGLES.map((corner) => first + corner));
  }
}

/** Writes a primitive's accessors and returns its glTF JSON. Indices are 16-bit. */
function writePrimitive(writer, data, material) {
  if (data.positions.length / 3 > 0xffff) throw new Error('writePrimitive: too many vertices for 16-bit indices');
  const attributes = {
    POSITION: writer.accessor(new Float32Array(data.positions), 'VEC3', { target: 'vertex', bounds: true }),
    NORMAL: writer.accessor(new Float32Array(data.normals), 'VEC3', { target: 'vertex' }),
  };
  if (data.uvs !== null) attributes.TEXCOORD_0 = writer.accessor(new Float32Array(data.uvs), 'VEC2', { target: 'vertex' });
  if (data.joints !== null) {
    attributes.JOINTS_0 = writer.accessor(new Uint8Array(data.joints), 'VEC4', { target: 'vertex' });
    attributes.WEIGHTS_0 = writer.accessor(new Float32Array(data.weights), 'VEC4', { target: 'vertex' });
  }
  const indices = writer.accessor(new Uint16Array(data.indices), 'SCALAR', { target: 'index' });
  return { attributes, indices, material, mode: 4 };
}

/** Unit quaternion (x, y, z, w) for a turn of `degrees` around a unit axis. */
function quaternion(axis, degrees) {
  const half = (degrees * Math.PI) / 360;
  const s = Math.sin(half);
  return [axis[0] * s, axis[1] * s, axis[2] * s, Math.cos(half)];
}

const X_AXIS = [1, 0, 0];
const Y_AXIS = [0, 1, 0];
const Z_AXIS = [0, 0, 1];

// ---------------------------------------------------------------------------------------------
// demo-tank: hull, a child node "Turret" with a barrel, materials "Team" (textured) and "Dark"

const TANK_TEXTURE_SIZE = 16;
const PANEL_SIZE = 8;

/** Light painted panels with dark seams and rivets: the army colour multiplies it. */
function panelTexture() {
  const size = TANK_TEXTURE_SIZE;
  const data = new Uint8Array(size * size * 3);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const seam = x % PANEL_SIZE === 0 || y % PANEL_SIZE === 0;
      const rivet = x % PANEL_SIZE === 2 && y % PANEL_SIZE === 2;
      data.fill(seam ? 150 : rivet ? 190 : 235, (y * size + x) * 3, (y * size + x + 1) * 3);
    }
  }
  return encodePng({ width: size, height: size, channels: 3, data });
}

const TANK_TEAM = 0;
const TANK_DARK = 1;

function makeTank() {
  const writer = createGlbWriter();
  const image = writer.bufferView(panelTexture());

  const hullTeam = createPrimitiveData({ uvs: true });
  appendBox(hullTeam, [0, 0.5, 0], [1.5, 0.5, 2.2]);
  const tracks = createPrimitiveData();
  appendBox(tracks, [0.85, 0.3, 0], [0.4, 0.6, 2.4]);
  appendBox(tracks, [-0.85, 0.3, 0], [0.4, 0.6, 2.4]);
  const turret = createPrimitiveData({ uvs: true });
  appendBox(turret, [0, 0.18, 0], [1.0, 0.36, 1.1]);
  const barrel = createPrimitiveData();
  appendBox(barrel, [0, 0, 0.6], [0.14, 0.14, 1.2]);

  return writer.write({
    asset: { version: '2.0', generator: GENERATOR },
    scene: 0,
    scenes: [{ name: 'DemoTank', nodes: [0] }],
    nodes: [
      { name: 'Tank', children: [1] },
      { name: 'Hull', mesh: 0, children: [2] },
      { name: 'Turret', mesh: 1, translation: [0, 0.75, -0.2], children: [3] },
      // Raised a little: a rotation in the node tree that the flattening must apply.
      { name: 'Barrel', mesh: 2, translation: [0, 0.2, 0.5], rotation: quaternion(X_AXIS, -4) },
    ],
    meshes: [
      { name: 'Hull', primitives: [writePrimitive(writer, hullTeam, TANK_TEAM), writePrimitive(writer, tracks, TANK_DARK)] },
      { name: 'Turret', primitives: [writePrimitive(writer, turret, TANK_TEAM)] },
      { name: 'Barrel', primitives: [writePrimitive(writer, barrel, TANK_DARK)] },
    ],
    materials: [
      {
        name: 'Team',
        pbrMetallicRoughness: { baseColorFactor: [1, 1, 1, 1], baseColorTexture: { index: 0 }, metallicFactor: 0.1, roughnessFactor: 0.7 },
      },
      { name: 'Dark', pbrMetallicRoughness: { baseColorFactor: [0.05, 0.05, 0.05, 1], metallicFactor: 0.4, roughnessFactor: 0.6 } },
    ],
    textures: [{ source: 0 }],
    images: [{ name: 'TeamPanels', bufferView: image, mimeType: 'image/png' }],
  });
}

// ---------------------------------------------------------------------------------------------
// demo-soldier: boxes on a skin of five joints, one animation "idle"

/** Indices into the skin's joint list. */
const HIPS = 0;
const SPINE = 1;
const HEAD = 2;
const ARM_LEFT = 3;
const ARM_RIGHT = 4;

/** Joint origins in model space at rest; the nodes below give the same positions as local translations. */
const JOINT_ORIGINS = [
  [0, 0.95, 0],
  [0, 1.2, 0],
  [0, 1.6, 0],
  [0.3, 1.5, 0],
  [-0.3, 1.5, 0],
];
/** Height where the torso changes from half hips, half spine to spine only. */
const WAIST_TOP = 1.25;

/** Joints carry no rotation or scale at rest, so each inverse bind matrix is a translation by minus its origin. */
function inverseBindMatrices() {
  const matrices = new Float32Array(JOINT_ORIGINS.length * 16);
  JOINT_ORIGINS.forEach((origin, joint) => {
    const m = joint * 16;
    matrices[m] = matrices[m + 5] = matrices[m + 10] = matrices[m + 15] = 1;
    matrices[m + 12] = -origin[0];
    matrices[m + 13] = -origin[1];
    matrices[m + 14] = -origin[2];
  });
  return matrices;
}

const torsoSkin = (position) =>
  position[1] < WAIST_TOP ? { joints: [HIPS, SPINE, 0, 0], weights: [0.5, 0.5, 0, 0] } : { joints: [SPINE, 0, 0, 0], weights: [1, 0, 0, 0] };

const SOLDIER_TEAM = 0;
const SOLDIER_DARK = 1;
const SOLDIER_SKIN = 2;

/** Key times of the idle clip, in seconds: rest, the far pose, rest again. */
const IDLE_TIMES = [0, 1, 2];

function makeSoldier() {
  const writer = createGlbWriter();

  const team = createPrimitiveData({ skin: true });
  appendBox(team, [0, 1.25, 0], [0.5, 0.6, 0.3], torsoSkin);
  appendBox(team, [0.34, 1.22, 0], [0.14, 0.56, 0.16], rigid(ARM_LEFT));
  appendBox(team, [-0.34, 1.22, 0], [0.14, 0.56, 0.16], rigid(ARM_RIGHT));
  appendBox(team, [0, 1.88, 0], [0.32, 0.1, 0.32], rigid(HEAD));
  const dark = createPrimitiveData({ skin: true });
  appendBox(dark, [0.11, 0.45, 0], [0.18, 0.9, 0.22], rigid(HIPS));
  appendBox(dark, [-0.11, 0.45, 0], [0.18, 0.9, 0.22], rigid(HIPS));
  const skin = createPrimitiveData({ skin: true });
  appendBox(skin, [0, 1.71, 0], [0.24, 0.26, 0.26], rigid(HEAD));

  const primitives = [writePrimitive(writer, team, SOLDIER_TEAM), writePrimitive(writer, dark, SOLDIER_DARK), writePrimitive(writer, skin, SOLDIER_SKIN)];
  const inverseBind = writer.accessor(inverseBindMatrices(), 'MAT4');
  const times = writer.accessor(new Float32Array(IDLE_TIMES), 'SCALAR', { bounds: true });
  const rest = quaternion(Y_AXIS, 0);
  const keys = (values) => writer.accessor(new Float32Array(values.flat()), values[0].length === 4 ? 'VEC4' : 'VEC3');
  const hipsBob = keys([JOINT_ORIGINS[HIPS], [0, 0.93, 0], JOINT_ORIGINS[HIPS]]);
  const spineBreath = keys([rest, quaternion(X_AXIS, 4), rest]);
  const headTurn = keys([rest, quaternion(Y_AXIS, 12), rest]);
  const armSway = keys([rest, quaternion(Z_AXIS, 6), rest]);

  return writer.write({
    asset: { version: '2.0', generator: GENERATOR },
    scene: 0,
    scenes: [{ name: 'DemoSoldier', nodes: [0] }],
    nodes: [
      { name: 'Soldier', children: [1, 2] },
      { name: 'Body', mesh: 0, skin: 0 },
      { name: 'Hips', translation: JOINT_ORIGINS[HIPS], children: [3] },
      { name: 'Spine', translation: [0, 0.25, 0], children: [4, 5, 6] },
      { name: 'Head', translation: [0, 0.4, 0] },
      { name: 'ArmLeft', translation: [0.3, 0.3, 0] },
      { name: 'ArmRight', translation: [-0.3, 0.3, 0] },
    ],
    meshes: [{ name: 'Body', primitives }],
    skins: [{ name: 'SoldierSkin', joints: [2, 3, 4, 5, 6], skeleton: 2, inverseBindMatrices: inverseBind }],
    animations: [
      {
        name: 'idle',
        samplers: [hipsBob, spineBreath, headTurn, armSway].map((output) => ({ input: times, output, interpolation: 'LINEAR' })),
        channels: [
          { sampler: 0, target: { node: 2, path: 'translation' } },
          { sampler: 1, target: { node: 3, path: 'rotation' } },
          { sampler: 2, target: { node: 4, path: 'rotation' } },
          { sampler: 3, target: { node: 5, path: 'rotation' } },
        ],
      },
    ],
    materials: [
      { name: 'Team', pbrMetallicRoughness: { baseColorFactor: [0.8, 0.8, 0.8, 1], metallicFactor: 0, roughnessFactor: 0.8 } },
      { name: 'Dark', pbrMetallicRoughness: { baseColorFactor: [0.05, 0.05, 0.05, 1], metallicFactor: 0, roughnessFactor: 0.8 } },
      { name: 'Skin', pbrMetallicRoughness: { baseColorFactor: [0.55, 0.36, 0.25, 1], metallicFactor: 0, roughnessFactor: 0.9 } },
    ],
  });
}

// ---------------------------------------------------------------------------------------------
// Files and ledger

const DEMO_MODELS = [
  { id: 'demo-tank', title: 'Demo tank', make: makeTank },
  { id: 'demo-soldier', title: 'Demo soldier', make: makeSoldier },
];

function ledgerEntry(id, title, file, bytes) {
  return {
    id,
    file,
    sha256: createHash('sha256').update(bytes).digest('hex'),
    title,
    author: 'this project',
    source: GENERATOR,
    licence: 'own',
    licenceUrl: '',
    downloaded: '',
    changes: '',
  };
}

function readAssetsDir() {
  const { positionals } = parseArgs({ allowPositionals: true, strict: true, options: {} });
  if (positionals.length > 1) throw new Error('usage: node tools/make-demo-models.mjs [assets-dir]');
  return resolve(positionals[0] ?? join(projectRoot, 'public', 'assets'));
}

function main() {
  const assetsDir = readAssetsDir();
  const entries = DEMO_MODELS.map(({ id, title, make }) => {
    const file = `models/${id}/${id}.glb`;
    const bytes = make();
    mkdirSync(join(assetsDir, 'models', id), { recursive: true });
    writeFileSync(join(assetsDir, file), bytes);
    const entry = ledgerEntry(id, title, file, bytes);
    console.log(`make-demo-models: ${file}, ${bytes.length} bytes, sha256 ${entry.sha256}`);
    return entry;
  });
  updateLedgerFile(join(assetsDir, 'ledger.json'), entries);
  console.log(`make-demo-models: ledger entries written to ${join(assetsDir, 'ledger.json')}`);
}

try {
  main();
} catch (error) {
  console.error(`make-demo-models failed: ${error instanceof Error ? error.message : String(error)}`);
  process.exit(1);
}
