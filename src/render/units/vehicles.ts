// Vehicles (scout car, tank and harvester) drawn as thin instances. A kind with a model (docs/spike/asset-spec.md,
// section 10.7) is drawn by a batch of that model; a kind without one by its shape built in code: hull and turret,
// each split into a team-coloured mesh and a neutral dark mesh. Models and shapes face +X; the sim angle convention
// is 0 = +X, PI/2 = +Z.
import type { VertexData } from '@babylonjs/core/Meshes/mesh.vertexData.js';
import type { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import {
  KIND_COUNT,
  KIND_VEHICLE_HARVESTER,
  KIND_VEHICLE_SCOUT,
  KIND_VEHICLE_TANK,
  type RenderContext,
  type RenderPart,
  type UnitFeed,
} from '../types.ts';
import type { LoadedModel } from '../assets/model.ts';
import { box, cylinder, mergeShapes, type Rgb } from './shapes.ts';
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
  writeTeamColor,
  type InstanceBuffer,
  type MapBounds,
} from './instancing.ts';
import { writeVehicleMatrices } from './vehicle-matrices.ts';

/** A vehicle shape built in code. */
type VehicleShape = {
  readonly hullTeam: VertexData;
  readonly hullNeutral: VertexData;
  readonly turretTeam: VertexData;
  readonly turretNeutral: VertexData;
  /** Turret pivot in hull space: distance forward along the hull, up from the ground, and to the left. */
  readonly pivot: readonly [number, number, number];
};

// Team parts are painted in greys that shade the instance colour; neutral parts are dark.
const TEAM_LIGHT: Rgb = [1, 1, 1];
const TEAM_MID: Rgb = [0.86, 0.86, 0.86];
const TEAM_SHADE: Rgb = [0.74, 0.74, 0.74];
const TRACK: Rgb = [0.13, 0.13, 0.14];
const STEEL: Rgb = [0.22, 0.22, 0.24];
const HUB: Rgb = [0.34, 0.34, 0.36];
const GLASS: Rgb = [0.16, 0.22, 0.3];
/** The load in the harvester's open bin: the colour of the crystals it gathers. */
const LOAD: Rgb = [0.35, 0.78, 0.72];

function buildTank(): VehicleShape {
  const wheelHubs: VertexData[] = [];
  for (const x of [-0.6, -0.2, 0.2, 0.6]) {
    for (const z of [-0.5, 0.5]) {
      wheelHubs.push(cylinder(0.22, 0.36, 8, 'z', HUB, { at: [x, 0.2, z] }));
    }
  }
  return {
    hullTeam: mergeShapes([
      box(1.7, 0.32, 0.86, TEAM_MID, { at: [0, 0.42, 0] }),
      box(1.4, 0.16, 0.98, TEAM_LIGHT, { at: [-0.05, 0.64, 0] }),
      box(0.4, 0.12, 0.98, TEAM_SHADE, { at: [0.78, 0.56, 0], rotate: [0, 0, -0.5] }),
    ]),
    hullNeutral: mergeShapes([
      box(1.95, 0.42, 0.32, TRACK, { at: [0, 0.21, -0.5] }),
      box(1.95, 0.42, 0.32, TRACK, { at: [0, 0.21, 0.5] }),
      box(0.08, 0.18, 0.5, STEEL, { at: [-0.88, 0.5, 0] }),
      ...wheelHubs,
    ]),
    turretTeam: mergeShapes([
      cylinder(0.86, 0.3, 8, 'y', TEAM_LIGHT, { at: [0, 0.15, 0] }),
      box(0.4, 0.24, 0.6, TEAM_SHADE, { at: [-0.45, 0.14, 0] }),
    ]),
    turretNeutral: mergeShapes([
      cylinder(0.11, 1.1, 8, 'x', STEEL, { at: [0.85, 0.16, 0] }),
      cylinder(0.17, 0.14, 8, 'x', TRACK, { at: [1.38, 0.16, 0] }),
      box(0.16, 0.2, 0.3, STEEL, { at: [0.42, 0.16, 0] }),
      cylinder(0.26, 0.06, 8, 'y', STEEL, { at: [-0.1, 0.32, 0.12] }),
    ]),
    pivot: [-0.05, 0.72, 0],
  };
}

function buildScout(): VehicleShape {
  const wheels: VertexData[] = [];
  for (const x of [-0.46, 0.46]) {
    for (const z of [-0.42, 0.42]) {
      wheels.push(cylinder(0.42, 0.18, 10, 'z', TRACK, { at: [x, 0.21, z] }));
    }
  }
  return {
    hullTeam: mergeShapes([
      box(1.4, 0.3, 0.8, TEAM_MID, { at: [0, 0.42, 0] }),
      box(0.45, 0.12, 0.76, TEAM_LIGHT, { at: [0.48, 0.6, 0] }),
      box(0.6, 0.26, 0.72, TEAM_LIGHT, { at: [-0.12, 0.7, 0] }),
    ]),
    hullNeutral: mergeShapes([
      ...wheels,
      box(0.06, 0.2, 0.66, GLASS, { at: [0.2, 0.71, 0], rotate: [0, 0, -0.4] }),
      box(0.08, 0.1, 0.8, STEEL, { at: [0.72, 0.36, 0] }),
    ]),
    turretTeam: mergeShapes([
      cylinder(0.32, 0.1, 10, 'y', TEAM_SHADE, { at: [0, 0.05, 0] }),
      box(0.06, 0.18, 0.3, TEAM_LIGHT, { at: [0.14, 0.18, 0] }),
    ]),
    turretNeutral: mergeShapes([
      cylinder(0.05, 0.55, 6, 'x', STEEL, { at: [0.38, 0.17, -0.05] }),
      cylinder(0.05, 0.55, 6, 'x', STEEL, { at: [0.38, 0.17, 0.05] }),
      box(0.22, 0.1, 0.16, TRACK, { at: [0.05, 0.16, 0] }),
    ]),
    pivot: [-0.15, 0.83, 0],
  };
}

/**
 * Harvester: a six-wheeled truck with a cab at the front and an open bin of crystals at the back. The "turret" is
 * the scoop on the front bumper; a harvester has no target, so it always points where the hull does.
 */
function buildHarvester(): VehicleShape {
  const wheels: VertexData[] = [];
  for (const x of [-0.6, -0.12, 0.52]) {
    for (const z of [-0.43, 0.43]) {
      wheels.push(cylinder(0.38, 0.16, 10, 'z', TRACK, { at: [x, 0.19, z] }));
    }
  }
  return {
    hullTeam: mergeShapes([
      box(0.5, 0.44, 0.8, TEAM_LIGHT, { at: [0.52, 0.62, 0] }),
      box(1.0, 0.5, 0.88, TEAM_MID, { at: [-0.36, 0.66, 0] }),
      box(1.06, 0.06, 0.94, TEAM_SHADE, { at: [-0.36, 0.94, 0] }),
    ]),
    hullNeutral: mergeShapes([
      box(1.72, 0.16, 0.74, STEEL, { at: [-0.02, 0.33, 0] }),
      ...wheels,
      box(0.06, 0.2, 0.68, GLASS, { at: [0.78, 0.72, 0], rotate: [0, 0, -0.3] }),
      box(0.86, 0.06, 0.74, LOAD, { at: [-0.36, 0.97, 0] }),
      cylinder(0.08, 0.36, 6, 'y', STEEL, { at: [0.24, 1.0, -0.32] }),
    ]),
    turretTeam: mergeShapes([box(0.05, 0.08, 0.84, TEAM_SHADE, { at: [0.36, 0.1, 0], rotate: [0, 0, 0.35] })]),
    turretNeutral: mergeShapes([
      box(0.34, 0.06, 0.06, STEEL, { at: [0.12, 0.02, -0.3] }),
      box(0.34, 0.06, 0.06, STEEL, { at: [0.12, 0.02, 0.3] }),
      box(0.14, 0.3, 0.82, TRACK, { at: [0.3, -0.04, 0], rotate: [0, 0, 0.35] }),
    ]),
    pivot: [0.78, 0.3, 0],
  };
}

/** The kinds this part draws, in the order their meshes are made, with the names of their meshes and their shapes. */
const VEHICLE_SHAPES = [
  { kind: KIND_VEHICLE_SCOUT, name: 'scout', build: buildScout },
  { kind: KIND_VEHICLE_TANK, name: 'tank', build: buildTank },
  { kind: KIND_VEHICLE_HARVESTER, name: 'harvester', build: buildHarvester },
] as const;

/** The feed kinds that createVehicles draws; only these can be drawn by a model. */
export const VEHICLE_KINDS: readonly number[] = VEHICLE_SHAPES.map((shape) => shape.kind);

/** Models by feed kind (KIND_VEHICLE_*). A kind without an entry is drawn by its built-in shape. */
export type VehicleModels = ReadonlyMap<number, LoadedModel>;

/** All vehicles of one kind, drawn by a shape or by a model. All meshes of the hull share one matrix array, so do the turret's. */
type KindBatch = {
  readonly hullMatrices: InstanceBuffer;
  /** null for a model without a turret part. */
  readonly turretMatrices: InstanceBuffer | null;
  /** Turret origin in hull space: forward, up, left. */
  readonly pivot: readonly [number, number, number];
  readonly colors: InstanceBuffer;
  /** Draws the first `count` vehicles and uploads the buffers that changed. */
  show(count: number): void;
  dispose(): void;
  count: number;
};

/** writeVehicleMatrices needs a pivot also for a model without a turret, where it is not used. */
const NO_PIVOT = [0, 0, 0] as const;

/**
 * Draws the vehicles of the feed. `models` replaces the shape of a kind by a model; the caller owns the models:
 * dispose() disposes the batches made here, not the models.
 */
export function createVehicles(ctx: RenderContext, feed: UnitFeed, models: VehicleModels = new Map()): RenderPart {
  checkModels(models);
  // Made with the first shape: a match in which every kind has a model needs no shape material.
  let material: StandardMaterial | null = null;
  const shapeMaterial = (): StandardMaterial => (material ??= createUnitMaterial(ctx.scene, 'vehicle-material'));
  const heightAt = (x: number, z: number): number => ctx.heightAt(x, z);
  const bounds = mapBounds(heightAt);
  const batchByKind: (KindBatch | undefined)[] = new Array(KIND_COUNT).fill(undefined);
  for (const { kind, name, build } of VEHICLE_SHAPES) {
    const model = models.get(kind);
    batchByKind[kind] = model === undefined
      ? createShapeBatch(ctx, name, build(), feed.capacity, shapeMaterial(), bounds)
      : createModelKindBatch(name, model, feed.capacity, bounds);
  }
  const batches = batchByKind.filter((batch) => batch !== undefined);

  return {
    update(units: UnitFeed, alpha: number): void {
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
        const turret = batch.turretMatrices === null ? null : batch.turretMatrices.data;
        writeVehicleMatrices(heightAt, batch.hullMatrices.data, turret, batch.pivot, slot, x, z, units.facing[i], units.aim[i]);
        writeTeamColor(batch.colors, slot, units.owner[i]);
      }
      for (const batch of batches) {
        batch.hullMatrices.changed = true;
        if (batch.turretMatrices !== null) batch.turretMatrices.changed = true;
        batch.show(batch.count);
      }
    },
    dispose(): void {
      for (const batch of batches) {
        batch.dispose();
      }
      material?.dispose();
    },
  };
}

/** A model must be a vehicle with a body and at most one turret, given for a kind that this part draws. */
function checkModels(models: VehicleModels): void {
  for (const [kind, model] of models) {
    const { id, kind: modelKind, parts } = model.prepared;
    if (!VEHICLE_KINDS.includes(kind)) {
      throw new Error(`createVehicles: model "${id}" is given for feed kind ${kind}, which vehicles.ts does not draw (kinds ${VEHICLE_KINDS.join(', ')})`);
    }
    if (modelKind !== 'vehicle') throw new Error(`createVehicles: model "${id}" has kind "${modelKind}", not "vehicle"`);
    if (parts.length > 2) {
      const names = parts.map((part) => part.name).join(', ');
      throw new Error(`createVehicles: model "${id}" has ${parts.length} parts (${names}); a vehicle has a body and at most one turret`);
    }
  }
}

function createShapeBatch(
  ctx: RenderContext,
  name: string,
  shape: VehicleShape,
  capacity: number,
  material: StandardMaterial,
  bounds: MapBounds,
): KindBatch {
  const hull = createInstanceBuffer('matrix', capacity, MATRIX_STRIDE);
  const turret = createInstanceBuffer('matrix', capacity, MATRIX_STRIDE);
  const team = createInstanceBuffer(COLOR_KIND, capacity, COLOR_STRIDE);
  const meshes = [
    createInstancedMesh(ctx, `${name}-hull-team`, shape.hullTeam, material, [hull, team], bounds),
    createInstancedMesh(ctx, `${name}-hull-neutral`, shape.hullNeutral, material, [hull], bounds),
    createInstancedMesh(ctx, `${name}-turret-team`, shape.turretTeam, material, [turret, team], bounds),
    createInstancedMesh(ctx, `${name}-turret-neutral`, shape.turretNeutral, material, [turret], bounds),
  ];
  return {
    hullMatrices: hull,
    turretMatrices: turret,
    pivot: shape.pivot,
    colors: team,
    show: (count) => showInstances(meshes, count),
    dispose: () => {
      for (const mesh of meshes) {
        disposeInstancedMesh(ctx, mesh);
      }
    },
    count: 0,
  };
}

function createModelKindBatch(name: string, model: LoadedModel, capacity: number, bounds: MapBounds): KindBatch {
  const { id, parts } = model.prepared;
  const batch = model.createBatch(`${name}-${id}`, capacity, bounds);
  // prepareModel gives the body first, then the turret when the manifest names one.
  const turret = parts.length === 2 ? parts[1] : null;
  return {
    hullMatrices: batch.partMatrices[0],
    turretMatrices: turret === null ? null : batch.partMatrices[1],
    pivot: turret === null ? NO_PIVOT : turret.pivot,
    colors: batch.colors,
    show: (count) => batch.show(count),
    dispose: () => batch.dispose(),
    count: 0,
  };
}
