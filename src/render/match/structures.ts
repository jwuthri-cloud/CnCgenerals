// Structures of the match (contract: docs/spike/play-spec.md, section 11 "Structures"; models: docs/spike/asset-spec.md,
// section 11.5). A type with a model is drawn by a batch of that model; a type without one by its built-in model: a
// team-coloured and a neutral thin-instance mesh. Every structure stands on a shared dark base slab, grows from 15% to
// 100% of its height while it is built, and gets bars for damage and construction progress. A structure as last seen
// is darker: a built-in model by a shade per copy, a model by the fog mask on its materials.
import { CreateBoxVertexData } from '@babylonjs/core/Meshes/Builders/boxBuilder.js';
import { Matrix } from '@babylonjs/core/Maths/math.vector.js';
import type { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import type { BaseTexture } from '@babylonjs/core/Materials/Textures/baseTexture.js';
import type { UnitTypeDef } from '../../sim/index.ts';
import type { SeenStructure } from '../../play/types.ts';
import type { RenderContext } from '../types.ts';
import type { LoadedModel } from '../assets/model.ts';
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
  type InstanceBuffer,
  type InstancedMesh,
  type MapBounds,
} from '../units/instancing.ts';
import { createBarQuads, type BarQuads } from './bar-quads.ts';
import { MATCH_FOG_PLUGIN_NAME, MatchFogPlugin } from './fog-plugin.ts';
import { SLAB_RISE, footprintGround } from './footprint.ts';
import { STRUCTURE_MODELS } from './structure-models.ts';
import { teamColor } from './team-colors.ts';

/** Models by structure type id. A type without an entry is drawn by its built-in model. */
export type StructureModels = ReadonlyMap<string, LoadedModel>;

/**
 * Structures of one type the buffers hold at first. The simulation sets no limit on structures,
 * so a full buffer is replaced by one twice as large.
 */
const INITIAL_CAPACITY_PER_TYPE = 64;
/** The slab reaches this far past the footprint on each side and this far below the lowest corner. */
const SLAB_MARGIN = 0.1;
const SLAB_SINK = 0.3;
const SLAB_GREY = 0.22;
/** Height of a structure that has just been placed, as a share of its full height. */
const GROW_START = 0.15;
/** Colour factor of a built-in model and of a slab as last seen (not in view now). */
const REMEMBERED_SHADE = 0.55;

const BAR_WIDTH_PER_TILE = 0.8;
const BAR_THICKNESS = 0.2;
const BAR_BORDER = 0.06;
const BAR_BACKING_GREY = 0.08;
const BAR_LIFT = 0.5;
/** The progress bar sits below the hit point bar. */
const PROGRESS_BAR_DROP = 0.3;
const PROGRESS_COLOR = [0.95, 0.78, 0.22] as const;
/** Bars per structure: backing and bar for hit points, backing and bar for progress. */
const QUADS_PER_STRUCTURE = 4;

/** What a structure type needs to draw a copy, whatever draws it. */
type TypeDrawing = {
  readonly footprint: number;
  readonly maxHp: number;
  /** Construction ticks of the type; 0 when it cannot be built. */
  readonly buildTicks: number;
  /** Top of the model above the slab at full height, in world units. */
  readonly height: number;
};

/** All structures of one type, drawn by a built-in model or by a model batch. */
type StructureBatch = TypeDrawing & {
  readonly capacity: number;
  /** World matrix of each copy. */
  readonly matrices: InstanceBuffer;
  /** Writes the colours of copy `slot`: its owner's team colour, darkened by `shade` where the batch shades per copy. */
  writeColors(slot: number, owner: number, shade: number): void;
  /** Draws the first `count` copies and uploads the buffers that changed. */
  show(count: number): void;
  dispose(): void;
  count: number;
};

export function createStructures(
  ctx: RenderContext,
  unitTypes: readonly UnitTypeDef[],
  map: { width: number; height: number },
  models: StructureModels = new Map(),
): { update(list: readonly SeenStructure[]): void; setFogTexture(texture: BaseTexture | null): void; dispose(): void } {
  checkModels(unitTypes, models);
  // One fog plugin per material of each model; a model given for two types shares its materials between them.
  const fogPlugins = [...new Set(models.values())].flatMap((model) => model.materials.map((material) => new MatchFogPlugin(material, map)));
  const material = createUnitMaterial(ctx.scene, 'structure-material');
  const bounds = mapBounds((x, z) => ctx.heightAt(x, z));
  const makeBatch = (type: UnitTypeDef, capacity: number): StructureBatch => {
    const model = models.get(type.id);
    return model === undefined ? createShapeBatch(ctx, type, material, bounds, capacity) : createModelBatch(type, model, bounds, capacity);
  };
  const batchByType = unitTypes.map((type) => (type.structure === undefined ? null : makeBatch(type, INITIAL_CAPACITY_PER_TYPE)));
  let batches = batchByType.filter((batch) => batch !== null);
  let slab = createSlab(ctx, material, bounds, INITIAL_CAPACITY_PER_TYPE * batches.length);
  const perType = new Int32Array(unitTypes.length);
  const ground = { min: 0, max: 0 };

  function batchOf(typeIndex: number): StructureBatch {
    const batch = batchByType[typeIndex];
    if (batch === null || batch === undefined) throw new Error(`structures: type index ${typeIndex} is not a structure type`);
    return batch;
  }

  /** Replaces every buffer that is too small for the list by one large enough, doubling its capacity. */
  function fitCapacity(list: readonly SeenStructure[]): void {
    perType.fill(0);
    for (const structure of list) {
      batchOf(structure.typeIndex);
      perType[structure.typeIndex] += 1;
    }
    batchByType.forEach((batch, typeIndex) => {
      if (batch === null || perType[typeIndex] <= batch.capacity) return;
      batch.dispose();
      batchByType[typeIndex] = makeBatch(unitTypes[typeIndex], grownCapacity(batch.capacity, perType[typeIndex]));
      batches = batchByType.filter((entry) => entry !== null);
    });
    if (list.length > slab.capacity) {
      const capacity = grownCapacity(slab.capacity, list.length);
      disposeSlab(ctx, slab);
      slab = createSlab(ctx, material, bounds, capacity);
    }
  }

  function drawStructure(structure: SeenStructure, slabIndex: number): void {
    const batch = batchOf(structure.typeIndex);
    const { footprint } = batch;
    const { matrices: slabMatrices, colors: slabColors } = slab;
    const centerX = structure.tileX + footprint / 2;
    const centerZ = structure.tileY + footprint / 2;
    footprintGround(ctx.heightAt, structure.tileX, structure.tileY, footprint, ground);
    const top = ground.max + SLAB_RISE;
    const bottom = ground.min - SLAB_SINK;
    const shade = structure.current ? 1 : REMEMBERED_SHADE;

    const slabSide = footprint + 2 * SLAB_MARGIN;
    writeScaleTranslate(slabMatrices.data, slabIndex, slabSide, top - bottom, slabSide, centerX, bottom, centerZ);
    writeColor(slabColors, slabIndex, SLAB_GREY * shade, SLAB_GREY * shade, SLAB_GREY * shade);

    const progress = constructionProgress(structure, batch);
    const grow = progress === null ? 1 : GROW_START + (1 - GROW_START) * progress;
    const slot = batch.count++;
    writeScaleTranslate(batch.matrices.data, slot, 1, grow, 1, centerX, top, centerZ);
    batch.writeColors(slot, structure.owner, shade);

    const barY = top + batch.height * grow + BAR_LIFT;
    const barWidth = footprint * BAR_WIDTH_PER_TILE;
    if (structure.hp < batch.maxHp || progress !== null) {
      const fraction = Math.min(1, Math.max(0, structure.hp / batch.maxHp));
      addBar(centerX, barY, centerZ, barWidth, fraction, Math.min(1, 2 * (1 - fraction)), Math.min(1, 2 * fraction), 0.08);
    }
    if (progress !== null) {
      addBar(centerX, barY - PROGRESS_BAR_DROP, centerZ, barWidth, progress, PROGRESS_COLOR[0], PROGRESS_COLOR[1], PROGRESS_COLOR[2]);
    }
  }

  /** A dark backing, then the bar itself with its left end fixed. */
  function addBar(x: number, y: number, z: number, fullWidth: number, fraction: number, r: number, g: number, b: number): void {
    const { bars } = slab;
    bars.add(x, y, z, 0, fullWidth + BAR_BORDER, BAR_THICKNESS + BAR_BORDER, BAR_BACKING_GREY, BAR_BACKING_GREY, BAR_BACKING_GREY);
    const width = fullWidth * fraction;
    bars.add(x, y, z, (width - fullWidth) / 2, width, BAR_THICKNESS, r, g, b);
  }

  return {
    update(list: readonly SeenStructure[]): void {
      fitCapacity(list);
      for (const batch of batches) batch.count = 0;
      slab.bars.begin();
      list.forEach(drawStructure);
      for (const batch of batches) {
        batch.matrices.changed = true;
        batch.show(batch.count);
      }
      slab.matrices.changed = true;
      showInstances([slab.mesh], list.length);
      slab.bars.finish();
    },
    /** The fog mask darkens the models' structures on tiles out of view; built-in models keep their shade per copy. */
    setFogTexture(texture: BaseTexture | null): void {
      for (const plugin of fogPlugins) plugin.setMask(texture);
    },
    dispose(): void {
      for (const batch of batches) batch.dispose();
      disposeSlab(ctx, slab);
      material.dispose();
      // The models outlive this part: their materials keep the plugin, but no longer the mask.
      for (const plugin of fogPlugins) plugin.setMask(null);
    },
  };
}

/**
 * Throws before any engine object exists for a model that cannot draw its type: the type must be a structure type,
 * the model a building with one part that fits the footprint, and the model must not serve another structures part.
 */
function checkModels(unitTypes: readonly UnitTypeDef[], models: StructureModels): void {
  for (const [typeId, model] of models) {
    const { id, kind, parts, size } = model.prepared;
    const footprint = unitTypes.find((type) => type.id === typeId)?.structure?.footprint;
    if (footprint === undefined) {
      const structureIds = unitTypes.filter((type) => type.structure !== undefined).map((type) => type.id);
      throw new Error(`createStructures: model "${id}" is given for "${typeId}", which is not a structure type (structure types: ${structureIds.join(', ')})`);
    }
    if (kind !== 'building') throw new Error(`createStructures: model "${id}" for "${typeId}" has kind "${kind}", not "building"`);
    if (parts.length > 1) {
      const names = parts.map((part) => part.name).join(', ');
      throw new Error(`createStructures: model "${id}" for "${typeId}" has ${parts.length} parts (${names}); a structure model has one`);
    }
    if (size.length > footprint || size.width > footprint) {
      throw new Error(
        `createStructures: model "${id}" is ${formatTiles(size.length)} long and ${formatTiles(size.width)} wide; ` +
          `the footprint of "${typeId}" is ${footprint} x ${footprint} tiles`,
      );
    }
    if (model.materials.some((material) => material.pluginManager?.getPlugin(MATCH_FOG_PLUGIN_NAME))) {
      throw new Error(`createStructures: model "${id}" already serves another structures part; a model serves one at most`);
    }
  }
}

function formatTiles(value: number): string {
  return `${value.toFixed(2)} tiles`;
}

/** The capacity doubled until it holds `needed`. */
function grownCapacity(capacity: number, needed: number): number {
  let grown = capacity;
  while (grown < needed) grown *= 2;
  return grown;
}

/** The dark base slabs of every structure, and the bars over them. */
type Slab = {
  readonly capacity: number;
  readonly matrices: InstanceBuffer;
  readonly colors: InstanceBuffer;
  readonly mesh: InstancedMesh;
  readonly bars: BarQuads;
};

function createSlab(ctx: RenderContext, material: StandardMaterial, bounds: MapBounds, capacity: number): Slab {
  const matrices = createInstanceBuffer('matrix', capacity, MATRIX_STRIDE);
  const colors = createInstanceBuffer(COLOR_KIND, capacity, COLOR_STRIDE);
  // A unit cube standing on y = 0, scaled per structure from below the ground to the slab top.
  const geometry = CreateBoxVertexData({ size: 1 });
  geometry.transform(Matrix.Translation(0, 0.5, 0));
  return {
    capacity,
    matrices,
    colors,
    mesh: createInstancedMesh(ctx, 'structure-slab', geometry, material, [matrices, colors], bounds),
    bars: createBarQuads(ctx, 'structure-bars', capacity * QUADS_PER_STRUCTURE),
  };
}

function disposeSlab(ctx: RenderContext, slab: Slab): void {
  disposeInstancedMesh(ctx, slab.mesh);
  slab.bars.dispose();
}

function typeDrawing(type: UnitTypeDef, height: number): TypeDrawing {
  const footprint = type.structure?.footprint;
  if (footprint === undefined) throw new Error(`createStructures: "${type.id}" is not a structure type`);
  return { footprint, maxHp: type.maxHp, buildTicks: type.build?.ticks ?? 0, height };
}

/** A built-in model: a team-coloured and a neutral mesh, both shaded per copy. */
function createShapeBatch(ctx: RenderContext, type: UnitTypeDef, material: StandardMaterial, bounds: MapBounds, capacity: number): StructureBatch {
  const buildModel = STRUCTURE_MODELS[type.id];
  if (buildModel === undefined) throw new Error(`createStructures: structure type "${type.id}" has no model`);
  const model = buildModel();
  const drawing = typeDrawing(type, model.height);
  if (drawing.footprint !== model.footprint) {
    throw new Error(`createStructures: the model of "${type.id}" is made for footprint ${model.footprint}, the type has ${drawing.footprint}`);
  }
  const matrices = createInstanceBuffer('matrix', capacity, MATRIX_STRIDE);
  const teamColors = createInstanceBuffer(COLOR_KIND, capacity, COLOR_STRIDE);
  const neutralColors = createInstanceBuffer(COLOR_KIND, capacity, COLOR_STRIDE);
  const meshes = [
    createInstancedMesh(ctx, `${type.id}-team`, model.team, material, [matrices, teamColors], bounds),
    createInstancedMesh(ctx, `${type.id}-neutral`, model.neutral, material, [matrices, neutralColors], bounds),
  ];
  return {
    ...drawing,
    capacity,
    matrices,
    writeColors(slot, owner, shade) {
      const team = teamColor(owner);
      writeColor(teamColors, slot, team.r * shade, team.g * shade, team.b * shade);
      writeColor(neutralColors, slot, shade, shade, shade);
    },
    show: (count) => showInstances(meshes, count),
    dispose() {
      for (const mesh of meshes) disposeInstancedMesh(ctx, mesh);
    },
    count: 0,
  };
}

/** A batch of a model with one part; the model's colours are not shaded per copy (the fog mask darkens them). */
function createModelBatch(type: UnitTypeDef, model: LoadedModel, bounds: MapBounds, capacity: number): StructureBatch {
  const batch = model.createBatch(`${type.id}-${model.prepared.id}`, capacity, bounds);
  return {
    ...typeDrawing(type, model.prepared.size.height),
    capacity,
    matrices: batch.partMatrices[0],
    writeColors(slot, owner) {
      const team = teamColor(owner);
      writeColor(batch.colors, slot, team.r, team.g, team.b);
    },
    show: (count) => batch.show(count),
    dispose: () => batch.dispose(),
    count: 0,
  };
}

/** 0..1 while under construction; null when complete. */
function constructionProgress(structure: SeenStructure, batch: TypeDrawing): number | null {
  if (structure.constructionLeft <= 0) return null;
  if (batch.buildTicks === 0) throw new Error(`structures: type index ${structure.typeIndex} is under construction but has no build time`);
  return Math.min(1, Math.max(0, 1 - structure.constructionLeft / batch.buildTicks));
}

/** Babylon matrices are row-major with row vectors: rows 0..2 are the scaled axes, row 3 the position. */
function writeScaleTranslate(out: Float32Array, instance: number, sx: number, sy: number, sz: number, x: number, y: number, z: number): void {
  const m = instance * MATRIX_STRIDE;
  out.fill(0, m, m + MATRIX_STRIDE);
  out[m] = sx;
  out[m + 5] = sy;
  out[m + 10] = sz;
  out[m + 12] = x;
  out[m + 13] = y;
  out[m + 14] = z;
  out[m + 15] = 1;
}

/** Writes an opaque instance colour; marks the buffer changed only when the value differs. */
function writeColor(colors: InstanceBuffer, instance: number, r: number, g: number, b: number): void {
  const c = instance * COLOR_STRIDE;
  const out = colors.data;
  const red = Math.fround(r);
  const green = Math.fround(g);
  const blue = Math.fround(b);
  if (out[c] === red && out[c + 1] === green && out[c + 2] === blue && out[c + 3] === 1) return;
  out[c] = red;
  out[c + 1] = green;
  out[c + 2] = blue;
  out[c + 3] = 1;
  colors.changed = true;
}
