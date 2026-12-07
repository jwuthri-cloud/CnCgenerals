// The prepared skin of an animated model (docs/spike/asset-spec.md, section 12.5): the skinned geometry in its bind
// pose with its joints and weights, and for every frame of every clip the joint matrices that take the bind pose to
// fitted model space. Plain data only, no engine imports, so that tests run it.
import { bakeClip, flattenSkinned, jointMatrices } from '../../assets/gltf/index.ts';
import type { BakedClip, FlatPrimitive, GltfAsset, GltfPrimitive } from '../../assets/gltf/index.ts';
import { modelScale, type ManifestModel } from './manifest.ts';
import { checkSkinnedModel } from './flatten.ts';

export type ClipName = 'idle' | 'walk' | 'fire';

export type PreparedClip = {
  readonly name: ClipName;
  /** First frame of the clip in PreparedSkin.matrices. */
  readonly start: number;
  /** Frames, both ends included. */
  readonly frames: number;
};

export type PreparedSkin = {
  /** Joints of the skin: the bones of the render skeleton. */
  readonly joints: number;
  /** Frames per second: SKIN_FPS. */
  readonly fps: number;
  /** The clips that the manifest names, in the order idle, walk, fire. */
  readonly clips: readonly PreparedClip[];
  /** Frames of all clips together. */
  readonly frames: number;
  /**
   * frames x (joints + 1) x 16 numbers. For each frame: per joint the column-major matrix that takes a vertex of
   * the bind pose (ModelGroup.positions) to the fitted model space at that frame, then one identity matrix. This
   * is the layout of Babylon.js's baked vertex animation data (one more matrix than bones).
   */
  readonly matrices: Float32Array;
};

/** A merged primitive in the bind pose, in the file's axes, with 4 joint numbers and 4 weights per vertex. */
type SkinnedPrimitive = FlatPrimitive & { joints: Float32Array; weights: Float32Array };

/** Frames per second of every prepared clip. */
export const SKIN_FPS = 30;
/** Most joints of an animated model's skin. */
export const MAX_SKIN_JOINTS = 128;
/** Most frames of one prepared clip. */
export const MAX_CLIP_FRAMES = 600;

const CLIP_NAMES: readonly ClipName[] = ['idle', 'walk', 'fire'];
const MATRIX_FLOATS = 16;
const INFLUENCES = 4;
/** bakeClip samples the whole clip; the reference pose needs only time 0, which every frame rate samples first. */
const POSE_FPS = 1;

/** The fit of section 4 as one transform: axis map and yaw, times `scale`, plus `offset`. */
type Fit = { cos: number; sin: number; scale: number; offset: readonly [number, number, number] };

/** A skinned primitive of the file, checked: its bind-pose attributes. */
type BindSource = { material: number; positions: Float32Array; normals: Float32Array; joints: Uint16Array; weights: Float32Array };

/** A clip that the manifest names, found in the file. */
type ClipSource = { name: ClipName; animation: number; duration: number; frames: number };

/** An animated model: infantry, a file with a skin, and at least one clip named by the manifest. */
export function isAnimated(asset: GltfAsset, entry: ManifestModel): boolean {
  return entry.kind === 'infantry' && asset.skins.length > 0 && CLIP_NAMES.some((name) => entry.animations[name] !== null);
}

/**
 * The bind-pose geometry, the skin and the size of the fitted reference pose (frame 0 of the first clip) of an
 * animated model. Throws, naming the model, on a limit or a clip that the file lacks.
 */
export function prepareSkin(
  asset: GltfAsset,
  entry: ManifestModel,
  warnings: string[],
): { primitives: SkinnedPrimitive[]; skin: PreparedSkin; size: { length: number; height: number; width: number } } {
  checkSkinnedModel(asset, entry, warnings);
  const skinnedNodes = sceneOrder(asset).filter((node) => asset.nodes[node].mesh >= 0 && asset.nodes[node].skin >= 0);
  const skin = skinInUse(asset, entry, skinnedNodes);
  const jointCount = asset.skins[skin].joints.length;
  if (jointCount > MAX_SKIN_JOINTS) {
    throw new Error(`${entry.id}: the skin has ${jointCount} joints, more than the limit of ${MAX_SKIN_JOINTS}`);
  }
  const clips = clipSources(asset, entry);
  const primitives = bindPose(asset, entry, skinnedNodes);
  const { fit, size } = fitReference(bakeClip(asset, { animation: clips[0].animation, fps: POSE_FPS }), primitives, entry);
  return { primitives, skin: bakeMatrices(asset, skin, jointCount, clips, fit), size };
}

/** The one skin that the skinned mesh nodes use. */
function skinInUse(asset: GltfAsset, entry: ManifestModel, skinnedNodes: readonly number[]): number {
  const skins = [...new Set(skinnedNodes.map((node) => asset.nodes[node].skin))];
  if (skins.length === 0) throw new Error(`${entry.id}: the file has a skin, but no mesh node of the scene uses it`);
  if (skins.length > 1) throw new Error(`${entry.id}: the skinned meshes use ${skins.length} skins; an animated model may use one`);
  return skins[0];
}

/** The clips that the manifest names, in the order idle, walk, fire, with their frame counts. */
function clipSources(asset: GltfAsset, entry: ManifestModel): ClipSource[] {
  const sources: ClipSource[] = [];
  for (const name of CLIP_NAMES) {
    const clipName = entry.animations[name];
    if (clipName === null) continue;
    const animation = asset.animations.findIndex((clip) => clip.name === clipName);
    if (animation < 0) {
      const names = asset.animations.map((clip) => `"${clip.name}"`).join(', ') || 'none';
      throw new Error(`${entry.id}: the ${name} clip "${clipName}" is not in the file (clips: ${names})`);
    }
    const { duration } = asset.animations[animation];
    const frames = Math.round(duration * SKIN_FPS) + 1;
    if (frames > MAX_CLIP_FRAMES) {
      throw new Error(`${entry.id}: the ${name} clip "${clipName}" has ${frames} frames at ${SKIN_FPS} per second, more than the limit of ${MAX_CLIP_FRAMES}`);
    }
    sources.push({ name, animation, duration, frames });
  }
  return sources;
}

/**
 * The skinned primitives merged by material in flattenSkinned's vertex order (which bakeClip uses too): the file's
 * own positions and normals (computed ones when the file has none), joints and weights. Texture coordinates, colours
 * and indices are flattenSkinned's, which also checks the skinned meshes.
 */
function bindPose(asset: GltfAsset, entry: ManifestModel, skinnedNodes: readonly number[]): SkinnedPrimitive[] {
  const sources: BindSource[] = skinnedNodes.flatMap((node) => {
    const mesh = asset.meshes[asset.nodes[node].mesh];
    return mesh.primitives.map((primitive, index) => {
      const { joints, weights } = primitive;
      if (joints === null || weights === null) {
        throw new Error(`${entry.id}: mesh "${mesh.name}" primitive ${index} is skinned but has no joints or weights`);
      }
      const normals = primitive.normals ?? areaWeightedNormals(primitive);
      return { material: primitive.material, positions: primitive.positions, normals, joints, weights };
    });
  });
  return flattenSkinned(asset).map((flat) => {
    // flattenSkinned keeps the scene order within a material.
    const members = sources.filter((source) => source.material === flat.material);
    const vertexCount = flat.positions.length / 3;
    const memberVertices = members.reduce((sum, member) => sum + member.positions.length / 3, 0);
    if (memberVertices !== vertexCount) {
      throw new Error(`${entry.id}: material ${flat.material} has ${memberVertices} bind-pose vertices, the skinned geometry ${vertexCount}`);
    }
    const positions = new Float32Array(vertexCount * 3);
    const normals = new Float32Array(vertexCount * 3);
    const joints = new Float32Array(vertexCount * INFLUENCES);
    const weights = new Float32Array(vertexCount * INFLUENCES);
    let base = 0;
    for (const member of members) {
      positions.set(member.positions, base * 3);
      normals.set(member.normals, base * 3);
      joints.set(member.joints, base * INFLUENCES);
      weights.set(member.weights, base * INFLUENCES);
      base += member.positions.length / 3;
    }
    return { ...flat, positions, normals, joints, weights };
  });
}

/** Nodes of the default scene, parents before children, depth first in child order: the order flattenSkinned walks. */
function sceneOrder(asset: GltfAsset): number[] {
  const order: number[] = [];
  const visited = new Uint8Array(asset.nodes.length);
  const stack = [...asset.roots].reverse();
  while (stack.length > 0) {
    const index = stack.pop() as number;
    const node = asset.nodes[index];
    // The reader refuses both; a hand-made asset could have them, and a cycle would never end the walk.
    if (node === undefined || visited[index] === 1) throw new Error(`node ${index} is out of range or reached twice in the scene`);
    visited[index] = 1;
    order.push(index);
    for (let c = node.children.length - 1; c >= 0; c--) stack.push(node.children[c]);
  }
  return order;
}

/** Unit normals from the triangles, each weighted by its area, as the reader's geometry computes them. */
function areaWeightedNormals(primitive: GltfPrimitive): Float32Array {
  const { positions, indices } = primitive;
  const normals = new Float32Array(positions.length);
  for (let i = 0; i < indices.length; i += 3) {
    const [a, b, c] = [indices[i] * 3, indices[i + 1] * 3, indices[i + 2] * 3];
    const e1 = [positions[b] - positions[a], positions[b + 1] - positions[a + 1], positions[b + 2] - positions[a + 2]];
    const e2 = [positions[c] - positions[a], positions[c + 1] - positions[a + 1], positions[c + 2] - positions[a + 2]];
    const face = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]];
    for (const corner of [a, b, c]) for (let axis = 0; axis < 3; axis++) normals[corner + axis] += face[axis];
  }
  for (let v = 0; v < normals.length; v += 3) {
    const length = Math.hypot(normals[v], normals[v + 1], normals[v + 2]);
    // A vertex that no triangle with area uses keeps a zero normal, as in the reader's geometry.
    if (length > 0) for (let axis = 0; axis < 3; axis++) normals[v + axis] /= length;
  }
  return normals;
}

/**
 * The fit of the reference pose (frame 0 of `clip`, the first clip, in the bind pose's vertex order): the axis map
 * and yaw of section 4, the scale of the manifest, its lowest point on y = 0 and its horizontal centre on the origin.
 * Also its size after the fit.
 */
function fitReference(
  clip: BakedClip,
  primitives: readonly SkinnedPrimitive[],
  entry: ManifestModel,
): { fit: Fit; size: { length: number; height: number; width: number } } {
  const vertexCount = primitives.reduce((sum, primitive) => sum + primitive.positions.length / 3, 0);
  if (clip.vertexCount !== vertexCount) {
    throw new Error(`${entry.id}: the reference pose has ${clip.vertexCount} vertices, the bind pose ${vertexCount}`);
  }
  const reference = clip.positions;
  const yaw = (entry.yawDegrees * Math.PI) / 180;
  const cos = Math.cos(yaw);
  const sin = Math.sin(yaw);
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < vertexCount * 3; i += 3) {
    const x = reference[i];
    const z = reference[i + 2];
    const game = [z * cos - x * sin, reference[i + 1], z * sin + x * cos];
    for (let axis = 0; axis < 3; axis++) {
      min[axis] = Math.min(min[axis], game[axis]);
      max[axis] = Math.max(max[axis], game[axis]);
    }
  }
  const extent = [max[0] - min[0], max[1] - min[1], max[2] - min[2]];
  const rule = modelScale(entry);
  const measured = rule.by === 'height' ? extent[1] : Math.max(extent[0], extent[2]);
  if (!(measured > 0) || !Number.isFinite(measured)) {
    throw new Error(`${entry.id}: the reference pose has no ${rule.by === 'height' ? 'height' : 'horizontal extent'}, so it cannot be scaled to ${rule.tiles} tiles`);
  }
  const scale = rule.tiles / measured;
  const offset = [(-scale * (min[0] + max[0])) / 2, -scale * min[1], (-scale * (min[2] + max[2])) / 2] as const;
  return {
    fit: { cos, sin, scale, offset },
    size: { length: scale * extent[0], height: scale * extent[1], width: scale * extent[2] },
  };
}

/** For every frame of every clip: F x jointMatrix for each joint, then the identity. */
function bakeMatrices(asset: GltfAsset, skin: number, joints: number, sources: readonly ClipSource[], fit: Fit): PreparedSkin {
  const frames = sources.reduce((sum, source) => sum + source.frames, 0);
  const frameFloats = (joints + 1) * MATRIX_FLOATS;
  const matrices = new Float32Array(frames * frameFloats);
  const clips: PreparedClip[] = [];
  let start = 0;
  for (const source of sources) {
    clips.push({ name: source.name, start, frames: source.frames });
    for (let f = 0; f < source.frames; f++) {
      const time = Math.min(f / SKIN_FPS, source.duration);
      const posed = jointMatrices(asset, skin, { animation: source.animation, time });
      const frameStart = (start + f) * frameFloats;
      for (let j = 0; j < joints; j++) writeFitted(matrices, frameStart + j * MATRIX_FLOATS, posed, j * MATRIX_FLOATS, fit);
      writeIdentity(matrices, frameStart + joints * MATRIX_FLOATS);
    }
    start += source.frames;
  }
  return { joints, fps: SKIN_FPS, clips, frames, matrices };
}

/**
 * out = F x m, column-major. F is affine, so each column of m is fitted: a direction column (w = 0) is turned and
 * scaled, the translation column (w = 1) is also moved by the offset.
 */
function writeFitted(out: Float32Array, o: number, m: Float64Array, mo: number, fit: Fit): void {
  const { cos, sin, scale, offset } = fit;
  for (let c = 0; c < 4; c++) {
    const x = m[mo + c * 4];
    const y = m[mo + c * 4 + 1];
    const z = m[mo + c * 4 + 2];
    const w = m[mo + c * 4 + 3];
    out[o + c * 4] = (z * cos - x * sin) * scale + offset[0] * w;
    out[o + c * 4 + 1] = y * scale + offset[1] * w;
    out[o + c * 4 + 2] = (z * sin + x * cos) * scale + offset[2] * w;
    out[o + c * 4 + 3] = w;
  }
}

function writeIdentity(out: Float32Array, o: number): void {
  for (let i = 0; i < MATRIX_FLOATS; i++) out[o + i] = i % 5 === 0 ? 1 : 0;
}
