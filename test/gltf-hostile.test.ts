// Hostile files found in review (docs/spike/asset-spec.md, section 1, Safety gate): each one passed every single
// limit, yet made the reader or the geometry hang, allocate without bound, or return garbage.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { GLTF_LIMITS, fitToGame, flattenSkinned, flattenStatic, parseGlb, parseGltf } from '../src/assets/gltf/index.ts';
import type { FlatPart } from '../src/assets/gltf/index.ts';
import { FLOAT, GltfBuilder, UNSIGNED_BYTE, UNSIGNED_SHORT } from './helpers/glb-writer.ts';

const PNG_SIGNATURE = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];

/** Vertex v at (v, 0, v % 2), so that the mesh has an extent. */
function linePositions(count: number): number[] {
  return Array.from({ length: count }, (_, v) => [v, 0, v % 2]).flat();
}

/** A mesh of `vertices` vertices (no index list) placed by `nodes` nodes, each skinned when `skinned`. */
function reusedMesh(vertices: number, nodes: number, skinned: boolean): GltfBuilder {
  const b = new GltfBuilder();
  const attributes: Record<string, number> = {
    POSITION: b.addAccessor({ type: 'VEC3', componentType: FLOAT, values: linePositions(vertices) }),
  };
  if (skinned) {
    attributes.JOINTS_0 = b.addAccessor({ type: 'VEC4', componentType: UNSIGNED_BYTE, values: new Array<number>(vertices * 4).fill(0) });
    attributes.WEIGHTS_0 = b.addAccessor({
      type: 'VEC4',
      componentType: UNSIGNED_BYTE,
      normalized: true,
      values: Array.from({ length: vertices * 4 }, (_, i) => (i % 4 === 0 ? 255 : 0)),
    });
    b.add('nodes', { name: 'Joint' });
    b.add('skins', { joints: [0] });
  }
  b.add('meshes', { name: 'Shared', primitives: [{ attributes }] });
  for (let i = 0; i < nodes; i++) b.add('nodes', skinned ? { mesh: 0, skin: 0 } : { mesh: 0 });
  return b;
}

test('a skinned mesh that many nodes share is checked once, not once per node', () => {
  // 5,000 nodes x 39,999 vertices: scanning the joints once per node took seconds (minutes at the full limits).
  const glb = reusedMesh(39_999, 5_000, true).toGlb();
  const start = performance.now();
  const asset = parseGlb(glb);
  const elapsed = performance.now() - start;
  assert.equal(asset.nodes.length, 5_001);
  assert.ok(elapsed < 1_000, `parseGlb took ${Math.round(elapsed)} ms`);
});

test('images that share one buffer view are bounded as a whole', () => {
  const b = new GltfBuilder();
  const bytes = new Uint8Array(1024 * 1024);
  bytes.set(PNG_SIGNATURE);
  const view = b.addBufferView(bytes);
  const images = GLTF_LIMITS.maxFileBytes / bytes.length + 1;
  for (let i = 0; i < images; i++) b.add('images', { bufferView: view, mimeType: 'image/png' });
  assert.throws(() => parseGlb(b.toGlb()), {
    message: new RegExp(`images\\[${images - 1}\\] brings the image bytes to ${images * bytes.length}, more than the limit of ${GLTF_LIMITS.maxFileBytes}`),
  });
});

test('a mesh placed by many nodes counts once per node against the vertex and triangle limits', () => {
  // 3,000 vertices x 1,000 nodes = 3,000,000 placed vertices: the file passes the reader, the copies do not.
  const statics = parseGlb(reusedMesh(3_000, 1_000, false).toGlb());
  assert.throws(() => flattenStatic(statics, []), {
    message: `the meshes placed by the nodes have 3000000 vertices, more than the limit of ${GLTF_LIMITS.maxVertices}`,
  });
  const skinned = parseGlb(reusedMesh(3_000, 1_000, true).toGlb());
  assert.throws(() => flattenSkinned(skinned), {
    message: `the meshes placed by the nodes have 3000000 vertices, more than the limit of ${GLTF_LIMITS.maxVertices}`,
  });

  // 3 vertices and 3,000 triangles, placed 1,000 times.
  const b = new GltfBuilder();
  const position = b.addAccessor({ type: 'VEC3', componentType: FLOAT, values: [0, 0, 0, 1, 0, 0, 0, 0, 1] });
  const indices = b.addAccessor({ type: 'SCALAR', componentType: UNSIGNED_SHORT, values: Array.from({ length: 9_000 }, (_, i) => i % 3) });
  b.add('meshes', { primitives: [{ attributes: { POSITION: position }, indices }] });
  for (let i = 0; i < 1_000; i++) b.add('nodes', { mesh: 0 });
  assert.throws(() => flattenStatic(parseGlb(b.toGlb()), []), {
    message: `the meshes placed by the nodes have 3000000 triangles, more than the limit of ${GLTF_LIMITS.maxTriangles}`,
  });

  // Just under the limit the copies are made: 3,003 vertices x 666 nodes = 1,999,998.
  const underLimit = flattenStatic(parseGlb(reusedMesh(3_003, 666, false).toGlb()), []);
  assert.equal(underLimit[0].primitives[0].positions.length, 1_999_998 * 3);
});

test('float vertex colours outside 0 to 1 are clamped, with a warning', () => {
  const b = new GltfBuilder();
  const position = b.addAccessor({ type: 'VEC3', componentType: FLOAT, values: [0, 0, 0, 1, 0, 0, 0, 1, 0] });
  const color = b.addAccessor({ type: 'VEC4', componentType: FLOAT, values: [-0.5, 2, 1e30, -3, 0.25, 0.5, 0.75, 1, 0, 0, 0, 0] });
  b.add('meshes', { primitives: [{ attributes: { POSITION: position, COLOR_0: color } }] });
  b.add('nodes', { mesh: 0 });
  b.add('scenes', { nodes: [0] });
  const asset = parseGlb(b.toGlb());
  assert.deepEqual([...(asset.meshes[0].primitives[0].colors as Float32Array)], [0, 1, 1, 0, 0.25, 0.5, 0.75, 1, 0, 0, 0, 0]);
  assert.deepEqual(asset.warnings, ['vertex colours (COLOR_0) outside 0 to 1 clamped']);
});

test('file URIs with leading or trailing white space are errors, before resolve is called', () => {
  for (const uri of [' //evil.com/a.png', '%20http://evil/a.png', ' a.png', 'a.png ', 'a.png%C2%A0']) {
    const resolved: string[] = [];
    assert.throws(
      () =>
        parseGltf({ asset: { version: '2.0' }, images: [{ uri }] }, (name) => {
          resolved.push(name);
          return new Uint8Array(PNG_SIGNATURE);
        }),
      { message: /^glTF: images\[0\]\.uri starts or ends with white space: / },
      JSON.stringify(uri),
    );
    assert.deepEqual(resolved, [], JSON.stringify(uri));
  }
  // White space inside a name is a plain file name.
  const b = new GltfBuilder();
  b.add('images', { uri: 'my%20texture.png' });
  const asset = parseGltf(b.json, (name) => {
    assert.equal(name, 'my texture.png');
    return new Uint8Array(PNG_SIGNATURE);
  });
  assert.equal(asset.images.length, 1);
});

test('arrays with holes (a document built in code) are errors', () => {
  const cases: [Record<string, unknown>, RegExp][] = [
    [{ nodes: [{ matrix: new Array(16) }] }, /^glTF: nodes\[0\]\.matrix has no value at index 0$/],
    [{ nodes: [{ translation: [1, , 3] }] }, /^glTF: nodes\[0\]\.translation has no value at index 1$/],
    [{ meshes: [,], nodes: [{ mesh: 0 }] }, /^glTF: meshes has no value at index 0$/],
    [{ nodes: [{ children: [, 1] }, {}] }, /^glTF: nodes\[0\]\.children has no value at index 0$/],
    [{ scenes: [,], nodes: [{}] }, /^glTF: scenes has no value at index 0$/],
    [{ extensionsUsed: [, 'x'] }, /^glTF: extensionsUsed has no value at index 0$/],
    [{ nodes: new Array(1e9) }, /^glTF: nodes has no value at index 0$/],
  ];
  for (const [doc, message] of cases) {
    assert.throws(() => parseGltf({ asset: { version: '2.0' }, ...doc }, () => new Uint8Array()), { message });
  }
});

test('node transforms that overflow the positions are errors that name the node', () => {
  const big = new GltfBuilder();
  const position = big.addAccessor({ type: 'VEC3', componentType: FLOAT, values: [1e10, 0, 0, 0, 0, 1, 0, 1, 0] });
  big.add('meshes', { primitives: [{ attributes: { POSITION: position } }] });
  big.add('nodes', { name: 'Big', mesh: 0, scale: [1e30, 1e30, 1e30] });
  assert.throws(() => flattenStatic(parseGlb(big.toGlb()), []), {
    message: "node 'Big' (index 0): vertex 0 is not finite after its transforms (the numbers overflow)",
  });

  // 1e300 * 1e10 overflows even in 64-bit floats: the turret's origin is infinite.
  const far = new GltfBuilder();
  const triangle = far.addAccessor({ type: 'VEC3', componentType: FLOAT, values: [0, 0, 0, 1, 0, 0, 0, 0, 1] });
  far.add('meshes', { primitives: [{ attributes: { POSITION: triangle } }] });
  far.add('nodes', { name: 'Hull', scale: [1e300, 1, 1], children: [1] });
  far.add('nodes', { name: 'Turret', mesh: 0, translation: [1e10, 0, 0] });
  assert.throws(() => flattenStatic(parseGlb(far.toGlb()), ['Turret']), {
    message: "separated node 'Turret' has an origin that is not finite (its transforms overflow)",
  });

  // The joint scales vertex 1, at (1, 0, 1), past the largest 32-bit float.
  const skinned = reusedMesh(3, 1, true);
  (skinned.json.nodes as Record<string, unknown>[])[0].scale = [1e39, 1e39, 1e39];
  assert.throws(() => flattenSkinned(parseGlb(skinned.toGlb())), {
    message: "skinned node '' (index 1): vertex 1 is not finite after its transforms (the numbers overflow)",
  });
});

test('fitToGame refuses parts whose bounds are not finite, whatever the yaw', () => {
  const part: FlatPart = {
    name: 'body',
    pivot: [0, 0, 0],
    primitives: [
      {
        material: -1,
        positions: Float32Array.from([Infinity, 0, 0, 0, 0, 1, 0, 1, 0]),
        normals: new Float32Array(9),
        uvs: null,
        colors: null,
        indices: Uint32Array.from([0, 1, 2]),
      },
    ],
  };
  for (const yawDegrees of [0, 30]) {
    assert.throws(() => fitToGame([part], { length: 1, yawDegrees }), {
      message: 'model bounds are not finite numbers (a vertex or pivot is infinite, NaN or too large)',
    });
  }
});
