// Infantry (rifle and rocket soldiers) drawn as thin instances with baked vertex animation. A kind with a model
// (docs/spike/asset-spec.md, section 12.7) is drawn by a batch of that model; a kind without one by the built-in
// soldier of soldier-model.ts.
//
// Each instance carries its own animation settings (clip first frame, last frame, frame offset, frame rate) in the
// bakedVertexAnimationSettingsInstanced attribute. StandardMaterial and the shadow generator both read it:
// - StandardMaterial: PrepareDefinesForAttributes sets BAKED_VERTEX_ANIMATION_TEXTURE, the INSTANCES path adds the
//   instanced settings attribute and INSTANCESCOLOR (instanceColor x vertex colour); default.vertex runs
//   #include<bakedVertexAnimation> after #include<instancesVertex>.
// - ShadowGenerator (and so CascadedShadowGenerator) adds BAKED_VERTEX_ANIMATION_TEXTURE and the instanced settings
//   attribute when the mesh has an enabled bakedVertexAnimationManager, binds the manager (texture and time) for the
//   depth pass, and shadowMap.vertex runs the same #include<bakedVertexAnimation>: shadows follow the animation.
// Both paths read the bone indices and weights only when the mesh has a skeleton (useBones), so the render meshes
// keep a static skeleton with the same bones as the baked one. Models do the same (src/render/assets/batch.ts).
import { BakedVertexAnimationManager } from '@babylonjs/core/BakedVertexAnimation/bakedVertexAnimationManager.js';
import { VertexAnimationBaker } from '@babylonjs/core/BakedVertexAnimation/vertexAnimationBaker.js';
import type { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import type { Skeleton } from '@babylonjs/core/Bones/skeleton.js';
import {
  KIND_COUNT,
  KIND_INFANTRY_RIFLE,
  KIND_INFANTRY_ROCKET,
  UNIT_STATE_ATTACKING,
  UNIT_STATE_IDLE,
  UNIT_STATE_MOVING,
  type RenderContext,
  type RenderPart,
  type UnitFeed,
} from '../types.ts';
import type { LoadedModel, ModelAnimation } from '../assets/model.ts';
import type { ClipName } from '../assets/prepare.ts';
import {
  COLOR_KIND,
  COLOR_STRIDE,
  MATRIX_STRIDE,
  createInstanceBuffer,
  createInstancedMesh,
  createUnitMaterial,
  disposeInstancedMesh,
  mapBounds,
  showInstances,
  slotPhase,
  writeTeamColor,
  type InstanceBuffer,
  type MapBounds,
} from './instancing.ts';
import { CLIP_SETTINGS_KIND, CLIP_SETTINGS_STRIDE, advanceClipTime, writeClipSettings, type ClipFrames } from './baked-clips.ts';
import {
  CLIP_CYCLE_SECONDS,
  CLIP_FIRE,
  CLIP_FRAME_RATE,
  CLIP_IDLE,
  CLIP_WALK,
  bakeSoldierClips,
  buildRifleman,
  buildRocketSoldier,
  createSoldierSkeleton,
  type SoldierModel,
} from './soldier-model.ts';

/** The clip each unit state plays, by name. */
const CLIP_NAME_BY_STATE: readonly ClipName[] = (() => {
  const names: ClipName[] = [];
  names[UNIT_STATE_IDLE] = 'idle';
  names[UNIT_STATE_MOVING] = 'walk';
  names[UNIT_STATE_ATTACKING] = 'fire';
  return names;
})();
const BUILT_IN_CLIPS: Readonly<Record<ClipName, ClipFrames>> = { idle: CLIP_IDLE, walk: CLIP_WALK, fire: CLIP_FIRE };
/** The clips an infantry model must have: one per unit state. */
const REQUIRED_CLIPS: readonly ClipName[] = ['idle', 'walk', 'fire'];

/** The kinds this part draws, in the order their meshes are made, with the names of their meshes and their built-in soldiers. */
const INFANTRY_SHAPES = [
  { kind: KIND_INFANTRY_RIFLE, name: 'rifleman', build: buildRifleman },
  { kind: KIND_INFANTRY_ROCKET, name: 'rocket-soldier', build: buildRocketSoldier },
] as const;

/** The feed kinds that createInfantry draws; only these can be drawn by an infantry model. */
export const INFANTRY_KINDS: readonly number[] = INFANTRY_SHAPES.map((shape) => shape.kind);

/** Models by feed kind (KIND_INFANTRY_*). A kind without an entry is drawn by its built-in shape. */
export type InfantryModels = ReadonlyMap<number, LoadedModel>;

/** All soldiers of one kind, drawn by the built-in soldier or by a model. */
type KindBatch = {
  readonly matrices: InstanceBuffer;
  readonly settings: InstanceBuffer;
  readonly colors: InstanceBuffer;
  /** Per unit state: the clip it plays. */
  readonly clipByState: readonly ClipFrames[];
  readonly fps: number;
  /** Uniform scale of the copies: the built-in soldier is drawn larger than it is made; a model has its size from the manifest. */
  readonly scale: number;
  /** Draws the first `count` soldiers and uploads the buffers that changed. */
  show(count: number): void;
  dispose(): void;
  count: number;
};

/**
 * Draws the soldiers of the feed. `models` replaces the built-in soldier of a kind by a model; the caller owns the
 * models: dispose() disposes the batches made here, not the models. The built-in soldier's skeleton, baked texture
 * and material are made only when a kind needs them. The baking is synchronous (see bakeSoldierClips); the promise
 * keeps the contract's signature.
 */
export async function createInfantry(ctx: RenderContext, feed: UnitFeed, models: InfantryModels = new Map()): Promise<RenderPart> {
  const checked = checkModels(models);
  // Each model's time moves once per frame, also when two kinds share the model.
  const animations = [...new Set([...checked.values()].map(({ animation }) => animation))];
  // Made with the first kind that has no model: a match in which every kind has a model needs no built-in soldier.
  let builtIn: BuiltInSoldier | null = null;
  const bounds = mapBounds((x, z) => ctx.heightAt(x, z));
  const phases = new Float32Array(feed.capacity);
  for (let slot = 0; slot < feed.capacity; slot++) {
    phases[slot] = slotPhase(slot);
  }
  const batchByKind: (KindBatch | undefined)[] = new Array(KIND_COUNT).fill(undefined);
  for (const { kind, name, build } of INFANTRY_SHAPES) {
    const model = checked.get(kind);
    batchByKind[kind] = model === undefined
      ? createShapeBatch(ctx, (builtIn ??= createBuiltInSoldier(ctx)), name, build(), feed.capacity, bounds)
      : createModelKindBatch(name, model, feed.capacity, bounds);
  }
  const batches = batchByKind.filter((batch) => batch !== undefined);

  return {
    update(units: UnitFeed, alpha: number, dtMs: number): void {
      if (builtIn !== null) advanceClipTime(builtIn.animation, dtMs, CLIP_CYCLE_SECONDS);
      for (const animation of animations) animation.advance(dtMs);
      for (const batch of batches) {
        batch.count = 0;
      }
      for (let i = 0; i < units.count; i++) {
        const batch = batchByKind[units.kind[i]];
        if (batch === undefined) {
          continue;
        }
        const slot = batch.count++;
        const prevX = units.prevX[i];
        const prevZ = units.prevZ[i];
        const x = prevX + (units.x[i] - prevX) * alpha;
        const z = prevZ + (units.z[i] - prevZ) * alpha;
        const state = units.state[i];
        // A soldier turns his whole body to fire.
        const yaw = state === UNIT_STATE_ATTACKING ? units.aim[i] : units.facing[i];
        writeUprightMatrix(batch.matrices.data, slot * MATRIX_STRIDE, x, ctx.heightAt(x, z), z, yaw, batch.scale);
        writeClipSettings(batch.settings, slot, batch.clipByState[state], phases[i], batch.fps);
        writeTeamColor(batch.colors, slot, units.owner[i]);
      }
      for (const batch of batches) {
        batch.matrices.changed = true;
        batch.show(batch.count);
      }
    },
    dispose(): void {
      for (const batch of batches) {
        batch.dispose();
      }
      builtIn?.dispose();
    },
  };
}

/** A model that checkModels accepted, with its animation and the clip of each unit state. */
type CheckedModel = { readonly model: LoadedModel; readonly animation: ModelAnimation; readonly clipByState: readonly ClipFrames[] };

/**
 * Throws before any engine object exists for a model that cannot draw its kind: the kind must be one this part draws,
 * the model an animated infantry model with one part and the clips idle, walk and fire.
 */
function checkModels(models: InfantryModels): Map<number, CheckedModel> {
  const checked = new Map<number, CheckedModel>();
  for (const [kind, model] of models) {
    const { id, kind: modelKind, parts } = model.prepared;
    if (!INFANTRY_KINDS.includes(kind)) {
      throw new Error(`createInfantry: model "${id}" is given for feed kind ${kind}, which infantry.ts does not draw (kinds ${INFANTRY_KINDS.join(', ')})`);
    }
    if (modelKind !== 'infantry') throw new Error(`createInfantry: model "${id}" has kind "${modelKind}", not "infantry"`);
    const { animation } = model;
    if (animation === null) throw new Error(`createInfantry: model "${id}" has no skin; an infantry model must be animated`);
    const clipByName = new Map(animation.clips.map((clip) => [clip.name, clip]));
    const missing = REQUIRED_CLIPS.filter((name) => !clipByName.has(name));
    if (missing.length > 0) {
      const has = animation.clips.map((clip) => clip.name).join(', ') || 'none';
      throw new Error(`createInfantry: model "${id}" lacks the clips ${missing.join(', ')} (it has ${has}); a soldier needs ${REQUIRED_CLIPS.join(', ')}`);
    }
    if (parts.length > 1) {
      throw new Error(`createInfantry: model "${id}" has ${parts.length} parts (${parts.map((part) => part.name).join(', ')}); an infantry model has one`);
    }
    // Every name of CLIP_NAME_BY_STATE is in REQUIRED_CLIPS, so every clip is found.
    const clipByState = CLIP_NAME_BY_STATE.map((name) => clipByName.get(name) as ClipFrames);
    checked.set(kind, { model, animation, clipByState });
  }
  return checked;
}

/** The built-in soldier's skeleton, baked clips and material, shared by its kinds. */
type BuiltInSoldier = {
  readonly skeleton: Skeleton;
  readonly animation: BakedVertexAnimationManager;
  readonly material: StandardMaterial;
  dispose(): void;
};

function createBuiltInSoldier(ctx: RenderContext): BuiltInSoldier {
  const skeleton = createSoldierSkeleton(ctx.scene, 'soldier');
  const animation = new BakedVertexAnimationManager(ctx.scene);
  animation.texture = new VertexAnimationBaker(ctx.scene, skeleton).textureFromBakedVertexData(bakeSoldierClips(ctx.scene));
  // Start one full cycle in so that every clip is past its first loop (the shader treats the first loop apart).
  animation.time = CLIP_CYCLE_SECONDS;
  const material = createUnitMaterial(ctx.scene, 'infantry-material');
  return {
    skeleton,
    animation,
    material,
    dispose() {
      material.dispose();
      animation.dispose(true);
      skeleton.dispose();
    },
  };
}

/** The built-in soldier of one kind: a team mesh and a neutral mesh that share the matrix and settings arrays. */
function createShapeBatch(ctx: RenderContext, builtIn: BuiltInSoldier, name: string, model: SoldierModel, capacity: number, bounds: MapBounds): KindBatch {
  const { material } = builtIn;
  const matrixBuffer = createInstanceBuffer('matrix', capacity, MATRIX_STRIDE);
  const settingsBuffer = createInstanceBuffer(CLIP_SETTINGS_KIND, capacity, CLIP_SETTINGS_STRIDE);
  const colorBuffer = createInstanceBuffer(COLOR_KIND, capacity, COLOR_STRIDE);
  const team = createInstancedMesh(ctx, `${name}-team`, model.team, material, [matrixBuffer, settingsBuffer, colorBuffer], bounds);
  const neutral = createInstancedMesh(ctx, `${name}-neutral`, model.neutral, material, [matrixBuffer, settingsBuffer], bounds);
  const meshes = [team, neutral];
  for (const { mesh } of meshes) {
    mesh.skeleton = builtIn.skeleton;
    mesh.numBoneInfluencers = 1;
    mesh.bakedVertexAnimationManager = builtIn.animation;
  }
  return {
    matrices: matrixBuffer,
    settings: settingsBuffer,
    colors: colorBuffer,
    clipByState: CLIP_NAME_BY_STATE.map((clip) => BUILT_IN_CLIPS[clip]),
    fps: CLIP_FRAME_RATE,
    scale: SOLDIER_SCALE,
    show: (count) => showInstances(meshes, count),
    dispose: () => {
      for (const mesh of meshes) {
        disposeInstancedMesh(ctx, mesh);
      }
    },
    count: 0,
  };
}

/** A batch of a model that checkModels accepted. */
function createModelKindBatch(name: string, { model, animation, clipByState }: CheckedModel, capacity: number, bounds: MapBounds): KindBatch {
  const { id } = model.prepared;
  const batch = model.createBatch(`${name}-${id}`, capacity, bounds);
  const { clipSettings } = batch;
  if (clipSettings === null) throw new Error(`createInfantry: the batch of model "${id}" has no clip settings, though the model is animated`);
  return {
    matrices: batch.partMatrices[0],
    settings: clipSettings,
    colors: batch.colors,
    clipByState,
    fps: animation.fps,
    scale: 1,
    show: (count) => batch.show(count),
    dispose: () => batch.dispose(),
    count: 0,
  };
}

/**
 * The built-in soldier is drawn larger than the model's 0.8 units so that body, team colour and pose read from the
 * high RTS camera. The scale is uniform, so the shaders' normalised world normals stay correct.
 */
const SOLDIER_SCALE = 1.35;

/** Uniform scale, rotation by `yaw` around Y (sim convention: 0 = +X, PI/2 = +Z) for a model facing +X, then translation. */
function writeUprightMatrix(out: Float32Array, offset: number, x: number, y: number, z: number, yaw: number, scale: number): void {
  const cos = scale * Math.cos(yaw);
  const sin = scale * Math.sin(yaw);
  out[offset] = cos;
  out[offset + 1] = 0;
  out[offset + 2] = sin;
  out[offset + 3] = 0;
  out[offset + 4] = 0;
  out[offset + 5] = scale;
  out[offset + 6] = 0;
  out[offset + 7] = 0;
  out[offset + 8] = -sin;
  out[offset + 9] = 0;
  out[offset + 10] = cos;
  out[offset + 11] = 0;
  out[offset + 12] = x;
  out[offset + 13] = y;
  out[offset + 14] = z;
  out[offset + 15] = 1;
}
