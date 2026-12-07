import { test } from 'node:test';
import assert from 'node:assert/strict';
import { GLTF_LIMITS, parseGlb, parseGltf } from '../src/assets/gltf/index.ts';
import {
  BYTE,
  CHUNK_BIN,
  CHUNK_JSON,
  concatBytes,
  dataUri,
  encodeGlb,
  FLOAT,
  glbChunk,
  glbFromChunks,
  GltfBuilder,
  SHORT,
  UNSIGNED_BYTE,
  UNSIGNED_INT,
  UNSIGNED_SHORT,
} from './helpers/glb-writer.ts';

// Only the first bytes of an image are checked, so a signature and a few bytes make a test image.
const PNG = Uint8Array.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 1, 2, 3]);
const JPEG = Uint8Array.from([0xff, 0xd8, 0xff, 0xe0, 4, 5]);

const TRIANGLE = [0.1, 0.2, 0.3, 1.5, -2.25, 0, 0, 1, 1e-3];

type Entry = Record<string, unknown>;

/** Entry `index` of the top-level list `key` of a builder's JSON, for editing. */
function entry(b: GltfBuilder, key: string, index: number): Entry {
  return (b.json[key] as Entry[])[index];
}

/** One node with a one-triangle mesh in scene 0. Accessor 0 holds the positions. */
function triangleModel(): GltfBuilder {
  const b = new GltfBuilder();
  const position = b.addAccessor({ type: 'VEC3', componentType: FLOAT, values: TRIANGLE });
  b.add('meshes', { name: 'Tri', primitives: [{ attributes: { POSITION: position } }] });
  b.add('nodes', { name: 'Body', mesh: 0 });
  b.add('scenes', { nodes: [0] });
  return b;
}

function primitive(b: GltfBuilder): Entry {
  return (entry(b, 'meshes', 0).primitives as Entry[])[0];
}

function attributes(b: GltfBuilder): Entry {
  return primitive(b).attributes as Entry;
}

function f32(values: readonly number[]): Float32Array {
  return Float32Array.from(values);
}

function assertClose(actual: ArrayLike<number>, expected: readonly number[], tolerance = 1e-6): void {
  assert.equal(actual.length, expected.length, 'length');
  for (let i = 0; i < expected.length; i++) {
    assert.ok(Math.abs(actual[i] - expected[i]) <= tolerance, `[${i}]: ${actual[i]} is not ${expected[i]}`);
  }
}

/** A resolver for tests that must not load any file. */
function noFiles(name: string): Uint8Array {
  throw new Error(`unexpected file request: ${name}`);
}

// ---------------------------------------------------------------------------------------------
// Supported features, exact values

test('a GLB with one triangle gives its nodes, mesh, positions and generated indices', () => {
  const asset = parseGlb(triangleModel().toGlb());
  assert.deepEqual(asset.roots, [0]);
  assert.deepEqual(asset.nodes, [
    { name: 'Body', parent: -1, children: [], translation: [0, 0, 0], rotation: [0, 0, 0, 1], scale: [1, 1, 1], mesh: 0, skin: -1 },
  ]);
  assert.equal(asset.meshes.length, 1);
  assert.equal(asset.meshes[0].name, 'Tri');
  assert.deepEqual(asset.meshes[0].primitives, [
    {
      material: -1,
      positions: f32(TRIANGLE),
      normals: null,
      uvs: null,
      colors: null,
      joints: null,
      weights: null,
      indices: Uint32Array.from([0, 1, 2]),
    },
  ]);
  assert.deepEqual(asset.materials, []);
  assert.deepEqual(asset.images, []);
  assert.deepEqual(asset.skins, []);
  assert.deepEqual(asset.animations, []);
  assert.deepEqual(asset.warnings, []);
});

for (const [name, componentType] of [
  ['8', UNSIGNED_BYTE],
  ['16', UNSIGNED_SHORT],
  ['32', UNSIGNED_INT],
] as const) {
  test(`a ${name}-bit index list is read exactly`, () => {
    const b = new GltfBuilder();
    const position = b.addAccessor({ type: 'VEC3', componentType: FLOAT, values: [0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 1, 0] });
    const indices = b.addAccessor({ type: 'SCALAR', componentType, values: [0, 1, 2, 2, 1, 3] });
    b.add('meshes', { primitives: [{ attributes: { POSITION: position }, indices }] });
    assert.deepEqual(parseGlb(b.toGlb()).meshes[0].primitives[0].indices, Uint32Array.from([0, 1, 2, 2, 1, 3]));
  });
}

test('NORMAL is read and scaled to unit length', () => {
  const b = triangleModel();
  attributes(b).NORMAL = b.addAccessor({ type: 'VEC3', componentType: FLOAT, values: [0, 0, 2, 3, 0, 0, 0, -0.5, 0] });
  assert.deepEqual(parseGlb(b.toGlb()).meshes[0].primitives[0].normals, f32([0, 0, 1, 1, 0, 0, 0, -1, 0]));
});

test('TEXCOORD_0 is read as float, normalized unsigned byte and normalized unsigned short', () => {
  const cases = [
    { componentType: FLOAT, normalized: undefined, values: [0, 0.25, 1, 0.5, -1, 2], expected: [0, 0.25, 1, 0.5, -1, 2] },
    { componentType: UNSIGNED_BYTE, normalized: true, values: [0, 255, 51, 128, 255, 0], expected: [0, 1, 0.2, 128 / 255, 1, 0] },
    {
      componentType: UNSIGNED_SHORT,
      normalized: true,
      values: [0, 65535, 13107, 32768, 65535, 0],
      expected: [0, 1, 0.2, 32768 / 65535, 1, 0],
    },
  ];
  for (const { componentType, normalized, values, expected } of cases) {
    const b = triangleModel();
    attributes(b).TEXCOORD_0 = b.addAccessor({ type: 'VEC2', componentType, normalized, values });
    assert.deepEqual(parseGlb(b.toGlb()).meshes[0].primitives[0].uvs, f32(expected), `component type ${componentType}`);
  }
});

test('COLOR_0 is read in every allowed format; RGB gets alpha 1', () => {
  const cases = [
    { type: 'VEC3', componentType: FLOAT, normalized: undefined, values: [1, 0, 0.5, 0, 1, 0, 0.25, 0.25, 1] },
    { type: 'VEC4', componentType: FLOAT, normalized: undefined, values: [1, 0, 0.5, 0.5, 0, 1, 0, 1, 0.25, 0.25, 1, 0] },
    { type: 'VEC3', componentType: UNSIGNED_BYTE, normalized: true, values: [255, 0, 51, 0, 255, 0, 0, 0, 255] },
    { type: 'VEC4', componentType: UNSIGNED_SHORT, normalized: true, values: [65535, 0, 0, 13107, 0, 65535, 0, 65535, 0, 0, 65535, 0] },
  ] as const;
  const expected = [
    [1, 0, 0.5, 1, 0, 1, 0, 1, 0.25, 0.25, 1, 1],
    [1, 0, 0.5, 0.5, 0, 1, 0, 1, 0.25, 0.25, 1, 0],
    [1, 0, 0.2, 1, 0, 1, 0, 1, 0, 0, 1, 1],
    [1, 0, 0, 0.2, 0, 1, 0, 1, 0, 0, 1, 0],
  ];
  cases.forEach((spec, i) => {
    const b = triangleModel();
    attributes(b).COLOR_0 = b.addAccessor({ ...spec, values: [...spec.values] });
    assert.deepEqual(parseGlb(b.toGlb()).meshes[0].primitives[0].colors, f32(expected[i]), `case ${i}`);
  });
});

test('interleaved attributes with a byteStride, a padded stride, and an unaligned offset are read exactly', () => {
  const b = new GltfBuilder();
  // One buffer view: per vertex, a VEC3 float position then a VEC2 float uv (20 bytes).
  const interleaved = new Uint8Array(3 * 20);
  const data = new DataView(interleaved.buffer);
  const uvs = [0, 0, 1, 0, 0, 1];
  for (let v = 0; v < 3; v++) {
    for (let c = 0; c < 3; c++) data.setFloat32(v * 20 + c * 4, TRIANGLE[v * 3 + c], true);
    for (let c = 0; c < 2; c++) data.setFloat32(v * 20 + 12 + c * 4, uvs[v * 2 + c], true);
  }
  const view = b.addBufferView(interleaved, 20);
  const position = b.add('accessors', { bufferView: view, componentType: FLOAT, count: 3, type: 'VEC3' });
  const uv = b.add('accessors', { bufferView: view, byteOffset: 12, componentType: FLOAT, count: 3, type: 'VEC2' });
  const normal = b.addAccessor({ type: 'VEC3', componentType: FLOAT, values: [1, 0, 0, 0, 1, 0, 0, 0, 1], byteStride: 16 });
  const color = b.addAccessor({
    type: 'VEC4',
    componentType: UNSIGNED_SHORT,
    normalized: true,
    values: [65535, 0, 0, 65535, 0, 65535, 0, 65535, 0, 0, 65535, 65535],
    byteOffset: 1,
  });
  const indices = b.addAccessor({ type: 'SCALAR', componentType: UNSIGNED_INT, values: [2, 1, 0], byteOffset: 3 });
  b.add('meshes', { primitives: [{ attributes: { POSITION: position, TEXCOORD_0: uv, NORMAL: normal, COLOR_0: color }, indices }] });
  const prim = parseGlb(b.toGlb()).meshes[0].primitives[0];
  assert.deepEqual(prim.positions, f32(TRIANGLE));
  assert.deepEqual(prim.uvs, f32(uvs));
  assert.deepEqual(prim.normals, f32([1, 0, 0, 0, 1, 0, 0, 0, 1]));
  assert.deepEqual(prim.colors, f32([1, 0, 0, 1, 0, 1, 0, 1, 0, 0, 1, 1]));
  assert.deepEqual(prim.indices, Uint32Array.from([2, 1, 0]));
});

test('an accessor without a buffer view reads as zeros', () => {
  const b = triangleModel();
  attributes(b).TEXCOORD_0 = b.add('accessors', { componentType: FLOAT, count: 3, type: 'VEC2' });
  assert.deepEqual(parseGlb(b.toGlb()).meshes[0].primitives[0].uvs, f32([0, 0, 0, 0, 0, 0]));
});

test('a GLB that starts at an odd offset inside a larger buffer is read', () => {
  const glb = triangleModel().toGlb();
  const backing = new Uint8Array(glb.length + 7);
  backing.set(glb, 3);
  assert.deepEqual(parseGlb(backing.subarray(3, 3 + glb.length)).meshes[0].primitives[0].positions, f32(TRIANGLE));
});

test('materials: every supported field, and the defaults', () => {
  const b = triangleModel();
  const png = b.addImage(PNG, 'image/png', 'albedo');
  const jpeg = b.addImage(JPEG, 'image/jpeg');
  b.add('textures', { source: png });
  b.add('textures', { source: jpeg });
  b.add('materials', {
    name: 'Team',
    pbrMetallicRoughness: {
      baseColorFactor: [0.5, 0.25, 1, 0.75],
      baseColorTexture: { index: 0 },
      metallicFactor: 0.1,
      roughnessFactor: 0.9,
    },
    normalTexture: { index: 1, texCoord: 0 },
    emissiveFactor: [0.2, 0.3, 0.4],
    emissiveTexture: { index: 0 },
    alphaMode: 'MASK',
    alphaCutoff: 0.3,
    doubleSided: true,
  });
  b.add('materials', {});
  primitive(b).material = 0;
  const asset = parseGlb(b.toGlb());
  assert.deepEqual(asset.materials, [
    {
      name: 'Team',
      baseColor: [0.5, 0.25, 1, 0.75],
      baseColorImage: 0,
      metallic: 0.1,
      roughness: 0.9,
      normalImage: 1,
      emissive: [0.2, 0.3, 0.4],
      emissiveImage: 0,
      alphaMode: 'MASK',
      alphaCutoff: 0.3,
      doubleSided: true,
    },
    {
      name: '',
      baseColor: [1, 1, 1, 1],
      baseColorImage: -1,
      metallic: 1,
      roughness: 1,
      normalImage: -1,
      emissive: [0, 0, 0],
      emissiveImage: -1,
      alphaMode: 'OPAQUE',
      alphaCutoff: 0.5,
      doubleSided: false,
    },
  ]);
  assert.equal(asset.meshes[0].primitives[0].material, 0);
  assert.deepEqual(asset.images, [
    { name: 'albedo', mimeType: 'image/png', bytes: PNG },
    { name: '', mimeType: 'image/jpeg', bytes: JPEG },
  ]);
  assert.deepEqual(asset.warnings, []);
});

test('images by data: URI and by file URI; the MIME type comes from the bytes when the file gives none', () => {
  const b = triangleModel();
  b.add('images', { uri: dataUri('image/jpeg', JPEG), name: 'inline' });
  b.add('images', { uri: 'textures/camo%20green.png' });
  b.add('images', { uri: dataUri('application/octet-stream', PNG), mimeType: 'image/png' });
  const requested: string[] = [];
  const asset = parseGltf(b.toGltf('data-uri').json, (name) => {
    requested.push(name);
    return PNG;
  });
  assert.deepEqual(requested, ['textures/camo green.png']);
  assert.deepEqual(asset.images, [
    { name: 'inline', mimeType: 'image/jpeg', bytes: JPEG },
    { name: '', mimeType: 'image/png', bytes: PNG },
    { name: '', mimeType: 'image/png', bytes: PNG },
  ]);
});

test('.gltf buffers by data: URI and by file URI give the same asset as the GLB', () => {
  const b = triangleModel();
  const fromGlb = parseGlb(b.toGlb());
  assert.deepEqual(parseGltf(b.toGltf('data-uri').json, noFiles), fromGlb);
  const { json, files } = b.toGltf({ fileName: 'tank body.bin' });
  assert.equal((json.buffers as Entry[])[0].uri, 'tank%20body.bin');
  const requested: string[] = [];
  const asset = parseGltf(json, (name) => {
    requested.push(name);
    return files.get(name) as Uint8Array;
  });
  assert.deepEqual(requested, ['tank body.bin']);
  assert.deepEqual(asset, fromGlb);
});

test('nodes: hierarchy, TRS, defaults, and a rotation scaled to unit length', () => {
  const b = triangleModel();
  b.json.nodes = [
    { name: 'Hull', mesh: 0, children: [2, 1], translation: [1, 2, 3] },
    { name: 'Gun', rotation: [0, 0, 0.6, 0.8], scale: [2, 2, 2] },
    { name: 'Turret', children: [3], rotation: [0, 0.0004, 0, 1] },
    { name: 'Light' },
  ];
  const asset = parseGlb(b.toGlb());
  assert.deepEqual(asset.roots, [0]);
  assert.deepEqual(
    asset.nodes.map((n) => [n.name, n.parent, n.children, n.mesh]),
    [
      ['Hull', -1, [2, 1], 0],
      ['Gun', 0, [], -1],
      ['Turret', 0, [3], -1],
      ['Light', 2, [], -1],
    ],
  );
  assert.deepEqual(asset.nodes[0].translation, [1, 2, 3]);
  assert.deepEqual(asset.nodes[1].rotation, [0, 0, 0.6, 0.8]);
  assert.deepEqual(asset.nodes[1].scale, [2, 2, 2]);
  const length = Math.hypot(0.0004, 1);
  assert.deepEqual(asset.nodes[2].rotation, [0, 0.0004 / length, 0, 1 / length]);
});

/** Column-major T * R * S, the matrix of a node with these TRS values. */
function composeMatrix(t: readonly number[], q: readonly number[], s: readonly number[]): number[] {
  const [x, y, z, w] = q;
  const r = [
    [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)],
    [2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)],
    [2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)],
  ];
  return [...r[0].map((v) => v * s[0]), 0, ...r[1].map((v) => v * s[1]), 0, ...r[2].map((v) => v * s[2]), 0, t[0], t[1], t[2], 1];
}

test('a node matrix is decomposed into translation, rotation and scale', () => {
  const half = Math.SQRT1_2;
  const cases = [
    { t: [1, 2, 3], q: [0, half, 0, half], s: [2, 3, 4] },
    { t: [-5, 0, 0.5], q: [0.5, 0.5, 0.5, 0.5], s: [1, 1, 1] },
    { t: [0, 0, 0], q: [0, 0, 0, 1], s: [0.01, 7, 0.5] },
    { t: [0, 1, 0], q: [1, 0, 0, 0], s: [1, 2, 1] },
  ];
  for (const { t, q, s } of cases) {
    const b = triangleModel();
    b.json.nodes = [{ mesh: 0, matrix: composeMatrix(t, q, s) }];
    const node = parseGlb(b.toGlb()).nodes[0];
    assertClose(node.translation, t);
    assertClose(node.rotation, q);
    assertClose(node.scale, s);
  }
  // The exact column-major layout: 90 degrees about +Y, scale (2, 3, 4), translation (1, 2, 3).
  const b = triangleModel();
  b.json.nodes = [{ mesh: 0, matrix: [0, 0, -2, 0, 0, 3, 0, 0, 4, 0, 0, 0, 1, 2, 3, 1] }];
  const node = parseGlb(b.toGlb()).nodes[0];
  assertClose(node.rotation, [0, half, 0, half]);
  assertClose(node.scale, [2, 3, 4]);
});

test('a mirroring matrix (negative determinant) gets a negative x scale and still recomposes', () => {
  const mirrors = [
    [-1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
    [1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
    composeMatrix([4, 5, 6], [0, Math.SQRT1_2, 0, Math.SQRT1_2], [2, 3, -4]),
  ];
  const expected = [
    { q: [0, 0, 0, 1], s: [-1, 1, 1] },
    { q: [0, 0, 1, 0], s: [-1, 1, 1] },
  ];
  mirrors.forEach((matrix, i) => {
    const b = triangleModel();
    b.json.nodes = [{ mesh: 0, matrix }];
    const node = parseGlb(b.toGlb()).nodes[0];
    assert.ok(node.scale[0] < 0 && node.scale[1] > 0 && node.scale[2] > 0, `case ${i}: scale ${node.scale}`);
    assertClose(composeMatrix(node.translation, node.rotation, node.scale), matrix);
    if (i < expected.length) {
      assertClose(node.rotation, expected[i].q);
      assertClose(node.scale, expected[i].s);
    }
  });
});

test('the default scene is the one named by "scene"', () => {
  const b = triangleModel();
  b.json.nodes = [{ mesh: 0 }, { name: 'Other' }, { name: 'Third' }];
  b.json.scenes = [{ nodes: [0] }, { nodes: [2, 1] }];
  b.json.scene = 1;
  const asset = parseGlb(b.toGlb());
  assert.deepEqual(asset.roots, [2, 1]);
  assert.deepEqual(asset.warnings, ['scenes other than the default scene dropped']);
});

test('skins: joints of 8 and 16 bits, weights renormalised, inverse bind matrices, identity by default', () => {
  const b = triangleModel();
  b.json.nodes = [
    { name: 'Figure', mesh: 0, skin: 0, children: [1] },
    { name: 'Hip', children: [2] },
    { name: 'Knee', translation: [0, -1, 0] },
  ];
  const ibm = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0, 1];
  b.add('skins', { name: 'Rig', joints: [1, 2], inverseBindMatrices: b.addAccessor({ type: 'MAT4', componentType: FLOAT, values: ibm }) });
  b.add('skins', { joints: [2] });
  attributes(b).JOINTS_0 = b.addAccessor({ type: 'VEC4', componentType: UNSIGNED_BYTE, values: [0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0] });
  attributes(b).WEIGHTS_0 = b.addAccessor({ type: 'VEC4', componentType: FLOAT, values: [2, 2, 0, 0, 1, 0, 0, 0, 0.25, 0.25, 0.25, 0.25] });
  const asset = parseGlb(b.toGlb());
  const prim = asset.meshes[0].primitives[0];
  assert.deepEqual(prim.joints, Uint16Array.from([0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0]));
  assert.deepEqual(prim.weights, f32([0.5, 0.5, 0, 0, 1, 0, 0, 0, 0.25, 0.25, 0.25, 0.25]));
  assert.deepEqual(asset.skins, [
    { name: 'Rig', joints: [1, 2], inverseBindMatrices: f32(ibm) },
    { name: '', joints: [2], inverseBindMatrices: f32([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]) },
  ]);
  assert.equal(asset.nodes[0].skin, 0);

  attributes(b).JOINTS_0 = b.addAccessor({ type: 'VEC4', componentType: UNSIGNED_SHORT, values: [1, 0, 0, 0, 1, 1, 0, 0, 0, 1, 0, 1] });
  attributes(b).WEIGHTS_0 = b.addAccessor({
    type: 'VEC4',
    componentType: UNSIGNED_BYTE,
    normalized: true,
    values: [255, 0, 0, 0, 100, 100, 0, 0, 0, 51, 0, 51],
  });
  const again = parseGlb(b.toGlb()).meshes[0].primitives[0];
  assert.deepEqual(again.joints, Uint16Array.from([1, 0, 0, 0, 1, 1, 0, 0, 0, 1, 0, 1]));
  assert.deepEqual(again.weights, f32([1, 0, 0, 0, 0.5, 0.5, 0, 0, 0, 0.5, 0, 0.5]));

  attributes(b).WEIGHTS_0 = b.addAccessor({
    type: 'VEC4',
    componentType: UNSIGNED_SHORT,
    normalized: true,
    values: [65535, 0, 0, 0, 0, 65535, 0, 0, 0, 0, 0, 65535],
  });
  assert.deepEqual(parseGlb(b.toGlb()).meshes[0].primitives[0].weights, f32([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1]));
});

/** A model with nodes 0 (mesh) and 1, and an empty animation 0 to which tests add channels. */
function animatedModel(): GltfBuilder {
  const b = triangleModel();
  b.json.nodes = [{ name: 'Body', mesh: 0, children: [1] }, { name: 'Arm' }];
  b.add('animations', { name: 'idle', channels: [], samplers: [] });
  return b;
}

function addChannel(b: GltfBuilder, node: number, path: string, sampler: Entry): void {
  const animation = entry(b, 'animations', 0);
  const samplers = animation.samplers as Entry[];
  (animation.channels as Entry[]).push({ sampler: samplers.length, target: { node, path } });
  samplers.push(sampler);
}

function keys(b: GltfBuilder, type: 'SCALAR' | 'VEC3' | 'VEC4', values: number[], componentType = FLOAT, normalized?: boolean): number {
  return b.addAccessor({ type, componentType, values, normalized });
}

test('animations: LINEAR translation, STEP rotation, scale keys; duration is the last key time', () => {
  const b = animatedModel();
  addChannel(b, 1, 'translation', {
    input: keys(b, 'SCALAR', [0, 0.5, 1.25]),
    output: keys(b, 'VEC3', [0, 0, 0, 1, 2, 3, -1, 0, 0.5]),
  });
  addChannel(b, 1, 'rotation', {
    input: keys(b, 'SCALAR', [0, 2]),
    output: keys(b, 'VEC4', [0, 0, 0, 1, 0, 0.6, 0, 0.8]),
    interpolation: 'STEP',
  });
  addChannel(b, 0, 'scale', { input: keys(b, 'SCALAR', [0.5]), output: keys(b, 'VEC3', [2, 2, 2]), interpolation: 'LINEAR' });
  const asset = parseGlb(b.toGlb());
  assert.deepEqual(asset.animations, [
    {
      name: 'idle',
      duration: 2,
      channels: [
        { node: 1, path: 'translation', interpolation: 'LINEAR', times: f32([0, 0.5, 1.25]), values: f32([0, 0, 0, 1, 2, 3, -1, 0, 0.5]) },
        { node: 1, path: 'rotation', interpolation: 'STEP', times: f32([0, 2]), values: f32([0, 0, 0, 1, 0, 0.6, 0, 0.8]) },
        { node: 0, path: 'scale', interpolation: 'LINEAR', times: f32([0.5]), values: f32([2, 2, 2]) },
      ],
    },
  ]);
  assert.deepEqual(asset.warnings, []);
});

test('rotation keys in every normalized integer format are converted as the specification says', () => {
  const cases = [
    { componentType: BYTE, values: [0, 0, -128, 127, 0, 64, 0, -127], expected: [0, 0, -1, 1, 0, 64 / 127, 0, -1] },
    { componentType: UNSIGNED_BYTE, values: [0, 0, 0, 255, 0, 51, 0, 255], expected: [0, 0, 0, 1, 0, 0.2, 0, 1] },
    { componentType: SHORT, values: [0, -32768, 0, 32767, 16384, 0, 0, -32767], expected: [0, -1, 0, 1, 16384 / 32767, 0, 0, -1] },
    { componentType: UNSIGNED_SHORT, values: [0, 0, 65535, 0, 0, 13107, 0, 65535], expected: [0, 0, 1, 0, 0, 0.2, 0, 1] },
  ];
  for (const { componentType, values, expected } of cases) {
    const b = animatedModel();
    addChannel(b, 1, 'rotation', { input: keys(b, 'SCALAR', [0, 1]), output: keys(b, 'VEC4', values, componentType, true) });
    assert.deepEqual(parseGlb(b.toGlb()).animations[0].channels[0].values, f32(expected), `component type ${componentType}`);
  }
});

test('CUBICSPLINE keeps the value of each key, drops the tangents, and warns', () => {
  const b = animatedModel();
  // Per key: in-tangent, value, out-tangent.
  const output = [9, 9, 9, 1, 2, 3, 8, 8, 8, 7, 7, 7, 4, 5, 6, 6, 6, 6];
  addChannel(b, 1, 'translation', { input: keys(b, 'SCALAR', [0, 3]), output: keys(b, 'VEC3', output), interpolation: 'CUBICSPLINE' });
  const asset = parseGlb(b.toGlb());
  assert.deepEqual(asset.animations[0].channels, [
    { node: 1, path: 'translation', interpolation: 'LINEAR', times: f32([0, 3]), values: f32([1, 2, 3, 4, 5, 6]) },
  ]);
  assert.equal(asset.animations[0].duration, 3);
  assert.deepEqual(asset.warnings, ['CUBICSPLINE tangents dropped (keys are interpolated linearly)']);
});

// ---------------------------------------------------------------------------------------------
// Dropped features: each gives exactly one warning

const dropped: { feature: string; edit: (b: GltfBuilder) => void; warning: string }[] = [
  {
    feature: 'morph targets',
    edit: (b) => {
      primitive(b).targets = [{ POSITION: 0 }];
      entry(b, 'nodes', 0).weights = [0.5];
    },
    warning: 'morph targets dropped',
  },
  {
    feature: 'morph target animation channels',
    edit: (b) => {
      b.add('animations', { channels: [{ sampler: 0, target: { node: 0, path: 'weights' } }], samplers: [{ input: 0, output: 0 }] });
    },
    warning: 'morph target animation channels dropped',
  },
  {
    feature: 'cameras',
    edit: (b) => {
      b.add('cameras', { type: 'perspective', perspective: { yfov: 1, znear: 0.1 } });
      entry(b, 'nodes', 0).camera = 0;
    },
    warning: 'cameras dropped',
  },
  {
    feature: 'lights (an extension that is used, not required)',
    edit: (b) => {
      b.json.extensionsUsed = ['KHR_lights_punctual'];
      b.json.extensions = { KHR_lights_punctual: { lights: [{ type: 'point' }] } };
    },
    warning: 'extension KHR_lights_punctual dropped',
  },
  {
    feature: 'texture coordinate set 1 as an attribute',
    edit: (b) => {
      attributes(b).TEXCOORD_1 = b.addAccessor({ type: 'VEC2', componentType: FLOAT, values: [0, 0, 1, 0, 0, 1] });
    },
    warning: 'texture coordinate sets above 0 dropped (textures that use them are not shown)',
  },
  {
    feature: 'a texture on texture coordinate set 1',
    edit: (b) => {
      b.addImage(PNG, 'image/png');
      b.add('textures', { source: 0 });
      b.add('materials', { pbrMetallicRoughness: { baseColorTexture: { index: 0, texCoord: 1 } } });
    },
    warning: 'texture coordinate sets above 0 dropped (textures that use them are not shown)',
  },
  {
    feature: 'sampler settings',
    edit: (b) => {
      b.addImage(PNG, 'image/png');
      b.add('samplers', { magFilter: 9728, wrapS: 33071 });
      b.add('textures', { source: 0, sampler: 0 });
      b.add('materials', { pbrMetallicRoughness: { baseColorTexture: { index: 0 } } });
    },
    warning: 'sampler wrap and filter settings dropped',
  },
  {
    feature: 'a texture without a PNG or JPEG source',
    edit: (b) => {
      b.add('textures', { extensions: { EXT_texture_webp: { source: 0 } } });
      b.add('materials', { pbrMetallicRoughness: { baseColorTexture: { index: 0 } } });
    },
    warning: 'textures without a PNG or JPEG source dropped',
  },
  {
    feature: 'metallic-roughness textures',
    edit: (b) => {
      b.addImage(PNG, 'image/png');
      b.add('textures', { source: 0 });
      b.add('materials', { pbrMetallicRoughness: { metallicRoughnessTexture: { index: 0 } } });
    },
    warning: 'metallic-roughness textures dropped',
  },
  {
    feature: 'occlusion textures',
    edit: (b) => {
      b.addImage(PNG, 'image/png');
      b.add('textures', { source: 0 });
      b.add('materials', { occlusionTexture: { index: 0 } });
    },
    warning: 'occlusion textures dropped',
  },
  {
    feature: 'normal texture scale',
    edit: (b) => {
      b.addImage(PNG, 'image/png');
      b.add('textures', { source: 0 });
      b.add('materials', { normalTexture: { index: 0, scale: 0.5 } });
    },
    warning: 'normal texture scale dropped',
  },
  {
    feature: 'other vertex attributes',
    edit: (b) => {
      attributes(b).TANGENT = b.addAccessor({ type: 'VEC4', componentType: FLOAT, values: new Array<number>(12).fill(1) });
    },
    warning: 'vertex attribute TANGENT dropped',
  },
  {
    feature: 'animation channels without a target node',
    edit: (b) => {
      b.add('animations', { channels: [{ sampler: 0, target: { path: 'translation' } }], samplers: [{ input: 0, output: 0 }] });
    },
    warning: 'animation channels without a target node dropped',
  },
  {
    feature: 'a document without a scene',
    edit: (b) => {
      delete b.json.scenes;
    },
    warning: 'the file has no scene; all root nodes are shown',
  },
];

for (const { feature, edit, warning } of dropped) {
  test(`dropped feature, with a warning: ${feature}`, () => {
    const b = triangleModel();
    edit(b);
    assert.deepEqual(parseGlb(b.toGlb()).warnings, [warning]);
  });
}

test('a texture on coordinate set 1 is not shown; sampler settings do not remove the texture', () => {
  const b = triangleModel();
  b.addImage(PNG, 'image/png');
  b.add('samplers', { wrapT: 33648 });
  b.add('textures', { source: 0, sampler: 0 });
  b.add('materials', { pbrMetallicRoughness: { baseColorTexture: { index: 0 } }, emissiveTexture: { index: 0, texCoord: 1 } });
  const material = parseGlb(b.toGlb()).materials[0];
  assert.equal(material.baseColorImage, 0);
  assert.equal(material.emissiveImage, -1);
});

test('an unknown GLB chunk after the binary chunk is skipped with a warning', () => {
  const b = triangleModel();
  const json = { ...b.json, buffers: [{ byteLength: b.binary().length }] };
  const glb = glbFromChunks([
    glbChunk(CHUNK_JSON, new TextEncoder().encode(JSON.stringify(json)), 0x20),
    glbChunk(CHUNK_BIN, b.binary(), 0),
    glbChunk(0x12345678, Uint8Array.from([1, 2, 3, 4]), 0),
  ]);
  assert.deepEqual(parseGlb(glb).warnings, ['GLB chunk of unknown type 0x12345678 skipped']);
});

// ---------------------------------------------------------------------------------------------
// Errors

function assertGlbThrows(b: GltfBuilder, message: RegExp): void {
  assert.throws(() => parseGlb(b.toGlb()), message);
}

test('a required extension that the reader does not implement is an error', () => {
  for (const name of ['KHR_draco_mesh_compression', 'EXT_meshopt_compression', 'KHR_texture_basisu']) {
    const b = triangleModel();
    b.json.extensionsUsed = [name];
    b.json.extensionsRequired = [name];
    assertGlbThrows(b, new RegExp(`extensionsRequired names ${name}, which this reader does not support`));
  }
});

test('a sparse accessor is an error', () => {
  const b = triangleModel();
  entry(b, 'accessors', 0).sparse = { count: 1, indices: { bufferView: 0, componentType: UNSIGNED_BYTE }, values: { bufferView: 0 } };
  assertGlbThrows(b, /accessors\[0\] is a sparse accessor/);
});

test('primitive modes other than triangles are errors', () => {
  for (const mode of [0, 1, 2, 3, 5, 6]) {
    const b = triangleModel();
    primitive(b).mode = mode;
    assertGlbThrows(b, new RegExp(`mode is ${mode}; only triangle lists \\(4\\) are supported`));
  }
});

test('an index past the vertex list is an error', () => {
  const b = triangleModel();
  primitive(b).indices = b.addAccessor({ type: 'SCALAR', componentType: UNSIGNED_SHORT, values: [0, 1, 3] });
  assertGlbThrows(b, /\(indices\) element 2 is 3, past the 3 vertices/);
});

test('a non-finite number in positions or other float data is an error', () => {
  for (const bad of [NaN, Infinity, -Infinity]) {
    const b = triangleModel();
    entry(b, 'accessors', 0).bufferView = b.addBufferView(
      new Uint8Array(Float32Array.from([0, 0, 0, 1, bad, 0, 0, 1, 0]).buffer),
    );
    assertGlbThrows(b, /accessors\[0\] element 1 is not a finite number/);
  }
  const b = triangleModel();
  attributes(b).TEXCOORD_0 = b.addAccessor({ type: 'VEC2', componentType: FLOAT, values: [0, 0, NaN, 0, 0, 1] });
  assertGlbThrows(b, /accessors\[1\] element 1 is not a finite number/);
});

test('offsets and lengths that leave their buffer are errors', () => {
  const cases: { edit: (b: GltfBuilder) => void; message: RegExp }[] = [
    { edit: (b) => (entry(b, 'bufferViews', 0).byteOffset = 4), message: /bufferViews\[0\] \(bytes 4 to 40\) leaves buffer 0 \(36 bytes\)/ },
    { edit: (b) => (entry(b, 'bufferViews', 0).byteLength = 40), message: /bufferViews\[0\] \(bytes 0 to 40\) leaves buffer 0 \(36 bytes\)/ },
    { edit: (b) => (entry(b, 'bufferViews', 0).byteLength = 32), message: /accessors\[0\] needs 36 bytes of bufferViews\[0\], which has 32/ },
    { edit: (b) => (entry(b, 'accessors', 0).byteOffset = 4), message: /accessors\[0\] needs 40 bytes of bufferViews\[0\], which has 36/ },
    { edit: (b) => (entry(b, 'accessors', 0).count = 4), message: /accessors\[0\] needs 48 bytes/ },
    { edit: (b) => (entry(b, 'bufferViews', 0).byteStride = 8), message: /12-byte elements, more than the byteStride 8/ },
    { edit: (b) => (entry(b, 'bufferViews', 0).byteStride = 6), message: /byteStride must be a multiple of 4 from 4 to 252, got 6/ },
    { edit: (b) => (entry(b, 'bufferViews', 0).byteStride = 256), message: /byteStride must be a multiple of 4 from 4 to 252, got 256/ },
    { edit: (b) => (entry(b, 'bufferViews', 0).buffer = 1), message: /bufferViews\[0\]\.buffer is 1, past the end of buffers \(1 entries\)/ },
    { edit: (b) => (entry(b, 'accessors', 0).bufferView = 9), message: /accessors\[0\]\.bufferView is 9, past the end of bufferViews/ },
    { edit: (b) => (attributes(b).POSITION = 5), message: /attributes\.POSITION is 5, past the end of accessors/ },
    { edit: (b) => (entry(b, 'nodes', 0).mesh = 1), message: /nodes\[0\]\.mesh is 1, past the end of meshes/ },
    { edit: (b) => (primitive(b).material = 0), message: /material is 0, past the end of materials \(0 entries\)/ },
    { edit: (b) => (entry(b, 'scenes', 0).nodes = [1]), message: /scenes\[0\]\.nodes\[0\] is 1, past the end of nodes/ },
  ];
  for (const { edit, message } of cases) {
    const b = triangleModel();
    edit(b);
    assertGlbThrows(b, message);
  }
});

test('a buffer larger than the binary chunk is an error', () => {
  const b = triangleModel();
  b.json.buffers = [{ byteLength: 40 }];
  assertGlbThrows(b, /buffers\[0\] says 40 bytes, its data has 36/);
});

test('a GLB without a binary chunk, or with a buffer that is not the binary chunk, is an error', () => {
  const b = triangleModel();
  assert.throws(() => parseGlb(encodeGlb({ ...b.json, buffers: [{ byteLength: 36 }] }, null)), /buffers\[0\] has no uri and is not the binary chunk/);
  b.json.buffers = [{ byteLength: 36 }, { byteLength: 36 }];
  entry(b, 'bufferViews', 0).buffer = 1;
  assertGlbThrows(b, /buffers\[1\] has no uri and is not the binary chunk/);
});

test('numbers of the wrong kind are errors', () => {
  const cases: { edit: (b: GltfBuilder) => void; message: RegExp }[] = [
    { edit: (b) => (entry(b, 'accessors', 0).count = '3'), message: /accessors\[0\]\.count must be a non-negative integer, got "3"/ },
    { edit: (b) => (entry(b, 'accessors', 0).count = 0), message: /accessors\[0\]\.count must be at least 1/ },
    { edit: (b) => (entry(b, 'accessors', 0).count = 2.5), message: /count must be a non-negative integer, got 2.5/ },
    { edit: (b) => (entry(b, 'accessors', 0).byteOffset = -4), message: /byteOffset must be a non-negative integer, got -4/ },
    { edit: (b) => (entry(b, 'accessors', 0).componentType = 5124), message: /componentType 5124 is not a glTF component type/ },
    { edit: (b) => (entry(b, 'accessors', 0).type = 'VEC5'), message: /type "VEC5" is not a glTF accessor type/ },
    { edit: (b) => (entry(b, 'accessors', 0).type = 'VEC2'), message: /\(POSITION\) is VEC2 FLOAT; allowed: VEC3 FLOAT/ },
    { edit: (b) => (entry(b, 'accessors', 0).normalized = true), message: /\(POSITION\) is VEC3 FLOAT normalized; allowed: VEC3 FLOAT/ },
    { edit: (b) => (entry(b, 'accessors', 0).normalized = 'yes'), message: /normalized must be true or false/ },
    { edit: (b) => (entry(b, 'nodes', 0).translation = [1, 2]), message: /nodes\[0\]\.translation must be a list of 3 numbers/ },
    { edit: (b) => (entry(b, 'nodes', 0).translation = [1, '2', 3]), message: /nodes\[0\]\.translation\[1\] must be a finite number/ },
    { edit: (b) => (entry(b, 'nodes', 0).rotation = [0, 0, 0, 2]), message: /nodes\[0\]\.rotation must be a unit quaternion, its length is 2/ },
    { edit: (b) => (entry(b, 'nodes', 0).name = 7), message: /nodes\[0\]\.name must be a string, got 7/ },
    { edit: (b) => (entry(b, 'nodes', 0).mesh = -1), message: /nodes\[0\]\.mesh must be a non-negative integer, got -1/ },
    { edit: (b) => (entry(b, 'nodes', 0).children = 1), message: /nodes\[0\]\.children must be an array/ },
    { edit: (b) => (b.json.nodes = { 0: {} }), message: /nodes must be an array/ },
    { edit: (b) => (b.json.meshes = [7]), message: /meshes\[0\] must be an object, got 7/ },
    { edit: (b) => (b.json.asset = { version: '1.0' }), message: /asset\.version is "1\.0"; only glTF 2\.x is supported/ },
    { edit: (b) => delete b.json.asset, message: /asset must be an object, got nothing/ },
    { edit: (b) => (b.json.extensionsUsed = [3]), message: /extensionsUsed\[0\] must be a string/ },
  ];
  for (const { edit, message } of cases) {
    const b = triangleModel();
    edit(b);
    assertGlbThrows(b, message);
  }
  // JSON cannot hold Infinity, but an object given to parseGltf can.
  const b = triangleModel();
  entry(b, 'nodes', 0).translation = [Infinity, 0, 0];
  assert.throws(() => parseGltf(b.toGltf('data-uri').json, noFiles), /translation\[0\] must be a finite number/);
});

test('material values out of range are errors', () => {
  const cases: [Entry, RegExp][] = [
    [{ pbrMetallicRoughness: { baseColorFactor: [1, 1, 1.5, 1] } }, /baseColorFactor\[2\] must be between 0 and 1, got 1.5/],
    [{ pbrMetallicRoughness: { metallicFactor: -0.1 } }, /metallicFactor must be between 0 and 1/],
    [{ emissiveFactor: [0, 2, 0] }, /emissiveFactor\[1\] must be between 0 and 1/],
    [{ alphaMode: 'CLIP' }, /alphaMode "CLIP" is not OPAQUE, MASK or BLEND/],
    [{ alphaCutoff: -1 }, /alphaCutoff must be between 0 and Infinity/],
    [{ doubleSided: 1 }, /doubleSided must be true or false/],
    [{ normalTexture: { index: 0 } }, /normalTexture\.index is 0, past the end of textures \(0 entries\)/],
    [{ normalTexture: {} }, /normalTexture\.index must be a non-negative integer, got nothing/],
  ];
  for (const [material, message] of cases) {
    const b = triangleModel();
    b.add('materials', material);
    assertGlbThrows(b, message);
  }
});

test('broken vertex data is an error: zero normals, bad weights, joints without weights, joints past the skin', () => {
  const cases: { edit: (b: GltfBuilder) => void; message: RegExp }[] = [
    {
      edit: (b) => (attributes(b).NORMAL = b.addAccessor({ type: 'VEC3', componentType: FLOAT, values: [0, 0, 1, 0, 0, 0, 1, 0, 0] })),
      message: /\(NORMAL\) vertex 1 has a zero normal/,
    },
    {
      edit: (b) => (attributes(b).NORMAL = b.addAccessor({ type: 'VEC3', componentType: FLOAT, values: [0, 0, 1, 0, 0, 1] })),
      message: /\(NORMAL\) has 2 elements, expected 3/,
    },
    {
      edit: (b) => {
        attributes(b).JOINTS_0 = b.addAccessor({ type: 'VEC4', componentType: UNSIGNED_BYTE, values: new Array<number>(12).fill(0) });
        attributes(b).WEIGHTS_0 = b.addAccessor({ type: 'VEC4', componentType: FLOAT, values: [1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0] });
      },
      message: /\(WEIGHTS_0\) vertex 1 has four zero weights/,
    },
    {
      edit: (b) => {
        attributes(b).JOINTS_0 = b.addAccessor({ type: 'VEC4', componentType: UNSIGNED_BYTE, values: new Array<number>(12).fill(0) });
        attributes(b).WEIGHTS_0 = b.addAccessor({ type: 'VEC4', componentType: FLOAT, values: [1, 0, 0, 0, 2, -1, 0, 0, 1, 0, 0, 0] });
      },
      message: /\(WEIGHTS_0\) vertex 1 has a negative weight/,
    },
    {
      edit: (b) => {
        attributes(b).JOINTS_0 = b.addAccessor({ type: 'VEC4', componentType: UNSIGNED_BYTE, values: new Array<number>(12).fill(0) });
      },
      message: /must have both JOINTS_0 and WEIGHTS_0, or neither/,
    },
    {
      edit: (b) => {
        b.json.nodes = [{ mesh: 0, skin: 0, children: [1] }, {}];
        b.add('skins', { joints: [1] });
        attributes(b).JOINTS_0 = b.addAccessor({ type: 'VEC4', componentType: UNSIGNED_BYTE, values: [0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0] });
        attributes(b).WEIGHTS_0 = b.addAccessor({ type: 'VEC4', componentType: FLOAT, values: [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0] });
      },
      message: /\(JOINTS_0\) value 1 is past the 1 joints of skins\[0\]/,
    },
    {
      edit: (b) => {
        b.json.nodes = [{ mesh: 0, skin: 0, children: [1] }, {}];
        b.add('skins', { joints: [1] });
      },
      message: /has no JOINTS_0, but nodes\[0\] skins it/,
    },
    {
      edit: (b) => {
        b.json.nodes = [{ mesh: 0 }, { skin: 0 }];
        b.add('skins', { joints: [0] });
      },
      message: /nodes\[1\] has a skin but no mesh/,
    },
    {
      edit: (b) => b.add('skins', { joints: [0, 0] }),
      message: /skins\[0\]\.joints lists 0 twice/,
    },
    {
      edit: (b) => b.add('skins', { joints: [0], inverseBindMatrices: b.addAccessor({ type: 'MAT4', componentType: FLOAT, values: new Array<number>(32).fill(0) }) }),
      message: /\(inverseBindMatrices\) has 2 elements, expected 1/,
    },
    {
      edit: (b) => (primitive(b).indices = b.addAccessor({ type: 'SCALAR', componentType: UNSIGNED_BYTE, values: [0, 1] })),
      message: /\(indices\) has 2 elements; not a multiple of 3/,
    },
    {
      edit: (b) => (primitive(b).indices = b.addAccessor({ type: 'SCALAR', componentType: SHORT, values: [0, 1, 2] })),
      message: /\(indices\) is SCALAR SHORT; allowed/,
    },
    {
      edit: (b) => delete attributes(b).POSITION,
      message: /attributes\.POSITION must be a non-negative integer, got nothing/,
    },
  ];
  for (const { edit, message } of cases) {
    const b = triangleModel();
    edit(b);
    assertGlbThrows(b, message);
  }
});

test('a node matrix with shear, a projective row, or a zero scale is an error', () => {
  const cases: [number[], RegExp][] = [
    [[1, 0, 0, 0, 0.5, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], /matrix has shear/],
    [[1, 0, 0, 0.1, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], /matrix is not an affine transform/],
    [[0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], /matrix has a zero scale/],
    [[1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0], /matrix must be a list of 16 numbers/],
  ];
  for (const [matrix, message] of cases) {
    const b = triangleModel();
    b.json.nodes = [{ mesh: 0, matrix }];
    assertGlbThrows(b, message);
  }
  const b = triangleModel();
  b.json.nodes = [{ mesh: 0, matrix: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], scale: [1, 1, 1] }];
  assertGlbThrows(b, /has both a matrix and translation, rotation or scale/);
});

test('a cycle in the node tree, or a node with two parents, is an error', () => {
  const cases: [Entry[], unknown, RegExp][] = [
    [[{ mesh: 0, children: [0] }], [0], /nodes\[0\] is its own child/],
    [[{ mesh: 0 }, { children: [2] }, { children: [1] }], [0], /nodes\[1\] is part of a cycle/],
    [[{ mesh: 0, children: [1] }, { children: [2] }, { children: [0] }], [], /nodes\[0\] is part of a cycle in the node tree/],
    [[{ mesh: 0, children: [2] }, { children: [2] }, {}], [0, 1], /nodes\[2\] has two parents: nodes 0 and 1/],
    [[{ mesh: 0, children: [1, 1] }, {}], [0], /nodes\[0\]\.children lists 1 twice/],
    [[{ mesh: 0, children: [1] }, {}], [0, 1], /scenes\[0\]\.nodes lists node 1, which is not a root/],
  ];
  for (const [nodes, roots, message] of cases) {
    const b = triangleModel();
    b.json.nodes = nodes;
    entry(b, 'scenes', 0).nodes = roots;
    assertGlbThrows(b, message);
  }
});

test('animation data that is not sound is an error', () => {
  const cases: { edit: (b: GltfBuilder) => void; message: RegExp }[] = [
    {
      edit: (b) => addChannel(b, 1, 'translation', { input: keys(b, 'SCALAR', [0, 1, 1]), output: keys(b, 'VEC3', new Array<number>(9).fill(0)) }),
      message: /\(key times\) is not strictly increasing at key 2/,
    },
    {
      edit: (b) => addChannel(b, 1, 'translation', { input: keys(b, 'SCALAR', [-1, 1]), output: keys(b, 'VEC3', new Array<number>(6).fill(0)) }),
      message: /\(key times\) starts at -1, before 0/,
    },
    {
      edit: (b) => addChannel(b, 1, 'translation', { input: keys(b, 'SCALAR', [0, 1]), output: keys(b, 'VEC3', new Array<number>(9).fill(0)) }),
      message: /\(translation keys\) has 3 elements, expected 2/,
    },
    {
      edit: (b) =>
        addChannel(b, 1, 'scale', {
          input: keys(b, 'SCALAR', [0, 1]),
          output: keys(b, 'VEC3', new Array<number>(6).fill(0)),
          interpolation: 'CUBICSPLINE',
        }),
      message: /\(scale keys\) has 2 elements, expected 6/,
    },
    {
      edit: (b) => addChannel(b, 1, 'rotation', { input: keys(b, 'SCALAR', [0]), output: keys(b, 'VEC3', [0, 0, 0]) }),
      message: /\(rotation keys\) is VEC3 FLOAT; allowed: VEC4 FLOAT/,
    },
    {
      edit: (b) => addChannel(b, 1, 'scale', { input: keys(b, 'SCALAR', [0]), output: keys(b, 'VEC3', [0, 0, 0]), interpolation: 'SMOOTH' }),
      message: /interpolation "SMOOTH" is not LINEAR, STEP or CUBICSPLINE/,
    },
    {
      edit: (b) => addChannel(b, 1, 'pointer', { input: keys(b, 'SCALAR', [0]), output: keys(b, 'VEC3', [0, 0, 0]) }),
      message: /path "pointer" is not translation, rotation, scale or weights/,
    },
    {
      edit: (b) => {
        addChannel(b, 1, 'scale', { input: keys(b, 'SCALAR', [0]), output: keys(b, 'VEC3', [1, 1, 1]) });
        addChannel(b, 1, 'scale', { input: keys(b, 'SCALAR', [0]), output: keys(b, 'VEC3', [1, 1, 1]) });
      },
      message: /channels\[1\] animates the scale of node 1 a second time/,
    },
    {
      edit: (b) => addChannel(b, 5, 'scale', { input: keys(b, 'SCALAR', [0]), output: keys(b, 'VEC3', [1, 1, 1]) }),
      message: /target\.node is 5, past the end of nodes/,
    },
  ];
  for (const { edit, message } of cases) {
    const b = animatedModel();
    edit(b);
    assertGlbThrows(b, message);
  }
});

test('images that are not what they claim are errors', () => {
  const cases: { edit: (b: GltfBuilder) => void; message: RegExp }[] = [
    { edit: (b) => b.addImage(JPEG, 'image/png'), message: /images\[0\] says image\/png, but its bytes are image\/jpeg/ },
    { edit: (b) => b.addImage(Uint8Array.from([0x52, 0x49, 0x46, 0x46, 0, 0]), 'image/webp'), message: /images\[0\] is neither a PNG nor a JPEG file/ },
    { edit: (b) => b.addImage(PNG, 'image/webp'), message: /mimeType "image\/webp" is not supported \(PNG or JPEG only\)/ },
    { edit: (b) => b.add('images', { uri: dataUri('image/jpeg', PNG) }), message: /images\[0\] says image\/jpeg, but its bytes are image\/png/ },
    { edit: (b) => b.add('images', { uri: 'data:image/png,abc' }), message: /images\[0\]\.uri is a data: URI that is not base64/ },
    { edit: (b) => b.add('images', { uri: 'data:image/png;base64,@@@' }), message: /images\[0\]\.uri is a data: URI with invalid base64/ },
    { edit: (b) => b.add('images', {}), message: /images\[0\] must have exactly one of uri and bufferView/ },
    {
      edit: (b) => b.add('images', { uri: dataUri('image/png', PNG), bufferView: 0 }),
      message: /images\[0\] must have exactly one of uri and bufferView/,
    },
    {
      edit: (b) => b.add('images', { bufferView: 0, mimeType: 'image/png' }),
      message: /images\[0\] is neither a PNG nor a JPEG file/,
    },
    {
      edit: (b) => {
        const view = b.addBufferView(concatBytes([PNG, PNG]), 12);
        b.add('images', { bufferView: view, mimeType: 'image/png' });
      },
      message: /images\[0\] uses bufferViews\[1\], which has a byteStride/,
    },
  ];
  for (const { edit, message } of cases) {
    const b = triangleModel();
    edit(b);
    assertGlbThrows(b, message);
  }
});

test('URIs that are absolute, have a scheme, climb out with "..", or use a backslash are errors', () => {
  const bad: [string, RegExp][] = [
    ['/etc/passwd', /is an absolute path/],
    ['//evil.example/model.bin', /is an absolute path/],
    ['http://evil.example/model.bin', /has a scheme other than data:/],
    ['https://evil.example/model.bin', /has a scheme other than data:/],
    ['file:///etc/passwd', /has a scheme other than data:/],
    ['javascript:alert(1)', /has a scheme other than data:/],
    ['C:/models/model.bin', /has a scheme other than data:/],
    ['../model.bin', /contains "\.\."/],
    ['textures/../../model.bin', /contains "\.\."/],
    ['%2e%2e/model.bin', /contains "\.\."/],
    ['%2fetc/passwd', /is an absolute path/],
    ['textures\\model.bin', /contains a backslash/],
    ['textures%5cmodel.bin', /contains a backslash/],
    ['%252e%252e/model.bin', /contains a character not allowed in a file name/],
    ['model.bin?x=1', /contains a character not allowed in a file name/],
    ['model%00.bin', /contains a character not allowed in a file name/],
    ['%e0%a4%a', /has invalid percent-encoding/],
    ['', /is empty/],
  ];
  for (const [uri, message] of bad) {
    const b = triangleModel();
    const { json } = b.toGltf({ fileName: 'model.bin' });
    (json.buffers as Entry[])[0].uri = uri;
    assert.throws(() => parseGltf(json, noFiles), message, uri);
    const withImage = triangleModel();
    withImage.add('images', { uri });
    assert.throws(() => parseGltf(withImage.toGltf('data-uri').json, noFiles), message, `image ${uri}`);
  }
});

test('a GLB that names an external file is an error', () => {
  const b = triangleModel();
  b.json.buffers = [{ byteLength: 36, uri: 'model.bin' }];
  assertGlbThrows(b, /buffers\[0\]\.uri names the external file "model\.bin"; a \.glb must be self-contained/);
});

test('a resolver that returns something other than bytes is an error', () => {
  const { json } = triangleModel().toGltf({ fileName: 'model.bin' });
  assert.throws(() => parseGltf(json, () => 'oops' as unknown as Uint8Array), /for which resolve did not return a Uint8Array/);
});

test('a document that is not a JSON object is an error', () => {
  for (const json of [null, [], 'glTF', 42, true, undefined]) {
    assert.throws(() => parseGltf(json, noFiles), /glTF: the document must be an object/);
  }
  for (const text of ['[1, 2]', '"glTF"', 'null', '7']) {
    const glb = glbFromChunks([glbChunk(CHUNK_JSON, new TextEncoder().encode(text), 0x20)]);
    assert.throws(() => parseGlb(glb), /glTF: the document must be an object/, text);
  }
});

// ---------------------------------------------------------------------------------------------
// Damaged GLB containers

/** A GLB with several parts: mesh, image, skin-less animation. */
function richGlb(): Uint8Array {
  const b = animatedModel();
  b.addImage(PNG, 'image/png');
  b.add('textures', { source: 0 });
  b.add('materials', { pbrMetallicRoughness: { baseColorTexture: { index: 0 } } });
  primitive(b).material = 0;
  addChannel(b, 1, 'translation', { input: keys(b, 'SCALAR', [0, 1]), output: keys(b, 'VEC3', [0, 0, 0, 1, 1, 1]) });
  return b.toGlb();
}

function withUint32(bytes: Uint8Array, offset: number, value: number): Uint8Array {
  const copy = bytes.slice();
  new DataView(copy.buffer).setUint32(offset, value, true);
  return copy;
}

test('a truncated GLB throws at every length, with and without a matching header length', () => {
  const glb = richGlb();
  assert.equal(parseGlb(glb).images.length, 1);
  for (let length = 0; length < glb.length; length++) {
    const cut = glb.slice(0, length);
    assert.throws(() => parseGlb(cut), /GLB: |glTF: /, `length ${length}`);
    if (length >= 12) {
      assert.throws(() => parseGlb(withUint32(cut, 8, length)), /GLB: |glTF: /, `length ${length} with a patched header`);
    }
  }
});

test('damaged GLB headers and chunks are errors', () => {
  const glb = triangleModel().toGlb();
  const jsonLength = new DataView(glb.buffer).getUint32(12, true);
  const binHeader = 20 + jsonLength;
  const cases: [Uint8Array, RegExp][] = [
    [withUint32(glb, 0, 0x46546c68), /GLB: file does not start with "glTF"/],
    [withUint32(glb, 4, 1), /GLB: version 1 is not supported/],
    [withUint32(glb, 8, glb.length + 4), /GLB: header says \d+ bytes, file has \d+/],
    [concatBytes([glb, new Uint8Array(4)]), /GLB: header says \d+ bytes, file has \d+/],
    [withUint32(glb, 12, jsonLength + 4), /GLB: the JSON chunk is not valid JSON/],
    [withUint32(glb, 12, 0xfffffff0), /GLB: chunk 0 says 4294967280 bytes/],
    [withUint32(glb, 12, jsonLength - 2), /GLB: chunk 0 length \d+ is not a multiple of 4/],
    [withUint32(glb, 16, CHUNK_BIN), /GLB: the first chunk is not the JSON chunk/],
    [withUint32(glb, binHeader + 4, CHUNK_JSON), /GLB: file has a second JSON chunk/],
    [withUint32(glb, binHeader, 0xfffffff0), /GLB: chunk 1 says 4294967280 bytes/],
    [glbFromChunks([]), /GLB: file has no JSON chunk/],
    [glbFromChunks([glbChunk(CHUNK_JSON, Uint8Array.from([0x7b, 0xff, 0xfe, 0x7d]), 0x20)]), /GLB: the JSON chunk is not valid UTF-8/],
    [glbFromChunks([glbChunk(CHUNK_JSON, new TextEncoder().encode('{"asset": '), 0x20)]), /GLB: the JSON chunk is not valid JSON/],
    [
      glbFromChunks([
        glbChunk(CHUNK_JSON, new TextEncoder().encode('{}'), 0x20),
        glbChunk(CHUNK_BIN, new Uint8Array(4), 0),
        glbChunk(CHUNK_BIN, new Uint8Array(4), 0),
      ]),
      /GLB: file has a second binary chunk/,
    ],
  ];
  for (const [bytes, message] of cases) assert.throws(() => parseGlb(bytes), message);
  assert.throws(() => parseGlb('glTF' as unknown as Uint8Array), /GLB: input must be a Uint8Array/);
});

// ---------------------------------------------------------------------------------------------
// Limits

test('the limits are the ones in the contract', () => {
  assert.deepEqual(
    { ...GLTF_LIMITS },
    {
      maxFileBytes: 64 * 1024 * 1024,
      maxVertices: 2_000_000,
      maxTriangles: 2_000_000,
      maxNodes: 10_000,
      maxImages: 256,
      maxImageBytes: 32 * 1024 * 1024,
      maxKeys: 1_000_000,
    },
  );
  assert.ok(Object.isFrozen(GLTF_LIMITS));
});

test('limit: a GLB file larger than maxFileBytes', () => {
  assert.throws(() => parseGlb(new Uint8Array(GLTF_LIMITS.maxFileBytes + 1)), /GLB: file has 67108865 bytes, more than the limit of 67108864/);
});

test('limit: .gltf buffers larger than maxFileBytes, alone or together', () => {
  const big = new Uint8Array(GLTF_LIMITS.maxFileBytes + 1);
  const { json } = triangleModel().toGltf({ fileName: 'model.bin' });
  assert.throws(() => parseGltf(json, () => big), /buffers\[0\]\.uri names a file of 67108865 bytes, more than the limit of 67108864/);

  // Two buffers of 33 MB each: each is allowed, together they pass 64 MB.
  const b = triangleModel();
  attributes(b).NORMAL = b.add('accessors', { bufferView: 1, componentType: FLOAT, count: 3, type: 'VEC3' });
  b.add('bufferViews', { buffer: 1, byteLength: 36 });
  const half = new Uint8Array(33 * 1024 * 1024);
  const doc = b.toGltf({ fileName: 'a.bin' }).json;
  doc.buffers = [
    { uri: 'a.bin', byteLength: half.length },
    { uri: 'b.bin', byteLength: half.length },
  ];
  assert.throws(() => parseGltf(doc, () => half), /buffers\[1\]\.uri brings the loaded data to 69206016 bytes, more than the limit of 67108864/);
});

test('limit: vertices in total', () => {
  const single = triangleModel();
  entry(single, 'accessors', 0).count = GLTF_LIMITS.maxVertices + 1;
  assertGlbThrows(single, /accessors\[0\] brings the vertices to 2000001, more than the limit of 2000000/);

  // Two primitives of 1,000,002 vertices each (zeros: accessors without a buffer view).
  const b = triangleModel();
  const zeros = b.add('accessors', { componentType: FLOAT, count: 1_000_002, type: 'VEC3' });
  entry(b, 'meshes', 0).primitives = [{ attributes: { POSITION: zeros } }, { attributes: { POSITION: zeros } }];
  assertGlbThrows(b, /accessors\[1\] brings the vertices to 2000004, more than the limit of 2000000/);
});

test('limit: triangles in total', () => {
  const single = triangleModel();
  primitive(single).indices = single.add('accessors', { componentType: UNSIGNED_INT, count: 3 * (GLTF_LIMITS.maxTriangles + 1), type: 'SCALAR' });
  assertGlbThrows(single, /accessors\[1\] brings the triangles to 2000001, more than the limit of 2000000/);

  const b = triangleModel();
  const indices = b.add('accessors', { componentType: UNSIGNED_INT, count: 3_000_003, type: 'SCALAR' });
  entry(b, 'meshes', 0).primitives = [
    { attributes: { POSITION: 0 }, indices },
    { attributes: { POSITION: 0 }, indices },
  ];
  assertGlbThrows(b, /accessors\[1\] brings the triangles to 2000002, more than the limit of 2000000/);
});

test('limit: nodes', () => {
  const b = triangleModel();
  b.json.nodes = [{ mesh: 0 }, ...Array.from({ length: GLTF_LIMITS.maxNodes }, () => ({}))];
  assertGlbThrows(b, /nodes has 10001 entries, more than the limit of 10000/);
  b.json.nodes = [{ mesh: 0 }, ...Array.from({ length: GLTF_LIMITS.maxNodes - 1 }, () => ({}))];
  assert.equal(parseGlb(b.toGlb()).nodes.length, GLTF_LIMITS.maxNodes);
});

test('limit: joints over all skins', () => {
  const b = triangleModel();
  b.json.nodes = Array.from({ length: 6000 }, (_, i) => (i === 0 ? { mesh: 0 } : {}));
  const joints = Array.from({ length: 6000 }, (_, i) => i);
  b.add('skins', { joints });
  b.add('skins', { joints });
  assertGlbThrows(b, /skins list 12000 joints in total, more than the limit of 10000/);
});

test('limit: images, and bytes per image', () => {
  const many = triangleModel();
  many.json.images = Array.from({ length: GLTF_LIMITS.maxImages + 1 }, () => ({}));
  assertGlbThrows(many, /images has 257 entries, more than the limit of 256/);

  const view = triangleModel();
  view.add('bufferViews', { buffer: 0, byteLength: GLTF_LIMITS.maxImageBytes + 1 });
  view.add('images', { bufferView: 1, mimeType: 'image/png' });
  assertGlbThrows(view, /images\[0\] has 33554433 bytes, more than the limit of 33554432/);

  const file = triangleModel();
  file.add('images', { uri: 'big.png' });
  const big = new Uint8Array(GLTF_LIMITS.maxImageBytes + 1);
  assert.throws(() => parseGltf(file.toGltf('data-uri').json, () => big), /images\[0\]\.uri names a file of 33554433 bytes, more than the limit of 33554432/);

  const inline = triangleModel();
  inline.add('images', { uri: `data:image/png;base64,${'A'.repeat(Math.ceil((GLTF_LIMITS.maxImageBytes * 4) / 3) + 4)}` });
  assertGlbThrows(inline, /images\[0\]\.uri is a data: URI larger than the limit of 33554432 bytes/);
});

test('limit: animation keys in total', () => {
  const single = animatedModel();
  const input = single.add('accessors', { componentType: FLOAT, count: GLTF_LIMITS.maxKeys + 1, type: 'SCALAR' });
  addChannel(single, 1, 'scale', { input, output: keys(single, 'VEC3', [1, 1, 1]) });
  assertGlbThrows(single, /accessors\[\d+\] brings the keys to 1000001, more than the limit of 1000000/);

  // Two channels that share one sampler of 600,000 keys with increasing times.
  const b = animatedModel();
  const times = Array.from({ length: 600_000 }, (_, i) => i / 30);
  const shared = keys(b, 'SCALAR', times);
  const values = keys(b, 'VEC3', new Array<number>(3 * 600_000).fill(1));
  addChannel(b, 0, 'scale', { input: shared, output: values });
  addChannel(b, 1, 'scale', { input: shared, output: values });
  assertGlbThrows(b, /brings the keys to 1200000, more than the limit of 1000000/);
});

test('random byte damage gives a clear reader error or a readable file, never a crash from outside the reader', () => {
  const glb = richGlb();
  let seed = 12345;
  const random = (): number => {
    seed = (Math.imul(seed, 1103515245) + 12345) >>> 0;
    return seed / 2 ** 32;
  };
  let errors = 0;
  for (let round = 0; round < 3000; round++) {
    const damaged = glb.slice();
    const hits = 1 + Math.floor(random() * 4);
    for (let h = 0; h < hits; h++) damaged[Math.floor(random() * damaged.length)] = Math.floor(random() * 256);
    try {
      parseGlb(damaged);
    } catch (error) {
      errors++;
      assert.match((error as Error).message, /^(GLB|glTF): /, `round ${round}`);
    }
  }
  assert.ok(errors > 0);
});
