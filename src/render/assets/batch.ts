// Thin-instance meshes that draw up to `capacity` copies of a model (docs/spike/asset-spec.md, sections 10.4 and 12.6):
// one mesh per geometry group, one draw call per group for all copies. The asset sheet and the match both draw models
// through a batch, so the sheet shows what the match shows.
//
// A skinned model's meshes play its clips as Babylon.js's baked vertex animation, as infantry.ts does for the built-in
// soldier: each copy carries its clip settings in the instanced settings attribute; the model's
// BakedVertexAnimationManager holds the joint matrices of every frame (its texture) and the time. StandardMaterial and
// the shadow generator both read the manager, so shadows follow the animation. Both read the joints and weights only
// for a mesh with a skeleton, so each mesh gets the model's static skeleton, which has one bone per joint.
import type { BakedVertexAnimationManager } from '@babylonjs/core/BakedVertexAnimation/bakedVertexAnimationManager.js';
import type { Skeleton } from '@babylonjs/core/Bones/skeleton.js';
import type { VertexData } from '@babylonjs/core/Meshes/mesh.vertexData.js';
import type { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import type { RenderContext } from '../types.ts';
import {
  COLOR_KIND,
  COLOR_STRIDE,
  MATRIX_STRIDE,
  createInstanceBuffer,
  createInstancedMesh,
  disposeInstancedMesh,
  showInstances,
  type InstanceBuffer,
  type InstancedMesh,
  type MapBounds,
} from '../units/instancing.ts';
import { CLIP_SETTINGS_KIND, CLIP_SETTINGS_STRIDE } from '../units/baked-clips.ts';
import type { TeamMode } from './prepare.ts';
import { TEAM_TINT_KIND } from './team-tint-plugin.ts';

/** Joints and weights per vertex of a skinned model (ModelGroup.joints and weights hold four of each). */
const BONE_INFLUENCERS = 4;

export type ModelBatch = {
  readonly capacity: number;
  /** World matrix of each part of each copy: 16 floats per copy, Babylon's row-major layout. Index = PreparedModel.parts index. The caller writes them and sets `changed`. */
  readonly partMatrices: readonly InstanceBuffer[];
  /** RGBA per copy: its army colour. The caller writes it (writeTeamColor works) and sets `changed`. */
  readonly colors: InstanceBuffer;
  /** Per copy: first frame, last frame, frame offset, frames per second (Babylon.js's instanced baked-animation settings). null for a model without a skin. The caller writes it (writeClipSettings works) and sets `changed`. */
  readonly clipSettings: InstanceBuffer | null;
  /** Draws the first `count` copies and uploads what changed since the last call. */
  show(count: number): void;
  dispose(): void;
};

/** One mesh of every batch of a model: the geometry and material of a group, shared by all batches. */
type BatchMeshSource = {
  /** Index into the model's parts. */
  readonly part: number;
  readonly team: TeamMode;
  /** For a skinned model also with matricesIndices and matricesWeights. */
  readonly geometry: VertexData;
  readonly material: StandardMaterial;
  /** Alpha-blended: reads its vertex alpha and casts no shadow. */
  readonly blended: boolean;
};

/** The engine side of a skinned model's animation, shared by every batch of the model. */
export type BatchSkin = {
  /** One bone per joint, identity matrices: it only makes the meshes read their joints and weights. */
  readonly skeleton: Skeleton;
  /** The joint matrices of every frame (its texture) and the animation time. */
  readonly manager: BakedVertexAnimationManager;
};

/** What every batch of one model draws. */
export type BatchSource = {
  readonly modelId: string;
  readonly partNames: readonly string[];
  readonly meshes: readonly BatchMeshSource[];
  /** null for a model without a skin. */
  readonly skin: BatchSkin | null;
};

/**
 * Creates the meshes of one batch. Each mesh reads the matrix buffer of its part; a 'paint' mesh reads `colors` as
 * Babylon's instance colour (kind "color", which multiplies), a 'tint' mesh reads the same array as TEAM_TINT_KIND
 * (TeamTintPlugin), a 'none' mesh reads no colour. Each mesh of a skinned model also reads `clipSettings`. `onDispose`
 * runs once, when the batch is disposed.
 */
export function createModelBatch(
  ctx: RenderContext,
  name: string,
  capacity: number,
  bounds: MapBounds,
  source: BatchSource,
  onDispose: (batch: ModelBatch) => void,
): ModelBatch {
  if (!Number.isInteger(capacity) || capacity < 1) throw new Error(`${name}: capacity ${capacity} must be a positive integer`);
  const { skin } = source;
  const partMatrices = source.partNames.map(() => createInstanceBuffer('matrix', capacity, MATRIX_STRIDE));
  const colors = createInstanceBuffer(COLOR_KIND, capacity, COLOR_STRIDE);
  // The same numbers under the tint plugin's kind: the caller writes one array, and show() uploads it under both.
  const tintColors: InstanceBuffer = { kind: TEAM_TINT_KIND, data: colors.data, stride: COLOR_STRIDE, changed: false };
  const clipSettings = skin === null ? null : createInstanceBuffer(CLIP_SETTINGS_KIND, capacity, CLIP_SETTINGS_STRIDE);
  const meshes: InstancedMesh[] = source.meshes.map((mesh, index) => {
    const buffers = [partMatrices[mesh.part]];
    if (clipSettings !== null) buffers.push(clipSettings);
    if (mesh.team === 'paint') buffers.push(colors);
    else if (mesh.team === 'tint') buffers.push(tintColors);
    const meshName = `${name}/${source.partNames[mesh.part]}/${index}`;
    const instanced = createInstancedMesh(ctx, meshName, mesh.geometry, mesh.material, buffers, bounds, !mesh.blended);
    instanced.mesh.hasVertexAlpha = mesh.blended;
    if (skin !== null) {
      instanced.mesh.skeleton = skin.skeleton;
      instanced.mesh.numBoneInfluencers = BONE_INFLUENCERS;
      instanced.mesh.bakedVertexAnimationManager = skin.manager;
    }
    return instanced;
  });

  let disposed = false;
  const batch: ModelBatch = {
    capacity,
    partMatrices,
    colors,
    clipSettings,
    show(count) {
      if (!Number.isInteger(count) || count < 0 || count > capacity) {
        throw new Error(`${name}: cannot show ${count} copies of ${source.modelId}; the batch holds 0 to ${capacity}`);
      }
      tintColors.changed = colors.changed;
      showInstances(meshes, count);
      // A model without 'paint' meshes has no mesh that clears the flag of `colors`.
      colors.changed = false;
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      for (const mesh of meshes) disposeInstancedMesh(ctx, mesh);
      onDispose(batch);
    },
  };
  return batch;
}
