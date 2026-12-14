// Port of src/sim/targeting.ts (docs/unity/port-conventions.md).
// Target acquisition (tick step 6).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.UpgradesModule;
using static Rts.Sim.IntmathModule;
using static Rts.Sim.SpatialModule;
using static Rts.Sim.PowerModule;
using static Rts.Sim.VisionModule;
using static Rts.Sim.WorldModule;
using static Rts.Sim.CombatModule;
using static Rts.Sim.OrdersModule;

namespace Rts.Sim
{
    public static class TargetingModule
    {
        /// Squared reach of `distance` (sight or weapon range) toward entity `target`. For a structure
        /// the reach is measured to its edge: the distance between centres may be larger by its radius.
        public static long ReachSq(WorldState state, int distance, int target)
        {
            // distance <= MAX_MAP_SIDE << 10 and edgeRadius <= MAX_FOOTPRINT * 512: reach fits an int.
            int reach = distance + state.types.edgeRadius[state.typeIndex[target]];
            // reach * reach passes 2^31: long product.
            return (long)reach * reach;
        }

        /// Armed entities not on a move order drop a target that left their sight, forget an ignored
        /// target that left their sight, and search on their staggered tick when they have no
        /// target. Dead targets were already cleared in the death step. A structure under
        /// construction does nothing. An indirect weapon (milestone-1 section 3.2) reaches instead as far
        /// as its range, at what its owner sees now; it drops a target its owner no longer sees, and
        /// a target inside its minimum range. A powered structure without power (section 3.1) drops its target.
        /// Aircraft (section 3.5): a docked or returning jet, and a bomber (it bombs only on a run), hold no
        /// target; a docked jet is inside its building and cannot be a target.
        /// Orders: an attack order keeps its own target (OrdersModule.UpdateAttack); an attack-ground order has
        /// none; hold position reaches only as far as its weapon range; a guard takes and keeps only enemies
        /// within GUARD_RADIUS of its point.
        public static void AcquireTargets(WorldState state)
        {
            byte[] alive = state.alive;
            ushort[] typeIndex = state.typeIndex;
            byte[] order = state.order;
            int[] target = state.target;
            int[] ignoredTarget = state.ignoredTarget;
            int[] constructionLeft = state.constructionLeft;
            int[] x = state.x;
            int[] y = state.y;
            UnitTypeTable types = state.types;
            int tick = state.tick;
            for (int i = 0; i < state.highWater; i++)
            {
                if (alive[i] != 1 || order[i] == ORDER_MOVE || order[i] == ORDER_GROUND || constructionLeft[i] > 0) continue;
                if (order[i] == ORDER_ATTACK)
                {
                    UpdateAttack(state, i);
                    continue;
                }
                int type = typeIndex[i];
                if (types.hasWeapon[type] != 1) continue;
                if (IsPoweredDown(state, i) || !MayAcquire(state, i, type))
                {
                    SetTarget(state, i, NO_ENTITY);
                    continue;
                }
                int sight = AcquireReach(state, i);
                int ignored = ignoredTarget[i];
                if (ignored != NO_ENTITY && DistSq(x[i], y[i], x[ignored], y[ignored]) > ReachSq(state, sight, ignored))
                {
                    ignoredTarget[i] = NO_ENTITY;
                }
                int current = target[i];
                if (current != NO_ENTITY)
                {
                    if (CanKeep(state, i, type, current, sight)) continue;
                    SetTarget(state, i, NO_ENTITY);
                }
                // Both sides of % are >= 0, so C# % equals JS %.
                if ((i + tick) % ACQUIRE_INTERVAL == 0) SetTarget(state, i, NearestEnemy(state, i));
            }
        }

        /// A jet holds a target only while flying, and a bomber never: its bombs fall on a run.
        private static bool MayAcquire(WorldState state, int i, int type)
        {
            int air = state.airState[i];
            return air != AIR_DOCKED && air != AIR_RETURNING && state.types.runSpacing[type] == 0;
        }

        /// How far entity i looks for targets: its weapon range when indirect or holding position, else its sight (both with upgrades).
        private static int AcquireReach(WorldState state, int i)
        {
            return state.types.indirect[state.typeIndex[i]] == 1 || state.order[i] == ORDER_HOLD ? RangeOf(state, i) : SightOf(state, i);
        }

        /// Entity j is outside the guard radius of unit i's guard order (false without one).
        private static bool OutsideGuard(WorldState state, int i, int j)
        {
            return state.order[i] == ORDER_GUARD && DistSq(state.goalX[i], state.goalY[i], state.x[j], state.y[j]) > (long)GUARD_RADIUS * GUARD_RADIUS;
        }

        /// A target stays while within reach, outside the minimum range, within a guard's radius and, for an indirect weapon, seen by the owner now.
        private static bool CanKeep(WorldState state, int i, int type, int j, int reach)
        {
            if (state.airState[j] == AIR_DOCKED) return false;
            long d = DistSq(state.x[i], state.y[i], state.x[j], state.y[j]);
            if (d > ReachSq(state, reach, j) || TooClose(state, type, j, d) || OutsideGuard(state, i, j) || PowersModule.SmokeHides(state, i, j)) return false;
            return state.types.indirect[type] != 1 || SeesUnitNow(state, state.owner[i], j);
        }

        /// The nearest live enemy of `i` (centre distance) within sight (an indirect weapon: within range,
        /// seen by its owner now, and not inside its minimum range), measured to the edge of a
        /// structure, whose armor class the weapon's target mask allows; ties go to the lower index.
        /// The target the unit gave up chasing is skipped
        /// unless it is inside weapon range. Scans only the layers of other teams in the acquisition
        /// grid, far enough to see the edge of the largest structure.
        private static int NearestEnemy(WorldState state, int i)
        {
            SpatialGrid grid = state.acquisitionGrid;
            byte[] owner = state.owner;
            int[] x = state.x;
            int[] y = state.y;
            UnitTypeTable types = state.types;
            ushort[] typeIndex = state.typeIndex;
            int[] bucketStart = grid.bucketStart;
            int[] entities = grid.entities;
            int columns = grid.columns;
            int cells = grid.cells;
            int layers = grid.layers;
            byte[] layerOf = grid.layerOf;
            int type = typeIndex[i];
            int sight = AcquireReach(state, i);
            int range = RangeOf(state, i);
            int targets = types.targets[type];
            bool indirect = types.indirect[type] == 1;
            int ignored = state.ignoredTarget[i];
            int ownLayer = layerOf[owner[i]];
            int px = x[i];
            int py = y[i];
            int best = NO_ENTITY;
            // Squared distances pass 2^31: long.
            long bestDistSq = 0L;
            int searchReach = sight + types.maxEdgeRadius;
            int col0 = FirstColumn(grid, px, searchReach);
            int col1 = LastColumn(grid, px, searchReach);
            int row0 = FirstRow(grid, py, searchReach);
            int row1 = LastRow(grid, py, searchReach);
            for (int layer = 0; layer < layers; layer++)
            {
                if (layer == ownLayer) continue;
                for (int row = row0; row <= row1; row++)
                {
                    for (int col = col0; col <= col1; col++)
                    {
                        int bucket = layer * cells + row * columns + col;
                        for (int k = bucketStart[bucket]; k < bucketStart[bucket + 1]; k++)
                        {
                            int j = entities[k];
                            long d = DistSq(px, py, x[j], y[j]);
                            if (best != NO_ENTITY && (d > bestDistSq || (d == bestDistSq && j > best))) continue;
                            if (d > ReachSq(state, sight, j)) continue;
                            if (((targets >> types.armorClass[typeIndex[j]]) & 1) == 0 || state.airState[j] == AIR_DOCKED) continue;
                            if (j == ignored && d > ReachSq(state, range, j)) continue;
                            if (TooClose(state, type, j, d)) continue;
                            if (indirect && !SeesUnitNow(state, owner[i], j)) continue;
                            if (OutsideGuard(state, i, j) || PowersModule.SmokeHides(state, i, j)) continue;
                            best = j;
                            bestDistSq = d;
                        }
                    }
                }
            }
            return best;
        }
    }
}
