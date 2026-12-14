// Combat (tick step 7): reload, face and fire at targets in range; mark targets to chase.
import { AIR_DOCKED, ENGAGE_CHASE, ENGAGE_HOLD, ENGAGE_NONE, NO_ENTITY, ORDER_GROUND } from './constants.ts';
import { angleOf, divTrunc } from './intmath.ts';
import { isPoweredDown } from './power.ts';
import { reachSq } from './targeting.ts';
import { isJammed } from './powers.ts';
import { damageAgainstOf, rangeOf } from './upgrades.ts';
import { harden } from './veterancy.ts';
import type { WorldState } from './world.ts';

/**
 * Hits are instant and lower indices fire first. Every unit alive at the start of the tick
 * fires, even if it was hit this tick; a shooter skips a target whose hit points already
 * reached 0 this tick, since that target is removed in the death step. Range to a structure
 * is measured to its edge. A structure under construction does not fire, nor does a powered structure without power (section 3.1). A target nearer than
 * the weapon's minimum range is held but not fired at. A splash weapon hits, besides its target,
 * every entity of another player within the splash radius of the target (to its edge) whose
 * armour class its target flag allows, by ascending index (milestone-1 section 3.2). A jet fires
 * only while its clip holds a shot, and each shot takes one (section 3.5); a docked jet is inside
 * its building, so no splash reaches it. A unit on an attack-ground order fires at its goal point
 * instead (groundShot). A jammed entity (rank powers, section 3.4) aims but does not fire.
 */
export function resolveCombat(state: WorldState): void {
  const { alive, typeIndex, target, x, y, hp, facing, cooldown, engagement, constructionLeft, types } = state;
  for (let i = 0; i < state.highWater; i++) {
    engagement[i] = ENGAGE_NONE;
    if (alive[i] !== 1 || constructionLeft[i] > 0 || isPoweredDown(state, i)) continue;
    const type = typeIndex[i];
    if (types.hasWeapon[type] !== 1) continue;
    if (cooldown[i] > 0) cooldown[i] -= 1;
    if (state.order[i] === ORDER_GROUND) {
      groundShot(state, i);
      continue;
    }
    const victim = target[i];
    if (victim === NO_ENTITY) continue;
    const dx = x[victim] - x[i];
    const dy = y[victim] - y[i];
    const d = dx * dx + dy * dy;
    if (d > reachSq(state, rangeOf(state, i), victim)) {
      engagement[i] = ENGAGE_CHASE;
      continue;
    }
    engagement[i] = ENGAGE_HOLD;
    if (dx !== 0 || dy !== 0) facing[i] = angleOf(dx, dy);
    if (cooldown[i] !== 0 || hp[victim] <= 0 || tooClose(state, type, victim, d) || isJammed(state, i)) continue;
    if (types.isJet[type] === 1) {
      if (state.ammo[i] === 0) continue;
      state.ammo[i] -= 1;
    }
    hit(state, i, victim);
    cooldown[i] = types.cooldownTicks[type];
    state.lastCombatTick[i] = state.tick;
    if (types.splash[type] > 0) splash(state, i, victim);
  }
}

/**
 * Attack ground: out of weapon range of the goal point the unit keeps moving (no engagement); in
 * range it stands, faces the point and fires when reloaded and not inside its minimum range. The shot
 * hits no entity directly; a splash weapon hits every live entity but the shooter, of any owner, within
 * the splash radius of the point (to its edge) whose armour class its target flag allows, by ascending index.
 */
function groundShot(state: WorldState, i: number): void {
  const { types } = state;
  const type = state.typeIndex[i];
  const dx = state.goalX[i] - state.x[i];
  const dy = state.goalY[i] - state.y[i];
  const d = dx * dx + dy * dy;
  const range = rangeOf(state, i);
  if (d > range * range) return;
  state.engagement[i] = ENGAGE_HOLD;
  if (dx !== 0 || dy !== 0) state.facing[i] = angleOf(dx, dy);
  const minRange = types.minRange[type];
  if (state.cooldown[i] !== 0 || (minRange > 0 && d < minRange * minRange) || isJammed(state, i)) return;
  state.cooldown[i] = types.cooldownTicks[type];
  state.lastCombatTick[i] = state.tick;
  const radius = types.splash[type];
  if (radius === 0) return;
  const { alive, typeIndex, x, y, hp } = state;
  const mask = types.targets[type];
  for (let j = 0; j < state.highWater; j++) {
    if (j === i || alive[j] !== 1 || hp[j] <= 0) continue;
    if (((mask >> types.armorClass[typeIndex[j]]) & 1) === 0) continue;
    const ex = x[j] - state.goalX[i];
    const ey = y[j] - state.goalY[i];
    if (ex * ex + ey * ey <= reachSq(state, radius, j)) hit(state, i, j);
  }
}

/** The target is nearer than the minimum range (measured to its edge). */
export function tooClose(state: WorldState, shooterType: number, victim: number, distSq: number): boolean {
  const minRange = state.types.minRange[shooterType];
  return minRange > 0 && distSq < reachSq(state, minRange, victim);
}

function splash(state: WorldState, shooter: number, centre: number): void {
  splashAround(state, shooter, state.x[centre], state.y[centre], centre);
}

/** A bomb of a bomb run (section 3.5): the bomber's splash around the point (x, y), with no centre target. */
export function blastAt(state: WorldState, shooter: number, x: number, y: number): void {
  splashAround(state, shooter, x, y, NO_ENTITY);
}

/** Hits every live entity of another player but `skip` within the shooter's splash of (cx, cy), by ascending index. */
function splashAround(state: WorldState, shooter: number, cx: number, cy: number, skip: number): void {
  const { alive, owner, typeIndex, x, y, hp, types } = state;
  const radius = types.splash[typeIndex[shooter]];
  const mask = types.targets[typeIndex[shooter]];
  for (let j = 0; j < state.highWater; j++) {
    if (j === skip || alive[j] !== 1 || hp[j] <= 0 || owner[j] === owner[shooter] || state.airState[j] === AIR_DOCKED) continue;
    if (((mask >> types.armorClass[typeIndex[j]]) & 1) === 0) continue;
    const dx = x[j] - cx;
    const dy = y[j] - cy;
    if (dx * dx + dy * dy <= reachSq(state, radius, j)) hit(state, shooter, j);
  }
}

/** One hit: the victim loses the shot's damage; the hit that brings it to 0 names its killer; a victim that survives may harden. */
function hit(state: WorldState, shooter: number, victim: number): void {
  const damage = shotDamage(state, shooter, state.typeIndex[victim]);
  state.hp[victim] -= damage;
  state.lastCombatTick[victim] = state.tick;
  if (state.hp[victim] <= 0) state.killer[victim] = shooter;
  else harden(state, victim, damage);
}

/** The shooter's damage (with its owner's upgrades) times armorTable[damageType][armorClass] percent, truncated, at least 1. */
function shotDamage(state: WorldState, shooter: number, victimType: number): number {
  const { types } = state;
  const percent = state.armorPercent[types.damageType[state.typeIndex[shooter]] * state.armorClasses + types.armorClass[victimType]];
  return Math.max(1, divTrunc(damageAgainstOf(state, shooter, victimType) * percent, 100));
}
