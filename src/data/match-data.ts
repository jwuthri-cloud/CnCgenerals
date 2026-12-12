// Type definitions of the match (docs/spike/match-spec.md, section 5): one set of
// types for both players, with structures, a harvester and build blocks.
// The raw data names other types by id; validation turns ids into type indices
// and returns the shape the simulation takes. The numbers are spike placeholders.

import type { BuildDef, HarvesterDef, StructureDef, UnitTypeDef } from '../sim/index.ts';
import {
  MAX_DISTANCE,
  MAX_HP,
  MAX_RADIUS,
  MAX_SPEED,
  RAW_UNIT_DATA,
  TILE,
  type UnitData,
  expectInteger,
  expectName,
  expectNameIndex,
  expectNonEmptyArray,
  expectRecord,
  expectUniqueNames,
  fail,
  validateArmorTable,
  validateWeapon,
} from './index.ts';

const HALF_TILE = TILE >> 1;

const MAX_FOOTPRINT = 8;
const MAX_COST = 1_000_000;
const MAX_BUILD_TICKS = 100_000;
const MAX_CAPACITY = 1_000_000;
const MAX_GATHER_TICKS = 100_000;
const MAX_START_CREDITS = 1_000_000_000;
const MAX_UNITS_CAP = 10_000;

const DATA_KEYS = ['damageTypes', 'armorClasses', 'armorTable', 'unitTypes', 'start'] as const;
const UNIT_KEYS = [
  'id',
  'armorClass',
  'maxHp',
  'radius',
  'speed',
  'sight',
  'weapon',
  'structure',
  'harvester',
  'build',
] as const;
const STRUCTURE_KEYS = ['footprint', 'dropOff', 'produces'] as const;
const HARVESTER_KEYS = ['capacity', 'gatherTicks'] as const;
const BUILD_KEYS = ['cost', 'ticks', 'requires'] as const;
const START_KEYS = ['credits', 'maxUnitsPerPlayer', 'structure', 'harvester', 'harvesterCount'] as const;

/** How each player starts a match. Type fields are type indices. */
export type MatchStart = {
  credits: number;
  maxUnitsPerPlayer: number;
  structure: number; // one complete structure of this type at the player's start tile
  harvester: number; // harvesterCount units of this type next to it
  harvesterCount: number;
};

export type MatchData = UnitData & { start: MatchStart };

/** A combat unit of src/data/index.ts with its values unchanged, ready for a build block. */
function combatUnit(id: string) {
  const unit = RAW_UNIT_DATA.unitTypes.find((entry) => entry.id === id);
  if (unit === undefined) throw new Error(`match data: no combat unit ${JSON.stringify(id)} in RAW_UNIT_DATA`);
  return { ...unit, structure: null, harvester: null };
}

export const RAW_MATCH_DATA = {
  damageTypes: RAW_UNIT_DATA.damageTypes,
  armorClasses: RAW_UNIT_DATA.armorClasses,
  armorTable: RAW_UNIT_DATA.armorTable,
  unitTypes: [
    {
      id: 'headquarters',
      armorClass: 'structure',
      maxHp: 3000,
      radius: 4 * HALF_TILE,
      speed: 0,
      sight: 8 * TILE,
      weapon: null,
      structure: { footprint: 4, dropOff: true, produces: ['harvester'] },
      harvester: null,
      build: { cost: 3000, ticks: 1800, requires: [] },
    },
    {
      id: 'barracks',
      armorClass: 'structure',
      maxHp: 1200,
      radius: 3 * HALF_TILE,
      speed: 0,
      sight: 6 * TILE,
      weapon: null,
      structure: { footprint: 3, dropOff: false, produces: ['infantry_rifle', 'infantry_rocket'] },
      harvester: null,
      build: { cost: 500, ticks: 450, requires: ['headquarters'] },
    },
    {
      id: 'factory',
      armorClass: 'structure',
      maxHp: 1800,
      radius: 3 * HALF_TILE,
      speed: 0,
      sight: 6 * TILE,
      weapon: null,
      structure: { footprint: 3, dropOff: false, produces: ['vehicle_scout', 'vehicle_tank'] },
      harvester: null,
      build: { cost: 1200, ticks: 750, requires: ['barracks'] },
    },
    {
      id: 'harvester',
      armorClass: 'light',
      maxHp: 300,
      radius: HALF_TILE,
      speed: 72,
      sight: 5 * TILE,
      weapon: null,
      structure: null,
      harvester: { capacity: 250, gatherTicks: 90 },
      build: { cost: 500, ticks: 300, requires: [] },
    },
    { ...combatUnit('infantry_rifle'), build: { cost: 100, ticks: 150, requires: [] } },
    { ...combatUnit('infantry_rocket'), build: { cost: 200, ticks: 210, requires: [] } },
    { ...combatUnit('vehicle_scout'), build: { cost: 400, ticks: 300, requires: [] } },
    { ...combatUnit('vehicle_tank'), build: { cost: 800, ticks: 450, requires: [] } },
  ],
  start: {
    credits: 2500,
    maxUnitsPerPlayer: 80,
    structure: 'headquarters',
    harvester: 'harvester',
    harvesterCount: 2,
  },
};

function expectBoolean(value: unknown, path: string): boolean {
  if (typeof value !== 'boolean') fail(path, `expected a boolean, got ${typeof value}`);
  return value;
}

/** A possibly empty list of distinct type ids, turned into type indices. */
function expectTypeIdList(value: unknown, path: string, typeIds: readonly string[]): number[] {
  if (!Array.isArray(value)) fail(path, `expected an array, got ${value === null ? 'null' : typeof value}`);
  const indices = value.map((entry, i) => expectNameIndex(entry, `${path}[${i}]`, typeIds));
  indices.forEach((index, i) => {
    if (indices.indexOf(index) !== i) fail(`${path}[${i}]`, `duplicate id ${JSON.stringify(typeIds[index])}`);
  });
  return indices;
}

function validateStructure(value: unknown, path: string, typeIds: readonly string[]): StructureDef | null {
  if (value === null) return null;
  const structure = expectRecord(value, path, STRUCTURE_KEYS);
  return {
    footprint: expectInteger(structure.footprint, `${path}.footprint`, 1, MAX_FOOTPRINT),
    dropOff: expectBoolean(structure.dropOff, `${path}.dropOff`),
    produces: expectTypeIdList(structure.produces, `${path}.produces`, typeIds),
  };
}

function validateHarvester(value: unknown, path: string): HarvesterDef | null {
  if (value === null) return null;
  const harvester = expectRecord(value, path, HARVESTER_KEYS);
  return {
    capacity: expectInteger(harvester.capacity, `${path}.capacity`, 1, MAX_CAPACITY),
    gatherTicks: expectInteger(harvester.gatherTicks, `${path}.gatherTicks`, 1, MAX_GATHER_TICKS),
  };
}

function validateBuild(value: unknown, path: string, typeIds: readonly string[]): BuildDef | null {
  if (value === null) return null;
  const build = expectRecord(value, path, BUILD_KEYS);
  return {
    cost: expectInteger(build.cost, `${path}.cost`, 0, MAX_COST),
    ticks: expectInteger(build.ticks, `${path}.ticks`, 1, MAX_BUILD_TICKS),
    requires: expectTypeIdList(build.requires, `${path}.requires`, typeIds),
  };
}

/** A structure's radius is half its footprint side, so that range to its edge works. */
function expectRadius(value: unknown, path: string, structure: StructureDef | null): number {
  if (structure === null) return expectInteger(value, path, 1, MAX_RADIUS);
  const radius = structure.footprint * HALF_TILE;
  if (value !== radius) fail(path, `a structure with footprint ${structure.footprint} needs radius ${radius}, got ${String(value)}`);
  return radius;
}

function expectSpeed(value: unknown, path: string, structure: StructureDef | null): number {
  if (structure === null) return expectInteger(value, path, 1, MAX_SPEED);
  if (value !== 0) fail(path, `a structure needs speed 0, got ${String(value)}`);
  return 0;
}

type TypeNames = { damageTypes: readonly string[]; armorClasses: readonly string[]; typeIds: readonly string[] };

function validateMatchUnitType(value: unknown, path: string, names: TypeNames): UnitTypeDef {
  const unit = expectRecord(value, path, UNIT_KEYS);
  const structure = validateStructure(unit.structure, `${path}.structure`, names.typeIds);
  const harvester = validateHarvester(unit.harvester, `${path}.harvester`);
  const build = validateBuild(unit.build, `${path}.build`, names.typeIds);
  const unitType: UnitTypeDef = {
    id: expectName(unit.id, `${path}.id`),
    armorClass: expectNameIndex(unit.armorClass, `${path}.armorClass`, names.armorClasses),
    maxHp: expectInteger(unit.maxHp, `${path}.maxHp`, 1, MAX_HP),
    radius: expectRadius(unit.radius, `${path}.radius`, structure),
    speed: expectSpeed(unit.speed, `${path}.speed`, structure),
    sight: expectInteger(unit.sight, `${path}.sight`, 1, MAX_DISTANCE),
    weapon: validateWeapon(unit.weapon, `${path}.weapon`, names.damageTypes, names.armorClasses),
  };
  if (unitType.weapon !== null && unitType.weapon.range > unitType.sight) {
    fail(`${path}.weapon.range`, `range ${unitType.weapon.range} exceeds sight ${unitType.sight}`);
  }
  if (harvester !== null) {
    if (structure !== null) fail(`${path}.harvester`, 'a structure cannot be a harvester');
    if (unitType.weapon !== null) fail(`${path}.harvester`, 'a harvester cannot have a weapon');
  }
  // The simulation treats a missing optional block and an absent field alike.
  if (structure !== null) unitType.structure = structure;
  if (harvester !== null) unitType.harvester = harvester;
  if (build !== null) unitType.build = build;
  return unitType;
}

/** Ids of the unit types, read before full validation so that types can name each other. */
function readTypeIds(entries: readonly unknown[]): string[] {
  const ids = entries.map((entry, i) => expectName(expectRecord(entry, `unitTypes[${i}]`, UNIT_KEYS).id, `unitTypes[${i}].id`));
  ids.forEach((id, i) => {
    if (ids.indexOf(id) !== i) fail(`unitTypes[${i}].id`, `duplicate id ${JSON.stringify(id)}`);
  });
  return ids;
}

function checkTypeReferences(unitTypes: readonly UnitTypeDef[]): void {
  unitTypes.forEach((unitType, i) => {
    unitType.structure?.produces.forEach((target, j) => {
      const path = `unitTypes[${i}].structure.produces[${j}]`;
      if (unitTypes[target].structure !== undefined) fail(path, `${unitTypes[target].id} is a structure`);
      if (unitTypes[target].build === undefined) fail(path, `${unitTypes[target].id} has no build block`);
    });
    unitType.build?.requires.forEach((target, j) => {
      if (unitTypes[target].structure === undefined) {
        fail(`unitTypes[${i}].build.requires[${j}]`, `${unitTypes[target].id} is not a structure`);
      }
    });
  });
}

function validateStart(value: unknown, unitTypes: readonly UnitTypeDef[]): MatchStart {
  const start = expectRecord(value, 'start', START_KEYS);
  const typeIds = unitTypes.map((unitType) => unitType.id);
  const maxUnitsPerPlayer = expectInteger(start.maxUnitsPerPlayer, 'start.maxUnitsPerPlayer', 1, MAX_UNITS_CAP);
  const result: MatchStart = {
    credits: expectInteger(start.credits, 'start.credits', 0, MAX_START_CREDITS),
    maxUnitsPerPlayer,
    structure: expectNameIndex(start.structure, 'start.structure', typeIds),
    harvester: expectNameIndex(start.harvester, 'start.harvester', typeIds),
    harvesterCount: expectInteger(start.harvesterCount, 'start.harvesterCount', 0, maxUnitsPerPlayer),
  };
  if (unitTypes[result.structure].structure === undefined) {
    fail('start.structure', `${typeIds[result.structure]} is not a structure`);
  }
  if (unitTypes[result.harvester].harvester === undefined) {
    fail('start.harvester', `${typeIds[result.harvester]} is not a harvester`);
  }
  return result;
}

export function validateMatchData(raw: unknown): MatchData {
  const data = expectRecord(raw, 'root', DATA_KEYS);
  const damageTypes = expectUniqueNames(data.damageTypes, 'damageTypes');
  const armorClasses = expectUniqueNames(data.armorClasses, 'armorClasses');
  const armorTable = validateArmorTable(data.armorTable, damageTypes, armorClasses);
  const entries = expectNonEmptyArray(data.unitTypes, 'unitTypes');
  const names: TypeNames = { damageTypes, armorClasses, typeIds: readTypeIds(entries) };
  const unitTypes = entries.map((entry, i) => validateMatchUnitType(entry, `unitTypes[${i}]`, names));
  checkTypeReferences(unitTypes);
  const start = validateStart(data.start, unitTypes);
  return { damageTypes, armorClasses, armorTable, unitTypes, start };
}

export const MATCH_DATA: MatchData = validateMatchData(RAW_MATCH_DATA);
export const MATCH_UNIT_TYPES = MATCH_DATA.unitTypes;
export const MATCH_ARMOR_TABLE = MATCH_DATA.armorTable;
export const MATCH_START = MATCH_DATA.start;

export function matchTypeIndex(id: string): number {
  const index = MATCH_UNIT_TYPES.findIndex((unitType) => unitType.id === id);
  if (index < 0) throw new Error(`unknown match type id ${JSON.stringify(id)}`);
  return index;
}
