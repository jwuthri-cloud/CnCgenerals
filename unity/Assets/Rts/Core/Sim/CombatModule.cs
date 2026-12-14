// Port of src/sim/combat.ts (docs/unity/port-conventions.md).
// Combat (tick step 7): reload, face and fire at targets in range; mark targets to chase.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.UpgradesModule;
using static Rts.Sim.IntmathModule;
using static Rts.Sim.PowerModule;
using static Rts.Sim.TargetingModule;

namespace Rts.Sim
{
    public static class CombatModule
    {
        /// Hits are instant and lower indices fire first. Every unit alive at the start of the tick
        /// fires, even if it was hit this tick; a shooter skips a target whose hit points already
        /// reached 0 this tick, since that target is removed in the death step. Range to a structure
        /// is measured to its edge. A structure under construction does not fire, nor does a powered structure without power (section 3.1). A target nearer than
        /// the weapon's minimum range is held but not fired at. A splash weapon hits, besides its target,
        /// every entity of another player within the splash radius of the target (to its edge) whose
        /// armour class its target flag allows, by ascending index (milestone-1 section 3.2). A jet fires
        /// only while its clip holds a shot, and each shot takes one (section 3.5); a docked jet is inside
        /// its building, so no splash reaches it. A unit on an attack-ground order fires at its goal point
        /// instead (GroundShot).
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
                if (alive[i] != 1 || constructionLeft[i] > 0 || IsPoweredDown(state, i)) continue;
                int type = typeIndex[i];
                if (types.hasWeapon[type] != 1) continue;
                if (cooldown[i] > 0) cooldown[i] -= 1;
                if (state.order[i] == ORDER_GROUND)
                {
                    GroundShot(state, i);
                    continue;
                }
                int victim = target[i];
                if (victim == NO_ENTITY) continue;
                // Positions stay below 2^22: dx and dy fit an int.
                int dx = x[victim] - x[i];
                int dy = y[victim] - y[i];
                // The squared distance passes 2^31: long products.
                long d = (long)dx * dx + (long)dy * dy;
                if (d > ReachSq(state, RangeOf(state, i), victim))
                {
                    engagement[i] = (byte)ENGAGE_CHASE;
                    continue;
                }
                engagement[i] = (byte)ENGAGE_HOLD;
                // AngleOf gives 0..1023: no wrap in the ushort store.
                if (dx != 0 || dy != 0) facing[i] = (ushort)AngleOf(dx, dy);
                if (cooldown[i] != 0 || hp[victim] <= 0 || TooClose(state, type, victim, d) || PowersModule.IsJammed(state, i)) continue;
                if (types.isJet[type] == 1)
                {
                    if (state.ammo[i] == 0) continue;
                    state.ammo[i] -= 1;
                }
                Hit(state, i, victim);
                cooldown[i] = types.cooldownTicks[type];
                state.lastCombatTick[i] = state.tick;
                if (types.splash[type] > 0) Splash(state, i, victim);
            }
        }

        /// Attack ground: out of weapon range of the goal point the unit keeps moving (no engagement); in
        /// range it stands, faces the point and fires when reloaded and not inside its minimum range. The shot
        /// hits no entity directly; a splash weapon hits every live entity but the shooter, of any owner, within
        /// the splash radius of the point (to its edge) whose armour class its target flag allows, by ascending index.
        private static void GroundShot(WorldState state, int i)
        {
            UnitTypeTable types = state.types;
            int type = state.typeIndex[i];
            // Positions stay below 2^22: differences fit an int; their squares pass 2^31: long products.
            int dx = state.goalX[i] - state.x[i];
            int dy = state.goalY[i] - state.y[i];
            long d = (long)dx * dx + (long)dy * dy;
            int range = RangeOf(state, i);
            if (d > (long)range * range) return;
            state.engagement[i] = (byte)ENGAGE_HOLD;
            if (dx != 0 || dy != 0) state.facing[i] = (ushort)AngleOf(dx, dy);
            int minRange = types.minRange[type];
            if (state.cooldown[i] != 0 || (minRange > 0 && d < (long)minRange * minRange) || PowersModule.IsJammed(state, i)) return;
            state.cooldown[i] = types.cooldownTicks[type];
            state.lastCombatTick[i] = state.tick;
            int radius = types.splash[type];
            if (radius == 0) return;
            int mask = types.targets[type];
            for (int j = 0; j < state.highWater; j++)
            {
                if (j == i || state.alive[j] != 1 || state.hp[j] <= 0) continue;
                if (((mask >> types.armorClass[state.typeIndex[j]]) & 1) == 0) continue;
                int ex = state.x[j] - state.goalX[i];
                int ey = state.y[j] - state.goalY[i];
                if ((long)ex * ex + (long)ey * ey <= ReachSq(state, radius, j)) Hit(state, i, j);
            }
        }

        /// The target is nearer than the minimum range (measured to its edge).
        public static bool TooClose(WorldState state, int shooterType, int victim, long distSq)
        {
            int minRange = state.types.minRange[shooterType];
            return minRange > 0 && distSq < ReachSq(state, minRange, victim);
        }

        private static void Splash(WorldState state, int shooter, int centre)
        {
            SplashAround(state, shooter, state.x[centre], state.y[centre], centre);
        }

        /// A bomb of a bomb run (section 3.5): the bomber's splash around the point (x, y), with no centre target.
        public static void BlastAt(WorldState state, int shooter, int x, int y)
        {
            SplashAround(state, shooter, x, y, NO_ENTITY);
        }

        /// Hits every live entity of another player but `skip` within the shooter's splash of (cx, cy), by ascending index.
        private static void SplashAround(WorldState state, int shooter, int cx, int cy, int skip)
        {
            UnitTypeTable types = state.types;
            int radius = types.splash[state.typeIndex[shooter]];
            int mask = types.targets[state.typeIndex[shooter]];
            for (int j = 0; j < state.highWater; j++)
            {
                if (j == skip || state.alive[j] != 1 || state.hp[j] <= 0 || state.owner[j] == state.owner[shooter] || state.airState[j] == AIR_DOCKED) continue;
                if (((mask >> types.armorClass[state.typeIndex[j]]) & 1) == 0) continue;
                int dx = state.x[j] - cx;
                int dy = state.y[j] - cy;
                if ((long)dx * dx + (long)dy * dy <= ReachSq(state, radius, j)) Hit(state, shooter, j);
            }
        }

        /// One hit: the victim loses the shot's damage; the hit that brings it to 0 names its killer.
        private static void Hit(WorldState state, int shooter, int victim)
        {
            // hp > 0 and damage <= 1e9: the difference stays above -1e9.
            int damage = ShotDamage(state, shooter, state.typeIndex[victim]);
            state.hp[victim] -= damage;
            state.lastCombatTick[victim] = state.tick;
            if (state.hp[victim] <= 0) state.killer[victim] = shooter;
            else VeterancyModule.Harden(state, victim, damage);
        }

        /// damage times armorTable[damageType][armorClass] percent, truncated, at least 1.
        private static int ShotDamage(WorldState state, int shooter, int victimType)
        {
            UnitTypeTable types = state.types;
            int percent = state.armorPercent[types.damageType[state.typeIndex[shooter]] * state.armorClasses + types.armorClass[victimType]];
            // damage <= 1e6 and percent <= 1e5: the product passes 2^31, so long; the quotient (<= 1e9) fits an int.
            return (int)Js.Max(1L, DivTrunc((long)DamageAgainstOf(state, shooter, victimType) * percent, 100));
        }
    }
}
