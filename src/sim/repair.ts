// Repairs (tick step 10, after the deaths): repair units and field repair (milestone-1 section 2.1).
import { NO_ENTITY, TICKS_PER_SECOND } from './constants.ts';
import { maxHpOf, repairCapOf } from './upgrades.ts';
import type { WorldState } from './world.ts';

/**
 * Once per second (tick a multiple of 30), by ascending index:
 * - a repair unit (Repair Truck, Recovery Crew) heals own live vehicles within its range (centre
 *   to centre, not itself) by hpPerSecond, up to max hit points: every such vehicle, or with
 *   `single` only the nearest damaged one (ties to the lower index);
 * - then a unit whose player's faction has field repair, and that has neither fired nor been hit
 *   for fieldRepairDelayTicks, heals fieldRepairPercentPerSecond of its max hit points (at least 1)
 *   up to fieldRepairCapPercent of them.
 */
export function applyRepairs(state: WorldState): void {
  if (state.tick % TICKS_PER_SECOND !== 0) return;
  const { alive, typeIndex, types } = state;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] === 1 && types.repairRange[typeIndex[i]] > 0) repairAround(state, i);
  }
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] === 1 && types.isStructure[typeIndex[i]] !== 1) fieldRepair(state, i);
  }
}

function repairAround(state: WorldState, r: number): void {
  const { alive, owner, typeIndex, types, hp, x, y } = state;
  const type = typeIndex[r];
  const rangeSq = types.repairRange[type] * types.repairRange[type];
  const amount = types.repairHp[type];
  const single = types.repairSingle[type] === 1;
  let best = NO_ENTITY;
  let bestDistSq = 0;
  for (let j = 0; j < state.highWater; j++) {
    if (j === r || alive[j] !== 1 || owner[j] !== owner[r] || types.isVehicle[typeIndex[j]] !== 1) continue;
    if (hp[j] <= 0 || hp[j] >= maxHpOf(state, owner[j], typeIndex[j])) continue;
    const dx = x[j] - x[r];
    const dy = y[j] - y[r];
    const d = dx * dx + dy * dy;
    if (d > rangeSq) continue;
    if (!single) heal(state, j, amount, maxHpOf(state, owner[j], typeIndex[j]));
    else if (best === NO_ENTITY || d < bestDistSq) {
      best = j;
      bestDistSq = d;
    }
  }
  if (best !== NO_ENTITY) heal(state, best, amount, maxHpOf(state, owner[best], typeIndex[best]));
}

function fieldRepair(state: WorldState, i: number): void {
  const faction = state.playerFaction[state.owner[i]];
  const capPercent = repairCapOf(state, state.owner[i]);
  if (capPercent === 0 || state.tick - state.lastCombatTick[i] < faction.fieldRepairDelayTicks) return;
  const maxHp = maxHpOf(state, state.owner[i], state.typeIndex[i]);
  const cap = Math.trunc((maxHp * capPercent) / 100);
  if (state.hp[i] >= cap) return;
  heal(state, i, Math.max(1, Math.trunc((maxHp * faction.fieldRepairPercentPerSecond) / 100)), cap);
}

function heal(state: WorldState, i: number, amount: number, limit: number): void {
  state.hp[i] = Math.min(limit, state.hp[i] + amount);
}
