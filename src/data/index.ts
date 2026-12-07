// Unit types and the armor table for the spike, with strict validation.
// The raw data uses names (damage types, armor classes); validation turns them
// into the index-based shape that the simulation expects (UnitTypeDef).

import type { UnitTypeDef, WeaponDef } from '../sim/index.ts';

// Fixed-point units per tile. Equals FP_ONE in src/sim; kept here so that the
// data loads without the simulation. startScenario checks that both agree.
export const TILE = 1024;
const HALF_TILE = TILE >> 1;

export type UnitData = {
  damageTypes: readonly string[];
  armorClasses: readonly string[];
  armorTable: readonly (readonly number[])[]; // [damageType][armorClass] -> percent
  unitTypes: readonly UnitTypeDef[];
};

const NAME_PATTERN = /^[a-z][a-z0-9_]*$/;
const MAX_PERCENT = 1000;
export const MAX_HP = 1_000_000;
const MAX_DAMAGE = 1_000_000;
export const MAX_RADIUS = 2 * TILE;
export const MAX_SPEED = TILE; // more than one tile per tick would skip over tiles
export const MAX_DISTANCE = 32 * TILE; // sight and weapon range
const MAX_COOLDOWN_TICKS = 1800; // one minute at 30 ticks per second

const DATA_KEYS = ['damageTypes', 'armorClasses', 'armorTable', 'unitTypes'] as const;
const UNIT_KEYS = ['id', 'armorClass', 'maxHp', 'radius', 'speed', 'sight', 'weapon'] as const;
const WEAPON_KEYS = ['damage', 'damageType', 'range', 'cooldownTicks'] as const;

// Counter table: rifles shred infantry, rockets crack heavy armor,
// shells punish vehicles but splash poorly against spread-out infantry.
// The 'structure' class is reserved for buildings; no spike unit uses it yet.
export const RAW_UNIT_DATA = {
  damageTypes: ['bullet', 'rocket', 'shell'],
  armorClasses: ['infantry', 'light', 'heavy', 'structure'],
  armorTable: {
    bullet: { infantry: 150, light: 50, heavy: 25, structure: 25 },
    rocket: { infantry: 25, light: 100, heavy: 150, structure: 100 },
    shell: { infantry: 50, light: 150, heavy: 100, structure: 150 },
  },
  unitTypes: [
    {
      id: 'infantry_rifle',
      armorClass: 'infantry',
      maxHp: 100,
      radius: 256,
      speed: 48,
      sight: 6 * TILE,
      weapon: { damage: 12, damageType: 'bullet', range: 5 * TILE, cooldownTicks: 15 },
    },
    {
      id: 'infantry_rocket',
      armorClass: 'infantry',
      maxHp: 90,
      radius: 256,
      speed: 40,
      sight: 7 * TILE + HALF_TILE,
      weapon: { damage: 40, damageType: 'rocket', range: 6 * TILE + HALF_TILE, cooldownTicks: 45 },
    },
    {
      id: 'vehicle_scout',
      armorClass: 'light',
      maxHp: 160,
      radius: 448,
      speed: 140,
      sight: 6 * TILE,
      weapon: { damage: 6, damageType: 'bullet', range: 4 * TILE, cooldownTicks: 8 },
    },
    {
      id: 'vehicle_tank',
      armorClass: 'heavy',
      maxHp: 400,
      radius: 576,
      speed: 64,
      sight: 9 * TILE + HALF_TILE,
      weapon: { damage: 60, damageType: 'shell', range: 8 * TILE, cooldownTicks: 40 },
    },
  ],
};

type RawRecord = Record<string, unknown>;

function describe(value: unknown): string {
  if (value === null) return 'null';
  if (Array.isArray(value)) return 'an array';
  if (typeof value === 'string') return JSON.stringify(value);
  if (typeof value === 'number') return String(value);
  return typeof value;
}

export function fail(path: string, message: string): never {
  throw new Error(`invalid unit data at ${path}: ${message}`);
}

export function expectRecord(value: unknown, path: string, keys: readonly string[]): RawRecord {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    fail(path, `expected an object, got ${describe(value)}`);
  }
  const record = value as RawRecord;
  for (const key of Object.keys(record)) {
    if (!keys.includes(key)) fail(path, `unknown key "${key}"`);
  }
  for (const key of keys) {
    if (!Object.hasOwn(record, key)) fail(path, `missing key "${key}"`);
  }
  return record;
}

export function expectNonEmptyArray(value: unknown, path: string): readonly unknown[] {
  if (!Array.isArray(value)) fail(path, `expected an array, got ${describe(value)}`);
  if (value.length === 0) fail(path, 'expected at least one entry');
  return value;
}

export function expectInteger(value: unknown, path: string, min: number, max: number): number {
  if (typeof value !== 'number' || !Number.isSafeInteger(value)) {
    fail(path, `expected an integer, got ${describe(value)}`);
  }
  if (value < min || value > max) fail(path, `expected a value in [${min}, ${max}], got ${value}`);
  return value;
}

export function expectName(value: unknown, path: string): string {
  if (typeof value !== 'string' || !NAME_PATTERN.test(value)) {
    fail(path, `expected a lowercase name matching ${NAME_PATTERN}, got ${describe(value)}`);
  }
  return value;
}

export function expectUniqueNames(value: unknown, path: string): string[] {
  const names = expectNonEmptyArray(value, path).map((entry, i) => expectName(entry, `${path}[${i}]`));
  names.forEach((name, i) => {
    if (names.indexOf(name) !== i) fail(`${path}[${i}]`, `duplicate name ${JSON.stringify(name)}`);
  });
  return names;
}

export function expectNameIndex(value: unknown, path: string, names: readonly string[]): number {
  const name = expectName(value, path);
  const index = names.indexOf(name);
  if (index < 0) fail(path, `unknown name ${JSON.stringify(name)}; expected one of ${names.join(', ')}`);
  return index;
}

export function validateArmorTable(
  value: unknown,
  damageTypes: readonly string[],
  armorClasses: readonly string[],
): number[][] {
  const table = expectRecord(value, 'armorTable', damageTypes);
  return damageTypes.map((damageType) => {
    const rowPath = `armorTable.${damageType}`;
    const row = expectRecord(table[damageType], rowPath, armorClasses);
    return armorClasses.map((armorClass) =>
      expectInteger(row[armorClass], `${rowPath}.${armorClass}`, 0, MAX_PERCENT),
    );
  });
}

export function validateWeapon(value: unknown, path: string, damageTypes: readonly string[]): WeaponDef | null {
  if (value === null) return null;
  const weapon = expectRecord(value, path, WEAPON_KEYS);
  return {
    damage: expectInteger(weapon.damage, `${path}.damage`, 1, MAX_DAMAGE),
    damageType: expectNameIndex(weapon.damageType, `${path}.damageType`, damageTypes),
    range: expectInteger(weapon.range, `${path}.range`, 1, MAX_DISTANCE),
    cooldownTicks: expectInteger(weapon.cooldownTicks, `${path}.cooldownTicks`, 1, MAX_COOLDOWN_TICKS),
  };
}

function validateUnitType(
  value: unknown,
  path: string,
  damageTypes: readonly string[],
  armorClasses: readonly string[],
): UnitTypeDef {
  const unit = expectRecord(value, path, UNIT_KEYS);
  const unitType: UnitTypeDef = {
    id: expectName(unit.id, `${path}.id`),
    armorClass: expectNameIndex(unit.armorClass, `${path}.armorClass`, armorClasses),
    maxHp: expectInteger(unit.maxHp, `${path}.maxHp`, 1, MAX_HP),
    radius: expectInteger(unit.radius, `${path}.radius`, 1, MAX_RADIUS),
    speed: expectInteger(unit.speed, `${path}.speed`, 1, MAX_SPEED),
    sight: expectInteger(unit.sight, `${path}.sight`, 1, MAX_DISTANCE),
    weapon: validateWeapon(unit.weapon, `${path}.weapon`, damageTypes),
  };
  // Sight is also the acquire range, so a longer weapon range could never be used.
  if (unitType.weapon !== null && unitType.weapon.range > unitType.sight) {
    fail(`${path}.weapon.range`, `range ${unitType.weapon.range} exceeds sight ${unitType.sight}`);
  }
  return unitType;
}

export function validateUnitData(raw: unknown): UnitData {
  const data = expectRecord(raw, 'root', DATA_KEYS);
  const damageTypes = expectUniqueNames(data.damageTypes, 'damageTypes');
  const armorClasses = expectUniqueNames(data.armorClasses, 'armorClasses');
  const armorTable = validateArmorTable(data.armorTable, damageTypes, armorClasses);
  const unitTypes = expectNonEmptyArray(data.unitTypes, 'unitTypes').map((entry, i) =>
    validateUnitType(entry, `unitTypes[${i}]`, damageTypes, armorClasses),
  );
  unitTypes.forEach((unitType, i) => {
    if (unitTypes.findIndex((other) => other.id === unitType.id) !== i) {
      fail(`unitTypes[${i}].id`, `duplicate id ${JSON.stringify(unitType.id)}`);
    }
  });
  return { damageTypes, armorClasses, armorTable, unitTypes };
}

export const UNIT_DATA: UnitData = validateUnitData(RAW_UNIT_DATA);
export const DAMAGE_TYPES = UNIT_DATA.damageTypes;
export const ARMOR_CLASSES = UNIT_DATA.armorClasses;
export const ARMOR_TABLE = UNIT_DATA.armorTable;
export const UNIT_TYPES = UNIT_DATA.unitTypes;

export function unitTypeIndex(id: string): number {
  const index = UNIT_TYPES.findIndex((unitType) => unitType.id === id);
  if (index < 0) throw new Error(`unknown unit type id ${JSON.stringify(id)}`);
  return index;
}
