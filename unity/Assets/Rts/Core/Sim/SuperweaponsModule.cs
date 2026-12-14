// Port of src/sim/superweapons.ts (docs/unity/port-conventions.md).
// Superweapons (milestone-1 section 3.6): the fire command, the charge and the shots. Tick step 8,
// after combat and before movement: the charge counts down while the structure is complete and its
// owner's power is on, then each use under way fires the shots that are due.
using System;
using System.Collections.Generic;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.IntmathModule;
using static Rts.Sim.ProductionModule;
using static Rts.Sim.StructuresModule;
using static Rts.Sim.SymmetryModule;
using static Rts.Sim.TargetingModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class SuperweaponsModule
    {
        /// The superweapon of entity i's type, or null.
        public static SuperweaponDef SuperweaponOf(WorldState state, int i)
        {
            return state.types.superweapon[state.typeIndex[i]];
        }

        /// The player owns a live superweapon, complete or not (at most one per player).
        public static bool OwnsSuperweapon(WorldState state, int player)
        {
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] == 1 && state.owner[i] == player && SuperweaponOf(state, i) != null) return true;
            }
            return false;
        }

        /// The first failed check of a fire command, or null: the player is not defeated; the structure is
        /// its own complete superweapon; it is charged; a reinforce targets an own complete anchor structure.
        public static string FireCheck(WorldState state, int player, int structure, int x, int y)
        {
            if (state.defeated[player] == 1) return "defeated";
            SuperweaponDef sw = state.alive[structure] == 1 ? SuperweaponOf(state, structure) : null;
            if (sw == null || state.owner[structure] != player || !IsCompleteStructure(state, structure)) return "structure";
            if (state.swCharge[structure] > 0) return "charging";
            if (sw.aim == SW_AIM_REINFORCE && AnchorAt(state, player, sw, x, y) == NO_ANCHOR) return "target";
            return null;
        }

        /// The own complete structure of an anchor type whose footprint holds (x, y), lowest index first; NO_ANCHOR if none.
        private static int AnchorAt(WorldState state, int player, SuperweaponDef sw, int x, int y)
        {
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.owner[i] != player || !IsCompleteStructure(state, i) || !Js.Includes(sw.anchors, (int)state.typeIndex[i])) continue;
                int half = (state.types.footprint[state.typeIndex[i]] << FP_SHIFT) >> 1;
                if (x >= state.x[i] - half && x < state.x[i] + half && y >= state.y[i] - half && y < state.y[i] + half) return i;
            }
            return NO_ANCHOR;
        }

        /// Runs a fire command; a failed check drops it and counts it in `rejected`.
        public static void ExecuteFire(WorldState state, Command command)
        {
            int player = command.player;
            int structure = command.structure;
            int x = command.x;
            int y = command.y;
            if (FireCheck(state, player, structure, x, y) != null)
            {
                state.rejected[player] += 1;
                return;
            }
            SuperweaponDef sw = SuperweaponOf(state, structure);
            state.swCharge[structure] = sw.rechargeTicks;
            state.strikes.Add(new Strike
            {
                player = player,
                source = structure,
                typeIndex = state.typeIndex[structure],
                x = x,
                y = y,
                anchor = sw.aim == SW_AIM_REINFORCE ? AnchorAt(state, player, sw, x, y) : NO_ANCHOR,
                nextTick = state.tick + sw.warningTicks,
                shotsLeft = sw.aim == SW_AIM_REINFORCE ? 1 : sw.shots,
            });
        }

        /// Tick step 8. Charges count down by ascending index (complete structures whose owner's power is
        /// on, section 3.1). Then each use under way, in firing order, fires its shot when due; a finished
        /// use is dropped. The effect goes on if its superweapon dies; a reinforce needs its anchor alive.
        public static void AdvanceSuperweapons(WorldState state)
        {
            if (!state.types.anySuperweapon) return;
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.swCharge[i] > 0 && IsCompleteStructure(state, i) && state.switchedOff[state.owner[i]] == 0) state.swCharge[i] -= 1;
            }
            int kept = 0;
            for (int k = 0; k < state.strikes.Count; k++)
            {
                Strike strike = state.strikes[k];
                if (strike.nextTick == state.tick)
                {
                    FireShot(state, strike);
                    strike.shotsLeft -= 1;
                    strike.nextTick += state.types.superweapon[strike.typeIndex].intervalTicks;
                }
                if (strike.shotsLeft > 0) state.strikes[kept++] = strike;
            }
            state.strikes.RemoveRange(kept, state.strikes.Count - kept);
        }

        private static void FireShot(WorldState state, Strike strike)
        {
            SuperweaponDef sw = state.types.superweapon[strike.typeIndex];
            if (sw.aim == SW_AIM_REINFORCE)
            {
                Reinforce(state, strike.player, strike.anchor, sw);
                return;
            }
            // The superweapon is named as the killer while it stands (section 3.4 gives a structure no XP).
            int source = strike.source;
            bool standing = state.alive[source] == 1 && state.typeIndex[source] == strike.typeIndex && state.owner[source] == strike.player;
            int killer = standing ? source : NO_ENTITY;
            if (sw.aim == SW_AIM_UNIT)
            {
                int victim = SeededUnit(state, strike.player, strike.x, strike.y, sw);
                if (victim != NO_ENTITY) Hit(state, killer, victim, sw);
                return;
            }
            int x = strike.x;
            int y = strike.y;
            if (sw.spread > 0)
            {
                uint side = (uint)(2 * sw.spread + 1);
                long dx = 0;
                long dy = 0;
                do
                {
                    dx = (long)(RandomModule.NextRandom(ref state.random) % side) - sw.spread;
                    dy = (long)(RandomModule.NextRandom(ref state.random) % side) - sw.spread;
                } while (dx * dx + dy * dy > (long)sw.spread * sw.spread);
                // The half turn of the map turns the offset too, so a match and its swapped-starts twin stay symmetric (section 5).
                if (IsFarPoint(strike.x, strike.y, state.map.width, state.map.height))
                {
                    dx = -dx;
                    dy = -dy;
                }
                x = (int)Js.Min((long)(state.map.width << FP_SHIFT) - 1, Js.Max(0L, x + dx));
                y = (int)Js.Min((long)(state.map.height << FP_SHIFT) - 1, Js.Max(0L, y + dy));
            }
            Blast(state, strike.player, killer, x, y, sw);
        }

        /// SW_AIM_POINT: every live enemy entity of an allowed armour class within the radius (to a structure's edge), by ascending index.
        private static void Blast(WorldState state, int player, int killer, int x, int y, SuperweaponDef sw)
        {
            for (int j = 0; j < state.highWater; j++)
            {
                if (!IsTarget(state, player, j, sw)) continue;
                long dx = state.x[j] - x;
                long dy = state.y[j] - y;
                if (dx * dx + dy * dy <= ReachSq(state, sw.radius, j)) Hit(state, killer, j, sw);
            }
        }

        /// SW_AIM_UNIT: a seeded live enemy unit (not a structure) within the spread of (x, y), centre distance; NO_ENTITY when there is none.
        private static int SeededUnit(WorldState state, int player, int x, int y, SuperweaponDef sw)
        {
            List<int> candidates = new List<int>();
            long spreadSq = (long)sw.spread * sw.spread;
            for (int j = 0; j < state.highWater; j++)
            {
                if (!IsTarget(state, player, j, sw) || state.types.isStructure[state.typeIndex[j]] == 1) continue;
                long dx = state.x[j] - x;
                long dy = state.y[j] - y;
                if (dx * dx + dy * dy <= spreadSq) candidates.Add(j);
            }
            return candidates.Count == 0 ? NO_ENTITY : candidates[(int)(RandomModule.NextRandom(ref state.random) % (uint)candidates.Count)];
        }

        private static bool IsTarget(WorldState state, int player, int j, SuperweaponDef sw)
        {
            if (state.alive[j] != 1 || state.hp[j] <= 0) return false;
            int[] teams = state.config.playerTeams;
            if (teams[state.owner[j]] == teams[player]) return false;
            return ((sw.targets >> state.types.armorClass[state.typeIndex[j]]) & 1) == 1;
        }

        /// One hit: damage times the armour percent, truncated, at least 1; the hit that brings the victim to 0 names its killer.
        private static void Hit(WorldState state, int killer, int victim, SuperweaponDef sw)
        {
            int percent = state.armorPercent[sw.damageType * state.armorClasses + state.types.armorClass[state.typeIndex[victim]]];
            // damage <= 1e6 and percent <= 1e5: long; the quotient fits an int.
            state.hp[victim] -= (int)Js.Max(1L, DivTrunc((long)sw.damage * percent, 100));
            state.lastCombatTick[victim] = state.tick;
            if (state.hp[victim] <= 0) state.killer[victim] = killer;
        }

        /// SW_AIM_REINFORCE: the units appear one by one on the exit tile of the anchor (the production rule),
        /// while the anchor stands, the player is under its unit cap and the world has room. Each arrives
        /// with XP equal to its cost: Seasoned (section 3.4), at the full max HP of that level.
        private static void Reinforce(WorldState state, int player, int anchor, SuperweaponDef sw)
        {
            if (anchor == NO_ANCHOR || state.alive[anchor] != 1 || state.owner[anchor] != player) return;
            int? cap = state.config.maxUnitsPerPlayer;
            int width = state.ground.width;
            int half = 1 << (FP_SHIFT - 1);
            foreach (int type in sw.units)
            {
                if (cap != null && UnitsAndQueuedEntries(state, player) >= cap.Value) return;
                if (!HasFreeIndex(state)) return;
                int tile = ExitTile(state, anchor);
                if (tile == NO_TILE) return;
                int i = AddEntity(state, type, player, ((tile % width) << FP_SHIFT) + half, ((tile / width) << FP_SHIFT) + half);
                VeterancyModule.GainXp(state, i, state.types.buildCost[type]); // level 1, at its full raised max HP
            }
        }

        // ---- Queries ----

        /// Ticks of charge left of superweapon entity i (0 = ready); 0 for an entity that is not a superweapon.
        public static int SuperweaponCharge(WorldState world, int i)
        {
            WorldState state = ToState(world);
            ValidateModule.RequireInt(i, 0, state.capacity - 1, "superweaponCharge entity");
            return state.alive[i] == 1 && SuperweaponOf(state, i) != null ? state.swCharge[i] : 0;
        }

        /// The uses under way, in firing order: public to every player (section 3.6).
        public static SuperweaponStrike[] SuperweaponStrikes(WorldState world)
        {
            WorldState state = ToState(world);
            SuperweaponStrike[] list = new SuperweaponStrike[state.strikes.Count];
            for (int k = 0; k < list.Length; k++)
            {
                Strike s = state.strikes[k];
                list[k] = new SuperweaponStrike { player = s.player, source = s.source, typeIndex = s.typeIndex, x = s.x, y = s.y, anchor = s.anchor, nextTick = s.nextTick, shotsLeft = s.shotsLeft };
            }
            return list;
        }

        /// Why a fire command with these arguments would be rejected if it ran now, or null.
        public static string FireRefusal(WorldState world, int player, int structure, int x, int y)
        {
            WorldState state = ToState(world);
            ValidateModule.RequireInt(player, 0, state.playerCount - 1, "fireRefusal player");
            ValidateModule.RequireInt(structure, 0, state.capacity - 1, "fireRefusal structure");
            ValidateModule.RequireInt(x, 0, (state.map.width << FP_SHIFT) - 1, "fireRefusal x");
            ValidateModule.RequireInt(y, 0, (state.map.height << FP_SHIFT) - 1, "fireRefusal y");
            return FireCheck(state, player, structure, x, y);
        }
    }
}
