// CPU skinning with a prepared skin (docs/spike/asset-spec.md, section 12.5), and the fit of section 4 written out
// as the contract states it, for the tests that compare PreparedSkin.matrices with the reader's own bakeClip.
import { bakeClip, type GltfAsset } from '../../src/assets/gltf/index.ts';
import { modelScale, type ManifestModel } from '../../src/render/assets/manifest.ts';
import type { PreparedModel, PreparedSkin } from '../../src/render/assets/prepare.ts';

const MATRIX_FLOATS = 16;
const INFLUENCES = 4;

/** The skin of a prepared model, or a test failure that says the model is not animated. */
export function skinOf(prepared: PreparedModel): PreparedSkin {
  if (prepared.skin === null) throw new Error(`${prepared.id}: the prepared model has no skin`);
  return prepared.skin;
}

/**
 * Every vertex of every group, in group order, at frame `frame` of PreparedSkin.matrices: the sum over its four
 * joints of weight x matrix x bind-pose position. In float64, as the reference for the shader's arithmetic.
 */
export function skinnedPositions(prepared: PreparedModel, frame: number): Float64Array {
  const skin = skinOf(prepared);
  const frameStart = frame * (skin.joints + 1) * MATRIX_FLOATS;
  const vertexCount = prepared.groups.reduce((sum, group) => sum + group.positions.length / 3, 0);
  const out = new Float64Array(vertexCount * 3);
  const matrix = skin.matrices;
  let o = 0;
  for (const group of prepared.groups) {
    const { positions, joints, weights } = group;
    if (joints === null || weights === null) throw new Error(`${prepared.id}: a group of an animated model has no joints or weights`);
    for (let v = 0; v < positions.length / 3; v++, o += 3) {
      const [x, y, z] = [positions[v * 3], positions[v * 3 + 1], positions[v * 3 + 2]];
      for (let k = 0; k < INFLUENCES; k++) {
        const weight = weights[v * INFLUENCES + k];
        const m = frameStart + joints[v * INFLUENCES + k] * MATRIX_FLOATS;
        for (let row = 0; row < 3; row++) {
          out[o + row] += weight * (matrix[m + row] * x + matrix[m + 4 + row] * y + matrix[m + 8 + row] * z + matrix[m + 12 + row]);
        }
      }
    }
  }
  return out;
}

/** game (x, y, z) = (Z cos - X sin, Y, Z sin + X cos) x scale + offset, for a point (X, Y, Z) in glTF axes. */
export type ContractFit = { scale: number; cos: number; sin: number; offset: [number, number, number] };

export function fitPoint(fit: ContractFit, x: number, y: number, z: number): [number, number, number] {
  return [
    (z * fit.cos - x * fit.sin) * fit.scale + fit.offset[0],
    y * fit.scale + fit.offset[1],
    (z * fit.sin + x * fit.cos) * fit.scale + fit.offset[2],
  ];
}

/**
 * The fit of a reference pose (3 numbers per vertex, glTF axes): the scale of the manifest entry, the lowest point
 * on y = 0 and the horizontal centre on the origin.
 */
export function fitOfReference(reference: ArrayLike<number>, entry: ManifestModel): ContractFit {
  const yaw = (entry.yawDegrees * Math.PI) / 180;
  const unscaled: ContractFit = { scale: 1, cos: Math.cos(yaw), sin: Math.sin(yaw), offset: [0, 0, 0] };
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < reference.length; i += 3) {
    const game = fitPoint(unscaled, reference[i], reference[i + 1], reference[i + 2]);
    for (let axis = 0; axis < 3; axis++) {
      min[axis] = Math.min(min[axis], game[axis]);
      max[axis] = Math.max(max[axis], game[axis]);
    }
  }
  const rule = modelScale(entry);
  const measured = rule.by === 'height' ? max[1] - min[1] : Math.max(max[0] - min[0], max[2] - min[2]);
  const scale = rule.tiles / measured;
  return { ...unscaled, scale, offset: [(-scale * (min[0] + max[0])) / 2, -scale * min[1], (-scale * (min[2] + max[2])) / 2] };
}

/**
 * The largest difference, in tiles, between the CPU skin of every prepared frame and bakeClip's positions at the same
 * clip and frame mapped through the fit, over every frame that both have. The model must have one group, so that
 * the group order is bakeClip's vertex order.
 */
export function largestSkinningDifference(asset: GltfAsset, prepared: PreparedModel, entry: ManifestModel): number {
  const skin = skinOf(prepared);
  if (prepared.groups.length !== 1) throw new Error(`${prepared.id}: ${prepared.groups.length} groups; the comparison needs one`);
  const animationOf = (name: 'idle' | 'walk' | 'fire'): number => asset.animations.findIndex((clip) => clip.name === entry.animations[name]);
  const first = bakeClip(asset, { animation: animationOf(skin.clips[0].name), fps: skin.fps });
  const fit = fitOfReference(first.positions.subarray(0, first.vertexCount * 3), entry);
  let largest = 0;
  for (const clip of skin.clips) {
    const baked = bakeClip(asset, { animation: animationOf(clip.name), fps: skin.fps });
    for (let frame = 0; frame < Math.min(clip.frames, baked.frames); frame++) {
      const cpu = skinnedPositions(prepared, clip.start + frame);
      if (cpu.length !== baked.vertexCount * 3) throw new Error(`${prepared.id}: ${cpu.length / 3} vertices, bakeClip ${baked.vertexCount}`);
      for (let v = 0; v < baked.vertexCount; v++) {
        const b = (frame * baked.vertexCount + v) * 3;
        const expected = fitPoint(fit, baked.positions[b], baked.positions[b + 1], baked.positions[b + 2]);
        for (let axis = 0; axis < 3; axis++) largest = Math.max(largest, Math.abs(cpu[v * 3 + axis] - expected[axis]));
      }
    }
  }
  return largest;
}
