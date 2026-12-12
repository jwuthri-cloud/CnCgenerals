// Input validation for createWorld. Invalid input throws; nothing is repaired.
import {
  FP_ONE,
  MAX_BUILD_COST,
  MAX_BUILD_TICKS,
  MAX_ENTITIES_LIMIT,
  MAX_FOOTPRINT,
  MAX_GATHER_TICKS,
  MAX_HARVEST_CAPACITY,
  MAX_MAP_SIDE,
  MAX_PLAYERS,
  MAX_RADIUS,
  MAX_RESOURCE_AMOUNT,
  MAX_RESOURCE_NODES,
  MAX_SPEED,
  MAX_START_CREDITS,
} from './constants.ts';
import type { BuildDef, HarvesterDef, MapData, ResourceNode, SimConfig, StructureDef, UnitTypeDef, WeaponDef } from './types.ts';

const INT32_MAX = 2147483647;
const UINT32_MAX = 4294967295;

export function requireInt(value: unknown, min: number, max: number, label: string): number {
  if (typeof value !== 'number' || !Number.isInteger(value) || value < min || value > max) {
    throw new Error(`${label} must be an integer in [${min}, ${max}], got ${String(value)}`);
  }
  return value;
}

export function validateConfig(config: SimConfig): void {
  if (typeof config !== 'object' || config === null) throw new Error('config must be an object');
  requireInt(config.seed, 0, UINT32_MAX, 'config.seed');
  validateMap(config.map);
  const armorClasses = validateArmorTable(config.armorTable);
  validateUnitTypes(config.unitTypes, config.armorTable.length, armorClasses);
  validatePlayerTeams(config.playerTeams);
  if (config.maxEntities !== undefined) {
    requireInt(config.maxEntities, 1, MAX_ENTITIES_LIMIT, 'config.maxEntities');
  }
  if (config.resources !== undefined) validateResources(config.resources, config.map);
  if (config.startCredits !== undefined) requireInt(config.startCredits, 0, MAX_START_CREDITS, 'config.startCredits');
  if (config.maxUnitsPerPlayer !== undefined) {
    requireInt(config.maxUnitsPerPlayer, 1, MAX_ENTITIES_LIMIT, 'config.maxUnitsPerPlayer');
  }
}

function validateMap(map: MapData): void {
  if (typeof map !== 'object' || map === null) throw new Error('config.map must be an object');
  requireInt(map.width, 1, MAX_MAP_SIDE, 'config.map.width');
  requireInt(map.height, 1, MAX_MAP_SIDE, 'config.map.height');
  if (!(map.passable instanceof Uint8Array)) throw new Error('config.map.passable must be a Uint8Array');
  const tiles = map.width * map.height;
  if (map.passable.length !== tiles) {
    throw new Error(`config.map.passable has length ${map.passable.length}, expected ${tiles}`);
  }
  let passableCount = 0;
  for (let i = 0; i < tiles; i++) {
    const value = map.passable[i];
    if (value > 1) throw new Error(`config.map.passable[${i}] must be 0 or 1, got ${value}`);
    passableCount += value;
  }
  if (passableCount === 0) throw new Error('config.map has no passable tile');
}

const MAX_ARMOR_CLASSES = 30;

/** Returns the number of armor classes (columns). */
function validateArmorTable(table: readonly (readonly number[])[]): number {
  if (!Array.isArray(table) || table.length === 0) {
    throw new Error('config.armorTable must be a non-empty array of rows');
  }
  // At most 30 armor classes: a weapon's target mask holds one bit per class.
  if (!Array.isArray(table[0]) || table[0].length === 0 || table[0].length > MAX_ARMOR_CLASSES) {
    throw new Error(`config.armorTable[0] must be an array of 1 to ${MAX_ARMOR_CLASSES} percent values`);
  }
  const columns = table[0].length;
  for (let row = 0; row < table.length; row++) {
    if (!Array.isArray(table[row]) || table[row].length !== columns) {
      throw new Error(`config.armorTable[${row}] must have ${columns} entries`);
    }
    for (let col = 0; col < columns; col++) {
      requireInt(table[row][col], 0, 100000, `config.armorTable[${row}][${col}]`);
    }
  }
  return columns;
}

function validateUnitTypes(types: readonly UnitTypeDef[], damageTypes: number, armorClasses: number): void {
  if (!Array.isArray(types) || types.length === 0 || types.length > 65535) {
    throw new Error('config.unitTypes must be an array of 1 to 65535 unit types');
  }
  for (let i = 0; i < types.length; i++) {
    const type = types[i];
    const label = `config.unitTypes[${i}]`;
    if (typeof type !== 'object' || type === null) throw new Error(`${label} must be an object`);
    if (typeof type.id !== 'string' || type.id.length === 0) throw new Error(`${label}.id must be a non-empty string`);
    for (let j = 0; j < i; j++) {
      if (types[j].id === type.id) throw new Error(`${label}.id "${type.id}" is not unique`);
    }
    requireInt(type.armorClass, 0, armorClasses - 1, `${label}.armorClass`);
    requireInt(type.maxHp, 1, INT32_MAX, `${label}.maxHp`);
    requireInt(type.radius, 1, MAX_RADIUS, `${label}.radius`);
    requireInt(type.sight, 0, MAX_MAP_SIDE << 10, `${label}.sight`);
    if (type.weapon !== null) validateWeapon(type.weapon, damageTypes, armorClasses, `${label}.weapon`);
    if (type.structure !== undefined) {
      validateStructure(type, type.structure, label);
    } else {
      requireInt(type.speed, 1, MAX_SPEED, `${label}.speed`);
    }
    if (type.harvester !== undefined) validateHarvester(type, type.harvester, label);
    if (type.build !== undefined) validateBuild(type.build, `${label}.build`);
  }
  // Cross-references need the structure flag of every type.
  for (let i = 0; i < types.length; i++) {
    const { structure, build } = types[i];
    if (structure !== undefined) validateProduces(types, structure.produces, `config.unitTypes[${i}].structure.produces`);
    if (build !== undefined) validateRequires(types, build.requires, `config.unitTypes[${i}].build.requires`);
  }
}

function requireObject(value: unknown, label: string): void {
  if (typeof value !== 'object' || value === null) throw new Error(`${label} must be an object`);
}

function requireIndexList(value: unknown, label: string): readonly unknown[] {
  if (!Array.isArray(value)) throw new Error(`${label} must be an array of type indices`);
  return value;
}

/** A structure: footprint 1 to MAX_FOOTPRINT tiles, speed 0, radius of half the footprint side. */
function validateStructure(type: UnitTypeDef, structure: StructureDef, label: string): void {
  requireObject(structure, `${label}.structure`);
  const footprint = requireInt(structure.footprint, 1, MAX_FOOTPRINT, `${label}.structure.footprint`);
  if (typeof structure.dropOff !== 'boolean') throw new Error(`${label}.structure.dropOff must be a boolean`);
  requireInt(type.speed, 0, 0, `${label}.speed (a structure does not move)`);
  const radius = (footprint * FP_ONE) >> 1;
  requireInt(type.radius, radius, radius, `${label}.radius (footprint * 512 for a structure)`);
}

function validateHarvester(type: UnitTypeDef, harvester: HarvesterDef, label: string): void {
  requireObject(harvester, `${label}.harvester`);
  if (type.weapon !== null) throw new Error(`${label}: a harvester has no weapon`);
  if (type.structure !== undefined) throw new Error(`${label}: a harvester is not a structure`);
  requireInt(harvester.capacity, 1, MAX_HARVEST_CAPACITY, `${label}.harvester.capacity`);
  requireInt(harvester.gatherTicks, 1, MAX_GATHER_TICKS, `${label}.harvester.gatherTicks`);
}

function validateBuild(build: BuildDef, label: string): void {
  requireObject(build, label);
  requireInt(build.cost, 0, MAX_BUILD_COST, `${label}.cost`);
  requireInt(build.ticks, 1, MAX_BUILD_TICKS, `${label}.ticks`);
  requireIndexList(build.requires, `${label}.requires`);
}

/** Indices of types that are not structures and have a build block, each listed once. */
function validateProduces(types: readonly UnitTypeDef[], produces: readonly number[], label: string): void {
  const list = requireIndexList(produces, label);
  list.forEach((value, k) => {
    const index = requireInt(value, 0, types.length - 1, `${label}[${k}]`);
    if (types[index].structure !== undefined) throw new Error(`${label}[${k}]: type ${index} is a structure`);
    if (types[index].build === undefined) throw new Error(`${label}[${k}]: type ${index} has no build block`);
    if (list.indexOf(value) !== k) throw new Error(`${label} lists type ${index} twice`);
  });
}

/** Indices of structure types, each listed once. */
function validateRequires(types: readonly UnitTypeDef[], requires: readonly number[], label: string): void {
  const list = requireIndexList(requires, label);
  list.forEach((value, k) => {
    const index = requireInt(value, 0, types.length - 1, `${label}[${k}]`);
    if (types[index].structure === undefined) throw new Error(`${label}[${k}]: type ${index} is not a structure`);
    if (list.indexOf(value) !== k) throw new Error(`${label} lists type ${index} twice`);
  });
}

/** At most MAX_RESOURCE_NODES nodes, on passable tiles of the map, amount at least 1, one per tile. */
function validateResources(resources: readonly ResourceNode[], map: MapData): void {
  if (!Array.isArray(resources) || resources.length > MAX_RESOURCE_NODES) {
    throw new Error(`config.resources must be an array of at most ${MAX_RESOURCE_NODES} nodes`);
  }
  const used = new Uint8Array(map.width * map.height);
  resources.forEach((node, n) => {
    const label = `config.resources[${n}]`;
    requireObject(node, label);
    const tileX = requireInt(node.tileX, 0, map.width - 1, `${label}.tileX`);
    const tileY = requireInt(node.tileY, 0, map.height - 1, `${label}.tileY`);
    requireInt(node.amount, 1, MAX_RESOURCE_AMOUNT, `${label}.amount`);
    const tile = tileY * map.width + tileX;
    if (map.passable[tile] !== 1) throw new Error(`${label} is on the impassable tile (${tileX}, ${tileY})`);
    if (used[tile] === 1) throw new Error(`${label} shares the tile (${tileX}, ${tileY}) with another node`);
    used[tile] = 1;
  });
}

function validateWeapon(weapon: WeaponDef, damageTypes: number, armorClasses: number, label: string): void {
  if (typeof weapon !== 'object' || weapon === null) throw new Error(`${label} must be an object or null`);
  requireInt(weapon.damage, 0, 1000000, `${label}.damage`);
  requireInt(weapon.damageType, 0, damageTypes - 1, `${label}.damageType`);
  requireInt(weapon.targets, 1, (1 << armorClasses) - 1, `${label}.targets`);
  requireInt(weapon.range, 1, MAX_MAP_SIDE << 10, `${label}.range`);
  requireInt(weapon.cooldownTicks, 1, 65535, `${label}.cooldownTicks`);
}

function validatePlayerTeams(teams: readonly number[]): void {
  if (!Array.isArray(teams) || teams.length === 0 || teams.length > MAX_PLAYERS) {
    throw new Error(`config.playerTeams must list 1 to ${MAX_PLAYERS} players`);
  }
  for (let i = 0; i < teams.length; i++) requireInt(teams[i], 0, 255, `config.playerTeams[${i}]`);
}
