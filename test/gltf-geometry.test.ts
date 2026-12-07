import { test } from 'node:test';
import assert from 'node:assert/strict';
import type { GltfAnimation, GltfAsset, GltfMaterial, GltfNode, GltfPrimitive, Quat, Vec3 } from '../src/assets/gltf/types.ts';
import {
  bakeClip,
  fitToGame,
  flattenSkinned,
  flattenStatic,
  nodeWorldMatrices,
  type FlatPart,
} from '../src/assets/gltf/geometry.ts';

// ---------------------------------------------------------------- builders

const S = Math.SQRT1_2;
const IDENTITY: Quat = [0, 0, 0, 1];
const Y90: Quat = [0, S, 0, S]; // 90 degrees about +Y: x -> -z, z -> x
const Z90: Quat = [0, 0, S, S]; // 90 degrees about +Z: x -> y, y -> -x

type NodeSpec = Partial<GltfNode> & { name: string };

function node(spec: NodeSpec): GltfNode {
  return {
    parent: -1,
    children: [],
    translation: [0, 0, 0],
    rotation: IDENTITY,
    scale: [1, 1, 1],
    mesh: -1,
    skin: -1,
    ...spec,
  };
}

function primitive(positions: number[], indices: number[], extra: Partial<GltfPrimitive> = {}): GltfPrimitive {
  return {
    material: -1,
    positions: new Float32Array(positions),
    normals: null,
    uvs: null,
    colors: null,
    joints: null,
    weights: null,
    indices: new Uint32Array(indices),
    ...extra,
  };
}

function material(name: string): GltfMaterial {
  return {
    name,
    baseColor: [1, 1, 1, 1],
    baseColorImage: -1,
    metallic: 0,
    roughness: 1,
    normalImage: -1,
    emissive: [0, 0, 0],
    emissiveImage: -1,
    alphaMode: 'OPAQUE',
    alphaCutoff: 0.5,
    doubleSided: false,
  };
}

/** An asset whose node children lists are derived from the parent links; roots are the parentless nodes. */
function asset(nodes: GltfNode[], meshes: GltfPrimitive[][], extra: Partial<GltfAsset> = {}): GltfAsset {
  nodes.forEach((n, i) => {
    if (n.parent !== -1) nodes[n.parent].children.push(i);
  });
  return {
    roots: nodes.flatMap((n, i) => (n.parent === -1 ? [i] : [])),
    nodes,
    meshes: meshes.map((primitives, i) => ({ name: `mesh${i}`, primitives })),
    materials: [material('A'), material('B')],
    images: [],
    skins: [],
    animations: [],
    warnings: [],
    ...extra,
  };
}

/**
 * An axis-aligned box from `min` to `max`, 8 corners, 12 triangles wound counter-clockwise seen from outside
 * (glTF's front faces).
 */
function box(min: Vec3, max: Vec3): { positions: number[]; indices: number[] } {
  const positions: number[] = [];
  for (let i = 0; i < 8; i++) {
    positions.push(i & 1 ? max[0] : min[0], i & 2 ? max[1] : min[1], i & 4 ? max[2] : min[2]);
  }
  // Corner index bits: 1 = +x, 2 = +y, 4 = +z.
  const quads = [
    [0, 4, 6, 2], // -x
    [1, 3, 7, 5], // +x
    [0, 1, 5, 4], // -y
    [2, 6, 7, 3], // +y
    [0, 2, 3, 1], // -z
    [4, 5, 7, 6], // +z
  ];
  const indices = quads.flatMap(([a, b, c, d]) => [a, b, c, a, c, d]);
  return { positions, indices };
}

function near(actual: ArrayLike<number>, expected: readonly number[], message: string, tolerance = 1e-5): void {
  assert.equal(actual.length, expected.length, `${message}: length`);
  for (let i = 0; i < expected.length; i++) {
    assert.ok(
      Math.abs(actual[i] - expected[i]) <= tolerance,
      `${message}: [${i}] is ${actual[i]}, expected ${expected[i]}\n  actual:   ${Array.from(actual).map((v) => v.toFixed(5)).join(', ')}`,
    );
  }
}

function vertex(values: Float32Array, v: number): number[] {
  return Array.from(values.subarray(v * 3, v * 3 + 3));
}

function cross(a: number[], b: number[]): number[] {
  return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
}

function sub(a: number[], b: number[]): number[] {
  return [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
}

function dot(a: number[], b: number[]): number {
  return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

// ---------------------------------------------------------------- node matrices

// Parent: translation (10, 0, 0), scale 2. Child: translation (1, 0, 0), rotation 90 degrees about +Y.
// Child world = T(10,0,0) S(2) T(1,0,0) R_y(90): columns R x = (0,0,-1)*2, R y = (0,1,0)*2, R z = (1,0,0)*2,
// translation (10,0,0) + 2 * (1,0,0) = (12,0,0).
function parentChildAsset(): GltfAsset {
  const triangle = primitive([1, 0, 0, 0, 1, 0, 0, 0, 1], [0, 1, 2]);
  return asset(
    [
      node({ name: 'Parent', translation: [10, 0, 0], scale: [2, 2, 2] }),
      node({ name: 'Child', parent: 0, translation: [1, 0, 0], rotation: Y90, mesh: 0 }),
    ],
    [[triangle]],
  );
}

test('nodeWorldMatrices: a rotated child under a translated and scaled parent', () => {
  const world = nodeWorldMatrices(parentChildAsset());
  near(world.subarray(0, 16), [2, 0, 0, 0, 0, 2, 0, 0, 0, 0, 2, 0, 10, 0, 0, 1], 'parent');
  near(world.subarray(16, 32), [0, 0, -2, 0, 0, 2, 0, 0, 2, 0, 0, 0, 12, 0, 0, 1], 'child');
});

test('flattenStatic: vertices of a nested node go through parent world times local', () => {
  const [body] = flattenStatic(parentChildAsset(), []);
  assert.equal(body.name, 'body');
  assert.deepEqual(body.pivot, [0, 0, 0]);
  assert.equal(body.primitives.length, 1);
  // (1,0,0) -> R (0,0,-1) -> +(1,0,0) -> *2 -> +(10,0,0) = (12,0,-2); (0,1,0) -> (12,2,0); (0,0,1) -> (14,0,0).
  near(body.primitives[0].positions, [12, 0, -2, 12, 2, 0, 14, 0, 0], 'positions');
});

// ---------------------------------------------------------------- animation sampling

function animatedAsset(animation: GltfAnimation): GltfAsset {
  return asset([node({ name: 'Animated' })], [], { animations: [animation] });
}

function translationAt(a: GltfAsset, time: number): number[] {
  return Array.from(nodeWorldMatrices(a, { animation: 0, time }).subarray(12, 15));
}

test('nodeWorldMatrices with a pose: LINEAR, STEP, before the first key and after the last', () => {
  const channel = (interpolation: 'LINEAR' | 'STEP'): GltfAnimation => ({
    name: interpolation,
    duration: 3,
    channels: [
      { node: 0, path: 'translation', interpolation, times: new Float32Array([1, 3]), values: new Float32Array([0, 0, 0, 4, 2, 0]) },
    ],
  });
  const linear = animatedAsset(channel('LINEAR'));
  near(translationAt(linear, 0), [0, 0, 0], 'before the first key');
  near(translationAt(linear, 1.5), [1, 0.5, 0], 'linear at a quarter');
  near(translationAt(linear, 2), [2, 1, 0], 'linear halfway');
  near(translationAt(linear, 7), [4, 2, 0], 'after the last key');
  const step = animatedAsset(channel('STEP'));
  near(translationAt(step, 2.9), [0, 0, 0], 'step holds the earlier key');
  near(translationAt(step, 3), [4, 2, 0], 'step at the last key');
});

test('nodeWorldMatrices with a pose: rotation slerps along the short way', () => {
  // The second key is -q(90 degrees about Y): the same rotation; the short way passes 45 degrees, not 225.
  const rotation = animatedAsset({
    name: 'turn',
    duration: 1,
    channels: [
      { node: 0, path: 'rotation', interpolation: 'LINEAR', times: new Float32Array([0, 1]), values: new Float32Array([0, 0, 0, 1, 0, -S, 0, -S]) },
    ],
  });
  const world = nodeWorldMatrices(rotation, { animation: 0, time: 0.5 });
  // 45 degrees about +Y: the x column is (cos 45, 0, -sin 45).
  near(world.subarray(0, 3), [S, 0, -S], 'x axis at 45 degrees');
  const quarter = nodeWorldMatrices(rotation, { animation: 0, time: 0.25 });
  const c = Math.cos(Math.PI / 8);
  const s = Math.sin(Math.PI / 8);
  near(quarter.subarray(0, 3), [c, 0, -s], 'x axis at 22.5 degrees (spherical, not linear)');
});

test('nodeWorldMatrices rejects a bad animation index and a node cycle', () => {
  assert.throws(() => nodeWorldMatrices(parentChildAsset(), { animation: 0, time: 0 }), /animation index 0 is out of range/);
  const cyclic = asset([node({ name: 'A', parent: 1 }), node({ name: 'B', parent: 0 })], []);
  assert.throws(() => nodeWorldMatrices(cyclic), /cycle in the node tree/);
});

// ---------------------------------------------------------------- flattenStatic: parts and materials

// Hull node at (2, 0, 0) with a box. Child 'Turret' at (0, 1, 0.5), turned 90 degrees about +Y, with a triangle;
// grandchild 'Barrel' at (0, 0, 1) in turret space with a triangle in material 1.
function tankAsset(): GltfAsset {
  const hull = box([-1, 0, -1], [1, 1, 1]);
  return asset(
    [
      node({ name: 'Hull', translation: [2, 0, 0], mesh: 0 }),
      node({ name: 'Turret', parent: 0, translation: [0, 1, 0.5], rotation: Y90, mesh: 1 }),
      node({ name: 'Barrel', parent: 1, translation: [0, 0, 1], mesh: 2 }),
    ],
    [
      [primitive(hull.positions, hull.indices, { material: 0 })],
      [primitive([1, 0, 0, 0, 1, 0, 0, 0, 0], [0, 1, 2], { material: 0 })],
      [primitive([0, 0, 0, 0, 0, 1, 0, 1, 0], [0, 1, 2], { material: 1 })],
    ],
  );
}

test('flattenStatic: a separated turret has its pivot and vertices relative to it, in model axes', () => {
  const parts = flattenStatic(tankAsset(), ['Turret']);
  assert.deepEqual(parts.map((p) => p.name), ['body', 'Turret']);
  const [body, turret] = parts;
  near(body.pivot, [0, 0, 0], 'body pivot');
  assert.equal(body.primitives.length, 1);
  assert.equal(body.primitives[0].positions.length, 8 * 3, 'only the hull is in the body');
  near(vertex(body.primitives[0].positions, 0), [1, 0, -1], 'hull corner moved by the hull translation');

  near(turret.pivot, [2, 1, 0.5], 'turret pivot = its world origin');
  assert.deepEqual(turret.primitives.map((p) => p.material), [0, 1], 'one primitive per material, ascending');
  // Turret triangle: R_y(90) maps (1,0,0) -> (0,0,-1), (0,1,0) -> (0,1,0), (0,0,0) -> (0,0,0).
  near(turret.primitives[0].positions, [0, 0, -1, 0, 1, 0, 0, 0, 0], 'turret vertices');
  // Barrel origin in model space = pivot + R (0,0,1) = pivot + (1,0,0); its (0,0,1) -> (2,0,0), (0,1,0) -> (1,1,0).
  near(turret.primitives[1].positions, [1, 0, 0, 2, 0, 0, 1, 1, 0], 'barrel vertices (grandchild)');
});

test('flattenStatic: merges by material in ascending order with -1 first, keeping node order', () => {
  const tri = (x: number, materialIndex: number) => primitive([x, 0, 0, x + 1, 0, 0, x, 1, 0], [0, 1, 2], { material: materialIndex });
  const a = asset(
    [node({ name: 'First', mesh: 0 }), node({ name: 'Second', mesh: 1 })],
    [
      [tri(0, 1), tri(10, 0)],
      [tri(20, -1), tri(30, 1)],
    ],
  );
  const [body] = flattenStatic(a, []);
  assert.deepEqual(body.primitives.map((p) => p.material), [-1, 0, 1]);
  const merged = body.primitives[2];
  near(merged.positions, [0, 0, 0, 1, 0, 0, 0, 1, 0, 30, 0, 0, 31, 0, 0, 30, 1, 0], 'material 1: node order kept');
  assert.deepEqual(Array.from(merged.indices), [0, 1, 2, 3, 4, 5], 'indices offset by the merged vertex base');
});

test('flattenStatic: merging fills missing colours with white and missing uvs with zero', () => {
  const withExtras = primitive([0, 0, 0, 1, 0, 0, 0, 1, 0], [0, 1, 2], {
    uvs: new Float32Array([0.1, 0.2, 0.3, 0.4, 0.5, 0.6]),
    colors: new Float32Array([0.5, 0.5, 0.5, 1, 0.5, 0.5, 0.5, 1, 0.5, 0.5, 0.5, 1]),
  });
  const plain = primitive([0, 0, 0, 1, 0, 0, 0, 1, 0], [0, 1, 2]);
  const [body] = flattenStatic(asset([node({ name: 'N', mesh: 0 })], [[withExtras, plain]]), []);
  const merged = body.primitives[0];
  near(merged.uvs as Float32Array, [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0, 0, 0, 0, 0, 0], 'uvs');
  near((merged.colors as Float32Array).subarray(12), new Array(12).fill(1), 'colours of the plain primitive');
});

test('flattenStatic: skips skinned primitives', () => {
  const skinnedAsset = skinAsset();
  const [body] = flattenStatic(skinnedAsset, []);
  assert.equal(body.primitives.length, 0);
});

test('flattenStatic: errors for separated names', () => {
  assert.throws(() => flattenStatic(tankAsset(), ['Gun']), /'Gun' matches 0 nodes/);
  assert.throws(() => flattenStatic(tankAsset(), ['Turret', 'Turret']), /listed twice/);
  assert.throws(() => flattenStatic(tankAsset(), ['body']), /'body' cannot be separated/);
  assert.throws(() => flattenStatic(tankAsset(), ['Turret', 'Barrel']), /'Barrel' is inside separated node 'Turret'/);
  const twins = asset([node({ name: 'Twin' }), node({ name: 'Twin' })], []);
  assert.throws(() => flattenStatic(twins, ['Twin']), /'Twin' matches 2 nodes/);
});

test('flattenStatic: rejects an index past the vertices', () => {
  const bad = asset([node({ name: 'N', mesh: 0 })], [[primitive([0, 0, 0, 1, 0, 0, 0, 1, 0], [0, 1, 3])]]);
  assert.throws(() => flattenStatic(bad, []), /index 3 points past the 3 vertices/);
});

// ---------------------------------------------------------------- normals

test('computed normals: a flat quad facing up', () => {
  // Counter-clockwise seen from +Y: (0,0,0) -> (0,0,1) -> (1,0,1) -> (1,0,0).
  const quad = primitive([0, 0, 0, 0, 0, 1, 1, 0, 1, 1, 0, 0], [0, 1, 2, 0, 2, 3]);
  const [body] = flattenStatic(asset([node({ name: 'Quad', mesh: 0 })], [[quad]]), []);
  near(body.primitives[0].normals, [0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0], 'normals');
});

test('computed normals: area-weighted where a large and a small triangle meet', () => {
  // Triangle A (area 1, normal +Y): p0, p1, p2. Triangle B (area 0.5, normal -Z): p0, p3, p1.
  // Shared vertices p0, p1: normalize(2 * (0,1,0) + 1 * (0,0,-1)) = (0, 2, -1) / sqrt(5).
  const bent = primitive([0, 0, 0, 1, 0, 0, 0, 0, -2, 0, 1, 0], [0, 1, 2, 0, 3, 1]);
  const [body] = flattenStatic(asset([node({ name: 'Bent', mesh: 0 })], [[bent]]), []);
  const r = 1 / Math.sqrt(5);
  near(body.primitives[0].normals, [0, 2 * r, -r, 0, 2 * r, -r, 0, 1, 0, 0, 0, -1], 'normals');
});

test('flattenStatic: a mirroring scale keeps triangles front-facing and normals outward', () => {
  // A triangle facing +Z, under scale (-1, 1, 1): still facing +Z after the mirror.
  const given = primitive([0, 0, 0, 1, 0, 0, 0, 1, 0], [0, 1, 2], { normals: new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1]) });
  const computed = primitive([0, 0, 0, 1, 0, 0, 0, 1, 0], [0, 1, 2], { material: 0 });
  const [body] = flattenStatic(asset([node({ name: 'Mirror', scale: [-1, 1, 1], mesh: 0 })], [[given, computed]]), []);
  for (const p of body.primitives) {
    assert.deepEqual(Array.from(p.indices), [0, 2, 1], 'two corners swapped');
    const [a, b, c] = [0, 1, 2].map((i) => vertex(p.positions, p.indices[i]));
    near(cross(sub(b, a), sub(c, a)), [0, 0, 1], 'counter-clockwise front still faces +Z');
    near(p.normals, [0, 0, 1, 0, 0, 1, 0, 0, 1], `normals of material ${p.material}`);
  }
});

test('flattenStatic: given normals use the inverse transpose under a non-uniform scale', () => {
  // A slope with normal (1, 1, 0)/sqrt2 under scale (2, 1, 1): the surface flattens, the normal is (1, 2, 0)/sqrt5.
  const n = Math.SQRT1_2;
  const slope = primitive([0, 0, 0, 1, -1, 0, 0, 0, 1], [0, 1, 2], { normals: new Float32Array([n, n, 0, n, n, 0, n, n, 0]) });
  const [body] = flattenStatic(asset([node({ name: 'Wide', scale: [2, 1, 1], mesh: 0 })], [[slope]]), []);
  const r = 1 / Math.sqrt(5);
  near(vertex(body.primitives[0].normals, 0), [r, 2 * r, 0], 'normal');
});

// ---------------------------------------------------------------- fitToGame

// An asymmetric box in glTF axes: left side +X from 0 to 1, height y 1 to 2, front +Z from -1 to 3 (length 4).
// Plus a separated part with pivot (0.5, 2, 1) and one vertex 0.5 above it.
function asymmetricParts(): FlatPart[] {
  const shape = box([0, 1, -1], [1, 2, 3]);
  const a = asset(
    [node({ name: 'Box', mesh: 0 }), node({ name: 'Top', parent: 0, translation: [0.5, 2, 1], mesh: 1 })],
    [[primitive(shape.positions, shape.indices)], [primitive([0, 0.5, 0, 0, 0.5, 0.1, 0.1, 0.5, 0], [0, 1, 2])]],
  );
  return flattenStatic(a, ['Top']);
}

/** Checks every triangle of the fitted box: Babylon winding (formula cross points inward) and outward normals. */
function assertBoxFacesOutward(part: FlatPart): void {
  const p = part.primitives[0];
  const centre = [0, 0, 0];
  for (let v = 0; v < 8; v++) {
    const corner = vertex(p.positions, v);
    for (let i = 0; i < 3; i++) centre[i] += corner[i] / 8;
  }
  for (let t = 0; t < p.indices.length; t += 3) {
    const [a, b, c] = [0, 1, 2].map((k) => vertex(p.positions, p.indices[t + k]));
    const outward = sub([(a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3, (a[2] + b[2] + c[2]) / 3], centre);
    assert.ok(dot(cross(sub(b, a), sub(c, a)), outward) < 0, `triangle ${t / 3} is wound for a left-handed front face`);
    for (let k = 0; k < 3; k++) {
      assert.ok(dot(vertex(p.normals, p.indices[t + k]), sub(vertex(p.positions, p.indices[t + k]), centre)) > 0, 'normal points out');
    }
  }
}

function cornerNear(positions: Float32Array, expected: number[]): boolean {
  for (let v = 0; v < positions.length / 3; v++) {
    const c = vertex(positions, v);
    if (Math.hypot(c[0] - expected[0], c[1] - expected[1], c[2] - expected[2]) < 1e-5) return true;
  }
  return false;
}

test('fitToGame: front +Z becomes +X, left +X becomes +Z, up stays +Y; size, ground and centre', () => {
  const [body, top] = fitToGame(asymmetricParts(), { length: 2, yawDegrees: 0 });
  // Game axes before scale: x = gltf z in [-1, 3], y in [1, 2], z = gltf x in [0, 1]. Longer side 4 -> scale 0.5.
  // Scaled: x [-0.5, 1.5], y [0.5, 1], z [0, 0.5]. Ground and centre offset: (-0.5, -0.5, -0.25).
  const p = body.primitives[0].positions;
  // glTF corner (1, 2, 3): left, top, front -> game (3, 2, 1) * 0.5 + offset = (1, 0.5, 0.25).
  assert.ok(cornerNear(p, [1, 0.5, 0.25]), 'left-top-front corner at +X front, +Y top, +Z left');
  // glTF corner (0, 1, -1): right, bottom, back -> (-1, 0, -0.25).
  assert.ok(cornerNear(p, [-1, 0, -0.25]), 'right-bottom-back corner');
  let minY = Infinity;
  for (let i = 1; i < p.length; i += 3) minY = Math.min(minY, p[i]);
  assert.ok(Math.abs(minY) < 1e-6, 'lowest point on y = 0');
  assertBoxFacesOutward(body);
  // Pivot glTF (0.5, 2, 1) -> game (1, 2, 0.5) * 0.5 + offset = (0, 0.5, 0); its vertex (0, 0.5, 0) -> (0, 0.25, 0).
  near(top.pivot, [0, 0.5, 0], 'pivot moves with the model');
  near(vertex(top.primitives[0].positions, 0), [0, 0.25, 0], 'part vertices scaled, not offset');
  // glTF (0, 0.5, 0.1): front -> game +X.
  near(vertex(top.primitives[0].positions, 1), [0.05, 0.25, 0], 'part front along +X');
});

test('fitToGame: a 90 degree yaw turns the front from +X to +Z', () => {
  const [body, top] = fitToGame(asymmetricParts(), { length: 2, yawDegrees: 90 });
  // Before scale: (x, z) -> (-z, x): x in [-1, 0], z in [-1, 3]. Scaled: x [-0.5, 0], z [-0.5, 1.5].
  // Offset (0.25, -0.5, -0.5). glTF corner (1, 2, 3) -> pre-yaw (3, 2, 1) -> (-1, 2, 3) * 0.5 + offset.
  assert.ok(cornerNear(body.primitives[0].positions, [-0.25, 0.5, 1]), 'front corner now at +Z, left side at -X');
  assertBoxFacesOutward(body);
  // Pivot pre-yaw (1, 2, 0.5) -> (-0.5, 2, 1) * 0.5 + offset = (0, 0.5, 0).
  near(top.pivot, [0, 0.5, 0], 'pivot');
  near(vertex(top.primitives[0].positions, 1), [0, 0.25, 0.05], 'part front along +Z');
});

test('fitToGame: the size counts every part at its rest position', () => {
  // Body 1 long; a part whose pivot is 3 ahead of the body origin with a vertex 1 further: model length 5.
  const body: FlatPart = {
    name: 'body',
    pivot: [0, 0, 0],
    primitives: [{ material: -1, positions: new Float32Array([0, 0, 0, 0, 0, 1, 0.5, 0, 0]), normals: new Float32Array(9), uvs: null, colors: null, indices: new Uint32Array([0, 1, 2]) }],
  };
  const gun: FlatPart = {
    name: 'Gun',
    pivot: [0, 0, 3],
    primitives: [{ material: -1, positions: new Float32Array([0, 0, 0, 0, 0, 1, 0, 1, 0]), normals: new Float32Array(9), uvs: null, colors: null, indices: new Uint32Array([0, 1, 2]) }],
  };
  const [fittedBody, fittedGun] = fitToGame([body, gun], { length: 10, yawDegrees: 0 });
  // Game x = gltf z in [0, 4] -> scale 2.5, centre x 2 -> offset -5. Gun pivot x = 3 * 2.5 - 5 = 2.5.
  near(fittedGun.pivot, [2.5, 0, -0.625], 'gun pivot');
  near(fittedBody.pivot, [0, 0, 0], 'body pivot stays at the origin');
  near(vertex(fittedBody.primitives[0].positions, 0), [-5, 0, -0.625], 'body vertex takes the offset');
  near(vertex(fittedGun.primitives[0].positions, 1), [2.5, 0, 0], 'gun tip relative to its pivot');
});

test('fitToGame: rejects a bad length and an empty model', () => {
  assert.throws(() => fitToGame(asymmetricParts(), { length: 0, yawDegrees: 0 }), /length 0 must be a positive/);
  assert.throws(() => fitToGame([{ name: 'body', pivot: [0, 0, 0], primitives: [] }], { length: 1, yawDegrees: 0 }), /no vertices/);
  const shifted = asymmetricParts();
  shifted[0].pivot = [1, 0, 0];
  assert.throws(() => fitToGame(shifted, { length: 1, yawDegrees: 0 }), /'body' part must have its pivot at \(0, 0, 0\)/);
});

// ---------------------------------------------------------------- skins

// Joint 0 at the origin; joint 1 its child at (0, 1, 0), turning 0 -> 90 degrees about +Z over one second.
// Inverse binds: identity and T(0, -1, 0). The skinned mesh node is at (100, 0, 0), which glTF says to ignore.
// Vertices: v0 (0,0,0) on joint 0; v1 (0,1,0) and v2 (0,2,0) on joint 1; v3 (1,2,0) half on each. Normals +X.
function skinAsset(): GltfAsset {
  const inverseBind = new Float32Array(32);
  inverseBind.set([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], 0);
  inverseBind.set([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, -1, 0, 1], 16);
  const skinned = primitive([0, 0, 0, 0, 1, 0, 0, 2, 0, 1, 2, 0], [0, 1, 3, 1, 2, 3], {
    normals: new Float32Array([1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0]),
    joints: new Uint16Array([0, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0]),
    weights: new Float32Array([1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0.5, 0.5, 0, 0]),
  });
  return asset(
    [
      node({ name: 'Root' }),
      node({ name: 'Upper', parent: 0, translation: [0, 1, 0] }),
      node({ name: 'Body', translation: [100, 0, 0], mesh: 0, skin: 0 }),
    ],
    [[skinned]],
    {
      skins: [{ name: 'skin', joints: [0, 1], inverseBindMatrices: inverseBind }],
      animations: [
        {
          name: 'bend',
          duration: 1,
          channels: [
            { node: 1, path: 'rotation', interpolation: 'LINEAR', times: new Float32Array([0, 1]), values: new Float32Array([0, 0, 0, 1, ...Z90]) },
          ],
        },
      ],
    },
  );
}

test('flattenSkinned: the rest pose, ignoring the skinned node transform', () => {
  const [merged] = flattenSkinned(skinAsset());
  near(merged.positions, [0, 0, 0, 0, 1, 0, 0, 2, 0, 1, 2, 0], 'positions');
  near(merged.normals, [1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0], 'normals');
  assert.deepEqual(Array.from(merged.indices), [0, 1, 3, 1, 2, 3]);
});

test('bakeClip: two joints, the second turning 90 degrees in one second, at 2 frames per second', () => {
  const clip = bakeClip(skinAsset(), { animation: 0, fps: 2 });
  assert.equal(clip.name, 'bend');
  assert.equal(clip.frames, 3, 'floor(1 * 2) + 1');
  assert.equal(clip.vertexCount, 4);
  // Joint 1 skin matrix at angle a: p -> R_z(a) (p - (0,1,0)) + (0,1,0).
  // v2 (0,2,0) -> (-sin a, 1 + cos a, 0). v3 blends half of (1,2,0) and half of R(1,1,0) + (0,1,0).
  const h = Math.SQRT1_2;
  const frames = [
    [0, 0, 0, 0, 1, 0, 0, 2, 0, 1, 2, 0], // 0 degrees
    [0, 0, 0, 0, 1, 0, -h, 1 + h, 0, 0.5, 1.5 + h, 0], // 45 degrees: R(1,1,0) = (0, sqrt2, 0)
    [0, 0, 0, 0, 1, 0, -1, 1, 0, 0, 2, 0], // 90 degrees: R(1,1,0) = (-1, 1, 0)
  ];
  frames.forEach((expected, f) => near(clip.positions.subarray(f * 12, f * 12 + 12), expected, `positions of frame ${f}`));
  // Normals: v0 stays +X; v1 and v2 turn with joint 1 by a; v3 by a / 2 (the blend of I and R(a) is a scaled R(a/2)).
  const c = Math.cos(Math.PI / 8);
  const s = Math.sin(Math.PI / 8);
  const normals = [
    [1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0],
    [1, 0, 0, h, h, 0, h, h, 0, c, s, 0],
    [1, 0, 0, 0, 1, 0, 0, 1, 0, h, h, 0],
  ];
  normals.forEach((expected, f) => near(clip.normals.subarray(f * 12, f * 12 + 12), expected, `normals of frame ${f}`));
});

test('bakeClip: vertex order follows flattenSkinned across materials', () => {
  const a = skinAsset();
  const first = a.meshes[0].primitives[0];
  // A second skinned primitive in the default material (-1) comes first; the original moves to material 0.
  a.meshes[0].primitives = [{ ...first, material: 0 }, { ...first, positions: new Float32Array([5, 0, 0, 5, 1, 0, 5, 2, 0, 6, 2, 0]) }];
  const flat = flattenSkinned(a);
  assert.deepEqual(flat.map((p) => p.material), [-1, 0]);
  const clip = bakeClip(a, { animation: 0, fps: 1 });
  assert.equal(clip.frames, 2);
  assert.equal(clip.vertexCount, 8);
  near(clip.positions.subarray(0, 12), Array.from(flat[0].positions), 'frame 0, first primitive');
  near(clip.positions.subarray(12, 24), Array.from(flat[1].positions), 'frame 0, second primitive');
});

test('bakeClip: errors', () => {
  assert.throws(() => bakeClip(skinAsset(), { animation: 0, fps: 0 }), /fps 0 must be a positive/);
  assert.throws(() => bakeClip(skinAsset(), { animation: 3, fps: 10 }), /animation index 3 is out of range/);
  const badJoint = skinAsset();
  (badJoint.meshes[0].primitives[0].joints as Uint16Array)[0] = 2;
  assert.throws(() => bakeClip(badJoint, { animation: 0, fps: 10 }), /joint index 2 is out of range/);
  const long = skinAsset();
  long.animations[0].duration = 1e9;
  assert.throws(() => bakeClip(long, { animation: 0, fps: 30 }), /more than the limit/);
});
