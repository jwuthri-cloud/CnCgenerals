// Geometry API of the glTF reader (contract: docs/spike/asset-spec.md, section 4, and section 12.5 for the joint
// matrices): node and joint matrices, flattening to parts, the fit to the game's axes and size, and skinned animation
// baked to vertex frames.
// Plain arithmetic on typed arrays: no engine, DOM or Node imports.
import type { GltfAsset } from './types.ts';
import { allNodesOrder, restTrs, writeWorldMatrices } from './geometry-nodes.ts';
import { animationAt, applyAnimation, checkAnimation } from './geometry-animation.ts';
import { multiplyMat4 } from './math-mat4.ts';
import { skinAt } from './geometry-skin.ts';

export { flattenStatic } from './geometry-static.ts';
export { fitToGame } from './geometry-fit.ts';
export { bakeClip, flattenSkinned } from './geometry-skin.ts';

export type FlatPrimitive = {
  /** Index into asset.materials, or -1. */
  material: number;
  /** 3 per vertex. */
  positions: Float32Array;
  /** 3 per vertex, unit length; computed from the triangles (area-weighted) when the file has none. */
  normals: Float32Array;
  /** 2 per vertex, or null when no merged source primitive has uvs. */
  uvs: Float32Array | null;
  /** 4 per vertex, or null when no merged source primitive has colours. */
  colors: Float32Array | null;
  indices: Uint32Array;
};

export type FlatPart = {
  /** 'body', or the name of the separated node. */
  name: string;
  /** Origin of the part in model space; (0, 0, 0) for the body. Vertices are relative to it, in model axes. */
  pivot: [number, number, number];
  /** One per material, in ascending material order (-1 first). */
  primitives: FlatPrimitive[];
};

export type BakedClip = {
  name: string;
  fps: number;
  frames: number;
  vertexCount: number;
  /** frames * vertexCount * 3 */
  positions: Float32Array;
  /** frames * vertexCount * 3 */
  normals: Float32Array;
};

/** The animation with index `animation`, sampled at `time` seconds. */
type Pose = { animation: number; time: number };

/**
 * World matrix of every node (16 numbers per node, column-major) for the rest pose, or for a pose sampled from an
 * animation at `time` seconds.
 */
export function nodeWorldMatrices(asset: GltfAsset, pose?: Pose): Float32Array {
  return Float32Array.from(worldMatrices(asset, pose));
}

/**
 * Joint matrices of skin `skin` for a pose sampled from an animation at `time` seconds: per joint of the skin, in its
 * order, world(joint) x inverseBind(joint) (16 numbers, column-major). This matrix takes a vertex of the bind pose to
 * model space. The skinned mesh's own node transform is not in it (glTF says a skinned mesh ignores it).
 */
export function jointMatrices(asset: GltfAsset, skin: number, pose: Pose): Float64Array {
  const { joints, inverseBindMatrices } = skinAt(asset, skin);
  const world = worldMatrices(asset, pose);
  const out = new Float64Array(joints.length * 16);
  joints.forEach((joint, j) => multiplyMat4(out, j * 16, world, joint * 16, inverseBindMatrices, j * 16));
  return out;
}

/** World matrix of every node in float64, for the rest pose or for `pose`. */
function worldMatrices(asset: GltfAsset, pose: Pose | undefined): Float64Array {
  const trs = restTrs(asset);
  if (pose !== undefined) {
    const animation = animationAt(asset, pose.animation);
    checkAnimation(asset, animation);
    applyAnimation(animation, pose.time, trs);
  }
  const world = new Float64Array(asset.nodes.length * 16);
  writeWorldMatrices(asset, allNodesOrder(asset), trs, new Float64Array(world.length), world);
  return world;
}
