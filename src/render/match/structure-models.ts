// Built-in structure models, made in code from boxes and cylinders. Model space: centred on the footprint centre,
// y = 0 at the top of the base slab, the side facing the default camera (-z) is the front.
// STRUCTURE_MODELS is the one place that picks a model per type id; real models replace entries here later.
import type { VertexData } from '@babylonjs/core/Meshes/mesh.vertexData.js';
import { box, cylinder, mergeShapes, type Rgb } from '../units/shapes.ts';
import { MATCH_FACTIONS, MATCH_UNIT_TYPES } from '../../data/match-data.ts';

export type StructureModel = {
  /** Footprint side in tiles that the model is made for. */
  readonly footprint: number;
  /** Painted in greys that shade the owner's team colour. */
  readonly team: VertexData;
  readonly neutral: VertexData;
  /** Top of the highest part above the slab, in world units. */
  readonly height: number;
};

const TEAM_LIGHT: Rgb = [1, 1, 1];
const TEAM_MID: Rgb = [0.86, 0.86, 0.86];
const TEAM_SHADE: Rgb = [0.72, 0.72, 0.72];
const CONCRETE: Rgb = [0.55, 0.53, 0.5];
const ROOF: Rgb = [0.3, 0.31, 0.33];
const DARK: Rgb = [0.12, 0.12, 0.13];
const STEEL: Rgb = [0.24, 0.24, 0.26];
const GLASS: Rgb = [0.18, 0.26, 0.36];
const DISH: Rgb = [0.78, 0.79, 0.8];
const HAZARD: Rgb = [0.86, 0.7, 0.16];

/** Command centre: a broad block with a corner tower, a radar dish, an antenna and concrete corner piers. */
function buildHeadquarters(): StructureModel {
  const piers = [-1.55, 1.55].flatMap((x) => [-1.55, 1.55].map((z) => box(0.42, 1.05, 0.42, CONCRETE, { at: [x, 0.52, z] })));
  return {
    footprint: 4,
    team: mergeShapes([
      box(3.1, 0.9, 3.1, TEAM_MID, { at: [0, 0.45, 0] }),
      box(1.3, 1.1, 1.3, TEAM_LIGHT, { at: [-0.75, 1.55, 0.75] }),
      box(1.0, 0.12, 0.5, TEAM_SHADE, { at: [0.6, 1.02, -1.0] }),
    ]),
    neutral: mergeShapes([
      ...piers,
      box(3.2, 0.1, 3.2, ROOF, { at: [0, 0.95, 0] }),
      box(1.34, 0.2, 1.34, GLASS, { at: [-0.75, 1.8, 0.75] }),
      box(1.4, 0.08, 1.4, ROOF, { at: [-0.75, 2.14, 0.75] }),
      cylinder(0.06, 1.1, 6, 'y', STEEL, { at: [-0.95, 2.7, 0.95] }),
      cylinder(0.16, 0.4, 8, 'y', STEEL, { at: [0.8, 1.2, 0.8] }),
      cylinder(1.1, 0.08, 16, 'y', DISH, { at: [0.8, 1.45, 0.8], rotate: [0.5, 0, 0.3] }),
      box(1.2, 0.6, 0.06, DARK, { at: [0, 0.3, -1.56] }),
    ]),
    height: 3.25,
  };
}

/** Infantry hall: a long hall with a pitched roof, a door on the front yard and a flag pole. */
function buildBarracks(): StructureModel {
  return {
    footprint: 3,
    team: mergeShapes([
      box(2.5, 0.7, 1.5, TEAM_MID, { at: [0, 0.35, 0.45] }),
      // Pitched roof: a positive rotation around X lowers the +z edge, so the front plank turns the other way.
      box(2.6, 0.08, 0.92, TEAM_LIGHT, { at: [0, 0.94, 0.06], rotate: [-0.55, 0, 0] }),
      box(2.6, 0.08, 0.92, TEAM_LIGHT, { at: [0, 0.94, 0.84], rotate: [0.55, 0, 0] }),
      box(0.5, 0.3, 0.03, TEAM_LIGHT, { at: [-0.86, 1.45, -1.1] }),
    ]),
    neutral: mergeShapes([
      box(0.6, 0.48, 0.06, DARK, { at: [0, 0.24, -0.31] }),
      box(2.6, 0.04, 0.9, CONCRETE, { at: [0, 0.02, -0.86] }),
      box(0.9, 0.22, 0.3, CONCRETE, { at: [0.8, 0.11, -1.1] }),
      box(0.12, 0.3, 1.45, ROOF, { at: [-1.25, 0.15, 0.45] }),
      cylinder(0.06, 1.65, 6, 'y', STEEL, { at: [-1.12, 0.82, -1.1] }),
    ]),
    height: 1.65,
  };
}

/** Vehicle works: a tall hangar with a wide striped door, two smoke stacks and a crane. */
function buildFactory(): StructureModel {
  return {
    footprint: 3,
    team: mergeShapes([
      box(2.4, 1.05, 2.1, TEAM_MID, { at: [0.1, 0.52, 0.2] }),
      box(2.5, 0.12, 0.32, TEAM_LIGHT, { at: [0.1, 1.15, 0.2] }),
      box(0.5, 0.6, 0.5, TEAM_SHADE, { at: [-0.95, 0.3, -0.9] }),
    ]),
    neutral: mergeShapes([
      box(2.5, 0.1, 2.2, ROOF, { at: [0.1, 1.08, 0.2] }),
      box(1.4, 0.8, 0.06, DARK, { at: [0.25, 0.4, -0.86] }),
      box(1.5, 0.1, 0.07, HAZARD, { at: [0.25, 0.86, -0.87] }),
      cylinder(0.32, 1.1, 10, 'y', STEEL, { at: [-0.75, 1.6, 0.95] }),
      cylinder(0.24, 0.8, 10, 'y', STEEL, { at: [-0.25, 1.45, 1.0] }),
      box(0.1, 1.5, 0.1, STEEL, { at: [1.3, 0.75, -1.2] }),
      box(1.1, 0.08, 0.08, STEEL, { at: [0.8, 1.5, -1.2] }),
    ]),
    height: 2.15,
  };
}

/** Power structure: squat tanks on a pad, with a stack; `footprint` 2 or 3. */
function buildPower(footprint: number): StructureModel {
  const s = footprint / 2;
  return {
    footprint,
    team: mergeShapes([box(1.5 * s, 0.5, 1.5 * s, TEAM_MID, { at: [0, 0.25, 0] })]),
    neutral: mergeShapes([
      cylinder(0.32 * s, 0.7, 12, 'y', STEEL, { at: [-0.4 * s, 0.85, -0.3 * s] }),
      cylinder(0.32 * s, 0.7, 12, 'y', STEEL, { at: [0.4 * s, 0.85, -0.3 * s] }),
      cylinder(0.12, 1.4, 8, 'y', CONCRETE, { at: [0.3 * s, 1.2, 0.45 * s] }),
      box(0.5 * s, 0.06, 0.3 * s, HAZARD, { at: [-0.3 * s, 0.53, 0.5 * s] }),
    ]),
    height: 1.9,
  };
}

/** Defence: a low round base with a turret and a barrel toward the front; `footprint` 2. */
function buildDefence(footprint: number): StructureModel {
  return {
    footprint,
    team: mergeShapes([cylinder(0.75, 0.5, 12, 'y', TEAM_MID, { at: [0, 0.25, 0] }), box(0.6, 0.35, 0.6, TEAM_LIGHT, { at: [0, 0.68, 0] })]),
    neutral: mergeShapes([box(0.12, 0.12, 0.9, DARK, { at: [0, 0.7, -0.7] }), box(1.7, 0.08, 1.7, CONCRETE, { at: [0, 0.04, 0] })]),
    height: 0.9,
  };
}

/**
 * Model builder per structure type id, by role: every faction's headquarters, infantry building
 * (first of its build order) and vehicle building (second) share one built-in shape, and so do its
 * power structure and its defence; the tech building looks like the vehicle building, the income
 * building like the power structure, the air building like the headquarters or the vehicle building.
 */
export const STRUCTURE_MODELS: Readonly<Record<string, () => StructureModel>> = Object.fromEntries(
  MATCH_FACTIONS.flatMap((faction) => {
    const entries: [string, () => StructureModel][] = [
      [MATCH_UNIT_TYPES[faction.startStructure].id, buildHeadquarters],
      [MATCH_UNIT_TYPES[faction.buildOrder[0]].id, buildBarracks],
      [MATCH_UNIT_TYPES[faction.buildOrder[1]].id, buildFactory],
    ];
    const power = MATCH_UNIT_TYPES[faction.powerSource];
    if (power?.structure !== undefined) entries.push([power.id, () => buildPower(power.structure?.footprint ?? 2)]);
    const defence = MATCH_UNIT_TYPES[faction.defence];
    if (defence?.structure !== undefined) entries.push([defence.id, () => buildDefence(defence.structure?.footprint ?? 2)]);
    // ponytail: the browser page reuses shapes for slice 6; the Unity build has the real slots.
    entries.push([MATCH_UNIT_TYPES[faction.tech].id, buildFactory]);
    const income = MATCH_UNIT_TYPES[faction.income];
    entries.push([income.id, () => buildPower(income.structure?.footprint ?? 3)]);
    // The air building (slice 8) ends the build order: the 4 x 4 ones look like the headquarters, the 3 x 3 like the factory.
    const air = MATCH_UNIT_TYPES[faction.buildOrder[faction.buildOrder.length - 1]];
    entries.push([air.id, air.structure?.footprint === 4 ? buildHeadquarters : buildFactory]);
    // Slice 10: the superweapon borrows the 4 x 4 command centre, the Iraq Forward Post the 2 x 2 power shape.
    entries.push([MATCH_UNIT_TYPES[faction.superweapon].id, buildHeadquarters]);
    for (const t of faction.buildOrder) {
      const def = MATCH_UNIT_TYPES[t];
      if (def.structure?.footprint === 2 && def.structure.produces.length === 0) entries.push([def.id, () => buildPower(2)]);
    }
    return entries;
  }),
);
