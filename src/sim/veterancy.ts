// Unit veterancy (milestone-1 section 3.4): XP from kills, Iraq shared lessons, Soviet hardening;
// levels and their bonuses live in the bonus channel (upgrades.ts levelOf).
import { INT32_MAX, KILL_XP_LEVEL_PERCENT, PROMOTION_HEAL_PERCENT } from './constants.ts';
import { entityMaxHpOf, levelOf, rescaleHealth } from './upgrades.ts';
import type { WorldState } from './world.ts';

/** A live unit (not a structure) with a weapon: the only kind that gains XP. */
export function isLiveArmedUnit(state: WorldState, i: number): boolean {
  const type = state.typeIndex[i];
  return state.alive[i] === 1 && state.hp[i] > 0 && state.types.hasWeapon[type] === 1 && state.types.isStructure[type] !== 1;
}

/**
 * Entity i gains `amount` XP (capped at INT32_MAX). On a promotion its health keeps its ratio to the
 * new max HP, then heals PROMOTION_HEAL_PERCENT of the new max HP per level gained, up to the max.
 */
export function gainXp(state: WorldState, i: number, amount: number): void {
  if (amount <= 0) return;
  const level = levelOf(state, i);
  const before = entityMaxHpOf(state, i);
  state.xp[i] = Math.min(INT32_MAX, state.xp[i] + amount);
  const gained = levelOf(state, i) - level;
  if (gained === 0) return;
  const after = entityMaxHpOf(state, i);
  rescaleHealth(state, i, before, after);
  state.hp[i] = Math.min(after, state.hp[i] + Math.trunc((after * PROMOTION_HEAL_PERCENT * gained) / 100));
}

/** XP for killing `victim`: its cost * (100 + 50 * its level) / 100; 0 while under construction. */
export function killXp(state: WorldState, victim: number): number {
  if (state.constructionLeft[victim] > 0) return 0;
  const cost = state.types.buildCost[state.typeIndex[victim]];
  return Math.trunc((cost * (100 + KILL_XP_LEVEL_PERCENT * levelOf(state, victim))) / 100);
}

/**
 * The killer (a live armed unit) gains the kill XP of `victim`. When its owner's faction shares
 * lessons, every other own live armed unit within sharedXpRadius of the victim gains sharedXpPercent
 * of it, rounded down, by ascending index; a shared gain is not shared again.
 */
export function awardKillXp(state: WorldState, killer: number, victim: number): void {
  const xp = killXp(state, victim);
  gainXp(state, killer, xp);
  const faction = state.playerFaction[state.owner[killer]];
  if (faction.sharedXpPercent === 0) return;
  const share = Math.trunc((xp * faction.sharedXpPercent) / 100);
  const radiusSq = faction.sharedXpRadius * faction.sharedXpRadius;
  for (let j = 0; j < state.highWater; j++) {
    if (j === killer || state.owner[j] !== state.owner[killer] || !isLiveArmedUnit(state, j)) continue;
    const dx = state.x[j] - state.x[victim];
    const dy = state.y[j] - state.y[victim];
    if (dx * dx + dy * dy <= radiusSq) gainXp(state, j, share);
  }
}

/**
 * Hardening: a live armed unit whose faction hardens gains, for `damage` it took and survived,
 * damage * cost * hardeningPercent / (100 * its max HP) XP, truncated.
 */
export function harden(state: WorldState, i: number, damage: number): void {
  const percent = state.playerFaction[state.owner[i]].hardeningPercent;
  if (percent === 0 || !isLiveArmedUnit(state, i)) return;
  const cost = state.types.buildCost[state.typeIndex[i]];
  gainXp(state, i, Math.trunc((damage * cost * percent) / (100 * entityMaxHpOf(state, i))));
}
