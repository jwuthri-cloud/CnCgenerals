// World state: public structure-of-arrays fields plus the private fields of the simulation.
import {
  ACQUISITION_CELL_TILES_SHIFT,
  AIR_FLYING,
  BOOST_STATS,
  AIR_NONE,
  DEFAULT_MAX_ENTITIES,
  FP_SHIFT,
  HARVEST_NONE,
  HARVEST_SEEK,
  NO_CHASE,
  NO_ENTITY,
  NEVER_SEEN,
  NO_FIELD,
  NO_NODE,
  NO_PAD,
  NO_POINT,
  NO_RALLY,
  NEUTRAL,
  ORDER_NONE,
  QUEUE_LIMIT,
  SEPARATION_CELL_TILES_SHIFT,
  SPEED_NORMAL,
  STATE_IDLE,
  WAYPOINT_LIMIT,
} from './constants.ts';
import { addFieldRef, createFlowCache, releaseFieldRef } from './flowfield.ts';
import type { FlowCache } from './flowfield.ts';
import { seedRandom } from './random.ts';
import { createGrid } from './spatial.ts';
import { axisTile } from './symmetry.ts';
import type { SpatialGrid } from './spatial.ts';
import type {
  AirDef,
  AnyCommand,
  BuildDef,
  CapturePoint,
  FactionDef,
  HarvesterDef,
  MapData,
  PowerDef,
  RepairDef,
  ResourceNode,
  SimConfig,
  StructureDef,
  StructureMemory,
  SuperweaponDef,
  UnitTypeDef,
  UpgradeDef,
  WeaponDef,
  World,
} from './types.ts';
import { requireInt, validateConfig } from './validate.ts';

const WORLD_BRAND: unique symbol = Symbol('sim.world');
const NO_TYPES: readonly number[] = Object.freeze([]);
export const NO_FACTION = -1;
/** The mechanisms of a player without a faction: all off. */
const NO_MECHANISMS: FactionDef = Object.freeze({
  learningEvery: 0,
  learningPercent: 0,
  learningMaxPercent: 0,
  fieldRepairCapPercent: 0,
  fieldRepairDelayTicks: 0,
  fieldRepairPercentPerSecond: 0,
  refundPercent: 0,
  sharedXpPercent: 0,
  sharedXpRadius: 0,
  hardeningPercent: 0,
  powerGraceTicks: 0,
  powerSurplusPercent: 0,
  powerSurplusSpeed: 0,
  powerParkTicks: 0,
  contractsPercent: 0,
});

/** Unit type properties unpacked into typed arrays, index = type index. */
type UnitTypeTable = {
  readonly armorClass: Int32Array;
  readonly maxHp: Int32Array;
  readonly radius: Int32Array;
  readonly speed: Int32Array;
  readonly sight: Int32Array;
  readonly hasWeapon: Uint8Array;
  readonly damage: Int32Array;
  readonly damageType: Int32Array;
  readonly targets: Int32Array; // armor class bit mask
  readonly range: Int32Array;
  readonly cooldownTicks: Int32Array;
  readonly minRange: Int32Array;
  readonly splash: Int32Array;
  readonly indirect: Uint8Array;
  /** Faction index of the type, or NO_FACTION. */
  readonly faction: Int32Array;
  readonly isVehicle: Uint8Array;
  readonly repairRange: Int32Array; // 0 = not a repair unit
  readonly repairHp: Int32Array;
  readonly repairSingle: Uint8Array;
  readonly survival: Uint8Array; // a structure that counts for survival (section 3.9)
  readonly power: Int32Array; // supply (> 0) or demand (< 0), section 3.1
  readonly powered: Uint8Array; // a structure whose weapon needs its owner's power on
  /** Largest radius of a type that is not a structure: the reach of separation. */
  readonly maxRadius: number;
  readonly isStructure: Uint8Array;
  readonly footprint: Int32Array; // tiles; 0 for a type that is not a structure
  readonly isDropOff: Uint8Array;
  /** Added to range and sight when the type is the target: its radius for a structure, else 0. */
  readonly edgeRadius: Int32Array;
  readonly maxEdgeRadius: number;
  readonly isHarvester: Uint8Array;
  readonly harvestCapacity: Int32Array;
  readonly gatherTicks: Int32Array;
  readonly buildable: Uint8Array; // the type has a build block
  readonly buildCost: Int32Array;
  readonly buildTicks: Int32Array;
  readonly requires: readonly (readonly number[])[];
  readonly produces: readonly (readonly number[])[];
  readonly anyStructure: boolean;
  readonly anyHarvester: boolean;
  readonly anyPower: boolean;
  // Income buildings (section 3.10); 0 and false for other types.
  readonly incomeCredits: Int32Array;
  readonly incomePerMinute: Int32Array;
  readonly incomeCap: Int32Array;
  readonly incomeBounty: Int32Array;
  readonly onSeep: Uint8Array;
  readonly anyIncome: boolean;
  /** Per structure type: the upgrades it researches. */
  readonly researches: readonly (readonly number[])[];
  // Aircraft (section 3.5); 0 for other types.
  readonly isAir: Uint8Array;
  readonly isJet: Uint8Array;
  readonly clip: Int32Array;
  readonly rearmTicks: Int32Array;
  readonly runSpacing: Int32Array;
  readonly pads: Int32Array; // per structure type: jet pads
  readonly anyAir: boolean;
  /** Per type: its superweapon (section 3.6), or null. */
  readonly superweapon: readonly (SuperweaponDef | null)[];
  readonly anySuperweapon: boolean;
};

/** A superweapon use under way (superweapons.ts); the public view is SuperweaponStrike. */
export type Strike = {
  readonly player: number;
  readonly source: number;
  readonly typeIndex: number;
  readonly x: number;
  readonly y: number;
  readonly anchor: number;
  nextTick: number;
  shotsLeft: number;
};

/** A power effect at a point (powers.ts); the public view is PowerZone. A heal's next pulse is nextTick. */
export type Zone = {
  readonly player: number;
  readonly power: number;
  readonly x: number;
  readonly y: number;
  readonly startTick: number;
  readonly endTick: number;
  nextTick: number;
};

export type WorldState = World & {
  readonly [WORLD_BRAND]: true;
  /**
   * A private copy of config.map. Object.freeze does not freeze the bytes of a typed array, so
   * config.map.passable can still be written from outside; the blocked-tile state (ground) is
   * restored from this copy, which nothing outside the simulation can reach.
   */
  readonly map: MapData;
  /**
   * The map with the blocked tiles of section 4.1: passable[t] is 1 when the map tile is
   * passable and no live structure covers it. Movement, spawning, goal tiles and flow fields read it.
   */
  readonly ground: MapData;
  /** The blocked tiles changed since flow fields and orders were last updated (section 4.1). */
  groundChanged: boolean;
  readonly types: UnitTypeTable;
  /** Armor table percent of damage type d against armor class a at d * armorClasses + a. */
  readonly armorPercent: Int32Array;
  readonly armorClasses: number;
  readonly playerCount: number;
  /**
   * The world uses a match feature (section 4.10): a structure or harvester type, resources,
   * start credits, or a build or train command. Only then is the match state hashed.
   */
  matchRules: boolean;
  // Private per-entity fields (order, goalX and goalY are public: World).
  /** Distance to the goal at which the order counts as done. */
  readonly arriveRadius: Int32Array;
  /** Flow cache slot of the order, or NO_FIELD. */
  readonly fieldSlot: Int32Array;
  readonly target: Int32Array; // entity index or NO_ENTITY
  readonly cooldown: Int32Array; // ticks until the weapon may fire
  /** While chasing: the smallest distance to the target so far; NO_CHASE otherwise. */
  readonly chaseBest: Int32Array;
  /** While chasing: ticks since chaseBest last fell. */
  readonly chaseStall: Int32Array;
  /** A target the unit gave up chasing (see CHASE_PATIENCE_TICKS), or NO_ENTITY. */
  readonly ignoredTarget: Int32Array;
  /** Production queue of entity i: type indices at queueType[i * QUEUE_LIMIT ..]. */
  readonly queueType: Uint16Array;
  readonly queueLength: Uint8Array;
  /** Credits paid for each queue entry, refunded in full on cancel; not hashed (credits are). */
  readonly queuePaid: Int32Array;
  /** Ticks left for the first queue entry; 0 while it waits for a free exit tile. */
  readonly queueTimer: Int32Array;
  readonly harvestState: Uint8Array; // HARVEST_*
  readonly harvestTimer: Int32Array; // gather ticks left
  readonly harvestNode: Int32Array; // node of the trip, or NO_NODE
  readonly harvestDock: Int32Array; // drop-off structure of the trip, or NO_ENTITY
  /** Build ticks owed, in percent: a structure gains its owner's speed percent per tick and builds one tick per 100. */
  readonly buildProgress: Int32Array;
  /** The last power step at which the unit was moving (a unit with power supplies once parked). */
  readonly stillSince: Int32Array;
  /** The last tick the entity fired or was hit (field repair waits for calm). */
  readonly lastCombatTick: Int32Array;
  /** Per-tick scratch: the entity whose hit brought this one to 0 hit points this tick, or NO_ENTITY. */
  readonly killer: Int32Array;
  // Jets (air.ts): ticks on the pad toward the next round, 1 while on a bomb run, and the run's step per bomb.
  readonly rearmTimer: Int32Array;
  readonly running: Uint8Array;
  readonly runStepX: Int32Array;
  readonly runStepY: Int32Array;
  // Private per-player fields.
  /** Faction mechanisms of each player (all 0 without factions). */
  readonly playerFaction: readonly FactionDef[];
  /** Faction index of each player, or NO_FACTION. */
  readonly playerFactionIndex: Int32Array;
  /** Units of each type trained by each player, at player * typeCount + type (production learning). */
  readonly trained: Int32Array;
  /** Per player, set by the power step: 1 = powered defences and the other switch-offs of section 3.1 are off. */
  readonly switchedOff: Uint8Array;
  /** Per player, set by the power step: production speed percent (section 3.1). */
  readonly speedPercent: Int32Array;
  /** 1 once the player has owned a structure (section 4.8). */
  readonly ownedStructure: Uint8Array;
  /** Live structures, complete or under construction. */
  readonly liveStructures: Int32Array;
  /** Per tile: the resource node on it, or NO_NODE. */
  readonly nodeAtTile: Int32Array;
  // Upgrades (upgrades.ts): per player and upgrade, 1 once researched; the bonus channel per
  // player and type (at player * typeCount + type) and per player; all follow from `researched`.
  readonly upgradeCount: number;
  readonly researched: Uint8Array;
  readonly bonusHp: Int32Array; // percent
  readonly bonusDamage: Int32Array; // percent
  readonly bonusSpeed: Int32Array; // percent
  readonly bonusRange: Int32Array; // fixed point
  readonly bonusSight: Int32Array; // fixed point
  readonly bonusPower: Int32Array; // supply
  readonly bonusHarvest: Int32Array; // per player, percent
  readonly bonusRepairCap: Int32Array; // per player, percent points
  /** Per tile: 1 on an oil seep. */
  readonly seepAtTile: Uint8Array;
  // Superweapons (superweapons.ts): per entity, ticks of charge left (0 = ready); the uses under way, in firing order.
  readonly swCharge: Int32Array;
  readonly strikes: Strike[];
  // Rank powers (powers.ts): per player and power (at player * powerCount + power) 1 once bought and
  // the tick from which it may be used again; per player and BOOST_* stat (at player * BOOST_STATS + stat)
  // the tick at which a boost ends and its amount; per entity the tick until which it cannot fire
  // (a jam) and the tick at which a summoned unit leaves (0 = never); the effects at a point under way.
  readonly powerCount: number;
  readonly powerOwned: Uint8Array;
  readonly powerReady: Int32Array;
  readonly boostUntil: Int32Array;
  readonly boostAmount: Int32Array;
  readonly jamUntil: Int32Array;
  readonly leaveTick: Int32Array;
  readonly zones: Zone[];
  /** Merit needed per rank (config.rankMerit, default [0]). */
  readonly rankMerit: readonly number[];
  // Private per-point fields (capture.ts).
  readonly pointKind: Int32Array;
  readonly pointTileX: Int32Array;
  readonly pointTileY: Int32Array;
  /** 1 once the point's first-capture bonus is paid. */
  readonly pointClaimed: Uint8Array;
  /** The captor's hit points at the end of the last capture step: a drop is damage. */
  readonly pointCaptorHp: Int32Array;
  // Free entity indices; spawning pops the most recently freed one.
  readonly freeStack: Int32Array;
  freeCount: number;
  random: number;
  /** Commands not yet run, sorted by (tick, player, seq) descending: the next one is last. */
  readonly pending: AnyCommand[];
  /** Grid of live entities that are not structures, for separation. */
  readonly grid: SpatialGrid;
  /** Grid with one layer per team, so that target acquisition reads only enemies. */
  readonly acquisitionGrid: SpatialGrid;
  readonly flow: FlowCache;
  // Per-tick scratch, fully rewritten every tick before it is read.
  readonly engagement: Uint8Array; // ENGAGE_*
  readonly deltaX: Int32Array;
  readonly deltaY: Int32Array;
  readonly pushX: Int32Array;
  readonly pushY: Int32Array;
  /** Scratch for duplicate checks in issueCommand; all zero between calls. */
  readonly commandMark: Uint8Array;
  // Vision (vision.ts). Not hashed: no rule of the simulation reads it.
  /** Per entity index: how many entities have used the index (the play layer's entity serial). */
  readonly serial: Uint32Array;
  /** Per player and tile, at player * width * height + tile: the last tick the tile was seen, or NEVER_SEEN. */
  readonly seenTick: Int32Array;
  /** Per player: the enemy structures it knows of, as last seen (vision.ts). */
  readonly memory: StructureMemory[][];
};

/**
 * Validates the config and builds a world on a frozen copy of it, so that later changes to
 * the caller's objects cannot reach the simulation.
 */
export function createWorld(config: SimConfig): World {
  validateConfig(config);
  const own = copyConfig(config);
  const capacity = own.maxEntities ?? DEFAULT_MAX_ENTITIES;
  const map = copyMap(own.map);
  const ground = copyMap(own.map);
  const players = own.playerTeams.length;
  const types = buildTypeTable(own.unitTypes);
  const resources = own.resources ?? [];
  const points = own.capturePoints ?? [];
  const upgrades = own.upgrades ?? [];
  const powers = own.powers ?? [];
  const seeps = own.oilSeeps ?? [];
  const typeSlots = players * own.unitTypes.length;
  const startCredits = own.startCredits ?? 0;
  const factions = own.factions ?? [];
  const playerFactionIndex = Int32Array.from(own.playerTeams, (_, p) => own.playerFactions?.[p] ?? NO_FACTION);
  const state: WorldState = {
    [WORLD_BRAND]: true,
    config: own,
    tick: 0,
    capacity,
    highWater: 0,
    alive: new Uint8Array(capacity),
    typeIndex: new Uint16Array(capacity),
    owner: new Uint8Array(capacity),
    x: new Int32Array(capacity),
    y: new Int32Array(capacity),
    facing: new Uint16Array(capacity),
    hp: new Int32Array(capacity),
    state: new Uint8Array(capacity),
    credits: new Int32Array(players).fill(startCredits),
    defeated: new Uint8Array(players),
    rejected: new Int32Array(players),
    constructionLeft: new Int32Array(capacity),
    cargo: new Int32Array(capacity),
    resourceCount: resources.length,
    resourceTileX: Int32Array.from(resources, (node) => node.tileX),
    resourceTileY: Int32Array.from(resources, (node) => node.tileY),
    resourceAmount: Int32Array.from(resources, (node) => node.amount),
    xp: new Int32Array(capacity),
    powerSupply: new Int32Array(players),
    powerDemand: new Int32Array(players),
    powerDeficitTicks: new Int32Array(players),
    pointCount: points.length,
    pointOwner: new Int32Array(points.length).fill(NEUTRAL),
    pointProgress: new Int32Array(points.length),
    pointCaptor: new Int32Array(points.length).fill(NO_ENTITY),
    capturePoint: new Int32Array(capacity).fill(NO_POINT),
    airState: new Uint8Array(capacity),
    ammo: new Int32Array(capacity),
    home: new Int32Array(capacity).fill(NO_ENTITY),
    pad: new Int32Array(capacity).fill(NO_PAD),
    rallyX: new Int32Array(capacity).fill(NO_RALLY),
    rallyY: new Int32Array(capacity),
    attackTarget: new Int32Array(capacity).fill(NO_ENTITY),
    patrolX: new Int32Array(capacity),
    patrolY: new Int32Array(capacity),
    wpCount: new Uint8Array(capacity),
    wpOrder: new Uint8Array(capacity * WAYPOINT_LIMIT),
    wpX: new Int32Array(capacity * WAYPOINT_LIMIT),
    wpY: new Int32Array(capacity * WAYPOINT_LIMIT),
    wpRef: new Int32Array(capacity * WAYPOINT_LIMIT),
    merit: new Int32Array(players),
    map,
    ground,
    groundChanged: false,
    types,
    armorPercent: Int32Array.from(own.armorTable.flat()),
    armorClasses: own.armorTable[0].length,
    playerCount: players,
    matchRules:
      types.anyStructure ||
      types.anyHarvester ||
      types.anyPower ||
      types.anyAir ||
      resources.length > 0 ||
      points.length > 0 ||
      startCredits > 0 ||
      factions.length > 0 ||
      upgrades.length > 0 ||
      powers.length > 0,
    order: new Uint8Array(capacity),
    goalX: new Int32Array(capacity),
    goalY: new Int32Array(capacity),
    arriveRadius: new Int32Array(capacity),
    fieldSlot: new Int32Array(capacity).fill(NO_FIELD),
    target: new Int32Array(capacity).fill(NO_ENTITY),
    cooldown: new Int32Array(capacity),
    chaseBest: new Int32Array(capacity).fill(NO_CHASE),
    chaseStall: new Int32Array(capacity),
    ignoredTarget: new Int32Array(capacity).fill(NO_ENTITY),
    queueType: new Uint16Array(capacity * QUEUE_LIMIT),
    queueLength: new Uint8Array(capacity),
    queuePaid: new Int32Array(capacity * QUEUE_LIMIT),
    queueTimer: new Int32Array(capacity),
    harvestState: new Uint8Array(capacity),
    harvestTimer: new Int32Array(capacity),
    harvestNode: new Int32Array(capacity).fill(NO_NODE),
    harvestDock: new Int32Array(capacity).fill(NO_ENTITY),
    buildProgress: new Int32Array(capacity),
    stillSince: new Int32Array(capacity),
    lastCombatTick: new Int32Array(capacity),
    killer: new Int32Array(capacity).fill(NO_ENTITY),
    rearmTimer: new Int32Array(capacity),
    running: new Uint8Array(capacity),
    runStepX: new Int32Array(capacity),
    runStepY: new Int32Array(capacity),
    playerFaction: Array.from(playerFactionIndex, (f) => (f === NO_FACTION ? NO_MECHANISMS : factions[f])),
    playerFactionIndex,
    trained: new Int32Array(players * own.unitTypes.length),
    switchedOff: new Uint8Array(players),
    speedPercent: new Int32Array(players).fill(SPEED_NORMAL),
    ownedStructure: new Uint8Array(players),
    liveStructures: new Int32Array(players),
    nodeAtTile: nodeTileIndex(map, resources),
    upgradeCount: upgrades.length,
    researched: new Uint8Array(players * upgrades.length),
    bonusHp: new Int32Array(typeSlots),
    bonusDamage: new Int32Array(typeSlots),
    bonusSpeed: new Int32Array(typeSlots),
    bonusRange: new Int32Array(typeSlots),
    bonusSight: new Int32Array(typeSlots),
    bonusPower: new Int32Array(typeSlots),
    bonusHarvest: new Int32Array(players),
    bonusRepairCap: new Int32Array(players),
    seepAtTile: seepTileIndex(map, seeps),
    swCharge: new Int32Array(capacity),
    strikes: [],
    powerCount: powers.length,
    powerOwned: new Uint8Array(players * powers.length),
    powerReady: new Int32Array(players * powers.length),
    boostUntil: new Int32Array(players * BOOST_STATS),
    boostAmount: new Int32Array(players * BOOST_STATS),
    jamUntil: new Int32Array(capacity),
    leaveTick: new Int32Array(capacity),
    zones: [],
    rankMerit: own.rankMerit ?? [0],
    pointKind: Int32Array.from(points, (point) => point.kind),
    pointTileX: Int32Array.from(points, (point) => point.tileX),
    pointTileY: Int32Array.from(points, (point) => point.tileY),
    pointClaimed: new Uint8Array(points.length),
    pointCaptorHp: new Int32Array(points.length),
    freeStack: new Int32Array(capacity),
    freeCount: 0,
    random: seedRandom(own.seed),
    pending: [],
    grid: createGrid(map.width, map.height, SEPARATION_CELL_TILES_SHIFT, new Uint8Array(players), types.isStructure, capacity),
    acquisitionGrid: createGrid(
      map.width,
      map.height,
      ACQUISITION_CELL_TILES_SHIFT,
      teamLayers(own.playerTeams),
      new Uint8Array(own.unitTypes.length),
      capacity,
    ),
    flow: createFlowCache(ground),
    engagement: new Uint8Array(capacity),
    deltaX: new Int32Array(capacity),
    deltaY: new Int32Array(capacity),
    pushX: new Int32Array(capacity),
    pushY: new Int32Array(capacity),
    commandMark: new Uint8Array(capacity),
    serial: new Uint32Array(capacity),
    seenTick: new Int32Array(players * map.width * map.height).fill(NEVER_SEEN),
    memory: own.playerTeams.map(() => []),
  };
  return state;
}

/** A frozen deep copy of a validated config; the map gets its own passable array. */
function copyConfig(config: SimConfig): SimConfig {
  const copy: SimConfig = {
    seed: config.seed,
    map: copyMap(config.map),
    unitTypes: Object.freeze(config.unitTypes.map(copyUnitType)),
    armorTable: Object.freeze(config.armorTable.map((row) => Object.freeze(row.slice()))),
    playerTeams: Object.freeze(config.playerTeams.slice()),
  };
  if (config.maxEntities !== undefined) copy.maxEntities = config.maxEntities;
  if (config.resources !== undefined) copy.resources = Object.freeze(config.resources.map(copyResourceNode));
  if (config.startCredits !== undefined) copy.startCredits = config.startCredits;
  if (config.maxUnitsPerPlayer !== undefined) copy.maxUnitsPerPlayer = config.maxUnitsPerPlayer;
  if (config.factions !== undefined) copy.factions = Object.freeze(config.factions.map((f) => Object.freeze({ ...f })));
  if (config.playerFactions !== undefined) copy.playerFactions = Object.freeze(config.playerFactions.slice());
  if (config.capturePoints !== undefined) copy.capturePoints = Object.freeze(config.capturePoints.map(copyCapturePoint));
  if (config.upgrades !== undefined) copy.upgrades = Object.freeze(config.upgrades.map(copyUpgrade));
  if (config.oilSeeps !== undefined) copy.oilSeeps = Object.freeze(config.oilSeeps.map((s) => Object.freeze({ tileX: s.tileX, tileY: s.tileY })));
  if (config.superweapons !== undefined) copy.superweapons = config.superweapons;
  if (config.powers !== undefined) copy.powers = Object.freeze(config.powers.map(copyPower));
  if (config.rankMerit !== undefined) copy.rankMerit = Object.freeze(config.rankMerit.slice());
  return Object.freeze(copy);
}

/** A frozen map object with its own passable array. */
function copyMap(map: MapData): MapData {
  return Object.freeze({ width: map.width, height: map.height, passable: Uint8Array.from(map.passable) });
}

function copyUnitType(def: UnitTypeDef): UnitTypeDef {
  const { id, armorClass, maxHp, radius, speed, sight, weapon } = def;
  const weaponCopy = weapon === null ? null : Object.freeze(copyWeapon(weapon));
  const copy: UnitTypeDef = { id, armorClass, maxHp, radius, speed, sight, weapon: weaponCopy };
  if (def.faction !== undefined) copy.faction = def.faction;
  if (def.vehicle !== undefined) copy.vehicle = def.vehicle;
  if (def.power !== undefined) copy.power = def.power;
  if (def.repair !== undefined) copy.repair = copyRepair(def.repair);
  if (def.air !== undefined) copy.air = copyAir(def.air);
  if (def.structure !== undefined) copy.structure = copyStructure(def.structure);
  if (def.harvester !== undefined) copy.harvester = copyHarvester(def.harvester);
  if (def.build !== undefined) copy.build = copyBuild(def.build);
  return Object.freeze(copy);
}

/** A copy with the optional fields only where the input has them, so a copied config equals its input. */
function copyWeapon(weapon: WeaponDef): WeaponDef {
  const { damage, damageType, targets, range, cooldownTicks } = weapon;
  const copy: WeaponDef = { damage, damageType, targets, range, cooldownTicks };
  if (weapon.minRange !== undefined) copy.minRange = weapon.minRange;
  if (weapon.splash !== undefined) copy.splash = weapon.splash;
  if (weapon.indirect !== undefined) copy.indirect = weapon.indirect;
  return copy;
}

function copyStructure(def: StructureDef): StructureDef {
  const copy: StructureDef = { footprint: def.footprint, dropOff: def.dropOff, produces: Object.freeze(def.produces.slice()) };
  if (def.survival !== undefined) copy.survival = def.survival;
  if (def.powered !== undefined) copy.powered = def.powered;
  if (def.income !== undefined) copy.income = Object.freeze({ ...def.income });
  if (def.researches !== undefined) copy.researches = Object.freeze(def.researches.slice());
  if (def.pads !== undefined) copy.pads = def.pads;
  if (def.superweapon !== undefined) {
    const sw = def.superweapon;
    copy.superweapon = Object.freeze({ ...sw, units: Object.freeze(sw.units.slice()), anchors: Object.freeze(sw.anchors.slice()) });
  }
  return Object.freeze(copy);
}

function copyUpgrade(def: UpgradeDef): UpgradeDef {
  const { id, cost, ticks, stat, amount } = def;
  return Object.freeze({ id, cost, ticks, stat, amount, types: Object.freeze(def.types.slice()) });
}

function copyPower(def: PowerDef): PowerDef {
  return Object.freeze({ ...def, units: Object.freeze(def.units.slice()) });
}

function copyRepair(def: RepairDef): RepairDef {
  return Object.freeze({ range: def.range, hpPerSecond: def.hpPerSecond, single: def.single });
}

function copyAir(def: AirDef): AirDef {
  return Object.freeze({ jet: def.jet, clip: def.clip, rearmTicks: def.rearmTicks, runSpacing: def.runSpacing });
}

function copyHarvester(def: HarvesterDef): HarvesterDef {
  return Object.freeze({ capacity: def.capacity, gatherTicks: def.gatherTicks });
}

function copyBuild(def: BuildDef): BuildDef {
  return Object.freeze({ cost: def.cost, ticks: def.ticks, requires: Object.freeze(def.requires.slice()) });
}

function copyResourceNode(node: ResourceNode): ResourceNode {
  return Object.freeze({ tileX: node.tileX, tileY: node.tileY, amount: node.amount });
}

function copyCapturePoint(point: CapturePoint): CapturePoint {
  return Object.freeze({ kind: point.kind, tileX: point.tileX, tileY: point.tileY });
}

function seepTileIndex(map: MapData, seeps: readonly { tileX: number; tileY: number }[]): Uint8Array {
  const index = new Uint8Array(map.width * map.height);
  for (const seep of seeps) index[seep.tileY * map.width + seep.tileX] = 1;
  return index;
}

function nodeTileIndex(map: MapData, resources: readonly ResourceNode[]): Int32Array {
  const index = new Int32Array(map.width * map.height).fill(NO_NODE);
  resources.forEach((node, n) => {
    index[node.tileY * map.width + node.tileX] = n;
  });
  return index;
}

/** Layer per player for the acquisition grid: the rank of the player's team id among all team ids. */
function teamLayers(playerTeams: readonly number[]): Uint8Array {
  const teamIds = playerTeams.toSorted((a, b) => a - b).filter((team, k, sorted) => k === 0 || team !== sorted[k - 1]);
  return Uint8Array.from(playerTeams, (team) => teamIds.indexOf(team));
}

function buildTypeTable(types: readonly UnitTypeDef[]): UnitTypeTable {
  const count = types.length;
  const table = {
    armorClass: new Int32Array(count),
    maxHp: new Int32Array(count),
    radius: new Int32Array(count),
    speed: new Int32Array(count),
    sight: new Int32Array(count),
    hasWeapon: new Uint8Array(count),
    damage: new Int32Array(count),
    damageType: new Int32Array(count),
    targets: new Int32Array(count),
    range: new Int32Array(count),
    cooldownTicks: new Int32Array(count),
    minRange: new Int32Array(count),
    splash: new Int32Array(count),
    indirect: new Uint8Array(count),
    faction: new Int32Array(count).fill(NO_FACTION),
    isVehicle: new Uint8Array(count),
    repairRange: new Int32Array(count),
    repairHp: new Int32Array(count),
    repairSingle: new Uint8Array(count),
    survival: new Uint8Array(count),
    power: new Int32Array(count),
    powered: new Uint8Array(count),
    isStructure: new Uint8Array(count),
    footprint: new Int32Array(count),
    isDropOff: new Uint8Array(count),
    edgeRadius: new Int32Array(count),
    isHarvester: new Uint8Array(count),
    harvestCapacity: new Int32Array(count),
    gatherTicks: new Int32Array(count),
    buildable: new Uint8Array(count),
    buildCost: new Int32Array(count),
    buildTicks: new Int32Array(count),
    incomeCredits: new Int32Array(count),
    incomePerMinute: new Int32Array(count),
    incomeCap: new Int32Array(count),
    incomeBounty: new Int32Array(count),
    onSeep: new Uint8Array(count),
    isAir: new Uint8Array(count),
    isJet: new Uint8Array(count),
    clip: new Int32Array(count),
    rearmTicks: new Int32Array(count),
    runSpacing: new Int32Array(count),
    pads: new Int32Array(count),
  };
  let maxRadius = 0;
  let maxEdgeRadius = 0;
  for (let t = 0; t < count; t++) {
    const def = types[t];
    table.armorClass[t] = def.armorClass;
    table.maxHp[t] = def.maxHp;
    table.radius[t] = def.radius;
    table.speed[t] = def.speed;
    table.sight[t] = def.sight;
    if (def.weapon !== null) {
      table.hasWeapon[t] = 1;
      table.damage[t] = def.weapon.damage;
      table.damageType[t] = def.weapon.damageType;
      table.targets[t] = def.weapon.targets;
      table.range[t] = def.weapon.range;
      table.cooldownTicks[t] = def.weapon.cooldownTicks;
      table.minRange[t] = def.weapon.minRange ?? 0;
      table.splash[t] = def.weapon.splash ?? 0;
      table.indirect[t] = def.weapon.indirect === true ? 1 : 0;
    }
    if (def.faction !== undefined) table.faction[t] = def.faction;
    if (def.vehicle === true) table.isVehicle[t] = 1;
    table.power[t] = def.power ?? 0;
    if (def.repair !== undefined) {
      table.repairRange[t] = def.repair.range;
      table.repairHp[t] = def.repair.hpPerSecond;
      table.repairSingle[t] = def.repair.single ? 1 : 0;
    }
    if (def.structure !== undefined) {
      table.isStructure[t] = 1;
      table.footprint[t] = def.structure.footprint;
      table.isDropOff[t] = def.structure.dropOff ? 1 : 0;
      table.pads[t] = def.structure.pads ?? 0;
      table.survival[t] = def.structure.survival === false ? 0 : 1;
      table.powered[t] = def.structure.powered === true ? 1 : 0;
      table.edgeRadius[t] = def.radius;
      maxEdgeRadius = Math.max(maxEdgeRadius, def.radius);
      const income = def.structure.income;
      if (income !== undefined) {
        table.incomeCredits[t] = income.credits;
        table.incomePerMinute[t] = income.perMinute;
        table.incomeCap[t] = income.cap;
        table.incomeBounty[t] = income.bountyPercent;
        table.onSeep[t] = income.onSeep ? 1 : 0;
      }
    } else {
      maxRadius = Math.max(maxRadius, def.radius);
    }
    if (def.air !== undefined) {
      table.isAir[t] = 1;
      table.isJet[t] = def.air.jet ? 1 : 0;
      table.clip[t] = def.air.clip;
      table.rearmTicks[t] = def.air.rearmTicks;
      table.runSpacing[t] = def.air.runSpacing;
    }
    if (def.harvester !== undefined) {
      table.isHarvester[t] = 1;
      table.harvestCapacity[t] = def.harvester.capacity;
      table.gatherTicks[t] = def.harvester.gatherTicks;
    }
    if (def.build !== undefined) {
      table.buildable[t] = 1;
      table.buildCost[t] = def.build.cost;
      table.buildTicks[t] = def.build.ticks;
    }
  }
  return {
    ...table,
    maxRadius,
    maxEdgeRadius,
    requires: types.map((def) => def.build?.requires ?? NO_TYPES),
    produces: types.map((def) => def.structure?.produces ?? NO_TYPES),
    anyStructure: table.isStructure.includes(1),
    anyHarvester: table.isHarvester.includes(1),
    anyPower: table.power.some((p) => p !== 0),
    anyIncome: types.some((def) => def.structure?.income !== undefined),
    researches: types.map((def) => def.structure?.researches ?? NO_TYPES),
    anyAir: table.isAir.includes(1),
    superweapon: types.map((def) => def.structure?.superweapon ?? null),
    anySuperweapon: types.some((def) => def.structure?.superweapon !== undefined),
  };
}

/** The private state behind a World. Throws if the object was not made by createWorld. */
export function toState(world: World): WorldState {
  if (typeof world !== 'object' || world === null || (world as Partial<WorldState>)[WORLD_BRAND] !== true) {
    throw new Error('world must be created by createWorld');
  }
  return world as WorldState;
}

/** The tile that holds the point (x, y); a point on a tile boundary is resolved by axisTile. */
export function tileOf(state: WorldState, x: number, y: number): number {
  const { width, height } = state.map;
  return axisTile(y, height, x, width) * width + axisTile(x, width, y, height);
}

export function spawnUnit(world: World, typeIndex: number, owner: number, x: number, y: number): number {
  const state = toState(world);
  const { unitTypes, playerTeams } = state.config;
  const { map } = state;
  requireInt(typeIndex, 0, unitTypes.length - 1, 'spawnUnit typeIndex');
  requireInt(owner, 0, playerTeams.length - 1, 'spawnUnit owner');
  requireInt(x, 0, (map.width << FP_SHIFT) - 1, 'spawnUnit x');
  requireInt(y, 0, (map.height << FP_SHIFT) - 1, 'spawnUnit y');
  if (state.types.isStructure[typeIndex] === 1) {
    throw new Error(`spawnUnit: type ${typeIndex} (${unitTypes[typeIndex].id}) is a structure; use spawnStructure`);
  }
  if (state.ground.passable[tileOf(state, x, y)] !== 1) {
    throw new Error(`spawnUnit: tile at (${x}, ${y}) is blocked`);
  }
  requireFreeIndex(state, 'spawnUnit');
  return addEntity(state, typeIndex, owner, x, y);
}

export function requireFreeIndex(state: WorldState, label: string): void {
  if (!hasFreeIndex(state)) throw new Error(`${label}: world is full (capacity ${state.capacity})`);
}

/** Creates an entity on a free index with every field reset; the caller has checked the input and the free index. */
export function addEntity(state: WorldState, typeIndex: number, owner: number, x: number, y: number): number {
  const index = takeFreeIndex(state);
  state.serial[index] += 1;
  state.alive[index] = 1;
  state.typeIndex[index] = typeIndex;
  state.owner[index] = owner;
  state.x[index] = x;
  state.y[index] = y;
  state.facing[index] = 0;
  // Max hit points with the owner's upgrades (upgrades.ts maxHpOf).
  state.hp[index] = Math.trunc((state.types.maxHp[typeIndex] * (100 + state.bonusHp[owner * state.types.maxHp.length + typeIndex])) / 100);
  state.state[index] = STATE_IDLE;
  state.order[index] = ORDER_NONE;
  state.goalX[index] = 0;
  state.goalY[index] = 0;
  state.arriveRadius[index] = 0;
  state.fieldSlot[index] = NO_FIELD;
  state.target[index] = NO_ENTITY;
  state.cooldown[index] = 0;
  state.chaseBest[index] = NO_CHASE;
  state.chaseStall[index] = 0;
  state.ignoredTarget[index] = NO_ENTITY;
  state.constructionLeft[index] = 0;
  state.cargo[index] = 0;
  state.queueLength[index] = 0;
  state.queueTimer[index] = 0;
  state.harvestState[index] = state.types.isHarvester[typeIndex] === 1 ? HARVEST_SEEK : HARVEST_NONE;
  state.harvestTimer[index] = 0;
  state.harvestNode[index] = NO_NODE;
  state.harvestDock[index] = NO_ENTITY;
  state.xp[index] = 0;
  state.buildProgress[index] = 0;
  state.stillSince[index] = state.tick;
  state.lastCombatTick[index] = state.tick;
  state.killer[index] = NO_ENTITY;
  state.capturePoint[index] = NO_POINT;
  const jet = state.types.isJet[typeIndex] === 1;
  state.airState[index] = jet ? AIR_FLYING : AIR_NONE;
  state.ammo[index] = state.types.clip[typeIndex];
  state.home[index] = NO_ENTITY;
  state.pad[index] = NO_PAD;
  state.rearmTimer[index] = 0;
  state.running[index] = 0;
  state.runStepX[index] = 0;
  state.runStepY[index] = 0;
  state.swCharge[index] = 0;
  state.jamUntil[index] = 0;
  state.leaveTick[index] = 0;
  state.rallyX[index] = NO_RALLY;
  state.rallyY[index] = 0;
  state.attackTarget[index] = NO_ENTITY;
  state.patrolX[index] = 0;
  state.patrolY[index] = 0;
  state.wpCount[index] = 0;
  return index;
}

/** An entity index is free for addEntity. */
export function hasFreeIndex(state: WorldState): boolean {
  return state.freeCount > 0 || state.highWater < state.capacity;
}

function takeFreeIndex(state: WorldState): number {
  if (state.freeCount > 0) {
    state.freeCount -= 1;
    return state.freeStack[state.freeCount];
  }
  requireFreeIndex(state, 'addEntity');
  state.highWater += 1;
  return state.highWater - 1;
}

export function countAlive(world: World, owner: number): number {
  const state = toState(world);
  requireInt(owner, 0, state.config.playerTeams.length - 1, 'countAlive owner');
  let count = 0;
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] === 1 && state.owner[i] === owner) count += 1;
  }
  return count;
}

/** The entity is alive and of a structure type. */
export function isStructure(state: WorldState, i: number): boolean {
  return state.alive[i] === 1 && state.types.isStructure[state.typeIndex[i]] === 1;
}

/** Replaces the order of entity `i` with one that follows the flow field in `slot`. */
export function setOrder(
  state: WorldState,
  i: number,
  order: number,
  slot: number,
  goalX: number,
  goalY: number,
  arriveRadius: number,
): void {
  clearOrder(state, i);
  // An aircraft's order has no flow field (it flies straight, section 3.5).
  if (slot !== NO_FIELD) addFieldRef(state.flow, slot);
  state.order[i] = order;
  state.fieldSlot[i] = slot;
  state.goalX[i] = goalX;
  state.goalY[i] = goalY;
  state.arriveRadius[i] = arriveRadius;
}

export function clearOrder(state: WorldState, i: number): void {
  if (state.fieldSlot[i] !== NO_FIELD) releaseFieldRef(state.flow, state.fieldSlot[i]);
  state.order[i] = ORDER_NONE;
  state.attackTarget[i] = NO_ENTITY;
  state.fieldSlot[i] = NO_FIELD;
  state.goalX[i] = 0;
  state.goalY[i] = 0;
  state.arriveRadius[i] = 0;
}

/** Sets the target of entity `i` and restarts the chase bookkeeping when the target changes. */
export function setTarget(state: WorldState, i: number, target: number): void {
  if (state.target[i] === target) return;
  state.target[i] = target;
  state.chaseBest[i] = NO_CHASE;
  state.chaseStall[i] = 0;
}
