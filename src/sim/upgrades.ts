// Upgrades and the bonus channel (milestone-1 section 3.3). A researched upgrade adds its amount
// to the bonus of each type it names, for its player; every rule that reads a changed number
// reads it through the functions here. Percent bonuses add up in one channel:
// final = base * (100 + sum of bonus percents) / 100, truncated.
import { QUEUE_LIMIT } from './constants.ts';
import type { World } from './types.ts';
import { requireInt } from './validate.ts';
import { toState } from './world.ts';
import type { WorldState } from './world.ts';

/** Research of one upgrade by one player: none, queued in one of its tech buildings, or done. */
export const RESEARCH_NONE = 0;
export const RESEARCH_QUEUED = 1;
export const RESEARCH_DONE = 2;

function withPercent(base: number, percent: number): number {
  return Math.trunc((base * (100 + percent)) / 100);
}

function slot(state: WorldState, player: number, type: number): number {
  return player * state.types.maxHp.length + type;
}

export function maxHpOf(state: WorldState, player: number, type: number): number {
  return withPercent(state.types.maxHp[type], state.bonusHp[slot(state, player, type)]);
}

/** Weapon damage of entity i before armour. */
export function damageOf(state: WorldState, i: number): number {
  const type = state.typeIndex[i];
  return withPercent(state.types.damage[type], state.bonusDamage[slot(state, state.owner[i], type)]);
}

export function speedOf(state: WorldState, i: number): number {
  const type = state.typeIndex[i];
  return withPercent(state.types.speed[type], state.bonusSpeed[slot(state, state.owner[i], type)]);
}

export function rangeOf(state: WorldState, i: number): number {
  const type = state.typeIndex[i];
  return state.types.range[type] + state.bonusRange[slot(state, state.owner[i], type)];
}

/** Sight of entity i; a structure with a weapon sees exactly its range (section 3.8), also after a range upgrade. */
export function sightOf(state: WorldState, i: number): number {
  const type = state.typeIndex[i];
  if (state.types.isStructure[type] === 1 && state.types.hasWeapon[type] === 1) return rangeOf(state, i);
  return state.types.sight[type] + state.bonusSight[slot(state, state.owner[i], type)];
}

/** Supply (> 0) or demand (< 0) of entity i; a bonus changes only a type with power. */
export function powerOf(state: WorldState, i: number): number {
  const type = state.typeIndex[i];
  const base = state.types.power[type];
  return base === 0 ? 0 : base + state.bonusPower[slot(state, state.owner[i], type)];
}

/** Credits a harvester delivery of `cargo` pays `player`. */
export function deliveryOf(state: WorldState, player: number, cargo: number): number {
  return cargo + Math.trunc((cargo * state.bonusHarvest[player]) / 100);
}

/** The field repair cap of `player` in percent of max hit points; 0 without field repair. */
export function repairCapOf(state: WorldState, player: number): number {
  const base = state.playerFaction[player].fieldRepairCapPercent;
  return base === 0 ? 0 : Math.min(100, base + state.bonusRepairCap[player]);
}

/** The research code of a queue entry for upgrade u: queue entries below the type count are units. */
export function researchCode(state: WorldState, u: number): number {
  return state.types.maxHp.length + u;
}

/** Applies upgrade u for `player`; a max hit point change keeps each live unit's health ratio. */
export function completeResearch(state: WorldState, player: number, u: number): void {
  const upgrade = state.config.upgrades![u];
  state.researched[player * state.upgradeCount + u] = 1;
  const { amount } = upgrade;
  if (upgrade.stat === 'harvest') state.bonusHarvest[player] += amount;
  else if (upgrade.stat === 'repair_cap') state.bonusRepairCap[player] += amount;
  for (const type of upgrade.types) {
    const k = slot(state, player, type);
    if (upgrade.stat === 'max_hp') {
      const before = maxHpOf(state, player, type);
      state.bonusHp[k] += amount;
      rescaleHp(state, player, type, before, maxHpOf(state, player, type));
    } else if (upgrade.stat === 'damage') state.bonusDamage[k] += amount;
    else if (upgrade.stat === 'speed') state.bonusSpeed[k] += amount;
    else if (upgrade.stat === 'range') state.bonusRange[k] += amount;
    else if (upgrade.stat === 'sight') state.bonusSight[k] += amount;
    else if (upgrade.stat === 'power') state.bonusPower[k] += amount;
  }
}

function rescaleHp(state: WorldState, player: number, type: number, before: number, after: number): void {
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] !== 1 || state.owner[i] !== player || state.typeIndex[i] !== type || state.hp[i] <= 0) continue;
    state.hp[i] = Math.max(1, Math.trunc((state.hp[i] * after) / before));
  }
}

/** RESEARCH_DONE, RESEARCH_QUEUED (an entry in a queue of one of the player's structures) or RESEARCH_NONE. */
export function researchStateOf(state: WorldState, player: number, u: number): number {
  if (state.researched[player * state.upgradeCount + u] === 1) return RESEARCH_DONE;
  const code = researchCode(state, u);
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] !== 1 || state.owner[i] !== player) continue;
    for (let k = 0; k < state.queueLength[i]; k++) {
      if (state.queueType[i * QUEUE_LIMIT + k] === code) return RESEARCH_QUEUED;
    }
  }
  return RESEARCH_NONE;
}

/** The research of upgrade `upgrade` by `player` as of the last tick: RESEARCH_NONE, RESEARCH_QUEUED or RESEARCH_DONE. */
export function researchState(world: World, player: number, upgrade: number): number {
  const state = toState(world);
  requireInt(player, 0, state.playerCount - 1, 'researchState player');
  requireInt(upgrade, 0, state.upgradeCount - 1, 'researchState upgrade');
  return researchStateOf(state, player, upgrade);
}

/** Max hit points of entity i now, with its owner's upgrades. */
export function entityMaxHp(world: World, i: number): number {
  const state = toState(world);
  requireInt(i, 0, state.capacity - 1, 'entityMaxHp entity');
  return maxHpOf(state, state.owner[i], state.typeIndex[i]);
}
