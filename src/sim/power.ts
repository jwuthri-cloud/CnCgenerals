// The power grid (milestone-1 section 3.1): supply and demand per player, the clamped penalty
// and its switch-offs. Tick step 2, before construction and production.
import {
  BOOST_PRODUCTION,
  POWER_BLACKOUT,
  POWER_NORMAL,
  POWER_SHORT,
  SPEED_BLACKOUT,
  SPEED_NORMAL,
  SPEED_SHORT,
  STATE_MOVING,
} from './constants.ts';
import type { World } from './types.ts';
import { requireInt } from './validate.ts';
import { boostOf, powerOf } from './upgrades.ts';
import { toState } from './world.ts';
import type { WorldState } from './world.ts';

/** The power of one player, as the HUD shows it. */
export type PowerStatus = {
  readonly supply: number;
  readonly demand: number;
  /** POWER_NORMAL, POWER_SHORT or POWER_BLACKOUT, from supply and demand alone. */
  readonly level: number;
  /** The level that has effect: POWER_NORMAL while a grace timer runs. */
  readonly effective: number;
  /** Ticks of grace left before a deficit has effect; 0 without a deficit or once the grace ran out. */
  readonly graceLeft: number;
  /** Production speed percent (100, 75, 60, or the surplus speed). */
  readonly speed: number;
  /** 1 = powered defences, the minimap and the superweapon countdown are off. */
  readonly switchedOff: number;
};

/** The level of supply against demand; 0 and 0 is normal. */
export function powerLevel(supply: number, demand: number): number {
  if (supply >= demand) return POWER_NORMAL;
  return supply * 2 >= demand ? POWER_SHORT : POWER_BLACKOUT;
}

/**
 * Sums each player's supply and demand: complete structures, and units with power that are not
 * moving and have stood still for their faction's powerParkTicks. A deficit counts its ticks; it
 * has effect once they pass the faction's grace. With effect, the speed is 75 (short) or 60
 * (blackout) and the switch-offs are on; without, the speed is 100, or the faction's surplus
 * speed when supply > 0 and supply is at least its surplus percent of demand.
 */
export function updatePower(state: WorldState): void {
  if (!state.types.anyPower) return;
  const { alive, typeIndex, owner, types, constructionLeft, powerSupply, powerDemand, tick } = state;
  powerSupply.fill(0);
  powerDemand.fill(0);
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1) continue;
    const type = typeIndex[i];
    const power = powerOf(state, i);
    if (power === 0) continue;
    const p = owner[i];
    if (types.isStructure[type] === 1) {
      if (constructionLeft[i] > 0) continue;
      if (power > 0) powerSupply[p] += power;
      else powerDemand[p] -= power;
      continue;
    }
    if (state.state[i] === STATE_MOVING) state.stillSince[i] = tick;
    else if (tick - state.stillSince[i] >= state.playerFaction[p].powerParkTicks) powerSupply[p] += power;
  }
  for (let p = 0; p < state.playerCount; p++) {
    const faction = state.playerFaction[p];
    const level = powerLevel(powerSupply[p], powerDemand[p]);
    state.powerDeficitTicks[p] = level === POWER_NORMAL ? 0 : state.powerDeficitTicks[p] + 1;
    const effective = state.powerDeficitTicks[p] > faction.powerGraceTicks ? level : POWER_NORMAL;
    state.switchedOff[p] = effective === POWER_NORMAL ? 0 : 1;
    // A production boost (rank powers, section 3.4) adds its percent of this speed.
    const speed = speedOf(effective, powerSupply[p], powerDemand[p], faction.powerSurplusPercent, faction.powerSurplusSpeed);
    state.speedPercent[p] = speed + Math.trunc((speed * boostOf(state, p, BOOST_PRODUCTION)) / 100);
  }
}

function speedOf(effective: number, supply: number, demand: number, surplusPercent: number, surplusSpeed: number): number {
  if (effective === POWER_SHORT) return SPEED_SHORT;
  if (effective === POWER_BLACKOUT) return SPEED_BLACKOUT;
  if (surplusSpeed > 0 && supply > 0 && supply * 100 >= demand * surplusPercent) return surplusSpeed;
  return SPEED_NORMAL;
}

/** The power of `player` as of the last tick. */
export function powerStatus(world: World, player: number): PowerStatus {
  const state = toState(world);
  requireInt(player, 0, state.playerCount - 1, 'powerStatus player');
  const supply = state.powerSupply[player];
  const demand = state.powerDemand[player];
  const level = powerLevel(supply, demand);
  const grace = state.playerFaction[player].powerGraceTicks;
  const deficit = state.powerDeficitTicks[player];
  return {
    supply,
    demand,
    level,
    effective: state.switchedOff[player] === 1 ? level : POWER_NORMAL,
    graceLeft: level !== POWER_NORMAL && deficit <= grace ? grace - deficit + 1 : 0,
    speed: state.speedPercent[player],
    switchedOff: state.switchedOff[player],
  };
}

/** The entity is a powered structure whose owner's power is off: it does not fire. */
export function isPoweredDown(state: WorldState, i: number): boolean {
  return state.types.powered[state.typeIndex[i]] === 1 && state.switchedOff[state.owner[i]] === 1;
}

/**
 * The superweapon countdown of `player` runs (section 3.6): a hook for slice 10, true while its
 * power is on.
 */
export function superweaponCountdownRuns(world: World, player: number): boolean {
  const state = toState(world);
  requireInt(player, 0, state.playerCount - 1, 'superweaponCountdownRuns player');
  return state.switchedOff[player] === 0;
}
