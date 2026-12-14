// Upgrades and the bonus channel (milestone-1 section 3.3). A researched upgrade adds its amount
// to the bonus of each type it names, for its player; every rule that reads a changed number
// reads it through the functions here. Percent bonuses add up in one channel:
// final = base * (100 + sum of bonus percents) / 100, truncated. A unit's veterancy level
// (section 3.4) adds its percents to the same channel, per entity.
import { BOOST_RAID, BOOST_REACH, BOOST_SPEED, BOOST_STATS, QUEUE_LIMIT, VETERANCY_DAMAGE_PERCENT, VETERANCY_HP_PERCENT, VETERANCY_MAX_LEVEL, VETERANCY_XP_MULTIPLES } from './constants.ts';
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

/**
 * The player's boost of `stat` (a BOOST_* constant) now: its amount while a power's boost lasts,
 * else 0 (rank powers, section 3.4). Speed and raid add percents to the bonus channel, reach adds
 * fixed point to sight and weapon range.
 */
export function boostOf(state: WorldState, player: number, stat: number): number {
  const b = player * BOOST_STATS + stat;
  return state.tick < state.boostUntil[b] ? state.boostAmount[b] : 0;
}

function slot(state: WorldState, player: number, type: number): number {
  return player * state.types.maxHp.length + type;
}

export function maxHpOf(state: WorldState, player: number, type: number): number {
  return withPercent(state.types.maxHp[type], state.bonusHp[slot(state, player, type)]);
}

/** Veterancy level 0 to 3 of entity i: the levels whose XP (a multiple of its own cost) it has. A type that costs nothing stays at 0. */
export function levelOf(state: WorldState, i: number): number {
  const cost = state.types.buildCost[state.typeIndex[i]];
  if (cost === 0) return 0;
  let level = 0;
  while (level < VETERANCY_MAX_LEVEL && state.xp[i] >= cost * VETERANCY_XP_MULTIPLES[level]) level += 1;
  return level;
}

/** Max hit points of entity i with its owner's upgrades and its veterancy level. */
export function entityMaxHpOf(state: WorldState, i: number): number {
  const type = state.typeIndex[i];
  return withPercent(state.types.maxHp[type], state.bonusHp[slot(state, state.owner[i], type)] + VETERANCY_HP_PERCENT * levelOf(state, i));
}

/**
 * Weapon damage of entity i before armour against a victim of type `victimType`: damageOf, plus the
 * owner's raid boost in the same channel when the victim is a harvester or a structure.
 */
export function damageAgainstOf(state: WorldState, i: number, victimType: number): number {
  const raid = state.types.isHarvester[victimType] === 1 || state.types.isStructure[victimType] === 1 ? boostOf(state, state.owner[i], BOOST_RAID) : 0;
  if (raid === 0) return damageOf(state, i);
  const type = state.typeIndex[i];
  return withPercent(state.types.damage[type], state.bonusDamage[slot(state, state.owner[i], type)] + VETERANCY_DAMAGE_PERCENT * levelOf(state, i) + raid);
}

/** Weapon damage of entity i before armour, with its owner's upgrades and its veterancy level. */
export function damageOf(state: WorldState, i: number): number {
  const type = state.typeIndex[i];
  return withPercent(state.types.damage[type], state.bonusDamage[slot(state, state.owner[i], type)] + VETERANCY_DAMAGE_PERCENT * levelOf(state, i));
}

export function speedOf(state: WorldState, i: number): number {
  const type = state.typeIndex[i];
  return withPercent(state.types.speed[type], state.bonusSpeed[slot(state, state.owner[i], type)] + boostOf(state, state.owner[i], BOOST_SPEED));
}

export function rangeOf(state: WorldState, i: number): number {
  const type = state.typeIndex[i];
  return state.types.range[type] + state.bonusRange[slot(state, state.owner[i], type)] + boostOf(state, state.owner[i], BOOST_REACH);
}

/** Sight of entity i; a structure with a weapon sees exactly its range (section 3.8), also after a range upgrade. */
export function sightOf(state: WorldState, i: number): number {
  const type = state.typeIndex[i];
  if (state.types.isStructure[type] === 1 && state.types.hasWeapon[type] === 1) return rangeOf(state, i);
  return state.types.sight[type] + state.bonusSight[slot(state, state.owner[i], type)] + boostOf(state, state.owner[i], BOOST_REACH);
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
      state.bonusHp[k] += amount;
      rescaleHp(state, player, type, amount);
    } else if (upgrade.stat === 'damage') state.bonusDamage[k] += amount;
    else if (upgrade.stat === 'speed') state.bonusSpeed[k] += amount;
    else if (upgrade.stat === 'range') state.bonusRange[k] += amount;
    else if (upgrade.stat === 'sight') state.bonusSight[k] += amount;
    else if (upgrade.stat === 'power') state.bonusPower[k] += amount;
  }
}

/** Keeps each live unit's health ratio after its max HP bonus grew by `added` percent (its veterancy included). */
function rescaleHp(state: WorldState, player: number, type: number, added: number): void {
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] !== 1 || state.owner[i] !== player || state.typeIndex[i] !== type || state.hp[i] <= 0) continue;
    const after = entityMaxHpOf(state, i);
    const before = withPercent(state.types.maxHp[type], state.bonusHp[slot(state, player, type)] - added + VETERANCY_HP_PERCENT * levelOf(state, i));
    rescaleHealth(state, i, before, after);
  }
}

/** hp * after / before, truncated, at least 1. */
export function rescaleHealth(state: WorldState, i: number, before: number, after: number): void {
  state.hp[i] = Math.max(1, Math.trunc((state.hp[i] * after) / before));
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

/** Max hit points of entity i now, with its owner's upgrades and its veterancy. */
export function entityMaxHp(world: World, i: number): number {
  const state = toState(world);
  requireInt(i, 0, state.capacity - 1, 'entityMaxHp entity');
  return entityMaxHpOf(state, i);
}

/** Veterancy level of entity i now: 0, or 1 to 3 (Seasoned, Proven, Ace). */
export function entityLevel(world: World, i: number): number {
  const state = toState(world);
  requireInt(i, 0, state.capacity - 1, 'entityLevel entity');
  return levelOf(state, i);
}
