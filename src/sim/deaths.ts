// Deaths (tick step 9): remove entities whose hit points reached 0.
import { HARVEST_NONE, NO_ENTITY, NO_NODE, STATE_IDLE } from './constants.ts';
import { applyGroundChange, setFootprintBlocked } from './ground.ts';
import { clearOrder, setTarget } from './world.ts';
import type { WorldState } from './world.ts';

/**
 * Frees dead entities in ascending index order, so the highest index that died this tick is
 * the next one reused. Then clears every reference to a freed index, so that a later spawn
 * into that index is never mistaken for the old entity. When a structure died, its tiles are
 * free again and flow fields and orders follow at once (section 4.1).
 */
export function removeDead(state: WorldState): void {
  const { alive, hp } = state;
  let anyDied = false;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1 || hp[i] > 0) continue;
    freeEntity(state, i);
    anyDied = true;
  }
  if (!anyDied) return;
  clearDanglingReferences(state);
  applyGroundChange(state);
}

/**
 * Removes entity `i` from the world. A structure frees its tiles and loses its production
 * queue without refund. Call clearDanglingReferences after the last removal of a step.
 */
export function freeEntity(state: WorldState, i: number): void {
  if (state.types.isStructure[state.typeIndex[i]] === 1) {
    setFootprintBlocked(state, i, false);
    state.liveStructures[state.owner[i]] -= 1;
    state.constructionLeft[i] = 0;
    state.queueLength[i] = 0;
    state.queueTimer[i] = 0;
  }
  clearOrder(state, i);
  state.alive[i] = 0;
  setTarget(state, i, NO_ENTITY);
  state.ignoredTarget[i] = NO_ENTITY;
  state.state[i] = STATE_IDLE;
  state.cargo[i] = 0;
  state.harvestState[i] = HARVEST_NONE;
  state.harvestTimer[i] = 0;
  state.harvestNode[i] = NO_NODE;
  state.harvestDock[i] = NO_ENTITY;
  state.freeStack[state.freeCount] = i;
  state.freeCount += 1;
}

/** Clears targets, ignored targets and harvester drop-offs that point at a freed index. */
export function clearDanglingReferences(state: WorldState): void {
  const { alive, target, ignoredTarget, harvestDock } = state;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1) continue;
    if (target[i] !== NO_ENTITY && alive[target[i]] !== 1) setTarget(state, i, NO_ENTITY);
    if (ignoredTarget[i] !== NO_ENTITY && alive[ignoredTarget[i]] !== 1) ignoredTarget[i] = NO_ENTITY;
    if (harvestDock[i] !== NO_ENTITY && alive[harvestDock[i]] !== 1) harvestDock[i] = NO_ENTITY;
  }
}
