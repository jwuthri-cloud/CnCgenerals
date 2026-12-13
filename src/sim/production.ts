// The build and train commands (match contract, sections 4.4 and 4.5) and the per-tick
// construction and production step.
import { EXIT_RING_LIMIT, FP_ONE, FP_SHIFT, NO_FIELD, NO_RALLY, NO_TILE, ORDER_MOVE, QUEUE_LIMIT } from './constants.ts';
import { acquireField, resolveGoalTile } from './flowfield.ts';
import { isqrt } from './intmath.ts';
import { advanceConstruction, isCompleteStructure, isPlaceable, nearestRingTile, placeStructure } from './structures.ts';
import type { BuildCommand, BuildRefusal, CancelCommand, TrainCommand, TrainRefusal, World } from './types.ts';
import { requireInt } from './validate.ts';
import { NO_FACTION, addEntity, hasFreeIndex, setOrder, tileOf, toState } from './world.ts';
import type { WorldState } from './world.ts';
import { RESEARCH_NONE, RESEARCH_QUEUED, completeResearch, researchStateOf } from './upgrades.ts';
import { dockNewJet, freePadCount } from './air.ts';
import { ownsSuperweapon } from './superweapons.ts';

export function productionQueueLength(world: World, structure: number): number {
  const state = toState(world);
  requireInt(structure, 0, state.capacity - 1, 'productionQueueLength structure');
  return state.queueLength[structure];
}

/** Runs a build command; a failed check drops it and counts it in `rejected`. */
export function executeBuild(state: WorldState, command: BuildCommand): void {
  if (!tryBuild(state, command)) state.rejected[command.player] += 1;
}

/** Runs a train command; a failed check drops it and counts it in `rejected`. */
export function executeTrain(state: WorldState, command: TrainCommand): void {
  if (!tryTrain(state, command)) state.rejected[command.player] += 1;
}

/**
 * Runs a cancel command: entry `slot` of an own structure's queue leaves it and its paid cost
 * comes back. Cancelling the entry in production starts the next one. An empty slot is rejected.
 */
export function executeCancel(state: WorldState, command: CancelCommand): void {
  const { player, structure: s, slot } = command;
  const length = state.queueLength[s];
  if (state.alive[s] !== 1 || state.owner[s] !== player || slot >= length) {
    state.rejected[player] += 1;
    return;
  }
  const first = s * QUEUE_LIMIT;
  state.credits[player] += state.queuePaid[first + slot];
  state.queueType.copyWithin(first + slot, first + slot + 1, first + length);
  state.queuePaid.copyWithin(first + slot, first + slot + 1, first + length);
  state.queueLength[s] = length - 1;
  if (slot === 0) state.queueTimer[s] = length > 1 ? entryTicks(state, state.queueType[first]) : 0;
}

/**
 * The first failed check of section 4.4, in its order, or null when all pass. Shared by the
 * build command and buildRefusal, so that the answer and the command cannot differ.
 */
export function buildCheck(state: WorldState, player: number, typeIndex: number, tileX: number, tileY: number): BuildRefusal | null {
  const { types } = state;
  if (state.defeated[player] === 1) return 'defeated';
  if (types.isStructure[typeIndex] !== 1 || types.buildable[typeIndex] !== 1 || !isOwnFaction(state, player, typeIndex)) {
    return 'not-buildable';
  }
  // Superweapons (section 3.6): none with the match option off, and at most one per player.
  if (types.superweapon[typeIndex] !== null) {
    if (state.config.superweapons === false) return 'not-buildable';
    if (ownsSuperweapon(state, player)) return 'limit';
  }
  if (!ownsRequirements(state, player, typeIndex)) return 'requires';
  if (state.credits[player] < types.buildCost[typeIndex]) return 'credits';
  if (!isPlaceable(state, player, typeIndex, tileX, tileY)) return 'placement';
  return null;
}

/**
 * The first failed check of section 4.5, in its order, or null when all pass. Shared by the
 * train command and trainRefusal, so that the answer and the command cannot differ.
 */
export function trainCheck(state: WorldState, player: number, structure: number, typeIndex: number): TrainRefusal | null {
  const { types } = state;
  if (state.defeated[player] === 1) return 'defeated';
  if (!isCompleteStructure(state, structure) || state.owner[structure] !== player) return 'structure';
  const typeCount = types.buildCost.length;
  if (typeIndex >= typeCount) return researchCheck(state, player, structure, typeIndex - typeCount);
  if (!types.produces[state.typeIndex[structure]].includes(typeIndex) || types.buildable[typeIndex] !== 1) return 'not-produced';
  if (!ownsRequirements(state, player, typeIndex)) return 'requires';
  // A jet owns a pad of the building that trains it (milestone-1 section 3.5).
  if (types.isJet[typeIndex] === 1 && freePadCount(state, structure) <= 0) return 'pads-full';
  if (state.credits[player] < trainCost(state, player, typeIndex)) return 'credits';
  if (state.queueLength[structure] >= QUEUE_LIMIT) return 'queue-full';
  const cap = state.config.maxUnitsPerPlayer;
  if (cap !== undefined && unitsAndQueuedEntries(state, player) >= cap) return 'unit-cap';
  return null;
}

/** The checks of section 4.4; on success the cost is paid and construction starts. */
function tryBuild(state: WorldState, command: BuildCommand): boolean {
  const { player, typeIndex, tileX, tileY } = command;
  if (buildCheck(state, player, typeIndex, tileX, tileY) !== null) return false;
  // Not a check of section 4.4: the structure must appear at once, so a full world rejects it.
  if (!hasFreeIndex(state)) return false;
  state.credits[player] -= state.types.buildCost[typeIndex];
  placeStructure(state, typeIndex, player, tileX, tileY, state.types.buildTicks[typeIndex]);
  return true;
}

/**
 * Research of upgrade u (section 3.3), after the defeat and structure checks: the structure
 * researches it, the player has not researched or queued it, can pay, and the queue has room.
 */
function researchCheck(state: WorldState, player: number, structure: number, u: number): TrainRefusal | null {
  if (!state.types.researches[state.typeIndex[structure]].includes(u)) return 'not-produced';
  const research = researchStateOf(state, player, u);
  if (research !== RESEARCH_NONE) return research === RESEARCH_QUEUED ? 'researching' : 'researched';
  if (state.credits[player] < state.config.upgrades![u].cost) return 'credits';
  if (state.queueLength[structure] >= QUEUE_LIMIT) return 'queue-full';
  return null;
}

/** Ticks of a queue entry: a unit's build ticks, or an upgrade's research ticks. */
function entryTicks(state: WorldState, entry: number): number {
  const typeCount = state.types.buildTicks.length;
  return entry < typeCount ? state.types.buildTicks[entry] : state.config.upgrades![entry - typeCount].ticks;
}

/** The checks of section 4.5; on success the cost is paid and the entry joins the queue. */
function tryTrain(state: WorldState, command: TrainCommand): boolean {
  const { player, structure, typeIndex } = command;
  if (trainCheck(state, player, structure, typeIndex) !== null) return false;
  const cost = trainCost(state, player, typeIndex);
  state.credits[player] -= cost;
  const length = state.queueLength[structure];
  state.queueType[structure * QUEUE_LIMIT + length] = typeIndex;
  state.queuePaid[structure * QUEUE_LIMIT + length] = cost;
  state.queueLength[structure] = length + 1;
  if (length === 0) state.queueTimer[structure] = entryTicks(state, typeIndex);
  return true;
}

/** A type without a faction, or any type for a player without one, is everyone's; else only its faction's players'. */
function isOwnFaction(state: WorldState, player: number, typeIndex: number): boolean {
  const faction = state.types.faction[typeIndex];
  const own = state.playerFactionIndex[player];
  return faction === NO_FACTION || own === NO_FACTION || faction === own;
}

/**
 * What `player` pays to train `typeIndex`: the build cost, less production learning (section 2.1):
 * learningPercent off for each learningEvery units of the type trained, at most learningMaxPercent off.
 */
export function trainCost(state: WorldState, player: number, typeIndex: number): number {
  const typeCount = state.types.buildCost.length;
  if (typeIndex >= typeCount) return state.config.upgrades![typeIndex - typeCount].cost;
  const cost = state.types.buildCost[typeIndex];
  const faction = state.playerFaction[player];
  if (faction.learningEvery === 0) return cost;
  const trained = state.trained[player * state.types.buildCost.length + typeIndex];
  const off = Math.min(faction.learningMaxPercent, Math.trunc(trained / faction.learningEvery) * faction.learningPercent);
  return Math.trunc((cost * (100 - off)) / 100);
}

/** The player owns a complete structure of every type in build.requires of `typeIndex`. */
function ownsRequirements(state: WorldState, player: number, typeIndex: number): boolean {
  const required = state.types.requires[typeIndex];
  for (let k = 0; k < required.length; k++) {
    if (!ownsCompleteStructureOfType(state, player, required[k])) return false;
  }
  return true;
}

function ownsCompleteStructureOfType(state: WorldState, player: number, typeIndex: number): boolean {
  for (let i = 0; i < state.highWater; i++) {
    if (state.typeIndex[i] === typeIndex && state.owner[i] === player && isCompleteStructure(state, i)) return true;
  }
  return false;
}

/** Live entities of the player that are not structures, plus the entries in all its queues but research ones. */
export function unitsAndQueuedEntries(state: WorldState, player: number): number {
  const { alive, owner, typeIndex, types, queueLength } = state;
  let count = 0;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1 || owner[i] !== player) continue;
    // A structure that researches queues only research, which is not a unit (section 3.3).
    if (types.isStructure[typeIndex[i]] !== 1) count += 1;
    else if (types.researches[typeIndex[i]].length === 0) count += queueLength[i];
  }
  return count;
}

/**
 * Tick step 3: construction and production, by ascending entity index. A busy structure gains its
 * owner's production speed percent (section 3.1) and builds one tick per 100 gained; an idle one
 * starts again from 0.
 */
export function advanceStructures(state: WorldState): void {
  if (!state.types.anyStructure) return;
  const { alive, typeIndex, types, constructionLeft, queueLength, buildProgress } = state;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1 || types.isStructure[typeIndex[i]] !== 1) continue;
    if (constructionLeft[i] === 0 && queueLength[i] === 0) {
      buildProgress[i] = 0;
      continue;
    }
    const progress = buildProgress[i] + state.speedPercent[state.owner[i]];
    buildProgress[i] = progress % 100;
    for (let k = Math.trunc(progress / 100); k > 0; k--) {
      if (constructionLeft[i] > 0) advanceConstruction(state, i);
      else if (queueLength[i] > 0) advanceQueue(state, i);
    }
  }
}

/**
 * The first entry counts down; at 0 its unit appears on the exit tile, idle or on its way to the
 * structure's rally point (a harvester goes to harvest instead), and the next entry
 * starts. With no free exit tile, or no free entity index (a full world, which section 4.5
 * does not define), the entry waits at 0 and tries again on the next tick.
 */
function advanceQueue(state: WorldState, s: number): void {
  const { queueType, queueTimer } = state;
  if (queueTimer[s] > 0) queueTimer[s] -= 1;
  if (queueTimer[s] > 0) return;
  const first = s * QUEUE_LIMIT;
  const owner = state.owner[s];
  const typeCount = state.types.buildCost.length;
  if (queueType[first] >= typeCount) {
    // A research entry: the upgrade takes effect, no unit appears.
    completeResearch(state, owner, queueType[first] - typeCount);
  } else if (state.types.isJet[queueType[first]] === 1) {
    // A jet appears docked on the lowest free pad of its building (its train check kept one free).
    if (!hasFreeIndex(state)) return;
    const jet = addEntity(state, queueType[first], owner, state.x[s], state.y[s]);
    if (!dockNewJet(state, jet, s)) throw new Error(`advanceQueue: no free pad for a jet of structure ${s}`);
    state.trained[owner * typeCount + queueType[first]] += 1;
  } else {
    if (!hasFreeIndex(state)) return;
    const tile = exitTile(state, s);
    if (tile === NO_TILE) return;
    const width = state.ground.width;
    const half = FP_ONE >> 1;
    const unit = addEntity(state, queueType[first], owner, ((tile % width) << FP_SHIFT) + half, (Math.floor(tile / width) << FP_SHIFT) + half);
    if (state.rallyX[s] !== NO_RALLY && state.types.isHarvester[queueType[first]] !== 1) moveToRally(state, unit, s);
    state.trained[owner * typeCount + queueType[first]] += 1;
  }
  const length = state.queueLength[s] - 1;
  queueType.copyWithin(first, first + 1, first + 1 + length);
  state.queuePaid.copyWithin(first, first + 1, first + 1 + length);
  state.queueLength[s] = length;
  queueTimer[s] = length > 0 ? entryTicks(state, queueType[first]) : 0;
}

/**
 * A move order of the new unit to the rally point of structure s, as a move command of a group of
 * one gives it (commands.ts): an impassable rally tile is replaced by the nearest passable one.
 * A helicopter flies straight to the point, without a flow field (section 3.5).
 */
function moveToRally(state: WorldState, unit: number, s: number): void {
  const x = state.rallyX[s];
  const y = state.rallyY[s];
  const radius = state.types.radius[state.typeIndex[unit]];
  if (state.types.isAir[state.typeIndex[unit]] === 1) {
    setOrder(state, unit, ORDER_MOVE, NO_FIELD, x, y, Math.max(FP_ONE, isqrt(2 * radius * radius)));
    return;
  }
  const width = state.map.width;
  const requestedTile = tileOf(state, x, y);
  const goalTile = resolveGoalTile(state.ground, requestedTile);
  const half = FP_ONE >> 1;
  const goalX = goalTile === requestedTile ? x : ((goalTile % width) << FP_SHIFT) + half;
  const goalY = goalTile === requestedTile ? y : (Math.floor(goalTile / width) << FP_SHIFT) + half;
  setOrder(state, unit, ORDER_MOVE, acquireField(state.flow, goalTile), goalX, goalY, Math.max(FP_ONE, isqrt(2 * radius * radius)));
}

/**
 * Of the free tiles at Chebyshev distance 1 from the footprint, the one nearest to the centre
 * of the map; then distance 2, then 3. NO_TILE when all three rings are blocked.
 */
export function exitTile(state: WorldState, s: number): number {
  const centreX = (state.ground.width << FP_SHIFT) >> 1;
  const centreY = (state.ground.height << FP_SHIFT) >> 1;
  for (let ring = 1; ring <= EXIT_RING_LIMIT; ring++) {
    const tile = nearestRingTile(state, s, ring, centreX, centreY);
    if (tile !== NO_TILE) return tile;
  }
  return NO_TILE;
}
