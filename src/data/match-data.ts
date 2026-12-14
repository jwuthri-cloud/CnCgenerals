// The match data (docs/design/milestone-1.md, section 5): the shared damage table of
// src/data/index.ts, the match constants, and the four faction files of src/data/factions/,
// which share one shape. Validation is strict: an unknown or missing key fails, and so does a
// type that no structure of its faction produces. The result is one list of unit types for the
// simulation (all factions, faction by faction, in file order), and per faction its mechanisms
// (as the simulation's FactionDef), its start types and the computer player's plan.

import type { AirDef, BuildDef, FactionDef, HarvesterDef, IncomeDef, PowerDef, RepairDef, StructureDef, SuperweaponDef, UnitTypeDef, UpgradeDef, UpgradeStat, WeaponDef } from '../sim/index.ts';
import { RAW_CHINA } from './factions/china.ts';
import { RAW_IRAQ } from './factions/iraq.ts';
import { RAW_SOVIET } from './factions/soviet.ts';
import { RAW_USA } from './factions/usa.ts';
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
  targetMask,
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
const MAX_WEIGHT = 100;
const MAX_TICKS = 100_000;
const MAX_POWER = 10_000;
const MAX_POWER_PERCENT = 1000;
const MAX_DEFENCES = 20;

const DATA_KEYS = ['damageTypes', 'armorClasses', 'armorTable', 'start', 'superweapons', 'ranks', 'factions'] as const;
// Player rank (section 3.4): the merit each rank needs, rank 1 first (0); each rank above 1 gives one command point.
const RANK_KEYS = ['merit'] as const;
const MAX_RANK_COUNT = 16;
const MAX_MERIT = 100_000_000;
// Rank powers (section 3.4). Each kind, aim and boost stat in the order of the simulation's POWER_*, POWER_AIM_* and BOOST_* constants.
const POWER_KEYS = ['id', 'name', 'text', 'rank', 'cooldownTicks', 'kind', 'aim', 'stat', 'amount', 'radius', 'durationTicks', 'delayTicks', 'damage', 'damageType', 'targets', 'units', 'count'] as const;
const POWER_KIND_NAMES = ['credits', 'strike', 'boost', 'spawn', 'scout', 'air_cover', 'jam', 'promote', 'smoke', 'heal'] as const;
const POWER_AIM_NAMES = ['none', 'any', 'known', 'units'] as const;
const BOOST_STAT_NAMES = ['speed', 'reach', 'production', 'harvest', 'raid', 'survey'] as const;
// Per kind: the fields it uses (others are 0, null or []), and its aims.
const POWER_KIND_FIELDS: Record<(typeof POWER_KIND_NAMES)[number], readonly string[]> = {
  credits: ['amount'],
  strike: ['radius', 'delayTicks', 'damage'],
  boost: ['stat', 'amount', 'durationTicks'],
  spawn: ['units'],
  scout: ['units', 'durationTicks'],
  air_cover: ['units', 'durationTicks'],
  jam: ['radius', 'durationTicks'],
  promote: ['count'],
  smoke: ['radius', 'durationTicks'],
  heal: ['amount', 'radius', 'durationTicks'],
};
const POWER_KIND_AIMS: Record<(typeof POWER_KIND_NAMES)[number], readonly string[]> = {
  credits: ['none'],
  strike: ['known', 'any'],
  boost: ['none'],
  spawn: ['none'],
  scout: ['known', 'any'],
  air_cover: ['known', 'any'],
  jam: ['known', 'any'],
  promote: ['units'],
  smoke: ['known', 'any'],
  heal: ['known', 'any'],
};
const MAX_POWER_COUNT = 8;
// Superweapons (section 3.6): the charge and warning shared by every faction, and each faction's effect.
const SUPERWEAPON_TIMING_KEYS = ['firstTicks', 'rechargeTicks', 'warningTicks'] as const;
const SUPERWEAPON_KEYS = ['structure', 'aim', 'shots', 'intervalTicks', 'damage', 'damageType', 'targets', 'radius', 'spread', 'units', 'anchors'] as const;
const SUPERWEAPON_AIMS = ['point', 'unit', 'reinforce'] as const;
const MAX_SHOTS = 1000;
const START_KEYS = ['credits', 'maxUnitsPerPlayer', 'harvesterCount'] as const;
const FACTION_KEYS = ['id', 'name', 'mechanisms', 'start', 'types', 'tech', 'upgrades', 'income', 'superweapon', 'powers', 'ai'] as const;
const UPGRADE_KEYS = ['id', 'name', 'text', 'cost', 'ticks', 'stat', 'amount', 'applies', 'to'] as const;
const UPGRADE_STATS: readonly UpgradeStat[] = ['max_hp', 'damage', 'speed', 'range', 'sight', 'power', 'harvest', 'repair_cap'];
// Which types an upgrade changes (section 3.3): named types, every unit, vehicles, vehicles and
// aircraft, units of named armour classes, types whose weapon has a named damage type, or the player.
const UPGRADE_APPLIES = ['types', 'units', 'vehicles', 'vehicles_and_aircraft', 'armor_classes', 'damage_types', 'player'] as const;
const INCOME_KEYS = ['structure', 'credits', 'perMinute', 'cap', 'bountyPercent', 'onSeep'] as const;
const AIR_CLASS = 'air';
const MAX_UPGRADE_AMOUNT = 1000;
const MAX_INCOME = 10_000;
const MECHANISM_KEYS = ['dropOff', 'productionLearning', 'fieldRepair', 'recoveryRefundPercent', 'contractsPercent', 'sharedLessons', 'hardeningPercent', 'power'] as const;
// The power model of a faction (section 2.1) and the keys of each.
const POWER_MODELS = ['grace', 'surplus', 'none', 'mobile'] as const;
const POWER_MODEL_KEYS: Record<(typeof POWER_MODELS)[number], readonly string[]> = {
  grace: ['model', 'graceTicks'],
  surplus: ['model', 'surplusPercent', 'speedPercent'],
  none: ['model'],
  mobile: ['model', 'unit', 'supply', 'parkTicks'],
};
const LEARNING_KEYS = ['everyUnits', 'percent', 'maxPercent'] as const;
const FIELD_REPAIR_KEYS = ['capPercent', 'delayTicks', 'percentPerSecond'] as const;
const SHARED_LESSONS_KEYS = ['percent', 'radius'] as const;
const FACTION_START_KEYS = ['structure', 'harvester'] as const;
const TYPE_KEYS = ['id', 'name', 'armorClass', 'maxHp', 'radius', 'speed', 'sight', 'weapon', 'structure', 'harvester', 'repair', 'air', 'build'] as const;
const WEAPON_KEYS = ['damage', 'damageType', 'targets', 'range', 'cooldownTicks', 'minRange', 'splash', 'indirect'] as const;
const BASE_WEAPON_KEYS = ['damage', 'damageType', 'targets', 'range', 'cooldownTicks'] as const;
const STRUCTURE_KEYS = ['footprint', 'dropOff', 'survival', 'produces', 'power', 'powered', 'pads'] as const;
// An aircraft (section 3.5): a helicopter, or a jet with a clip, a rearm time and, for a bomb run, the bomb spacing.
const AIR_KEYS = ['kind', 'clip', 'rearmTicks', 'runSpacing'] as const;
const AIR_KINDS = ['helicopter', 'jet'] as const;
const MAX_PADS = 16;
const MAX_CLIP = 100;
const HARVESTER_KEYS = ['capacity', 'gatherTicks'] as const;
const REPAIR_KEYS = ['range', 'hpPerSecond', 'targets'] as const;
const BUILD_KEYS = ['cost', 'ticks', 'requires'] as const;
const AI_KEYS = ['buildOrder', 'armyMix', 'power', 'defence', 'defenceCount', 'upgrades', 'incomeCount', 'powers'] as const;
const DROP_OFF_RULES = ['listed', 'any_structure'] as const;
const REPAIR_TARGETS = ['all', 'one'] as const;
const INFANTRY_CLASS = 'infantry';
const STRUCTURE_CLASS = 'structure';

/** Match constants: the same for every faction (section 4). */
export type MatchStart = {
  credits: number;
  maxUnitsPerPlayer: number;
  harvesterCount: number; // start harvesters of the player's faction next to its start structure
};

/** One faction, validated. Type fields are type indices of MatchData.unitTypes. */
export type FactionData = {
  readonly id: string;
  readonly name: string;
  readonly mechanisms: FactionDef;
  readonly startStructure: number;
  readonly startHarvester: number;
  /** The faction's types, ascending. */
  readonly types: readonly number[];
  /** The computer player's plan: structures to build in order, and a training weight per type index (0 = never). */
  readonly buildOrder: readonly number[];
  readonly armyWeight: readonly number[];
  /** What the computer player adds for power (section 3.8, rule 4): a structure or a unit with supply; -1 without a power layer. */
  readonly powerSource: number;
  /** The defence it builds once its build order is complete, and how many; -1 and 0 for none. */
  readonly defence: number;
  readonly defenceCount: number;
  /** The tech building, which researches every upgrade of the faction (section 3.3). */
  readonly tech: number;
  /** The faction's upgrades, as indices of MatchData.upgrades, in file order. */
  readonly upgrades: readonly number[];
  /** The income building (section 3.10); the computer player builds up to incomeCount of them. */
  readonly income: number;
  readonly incomeCount: number;
  /** The upgrades the computer player researches, in order (indices of MatchData.upgrades). */
  readonly upgradeOrder: readonly number[];
  /** The superweapon structure (section 3.6); the computer player builds it after its income buildings. */
  readonly superweapon: number;
  /** The faction's rank powers (section 3.4), as indices of MatchData.powers, in file order. */
  readonly powers: readonly number[];
  /** The powers the computer player buys, in order (indices of MatchData.powers). */
  readonly powerOrder: readonly number[];
};

/** The charge and warning of every superweapon, in ticks (section 3.6). */
export type SuperweaponTiming = { firstTicks: number; rechargeTicks: number; warningTicks: number };

export type MatchData = UnitData & {
  start: MatchStart;
  superweaponTiming: SuperweaponTiming;
  /** Merit needed per rank, rank 1 first (section 3.4). */
  rankMerit: readonly number[];
  factions: readonly FactionData[];
  /** The name shown for each type, by type index. */
  typeNames: readonly string[];
  /** Every faction's upgrades, faction by faction, and the name and exact effect text of each. */
  upgrades: readonly UpgradeDef[];
  upgradeNames: readonly string[];
  upgradeTexts: readonly string[];
  /** Every faction's rank powers, faction by faction, and the name and effect text of each. */
  powers: readonly PowerDef[];
  powerNames: readonly string[];
  powerTexts: readonly string[];
};

/** The shared damage table, the match constants and the four factions. */
export const RAW_MATCH_DATA = {
  damageTypes: RAW_UNIT_DATA.damageTypes,
  armorClasses: RAW_UNIT_DATA.armorClasses,
  armorTable: RAW_UNIT_DATA.armorTable,
  start: { credits: 3000, maxUnitsPerPlayer: 80, harvesterCount: 2 },
  // First charge 320 s after completion, 280 s after each use; a 3 s warning marker before the effect.
  superweapons: { firstTicks: 320 * 30, rechargeTicks: 280 * 30, warningTicks: 3 * 30 },
  // Player rank (section 3.4): ranks 2, 3 and 4 at 2,000, 6,000 and 12,000 merit, one command point each.
  ranks: { merit: [0, 2000, 6000, 12000] },
  factions: [RAW_USA, RAW_CHINA, RAW_SOVIET, RAW_IRAQ],
};

type RawRecord = Record<string, unknown>;
type Names = { damageTypes: readonly string[]; armorClasses: readonly string[] };

function expectBoolean(value: unknown, path: string): boolean {
  if (typeof value !== 'boolean') fail(path, `expected a boolean, got ${typeof value}`);
  return value;
}

function expectText(value: unknown, path: string): string {
  if (typeof value !== 'string' || value.length === 0 || value.trim() !== value) fail(path, 'expected a non-empty trimmed text');
  return value;
}

/** A possibly empty list of distinct ids of `allowed`, turned into indices of `allowed`. */
function expectIdList(value: unknown, path: string, allowed: readonly string[]): number[] {
  if (!Array.isArray(value)) fail(path, `expected an array, got ${value === null ? 'null' : typeof value}`);
  const indices = value.map((entry, i) => expectNameIndex(entry, `${path}[${i}]`, allowed));
  indices.forEach((index, i) => {
    if (indices.indexOf(index) !== i) fail(`${path}[${i}]`, `duplicate id ${JSON.stringify(allowed[index])}`);
  });
  return indices;
}

function nullOr<T>(value: unknown, read: (record: unknown) => T): T | null {
  return value === null ? null : read(value);
}

/** The faction's power model; `unit` (mobile only) is the id of the type that supplies power while parked. */
type PowerModel = { model: (typeof POWER_MODELS)[number]; unit: string | null; supply: number };

function validatePowerModel(value: unknown, path: string): { model: PowerModel; fields: Pick<FactionDef, 'powerGraceTicks' | 'powerSurplusPercent' | 'powerSurplusSpeed' | 'powerParkTicks'> } {
  const kind = expectRecord(value, path, Object.keys(value ?? {})).model;
  const model = POWER_MODELS[expectNameIndex(kind, `${path}.model`, POWER_MODELS)];
  const raw = expectRecord(value, path, POWER_MODEL_KEYS[model]);
  const fields = { powerGraceTicks: 0, powerSurplusPercent: 0, powerSurplusSpeed: 0, powerParkTicks: 0 };
  if (model === 'grace') fields.powerGraceTicks = expectInteger(raw.graceTicks, `${path}.graceTicks`, 1, MAX_TICKS);
  if (model === 'surplus') {
    fields.powerSurplusPercent = expectInteger(raw.surplusPercent, `${path}.surplusPercent`, 100, MAX_POWER_PERCENT);
    fields.powerSurplusSpeed = expectInteger(raw.speedPercent, `${path}.speedPercent`, 101, MAX_POWER_PERCENT);
  }
  if (model === 'mobile') fields.powerParkTicks = expectInteger(raw.parkTicks, `${path}.parkTicks`, 1, MAX_TICKS);
  const unit = model === 'mobile' ? expectName(raw.unit, `${path}.unit`) : null;
  const supply = model === 'mobile' ? expectInteger(raw.supply, `${path}.supply`, 1, MAX_POWER) : 0;
  return { model: { model, unit, supply }, fields };
}

function validateMechanisms(value: unknown, path: string): { def: FactionDef; anyStructureDropOff: boolean; power: PowerModel } {
  const raw = expectRecord(value, path, MECHANISM_KEYS);
  const power = validatePowerModel(raw.power, `${path}.power`);
  const dropOff = expectNameIndex(raw.dropOff, `${path}.dropOff`, DROP_OFF_RULES);
  const learning = nullOr(raw.productionLearning, (v) => expectRecord(v, `${path}.productionLearning`, LEARNING_KEYS));
  const repair = nullOr(raw.fieldRepair, (v) => expectRecord(v, `${path}.fieldRepair`, FIELD_REPAIR_KEYS));
  const lessons = nullOr(raw.sharedLessons, (v) => expectRecord(v, `${path}.sharedLessons`, SHARED_LESSONS_KEYS));
  const def: FactionDef = {
    learningEvery: learning === null ? 0 : expectInteger(learning.everyUnits, `${path}.productionLearning.everyUnits`, 1, MAX_UNITS_CAP),
    learningPercent: learning === null ? 0 : expectInteger(learning.percent, `${path}.productionLearning.percent`, 1, 100),
    learningMaxPercent: learning === null ? 0 : expectInteger(learning.maxPercent, `${path}.productionLearning.maxPercent`, 1, 100),
    fieldRepairCapPercent: repair === null ? 0 : expectInteger(repair.capPercent, `${path}.fieldRepair.capPercent`, 1, 100),
    fieldRepairDelayTicks: repair === null ? 0 : expectInteger(repair.delayTicks, `${path}.fieldRepair.delayTicks`, 0, MAX_TICKS),
    fieldRepairPercentPerSecond: repair === null ? 0 : expectInteger(repair.percentPerSecond, `${path}.fieldRepair.percentPerSecond`, 1, 100),
    refundPercent: expectInteger(raw.recoveryRefundPercent, `${path}.recoveryRefundPercent`, 0, 100),
    sharedXpPercent: lessons === null ? 0 : expectInteger(lessons.percent, `${path}.sharedLessons.percent`, 1, 100),
    sharedXpRadius: lessons === null ? 0 : expectInteger(lessons.radius, `${path}.sharedLessons.radius`, 1, MAX_DISTANCE),
    hardeningPercent: expectInteger(raw.hardeningPercent, `${path}.hardeningPercent`, 0, 100),
    ...power.fields,
    contractsPercent: expectInteger(raw.contractsPercent, `${path}.contractsPercent`, 0, 100),
  };
  return { def, anyStructureDropOff: DROP_OFF_RULES[dropOff] === 'any_structure', power: power.model };
}

/** The shared weapon of src/data/index.ts plus minimum range, splash and indirect fire (section 3.2). */
function validateFactionWeapon(value: unknown, path: string, names: Names): WeaponDef | null {
  if (value === null) return null;
  const raw = expectRecord(value, path, WEAPON_KEYS);
  const base: RawRecord = {};
  for (const key of BASE_WEAPON_KEYS) base[key] = raw[key];
  const weapon = validateWeapon(base, path, names.damageTypes, names.armorClasses);
  if (weapon === null) fail(path, 'expected a weapon');
  weapon.minRange = expectInteger(raw.minRange, `${path}.minRange`, 0, weapon.range - 1);
  weapon.splash = expectInteger(raw.splash, `${path}.splash`, 0, MAX_RADIUS);
  weapon.indirect = expectBoolean(raw.indirect, `${path}.indirect`);
  return weapon;
}

function validateRepair(value: unknown, path: string): RepairDef | null {
  if (value === null) return null;
  const raw = expectRecord(value, path, REPAIR_KEYS);
  return {
    range: expectInteger(raw.range, `${path}.range`, 1, MAX_DISTANCE),
    hpPerSecond: expectInteger(raw.hpPerSecond, `${path}.hpPerSecond`, 1, MAX_HP),
    single: REPAIR_TARGETS[expectNameIndex(raw.targets, `${path}.targets`, REPAIR_TARGETS)] === 'one',
  };
}

function validateStructure(value: unknown, path: string, typeIds: readonly string[], anyStructureDropOff: boolean): StructureDef | null {
  if (value === null) return null;
  const raw = expectRecord(value, path, STRUCTURE_KEYS);
  // With the faction's 'any_structure' rule every structure is a drop-off, so the structure leaves it to the faction.
  if (anyStructureDropOff && raw.dropOff !== null) fail(`${path}.dropOff`, 'the faction makes every structure a drop-off; expected null');
  const structure: StructureDef = {
    footprint: expectInteger(raw.footprint, `${path}.footprint`, 1, MAX_FOOTPRINT),
    dropOff: anyStructureDropOff ? true : expectBoolean(raw.dropOff, `${path}.dropOff`),
    produces: expectIdList(raw.produces, `${path}.produces`, typeIds),
    survival: expectBoolean(raw.survival, `${path}.survival`),
    powered: expectBoolean(raw.powered, `${path}.powered`),
  };
  const pads = expectInteger(raw.pads, `${path}.pads`, 0, MAX_PADS);
  if (pads > 0) structure.pads = pads;
  return structure;
}

/** A helicopter has no clip, rearm time or bomb run; a jet has a clip and a rearm time. */
function validateAir(value: unknown, path: string): AirDef | null {
  if (value === null) return null;
  const raw = expectRecord(value, path, AIR_KEYS);
  const jet = AIR_KINDS[expectNameIndex(raw.kind, `${path}.kind`, AIR_KINDS)] === 'jet';
  const j = jet ? 1 : 0;
  return {
    jet,
    clip: expectInteger(raw.clip, `${path}.clip`, j, j * MAX_CLIP),
    rearmTicks: expectInteger(raw.rearmTicks, `${path}.rearmTicks`, j, j * MAX_TICKS),
    runSpacing: expectInteger(raw.runSpacing, `${path}.runSpacing`, 0, j * MAX_RADIUS),
  };
}

/** A structure's supply (> 0) or demand (< 0); read apart from the sim's StructureDef, which has no power key. */
function structurePower(value: unknown, path: string): number {
  return expectInteger((value as RawRecord).power, `${path}.power`, -MAX_POWER, MAX_POWER);
}

function validateHarvester(value: unknown, path: string): HarvesterDef | null {
  if (value === null) return null;
  const raw = expectRecord(value, path, HARVESTER_KEYS);
  return {
    capacity: expectInteger(raw.capacity, `${path}.capacity`, 1, MAX_CAPACITY),
    gatherTicks: expectInteger(raw.gatherTicks, `${path}.gatherTicks`, 1, MAX_GATHER_TICKS),
  };
}

function validateBuild(value: unknown, path: string, typeIds: readonly string[]): BuildDef {
  const raw = expectRecord(value, path, BUILD_KEYS);
  return {
    cost: expectInteger(raw.cost, `${path}.cost`, 0, MAX_COST),
    ticks: expectInteger(raw.ticks, `${path}.ticks`, 1, MAX_BUILD_TICKS),
    requires: expectIdList(raw.requires, `${path}.requires`, typeIds),
  };
}

type FactionContext = { names: Names; typeIds: readonly string[]; faction: number; anyStructureDropOff: boolean };

/** One type of a faction; indices in `produces` and `requires` are local to the faction until shifted by the caller. */
function validateType(value: unknown, path: string, context: FactionContext): { def: UnitTypeDef; name: string } {
  const raw = expectRecord(value, path, TYPE_KEYS);
  const { names, typeIds } = context;
  const structure = validateStructure(raw.structure, `${path}.structure`, typeIds, context.anyStructureDropOff);
  const harvester = validateHarvester(raw.harvester, `${path}.harvester`);
  const repair = validateRepair(raw.repair, `${path}.repair`);
  const air = validateAir(raw.air, `${path}.air`);
  const weapon = validateFactionWeapon(raw.weapon, `${path}.weapon`, names);
  const armorClass = expectNameIndex(raw.armorClass, `${path}.armorClass`, names.armorClasses);
  const isStructureClass = names.armorClasses[armorClass] === STRUCTURE_CLASS;
  if ((structure !== null) !== isStructureClass) fail(`${path}.armorClass`, 'a structure, and only a structure, has the armour class "structure"');
  const isAirClass = names.armorClasses[armorClass] === AIR_CLASS;
  if ((air !== null) !== isAirClass) fail(`${path}.armorClass`, 'an aircraft, and only an aircraft, has the armour class "air"');
  if (air !== null && air.runSpacing > 0 && (weapon === null || weapon.splash === 0)) fail(`${path}.air.runSpacing`, 'a bomb run needs a splash weapon');
  const def: UnitTypeDef = {
    id: expectName(raw.id, `${path}.id`),
    armorClass,
    maxHp: expectInteger(raw.maxHp, `${path}.maxHp`, 1, MAX_HP),
    radius: expectRadius(raw.radius, `${path}.radius`, structure),
    speed: structure === null ? expectInteger(raw.speed, `${path}.speed`, 1, MAX_SPEED) : expectZero(raw.speed, `${path}.speed`),
    sight: expectInteger(raw.sight, `${path}.sight`, 1, MAX_DISTANCE),
    weapon,
    faction: context.faction,
  };
  // A direct-fire weapon acquires within sight, so a longer range could never be used.
  if (weapon !== null && weapon.indirect !== true && weapon.range > def.sight) {
    fail(`${path}.weapon.range`, `range ${weapon.range} exceeds sight ${def.sight}; only an indirect weapon may outrange its sight`);
  }
  if (harvester !== null && (structure !== null || weapon !== null || repair !== null)) {
    fail(`${path}.harvester`, 'a harvester is a unit without a weapon or a repair block');
  }
  if (repair !== null && structure !== null) fail(`${path}.repair`, 'a structure does not repair');
  if (structure !== null) {
    const power = structurePower(raw.structure, `${path}.structure`);
    if (power !== 0) def.power = power;
    if (structure.powered === true && weapon === null) fail(`${path}.structure.powered`, 'only a structure with a weapon is powered');
    // A static defence sees exactly its weapon range (section 3.8).
    if (weapon !== null && weapon.range !== def.sight) fail(`${path}.sight`, `a structure with a weapon sees exactly its range ${weapon.range}`);
    if (structure.powered !== true) delete structure.powered;
  }
  // Aircraft are not vehicles: no repair unit, recovery or vehicle upgrade reaches them (section 3.3 names aircraft apart).
  if (structure === null && names.armorClasses[armorClass] !== INFANTRY_CLASS && air === null) def.vehicle = true;
  if (repair !== null) def.repair = repair;
  if (air !== null) def.air = air;
  if (structure !== null) def.structure = structure;
  if (harvester !== null) def.harvester = harvester;
  def.build = validateBuild(raw.build, `${path}.build`, typeIds);
  return { def, name: expectText(raw.name, `${path}.name`) };
}

/** A structure's radius is half its footprint side, so that range to its edge works. */
function expectRadius(value: unknown, path: string, structure: StructureDef | null): number {
  if (structure === null) return expectInteger(value, path, 1, MAX_RADIUS);
  const radius = structure.footprint * HALF_TILE;
  if (value !== radius) fail(path, `a structure with footprint ${structure.footprint} needs radius ${radius}, got ${String(value)}`);
  return radius;
}

function expectZero(value: unknown, path: string): number {
  if (value !== 0) fail(path, `a structure needs speed 0, got ${String(value)}`);
  return 0;
}

/**
 * Local type references: produces names units, requires names structures; every unit is produced by
 * a structure, but a summoned one (a scout or air cover power's unit), which no structure may produce.
 */
function checkFactionReferences(types: readonly UnitTypeDef[], path: string, summoned: ReadonlySet<number>): void {
  const produced = new Uint8Array(types.length);
  types.forEach((type, i) => {
    type.structure?.produces.forEach((t, j) => {
      if (types[t].structure !== undefined) fail(`${path}.types[${i}].structure.produces[${j}]`, `${types[t].id} is a structure`);
      // A jet owns a pad of the building that trains it (section 3.5).
      if (types[t].air?.jet === true && (type.structure!.pads ?? 0) === 0) fail(`${path}.types[${i}].structure.produces[${j}]`, `${types[t].id} is a jet; a structure with no pads cannot train it`);
      produced[t] = 1;
    });
    type.build?.requires.forEach((t, j) => {
      if (types[t].structure === undefined) fail(`${path}.types[${i}].build.requires[${j}]`, `${types[t].id} is not a structure`);
    });
  });
  types.forEach((type, i) => {
    if (summoned.has(i)) {
      if (produced[i] === 1) fail(`${path}.types[${i}]`, `${type.id} is summoned by a power; no structure may produce it`);
    } else if (type.structure === undefined && produced[i] === 0) fail(`${path}.types[${i}]`, `no structure of the faction produces ${type.id}; an unused type`);
  });
}

/** A unit the army trains: not a structure, not a harvester, not a power unit (those come from the power rule). */
function isArmyType(type: UnitTypeDef): boolean {
  return type.structure === undefined && type.harvester === undefined && type.power === undefined;
}

/** The power model holds for the faction's types: a mobile unit gets its supply; 'none' allows no power at all. */
function applyPowerModel(power: PowerModel, types: UnitTypeDef[], typeIds: readonly string[], path: string): void {
  if (power.unit !== null) {
    const t = expectNameIndex(power.unit, `${path}.mechanisms.power.unit`, typeIds);
    const type = types[t];
    if (type.structure !== undefined || type.harvester !== undefined || type.weapon !== null || type.repair !== undefined) {
      fail(`${path}.mechanisms.power.unit`, `${typeIds[t]} must be a unit without a weapon, a repair block or a harvester block`);
    }
    type.power = power.supply;
  }
  if (power.model === 'none') {
    types.forEach((type, t) => {
      if (type.power !== undefined || type.structure?.powered === true) fail(`${path}.types[${t}]`, 'the faction has no power layer; expected no power');
    });
  }
}

type RawUpgrade = { def: UpgradeDef; name: string; text: string };

/** The types (local indices) an upgrade's `applies` and `to` name. */
function upgradeTypes(applies: (typeof UPGRADE_APPLIES)[number], to: unknown, path: string, local: readonly UnitTypeDef[], typeIds: readonly string[], names: Names): number[] {
  const all = local.map((_, t) => t);
  const isUnit = (t: number) => local[t].structure === undefined;
  const air = names.armorClasses.indexOf(AIR_CLASS);
  if (applies === 'types') return expectIdList(to, path, typeIds);
  if (applies === 'armor_classes') {
    const classes = expectIdList(to, path, names.armorClasses);
    return all.filter((t) => isUnit(t) && classes.includes(local[t].armorClass));
  }
  if (applies === 'damage_types') {
    const damageTypes = expectIdList(to, path, names.damageTypes);
    return all.filter((t) => local[t].weapon !== null && damageTypes.includes(local[t].weapon!.damageType));
  }
  if (expectIdList(to, path, []).length !== 0) fail(path, `expected [] with applies "${applies}"`);
  if (applies === 'units') return all.filter(isUnit);
  if (applies === 'vehicles') return all.filter((t) => local[t].vehicle === true);
  if (applies === 'vehicles_and_aircraft') return all.filter((t) => local[t].vehicle === true || (isUnit(t) && local[t].armorClass === air));
  return [];
}

function validateUpgrade(value: unknown, path: string, factionId: string, local: readonly UnitTypeDef[], typeIds: readonly string[], names: Names): RawUpgrade {
  const raw = expectRecord(value, path, UPGRADE_KEYS);
  const id = expectName(raw.id, `${path}.id`);
  if (!id.startsWith(`${factionId}_`)) fail(`${path}.id`, `expected an id that starts with "${factionId}_"`);
  const stat = UPGRADE_STATS[expectNameIndex(raw.stat, `${path}.stat`, UPGRADE_STATS)];
  const applies = UPGRADE_APPLIES[expectNameIndex(raw.applies, `${path}.applies`, UPGRADE_APPLIES)];
  const playerStat = stat === 'harvest' || stat === 'repair_cap';
  if (playerStat !== (applies === 'player')) fail(`${path}.applies`, `stat "${stat}" ${playerStat ? 'needs' : 'cannot use'} applies "player"`);
  const types = upgradeTypes(applies, raw.to, `${path}.to`, local, typeIds, names);
  if (!playerStat && types.length === 0) fail(`${path}.to`, 'the upgrade changes no type of its faction');
  const fixedPoint = stat === 'range' || stat === 'sight';
  return {
    def: {
      id,
      cost: expectInteger(raw.cost, `${path}.cost`, 0, MAX_COST),
      ticks: expectInteger(raw.ticks, `${path}.ticks`, 1, MAX_BUILD_TICKS),
      stat,
      amount: expectInteger(raw.amount, `${path}.amount`, 1, fixedPoint ? MAX_DISTANCE : MAX_UPGRADE_AMOUNT),
      types,
    },
    name: expectText(raw.name, `${path}.name`),
    text: expectText(raw.text, `${path}.text`),
  };
}

function validateIncome(value: unknown, path: string, local: UnitTypeDef[], typeIds: readonly string[]): number {
  const raw = expectRecord(value, path, INCOME_KEYS);
  const t = expectNameIndex(raw.structure, `${path}.structure`, typeIds);
  const structure = local[t].structure;
  if (structure === undefined || structure.survival !== false) fail(`${path}.structure`, `${typeIds[t]} must be a structure that does not count for survival`);
  const credits = expectInteger(raw.credits, `${path}.credits`, 1, MAX_INCOME);
  const income: IncomeDef = {
    credits,
    perMinute: expectInteger(raw.perMinute, `${path}.perMinute`, 0, MAX_INCOME),
    cap: expectInteger(raw.cap, `${path}.cap`, credits, MAX_INCOME),
    bountyPercent: expectInteger(raw.bountyPercent, `${path}.bountyPercent`, 0, 100),
    onSeep: expectBoolean(raw.onSeep, `${path}.onSeep`),
  };
  if ((income.perMinute === 0) !== (income.cap === credits)) fail(`${path}.cap`, 'a pay that grows needs a cap above credits, and only such a pay');
  structure.income = income;
  return t;
}

/**
 * The faction's superweapon: a structure of the faction that counts for survival, trains nothing and
 * needs the tech building. Point and unit aims hit; a reinforce names units of the faction (repeats
 * allowed, in the order they appear) and the own structures it may target.
 */
function validateSuperweapon(value: unknown, path: string, local: UnitTypeDef[], typeIds: readonly string[], tech: number, names: Names, timing: SuperweaponTiming): number {
  const raw = expectRecord(value, path, SUPERWEAPON_KEYS);
  const t = expectNameIndex(raw.structure, `${path}.structure`, typeIds);
  const structure = local[t].structure;
  if (structure === undefined || structure.survival !== true || structure.produces.length !== 0) {
    fail(`${path}.structure`, `${typeIds[t]} must be a structure that counts for survival and trains nothing`);
  }
  if (local[t].build?.requires.includes(tech) !== true) fail(`${path}.structure`, `${typeIds[t]} must require the tech building ${typeIds[tech]}`);
  const aim = expectNameIndex(raw.aim, `${path}.aim`, SUPERWEAPON_AIMS);
  const reinforce = SUPERWEAPON_AIMS[aim] === 'reinforce';
  if (!Array.isArray(raw.units)) fail(`${path}.units`, 'expected an array');
  const units = raw.units.map((id, k) => {
    const u = expectNameIndex(id, `${path}.units[${k}]`, typeIds);
    if (local[u].structure !== undefined) fail(`${path}.units[${k}]`, `${typeIds[u]} is a structure`);
    return u;
  });
  const anchors = expectIdList(raw.anchors, `${path}.anchors`, typeIds);
  anchors.forEach((a, k) => {
    if (local[a].structure === undefined) fail(`${path}.anchors[${k}]`, `${typeIds[a]} is not a structure`);
  });
  if (reinforce !== (units.length > 0) || reinforce !== (anchors.length > 0)) fail(`${path}.units`, 'a reinforce, and only a reinforce, names units and anchors');
  const shots = expectInteger(raw.shots, `${path}.shots`, reinforce ? 0 : 1, reinforce ? 0 : MAX_SHOTS);
  const def: SuperweaponDef = {
    ...timing,
    aim,
    shots,
    intervalTicks: expectInteger(raw.intervalTicks, `${path}.intervalTicks`, reinforce || shots === 1 ? 0 : 1, reinforce || shots === 1 ? 0 : MAX_TICKS),
    damage: expectInteger(raw.damage, `${path}.damage`, reinforce ? 0 : 1, reinforce ? 0 : MAX_HP),
    damageType: reinforce ? expectNull(raw.damageType, `${path}.damageType`) : expectNameIndex(raw.damageType, `${path}.damageType`, names.damageTypes),
    targets: reinforce ? expectNull(raw.targets, `${path}.targets`) : targetMask(raw.targets, `${path}.targets`, names.armorClasses),
    radius: expectInteger(raw.radius, `${path}.radius`, 0, reinforce ? 0 : MAX_DISTANCE),
    spread: expectInteger(raw.spread, `${path}.spread`, SUPERWEAPON_AIMS[aim] === 'unit' ? 1 : 0, reinforce ? 0 : MAX_DISTANCE),
    units,
    anchors,
  };
  // A unit aim hits units only, never a structure.
  if (SUPERWEAPON_AIMS[aim] === 'unit') def.targets &= ~(1 << names.armorClasses.indexOf(STRUCTURE_CLASS));
  structure.superweapon = def;
  return t;
}

function expectNull(value: unknown, path: string): number {
  if (value !== null) fail(path, 'expected null for a reinforce');
  return 0;
}

/** Rank 1 at 0 merit, each next rank higher; at most MAX_RANK_COUNT ranks. */
function validateRanks(value: unknown): readonly number[] {
  const raw = expectRecord(value, 'ranks', RANK_KEYS);
  const merit = expectNonEmptyArray(raw.merit, 'ranks.merit');
  if (merit.length > MAX_RANK_COUNT) fail('ranks.merit', `at most ${MAX_RANK_COUNT} ranks`);
  return merit.map((m, k) => expectInteger(m, `ranks.merit[${k}]`, k === 0 ? 0 : (merit[k - 1] as number) + 1, k === 0 ? 0 : MAX_MERIT));
}

function validateTiming(value: unknown): SuperweaponTiming {
  const raw = expectRecord(value, 'superweapons', SUPERWEAPON_TIMING_KEYS);
  return {
    firstTicks: expectInteger(raw.firstTicks, 'superweapons.firstTicks', 1, MAX_TICKS),
    rechargeTicks: expectInteger(raw.rechargeTicks, 'superweapons.rechargeTicks', 1, MAX_TICKS),
    warningTicks: expectInteger(raw.warningTicks, 'superweapons.warningTicks', 1, MAX_TICKS),
  };
}

type RawPower = { def: PowerDef; name: string; text: string };

/**
 * One rank power (section 3.4). Times in ticks, distances fixed point. A kind uses its own fields;
 * the others are 0, null or []. Spawned and scout units start from the faction's start structure
 * (`anchor`); scout and air cover units are helicopters that no structure trains (summoned).
 */
function validatePower(value: unknown, path: string, factionId: string, faction: number, local: readonly UnitTypeDef[], typeIds: readonly string[], names: Names, anchor: number): RawPower {
  const raw = expectRecord(value, path, POWER_KEYS);
  const id = expectName(raw.id, `${path}.id`);
  if (!id.startsWith(`${factionId}_`)) fail(`${path}.id`, `expected an id that starts with "${factionId}_"`);
  const kindName = POWER_KIND_NAMES[expectNameIndex(raw.kind, `${path}.kind`, POWER_KIND_NAMES)];
  const fields = POWER_KIND_FIELDS[kindName];
  const uses = (field: string) => fields.includes(field);
  const aimName = POWER_AIM_NAMES[expectNameIndex(raw.aim, `${path}.aim`, POWER_AIM_NAMES)];
  if (!POWER_KIND_AIMS[kindName].includes(aimName)) fail(`${path}.aim`, `a ${kindName} power aims at ${POWER_KIND_AIMS[kindName].join(' or ')}`);
  const stat = uses('stat') ? expectNameIndex(raw.stat, `${path}.stat`, BOOST_STAT_NAMES) : expectNullValue(raw.stat, `${path}.stat`);
  const unused = (field: string, read: (v: unknown, p: string) => number): number => (uses(field) ? read(raw[field], `${path}.${field}`) : expectZeroValue(raw[field], `${path}.${field}`));
  const fixedPoint = kindName === 'boost' && BOOST_STAT_NAMES[stat] === 'reach';
  const damage = uses('damage');
  if (!Array.isArray(raw.units)) fail(`${path}.units`, 'expected an array');
  const units = raw.units.map((entry, k) => {
    const t = expectNameIndex(entry, `${path}.units[${k}]`, typeIds);
    if (local[t].structure !== undefined) fail(`${path}.units[${k}]`, `${typeIds[t]} is a structure`);
    if ((kindName === 'scout' || kindName === 'air_cover') && local[t].air?.jet !== false) fail(`${path}.units[${k}]`, `${typeIds[t]} must be a helicopter`);
    return t;
  });
  if (uses('units') !== (units.length > 0)) fail(`${path}.units`, uses('units') ? 'expected at least one unit' : `a ${kindName} power names no units`);
  const def: PowerDef = {
    id,
    faction,
    rank: expectInteger(raw.rank, `${path}.rank`, 1, MAX_RANK_COUNT),
    cooldownTicks: expectInteger(raw.cooldownTicks, `${path}.cooldownTicks`, 1, MAX_TICKS),
    kind: POWER_KIND_NAMES.indexOf(kindName),
    aim: POWER_AIM_NAMES.indexOf(aimName),
    stat: uses('stat') ? stat : 0,
    amount: unused('amount', (v, p) => expectInteger(v, p, 1, fixedPoint ? MAX_DISTANCE : MAX_START_CREDITS)),
    radius: unused('radius', (v, p) => expectInteger(v, p, 1, MAX_DISTANCE)),
    durationTicks: unused('durationTicks', (v, p) => expectInteger(v, p, 1, MAX_TICKS)),
    delayTicks: unused('delayTicks', (v, p) => expectInteger(v, p, 0, MAX_TICKS)),
    damage: unused('damage', (v, p) => expectInteger(v, p, 1, MAX_HP)),
    damageType: damage ? expectNameIndex(raw.damageType, `${path}.damageType`, names.damageTypes) : expectNullValue(raw.damageType, `${path}.damageType`),
    targets: damage ? targetMask(raw.targets, `${path}.targets`, names.armorClasses) : expectNullValue(raw.targets, `${path}.targets`),
    units,
    count: unused('count', (v, p) => expectInteger(v, p, 1, MAX_UNITS_CAP)),
    anchor: kindName === 'spawn' || kindName === 'scout' ? anchor : -1,
  };
  return { def, name: expectText(raw.name, `${path}.name`), text: expectText(raw.text, `${path}.text`) };
}

function expectNullValue(value: unknown, path: string): number {
  if (value !== null) fail(path, 'this power kind does not use it; expected null');
  return 0;
}

function expectZeroValue(value: unknown, path: string): number {
  if (value !== 0) fail(path, 'this power kind does not use it; expected 0');
  return 0;
}

/** The units of the faction's scout and air cover powers (local indices): summoned, never trained. */
function summonedTypes(value: unknown, path: string, typeIds: readonly string[]): Set<number> {
  const summoned = new Set<number>();
  if (!Array.isArray(value)) return summoned;
  value.forEach((entry, k) => {
    const raw = entry as RawRecord;
    if (raw === null || typeof raw !== 'object' || (raw.kind !== 'scout' && raw.kind !== 'air_cover') || !Array.isArray(raw.units)) return;
    raw.units.forEach((id, u) => summoned.add(expectNameIndex(id, `${path}[${k}].units[${u}]`, typeIds)));
  });
  return summoned;
}

function validateFaction(value: unknown, path: string, names: Names, offset: number, faction: number, usedIds: Set<string>, upgradeOffset: number, timing: SuperweaponTiming, powerOffset: number) {
  const raw = expectRecord(value, path, FACTION_KEYS);
  const id = expectName(raw.id, `${path}.id`);
  const name = expectText(raw.name, `${path}.name`);
  const { def: mechanisms, anyStructureDropOff, power } = validateMechanisms(raw.mechanisms, `${path}.mechanisms`);
  const entries = expectNonEmptyArray(raw.types, `${path}.types`);
  const typeIds = entries.map((entry, i) => expectName(expectRecord(entry, `${path}.types[${i}]`, TYPE_KEYS).id, `${path}.types[${i}].id`));
  typeIds.forEach((typeId, i) => {
    if (!typeId.startsWith(`${id}_`)) fail(`${path}.types[${i}].id`, `expected an id that starts with "${id}_", got ${JSON.stringify(typeId)}`);
    if (usedIds.has(typeId)) fail(`${path}.types[${i}].id`, `duplicate id ${JSON.stringify(typeId)}`);
    usedIds.add(typeId);
  });
  const context: FactionContext = { names, typeIds, faction, anyStructureDropOff };
  const validated = entries.map((entry, i) => validateType(entry, `${path}.types[${i}]`, context));
  const local = validated.map((v) => v.def);
  const summoned = summonedTypes(raw.powers, `${path}.powers`, typeIds);
  checkFactionReferences(local, path, summoned);
  applyPowerModel(power, local, typeIds, path);
  const tech = expectNameIndex(raw.tech, `${path}.tech`, typeIds);
  if (local[tech].structure?.survival !== true || local[tech].structure!.produces.length !== 0) {
    fail(`${path}.tech`, `${typeIds[tech]} must be a structure that counts for survival and trains nothing`);
  }
  const upgrades = expectNonEmptyArray(raw.upgrades, `${path}.upgrades`).map((entry, u) =>
    validateUpgrade(entry, `${path}.upgrades[${u}]`, id, local, typeIds, names),
  );
  const upgradeIds = upgrades.map((u) => u.def.id);
  upgradeIds.forEach((upgradeId, u) => {
    if (usedIds.has(upgradeId)) fail(`${path}.upgrades[${u}].id`, `duplicate id ${JSON.stringify(upgradeId)}`);
    usedIds.add(upgradeId);
  });
  local[tech].structure!.researches = upgrades.map((_, u) => upgradeOffset + u);
  const income = validateIncome(raw.income, `${path}.income`, local, typeIds);
  const superweapon = validateSuperweapon(raw.superweapon, `${path}.superweapon`, local, typeIds, tech, names, timing);

  const start = expectRecord(raw.start, `${path}.start`, FACTION_START_KEYS);
  const startStructure = expectNameIndex(start.structure, `${path}.start.structure`, typeIds);
  const startHarvester = expectNameIndex(start.harvester, `${path}.start.harvester`, typeIds);
  const hq = local[startStructure].structure;
  if (hq === undefined || !hq.dropOff || !hq.produces.includes(startHarvester)) {
    fail(`${path}.start.structure`, `${typeIds[startStructure]} must be a drop-off structure that trains the start harvester`);
  }
  if (local[startHarvester].harvester === undefined) fail(`${path}.start.harvester`, `${typeIds[startHarvester]} is not a harvester`);

  const powerEntries = expectNonEmptyArray(raw.powers, `${path}.powers`);
  if (powerEntries.length > MAX_POWER_COUNT) fail(`${path}.powers`, `at most ${MAX_POWER_COUNT} powers`);
  const powers = powerEntries.map((entry, k) => validatePower(entry, `${path}.powers[${k}]`, id, faction, local, typeIds, names, startStructure));
  const powerIds = powers.map((p) => p.def.id);
  powerIds.forEach((powerId, k) => {
    if (usedIds.has(powerId)) fail(`${path}.powers[${k}].id`, `duplicate id ${JSON.stringify(powerId)}`);
    usedIds.add(powerId);
  });

  const ai = expectRecord(raw.ai, `${path}.ai`, AI_KEYS);
  const buildOrder = expectIdList(ai.buildOrder, `${path}.ai.buildOrder`, typeIds);
  buildOrder.forEach((t, k) => {
    if (local[t].structure === undefined || t === startStructure) fail(`${path}.ai.buildOrder[${k}]`, `${typeIds[t]} is not a structure to build`);
  });
  const armyIds = typeIds.filter((_, t) => isArmyType(local[t]) && !summoned.has(t));
  const mix = expectRecord(ai.armyMix, `${path}.ai.armyMix`, armyIds);
  const armyWeight = local.map((type, t) => (isArmyType(type) && !summoned.has(t) ? expectInteger(mix[typeIds[t]], `${path}.ai.armyMix.${typeIds[t]}`, 0, MAX_WEIGHT) : 0));
  const powerSource = ai.power === null ? -1 : expectNameIndex(ai.power, `${path}.ai.power`, typeIds);
  if ((powerSource === -1) !== (power.model === 'none')) fail(`${path}.ai.power`, 'a faction with a power layer names its power source, and only such a faction');
  if (powerSource !== -1 && !((local[powerSource].power ?? 0) > 0 && local[powerSource].build !== undefined)) {
    fail(`${path}.ai.power`, `${typeIds[powerSource]} does not supply power`);
  }
  const defence = ai.defence === null ? -1 : expectNameIndex(ai.defence, `${path}.ai.defence`, typeIds);
  if (defence !== -1 && (local[defence].structure === undefined || local[defence].weapon === null)) {
    fail(`${path}.ai.defence`, `${typeIds[defence]} is not a structure with a weapon`);
  }
  const defenceCount = expectInteger(ai.defenceCount, `${path}.ai.defenceCount`, defence === -1 ? 0 : 1, defence === -1 ? 0 : MAX_DEFENCES);
  const upgradeOrder = expectIdList(ai.upgrades, `${path}.ai.upgrades`, upgradeIds).map((u) => upgradeOffset + u);
  const incomeCount = expectInteger(ai.incomeCount, `${path}.ai.incomeCount`, 0, MAX_DEFENCES);
  const powerOrder = expectIdList(ai.powers, `${path}.ai.powers`, powerIds).map((k) => powerOffset + k);

  // Shift the local indices to indices of the whole type list.
  const shift = (t: number) => t + offset;
  for (const type of local) {
    if (type.structure !== undefined) type.structure.produces = type.structure.produces.map(shift);
    if (type.build !== undefined) type.build.requires = type.build.requires.map(shift);
  }
  for (const upgrade of upgrades) upgrade.def.types = upgrade.def.types.map(shift);
  const sw = local[superweapon].structure!.superweapon!;
  sw.units = sw.units.map(shift);
  sw.anchors = sw.anchors.map(shift);
  for (const power of powers) {
    power.def.units = power.def.units.map(shift);
    if (power.def.anchor !== -1) power.def.anchor = shift(power.def.anchor);
  }
  const data: Omit<FactionData, 'armyWeight'> & { localWeight: readonly number[] } = {
    id,
    name,
    mechanisms,
    startStructure: shift(startStructure),
    startHarvester: shift(startHarvester),
    types: local.map((_, t) => shift(t)),
    buildOrder: buildOrder.map(shift),
    powerSource: powerSource === -1 ? -1 : shift(powerSource),
    defence: defence === -1 ? -1 : shift(defence),
    defenceCount,
    tech: shift(tech),
    upgrades: upgrades.map((_, u) => upgradeOffset + u),
    income: shift(income),
    incomeCount,
    upgradeOrder,
    superweapon: shift(superweapon),
    powers: powers.map((_, k) => powerOffset + k),
    powerOrder,
    localWeight: armyWeight,
  };
  return { data, types: local, typeNames: validated.map((v) => v.name), upgrades, powers };
}

function validateStart(value: unknown): MatchStart {
  const start = expectRecord(value, 'start', START_KEYS);
  const maxUnitsPerPlayer = expectInteger(start.maxUnitsPerPlayer, 'start.maxUnitsPerPlayer', 1, MAX_UNITS_CAP);
  return {
    credits: expectInteger(start.credits, 'start.credits', 0, MAX_START_CREDITS),
    maxUnitsPerPlayer,
    harvesterCount: expectInteger(start.harvesterCount, 'start.harvesterCount', 0, maxUnitsPerPlayer),
  };
}

export function validateMatchData(raw: unknown): MatchData {
  const data = expectRecord(raw, 'root', DATA_KEYS);
  const damageTypes = expectUniqueNames(data.damageTypes, 'damageTypes');
  const armorClasses = expectUniqueNames(data.armorClasses, 'armorClasses');
  const armorTable = validateArmorTable(data.armorTable, damageTypes, armorClasses);
  if (!armorClasses.includes(INFANTRY_CLASS) || !armorClasses.includes(STRUCTURE_CLASS)) {
    fail('armorClasses', `expected the classes "${INFANTRY_CLASS}" and "${STRUCTURE_CLASS}"`);
  }
  const start = validateStart(data.start);
  const superweaponTiming = validateTiming(data.superweapons);
  const rankMerit = validateRanks(data.ranks);
  const names: Names = { damageTypes, armorClasses };
  const usedIds = new Set<string>();
  const factionIds: string[] = [];
  const unitTypes: UnitTypeDef[] = [];
  const typeNames: string[] = [];
  const upgrades: RawUpgrade[] = [];
  const powers: RawPower[] = [];
  const parts = expectNonEmptyArray(data.factions, 'factions').map((entry, f) => {
    const part = validateFaction(entry, `factions[${f}]`, names, unitTypes.length, f, usedIds, upgrades.length, superweaponTiming, powers.length);
    upgrades.push(...part.upgrades);
    powers.push(...part.powers);
    part.powers.forEach((p, k) => {
      if (p.def.rank > rankMerit.length) fail(`factions[${f}].powers[${k}].rank`, `there are ${rankMerit.length} ranks`);
    });
    if (factionIds.includes(part.data.id)) fail(`factions[${f}].id`, `duplicate faction id ${JSON.stringify(part.data.id)}`);
    factionIds.push(part.data.id);
    unitTypes.push(...part.types);
    typeNames.push(...part.typeNames);
    return part.data;
  });
  const factions: FactionData[] = parts.map(({ localWeight, ...rest }) => {
    const armyWeight = new Array<number>(unitTypes.length).fill(0);
    localWeight.forEach((w, t) => {
      armyWeight[rest.types[t]] = w;
    });
    return { ...rest, armyWeight };
  });
  return {
    damageTypes,
    armorClasses,
    armorTable,
    unitTypes,
    start,
    superweaponTiming,
    rankMerit,
    factions,
    typeNames,
    upgrades: upgrades.map((u) => u.def),
    upgradeNames: upgrades.map((u) => u.name),
    upgradeTexts: upgrades.map((u) => u.text),
    powers: powers.map((p) => p.def),
    powerNames: powers.map((p) => p.name),
    powerTexts: powers.map((p) => p.text),
  };
}

export const MATCH_DATA: MatchData = validateMatchData(RAW_MATCH_DATA);
export const MATCH_UNIT_TYPES = MATCH_DATA.unitTypes;
export const MATCH_ARMOR_TABLE = MATCH_DATA.armorTable;
export const MATCH_START = MATCH_DATA.start;
export const MATCH_FACTIONS = MATCH_DATA.factions;
export const MATCH_TYPE_NAMES = MATCH_DATA.typeNames;
export const MATCH_UPGRADES = MATCH_DATA.upgrades;
export const MATCH_POWERS = MATCH_DATA.powers;
/** The faction ids in data order: 'usa', 'china', 'soviet', 'iraq'. */
export const FACTION_IDS: readonly string[] = MATCH_FACTIONS.map((faction) => faction.id);
/** The faction of every player when a match names none. */
export const DEFAULT_FACTION = 'usa';

export function matchTypeIndex(id: string): number {
  const index = MATCH_UNIT_TYPES.findIndex((unitType) => unitType.id === id);
  if (index < 0) throw new Error(`unknown match type id ${JSON.stringify(id)}`);
  return index;
}

export function factionIndex(id: string): number {
  const index = FACTION_IDS.indexOf(id);
  if (index < 0) throw new Error(`unknown faction id ${JSON.stringify(id)}; expected one of ${FACTION_IDS.join(', ')}`);
  return index;
}
