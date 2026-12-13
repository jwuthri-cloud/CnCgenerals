// Deaths (tick step 9): remove entities whose hit points reached 0.
import { AIR_NONE, HARVEST_NONE, INT32_MAX, NO_ENTITY, NO_NODE, NO_PAD, STATE_IDLE } from './constants.ts';
import { clearLostHomes, killDockedJets } from './air.ts';
import { applyGroundChange, setFootprintBlocked } from './ground.ts';
import { bountyPercent } from './income.ts';
import { clearOrder, setTarget } from './world.ts';
import type { WorldState } from './world.ts';

/**
 * Frees dead entities in ascending index order, so the highest index that died this tick is
 * the next one reused. Before it goes, each dead entity pays its killer's XP and its owner's
 * recovery refund (awardDeath). Then clears every reference to a freed index, so that a later spawn
 * into that index is never mistaken for the old entity. When a structure died, its tiles are
 * free again and flow fields and orders follow at once (section 4.1). The jets docked on an air
 * building that dies die with it; a jet whose building died loses its pad (milestone-1 section 3.5).
 */
export function removeDead(state: WorldState): void {
  const { alive, hp } = state;
  killDockedJets(state);
  let anyDied = false;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1 || hp[i] > 0) continue;
    awardDeath(state, i);
    freeEntity(state, i);
    anyDied = true;
  }
  if (!anyDied) return;
  clearDanglingReferences(state);
  clearLostHomes(state);
  applyGroundChange(state);
}

/**
 * Milestone-1 section 3.4: the unit that dealt the killing hit, if it is a unit with a weapon and
 * still alive, gains XP equal to the victim's cost (0 for a structure under construction or a type
 * without a build block). When its owner's faction shares lessons, every other own unit with a
 * weapon within sharedXpRadius of the victim gains sharedXpPercent of it, rounded down, by
 * ascending index. A destroyed vehicle returns refundPercent of its cost to its owner (section 2.1).
 */
function awardDeath(state: WorldState, victim: number): void {
  const { types, typeIndex, alive, hp, owner } = state;
  const victimType = typeIndex[victim];
  const cost = types.buildCost[victimType];
  const refund = state.playerFaction[owner[victim]].refundPercent;
  if (refund > 0 && types.isVehicle[victimType] === 1 && types.isStructure[victimType] !== 1) {
    const player = owner[victim];
    state.credits[player] = Math.min(INT32_MAX, state.credits[player] + Math.trunc((cost * refund) / 100));
  }
  const killer = state.killer[victim];
  // Trade Bazaar share (section 3.10): the killer's owner gets its bounty percent of an enemy unit's cost.
  if (killer !== NO_ENTITY && types.isStructure[victimType] !== 1 && isEnemy(state, owner[killer], owner[victim])) {
    const share = bountyPercent(state, owner[killer]);
    if (share > 0) state.credits[owner[killer]] = Math.min(INT32_MAX, state.credits[owner[killer]] + Math.trunc((cost * share) / 100));
  }
  if (killer === NO_ENTITY || !isLiveArmedUnit(state, killer)) return;
  const xp = state.constructionLeft[victim] > 0 ? 0 : cost;
  state.xp[killer] = Math.min(INT32_MAX, state.xp[killer] + xp);
  const faction = state.playerFaction[owner[killer]];
  if (faction.sharedXpPercent === 0) return;
  const share = Math.trunc((xp * faction.sharedXpPercent) / 100);
  const radiusSq = faction.sharedXpRadius * faction.sharedXpRadius;
  for (let j = 0; j < state.highWater; j++) {
    if (j === killer || alive[j] !== 1 || hp[j] <= 0 || owner[j] !== owner[killer] || !isLiveArmedUnit(state, j)) continue;
    const dx = state.x[j] - state.x[victim];
    const dy = state.y[j] - state.y[victim];
    if (dx * dx + dy * dy <= radiusSq) state.xp[j] = Math.min(INT32_MAX, state.xp[j] + share);
  }
}

function isEnemy(state: WorldState, a: number, b: number): boolean {
  return state.config.playerTeams[a] !== state.config.playerTeams[b];
}

function isLiveArmedUnit(state: WorldState, i: number): boolean {
  const type = state.typeIndex[i];
  return state.alive[i] === 1 && state.hp[i] > 0 && state.types.hasWeapon[type] === 1 && state.types.isStructure[type] !== 1;
}

/**
 * Removes entity `i` from the world. A structure frees its tiles and loses its production
 * queue without refund. Call clearDanglingReferences after the last removal of a step.
 */
export function freeEntity(state: WorldState, i: number): void {
  if (state.types.isStructure[state.typeIndex[i]] === 1) {
    setFootprintBlocked(state, i, false);
    if (state.types.survival[state.typeIndex[i]] === 1) state.liveStructures[state.owner[i]] -= 1;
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
  state.killer[i] = NO_ENTITY;
  state.airState[i] = AIR_NONE;
  state.home[i] = NO_ENTITY;
  state.pad[i] = NO_PAD;
  state.running[i] = 0;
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
