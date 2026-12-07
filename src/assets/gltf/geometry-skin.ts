// Skinned geometry: the rest pose (flattenSkinned) and an animation baked to vertex frames (bakeClip).
// Skinning follows glTF: vertex = sum over 4 joints of weight * world(joint) * inverseBind(joint) * position.
// The skinned mesh's own node transform is not applied (glTF says a skinned mesh ignores it).
import type { GltfAsset, GltfPrimitive, GltfSkin } from './types.ts';
import type { BakedClip, FlatPrimitive } from './geometry.ts';
import { multiplyMat4, normalMatrix } from './math-mat4.ts';
import { allNodesOrder, nodeAt, restTrs, sceneOrder, writeRestTrs, writeWorldMatrices } from './geometry-nodes.ts';
import { animationAt, applyAnimation, checkAnimation } from './geometry-animation.ts';
import {
  allocateMerged,
  checkFinitePositions,
  checkPlacedTotals,
  computedNormals,
  groupByMaterial,
  meshSummaries,
  skinnedMeshJoints,
  type MeshSummary,
} from './geometry-mesh.ts';

/** Upper bound of frames * vertices in one baked clip, so that a hostile duration cannot exhaust memory. */
const MAX_BAKED_VERTICES = 10_000_000;

type SkinnedItem = { node: number; skin: number; primitive: GltfPrimitive; normals: Float32Array };
type SkinGroup = { material: number; items: SkinnedItem[] };

/** Everything that skinning needs, checked once, plus scratch space so that the per-vertex loop allocates nothing. */
type Skinner = {
  asset: GltfAsset;
  order: Int32Array;
  groups: SkinGroup[];
  vertexCount: number;
  trs: Float64Array;
  local: Float64Array;
  world: Float64Array;
  /** world(joint) * inverseBind(joint), 16 per joint, per skin index (only skins in use). */
  joints: Map<number, Float64Array>;
  blend: Float64Array;
  normalTransform: Float64Array;
};

export function flattenSkinned(asset: GltfAsset): FlatPrimitive[] {
  const skinner = createSkinner(asset);
  updateJoints(skinner);
  return skinner.groups.map((group) => {
    const merged = allocateMerged(group.material, group.items.map((item) => item.primitive));
    let vertexBase = 0;
    let indexBase = 0;
    for (const item of group.items) {
      skinItem(skinner, item, merged.positions, merged.normals, vertexBase);
      const source = item.primitive.indices;
      for (let i = 0; i < source.length; i++) merged.indices[indexBase + i] = source[i] + vertexBase;
      vertexBase += item.primitive.positions.length / 3;
      indexBase += source.length;
    }
    return merged;
  });
}

export function bakeClip(asset: GltfAsset, options: { animation: number; fps: number }): BakedClip {
  const { fps } = options;
  if (!Number.isFinite(fps) || fps <= 0) {
    throw new Error(`fps ${fps} must be a positive finite number`);
  }
  const animation = animationAt(asset, options.animation);
  checkAnimation(asset, animation);
  if (!Number.isFinite(animation.duration) || animation.duration < 0) {
    throw new Error(`animation '${animation.name}' has an invalid duration ${animation.duration}`);
  }
  const skinner = createSkinner(asset);
  const frames = Math.max(1, Math.floor(animation.duration * fps) + 1);
  const { vertexCount } = skinner;
  if (frames * vertexCount > MAX_BAKED_VERTICES) {
    throw new Error(
      `baking '${animation.name}' needs ${frames} frames of ${vertexCount} vertices, more than the limit of ${MAX_BAKED_VERTICES}`,
    );
  }
  const positions = new Float32Array(frames * vertexCount * 3);
  const normals = new Float32Array(frames * vertexCount * 3);
  for (let frame = 0; frame < frames; frame++) {
    writeRestTrs(asset, skinner.trs);
    applyAnimation(animation, frame / fps, skinner.trs);
    updateJoints(skinner);
    let vertexBase = frame * vertexCount;
    for (const group of skinner.groups) {
      for (const item of group.items) {
        skinItem(skinner, item, positions, normals, vertexBase);
        vertexBase += item.primitive.positions.length / 3;
      }
    }
  }
  return { name: animation.name, fps, frames, vertexCount, positions, normals };
}

function createSkinner(asset: GltfAsset): Skinner {
  const summaryOf = meshSummaries(asset);
  const placed: { node: number; summary: MeshSummary }[] = [];
  const joints = new Map<number, Float64Array>();
  for (const node of sceneOrder(asset)) {
    const gltfNode = asset.nodes[node];
    if (gltfNode.mesh === -1 || gltfNode.skin === -1) continue;
    const summary = summaryOf(gltfNode.mesh);
    const largestJoint = skinnedMeshJoints(gltfNode, summary);
    // skinAt checks a skin's joints, once per skin.
    if (!joints.has(gltfNode.skin)) {
      joints.set(gltfNode.skin, new Float64Array(skinAt(asset, gltfNode.skin).joints.length * 16));
    }
    const skin = asset.skins[gltfNode.skin];
    if (largestJoint >= skin.joints.length) {
      throw new Error(
        `mesh '${summary.mesh.name}': joint index ${largestJoint} is out of range (skin '${skin.name}' has ${skin.joints.length} joints)`,
      );
    }
    placed.push({ node, summary });
  }
  checkPlacedTotals(placed.map(({ summary }) => summary));
  const items: SkinnedItem[] = [];
  let vertexCount = 0;
  for (const { node, summary } of placed) {
    vertexCount += summary.vertices;
    for (const primitive of summary.mesh.primitives) {
      items.push({ node, skin: asset.nodes[node].skin, primitive, normals: primitive.normals ?? computedNormals(primitive) });
    }
  }
  const trs = restTrs(asset);
  return {
    asset,
    order: allNodesOrder(asset),
    groups: groupByMaterial(items),
    vertexCount,
    trs,
    local: new Float64Array(asset.nodes.length * 16),
    world: new Float64Array(asset.nodes.length * 16),
    joints,
    blend: new Float64Array(16),
    normalTransform: new Float64Array(9),
  };
}

/** The skin at `index`, after checking that it has one inverse bind matrix per joint and that every joint is a node. */
export function skinAt(asset: GltfAsset, index: number): GltfSkin {
  const skin = Number.isInteger(index) ? asset.skins[index] : undefined;
  if (skin === undefined) {
    throw new Error(`skin index ${index} is out of range (${asset.skins.length} skins)`);
  }
  if (skin.inverseBindMatrices.length !== skin.joints.length * 16) {
    throw new Error(`skin '${skin.name}' has ${skin.joints.length} joints but ${skin.inverseBindMatrices.length / 16} inverse bind matrices`);
  }
  for (const joint of skin.joints) nodeAt(asset, joint);
  return skin;
}

/** Recomputes world matrices from skinner.trs and the joint matrices of every skin in use. */
function updateJoints(skinner: Skinner): void {
  const { asset, world } = skinner;
  writeWorldMatrices(asset, skinner.order, skinner.trs, skinner.local, world);
  for (const [skinIndex, out] of skinner.joints) {
    const skin = asset.skins[skinIndex];
    for (let j = 0; j < skin.joints.length; j++) {
      multiplyMat4(out, j * 16, world, skin.joints[j] * 16, skin.inverseBindMatrices, j * 16);
    }
  }
}

/** Skins one primitive with the current joint matrices into out arrays, starting at vertex `vertexBase`. */
function skinItem(skinner: Skinner, item: SkinnedItem, outPositions: Float32Array, outNormals: Float32Array, vertexBase: number): void {
  const { blend: b, normalTransform: n } = skinner;
  const jointMatrices = skinner.joints.get(item.skin) as Float64Array;
  const { positions } = item.primitive;
  const jointIndices = item.primitive.joints as Uint16Array;
  const weights = item.primitive.weights as Float32Array;
  const sourceNormals = item.normals;
  const vertexCount = positions.length / 3;
  for (let v = 0; v < vertexCount; v++) {
    b.fill(0);
    for (let k = 0; k < 4; k++) {
      const weight = weights[v * 4 + k];
      if (weight === 0) continue;
      const j = jointIndices[v * 4 + k] * 16;
      // Only the upper 3x4 is used: the bottom row of an affine matrix stays (0, 0, 0, 1).
      for (let c = 0; c < 16; c += 4) {
        b[c] += weight * jointMatrices[j + c];
        b[c + 1] += weight * jointMatrices[j + c + 1];
        b[c + 2] += weight * jointMatrices[j + c + 2];
      }
    }
    const i = v * 3;
    const o = (vertexBase + v) * 3;
    const x = positions[i];
    const y = positions[i + 1];
    const z = positions[i + 2];
    outPositions[o] = b[0] * x + b[4] * y + b[8] * z + b[12];
    outPositions[o + 1] = b[1] * x + b[5] * y + b[9] * z + b[13];
    outPositions[o + 2] = b[2] * x + b[6] * y + b[10] * z + b[14];
    normalMatrix(n, b, 0);
    const nx = sourceNormals[i];
    const ny = sourceNormals[i + 1];
    const nz = sourceNormals[i + 2];
    const tx = n[0] * nx + n[3] * ny + n[6] * nz;
    const ty = n[1] * nx + n[4] * ny + n[7] * nz;
    const tz = n[2] * nx + n[5] * ny + n[8] * nz;
    // A zero normal (a vertex collapsed by a zero scale) stays zero; see normalizeNormals.
    const length = Math.hypot(tx, ty, tz);
    const scale = length > 0 ? 1 / length : 0;
    outNormals[o] = tx * scale;
    outNormals[o + 1] = ty * scale;
    outNormals[o + 2] = tz * scale;
  }
  const node = skinner.asset.nodes[item.node];
  checkFinitePositions(outPositions, vertexBase, vertexBase + vertexCount, `skinned node '${node.name}' (index ${item.node})`);
}
