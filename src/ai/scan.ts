// One pass over the entity arrays per think. The result is reused by every rule of that think.
// Enemies are read only through the player's own vision (milestone-1 section 3.8, rule 1):
// units seen now, structures seen now or remembered.
import {
  AIR_DOCKED,
  AIR_RETURNING,
  FP_ONE,
  STATE_IDLE,
  STATE_MOVING,
  TICKS_PER_SECOND,
  productionQueueEntry,
  productionQueueLength,
  rememberedStructures,
  seesEntity,
} from '../sim/index.ts';
import type { StructureMemory, World } from '../sim/index.ts';
import type { Roles } from './roles.ts';

const NONE = -1;

// A moving harvester that stays within STUCK_DISTANCE on both axes for STUCK_THINKS thinks in
// a row is stuck: two harvesters that meet exactly head-on push each other back for good.
const STUCK_DISTANCE = FP_ONE >> 2;
const STUCK_THINKS = 20;
// Enemy combat units seen within this many ticks count as known for the superiority rule.
const SIGHTING_TICKS = 120 * TICKS_PER_SECOND;

export type WorldScan = {
  /** Own combat units by ascending index, and the idle ones among them. */
  readonly combat: Int32Array;
  combatCount: number;
  readonly idle: Int32Array;
  idleCount: number;
  armySumX: number;
  armySumY: number;
  /** Own live units that are not structures, harvesters included. */
  units: number;
  harvesters: number;
  cargo: number;
  /** Entries in all own production queues, and those of structures that train harvesters. */
  queued: number;
  queuedHarvesters: number;
  /** Own live structures (complete or not) by ascending index, with their queue lengths. */
  readonly structures: Int32Array;
  structureCount: number;
  readonly queueLength: Int32Array; // per entity, valid for own structures
  readonly liveOfType: Int32Array; // per type
  readonly completeOfType: Int32Array; // per type
  /**
   * Power for rule 4: the supply of complete own structures and of own units with power (parked
   * or not), the demand of every own live structure (complete or not), and the power sources on
   * their way (structures with supply under construction, queued units with supply).
   */
  readySupply: number;
  plannedDemand: number;
  pendingPower: number;
  /** The first complete own headquarters, else the first complete own structure, else NONE. */
  anchor: number;
  /** The enemy structures the player knows of (seen now or remembered), and their last known hit points. */
  enemyStructures: readonly StructureMemory[];
  enemyStructureHp: number;
  /** Enemy combat units seen now, by ascending index. */
  readonly enemyCombat: Int32Array;
  enemyCombatCount: number;
  /** Enemy combat units seen within SIGHTING_TICKS, as far as the player knows them alive. */
  enemyCombatKnown: number;
  /** Per entity, kept across thinks: the tick an enemy combat unit was last seen there, or NONE. */
  readonly sightedTick: Int32Array;
  /** Credits left in all resource nodes of the map. */
  resourcesLeft: number;
  /** Own harvesters found stuck by this think. */
  readonly stuck: Int32Array;
  stuckCount: number;
  /** Per entity, kept across thinks: where a moving own harvester was last seen, at which think, for how many thinks. */
  readonly watchX: Int32Array;
  readonly watchY: Int32Array;
  readonly watchTick: Int32Array;
  readonly stillThinks: Int32Array;
  /** The tick of the previous scan; NONE before the first. */
  previousTick: number;
};

export function createScan(capacity: number, typeCount: number): WorldScan {
  return {
    combat: new Int32Array(capacity),
    combatCount: 0,
    idle: new Int32Array(capacity),
    idleCount: 0,
    armySumX: 0,
    armySumY: 0,
    units: 0,
    harvesters: 0,
    cargo: 0,
    queued: 0,
    queuedHarvesters: 0,
    structures: new Int32Array(capacity),
    structureCount: 0,
    queueLength: new Int32Array(capacity),
    liveOfType: new Int32Array(typeCount),
    completeOfType: new Int32Array(typeCount),
    readySupply: 0,
    plannedDemand: 0,
    pendingPower: 0,
    anchor: NONE,
    enemyStructures: [],
    enemyStructureHp: 0,
    enemyCombat: new Int32Array(capacity),
    enemyCombatCount: 0,
    enemyCombatKnown: 0,
    sightedTick: new Int32Array(capacity).fill(NONE),
    resourcesLeft: 0,
    stuck: new Int32Array(capacity),
    stuckCount: 0,
    watchX: new Int32Array(capacity),
    watchY: new Int32Array(capacity),
    watchTick: new Int32Array(capacity).fill(NONE),
    stillThinks: new Int32Array(capacity),
    previousTick: NONE,
  };
}

export function scanWorld(world: World, player: number, roles: Roles, scan: WorldScan): void {
  resetScan(scan);
  const teams = world.config.playerTeams;
  const myTeam = teams[player];
  const { alive, owner, typeIndex } = world;
  for (let i = 0; i < world.highWater; i++) {
    if (alive[i] !== 1) continue;
    const type = typeIndex[i];
    if (owner[i] === player) addOwn(world, roles, scan, i, type);
    else if (teams[owner[i]] !== myTeam) addEnemyUnit(world, player, roles, scan, i, type);
    else scan.sightedTick[i] = NONE;
  }
  scan.enemyStructures = rememberedStructures(world, player);
  for (const memory of scan.enemyStructures) scan.enemyStructureHp += memory.hp;
  countKnownEnemyCombat(world, scan);
  let resourcesLeft = 0;
  for (let n = 0; n < world.resourceCount; n++) resourcesLeft += world.resourceAmount[n];
  scan.resourcesLeft = resourcesLeft;
  scan.previousTick = world.tick;
}

function resetScan(scan: WorldScan): void {
  scan.combatCount = 0;
  scan.idleCount = 0;
  scan.armySumX = 0;
  scan.armySumY = 0;
  scan.units = 0;
  scan.harvesters = 0;
  scan.cargo = 0;
  scan.queued = 0;
  scan.queuedHarvesters = 0;
  scan.structureCount = 0;
  scan.liveOfType.fill(0);
  scan.completeOfType.fill(0);
  scan.readySupply = 0;
  scan.plannedDemand = 0;
  scan.pendingPower = 0;
  scan.anchor = NONE;
  scan.enemyStructureHp = 0;
  scan.enemyCombatCount = 0;
  scan.enemyCombatKnown = 0;
  scan.stuckCount = 0;
}

function addOwn(world: World, roles: Roles, scan: WorldScan, i: number, type: number): void {
  scan.sightedTick[i] = NONE;
  if (roles.isStructure[type] === 1) {
    addOwnStructure(world, roles, scan, i, type);
    return;
  }
  scan.units += 1;
  if (roles.power[type] > 0) scan.readySupply += roles.power[type];
  if (type === roles.harvesterType) {
    scan.harvesters += 1;
    scan.cargo += world.cargo[i];
    watchHarvester(world, scan, i);
  } else if (roles.isCombat[type] === 1 && !isRearming(world, roles, i, type)) {
    scan.combat[scan.combatCount++] = i;
    scan.armySumX += world.x[i];
    scan.armySumY += world.y[i];
    if (world.state[i] === STATE_IDLE) scan.idle[scan.idleCount++] = i;
  }
}

/** A jet on its way home, or on its pad with a clip that is not full: not in the army until it is ready (section 3.5). */
function isRearming(world: World, roles: Roles, i: number, type: number): boolean {
  if (roles.clip[type] === 0) return false;
  return world.airState[i] === AIR_RETURNING || (world.airState[i] === AIR_DOCKED && world.ammo[i] < roles.clip[type]);
}

function addOwnStructure(world: World, roles: Roles, scan: WorldScan, i: number, type: number): void {
  scan.structures[scan.structureCount++] = i;
  scan.liveOfType[type] += 1;
  const power = roles.power[type];
  if (power < 0) scan.plannedDemand -= power;
  else if (power > 0 && world.constructionLeft[i] !== 0) scan.pendingPower += 1;
  else if (power > 0) scan.readySupply += power;
  const length = productionQueueLength(world, i);
  scan.queueLength[i] = length;
  if (roles.trainsPower[type] === 1) {
    for (let k = 0; k < length; k++) {
      if (roles.power[productionQueueEntry(world, i, k)] > 0) scan.pendingPower += 1;
    }
  }
  // The tech building queues research, which is not a unit.
  if (type !== roles.tech) scan.queued += length;
  if (roles.trainsHarvester[type] === 1) scan.queuedHarvesters += length;
  if (world.constructionLeft[i] !== 0) return;
  scan.completeOfType[type] += 1;
  const isHeadquarters = type === roles.headquartersType;
  if (scan.anchor === NONE || (isHeadquarters && world.typeIndex[scan.anchor] !== roles.headquartersType)) {
    scan.anchor = i;
  }
}

/** An enemy unit seen now; structures come from the player's memory instead. */
function addEnemyUnit(world: World, player: number, roles: Roles, scan: WorldScan, i: number, type: number): void {
  if (roles.isStructure[type] === 1 || !seesEntity(world, player, i)) return;
  if (roles.isCombat[type] !== 1) {
    scan.sightedTick[i] = NONE;
    return;
  }
  scan.enemyCombat[scan.enemyCombatCount++] = i;
  scan.sightedTick[i] = world.tick;
}

/**
 * Enemy combat units seen within SIGHTING_TICKS. A unit that died unseen still counts until
 * its sighting is that old: the player cannot know it died.
 */
function countKnownEnemyCombat(world: World, scan: WorldScan): void {
  for (let i = 0; i < world.highWater; i++) {
    const tick = scan.sightedTick[i];
    if (tick !== NONE && world.tick - tick <= SIGHTING_TICKS) scan.enemyCombatKnown += 1;
  }
}

/**
 * Counts the thinks in a row in which moving harvester `i` stayed in place. A harvester
 * that was not seen moving at the previous think starts again from 0, so a reused entity
 * index never inherits a count.
 */
function watchHarvester(world: World, scan: WorldScan, i: number): void {
  const { watchX, watchY, watchTick, stillThinks } = scan;
  if (world.state[i] !== STATE_MOVING) {
    watchTick[i] = NONE;
    return;
  }
  const seenBefore = watchTick[i] === scan.previousTick && scan.previousTick !== NONE;
  const still = seenBefore && Math.abs(world.x[i] - watchX[i]) <= STUCK_DISTANCE && Math.abs(world.y[i] - watchY[i]) <= STUCK_DISTANCE;
  watchTick[i] = world.tick;
  if (!still) {
    watchX[i] = world.x[i];
    watchY[i] = world.y[i];
    stillThinks[i] = 0;
    return;
  }
  stillThinks[i] += 1;
  if (stillThinks[i] < STUCK_THINKS) return;
  stillThinks[i] = 0;
  scan.stuck[scan.stuckCount++] = i;
}
