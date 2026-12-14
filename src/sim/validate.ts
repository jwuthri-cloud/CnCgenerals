// Input validation for createWorld. Invalid input throws; nothing is repaired.
import {
  FP_ONE,
  MAX_BUILD_COST,
  MAX_BUILD_TICKS,
  MAX_CLIP,
  MAX_ENTITIES_LIMIT,
  MAX_PADS,
  MAX_FOOTPRINT,
  MAX_GATHER_TICKS,
  MAX_CAPTURE_POINTS,
  MAX_HARVEST_CAPACITY,
  MAX_MAP_SIDE,
  MAX_PLAYERS,
  MAX_POWER,
  MAX_RADIUS,
  MAX_RESOURCE_AMOUNT,
  MAX_RESOURCE_NODES,
  MAX_SPEED,
  MAX_START_CREDITS,
  MAX_OIL_SEEPS,
  MAX_POWERS,
  MAX_RANKS,
  BOOST_REACH,
  BOOST_STATS,
  POWER_AIM_ANY,
  POWER_AIM_KNOWN,
  POWER_AIM_NONE,
  POWER_AIM_UNITS,
  POWER_AIR_COVER,
  POWER_BOOST,
  POWER_KINDS,
  POWER_SCOUT,
  MAX_UPGRADE_AMOUNT,
  MAX_UPGRADES,
  POINT_KINDS,
  SW_AIM_REINFORCE,
} from './constants.ts';
import type {
  AirDef,
  BuildDef,
  CapturePoint,
  FactionDef,
  HarvesterDef,
  IncomeDef,
  MapData,
  PowerDef,
  RepairDef,
  ResourceNode,
  SimConfig,
  StructureDef,
  SuperweaponDef,
  UnitTypeDef,
  UpgradeDef,
  UpgradeStat,
  WeaponDef,
} from './types.ts';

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
  const factionCount = validateFactions(config);
  validateUnitTypes(config.unitTypes, config.armorTable.length, armorClasses, factionCount);
  validatePlayerTeams(config.playerTeams);
  if (config.playerFactions !== undefined) validatePlayerFactions(config.playerFactions, config.playerTeams.length, factionCount);
  if (config.maxEntities !== undefined) {
    requireInt(config.maxEntities, 1, MAX_ENTITIES_LIMIT, 'config.maxEntities');
  }
  if (config.resources !== undefined) validateResources(config.resources, config.map);
  if (config.capturePoints !== undefined) validateCapturePoints(config.capturePoints, config.map);
  // Without upgrades in the config, a structure's researches name nothing that can be researched.
  if (config.upgrades !== undefined) {
    validateUpgrades(config.upgrades, config.unitTypes);
    validateResearches(config.unitTypes, config.upgrades.length);
  }
  if (config.oilSeeps !== undefined) validateSeeps(config.oilSeeps, config.map);
  if (config.powers !== undefined) validatePowers(config.powers, config.unitTypes, config.armorTable.length, armorClasses, factionCount);
  if (config.rankMerit !== undefined) validateRankMerit(config.rankMerit);
  if (config.superweapons !== undefined && typeof config.superweapons !== 'boolean') throw new Error('config.superweapons must be a boolean');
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

function validateUnitTypes(types: readonly UnitTypeDef[], damageTypes: number, armorClasses: number, factionCount: number): void {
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
    // Without factions in the config a type's faction restricts nothing, so it only needs to be a faction index.
    if (type.faction !== undefined) requireInt(type.faction, 0, factionCount > 0 ? factionCount - 1 : MAX_PLAYERS - 1, `${label}.faction`);
    if (type.vehicle !== undefined && typeof type.vehicle !== 'boolean') throw new Error(`${label}.vehicle must be a boolean`);
    // A unit only supplies power (a parked generator); a structure supplies or demands it.
    if (type.power !== undefined) requireInt(type.power, type.structure === undefined ? 0 : -MAX_POWER, MAX_POWER, `${label}.power`);
    if (type.repair !== undefined) validateRepair(type, type.repair, label);
    if (type.air !== undefined) validateAir(type, type.air, label);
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
    const superweapon = structure?.superweapon;
    if (superweapon !== undefined) validateSuperweapon(types, superweapon, damageTypes, armorClasses, `config.unitTypes[${i}].structure.superweapon`);
  }
}

/**
 * Charge and warning times at least 1; aim 0 to 2. A reinforce names units (types without a
 * structure block) and anchor structures, at least one each, and fires once. Another aim names
 * neither, fires 1 to 1000 shots (interval at least 1 when more than one) with a damage type and
 * a target mask, and spreads or blasts within the map's reach.
 */
function validateSuperweapon(types: readonly UnitTypeDef[], sw: SuperweaponDef, damageTypes: number, armorClasses: number, label: string): void {
  requireObject(sw, label);
  requireInt(sw.firstTicks, 1, MAX_BUILD_TICKS * 100, `${label}.firstTicks`);
  requireInt(sw.rechargeTicks, 1, MAX_BUILD_TICKS * 100, `${label}.rechargeTicks`);
  requireInt(sw.warningTicks, 1, MAX_BUILD_TICKS, `${label}.warningTicks`);
  const aim = requireInt(sw.aim, 0, SW_AIM_REINFORCE, `${label}.aim`);
  const units = requireIndexList(sw.units, `${label}.units`);
  const anchors = requireIndexList(sw.anchors, `${label}.anchors`);
  const reinforce = aim === SW_AIM_REINFORCE;
  if (reinforce !== (units.length > 0) || reinforce !== (anchors.length > 0)) {
    throw new Error(`${label}: a reinforce, and only a reinforce, names units and anchors`);
  }
  units.forEach((value, k) => {
    const t = requireInt(value, 0, types.length - 1, `${label}.units[${k}]`);
    if (types[t].structure !== undefined) throw new Error(`${label}.units[${k}]: type ${t} is a structure`);
  });
  anchors.forEach((value, k) => {
    const t = requireInt(value, 0, types.length - 1, `${label}.anchors[${k}]`);
    if (types[t].structure === undefined) throw new Error(`${label}.anchors[${k}]: type ${t} is not a structure`);
  });
  requireInt(sw.shots, reinforce ? 0 : 1, reinforce ? 0 : 1000, `${label}.shots`);
  requireInt(sw.intervalTicks, reinforce || sw.shots === 1 ? 0 : 1, MAX_BUILD_TICKS, `${label}.intervalTicks`);
  requireInt(sw.damage, 0, reinforce ? 0 : 1000000, `${label}.damage`);
  requireInt(sw.damageType, 0, damageTypes - 1, `${label}.damageType`);
  requireInt(sw.targets, reinforce ? 0 : 1, reinforce ? 0 : (1 << armorClasses) - 1, `${label}.targets`);
  requireInt(sw.radius, 0, MAX_MAP_SIDE << 10, `${label}.radius`);
  requireInt(sw.spread, 0, MAX_MAP_SIDE << 10, `${label}.spread`);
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
  if (structure.survival !== undefined && typeof structure.survival !== 'boolean') {
    throw new Error(`${label}.structure.survival must be a boolean`);
  }
  if (structure.powered !== undefined && typeof structure.powered !== 'boolean') {
    throw new Error(`${label}.structure.powered must be a boolean`);
  }
  if (structure.powered === true && type.weapon === null) throw new Error(`${label}.structure.powered needs a weapon`);
  if (structure.income !== undefined) validateIncome(structure.income, `${label}.structure.income`);
  if (structure.pads !== undefined) requireInt(structure.pads, 0, MAX_PADS, `${label}.structure.pads`);
  requireInt(type.speed, 0, 0, `${label}.speed (a structure does not move)`);
  const radius = (footprint * FP_ONE) >> 1;
  requireInt(type.radius, radius, radius, `${label}.radius (footprint * 512 for a structure)`);
}

/**
 * An aircraft (section 3.5) is a unit. A helicopter has no clip, rearm time or run; a jet has a clip
 * of 1 to MAX_CLIP and a rearm time; a run needs a jet with a splash weapon.
 */
function validateAir(type: UnitTypeDef, air: AirDef, label: string): void {
  requireObject(air, `${label}.air`);
  if (type.structure !== undefined || type.harvester !== undefined) throw new Error(`${label}.air: an aircraft is a unit, not a structure or a harvester`);
  if (typeof air.jet !== 'boolean') throw new Error(`${label}.air.jet must be a boolean`);
  const jet = air.jet ? 1 : 0;
  requireInt(air.clip, jet, jet * MAX_CLIP, `${label}.air.clip`);
  requireInt(air.rearmTicks, jet, jet * MAX_BUILD_TICKS, `${label}.air.rearmTicks`);
  requireInt(air.runSpacing, 0, jet * MAX_RADIUS, `${label}.air.runSpacing`);
  if (air.runSpacing > 0 && (type.weapon === null || (type.weapon.splash ?? 0) === 0)) {
    throw new Error(`${label}.air.runSpacing: a bomb run needs a splash weapon`);
  }
}

function validateIncome(income: IncomeDef, label: string): void {
  requireObject(income, label);
  const credits = requireInt(income.credits, 1, MAX_BUILD_COST, `${label}.credits`);
  requireInt(income.perMinute, 0, MAX_BUILD_COST, `${label}.perMinute`);
  requireInt(income.cap, credits, MAX_BUILD_COST, `${label}.cap`);
  requireInt(income.bountyPercent, 0, 100, `${label}.bountyPercent`);
  if (typeof income.onSeep !== 'boolean') throw new Error(`${label}.onSeep must be a boolean`);
}

const UPGRADE_STATS: readonly UpgradeStat[] = ['max_hp', 'damage', 'speed', 'range', 'sight', 'power', 'harvest', 'repair_cap'];

/**
 * At most MAX_UPGRADES upgrades. A per-type stat names distinct types, at least one: maxHp and
 * speed only units, damage and range only types with a weapon, power only types with power. A
 * player stat (harvest, repairCap) names none.
 */
function validateUpgrades(upgrades: readonly UpgradeDef[], types: readonly UnitTypeDef[]): void {
  if (!Array.isArray(upgrades) || upgrades.length > MAX_UPGRADES) throw new Error(`config.upgrades must be an array of at most ${MAX_UPGRADES} upgrades`);
  upgrades.forEach((upgrade, u) => {
    const label = `config.upgrades[${u}]`;
    requireObject(upgrade, label);
    if (typeof upgrade.id !== 'string' || upgrade.id.length === 0) throw new Error(`${label}.id must be a non-empty string`);
    requireInt(upgrade.cost, 0, MAX_BUILD_COST, `${label}.cost`);
    requireInt(upgrade.ticks, 1, MAX_BUILD_TICKS, `${label}.ticks`);
    if (!UPGRADE_STATS.includes(upgrade.stat)) throw new Error(`${label}.stat must be one of ${UPGRADE_STATS.join(', ')}`);
    requireInt(upgrade.amount, 1, upgrade.stat === 'range' || upgrade.stat === 'sight' ? MAX_MAP_SIDE << 10 : MAX_UPGRADE_AMOUNT, `${label}.amount`);
    const list = requireIndexList(upgrade.types, `${label}.types`);
    const playerStat = upgrade.stat === 'harvest' || upgrade.stat === 'repair_cap';
    if (playerStat !== (list.length === 0)) throw new Error(`${label}.types: ${playerStat ? 'a player stat names no type' : 'expected at least one type'}`);
    list.forEach((value, k) => {
      const t = requireInt(value, 0, types.length - 1, `${label}.types[${k}]`);
      if (list.indexOf(value) !== k) throw new Error(`${label}.types lists type ${t} twice`);
      const type = types[t];
      const fits =
        upgrade.stat === 'max_hp' || upgrade.stat === 'speed'
          ? type.structure === undefined
          : upgrade.stat === 'damage' || upgrade.stat === 'range'
            ? type.weapon !== null
            : upgrade.stat === 'power'
              ? (type.power ?? 0) !== 0
              : true;
      if (!fits) throw new Error(`${label}.types[${k}]: type ${t} has no ${upgrade.stat} that the upgrade can change`);
    });
  });
}

/** A structure's researches name distinct upgrades. */
function validateResearches(types: readonly UnitTypeDef[], upgradeCount: number): void {
  types.forEach((type, t) => {
    const researches = type.structure?.researches;
    if (researches === undefined) return;
    const label = `config.unitTypes[${t}].structure.researches`;
    const list = requireIndexList(researches, label);
    list.forEach((value, k) => {
      requireInt(value, 0, upgradeCount - 1, `${label}[${k}]`);
      if (list.indexOf(value) !== k) throw new Error(`${label} lists upgrade ${String(value)} twice`);
    });
  });
}

/** At most MAX_OIL_SEEPS seeps on tiles of the map, one per tile. */
function validateSeeps(seeps: readonly { tileX: number; tileY: number }[], map: MapData): void {
  if (!Array.isArray(seeps) || seeps.length > MAX_OIL_SEEPS) throw new Error(`config.oilSeeps must be an array of at most ${MAX_OIL_SEEPS} seeps`);
  const used = new Uint8Array(map.width * map.height);
  seeps.forEach((seep, k) => {
    const label = `config.oilSeeps[${k}]`;
    requireObject(seep, label);
    const tileX = requireInt(seep.tileX, 0, map.width - 1, `${label}.tileX`);
    const tileY = requireInt(seep.tileY, 0, map.height - 1, `${label}.tileY`);
    const tile = tileY * map.width + tileX;
    if (used[tile] === 1) throw new Error(`${label} shares the tile (${tileX}, ${tileY}) with another seep`);
    used[tile] = 1;
  });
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

/** At most MAX_CAPTURE_POINTS points of a known kind, on passable tiles of the map, one per tile. */
function validateCapturePoints(points: readonly CapturePoint[], map: MapData): void {
  if (!Array.isArray(points) || points.length > MAX_CAPTURE_POINTS) {
    throw new Error(`config.capturePoints must be an array of at most ${MAX_CAPTURE_POINTS} points`);
  }
  const used = new Uint8Array(map.width * map.height);
  points.forEach((point, k) => {
    const label = `config.capturePoints[${k}]`;
    requireObject(point, label);
    requireInt(point.kind, 0, POINT_KINDS - 1, `${label}.kind`);
    const tileX = requireInt(point.tileX, 0, map.width - 1, `${label}.tileX`);
    const tileY = requireInt(point.tileY, 0, map.height - 1, `${label}.tileY`);
    const tile = tileY * map.width + tileX;
    if (map.passable[tile] !== 1) throw new Error(`${label} is on the impassable tile (${tileX}, ${tileY})`);
    if (used[tile] === 1) throw new Error(`${label} shares the tile (${tileX}, ${tileY}) with another point`);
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
  if (weapon.minRange !== undefined) requireInt(weapon.minRange, 0, weapon.range, `${label}.minRange`);
  if (weapon.splash !== undefined) requireInt(weapon.splash, 0, MAX_RADIUS, `${label}.splash`);
  if (weapon.indirect !== undefined && typeof weapon.indirect !== 'boolean') throw new Error(`${label}.indirect must be a boolean`);
}

/** A unit (not a structure) without a weapon; range and hit points per second at least 1. */
function validateRepair(type: UnitTypeDef, repair: RepairDef, label: string): void {
  requireObject(repair, `${label}.repair`);
  if (type.structure !== undefined) throw new Error(`${label}: a structure does not repair`);
  requireInt(repair.range, 1, MAX_MAP_SIDE << 10, `${label}.repair.range`);
  requireInt(repair.hpPerSecond, 1, 1000000, `${label}.repair.hpPerSecond`);
  if (typeof repair.single !== 'boolean') throw new Error(`${label}.repair.single must be a boolean`);
}

const FACTION_KEYS: readonly (keyof FactionDef)[] = [
  'learningEvery',
  'learningPercent',
  'learningMaxPercent',
  'fieldRepairCapPercent',
  'fieldRepairDelayTicks',
  'fieldRepairPercentPerSecond',
  'refundPercent',
  'sharedXpPercent',
  'sharedXpRadius',
  'hardeningPercent',
  'powerGraceTicks',
  'powerSurplusPercent',
  'powerSurplusSpeed',
  'powerParkTicks',
  'contractsPercent',
];

/** Largest value of a faction mechanism: percents of power may pass 100 (a surplus of 150%, a speed of 115%). */
function factionKeyMax(key: keyof FactionDef): number {
  if (key === 'powerSurplusPercent' || key === 'powerSurplusSpeed') return 1000;
  if (key.endsWith('Percent') || key.endsWith('PerSecond')) return 100;
  return key === 'sharedXpRadius' ? MAX_MAP_SIDE << 10 : INT32_MAX;
}

/** Factions and player factions come together; every mechanism value is a non-negative integer, percents at most 100. Returns the count. */
function validateFactions(config: SimConfig): number {
  if ((config.factions === undefined) !== (config.playerFactions === undefined)) {
    throw new Error('config.factions and config.playerFactions must be given together');
  }
  if (config.factions === undefined) return 0;
  if (!Array.isArray(config.factions) || config.factions.length === 0 || config.factions.length > MAX_PLAYERS) {
    throw new Error(`config.factions must list 1 to ${MAX_PLAYERS} factions`);
  }
  config.factions.forEach((faction, f) => {
    requireObject(faction, `config.factions[${f}]`);
    for (const key of FACTION_KEYS) {
      requireInt(faction[key], 0, factionKeyMax(key), `config.factions[${f}].${key}`);
    }
  });
  return config.factions.length;
}

function validatePlayerFactions(playerFactions: readonly number[], players: number, factionCount: number): void {
  if (!Array.isArray(playerFactions) || playerFactions.length !== players) {
    throw new Error(`config.playerFactions must list one faction per player (${players})`);
  }
  playerFactions.forEach((f, p) => requireInt(f, 0, factionCount - 1, `config.playerFactions[${p}]`));
}

function validatePlayerTeams(teams: readonly number[]): void {
  if (!Array.isArray(teams) || teams.length === 0 || teams.length > MAX_PLAYERS) {
    throw new Error(`config.playerTeams must list 1 to ${MAX_PLAYERS} players`);
  }
  for (let i = 0; i < teams.length; i++) requireInt(teams[i], 0, 255, `config.playerTeams[${i}]`);
}

/** Merit thresholds: 1 to MAX_RANKS ranks, rank 1 at 0, each next one higher. */
function validateRankMerit(merit: readonly number[]): void {
  if (!Array.isArray(merit) || merit.length === 0 || merit.length > MAX_RANKS) throw new Error(`config.rankMerit must list 1 to ${MAX_RANKS} thresholds`);
  merit.forEach((value, k) => requireInt(value, k === 0 ? 0 : merit[k - 1] + 1, k === 0 ? 0 : INT32_MAX, `config.rankMerit[${k}]`));
}

/**
 * At most MAX_POWERS powers, each of a faction of the config. Each kind uses its own fields; the
 * others are 0 (or empty, or -1 for the anchor), so a power does exactly what its kind says.
 */
function validatePowers(powers: readonly PowerDef[], types: readonly UnitTypeDef[], damageTypes: number, armorClasses: number, factionCount: number): void {
  if (!Array.isArray(powers) || powers.length > MAX_POWERS) throw new Error(`config.powers must be an array of at most ${MAX_POWERS} powers`);
  if (powers.length > 0 && factionCount === 0) throw new Error('config.powers needs config.factions');
  const distance = MAX_MAP_SIDE << 10;
  powers.forEach((power, k) => {
    const label = `config.powers[${k}]`;
    requireObject(power, label);
    if (typeof power.id !== 'string' || power.id.length === 0) throw new Error(`${label}.id must be a non-empty string`);
    requireInt(power.faction, 0, factionCount - 1, `${label}.faction`);
    requireInt(power.rank, 1, MAX_RANKS, `${label}.rank`);
    requireInt(power.cooldownTicks, 1, MAX_BUILD_TICKS * 100, `${label}.cooldownTicks`);
    const kind = requireInt(power.kind, 0, POWER_KINDS - 1, `${label}.kind`);
    const uses = (field: string): boolean => POWER_FIELDS[kind].includes(field);
    const aim = POWER_AIMS[kind];
    requireInt(power.aim, aim === POWER_AIM_KNOWN ? POWER_AIM_ANY : aim, aim, `${label}.aim`);
    requireInt(power.stat, 0, kind === POWER_BOOST ? BOOST_STATS - 1 : 0, `${label}.stat`);
    requireInt(power.amount, uses('amount') ? 1 : 0, uses('amount') ? (kind === POWER_BOOST && power.stat === BOOST_REACH ? distance : MAX_START_CREDITS) : 0, `${label}.amount`);
    requireInt(power.radius, uses('radius') ? 1 : 0, uses('radius') ? distance : 0, `${label}.radius`);
    requireInt(power.durationTicks, uses('durationTicks') ? 1 : 0, uses('durationTicks') ? MAX_BUILD_TICKS : 0, `${label}.durationTicks`);
    requireInt(power.delayTicks, 0, uses('delayTicks') ? MAX_BUILD_TICKS : 0, `${label}.delayTicks`);
    requireInt(power.damage, uses('damage') ? 1 : 0, uses('damage') ? 1000000 : 0, `${label}.damage`);
    requireInt(power.damageType, 0, uses('damage') ? damageTypes - 1 : 0, `${label}.damageType`);
    requireInt(power.targets, uses('damage') ? 1 : 0, uses('damage') ? (1 << armorClasses) - 1 : 0, `${label}.targets`);
    requireInt(power.count, uses('count') ? 1 : 0, uses('count') ? MAX_ENTITIES_LIMIT : 0, `${label}.count`);
    const units = requireIndexList(power.units, `${label}.units`);
    if (uses('units') !== (units.length > 0)) throw new Error(`${label}.units: ${uses('units') ? 'expected at least one type' : 'this kind names no units'}`);
    units.forEach((value, u) => {
      const t = requireInt(value, 0, types.length - 1, `${label}.units[${u}]`);
      if (types[t].structure !== undefined) throw new Error(`${label}.units[${u}]: type ${t} is a structure`);
      if ((kind === POWER_SCOUT || kind === POWER_AIR_COVER) && types[t].air?.jet !== false) throw new Error(`${label}.units[${u}]: type ${t} must be a helicopter`);
    });
    if (uses('anchor')) {
      const t = requireInt(power.anchor, 0, types.length - 1, `${label}.anchor`);
      if (types[t].structure === undefined) throw new Error(`${label}.anchor: type ${t} is not a structure`);
    } else requireInt(power.anchor, -1, -1, `${label}.anchor`);
  });
}

/** The fields each power kind uses (PowerDef), by kind (POWER_CREDITS first); every other number is 0. */
const POWER_FIELDS: readonly (readonly string[])[] = [
  ['amount'],
  ['radius', 'delayTicks', 'damage'],
  ['amount', 'durationTicks'],
  ['units', 'anchor'],
  ['units', 'anchor', 'durationTicks'],
  ['units', 'durationTicks'],
  ['radius', 'durationTicks'],
  ['count'],
  ['radius', 'durationTicks'],
  ['amount', 'radius', 'durationTicks'],
];

/** The aim of each kind, by kind; POWER_AIM_KNOWN also allows POWER_AIM_ANY. */
const POWER_AIMS: readonly number[] = [
  POWER_AIM_NONE,
  POWER_AIM_KNOWN,
  POWER_AIM_NONE,
  POWER_AIM_NONE,
  POWER_AIM_KNOWN,
  POWER_AIM_KNOWN,
  POWER_AIM_KNOWN,
  POWER_AIM_UNITS,
  POWER_AIM_KNOWN,
  POWER_AIM_KNOWN,
];
