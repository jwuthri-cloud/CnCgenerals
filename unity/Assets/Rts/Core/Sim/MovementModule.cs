// Port of src/sim/movement.ts (docs/unity/port-conventions.md).
// Movement (tick step 8): plan each unit's move, add separation pushes computed from the
// positions at the start of the step, then apply all moves without entering blocked tiles.
// Structures never move and take no part in separation. Aircraft (milestone-1 section 3.5) fly
// straight on the air layer: no flow field, no blocked tiles, and only other aircraft push them;
// a docked jet stands still on its pad and takes no part in separation.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.UpgradesModule;
using static Rts.Sim.DirectionsModule;
using static Rts.Sim.IntmathModule;
using static Rts.Sim.OrdersModule;
using static Rts.Sim.SpatialModule;
using static Rts.Sim.SymmetryModule;
using static Rts.Sim.WorldModule;
using static Rts.Sim.AirModule;

namespace Rts.Sim
{
    public static class MovementModule
    {
        // Result of the slide test: which part of a move can be applied.
        private const int SLIDE_NONE = 0;
        private const int SLIDE_BOTH = 1;
        private const int SLIDE_X = 2;
        private const int SLIDE_Y = 3;
        // Scratch for the point a returning jet flies to.
        private static readonly int[] returnTo = new int[2];

        public static void MoveUnits(WorldState state)
        {
            PlanMoves(state);
            AddSeparation(state);
            ApplyMoves(state);
        }

        /// Writes each unit's intended move into deltaX/deltaY, updates facing and state, handles arrival.
        /// A move or attack-move ends at its goal and a patrol turns back; a unit without an order then
        /// starts its next queued order. Hold position never moves; a guard at its point stands; an
        /// attack order chases its target without giving up.
        private static void PlanMoves(WorldState state)
        {
            // The same array references as the TypeScript destructuring: ClearOrder and SetTarget
            // write through state into these arrays, so order[i] is read again after PlanFlowMove.
            byte[] alive = state.alive;
            ushort[] typeIndex = state.typeIndex;
            UnitTypeTable types = state.types;
            byte[] order = state.order;
            byte[] engagement = state.engagement;
            int[] x = state.x;
            int[] y = state.y;
            int[] goalX = state.goalX;
            int[] goalY = state.goalY;
            int[] arriveRadius = state.arriveRadius;
            int[] deltaX = state.deltaX;
            int[] deltaY = state.deltaY;
            int[] chaseBest = state.chaseBest;
            int[] chaseStall = state.chaseStall;
            for (int i = 0; i < state.highWater; i++)
            {
                deltaX[i] = 0;
                deltaY[i] = 0;
                if (alive[i] != 1) continue;
                if (types.isStructure[typeIndex[i]] == 1)
                {
                    PlanStructure(state, i);
                    continue;
                }
                if (state.airState[i] == AIR_DOCKED || state.airState[i] == AIR_RETURNING)
                {
                    PlanJetHome(state, i);
                    continue;
                }
                int kind = order[i];
                if (kind == ORDER_MOVE || kind == ORDER_ATTACK_MOVE || kind == ORDER_PATROL)
                {
                    int radius = arriveRadius[i];
                    // long: a squared distance reaches about 2^45; radius reaches about 2^22.5.
                    if (DistSq(x[i], y[i], goalX[i], goalY[i]) <= (long)radius * radius)
                    {
                        if (kind == ORDER_PATROL) TurnPatrol(state, i);
                        else ClearOrder(state, i);
                    }
                }
                if (order[i] == ORDER_NONE && state.wpCount[i] > 0 && state.capturePoint[i] == NO_POINT) StartNextWaypoint(state, i);
                int engagementKind = engagement[i];
                if (engagementKind != ENGAGE_CHASE)
                {
                    chaseBest[i] = NO_CHASE;
                    chaseStall[i] = 0;
                }
                if (engagementKind == ENGAGE_HOLD)
                {
                    state.state[i] = (byte)STATE_ATTACKING;
                    continue;
                }
                if (order[i] == ORDER_HOLD)
                {
                    state.state[i] = (byte)STATE_IDLE;
                    continue;
                }
                if (engagementKind == ENGAGE_CHASE && PlanChase(state, i))
                {
                    state.state[i] = (byte)STATE_MOVING;
                    continue;
                }
                if (order[i] == ORDER_GUARD && DistSq(x[i], y[i], goalX[i], goalY[i]) <= (long)arriveRadius[i] * arriveRadius[i])
                {
                    state.state[i] = (byte)STATE_IDLE;
                    continue;
                }
                if (order[i] != ORDER_NONE) PlanFlowMove(state, i);
                state.state[i] = (byte)(order[i] == ORDER_NONE ? STATE_IDLE : STATE_MOVING);
            }
        }

        /// A docked jet stands still; a returning one flies straight to its pad (AirModule), and docks there.
        private static void PlanJetHome(WorldState state, int i)
        {
            state.chaseBest[i] = NO_CHASE;
            state.chaseStall[i] = 0;
            if (state.airState[i] == AIR_DOCKED || !ReturnPoint(state, i, returnTo))
            {
                state.state[i] = (byte)STATE_IDLE;
                return;
            }
            int dx = returnTo[0] - state.x[i];
            int dy = returnTo[1] - state.y[i];
            // long: the sum of squares reaches about 2^45.
            if (dx != 0 || dy != 0) SteerAlong(state, i, dx, dy, Isqrt((long)dx * dx + (long)dy * dy));
            state.state[i] = (byte)STATE_MOVING;
        }

        /// Plans a straight move toward the target in sight. Returns false when the unit follows its
        /// order instead: when it has an order and terrain blocks any part of the straight move (the
        /// order's flow field leads around obstacles), or when it gave up the target after
        /// CHASE_PATIENCE_TICKS without getting closer to it.
        private static bool PlanChase(WorldState state, int i)
        {
            int[] x = state.x;
            int[] y = state.y;
            int victim = state.target[i];
            int dx = x[victim] - x[i];
            int dy = y[victim] - y[i];
            // The target is out of weapon range (at least 1), so the distance is not 0.
            // long: the sum of squares reaches about 2^45.
            int distance = Isqrt((long)dx * dx + (long)dy * dy);
            // An attack order never gives its target up: when blocked it follows its flow field to it.
            if (state.order[i] != ORDER_ATTACK && !KeepChasing(state, i, distance)) return false;
            SteerAlong(state, i, dx, dy, distance);
            if (state.order[i] == ORDER_NONE || state.types.isAir[state.typeIndex[i]] == 1 || IsClear(state, i)) return true;
            state.deltaX[i] = 0;
            state.deltaY[i] = 0;
            return false;
        }

        /// Chase bookkeeping: records the distance to the target; after CHASE_PATIENCE_TICKS without
        /// getting closer, the unit gives the target up and returns false.
        private static bool KeepChasing(WorldState state, int i, int distance)
        {
            int[] chaseBest = state.chaseBest;
            int[] chaseStall = state.chaseStall;
            if (distance < chaseBest[i])
            {
                chaseBest[i] = distance;
                chaseStall[i] = 0;
                return true;
            }
            chaseStall[i] += 1;
            if (chaseStall[i] < CHASE_PATIENCE_TICKS) return true;
            state.ignoredTarget[i] = state.target[i];
            SetTarget(state, i, NO_ENTITY);
            return false;
        }

        /// A structure stands still. Like a unit that cannot get closer, an armed structure gives up a
        /// target in sight but out of range after CHASE_PATIENCE_TICKS, so that it can pick another.
        private static void PlanStructure(WorldState state, int i)
        {
            int engagementKind = state.engagement[i];
            if (engagementKind == ENGAGE_CHASE)
            {
                int victim = state.target[i];
                KeepChasing(state, i, Isqrt(DistSq(state.x[i], state.y[i], state.x[victim], state.y[victim])));
            }
            else
            {
                state.chaseBest[i] = NO_CHASE;
                state.chaseStall[i] = 0;
            }
            state.state[i] = (byte)(engagementKind == ENGAGE_HOLD ? STATE_ATTACKING : STATE_IDLE);
        }

        /// Follows the flow field of the unit's order; on the goal tile, heads straight for the goal point.
        private static void PlanFlowMove(WorldState state, int i)
        {
            FlowCache flow = state.flow;
            int[] fieldSlot = state.fieldSlot;
            int[] x = state.x;
            int[] y = state.y;
            int slot = fieldSlot[i];
            int tile = TileOf(state, x[i], y[i]);
            // An aircraft's order has no flow field: it heads straight for the goal point.
            if (state.types.isAir[state.typeIndex[i]] == 1 || tile == flow.goalTiles[slot])
            {
                int dx = state.goalX[i] - x[i];
                int dy = state.goalY[i] - y[i];
                // long: the sum of squares reaches about 2^45.
                if (dx != 0 || dy != 0) SteerAlong(state, i, dx, dy, Isqrt((long)dx * dx + (long)dy * dy));
                return;
            }
            int direction = flow.directions[slot][tile];
            if (direction == NO_PATH)
            {
                // The goal cannot be reached from here: give up the order.
                ClearOrder(state, i);
                return;
            }
            int step = AxisStep(direction, SpeedOf(state, i));
            state.deltaX[i] = DIR_DX[direction] * step;
            state.deltaY[i] = DIR_DY[direction] * step;
            // At most 7 * 128 = 896: fits a Uint16Array without a wrap.
            state.facing[i] = (ushort)(direction * ANGLE_PER_DIRECTION);
        }

        /// Plans a straight move along (dx, dy), whose length is `distance` (> 0), at most `speed` long, and faces it.
        private static void SteerAlong(WorldState state, int i, int dx, int dy, int distance)
        {
            int step = Js.Min(SpeedOf(state, i), distance);
            // long: dx * step can reach (2^22 - 1) * 512, close to 2^31. The quotient's size is at most step.
            state.deltaX[i] = (int)DivTrunc((long)dx * step, distance);
            state.deltaY[i] = (int)DivTrunc((long)dy * step, distance);
            // AngleOf gives 0..1023: fits a Uint16Array without a wrap.
            state.facing[i] = (ushort)AngleOf(dx, dy);
        }

        /// The whole planned move is allowed, without sliding.
        private static bool IsClear(WorldState state, int i)
        {
            return SlideKind(state.ground, state.x[i], state.y[i], state.deltaX[i], state.deltaY[i]) == SLIDE_BOTH;
        }

        /// Adds to each unit's move a push away from every overlapping neighbor: a quarter of the
        /// overlap along the line between centers, summed and capped per axis. Pushes read only
        /// start-of-step positions, so the result does not depend on the processing order. The push
        /// of a pair on one unit is the exact negation of the push on the other (truncated division
        /// is odd-symmetric), so each pair is evaluated once, from its lower index.
        private static void AddSeparation(WorldState state)
        {
            byte[] alive = state.alive;
            ushort[] typeIndex = state.typeIndex;
            int[] x = state.x;
            int[] y = state.y;
            SpatialGrid grid = state.grid;
            UnitTypeTable types = state.types;
            int[] deltaX = state.deltaX;
            int[] deltaY = state.deltaY;
            int[] pushX = state.pushX;
            int[] pushY = state.pushY;
            int[] bucketStart = grid.bucketStart;
            int[] entities = grid.entities;
            int columns = grid.columns;
            int highWater = state.highWater;
            // JS: pushX.fill(0, 0, highWater), pushY.fill(0, 0, highWater)
            for (int k = 0; k < highWater; k++) pushX[k] = 0;
            for (int k = 0; k < highWater; k++) pushY[k] = 0;
            byte[] airState = state.airState;
            for (int i = 0; i < highWater; i++)
            {
                if (alive[i] != 1 || types.isStructure[typeIndex[i]] == 1 || airState[i] == AIR_DOCKED) continue;
                int radius = types.radius[typeIndex[i]];
                int air = types.isAir[typeIndex[i]];
                int reach = radius + types.maxRadius;
                int px = x[i];
                int py = y[i];
                int col0 = FirstColumn(grid, px, reach);
                int col1 = LastColumn(grid, px, reach);
                int row1 = LastRow(grid, py, reach);
                for (int row = FirstRow(grid, py, reach); row <= row1; row++)
                {
                    for (int col = col0; col <= col1; col++)
                    {
                        int cell = row * columns + col;
                        for (int k = bucketStart[cell]; k < bucketStart[cell + 1]; k++)
                        {
                            int j = entities[k];
                            if (j <= i || types.isAir[typeIndex[j]] != air || airState[j] == AIR_DOCKED) continue;
                            int minDistance = radius + types.radius[typeIndex[j]];
                            int dx = px - x[j];
                            int dy = py - y[j];
                            if (Js.Abs(dx) >= minDistance || Js.Abs(dy) >= minDistance) continue;
                            // long by rule 4.3 (a squared distance); after the test above it is below 2^31.
                            long d2 = (long)dx * dx + (long)dy * dy;
                            if (d2 >= (long)minDistance * minDistance) continue;
                            int pairX;
                            int pairY;
                            if (d2 == 0)
                            {
                                int direction = CoincidentPushDirection(i, j, IsFarPoint(px, py, state.map.width, state.map.height));
                                int step = AxisStep(direction, minDistance >> SEPARATION_SHIFT);
                                pairX = DIR_DX[direction] * step;
                                pairY = DIR_DY[direction] * step;
                            }
                            else
                            {
                                // d2 < (2 * MAX_RADIUS)^2 = 2^30, inside the range of isqrtSmall.
                                int distance = IsqrtSmall((int)d2);
                                int amount = (minDistance - distance) >> SEPARATION_SHIFT;
                                // Truncated division (never floor): the pair push must be odd-symmetric.
                                pairX = (int)DivTrunc((long)dx * amount, distance);
                                pairY = (int)DivTrunc((long)dy * amount, distance);
                            }
                            pushX[i] += pairX;
                            pushY[i] += pairY;
                            pushX[j] -= pairX;
                            pushY[j] -= pairY;
                        }
                    }
                }
            }
            for (int i = 0; i < highWater; i++)
            {
                // A unit holding position is not pushed; its neighbours still move away from it.
                if (alive[i] != 1 || types.isStructure[typeIndex[i]] == 1 || airState[i] == AIR_DOCKED || state.order[i] == ORDER_HOLD) continue;
                deltaX[i] += ClampPush(pushX[i]);
                deltaY[i] += ClampPush(pushY[i]);
            }
        }

        /// Units on the same point split in opposite directions; the lower index i of the pair (i, j)
        /// gets this one. On the far half of the map the direction turns by half a turn (+4), so the
        /// same pair at the half-turned point splits the half-turned way.
        private static int CoincidentPushDirection(int low, int high, bool farHalf)
        {
            return (low * 5 + high * 3 + (farHalf ? 4 : 0)) & 7;
        }

        private static int ClampPush(int push)
        {
            return Js.Max(-SEPARATION_MAX_PUSH, Js.Min(SEPARATION_MAX_PUSH, push));
        }

        private static void ApplyMoves(WorldState state)
        {
            byte[] alive = state.alive;
            int[] x = state.x;
            int[] y = state.y;
            int[] deltaX = state.deltaX;
            int[] deltaY = state.deltaY;
            MapData ground = state.ground;
            UnitTypeTable types = state.types;
            ushort[] typeIndex = state.typeIndex;
            int lengthX = state.map.width << FP_SHIFT;
            int lengthY = state.map.height << FP_SHIFT;
            for (int i = 0; i < state.highWater; i++)
            {
                if (alive[i] != 1) continue;
                int dx = deltaX[i];
                int dy = deltaY[i];
                if (dx == 0 && dy == 0) continue;
                if (types.isAir[typeIndex[i]] == 1)
                {
                    // The air layer: any point strictly inside the map, each axis on its own.
                    if (x[i] + dx > 0 && x[i] + dx < lengthX) x[i] += dx;
                    if (y[i] + dy > 0 && y[i] + dy < lengthY) y[i] += dy;
                    continue;
                }
                int kind = SlideKind(ground, x[i], y[i], dx, dy);
                if (kind == SLIDE_BOTH || kind == SLIDE_X) x[i] += dx;
                if (kind == SLIDE_BOTH || kind == SLIDE_Y) y[i] += dy;
            }
        }

        /// Which part of the move (dx, dy) from (x, y) is allowed: all of it, else the larger axis
        /// alone, else the other axis alone (sliding along a wall), else nothing.
        private static int SlideKind(MapData map, int x, int y, int dx, int dy)
        {
            if (CanOccupy(map, x, y, x + dx, y + dy)) return SLIDE_BOTH;
            bool xFirst = Js.Abs(dx) >= Js.Abs(dy);
            if (xFirst && dx != 0 && CanOccupy(map, x, y, x + dx, y)) return SLIDE_X;
            if (dy != 0 && CanOccupy(map, x, y, x, y + dy)) return SLIDE_Y;
            if (!xFirst && dx != 0 && CanOccupy(map, x, y, x + dx, y)) return SLIDE_X;
            return SLIDE_NONE;
        }

        /// A unit may move from one point to another if the destination is strictly inside the map and
        /// on a tile that is not blocked, and a diagonal tile change does not cut past a blocked corner.
        /// Moves are shorter than one tile per axis, so only these tiles can be crossed. Both map edges
        /// are outside and tiles come from axisTile, so the test is point-symmetric.
        private static bool CanOccupy(MapData map, int fromX, int fromY, int toX, int toY)
        {
            int width = map.width;
            int height = map.height;
            byte[] passable = map.passable;
            if (toX <= 0 || toY <= 0 || toX >= (width << FP_SHIFT) || toY >= (height << FP_SHIFT)) return false;
            int toTileX = AxisTile(toX, width, toY, height);
            int toTileY = AxisTile(toY, height, toX, width);
            if (passable[toTileY * width + toTileX] != 1) return false;
            int fromTileX = AxisTile(fromX, width, fromY, height);
            int fromTileY = AxisTile(fromY, height, fromX, width);
            if (fromTileX == toTileX || fromTileY == toTileY) return true;
            return passable[fromTileY * width + toTileX] == 1 && passable[toTileY * width + fromTileX] == 1;
        }
    }
}
