// The scripted computer player (match contract, section 7). It reads its own entities and,
// of the enemy, only what its vision shows (milestone-1 section 3.8, rules 1 and 2), and acts
// only through the command sink it is given. All state is integers and arrays indexed
// by entity or type, so two brains with the same seed and the same world history issue the
// same commands.
import {
  FP_ONE,
  QUEUE_LIMIT,
  RESEARCH_DONE,
  RESEARCH_QUEUED,
  STATE_IDLE,
  VISION_SEEN,
  entitySerials,
  freePads,
  isFarPoint,
  productionQueueLength,
  SW_AIM_REINFORCE,
  SW_AIM_UNIT,
  researchState,
  seesEntity,
  superweaponCharge,
  visionAt,
} from '../sim/index.ts';
import type { AnyCommand, StructureMemory, SuperweaponDef, World } from '../sim/index.ts';
import { AI_HABITS } from './habits.ts';
import { NO_SITE, findSeepSite, findSite } from './placement.ts';
import { usePowers } from './powers.ts';
import { createAiRandom, randomBelow } from './random.ts';
import type { AiRandom } from './random.ts';
import { findRoles } from './roles.ts';
import type { FactionPlan, Roles } from './roles.ts';
import { createScan, scanWorld } from './scan.ts';
import type { WorldScan } from './scan.ts';

export const THINK_INTERVAL = 15;

const HARVESTER_BASE_TARGET = 4;
const HARVESTER_EXTRA_CHOICES = 3; // seeded 0 to 2 more
// Harvesters are trained only while the map holds this many times their cost in credits.
const HARVESTER_PAYBACK_FACTOR = 2;
// Section 4.5 queue limit; the economy may fill a queue, the army keeps it short.
const HARVESTER_QUEUE_LIMIT = 5;
const ARMY_QUEUE_TARGET = 2;

const ATTACK_SIZE_STEP = 4;
const ATTACK_SIZE_LIMIT = 40;
// An attack ends when the army is below 1/ATTACK_RETREAT_DIVISOR of its size at launch.
const ATTACK_RETREAT_DIVISOR = 3;

// Staging point: this percentage of the way from the base to the centre of the map.
const STAGING_PERCENT = 30;
// Idle combat units farther than this from the staging point are sent back to it.
const STAGING_RADIUS = 6 * FP_ONE;

// An army at least SUPERIORITY_FACTOR times the enemy combat units it knows of (seen in the
// last 120 s), and at least regroupSize strong (rule 10), attacks at once: waiting for the attack size would only give a
// beaten enemy time to rebuild.
const SUPERIORITY_FACTOR = 3;
// Without army growth for this long, the player attacks with what it has: it is broke,
// capped or has lost its production, and waiting would never end the match.
const ARMY_STALL_TICKS = 1800;
// An attack that has not damaged an enemy structure for this long switches to the next
// nearest one: its target may be out of reach, or the army may idle outside the base.
const ATTACK_STALL_TICKS = 1800;

const NONE = -1;
// Rule 6 of milestone-1 section 3.8: early, one infantry unit to each point within this distance
// of its headquarters; later, one to each point it has owned and lost.
const CAPTURE_REACH = 25 * FP_ONE;
// Units sent to the enemy start without a known enemy structure go in groups of this size.
const SEARCH_GROUP = 4;
// When the enemy start is seen and empty, the search goes on through waypoints this far apart, on rings around the
// enemy start, nearest ring first: a last building out of sight of the start is found (slice 11 balance pass).
const SEARCH_STEP = 8 * FP_ONE;

// A stuck harvester steps this far to its side (a quarter turn from its facing); when that
// move ends, the simulation sends it back to work by itself (section 4.7).
const SIDESTEP = 2 * FP_ONE;
// Unit steps of the 8 directions of an angle (0 = +x, 256 = +y, 1024 a full turn).
const DIRECTION_DX = [1, 1, 0, -1, -1, -1, 0, 1];
const DIRECTION_DY = [0, 1, 1, 1, 0, -1, -1, -1];
const ANGLE_PER_DIRECTION_SHIFT = 7;
const QUARTER_TURN_DIRECTIONS = 2;

/** Which production structures the army favours: the first of the build order, the last, or all alike. */
export type Doctrine = 'infantry' | 'vehicles' | 'mixed';
const DOCTRINES: readonly Doctrine[] = ['infantry', 'vehicles', 'mixed'];
const FAVOURED_WEIGHT = 3;
const PLAIN_WEIGHT = 1;
const MIXED_WEIGHT = 2;

export type AiProfile = {
  readonly doctrine: Doctrine;
  readonly harvesterTarget: number;
  readonly firstAttackSize: number;
};

export type IssueCommand = (world: World, command: AnyCommand) => void;

/** The top-left tile of each player's start structure: public map data, by player index. */
export type StartTiles = readonly { readonly tileX: number; readonly tileY: number }[];
export type { FactionPlan } from './roles.ts';

export type AiBrain = {
  readonly player: number;
  readonly profile: AiProfile;
  /** Thinks when world.tick is player + k * THINK_INTERVAL; passes every command to `issue`. */
  think(world: World, issue: IssueCommand): void;
};

/** Everything the brain keeps from one think to the next. */
type BrainState = {
  readonly player: number;
  readonly profile: AiProfile;
  readonly random: AiRandom;
  seq: number;
  lastThinkTick: number;
  bound: BoundWorld | null;
  attackSize: number;
  attacking: boolean;
  launchSize: number;
  targetSkip: number;
  lastProgressTick: number;
  lastEnemyStructureHp: number;
  defending: boolean;
  lastArmyCount: number;
  lastGrowthTick: number;
  pendingPick: number;
  /** Until it has seen an enemy structure, one fast unit scouts the enemy start (rule 2). */
  seenEnemyStructure: boolean;
  scout: number;
  /** The waypoint of the enemy-start search list (BoundWorld.searchX) that the army searches next. */
  searchIndex: number;
  /** Set by the first attack: the defences wait for it, so they do not slow the first army. */
  launched: boolean;
  /** Rule 11: how many enemy combat units nearestThreat found near the base at this think. */
  threatCount: number;
  /** Rule 12: the lost key structure to rebuild (lostKeyStructure) or NONE, and the tick it became the one. */
  rebuildType: number;
  rebuildSince: number;
  /** The tick from which the map has been mined out with no cargo on its way, or NONE. */
  minedOutSince: number;
};

/** The world the brain plays in, with the buffers sized for it. */
type BoundWorld = {
  readonly world: World;
  readonly roles: Roles;
  readonly typeWeight: Int32Array;
  readonly scan: WorldScan;
  readonly blocked: Uint8Array;
  readonly stagingX: number;
  readonly stagingY: number;
  /** Centre of each player's start structure, by player index. */
  readonly startX: Int32Array;
  readonly startY: Int32Array;
  /** Per capture point: its centre, 1 when it is within CAPTURE_REACH of home, 1 once owned, its captor or NONE. */
  readonly pointX: Int32Array;
  readonly pointY: Int32Array;
  readonly nearPoint: Uint8Array;
  readonly heldPoint: Uint8Array;
  readonly captors: Int32Array;
  /** Per player: the search waypoints around its start (searchWaypoints), as points. */
  readonly searchX: readonly Int32Array[];
  readonly searchY: readonly Int32Array[];
  /** Per entity: the serial of the own unit when it joined the current attack (rule 10); 0 for none. */
  readonly memberSerial: Uint32Array;
  /** Per type: the most structures of the type the player has had at once (rule 12: what it lost). */
  readonly peakOfType: Int32Array;
  /** Per type: 1 for an aircraft, which is no threat for rule 11 (ground troops cannot fight it). */
  readonly isAir: Uint8Array;
  /** Per type: 1 for a structure that counts for survival (section 3.9): the attack aims at these first. */
  readonly isVital: Uint8Array;
};

/** Per-think working values. */
type Turn = {
  readonly world: World;
  readonly bound: BoundWorld;
  readonly issue: IssueCommand;
  budget: number;
  units: number; // own units plus queued entries, for the unit cap
};

export function createAiBrain(options: { player: number; seed: number; starts: StartTiles; faction: FactionPlan }): AiBrain {
  const { player, seed, starts, faction } = options;
  if (!Number.isInteger(player) || player < 0) {
    throw new Error(`computer player: player must be a non-negative integer, got ${String(player)}`);
  }
  const random = createAiRandom(seed);
  const profile: AiProfile = {
    doctrine: DOCTRINES[randomBelow(random, DOCTRINES.length)],
    harvesterTarget: HARVESTER_BASE_TARGET + randomBelow(random, HARVESTER_EXTRA_CHOICES),
    firstAttackSize: AI_HABITS.firstAttackMin + randomBelow(random, AI_HABITS.firstAttackChoices),
  };
  const state: BrainState = {
    player,
    profile,
    random,
    seq: 0,
    lastThinkTick: NONE,
    bound: null,
    attackSize: profile.firstAttackSize,
    attacking: false,
    launchSize: 0,
    targetSkip: 0,
    lastProgressTick: 0,
    lastEnemyStructureHp: 0,
    defending: false,
    lastArmyCount: 0,
    lastGrowthTick: 0,
    pendingPick: NONE,
    seenEnemyStructure: false,
    scout: NONE,
    searchIndex: 0,
    launched: false,
    threatCount: 0,
    rebuildType: NONE,
    rebuildSince: 0,
    minedOutSince: NONE,
  };
  return { player, profile, think: (world, issue) => think(state, starts, faction, world, issue) };
}

function think(state: BrainState, starts: StartTiles, faction: FactionPlan, world: World, issue: IssueCommand): void {
  const bound = bindWorld(state, starts, faction, world);
  const tick = world.tick;
  if (tick < state.player || (tick - state.player) % THINK_INTERVAL !== 0) return;
  if (tick === state.lastThinkTick) throw new Error(`computer player ${state.player}: think called twice at tick ${tick}`);
  state.lastThinkTick = tick;
  if (world.defeated[state.player] === 1) return;

  const scan = bound.scan;
  scanWorld(world, state.player, bound.roles, scan);
  notePeaks(bound);
  const turn: Turn = { world, bound, issue, budget: world.credits[state.player], units: scan.units + scan.queued };
  buildStructures(state, turn);
  trainHarvesters(state, turn);
  research(state, turn);
  trainArmy(state, turn);
  scoutEnemyStart(state, turn);
  capturePoints(state, turn);
  fireSuperweapon(state, turn);
  // Rank powers (section 3.4): src/ai/powers.ts.
  const enemy = enemyStartPlayer(state, world);
  usePowers(
    { world, player: state.player, order: faction.powerOrder ?? [], scan, attacking: state.attacking, enemyX: enemy === NONE ? 0 : bound.startX[enemy], enemyY: enemy === NONE ? 0 : bound.startY[enemy] },
    (command) => send(state, turn, { ...command, seq: state.seq } as AnyCommand),
  );
  commandArmy(state, turn);
  freeStuckHarvesters(state, turn);
}

/** The first think binds the brain to its world; a later think with another world is an error. */
function bindWorld(state: BrainState, starts: StartTiles, faction: FactionPlan, world: World): BoundWorld {
  if (state.bound !== null) {
    if (state.bound.world !== world) throw new Error(`computer player ${state.player}: think called with a different world`);
    return state.bound;
  }
  const { config } = world;
  if (state.player >= config.playerTeams.length) {
    throw new Error(`computer player: player ${state.player} is not in a world of ${config.playerTeams.length} players`);
  }
  if (starts.length !== config.playerTeams.length) {
    throw new Error(`computer player: ${starts.length} start tiles for a world of ${config.playerTeams.length} players`);
  }
  const roles = findRoles(config.unitTypes, faction);
  // The start tile is the top-left tile of a headquarters footprint.
  const half = (roles.footprint[roles.headquartersType] * FP_ONE) >> 1;
  const { width, height } = config.map;
  const home = homeTile(world, state.player, roles);
  const centreX = (width * FP_ONE) >> 1;
  const centreY = (height * FP_ONE) >> 1;
  const points = world.config.capturePoints ?? [];
  const pointX = Int32Array.from(points, (point) => point.tileX * FP_ONE + (FP_ONE >> 1));
  const pointY = Int32Array.from(points, (point) => point.tileY * FP_ONE + (FP_ONE >> 1));
  const nearPoint = Uint8Array.from(points, (_, k) => {
    const dx = pointX[k] - home.x;
    const dy = pointY[k] - home.y;
    return dx * dx + dy * dy <= CAPTURE_REACH * CAPTURE_REACH ? 1 : 0;
  });
  state.bound = {
    world,
    roles,
    typeWeight: doctrineWeights(state.profile.doctrine, roles),
    scan: createScan(world.capacity, roles.typeCount),
    blocked: new Uint8Array(width * height),
    stagingX: home.x + Math.trunc(((centreX - home.x) * STAGING_PERCENT) / 100),
    stagingY: home.y + Math.trunc(((centreY - home.y) * STAGING_PERCENT) / 100),
    startX: Int32Array.from(starts, (start) => start.tileX * FP_ONE + half),
    startY: Int32Array.from(starts, (start) => start.tileY * FP_ONE + half),
    pointX,
    pointY,
    nearPoint,
    heldPoint: new Uint8Array(points.length),
    captors: new Int32Array(points.length).fill(NONE),
    searchX: [],
    searchY: [],
    memberSerial: new Uint32Array(world.capacity),
    peakOfType: new Int32Array(roles.typeCount),
    isAir: Uint8Array.from(config.unitTypes, (def) => (def.air !== undefined ? 1 : 0)),
    isVital: Uint8Array.from(config.unitTypes, (def) => (def.structure !== undefined && def.structure.survival !== false ? 1 : 0)),
  };
  for (let p = 0; p < starts.length; p++) {
    const [xs, ys] = searchWaypoints(world, state.bound.startX[p], state.bound.startY[p]);
    (state.bound.searchX as Int32Array[]).push(xs);
    (state.bound.searchY as Int32Array[]).push(ys);
  }
  return state.bound;
}

/**
 * Tile centres on square rings around a start centre (sx, sy), SEARCH_STEP apart, ring by ring from the start
 * outward, each ring row by row; only passable tiles inside the map. On the far half of the map the offsets turn
 * with it, so the list of a far start is the half turn of the list of the matching near start.
 */
function searchWaypoints(world: World, sx: number, sy: number): [Int32Array, Int32Array] {
  const { width, height, passable } = world.config.map;
  const sign = isFarPoint(sx, sy, width, height) ? -1 : 1;
  const rings = Math.trunc((Math.max(width, height) * FP_ONE + SEARCH_STEP - 1) / SEARCH_STEP);
  const xs: number[] = [];
  const ys: number[] = [];
  for (let r = 0; r <= rings; r++) {
    for (let dy = -r; dy <= r; dy++) {
      for (let dx = -r; dx <= r; dx++) {
        if (dx !== -r && dx !== r && dy !== -r && dy !== r) continue; // on ring r only
        const x = sx + sign * (dx * SEARCH_STEP + (FP_ONE >> 1));
        const y = sy + sign * (dy * SEARCH_STEP + (FP_ONE >> 1));
        if (x < 0 || y < 0 || x >= width * FP_ONE || y >= height * FP_ONE) continue;
        if (passable[Math.floor(y / FP_ONE) * width + Math.floor(x / FP_ONE)] !== 1) continue;
        xs.push(x);
        ys.push(y);
      }
    }
  }
  return [Int32Array.from(xs), Int32Array.from(ys)];
}

/** Centre of the player's first structure at the time of binding: its home for staging. */
function homeTile(world: World, player: number, roles: Roles): { x: number; y: number } {
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] === 1 && world.owner[i] === player && roles.isStructure[world.typeIndex[i]] === 1) {
      return { x: world.x[i], y: world.y[i] };
    }
  }
  throw new Error(`computer player ${player}: owns no structure when it first thinks`);
}

/**
 * The faction's army weight of each type times the doctrine's weight of its producer's place in
 * the build order; 'infantry' favours the first producer of the order, 'vehicles' the second (the
 * vehicle building; the tech building trains nothing and the air building comes last).
 */
function doctrineWeights(doctrine: Doctrine, roles: Roles): Int32Array {
  const weights = new Int32Array(roles.typeCount);
  const vehicles = 1;
  for (let t = 0; t < roles.typeCount; t++) {
    const category = roles.category[t];
    if (category === NONE) continue;
    let doctrineWeight = PLAIN_WEIGHT;
    if (doctrine === 'mixed') doctrineWeight = MIXED_WEIGHT;
    else if (doctrine === 'infantry' ? category === 0 : category === vehicles) doctrineWeight = FAVOURED_WEIGHT;
    weights[t] = doctrineWeight * roles.armyWeight[t];
  }
  return weights;
}

function send(state: BrainState, turn: Turn, command: AnyCommand): void {
  turn.issue(turn.world, command);
  state.seq += 1;
}

function attackMove(state: BrainState, turn: Turn, units: ArrayLike<number>, count: number, x: number, y: number): void {
  if (count === 0) return;
  const list: number[] = [];
  for (let k = 0; k < count; k++) list.push(units[k]);
  send(state, turn, { tick: turn.world.tick, player: state.player, seq: state.seq, type: 'attackMove', units: list, x, y });
}

/** Squared distance from entity i to the fixed-point point (x, y); below 2^53 on any valid map. */
function distSq(world: World, i: number, x: number, y: number): number {
  const dx = world.x[i] - x;
  const dy = world.y[i] - y;
  return dx * dx + dy * dy;
}

function requirementsMet(roles: Roles, scan: WorldScan, typeIndex: number): boolean {
  for (const r of roles.requires[typeIndex]) {
    if (scan.completeOfType[r] === 0) return false;
  }
  return true;
}

function underUnitCap(turn: Turn): boolean {
  const cap = turn.world.config.maxUnitsPerPlayer;
  return cap === undefined || turn.units < cap;
}

// ---- Rule 2: build order ----

/** The first structure of the build order that the player does not have; NONE when it has them all. */
function nextInBuildOrder(roles: Roles, scan: WorldScan): number {
  for (const t of roles.buildOrder) {
    if (scan.liveOfType[t] === 0) return t;
  }
  return NONE;
}

/**
 * At most one build per think: a lost key structure first (rule 12, lostKeyStructure), waiting for its credits;
 * then power, while the ready supply is below the demand plus one consumer (rule 4): one power source at a time,
 * and no other structure until it is ready; then the next structure of the build order; then the income
 * buildings, the superweapon, and, once it has attacked, the faction's defences.
 */
function buildStructures(state: BrainState, turn: Turn): void {
  const { roles, scan } = turn.bound;
  noteRebuild(state, turn);
  if (scan.anchor === NONE) return;
  const lost = state.rebuildType;
  // While it saves, nothing else is built; a lost structure without a free site (an income building whose seep is
  // taken) does not hold up the rest.
  if (lost !== NONE && (tryBuild(state, turn, lost) || (savingToRebuild(state, turn) && turn.budget < roles.cost[lost]))) return;
  if (roles.powerSource !== NONE && scan.readySupply < scan.plannedDemand + powerMargin(turn)) {
    if (scan.pendingPower === 0) addPowerSource(state, turn);
    return;
  }
  const next = nextInBuildOrder(roles, scan);
  if (next !== NONE) {
    tryBuild(state, turn, next);
    return;
  }
  // Income buildings once the build order stands (section 3.10), the superweapon (section 3.6), then the defences once it has attacked.
  if (scan.liveOfType[roles.income] < roles.incomeCount && tryBuild(state, turn, roles.income)) return;
  if (wantsSuperweapon(turn) && tryBuild(state, turn, roles.superweapon)) return;
  if (state.launched && roles.defence !== NONE && scan.liveOfType[roles.defence] < roles.defenceCount) tryBuild(state, turn, roles.defence);
}

/** Rule 4's "one consumer": the largest demand of the build order and defence, or the superweapon's once it is next to build. */
function powerMargin(turn: Turn): number {
  const { roles, scan } = turn.bound;
  const superweaponNext = wantsSuperweapon(turn) && nextInBuildOrder(roles, scan) === NONE && requirementsMet(roles, scan, roles.superweapon);
  return superweaponNext ? Math.max(roles.powerMargin, -roles.power[roles.superweapon]) : roles.powerMargin;
}

// ---- Rule 12 of milestone-1 section 3.8: rebuild ----

/** Keeps, per structure type, the most the player has had at once. */
function notePeaks(bound: BoundWorld): void {
  const { scan, peakOfType } = bound;
  for (let t = 0; t < peakOfType.length; t++) peakOfType[t] = Math.max(peakOfType[t], scan.liveOfType[t]);
}

/**
 * The key structure the player has lost and rebuilds first, in this order: the headquarters (the drop-off that
 * trains harvesters: without it there is no income, and most structures require it), a power structure while power
 * is short, a production or tech structure of the build order, then an income building. NONE when it has lost none.
 */
function lostKeyStructure(turn: Turn): number {
  const { roles, scan, peakOfType } = turn.bound;
  if (scan.liveOfType[roles.headquartersType] === 0) return roles.headquartersType;
  const power = roles.powerSource;
  if (
    power !== NONE &&
    roles.isStructure[power] === 1 &&
    scan.liveOfType[power] < peakOfType[power] &&
    scan.pendingPower === 0 &&
    scan.readySupply < scan.plannedDemand + powerMargin(turn)
  ) {
    return power;
  }
  for (const t of roles.buildOrder) {
    if (scan.liveOfType[t] === 0 && peakOfType[t] > 0) return t;
  }
  if (scan.liveOfType[roles.income] < Math.min(peakOfType[roles.income], roles.incomeCount)) return roles.income;
  return NONE;
}

/** Keeps the lost key structure to rebuild, and the tick it became the one. */
function noteRebuild(state: BrainState, turn: Turn): void {
  const lost = lostKeyStructure(turn);
  if (lost === state.rebuildType) return;
  state.rebuildType = lost;
  state.rebuildSince = turn.world.tick;
}

/**
 * The army keeps back the cost of a lost key structure for rebuildSaveTicks; after that the structure is rebuilt
 * only once the credits are there anyway. A player whose income cannot pay for it soon would starve its army for good.
 */
function savingToRebuild(state: BrainState, turn: Turn): boolean {
  return state.rebuildType !== NONE && turn.world.tick - state.rebuildSince < AI_HABITS.rebuildSaveTicks;
}

// ---- Rule 3: upgrades ----

/** The first upgrade of the faction's order that the player has not researched (it may be queued); NONE when all are done. */
function nextUpgrade(state: BrainState, turn: Turn): number {
  // A world made without upgrades (tests) researches nothing.
  if (turn.world.config.upgrades === undefined) return NONE;
  for (const u of turn.bound.roles.upgradeOrder) {
    if (researchState(turn.world, state.player, u) !== RESEARCH_DONE) return u;
  }
  return NONE;
}

/** One research at a time, in the faction's order, in a complete tech building, once it can pay. */
function research(state: BrainState, turn: Turn): void {
  const { roles, scan } = turn.bound;
  const u = nextUpgrade(state, turn);
  if (u === NONE || scan.completeOfType[roles.tech] === 0 || researchState(turn.world, state.player, u) === RESEARCH_QUEUED) return;
  const cost = turn.world.config.upgrades![u].cost;
  if (turn.budget < cost) return;
  const lab = shortestQueue(turn, (structureType) => structureType === roles.tech, QUEUE_LIMIT);
  if (lab === NONE) return;
  send(state, turn, { tick: turn.world.tick, player: state.player, seq: state.seq, type: 'train', structure: lab, typeIndex: roles.typeCount + u });
  turn.budget -= cost;
  scan.queueLength[lab] += 1;
}

/**
 * What the army keeps back: a lost key structure for a while (rule 12, savingToRebuild), else the next structure of
 * the build order, else the first superweapon once the income buildings stand and it can be built, else the next
 * upgrade to start.
 */
function reserveFor(state: BrainState, turn: Turn): number {
  const { roles, scan } = turn.bound;
  if (savingToRebuild(state, turn)) return roles.cost[state.rebuildType];
  const next = nextInBuildOrder(roles, scan);
  // A lost structure of the build order is saved for only while savingToRebuild; one never built, always.
  if (next !== NONE) return turn.bound.peakOfType[next] === 0 ? roles.cost[next] : 0;
  // Rule 12: only the first superweapon is saved for; a lost one would starve the army again and again.
  const firstSuperweapon = roles.superweapon !== NONE && turn.bound.peakOfType[roles.superweapon] === 0;
  if (firstSuperweapon && wantsSuperweapon(turn) && scan.liveOfType[roles.income] >= roles.incomeCount && requirementsMet(roles, scan, roles.superweapon)) {
    return roles.cost[roles.superweapon];
  }
  const u = nextUpgrade(state, turn);
  if (u === NONE || researchState(turn.world, state.player, u) === RESEARCH_QUEUED) return 0;
  return turn.world.config.upgrades![u].cost;
}

/** Builds the power structure, or trains the power unit (Iraq's Generator Truck, which stays parked where it appears). */
function addPowerSource(state: BrainState, turn: Turn): void {
  const { roles } = turn.bound;
  const type = roles.powerSource;
  if (roles.isStructure[type] === 1) {
    tryBuild(state, turn, type);
    return;
  }
  if (turn.budget < roles.cost[type] || !underUnitCap(turn)) return;
  const producer = shortestQueue(turn, (structureType) => roles.trainsPower[structureType] === 1, HARVESTER_QUEUE_LIMIT);
  if (producer !== NONE) train(state, turn, producer, type);
}

function tryBuild(state: BrainState, turn: Turn, typeIndex: number): boolean {
  const { roles, scan, blocked } = turn.bound;
  const cost = roles.cost[typeIndex];
  if (turn.budget < cost || !requirementsMet(roles, scan, typeIndex)) return false;
  const site =
    roles.onSeep[typeIndex] === 1
      ? findSeepSite(turn.world, state.player, roles, typeIndex, scan.anchor)
      : findSite(turn.world, state.player, roles, typeIndex, scan.anchor, blocked);
  if (site === NO_SITE) return false;
  const width = turn.world.config.map.width;
  send(state, turn, {
    tick: turn.world.tick,
    player: state.player,
    seq: state.seq,
    type: 'build',
    typeIndex,
    tileX: site % width,
    tileY: Math.floor(site / width),
  });
  turn.budget -= cost;
  return true;
}

// ---- Rule 7 of milestone-1 section 3.8: the superweapon ----

/** The faction has a superweapon, the match option allows it, and the player has none (at most one each). */
function wantsSuperweapon(turn: Turn): boolean {
  const { roles, scan } = turn.bound;
  return roles.superweapon !== NONE && turn.world.config.superweapons !== false && scan.liveOfType[roles.superweapon] === 0;
}

/**
 * A charged own superweapon fires: a reinforce at the own anchor structure nearest to a known enemy
 * structure (else to the enemy start); a strike at the known enemy position worth the most within
 * its reach (fog rule: structures seen now or remembered, units seen now). No target, no use.
 */
function fireSuperweapon(state: BrainState, turn: Turn): void {
  const { world } = turn;
  const { roles, scan } = turn.bound;
  if (roles.superweapon === NONE) return;
  const sw = world.config.unitTypes[roles.superweapon].structure!.superweapon!;
  for (let k = 0; k < scan.structureCount; k++) {
    const s = scan.structures[k];
    if (world.typeIndex[s] !== roles.superweapon || world.constructionLeft[s] !== 0 || superweaponCharge(world, s) !== 0) continue;
    const target = sw.aim === SW_AIM_REINFORCE ? reinforceTarget(state, turn, sw) : strikeTarget(state, turn, sw);
    if (target === null) continue;
    send(state, turn, { tick: world.tick, player: state.player, seq: state.seq, type: 'fire', structure: s, x: target.x, y: target.y });
  }
}

type Point = { x: number; y: number };

/** The centre of the own complete anchor structure nearest to a known enemy structure (else to the enemy start); ties to the lower index. */
function reinforceTarget(state: BrainState, turn: Turn, sw: SuperweaponDef): Point | null {
  const { world } = turn;
  const { scan } = turn.bound;
  const enemy = enemyStartPlayer(state, world);
  let best = NONE;
  let bestDistSq = 0;
  for (let k = 0; k < scan.structureCount; k++) {
    const s = scan.structures[k];
    if (world.constructionLeft[s] !== 0 || !sw.anchors.includes(world.typeIndex[s])) continue;
    let d = enemy === NONE ? 0 : distSq(world, s, turn.bound.startX[enemy], turn.bound.startY[enemy]);
    for (const m of scan.enemyStructures) d = Math.min(d, distSq(world, s, m.x, m.y));
    if (best === NONE || d < bestDistSq) {
      best = s;
      bestDistSq = d;
    }
  }
  return best === NONE ? null : { x: world.x[best], y: world.y[best] };
}

/**
 * The known enemy (a structure the player remembers, else a unit it sees now) whose position
 * scores the most: the summed cost of the known enemies within the superweapon's reach of it. A
 * unit aim counts and aims at units only. NONE without a score above 0. Ties to the first found.
 */
function strikeTarget(state: BrainState, turn: Turn, sw: SuperweaponDef): Point | null {
  const { world } = turn;
  const { roles, scan } = turn.bound;
  const unitsOnly = sw.aim === SW_AIM_UNIT;
  const reach = unitsOnly ? sw.spread : sw.radius + sw.spread;
  const teams = world.config.playerTeams;
  const seen: number[] = [];
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] !== 1 || teams[world.owner[i]] === teams[state.player] || roles.isStructure[world.typeIndex[i]] === 1) continue;
    if (seesEntity(world, state.player, i)) seen.push(i);
  }
  const known: { x: number; y: number; cost: number; edge: number }[] = [];
  if (!unitsOnly) {
    // A remembered structure is aimed at where it was last seen.
    for (const m of scan.enemyStructures) known.push({ x: m.x, y: m.y, cost: roles.cost[m.typeIndex], edge: (roles.footprint[m.typeIndex] * FP_ONE) >> 1 });
  }
  for (const i of seen) known.push({ x: world.x[i], y: world.y[i], cost: roles.cost[world.typeIndex[i]], edge: 0 });
  let best = -1;
  let bestScore = 0;
  for (let c = 0; c < known.length; c++) {
    let score = 0;
    for (const e of known) {
      const r = reach + e.edge;
      if (pointDistSq(known[c].x, known[c].y, e.x, e.y) <= r * r) score += e.cost;
    }
    if (score > bestScore) {
      best = c;
      bestScore = score;
    }
  }
  return best === -1 ? null : { x: known[best].x, y: known[best].y };
}

// ---- Rule 1: economy ----

function trainHarvesters(state: BrainState, turn: Turn): void {
  const { roles, scan } = turn.bound;
  const type = roles.harvesterType;
  const cost = roles.cost[type];
  if (scan.resourcesLeft < cost * HARVESTER_PAYBACK_FACTOR) return;
  let count = scan.harvesters + scan.queuedHarvesters;
  while (count < state.profile.harvesterTarget && turn.budget >= cost && underUnitCap(turn)) {
    const producer = shortestQueue(turn, (structureType) => roles.trainsHarvester[structureType] === 1, HARVESTER_QUEUE_LIMIT);
    if (producer === NONE) return;
    train(state, turn, producer, type);
    count += 1;
  }
}

/** The own complete structure accepted by `accepts` with the shortest queue below `limit`; ties to the lower index. */
function shortestQueue(turn: Turn, accepts: (structureType: number, structure: number) => boolean, limit: number): number {
  const { world } = turn;
  const { scan } = turn.bound;
  let best = NONE;
  for (let k = 0; k < scan.structureCount; k++) {
    const s = scan.structures[k];
    if (world.constructionLeft[s] !== 0 || !accepts(world.typeIndex[s], s) || scan.queueLength[s] >= limit) continue;
    if (best === NONE || scan.queueLength[s] < scan.queueLength[best]) best = s;
  }
  return best;
}

function train(state: BrainState, turn: Turn, structure: number, typeIndex: number): void {
  send(state, turn, { tick: turn.world.tick, player: state.player, seq: state.seq, type: 'train', structure, typeIndex });
  turn.budget -= turn.bound.roles.cost[typeIndex];
  turn.units += 1;
  turn.bound.scan.queueLength[structure] += 1;
}

// ---- Rule 3: army production ----

/**
 * While a production structure has fewer than ARMY_QUEUE_TARGET entries, train a combat
 * unit picked by the doctrine weights, keeping back the cost of the next structure of the
 * build order or of the next upgrade (reserveFor). A pick that cannot be paid yet is kept for the next think, so cheap units do
 * not crowd out expensive ones. Once the map is mined out and no cargo is on its way, a
 * player without an income building spends what it has left on what it can afford.
 */
function trainArmy(state: BrainState, turn: Turn): void {
  const { roles, scan } = turn.bound;
  const broke = scan.resourcesLeft === 0 && scan.cargo === 0;
  const reserve = broke ? 0 : reserveFor(state, turn);
  const candidates: number[] = [];
  while (underUnitCap(turn)) {
    trainableCombatTypes(turn, candidates);
    if (candidates.length === 0) return;
    if (!candidates.includes(state.pendingPick)) state.pendingPick = weightedPick(state, turn, candidates);
    let pick = state.pendingPick;
    if (turn.budget - reserve < roles.cost[pick]) {
      // An income building still pays: it saves for the pick rather than buy only the cheapest type, an army that
      // may not be able to fight what is left (ground troops against aircraft).
      if (!broke || scan.liveOfType[roles.income] > 0) return;
      const affordable = candidates.filter((t) => roles.cost[t] <= turn.budget);
      if (affordable.length === 0) return;
      pick = weightedPick(state, turn, affordable);
    }
    const producer = shortestQueue(
      turn,
      (structureType, s) => roles.trainsCombat[structureType].includes(pick) && hasPadFor(turn, s, pick),
      ARMY_QUEUE_TARGET,
    );
    train(state, turn, producer, pick);
    state.pendingPick = NONE;
  }
}

/** Combat types that a complete own structure with a short queue can train now, ascending. */
function trainableCombatTypes(turn: Turn, out: number[]): void {
  const { world } = turn;
  const { roles, scan } = turn.bound;
  out.length = 0;
  for (let k = 0; k < scan.structureCount; k++) {
    const s = scan.structures[k];
    if (world.constructionLeft[s] !== 0 || scan.queueLength[s] >= ARMY_QUEUE_TARGET) continue;
    for (const t of roles.trainsCombat[world.typeIndex[s]]) {
      if (!out.includes(t) && requirementsMet(roles, scan, t) && hasPadFor(turn, s, t)) out.push(t);
    }
  }
  out.sort((a, b) => a - b);
}

/**
 * A jet needs a free pad of its building (section 3.5): the pads free in the world, less the
 * entries this think already added to the queue (counted as jets, to be safe). Other types always fit.
 */
function hasPadFor(turn: Turn, s: number, typeIndex: number): boolean {
  if (turn.bound.roles.clip[typeIndex] === 0) return true;
  const added = turn.bound.scan.queueLength[s] - productionQueueLength(turn.world, s);
  return freePads(turn.world, s) - added > 0;
}

function weightedPick(state: BrainState, turn: Turn, candidates: readonly number[]): number {
  const weights = turn.bound.typeWeight;
  let total = 0;
  for (const t of candidates) total += weights[t];
  let roll = randomBelow(state.random, total);
  for (const t of candidates) {
    roll -= weights[t];
    if (roll < 0) return t;
  }
  throw new Error('weightedPick: the roll is outside the total weight');
}

// ---- Rules 4 to 6: staging, attack, defence ----

function commandArmy(state: BrainState, turn: Turn): void {
  const { scan } = turn.bound;
  const tick = turn.world.tick;
  // Growth counts every own unit but the harvesters: aircraft that leave the army lists to rearm and come back are
  // not growth, or an army with aircraft would never count as stalled.
  const units = scan.units - scan.harvesters;
  if (units > state.lastArmyCount) state.lastGrowthTick = tick;
  state.lastArmyCount = units;

  const minedOut = scan.resourcesLeft === 0 && scan.cargo === 0;
  if (!minedOut) state.minedOutSince = NONE;
  else if (state.minedOutSince === NONE) state.minedOutSince = tick;
  // Endgame: long after the map ran dry, neither side can save up an army; whoever commits ends the match.
  const allIn = state.minedOutSince !== NONE && tick - state.minedOutSince >= AI_HABITS.allInTicks;
  const threat = allIn && state.attacking ? NONE : nearestThreat(state, turn);
  if (state.attacking) {
    const members = armySplit(turn).members.length;
    // Rule 11: a raid at least recallAllPercent of the attack's strength calls the whole attack back.
    if (threat !== NONE && state.threatCount * 100 >= members * AI_HABITS.recallAllPercent) endAttack(state, turn, false);
    else if (members * ATTACK_RETREAT_DIVISOR < state.launchSize) endAttack(state, turn, threat === NONE);
  }
  if (state.attacking) {
    continueAttack(state, turn);
    if (threat !== NONE) defendDuringAttack(state, turn, threat);
    else {
      state.defending = false;
      if (allIn) {
        const idle = idleOf(turn.world, armySplit(turn).reserves);
        join(turn, idle);
        state.launchSize += idle.length;
        sendToTarget(state, turn, idle, armySplit(turn).members);
      } else reinforceAttack(state, turn);
    }
    return;
  }
  if (threat !== NONE) {
    defend(state, turn, threat);
    return;
  }
  state.defending = false;
  const army = scan.combatCount;
  // Rule 13: no attack before firstAttackTick; rule 10: a stalled army waits for regroupSize units, unless the map is
  // mined out and no cargo is on its way: then it cannot grow, and waiting would never end the match.
  const ready = state.launched || tick >= AI_HABITS.firstAttackTick;
  const stalled = army > 0 && (army >= AI_HABITS.regroupSize || minedOut) && tick - state.lastGrowthTick >= ARMY_STALL_TICKS;
  // Superiority needs a scouted enemy: an army that has seen nothing knows nothing of the enemy's. Rule 13: it waits
  // for the first attack, so the first few units are not sent across the map.
  const superior =
    state.launched && state.seenEnemyStructure && army >= AI_HABITS.regroupSize && army >= SUPERIORITY_FACTOR * scan.enemyCombatKnown;
  // Once the map is mined out, failed attacks no longer raise the size it waits for above minedOutAttackSize: a broke
  // army that waits for 40 units never attacks again, and the match never ends.
  const size = minedOut ? Math.min(state.attackSize, AI_HABITS.minedOutAttackSize) : state.attackSize;
  if (ready && (army >= size || stalled || superior || (allIn && army > 0))) launchAttack(state, turn);
  else sendIdleToStaging(state, turn);
}

/** The own combat units of this think (army lists), split into the members of the current attack and the rest. */
type ArmySplit = { readonly members: number[]; readonly reserves: number[] };

function isMember(turn: Turn, i: number): boolean {
  const serial = turn.bound.memberSerial[i];
  return serial !== 0 && serial === entitySerials(turn.world)[i];
}

function armySplit(turn: Turn): ArmySplit {
  const { scan } = turn.bound;
  const members: number[] = [];
  const reserves: number[] = [];
  for (let k = 0; k < scan.combatCount; k++) {
    const i = scan.combat[k];
    if (isMember(turn, i)) members.push(i);
    else reserves.push(i);
  }
  return { members, reserves };
}

function join(turn: Turn, units: readonly number[]): void {
  const serials = entitySerials(turn.world);
  for (const i of units) turn.bound.memberSerial[i] = serials[i];
}

function idleOf(world: World, units: readonly number[]): number[] {
  return units.filter((i) => world.state[i] === STATE_IDLE);
}

function launchAttack(state: BrainState, turn: Turn): void {
  const { scan, memberSerial } = turn.bound;
  state.attacking = true;
  state.launched = true;
  state.defending = false;
  state.launchSize = scan.combatCount;
  state.targetSkip = 0;
  state.lastProgressTick = turn.world.tick;
  state.lastEnemyStructureHp = scan.enemyStructureHp;
  memberSerial.fill(0);
  const units = Array.from(scan.combat.subarray(0, scan.combatCount));
  join(turn, units);
  sendToTarget(state, turn, units, units);
}

/**
 * Every think of an attack sends its idle members to the target again, so the army hunts
 * until no enemy structure is left. Without damage to any enemy structure for
 * ATTACK_STALL_TICKS, all members move on to the next nearest structure.
 */
function continueAttack(state: BrainState, turn: Turn): void {
  const { scan } = turn.bound;
  const tick = turn.world.tick;
  const { members } = armySplit(turn);
  if (scan.enemyStructureHp < state.lastEnemyStructureHp) state.lastProgressTick = tick;
  state.lastEnemyStructureHp = scan.enemyStructureHp;
  if (tick - state.lastProgressTick >= ATTACK_STALL_TICKS) {
    state.targetSkip += 1;
    // A search waypoint the army cannot reach or see is given up after the same time.
    if (scan.enemyStructures.length === 0) state.searchIndex += 1;
    state.lastProgressTick = tick;
    sendToTarget(state, turn, members, members);
    return;
  }
  sendToTarget(state, turn, idleOf(turn.world, members), members);
}

/**
 * Rule 10: units that are not in the attack (new ones, and those back from defending) gather at the staging point,
 * and join the attack once at least regroupSize of them stand there, and at least as many as the enemy combat units
 * it knows of: a group smaller than the enemy's army only feeds it.
 */
function reinforceAttack(state: BrainState, turn: Turn): void {
  const { world } = turn;
  const { stagingX, stagingY } = turn.bound;
  const idle = idleOf(world, armySplit(turn).reserves);
  const gathered = idle.filter((i) => distSq(world, i, stagingX, stagingY) <= STAGING_RADIUS * STAGING_RADIUS);
  const far = idle.filter((i) => distSq(world, i, stagingX, stagingY) > STAGING_RADIUS * STAGING_RADIUS);
  attackMove(state, turn, far, far.length, stagingX, stagingY);
  if (gathered.length < Math.max(AI_HABITS.regroupSize, turn.bound.scan.enemyCombatKnown)) return;
  join(turn, gathered);
  state.launchSize += gathered.length;
  sendToTarget(state, turn, gathered, armySplit(turn).members);
}

function endAttack(state: BrainState, turn: Turn, toStaging: boolean): void {
  const { scan, stagingX, stagingY } = turn.bound;
  state.attacking = false;
  state.defending = false;
  state.attackSize = Math.min(ATTACK_SIZE_LIMIT, state.attackSize + ATTACK_SIZE_STEP);
  state.lastGrowthTick = turn.world.tick;
  if (toStaging) attackMove(state, turn, scan.combat, scan.combatCount, stagingX, stagingY);
}

/**
 * Attack-moves `units` to the known enemy structure that is the (targetSkip mod n)-th nearest
 * to the mean position of `army` (rounded toward the map centre), by centre distance, among those that count for
 * survival when it knows of any;
 * ties go to the lower index. With no known enemy structure, to the enemy start, in groups of SEARCH_GROUP; once the
 * player sees that the start holds nothing, to the next search waypoint it does not see now (searchWaypoints).
 */
function sendToTarget(state: BrainState, turn: Turn, units: readonly number[], army: readonly number[]): void {
  const { world } = turn;
  const { scan } = turn.bound;
  if (units.length === 0 || army.length === 0) return;
  const known = scan.enemyStructures;
  if (known.length === 0) {
    const enemy = enemyStartPlayer(state, world);
    if (enemy === NONE) return;
    const xs = turn.bound.searchX[enemy];
    const ys = turn.bound.searchY[enemy];
    // Skip the waypoints the player sees now (at most one full round of the list).
    for (let k = 0; k < xs.length && seesPointNow(world, state.player, xs[state.searchIndex % xs.length], ys[state.searchIndex % xs.length]); k++) {
      state.searchIndex += 1;
    }
    const w = state.searchIndex % xs.length;
    const atStart = w === 0;
    const x = atStart ? turn.bound.startX[enemy] : xs[w];
    const y = atStart ? turn.bound.startY[enemy] : ys[w];
    // Small groups: a large group stops as far out as its arrival radius, and may never see a structure at the start.
    for (let k = 0; k < units.length; k += SEARCH_GROUP) {
      const group = units.slice(k, k + SEARCH_GROUP);
      attackMove(state, turn, group, group.length, x, y);
    }
    return;
  }
  const { width, height } = world.config.map;
  let sumX = 0;
  let sumY = 0;
  for (const i of army) {
    sumX += world.x[i];
    sumY += world.y[i];
  }
  const meanX = symmetricMean(sumX, army.length, (width * FP_ONE) >> 1);
  const meanY = symmetricMean(sumY, army.length, (height * FP_ONE) >> 1);
  // Structures that count for survival first: a defence or an income building need not fall for the match to end.
  const vital = known.filter((m) => turn.bound.isVital[m.typeIndex] === 1);
  const list = vital.length > 0 ? vital : known;
  const target = rankedNearest(list, meanX, meanY, state.targetSkip % list.length);
  attackMove(state, turn, units, units.length, target.x, target.y);
}

/** The first undefeated player of another team: whose start the player scouts and attacks. NONE if there is none. */
function seesPointNow(world: World, player: number, x: number, y: number): boolean {
  return visionAt(world, player, Math.floor(y / FP_ONE) * world.config.map.width + Math.floor(x / FP_ONE)) === VISION_SEEN;
}

function enemyStartPlayer(state: BrainState, world: World): number {
  const teams = world.config.playerTeams;
  for (let p = 0; p < teams.length; p++) {
    if (teams[p] !== teams[state.player] && world.defeated[p] === 0) return p;
  }
  return NONE;
}

/**
 * The mean of `count` positions whose sum is `sum`, rounded toward the map centre `centre`, so
 * the mean of half-turned positions is the half-turned mean (Math.floor rounds down on both
 * halves of the map).
 */
function symmetricMean(sum: number, count: number, centre: number): number {
  return centre + Math.trunc((sum - count * centre) / count);
}

/** The structure of `list` at position `rank` when ordered by squared distance to (x, y), then entity index. */
function rankedNearest(list: readonly StructureMemory[], x: number, y: number, rank: number): StructureMemory {
  const order = list.toSorted((a, b) => pointDistSq(a.x, a.y, x, y) - pointDistSq(b.x, b.y, x, y) || a.entity - b.entity);
  return order[rank];
}

function pointDistSq(ax: number, ay: number, bx: number, by: number): number {
  const dx = ax - bx;
  const dy = ay - by;
  return dx * dx + dy * dy;
}

// ---- Rule 2 of milestone-1 section 3.8: scouting ----

/**
 * Until the player has seen an enemy structure, its fastest combat unit (ties to the lower
 * index) moves to the enemy start, and the army leaves it alone. A scout that stops before it
 * gets there is sent again.
 */
function scoutEnemyStart(state: BrainState, turn: Turn): void {
  const { world } = turn;
  const { roles, scan } = turn.bound;
  if (scan.enemyStructures.length > 0) state.seenEnemyStructure = true;
  if (state.seenEnemyStructure) {
    state.scout = NONE;
    return;
  }
  const enemy = enemyStartPlayer(state, world);
  if (enemy === NONE) return;
  const scout = state.scout;
  const kept = scout !== NONE && world.alive[scout] === 1 && world.owner[scout] === state.player && roles.isCombat[world.typeIndex[scout]] === 1;
  if (!kept) state.scout = fastestCombatUnit(world, roles, scan);
  if (state.scout === NONE) return;
  if (!kept || world.state[state.scout] === STATE_IDLE) {
    const x = turn.bound.startX[enemy];
    const y = turn.bound.startY[enemy];
    send(state, turn, { tick: world.tick, player: state.player, seq: state.seq, type: 'move', units: [state.scout], x, y });
  }
  leaveArmy(world, scan, state.scout);
}

// ---- Rule 6 of milestone-1 section 3.8: capture points ----

/**
 * Each point it does not own and that is near its home or was once its own gets one infantry
 * unit, the nearest of the army (ties to the lower index), kept from think to think; the unit is
 * ordered again when it no longer has the capture order, and leaves the army while it captures.
 * It reads only its own units and which points it owns, so it obeys the fog (rule 1).
 */
function capturePoints(state: BrainState, turn: Turn): void {
  const { world } = turn;
  const { roles, scan, captors } = turn.bound;
  for (let k = 0; k < captors.length; k++) {
    if (world.pointOwner[k] === state.player) {
      turn.bound.heldPoint[k] = 1;
      captors[k] = NONE;
      continue;
    }
    if (turn.bound.nearPoint[k] === 0 && turn.bound.heldPoint[k] === 0) continue;
    const kept = captors[k] !== NONE && roles.isInfantry[world.typeIndex[captors[k]]] === 1 && inArmy(scan, captors[k]);
    if (!kept) captors[k] = nearestInfantry(world, roles, scan, turn.bound.pointX[k], turn.bound.pointY[k]);
    const captor = captors[k];
    if (captor === NONE) continue;
    if (!kept || world.capturePoint[captor] !== k) {
      send(state, turn, { tick: world.tick, player: state.player, seq: state.seq, type: 'capture', units: [captor], point: k });
    }
    leaveArmy(world, scan, captor);
  }
}

/** Unit `i` is in the army lists of this think: alive, own, and not the scout or another point's captor. */
function inArmy(scan: WorldScan, i: number): boolean {
  for (let k = 0; k < scan.combatCount; k++) {
    if (scan.combat[k] === i) return true;
  }
  return false;
}

function nearestInfantry(world: World, roles: Roles, scan: WorldScan, x: number, y: number): number {
  let best = NONE;
  let bestDistSq = 0;
  for (let k = 0; k < scan.combatCount; k++) {
    const i = scan.combat[k];
    if (roles.isInfantry[world.typeIndex[i]] !== 1) continue;
    const d = distSq(world, i, x, y);
    if (best === NONE || d < bestDistSq) {
      best = i;
      bestDistSq = d;
    }
  }
  return best;
}

function fastestCombatUnit(world: World, roles: Roles, scan: WorldScan): number {
  let best = NONE;
  for (let k = 0; k < scan.combatCount; k++) {
    const i = scan.combat[k];
    if (best === NONE || roles.speed[world.typeIndex[i]] > roles.speed[world.typeIndex[best]]) best = i;
  }
  return best;
}

/** Takes unit `i` out of the army lists of this think. */
function leaveArmy(world: World, scan: WorldScan, i: number): void {
  scan.combatCount = removeEntry(scan.combat, scan.combatCount, i);
  scan.idleCount = removeEntry(scan.idle, scan.idleCount, i);
  scan.armySumX -= world.x[i];
  scan.armySumY -= world.y[i];
}

/** Removes `value` from the first `count` entries of `list`, keeping the order; returns the new count. */
function removeEntry(list: Int32Array, count: number, value: number): number {
  let out = 0;
  for (let k = 0; k < count; k++) {
    if (list[k] !== value) list[out++] = list[k];
  }
  return out;
}

/**
 * Rule 11: the enemy ground combat unit seen now nearest to one of the player's structures, within structureGuard of
 * that structure's edge, or to one of its harvesters on its own half of the map, within harvesterGuard; ties go to the
 * lower index. NONE when there is none. Counts those enemies in state.threatCount.
 */
function nearestThreat(state: BrainState, turn: Turn): number {
  const { world } = turn;
  const { roles, scan } = turn.bound;
  if (scan.enemyCombatCount === 0) return NONE;
  // Only the harvesters on the own half (nearer to the own start than to the enemy's): one that mines next to the
  // enemy base would otherwise call the attack back for good.
  const enemy = enemyStartPlayer(state, world);
  const { startX, startY } = turn.bound;
  const harvesters: number[] = [];
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] !== 1 || world.owner[i] !== state.player || world.typeIndex[i] !== roles.harvesterType) continue;
    if (enemy !== NONE && distSq(world, i, startX[enemy], startY[enemy]) <= distSq(world, i, startX[state.player], startY[state.player])) continue;
    harvesters.push(i);
  }
  let best = NONE;
  let bestDistSq = 0;
  let counted = NONE;
  state.threatCount = 0;
  const consider = (e: number, d: number, reach: number): void => {
    if (d > reach * reach) return;
    if (counted !== e) state.threatCount += 1;
    counted = e;
    if (best === NONE || d < bestDistSq) {
      best = e;
      bestDistSq = d;
    }
  };
  for (let k = 0; k < scan.enemyCombatCount; k++) {
    const e = scan.enemyCombat[k];
    // An aircraft is left to the anti-air: an army sent after one it cannot hit would wait under it for good.
    if (turn.bound.isAir[world.typeIndex[e]] === 1) continue;
    for (let m = 0; m < scan.structureCount; m++) {
      const s = scan.structures[m];
      consider(e, distSq(world, e, world.x[s], world.y[s]), AI_HABITS.structureGuard + ((roles.footprint[world.typeIndex[s]] * FP_ONE) >> 1));
    }
    for (const h of harvesters) consider(e, distSq(world, e, world.x[h], world.y[h]), AI_HABITS.harvesterGuard);
  }
  return best;
}

/** Without an attack, the whole army answers a new threat; while it lasts, idle units join it. */
function defend(state: BrainState, turn: Turn, threat: number): void {
  const { scan } = turn.bound;
  const { x, y } = turn.world;
  if (state.defending) attackMove(state, turn, scan.idle, scan.idleCount, x[threat], y[threat]);
  else attackMove(state, turn, scan.combat, scan.combatCount, x[threat], y[threat]);
  state.defending = true;
}

/**
 * Rule 11 during an attack: at a new threat, the members of the attack within recallReach of it leave the attack and
 * turn back, and every unit outside the attack (new ones included) goes to the threat; while it lasts, idle units
 * outside the attack join it. The rest of the attack goes on; once the threat is gone, the defenders regroup (rule 10).
 */
function defendDuringAttack(state: BrainState, turn: Turn, threat: number): void {
  const { world } = turn;
  const { memberSerial } = turn.bound;
  const tx = world.x[threat];
  const ty = world.y[threat];
  if (!state.defending) {
    for (const i of armySplit(turn).members) {
      if (distSq(world, i, tx, ty) > AI_HABITS.recallReach * AI_HABITS.recallReach) continue;
      memberSerial[i] = 0;
      state.launchSize -= 1;
    }
    const defenders = armySplit(turn).reserves;
    attackMove(state, turn, defenders, defenders.length, tx, ty);
  } else {
    const idle = idleOf(world, armySplit(turn).reserves);
    attackMove(state, turn, idle, idle.length, tx, ty);
  }
  state.defending = true;
}

/** New units, and units back from a fight, gather at the staging point. */
function sendIdleToStaging(state: BrainState, turn: Turn): void {
  const { world } = turn;
  const { scan, stagingX, stagingY } = turn.bound;
  const far: number[] = [];
  for (let k = 0; k < scan.idleCount; k++) {
    const i = scan.idle[k];
    if (distSq(world, i, stagingX, stagingY) > STAGING_RADIUS * STAGING_RADIUS) far.push(i);
  }
  attackMove(state, turn, Int32Array.from(far), far.length, stagingX, stagingY);
}

// ---- Harvesters that block each other ----

/**
 * Two harvesters that meet exactly head-on stay stuck: each steps aside to its own right, so
 * the two move apart.
 */
function freeStuckHarvesters(state: BrainState, turn: Turn): void {
  const { world } = turn;
  const { scan } = turn.bound;
  // Clamped to [1, side - 1] on each axis: a range that a half turn maps onto itself.
  const maxX = world.config.map.width * FP_ONE - 1;
  const maxY = world.config.map.height * FP_ONE - 1;
  for (let k = 0; k < scan.stuckCount; k++) {
    const i = scan.stuck[k];
    const facingDirection = ((world.facing[i] + (1 << (ANGLE_PER_DIRECTION_SHIFT - 1))) >> ANGLE_PER_DIRECTION_SHIFT) & 7;
    const side = (facingDirection + QUARTER_TURN_DIRECTIONS) & 7;
    const x = Math.min(maxX, Math.max(1, world.x[i] + DIRECTION_DX[side] * SIDESTEP));
    const y = Math.min(maxY, Math.max(1, world.y[i] + DIRECTION_DY[side] * SIDESTEP));
    send(state, turn, { tick: world.tick, player: state.player, seq: state.seq, type: 'move', units: [i], x, y });
  }
}
