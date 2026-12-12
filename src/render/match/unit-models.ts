// The models that draw unit types in the match, and their loading (docs/spike/asset-spec.md, sections 10.7, 11.5,
// 12.7 and 15: Look A for the tank, the soldiers and the factory). A unit type that is not listed keeps its built-in shape. Vehicles (vehicles.ts), infantry (infantry.ts) and
// structures (structures.ts) can be drawn by a model.
import type { UnitTypeDef } from '../../sim/index.ts';
import type { RenderContext } from '../types.ts';
import { loadManifest, type ManifestModel, type ModelKind } from '../assets/manifest.ts';
import type { ClipName } from '../assets/prepare.ts';
import { loadModel, type LoadedModel } from '../assets/model.ts';
import { VEHICLE_KINDS, type VehicleModels } from '../units/vehicles.ts';
import { INFANTRY_KINDS, type InfantryModels } from '../units/infantry.ts';
import { kindOfTypeId } from './feed.ts';
import type { StructureModels } from './structures.ts';

/** The model that draws each unit type; a type that is not listed keeps its built-in shape. */
export const UNIT_MODEL_IDS: Readonly<Record<string, string>> = {
  usa_recon_car: 'jeep-zsky',
  usa_strike_tank: 't72-vitlabs',
  usa_cargo_hauler: 'pickup-zsky',
  usa_rifleman: 'soldier-rifle-oliveira',
  usa_missile_team: 'soldier-rocket-oliveira',
  // The free-source buildings were removed on 2026-12-11: the structures keep their built-in shapes.
};

export type UnitModels = {
  readonly vehicles: VehicleModels;
  readonly infantry: InfantryModels;
  readonly structures: StructureModels;
  dispose(): void;
};

/** What draws a listed unit type: the vehicle or the infantry part, as the feed kind of the type, or the structures part. */
type Drawer = { readonly part: 'vehicle' | 'infantry'; readonly kind: number } | { readonly part: 'structure' };

/** One line of a unit model table with what draws its unit type. */
type Listed = { readonly typeId: string; readonly modelId: string; readonly drawer: Drawer };

/** The manifest kind of the models that each part draws. */
const MODEL_KIND_OF_PART: Readonly<Record<Drawer['part'], ModelKind>> = { vehicle: 'vehicle', infantry: 'infantry', structure: 'building' };
/** The clips that the manifest must name for an infantry model: one per unit state (infantry.ts). */
const INFANTRY_CLIPS: readonly ClipName[] = ['idle', 'walk', 'fire'];

/**
 * Loads the manifest and every model of UNIT_MODEL_IDS. Rejects when a line of the table names a unit type the match
 * cannot draw with a model, or when a model is missing from the manifest, has the wrong kind there, names too few clips
 * for a soldier (these checked before any model is downloaded) or fails to load. On a rejection the models that did load are disposed.
 */
export async function loadUnitModels(ctx: RenderContext, manifestUrl: string, unitTypes: readonly UnitTypeDef[]): Promise<UnitModels> {
  const listed = listedModels(UNIT_MODEL_IDS, unitTypes);
  const manifest = await loadManifest(manifestUrl);
  const entries = listed.map((item) => manifestEntry(manifest.models, item));
  const results = await Promise.allSettled(entries.map((entry) => loadModel(ctx, manifestUrl, entry)));

  const loaded: LoadedModel[] = [];
  const errors: string[] = [];
  results.forEach((result, index) => {
    if (result.status === 'fulfilled') loaded.push(result.value);
    else errors.push(`${listed[index].modelId}: ${result.reason instanceof Error ? result.reason.message : String(result.reason)}`);
  });
  if (errors.length > 0) {
    for (const model of loaded) model.dispose();
    throw new Error(`unit models: ${errors.join('; ')}`);
  }

  const vehicles = new Map<number, LoadedModel>();
  const infantry = new Map<number, LoadedModel>();
  const structures = new Map<string, LoadedModel>();
  listed.forEach(({ typeId, drawer }, index) => {
    if (drawer.part === 'structure') structures.set(typeId, loaded[index]);
    else (drawer.part === 'vehicle' ? vehicles : infantry).set(drawer.kind, loaded[index]);
  });
  return {
    vehicles,
    infantry,
    structures,
    dispose() {
      for (const model of loaded) model.dispose();
    },
  };
}

/**
 * The lines of a unit model table (UNIT_MODEL_IDS), in table order, with what draws each unit type. Throws for a type
 * id that is not in `unitTypes`, for a type that no part can draw with a model, and for two unit types drawn as the same
 * kind. The table is a parameter so that tests can give a bad one.
 */
export function listedModels(table: Readonly<Record<string, string>>, unitTypes: readonly UnitTypeDef[]): Listed[] {
  const listed: Listed[] = [];
  for (const [typeId, modelId] of Object.entries(table)) {
    const type = unitTypes.find((unitType) => unitType.id === typeId);
    if (type === undefined) throw new Error(`unit models: "${typeId}" (model ${modelId}) is not a unit type of the match`);
    listed.push({ typeId, modelId, drawer: drawerOf(type, modelId, listed) });
  }
  return listed;
}

function drawerOf(type: UnitTypeDef, modelId: string, listed: readonly Listed[]): Drawer {
  if (type.structure !== undefined) return { part: 'structure' };
  const kind = kindOfTypeId(type.id);
  const part = kind === undefined ? null : partOfKind(kind);
  if (kind === undefined || part === null) {
    throw new Error(`unit models: "${type.id}" (model ${modelId}) is not a vehicle, a soldier or a structure; only those can be drawn by a model`);
  }
  const other = listed.find(({ drawer }) => drawer.part === part && drawer.kind === kind);
  if (other !== undefined) throw new Error(`unit models: "${type.id}" and "${other.typeId}" are drawn as the same kind; give a model to one of them`);
  return { part, kind };
}

/** The part that draws a feed kind with a model, or null for a kind that no part can draw with a model. */
function partOfKind(kind: number): 'vehicle' | 'infantry' | null {
  if (VEHICLE_KINDS.includes(kind)) return 'vehicle';
  if (INFANTRY_KINDS.includes(kind)) return 'infantry';
  return null;
}

function manifestEntry(models: readonly ManifestModel[], { typeId, modelId, drawer }: Listed): ManifestModel {
  const entry = models.find((model) => model.id === modelId);
  if (entry === undefined) throw new Error(`unit models: model "${modelId}" for "${typeId}" is not in the manifest`);
  const kind = MODEL_KIND_OF_PART[drawer.part];
  if (entry.kind !== kind) throw new Error(`unit models: model "${modelId}" for "${typeId}" has kind "${entry.kind}" in the manifest, not "${kind}"`);
  if (drawer.part === 'infantry') {
    const missing = INFANTRY_CLIPS.filter((name) => entry.animations[name] === null);
    if (missing.length > 0) {
      throw new Error(`unit models: model "${modelId}" for "${typeId}" names no clip for ${missing.join(', ')} in the manifest; a soldier needs ${INFANTRY_CLIPS.join(', ')}`);
    }
  }
  return entry;
}
