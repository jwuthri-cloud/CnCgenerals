// Port of src/sim/capture.ts (docs/unity/port-conventions.md).
// Capture points (milestone-1 section 3.7): neutral map objects that infantry captures. They
// cannot be attacked and do not count for survival. Tick step 14, after the repairs and before
// the defeat check, so it reads this tick's hit points, deaths and movement.
using System;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.ValidateModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    /// One capture point, as the HUD and the computer player read it.
    public sealed class PointStatus
    {
        public int kind;
        public int tileX;
        public int tileY;
        /// A player, or NEUTRAL (-1).
        public int owner;
        /// Capture ticks so far, and how many the capture needs; 0 and 0 while nobody captures it.
        public int progress;
        public int needed;
        /// The player whose unit captures it now, or NEUTRAL.
        public int captor;
    }

    public static class CaptureModule
    {
        /// Fixed-point centre of the tile at this coordinate.
        public static int PointCentre(int tile)
        {
            return (tile << FP_SHIFT) + (FP_ONE >> 1);
        }

        /// Infantry: a unit that is neither a structure nor a vehicle (harvesters and power units are vehicles).
        public static bool IsInfantry(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            return state.types.isStructure[type] == 0 && state.types.isVehicle[type] == 0;
        }

        /// For each point, in config order: a captor that died, got another order, moves, took damage or
        /// left the range loses its progress. A point without a captor takes the first unit (by index)
        /// ordered onto it that stands still within CAPTURE_RANGE and whose team does not own it; a unit
        /// ordered onto a point its team owns has nothing to do and drops the order. A captor gains one
        /// tick of progress unless an enemy infantry unit is within CAPTURE_PAUSE_RANGE; at 10 s (neutral
        /// point) or 20 s (enemy point) the point is its owner's, and the first capture of a point pays
        /// PUMP_FIRST_BONUS. Then, every PUMP_INCOME_TICKS, each Pump Station pays its owner.
        public static void AdvanceCapture(WorldState state)
        {
            if (state.pointCount == 0) return;
            for (int k = 0; k < state.pointCount; k++) AdvancePoint(state, k);
            if (state.tick % PUMP_INCOME_TICKS != 0) return;
            for (int k = 0; k < state.pointCount; k++)
            {
                int owner = state.pointOwner[k];
                if (owner == NEUTRAL || state.pointKind[k] != POINT_PUMP) continue;
                state.credits[owner] += PumpIncome(state, owner);
            }
        }

        /// What a Pump Station pays `player` each time: PUMP_INCOME plus the faction's contracts percent.
        public static int PumpIncome(WorldState state, int player)
        {
            return PUMP_INCOME + PUMP_INCOME * state.playerFaction[player].contractsPercent / 100;
        }

        private static void AdvancePoint(WorldState state, int k)
        {
            int x = PointCentre(state.pointTileX[k]);
            int y = PointCentre(state.pointTileY[k]);
            int captor = state.pointCaptor[k];
            if (captor != NO_ENTITY && !KeepsCapturing(state, k, captor, x, y))
            {
                captor = NO_ENTITY;
                state.pointCaptor[k] = NO_ENTITY;
                state.pointProgress[k] = 0;
            }
            if (captor == NO_ENTITY)
            {
                captor = FindCaptor(state, k, x, y);
                if (captor == NO_ENTITY) return;
                state.pointCaptor[k] = captor;
                state.pointProgress[k] = 0;
            }
            state.pointCaptorHp[k] = state.hp[captor];
            if (EnemyInfantryNear(state, state.owner[captor], x, y)) return;
            state.pointProgress[k] += 1;
            if (state.pointProgress[k] < NeededTicks(state, k)) return;
            state.pointOwner[k] = state.owner[captor];
            state.pointCaptor[k] = NO_ENTITY;
            state.pointProgress[k] = 0;
            state.capturePoint[captor] = NO_POINT;
            if (state.pointClaimed[k] == 0)
            {
                state.pointClaimed[k] = 1;
                state.credits[state.owner[captor]] += PUMP_FIRST_BONUS;
            }
        }

        private static bool KeepsCapturing(WorldState state, int k, int captor, int x, int y)
        {
            return state.alive[captor] == 1
                && state.capturePoint[captor] == k
                && state.state[captor] != STATE_MOVING
                && state.hp[captor] >= state.pointCaptorHp[k]
                && InRange(state, captor, x, y, CAPTURE_RANGE);
        }

        private static int FindCaptor(WorldState state, int k, int x, int y)
        {
            int[] teams = state.config.playerTeams;
            int owner = state.pointOwner[k];
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] != 1 || state.capturePoint[i] != k) continue;
                if (owner != NEUTRAL && teams[state.owner[i]] == teams[owner])
                {
                    state.capturePoint[i] = NO_POINT;
                    continue;
                }
                if (state.state[i] != STATE_MOVING && InRange(state, i, x, y, CAPTURE_RANGE)) return i;
            }
            return NO_ENTITY;
        }

        private static bool EnemyInfantryNear(WorldState state, int player, int x, int y)
        {
            int[] teams = state.config.playerTeams;
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] != 1 || teams[state.owner[i]] == teams[player] || !IsInfantry(state, i)) continue;
                if (InRange(state, i, x, y, CAPTURE_PAUSE_RANGE)) return true;
            }
            return false;
        }

        private static bool InRange(WorldState state, int i, int x, int y, int range)
        {
            // long: a squared distance on a 4096-tile map reaches 2^45.
            long dx = state.x[i] - x;
            long dy = state.y[i] - y;
            return dx * dx + dy * dy <= (long)range * range;
        }

        private static int NeededTicks(WorldState state, int k)
        {
            return state.pointOwner[k] == NEUTRAL ? CAPTURE_NEUTRAL_TICKS : CAPTURE_ENEMY_TICKS;
        }

        /// Capture point `point` as of the last tick.
        public static PointStatus GetPointStatus(WorldState world, int point)
        {
            WorldState state = ToState(world);
            RequireInt(point, 0, state.pointCount - 1, "pointStatus point");
            int captor = state.pointCaptor[point];
            return new PointStatus
            {
                kind = state.pointKind[point],
                tileX = state.pointTileX[point],
                tileY = state.pointTileY[point],
                owner = state.pointOwner[point],
                progress = state.pointProgress[point],
                needed = captor == NO_ENTITY ? 0 : NeededTicks(state, point),
                captor = captor == NO_ENTITY ? NEUTRAL : state.owner[captor],
            };
        }
    }
}
