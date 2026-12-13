// Port of src/sim/air.ts (docs/unity/port-conventions.md).
// Aircraft (milestone-1 section 3.5): jet pads, clips, the flight home, rearming and the bomb run.
// The air layer's movement is in MovementModule; this file keeps the jets' state.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.CombatModule;
using static Rts.Sim.IntmathModule;
using static Rts.Sim.StructuresModule;
using static Rts.Sim.SymmetryModule;
using static Rts.Sim.ValidateModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class AirModule
    {
        /// Pads of air building `s` that no live jet owns and no jet in its queue will take.
        public static int FreePadCount(WorldState state, int s)
        {
            UnitTypeTable types = state.types;
            int pads = types.pads[state.typeIndex[s]];
            if (pads == 0) return 0;
            int used = 0;
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] == 1 && state.home[i] == s) used += 1;
            }
            int typeCount = types.isJet.Length;
            for (int k = 0; k < state.queueLength[s]; k++)
            {
                int entry = state.queueType[s * QUEUE_LIMIT + k];
                if (entry < typeCount && types.isJet[entry] == 1) used += 1;
            }
            return pads - used;
        }

        /// Free pads of air building `structure` for a new jet (0 for any other entity).
        public static int FreePads(WorldState world, int structure)
        {
            WorldState state = ToState(world);
            RequireInt(structure, 0, state.capacity - 1, "freePads structure");
            return state.alive[structure] == 1 && state.types.isStructure[state.typeIndex[structure]] == 1 ? FreePadCount(state, structure) : 0;
        }

        /// The lowest pad of `s` that no live jet owns, or NO_PAD.
        private static int FirstFreePad(WorldState state, int s)
        {
            int pads = state.types.pads[state.typeIndex[s]];
            for (int k = 0; k < pads; k++)
            {
                bool taken = false;
                for (int i = 0; i < state.highWater && !taken; i++)
                {
                    if (state.alive[i] == 1 && state.home[i] == s && state.pad[i] == k) taken = true;
                }
                if (!taken) return k;
            }
            return NO_PAD;
        }

        /// The centre of pad k of air building `s`: the pads stand in a row across the middle of the
        /// footprint, from the west edge, or from the east edge on the far half of the map (half-turn symmetry).
        public static int PadX(WorldState state, int s, int k)
        {
            int radius = state.types.radius[state.typeIndex[s]];
            int pads = state.types.pads[state.typeIndex[s]];
            // (2k + 1) * radius <= 33 * 4096: an int; the quotient is at most 2 * radius.
            int offset = -radius + (int)DivTrunc((2 * k + 1) * radius, pads);
            return IsFarPoint(state.x[s], state.y[s], state.map.width, state.map.height) ? state.x[s] - offset : state.x[s] + offset;
        }

        public static int PadY(WorldState state, int s)
        {
            return state.y[s];
        }

        /// Gives jet `i` pad `k` of `s` and sets it down there, docked.
        public static void Dock(WorldState state, int i, int s, int k)
        {
            state.home[i] = s;
            state.pad[i] = k;
            state.x[i] = PadX(state, s, k);
            state.y[i] = PadY(state, s);
            state.airState[i] = (byte)AIR_DOCKED;
            state.state[i] = (byte)STATE_IDLE;
            state.rearmTimer[i] = 0;
            state.running[i] = 0;
            ClearOrder(state, i);
            SetTarget(state, i, NO_ENTITY);
        }

        /// Puts a new jet on the lowest free pad of `s`; false when no pad is free.
        public static bool DockNewJet(WorldState state, int i, int s)
        {
            int k = FirstFreePad(state, s);
            if (k == NO_PAD) return false;
            Dock(state, i, s, k);
            return true;
        }

        /// A pad for jet `i`, which has none: the nearest own complete air building with a free pad that
        /// trains its type (ties to the lower index), whose lowest free pad it then owns. False with none.
        private static bool FindHome(WorldState state, int i)
        {
            UnitTypeTable types = state.types;
            int best = NO_ENTITY;
            long bestDistSq = 0L;
            for (int s = 0; s < state.highWater; s++)
            {
                if (state.alive[s] != 1 || state.owner[s] != state.owner[i] || types.pads[state.typeIndex[s]] == 0 || !IsCompleteStructure(state, s)) continue;
                if (!Includes(types.produces[state.typeIndex[s]], state.typeIndex[i]) || FreePadCount(state, s) <= 0) continue;
                long d = DistSq(state.x[i], state.y[i], state.x[s], state.y[s]);
                if (best == NO_ENTITY || d < bestDistSq)
                {
                    best = s;
                    bestDistSq = d;
                }
            }
            if (best == NO_ENTITY) return false;
            state.home[i] = best;
            state.pad[i] = FirstFreePad(state, best);
            return true;
        }

        /// Sends jet `i` home: it drops its order and target and flies to its pad.
        private static void StartReturn(WorldState state, int i)
        {
            state.airState[i] = (byte)AIR_RETURNING;
            state.running[i] = 0;
            ClearOrder(state, i);
            SetTarget(state, i, NO_ENTITY);
            state.ignoredTarget[i] = NO_ENTITY;
            if (state.home[i] == NO_ENTITY) FindHome(state, i);
        }

        /// A move or attack-move reaches jet `i`: a docked jet takes off, and a returning jet with shots
        /// left turns back. False for a returning jet with an empty clip, which ignores the order.
        public static bool LaunchJet(WorldState state, int i)
        {
            int air = state.airState[i];
            if (air == AIR_NONE || air == AIR_FLYING) return true;
            if (air == AIR_RETURNING && state.ammo[i] == 0) return false;
            state.airState[i] = (byte)AIR_FLYING;
            state.rearmTimer[i] = 0;
            return true;
        }

        /// A bomb run (section 3.5): the bomber flies to (x, y) and drops one bomb there and one every
        /// runSpacing further on, along the line from where it is now through (x, y). When it already
        /// stands on (x, y), the line runs east, or west on the far half of the map.
        public static void StartRun(WorldState state, int i, int x, int y)
        {
            int spacing = state.types.runSpacing[state.typeIndex[i]];
            int dx = x - state.x[i];
            int dy = y - state.y[i];
            if (dx == 0 && dy == 0)
            {
                state.runStepX[i] = IsFarPoint(x, y, state.map.width, state.map.height) ? -spacing : spacing;
                state.runStepY[i] = 0;
            }
            else
            {
                // long: the sum of squares reaches about 2^45, dx * spacing about 2^34.
                int length = Isqrt((long)dx * dx + (long)dy * dy);
                state.runStepX[i] = (int)DivTrunc((long)dx * spacing, length);
                state.runStepY[i] = (int)DivTrunc((long)dy * spacing, length);
            }
            state.running[i] = 1;
        }

        /// Tick step 7b, after combat, by ascending index:
        /// - a docked jet gains one round every rearmTicks / clip ticks until its clip is full;
        /// - a bomber on a run that reaches its point drops a bomb there (a splash of its weapon) and
        ///   heads for the next point; the last bomb ends the run;
        /// - a flying jet goes home when its clip is empty, or when it has fired and has no target and no run;
        /// - a returning jet without a pad looks for one now and then.
        public static void AdvanceAir(WorldState state)
        {
            if (!state.types.anyAir) return;
            byte[] alive = state.alive;
            byte[] airState = state.airState;
            int[] ammo = state.ammo;
            UnitTypeTable types = state.types;
            for (int i = 0; i < state.highWater; i++)
            {
                if (alive[i] != 1 || airState[i] == AIR_NONE) continue;
                int type = state.typeIndex[i];
                int clip = types.clip[type];
                if (airState[i] == AIR_DOCKED)
                {
                    if (ammo[i] >= clip) continue;
                    state.rearmTimer[i] += 1;
                    // Both sides are positive: C# / truncates like Math.trunc.
                    if (state.rearmTimer[i] >= types.rearmTicks[type] / clip)
                    {
                        state.rearmTimer[i] = 0;
                        ammo[i] += 1;
                    }
                    continue;
                }
                if (airState[i] == AIR_RETURNING)
                {
                    // Both sides of % are >= 0, so C# % equals JS %.
                    if (state.home[i] == NO_ENTITY && (i + state.tick) % HOME_RETRY_INTERVAL == 0) FindHome(state, i);
                    continue;
                }
                if (state.running[i] == 1)
                {
                    if (ammo[i] > 0 && DistSq(state.x[i], state.y[i], state.goalX[i], state.goalY[i]) <= (long)AIR_REACH * AIR_REACH) DropBomb(state, i);
                    if (ammo[i] > 0) continue;
                }
                if (ammo[i] == 0 || (ammo[i] < clip && state.target[i] == NO_ENTITY && state.running[i] == 0)) StartReturn(state, i);
            }
        }

        /// One bomb at the bomber's goal; the goal moves on by one step, inside the map.
        private static void DropBomb(WorldState state, int i)
        {
            BlastAt(state, i, state.goalX[i], state.goalY[i]);
            state.ammo[i] -= 1;
            state.lastCombatTick[i] = state.tick;
            int maxX = (state.map.width << FP_SHIFT) - 1;
            int maxY = (state.map.height << FP_SHIFT) - 1;
            state.goalX[i] = Js.Min(maxX, Js.Max(1, state.goalX[i] + state.runStepX[i]));
            state.goalY[i] = Js.Min(maxY, Js.Max(1, state.goalY[i] + state.runStepY[i]));
        }

        /// The point a returning jet flies to: its pad, else (no pad) its nearest own drop-off structure
        /// (ties to the lower index; the Headquarters is one), else where it is. Docks it when it is
        /// within AIR_REACH of its pad. Writes the point to output[0], output[1]; returns false once docked.
        public static bool ReturnPoint(WorldState state, int i, int[] output)
        {
            int home = state.home[i];
            if (home != NO_ENTITY)
            {
                int px = PadX(state, home, state.pad[i]);
                int py = PadY(state, home);
                if (DistSq(state.x[i], state.y[i], px, py) <= (long)AIR_REACH * AIR_REACH)
                {
                    Dock(state, i, home, state.pad[i]);
                    return false;
                }
                output[0] = px;
                output[1] = py;
                return true;
            }
            UnitTypeTable types = state.types;
            int best = NO_ENTITY;
            long bestDistSq = 0L;
            for (int s = 0; s < state.highWater; s++)
            {
                if (state.alive[s] != 1 || state.owner[s] != state.owner[i] || types.isStructure[state.typeIndex[s]] != 1 || types.isDropOff[state.typeIndex[s]] != 1) continue;
                long d = DistSq(state.x[i], state.y[i], state.x[s], state.y[s]);
                if (best == NO_ENTITY || d < bestDistSq)
                {
                    best = s;
                    bestDistSq = d;
                }
            }
            output[0] = best == NO_ENTITY ? state.x[i] : state.x[best];
            output[1] = best == NO_ENTITY ? state.y[i] : state.y[best];
            return true;
        }

        /// Death step: the jets docked on an air building that dies die with it; a jet whose building
        /// is gone loses its pad (it finds another when it next flies home).
        public static void KillDockedJets(WorldState state)
        {
            if (!state.types.anyAir) return;
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] != 1 || state.airState[i] != AIR_DOCKED || state.hp[i] <= 0) continue;
                int s = state.home[i];
                if (s != NO_ENTITY && state.hp[s] <= 0)
                {
                    state.hp[i] = 0;
                    state.killer[i] = state.killer[s];
                }
            }
        }

        /// After the deaths: a live jet whose building died has no pad, and a docked one (none should be left) flies.
        public static void ClearLostHomes(WorldState state)
        {
            if (!state.types.anyAir) return;
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] != 1 || state.home[i] == NO_ENTITY || state.alive[state.home[i]] == 1) continue;
                state.home[i] = NO_ENTITY;
                state.pad[i] = NO_PAD;
                if (state.airState[i] == AIR_DOCKED) state.airState[i] = (byte)AIR_FLYING;
            }
        }
    }
}
