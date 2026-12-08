// Port of src/sim/combat.ts (docs/unity/port-conventions.md).
// Combat (tick step 7): reload, face and fire at targets in range; mark targets to chase.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.IntmathModule;
using static Rts.Sim.TargetingModule;

namespace Rts.Sim
{
    public static class CombatModule
    {
        /// Hits are instant and lower indices fire first. Every unit alive at the start of the tick
        /// fires, even if it was hit this tick; a shooter skips a target whose hit points already
        /// reached 0 this tick, since that target is removed in the death step. Range to a structure
        /// is measured to its edge. A structure under construction does not fire.
        public static void ResolveCombat(WorldState state)
        {
            byte[] alive = state.alive;
            ushort[] typeIndex = state.typeIndex;
            int[] target = state.target;
            int[] x = state.x;
            int[] y = state.y;
            int[] hp = state.hp;
            ushort[] facing = state.facing;
            int[] cooldown = state.cooldown;
            byte[] engagement = state.engagement;
            int[] constructionLeft = state.constructionLeft;
            UnitTypeTable types = state.types;
            for (int i = 0; i < state.highWater; i++)
            {
                engagement[i] = (byte)ENGAGE_NONE;
                if (alive[i] != 1 || constructionLeft[i] > 0) continue;
                int type = typeIndex[i];
                if (types.hasWeapon[type] != 1) continue;
                if (cooldown[i] > 0) cooldown[i] -= 1;
                int victim = target[i];
                if (victim == NO_ENTITY) continue;
                // Positions stay below 2^22: dx and dy fit an int.
                int dx = x[victim] - x[i];
                int dy = y[victim] - y[i];
                // The squared distance passes 2^31: long products.
                if ((long)dx * dx + (long)dy * dy > ReachSq(state, types.range[type], victim))
                {
                    engagement[i] = (byte)ENGAGE_CHASE;
                    continue;
                }
                engagement[i] = (byte)ENGAGE_HOLD;
                // AngleOf gives 0..1023: no wrap in the ushort store.
                if (dx != 0 || dy != 0) facing[i] = (ushort)AngleOf(dx, dy);
                if (cooldown[i] == 0 && hp[victim] > 0)
                {
                    // hp > 0 and damage <= 1e9: the difference stays above -1e9.
                    hp[victim] -= ShotDamage(state, type, typeIndex[victim]);
                    cooldown[i] = types.cooldownTicks[type];
                }
            }
        }

        /// damage times armorTable[damageType][armorClass] percent, truncated, at least 1.
        private static int ShotDamage(WorldState state, int shooterType, int victimType)
        {
            UnitTypeTable types = state.types;
            int percent = state.armorPercent[types.damageType[shooterType] * state.armorClasses + types.armorClass[victimType]];
            // damage <= 1e6 and percent <= 1e5: the product passes 2^31, so long; the quotient (<= 1e9) fits an int.
            return (int)Js.Max(1L, DivTrunc((long)types.damage[shooterType] * percent, 100));
        }
    }
}
