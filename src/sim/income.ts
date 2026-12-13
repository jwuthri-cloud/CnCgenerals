// Income buildings (milestone-1 section 3.10). Tick step 15, after the capture points: every
// INCOME_TICKS each complete income building pays its owner, by ascending index. The pay grows by
// perMinute for each full minute since completion (stillSince of a structure is its completion
// tick), up to its cap; the owner's contracts bonus comes on top, as for a Pump Station.
import { INCOME_MINUTE_TICKS, INCOME_TICKS, INT32_MAX } from './constants.ts';
import type { WorldState } from './world.ts';

export function payIncome(state: WorldState): void {
  if (!state.types.anyIncome || state.tick % INCOME_TICKS !== 0) return;
  const { alive, typeIndex, owner, types, constructionLeft } = state;
  for (let i = 0; i < state.highWater; i++) {
    const type = typeIndex[i];
    if (alive[i] !== 1 || types.incomeCredits[type] === 0 || constructionLeft[i] > 0) continue;
    const p = owner[i];
    state.credits[p] = Math.min(INT32_MAX, state.credits[p] + incomePayment(state, i));
  }
}

/** What income building i pays its owner at its next payment. */
export function incomePayment(state: WorldState, i: number): number {
  const type = state.typeIndex[i];
  const minutes = Math.trunc((state.tick - state.stillSince[i]) / INCOME_MINUTE_TICKS);
  const pay = Math.min(state.types.incomeCap[type], state.types.incomeCredits[type] + minutes * state.types.incomePerMinute[type]);
  return pay + Math.trunc((pay * state.playerFaction[state.owner[i]].contractsPercent) / 100);
}

/** The bounty percent of `player`: the largest of its complete income buildings' (shares do not stack). */
export function bountyPercent(state: WorldState, player: number): number {
  if (!state.types.anyIncome) return 0;
  let best = 0;
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] !== 1 || state.owner[i] !== player || state.constructionLeft[i] > 0) continue;
    best = Math.max(best, state.types.incomeBounty[state.typeIndex[i]]);
  }
  return best;
}
