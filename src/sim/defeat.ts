// Defeat and the end of the match (match contract, section 4.8).
import { clearDanglingReferences, freeEntity } from './deaths.ts';
import type { World } from './types.ts';
import { toState } from './world.ts';
import type { WorldState } from './world.ts';

const NO_TEAM = -1;
const SEVERAL_TEAMS = -2;

/**
 * Tick step 10: a player that has owned a structure that counts for survival and has no live one
 * left is defeated, and its remaining units and structures are removed (milestone-1 section 3.9:
 * defences, income buildings and forward posts do not count). A player that never owned a
 * counting structure is never defeated.
 */
export function applyDefeat(state: WorldState): void {
  if (!state.types.anyStructure) return;
  const { ownedStructure, defeated, liveStructures } = state;
  let anyDefeated = false;
  for (let p = 0; p < state.playerCount; p++) {
    if (ownedStructure[p] === 1 && defeated[p] === 0 && liveStructures[p] === 0) {
      defeated[p] = 1;
      anyDefeated = true;
    }
  }
  if (!anyDefeated) return;
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] === 1 && defeated[state.owner[i]] === 1) freeEntity(state, i);
  }
  clearDanglingReferences(state);
}

/** At least one player is defeated and at most one team still has an undefeated player. */
export function isMatchOver(world: World): boolean {
  const state = toState(world);
  return state.defeated.includes(1) && undefeatedTeam(state) !== SEVERAL_TEAMS;
}

/** The team id when the match is over and exactly one team has an undefeated player; otherwise -1. */
export function winnerTeam(world: World): number {
  const state = toState(world);
  if (!state.defeated.includes(1)) return NO_TEAM;
  const team = undefeatedTeam(state);
  return team === SEVERAL_TEAMS ? NO_TEAM : team;
}

/** The team of all undefeated players; NO_TEAM when every player is defeated, SEVERAL_TEAMS when they differ. */
function undefeatedTeam(state: WorldState): number {
  const teams = state.config.playerTeams;
  let team = NO_TEAM;
  for (let p = 0; p < state.playerCount; p++) {
    if (state.defeated[p] === 1) continue;
    if (team === NO_TEAM) team = teams[p];
    else if (teams[p] !== team) return SEVERAL_TEAMS;
  }
  return team;
}
