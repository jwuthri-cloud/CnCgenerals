// Port of src/sim/structures.ts (docs/unity/port-conventions.md).
// Structures (match contract, sections 3, 4.2 and 4.4): placement, setup spawns, construction
// progress, and the free tiles around a footprint.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.GroundModule;
using static Rts.Sim.IntmathModule;
using static Rts.Sim.SymmetryModule;
using static Rts.Sim.ValidateModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class StructuresModule
    {
        private const int INT32_MIN = -2147483648; // same as int.MinValue

        /// Hit points of a structure when its construction starts.
        public static int ConstructionStartHp(int maxHp)
        {
            // JS: Math.trunc(maxHp / 10); C# int division cuts toward zero.
            return Max(1, maxHp / 10);
        }

        /// Section 4.4: the footprint of `typeIndex` at (tileX, tileY) is free and its centre is within
        /// BUILD_RANGE of the centre of a complete structure of `player`.
        public static bool CanPlaceStructure(WorldState world, int player, int typeIndex, int tileX, int tileY)
        {
            WorldState state = ToState(world);
            RequireInt(player, 0, state.playerCount - 1, "canPlaceStructure player");
            RequireStructureType(state, typeIndex, "canPlaceStructure");
            // Always passes for an int; kept for fidelity (conventions, section 7).
            RequireInt(tileX, INT32_MIN, ConstantsModule.INT32_MAX, "canPlaceStructure tileX");
            RequireInt(tileY, INT32_MIN, ConstantsModule.INT32_MAX, "canPlaceStructure tileY");
            return IsPlaceable(state, player, typeIndex, tileX, tileY);
        }

        /// canPlaceStructure without the input checks. An onSeep structure needs an oil seep under its footprint (section 3.10).
        public static bool IsPlaceable(WorldState state, int player, int typeIndex, int tileX, int tileY)
        {
            if (state.types.onSeep[typeIndex] == 1 && !CoversSeep(state, typeIndex, tileX, tileY)) return false;
            // The && order matters: IsInBuildRange shifts tileX, which is safe only after
            // IsFootprintFree has proved the footprint inside the map.
            return IsFootprintFree(state, typeIndex, tileX, tileY) && IsInBuildRange(state, player, typeIndex, tileX, tileY);
        }

        /// Creates a complete structure at no cost, for match setup. Throws when the type is not a
        /// structure or the footprint is not free. Flow fields and orders follow the new blocked tiles at once.
        public static int SpawnStructure(WorldState world, int typeIndex, int owner, int tileX, int tileY)
        {
            WorldState state = ToState(world);
            RequireStructureType(state, typeIndex, "spawnStructure");
            RequireInt(owner, 0, state.playerCount - 1, "spawnStructure owner");
            // Always passes for an int; kept for fidelity (conventions, section 7).
            RequireInt(tileX, INT32_MIN, ConstantsModule.INT32_MAX, "spawnStructure tileX");
            RequireInt(tileY, INT32_MIN, ConstantsModule.INT32_MAX, "spawnStructure tileY");
            if (!IsFootprintFree(state, typeIndex, tileX, tileY))
            {
                throw new SimException("spawnStructure: the footprint of type " + typeIndex + " at tile (" + tileX + ", " + tileY + ") is not free");
            }
            RequireFreeIndex(state, "spawnStructure");
            int index = PlaceStructure(state, typeIndex, owner, tileX, tileY, 0);
            ApplyGroundChange(state);
            return index;
        }

        /// Creates a structure whose footprint has been checked, with `constructionTicks` left (0 =
        /// complete), and blocks its tiles. The caller applies the ground change.
        public static int PlaceStructure(WorldState state, int typeIndex, int owner, int tileX, int tileY, int constructionTicks)
        {
            // The caller has checked the footprint: tileX and tileY are in [0, 4095], so the centre is < 2^23.
            int half = (state.types.footprint[typeIndex] << FP_SHIFT) >> 1;
            int index = AddEntity(state, typeIndex, owner, (tileX << FP_SHIFT) + half, (tileY << FP_SHIFT) + half);
            if (constructionTicks > 0)
            {
                state.constructionLeft[index] = constructionTicks;
                state.hp[index] = ConstructionStartHp(state.types.maxHp[typeIndex]);
            }
            // A superweapon starts its first charge when placed; it counts down once complete (SuperweaponsModule).
            SuperweaponDef superweapon = state.types.superweapon[typeIndex];
            if (superweapon != null) state.swCharge[index] = superweapon.firstTicks;
            if (state.types.survival[typeIndex] == 1)
            {
                state.ownedStructure[owner] = (byte)1;
                state.liveStructures[owner] += 1;
            }
            SetFootprintBlocked(state, index, true);
            return index;
        }

        /// One construction tick of structure `i`: constructionLeft falls by 1 and the hit points grow
        /// so that, after t of `ticks` construction ticks, the total gain is
        /// floor((maxHp - startHp) * t / ticks). Damage taken stays.
        public static void AdvanceConstruction(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            int ticks = state.types.buildTicks[type];
            int maxHp = state.types.maxHp[type];
            int growth = maxHp - ConstructionStartHp(maxHp);
            int done = ticks - state.constructionLeft[i];
            state.constructionLeft[i] -= 1;
            // long: growth * (done + 1) reaches ~2.1e14 (growth < 2^31, ticks <= 100000).
            // JS: Math.floor; FloorDiv equals plain '/' here (both numerators >= 0), and stays exact otherwise.
            long gain = FloorDiv((long)growth * (done + 1), (long)ticks) - FloorDiv((long)growth * done, (long)ticks);
            // gain is in [0, growth]: the cast is exact.
            state.hp[i] += (int)gain;
            // An income building counts its minutes from completion (IncomeModule).
            if (state.constructionLeft[i] == 0 && state.types.incomeCredits[type] > 0) state.stillSince[i] = state.tick;
        }

        /// The structure is alive and complete.
        public static bool IsCompleteStructure(WorldState state, int i)
        {
            return state.alive[i] == 1 && state.types.isStructure[state.typeIndex[i]] == 1 && state.constructionLeft[i] == 0;
        }

        /// Of the tiles at Chebyshev distance `ring` from the footprint of structure `s` that are not
        /// blocked, the one whose centre is nearest to the fixed-point point (refX, refY); ties go to
        /// the lower tile index when the structure's centre is on the near half of the map and to the
        /// higher one on the far half (isFarPoint). NO_TILE when there is none.
        public static int NearestRingTile(WorldState state, int s, int ring, int refX, int refY)
        {
            int width = state.ground.width;
            int height = state.ground.height;
            byte[] passable = state.ground.passable;
            int side = FootprintOf(state, s);
            int left = FootprintTileX(state, s) - ring;
            int top = FootprintTileY(state, s) - ring;
            int right = left + side - 1 + 2 * ring;
            int bottom = top + side - 1 + 2 * ring;
            int best = NO_TILE;
            long bestDistSq = 0L; // long: a distSq result (up to ~2^45)
            bool farHalf = IsFarPoint(state.x[s], state.y[s], width, height);
            for (int ty = Max(0, top); ty <= Min(height - 1, bottom); ty++)
            {
                bool fullRow = ty == top || ty == bottom;
                int step = fullRow ? 1 : right - left;
                for (int tx = left; tx <= right; tx += step)
                {
                    if (tx < 0 || tx >= width) continue;
                    int tile = ty * width + tx;
                    if (passable[tile] != 1) continue;
                    long d = DistSq((tx << FP_SHIFT) + (1 << (FP_SHIFT - 1)), (ty << FP_SHIFT) + (1 << (FP_SHIFT - 1)), refX, refY);
                    if (best == NO_TILE || d < bestDistSq || (d == bestDistSq && (farHalf ? tile > best : tile < best)))
                    {
                        best = tile;
                        bestDistSq = d;
                    }
                }
            }
            return best;
        }

        private static void RequireStructureType(WorldState state, int typeIndex, string label)
        {
            RequireInt(typeIndex, 0, state.config.unitTypes.Length - 1, label + " typeIndex");
            if (state.types.isStructure[typeIndex] != 1)
            {
                throw new SimException(label + ": type " + typeIndex + " (" + state.config.unitTypes[typeIndex].id + ") is not a structure");
            }
        }

        /// The footprint is inside the map, has no blocked tile, no resource node, no capture point and
        /// no live unit whose centre is on it.
        private static bool CoversSeep(WorldState state, int typeIndex, int tileX, int tileY)
        {
            int width = state.map.width;
            int height = state.map.height;
            int side = state.types.footprint[typeIndex];
            // long: tileX may be any int (canPlaceStructure), and tileX + side must not overflow.
            long top = Js.Max(0L, (long)tileY);
            long bottom = Js.Min((long)height, (long)tileY + side);
            long left = Js.Max(0L, (long)tileX);
            long right = Js.Min((long)width, (long)tileX + side);
            for (long ty = top; ty < bottom; ty++)
            {
                for (long tx = left; tx < right; tx++)
                {
                    if (state.seepAtTile[ty * width + tx] == 1) return true;
                }
            }
            return false;
        }

        private static bool IsFootprintFree(WorldState state, int typeIndex, int tileX, int tileY)
        {
            int width = state.ground.width;
            int height = state.ground.height;
            byte[] passable = state.ground.passable;
            int side = state.types.footprint[typeIndex];
            // long: tileX can be any int32 here (CanPlaceStructure, SpawnStructure); JS adds exactly.
            if (tileX < 0 || tileY < 0 || (long)tileX + side > width || (long)tileY + side > height) return false;
            for (int ty = tileY; ty < tileY + side; ty++)
            {
                for (int tx = tileX; tx < tileX + side; tx++)
                {
                    int tile = ty * width + tx;
                    if (passable[tile] != 1 || state.nodeAtTile[tile] != NO_NODE) return false;
                    if (state.seepAtTile[tile] == 1 && state.types.onSeep[typeIndex] != 1) return false;
                }
            }
            for (int k = 0; k < state.pointCount; k++)
            {
                int px = state.pointTileX[k];
                int py = state.pointTileY[k];
                if (px >= tileX && px < tileX + side && py >= tileY && py < tileY + side) return false;
            }
            return !HasUnitCentreIn(state, tileX, tileY, side);
        }

        private static bool HasUnitCentreIn(WorldState state, int tileX, int tileY, int side)
        {
            byte[] alive = state.alive;
            ushort[] typeIndex = state.typeIndex;
            int[] x = state.x;
            int[] y = state.y;
            UnitTypeTable types = state.types;
            int width = state.ground.width;
            int height = state.ground.height;
            for (int i = 0; i < state.highWater; i++)
            {
                if (alive[i] != 1 || types.isStructure[typeIndex[i]] == 1) continue;
                int tx = AxisTile(x[i], width, y[i], height);
                int ty = AxisTile(y[i], height, x[i], width);
                if (tx >= tileX && tx < tileX + side && ty >= tileY && ty < tileY + side) return true;
            }
            return false;
        }

        private static bool IsInBuildRange(WorldState state, int player, int typeIndex, int tileX, int tileY)
        {
            int half = (state.types.footprint[typeIndex] << FP_SHIFT) >> 1;
            int centreX = (tileX << FP_SHIFT) + half;
            int centreY = (tileY << FP_SHIFT) + half;
            long rangeSq = (long)BUILD_RANGE * BUILD_RANGE;
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.owner[i] != player || !IsCompleteStructure(state, i)) continue;
                if (DistSq(centreX, centreY, state.x[i], state.y[i]) <= rangeSq) return true;
            }
            return false;
        }
    }
}
