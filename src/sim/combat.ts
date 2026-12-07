// Combat (tick step 7): reload, face and fire at targets in range; mark targets to chase.
import { ENGAGE_CHASE, ENGAGE_HOLD, ENGAGE_NONE, NO_ENTITY } from './constants.ts';
import { angleOf, divTrunc } from './intmath.ts';
import { reachSq } from './targeting.ts';
import type { WorldState } from './world.ts';

/**
 * Hits are instant and lower indices fire first. Every unit alive at the start of the tick
 * fires, even if it was hit this tick; a shooter skips a target whose hit points already
 * reached 0 this tick, since that target is removed in the death step. Range to a structure
 * is measured to its edge. A structure under construction does not fire.
 */
export function resolveCombat(state: WorldState): void {
  const { alive, typeIndex, target, x, y, hp, facing, cooldown, engagement, constructionLeft, types } = state;
  for (let i = 0; i < state.highWater; i++) {
    engagement[i] = ENGAGE_NONE;
    if (alive[i] !== 1 || constructionLeft[i] > 0) continue;
    const type = typeIndex[i];
    if (types.hasWeapon[type] !== 1) continue;
    if (cooldown[i] > 0) cooldown[i] -= 1;
    const victim = target[i];
    if (victim === NO_ENTITY) continue;
    const dx = x[victim] - x[i];
    const dy = y[victim] - y[i];
    if (dx * dx + dy * dy > reachSq(state, types.range[type], victim)) {
      engagement[i] = ENGAGE_CHASE;
      continue;
    }
    engagement[i] = ENGAGE_HOLD;
    if (dx !== 0 || dy !== 0) facing[i] = angleOf(dx, dy);
    if (cooldown[i] === 0 && hp[victim] > 0) {
      hp[victim] -= shotDamage(state, type, typeIndex[victim]);
      cooldown[i] = types.cooldownTicks[type];
    }
  }
}

/** damage times armorTable[damageType][armorClass] percent, truncated, at least 1. */
function shotDamage(state: WorldState, shooterType: number, victimType: number): number {
  const { types } = state;
  const percent = state.armorPercent[types.damageType[shooterType] * state.armorClasses + types.armorClass[victimType]];
  return Math.max(1, divTrunc(types.damage[shooterType] * percent, 100));
}
