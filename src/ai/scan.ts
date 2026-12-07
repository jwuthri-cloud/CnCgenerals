// One pass over the entity arrays per think. The result is reused by every rule of that think.
import { FP_ONE, STATE_IDLE, STATE_MOVING, productionQueueLength } from '../sim/index.ts';
import type { World } from '../sim/index.ts';
import type { Roles } from './roles.ts';

const NONE = -1;

// A moving harvester that stays within STUCK_DISTANCE on both axes for STUCK_THINKS thinks in
// a row is stuck: two harvesters that meet exactly head-on push each other back for good.
const STUCK_DISTANCE = FP_ONE >> 2;
const STUCK_THINKS = 20;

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
  /** The first complete own headquarters, else the first complete own structure, else NONE. */
  anchor: number;
  readonly enemyStructures: Int32Array;
  enemyStructureCount: number;
  enemyStructureHp: number;
  readonly enemyCombat: Int32Array;
  enemyCombatCount: number;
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
    anchor: NONE,
    enemyStructures: new Int32Array(capacity),
    enemyStructureCount: 0,
    enemyStructureHp: 0,
    enemyCombat: new Int32Array(capacity),
    enemyCombatCount: 0,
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
    else if (teams[owner[i]] !== myTeam) addEnemy(world, roles, scan, i, type);
  }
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
  scan.anchor = NONE;
  scan.enemyStructureCount = 0;
  scan.enemyStructureHp = 0;
  scan.enemyCombatCount = 0;
  scan.stuckCount = 0;
}

function addOwn(world: World, roles: Roles, scan: WorldScan, i: number, type: number): void {
  if (roles.isStructure[type] === 1) {
    addOwnStructure(world, roles, scan, i, type);
    return;
  }
  scan.units += 1;
  if (type === roles.harvesterType) {
    scan.harvesters += 1;
    scan.cargo += world.cargo[i];
    watchHarvester(world, scan, i);
  } else if (roles.isCombat[type] === 1) {
    scan.combat[scan.combatCount++] = i;
    scan.armySumX += world.x[i];
    scan.armySumY += world.y[i];
    if (world.state[i] === STATE_IDLE) scan.idle[scan.idleCount++] = i;
  }
}

function addOwnStructure(world: World, roles: Roles, scan: WorldScan, i: number, type: number): void {
  scan.structures[scan.structureCount++] = i;
  scan.liveOfType[type] += 1;
  const length = productionQueueLength(world, i);
  scan.queueLength[i] = length;
  scan.queued += length;
  if (roles.trainsHarvester[type] === 1) scan.queuedHarvesters += length;
  if (world.constructionLeft[i] !== 0) return;
  scan.completeOfType[type] += 1;
  const isHeadquarters = type === roles.headquartersType;
  if (scan.anchor === NONE || (isHeadquarters && world.typeIndex[scan.anchor] !== roles.headquartersType)) {
    scan.anchor = i;
  }
}

function addEnemy(world: World, roles: Roles, scan: WorldScan, i: number, type: number): void {
  if (roles.isStructure[type] === 1) {
    scan.enemyStructures[scan.enemyStructureCount++] = i;
    scan.enemyStructureHp += world.hp[i];
  } else if (roles.isCombat[type] === 1) {
    scan.enemyCombat[scan.enemyCombatCount++] = i;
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
