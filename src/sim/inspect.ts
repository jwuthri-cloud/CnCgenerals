// Read-only views of the private world state for the match page (play-spec section 5).
// Nothing here changes the world, so no rule and no hash depends on this file.
import { QUEUE_LIMIT } from './constants.ts';
import { buildCheck, trainCheck, trainCost } from './production.ts';
import type { BuildRefusal, TrainRefusal, World } from './types.ts';
import { requireInt } from './validate.ts';
import { toState } from './world.ts';
import type { WorldState } from './world.ts';

/**
 * Why a build command with these arguments would be rejected if it ran now: the first failed
 * check of match-spec section 4.4, or null. Arguments are checked like those of issueCommand.
 */
export function buildRefusal(world: World, player: number, typeIndex: number, tileX: number, tileY: number): BuildRefusal | null {
  const state = toState(world);
  requirePlayer(state, player, 'buildRefusal');
  requireTypeIndex(state, typeIndex, 'buildRefusal');
  requireInt(tileX, 0, state.map.width - 1, 'buildRefusal tileX');
  requireInt(tileY, 0, state.map.height - 1, 'buildRefusal tileY');
  return buildCheck(state, player, typeIndex, tileX, tileY);
}

/**
 * Why a train command with these arguments would be rejected if it ran now: the first failed
 * check of match-spec section 4.5, or null. Arguments are checked like those of issueCommand.
 */
export function trainRefusal(world: World, player: number, structure: number, typeIndex: number): TrainRefusal | null {
  const state = toState(world);
  requirePlayer(state, player, 'trainRefusal');
  requireEntity(state, structure, 'trainRefusal structure');
  requireInt(typeIndex, 0, state.config.unitTypes.length + state.upgradeCount - 1, 'trainRefusal typeIndex');
  return trainCheck(state, player, structure, typeIndex);
}

/** What `player` pays now to train `typeIndex` (its build cost less production learning). */
export function unitCost(world: World, player: number, typeIndex: number): number {
  const state = toState(world);
  requirePlayer(state, player, 'unitCost');
  requireTypeIndex(state, typeIndex, 'unitCost');
  return trainCost(state, player, typeIndex);
}

/** The entity index the entity aims at, or -1. */
export function entityTarget(world: World, entity: number): number {
  const state = toState(world);
  requireEntity(state, entity, 'entityTarget entity');
  return state.target[entity];
}

/** Type index of entry `slot` of the production queue of `structure`; slot 0 is in production. */
export function productionQueueEntry(world: World, structure: number, slot: number): number {
  const state = toState(world);
  requireEntity(state, structure, 'productionQueueEntry structure');
  const length = state.queueLength[structure];
  if (length === 0) throw new Error(`productionQueueEntry: the queue of entity ${structure} is empty`);
  requireInt(slot, 0, length - 1, 'productionQueueEntry slot');
  return state.queueType[structure * QUEUE_LIMIT + slot];
}

/** Ticks left for the first queue entry; 0 when the queue is empty or the entry waits for a free exit tile. */
export function productionTicksLeft(world: World, structure: number): number {
  const state = toState(world);
  requireEntity(state, structure, 'productionTicksLeft structure');
  return state.queueLength[structure] === 0 ? 0 : state.queueTimer[structure];
}

function requirePlayer(state: WorldState, player: number, label: string): void {
  requireInt(player, 0, state.playerCount - 1, `${label} player`);
}

function requireTypeIndex(state: WorldState, typeIndex: number, label: string): void {
  requireInt(typeIndex, 0, state.config.unitTypes.length - 1, `${label} typeIndex`);
}

function requireEntity(state: WorldState, entity: number, label: string): void {
  requireInt(entity, 0, state.capacity - 1, label);
}
