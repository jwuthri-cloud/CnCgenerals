// Port of src/sim/orders.ts (docs/unity/port-conventions.md).
// Unit orders beyond move and attack-move (CommandsModule): attack one entity, hold position, guard,
// patrol, attack the ground, and the queue of shift-orders (waypoints).
using static Rts.Sim.AirModule;
using static Rts.Sim.CaptureModule;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.FlowfieldModule;
using static Rts.Sim.HarvestersModule;
using static Rts.Sim.IntmathModule;
using static Rts.Sim.VisionModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class OrdersModule
    {
        /// A live unit of the player; structures never move, so unit commands ignore them.
        public static bool IsCommandable(WorldState state, int i, int player)
        {
            return state.alive[i] == 1 && state.owner[i] == player && state.types.isStructure[state.typeIndex[i]] != 1;
        }

        /// A live ground unit of the player: the orders of this file are for ground units; aircraft keep
        /// move, attack-move and stop (section 3.5), and an attack sends them as an attack-move.
        private static bool IsGroundUnit(WorldState state, int i, int player)
        {
            return IsCommandable(state, i, player) && state.types.isAir[state.typeIndex[i]] != 1;
        }

        /// A move or attack-move for aircraft `i` (section 3.5): straight to (x, y), without a flow field.
        /// A docked jet takes off; a returning jet with an empty clip ignores it. A bomber's attack-move is a
        /// bomb run from (x, y) (AirModule.StartRun); its move ends any run.
        public static void AirOrder(WorldState state, int i, int order, int x, int y, int radius)
        {
            if (!LaunchJet(state, i)) return;
            state.running[i] = 0;
            state.ignoredTarget[i] = NO_ENTITY;
            if (state.types.runSpacing[state.typeIndex[i]] > 0 && order == ORDER_ATTACK_MOVE)
            {
                SetOrder(state, i, ORDER_MOVE, NO_FIELD, x, y, 0);
                StartRun(state, i, x, y);
                SetTarget(state, i, NO_ENTITY);
                return;
            }
            SetOrder(state, i, order, NO_FIELD, x, y, radius);
            if (order == ORDER_MOVE) SetTarget(state, i, NO_ENTITY);
        }

        /// Unit i's weapon can hit live entity j: i is armed, j is not i, and j's armour class is in its target mask.
        public static bool CanAttack(WorldState state, int i, int j)
        {
            UnitTypeTable types = state.types;
            int type = state.typeIndex[i];
            return i != j && state.alive[j] == 1 && types.hasWeapon[type] == 1 && ((types.targets[type] >> types.armorClass[state.typeIndex[j]]) & 1) == 1;
        }

        /// A group of n bodies of radius r packs into a disc whose radius is a little more than r
        /// times the root of n; the root of 2 n r^2 leaves slack for the gaps. Never less than one tile.
        public static int ArrivalRadius(WorldState state, int i, int groupSize)
        {
            int radius = state.types.radius[state.typeIndex[i]];
            // long: 2 * groupSize * radius^2 reaches about 2^45 (groupSize <= 65535, radius <= MAX_RADIUS = 2^14).
            return Js.Max(FP_ONE, Isqrt(2L * groupSize * radius * radius));
        }

        private static int TileCenter(int tileCoordinate)
        {
            // At most 4095 * 1024 + 512 < 2^22.
            return (tileCoordinate << FP_SHIFT) + (FP_ONE >> 1);
        }

        /// Gives unit i an order of `kind` to (x, y): an impassable goal tile is replaced by the nearest passable one, aimed at its centre.
        private static void StartPointOrder(WorldState state, int i, int kind, int x, int y, int radius)
        {
            int width = state.map.width;
            int requested = TileOf(state, x, y);
            int goalTile = ResolveGoalTile(state.ground, requested);
            int slot = AcquireField(state.flow, goalTile);
            // goalTile >= 0 and width >= 1: plain % and / (JS: floor of a division of non-negative values).
            int goalX = goalTile == requested ? x : TileCenter(goalTile % width);
            int goalY = goalTile == requested ? y : TileCenter(goalTile / width);
            SetOrder(state, i, kind, slot, goalX, goalY, radius);
        }

        /// Every new order without shift drops the unit's queue, its capture and the target it gave up.
        private static void ResetForOrder(WorldState state, int i)
        {
            state.wpCount[i] = 0;
            state.capturePoint[i] = NO_POINT;
            state.ignoredTarget[i] = NO_ENTITY;
        }

        private static void TakeCommandIfHarvester(WorldState state, int i)
        {
            if (state.types.isHarvester[state.typeIndex[i]] == 1) TakeHarvesterCommand(state, i);
        }

        // --- Attack one entity ------------------------------------------------------------------------

        /// Unit i attacks live entity j: its order follows j and j is its target.
        private static void StartAttack(WorldState state, int i, int j)
        {
            StartPointOrder(state, i, ORDER_ATTACK, state.x[j], state.y[j], 0);
            state.attackTarget[i] = j;
            state.capturePoint[i] = NO_POINT;
            state.ignoredTarget[i] = NO_ENTITY;
            SetTarget(state, i, j);
        }

        /// Ground units that can hit the target attack it; aircraft attack-move to where it stands (the order of a right click before).
        public static void ExecuteAttack(WorldState state, Command command)
        {
            int j = command.target;
            int groupSize = 0;
            foreach (int i in command.units)
            {
                if (IsCommandable(state, i, command.player)) groupSize += 1;
            }
            foreach (int i in command.units)
            {
                if (!IsCommandable(state, i, command.player)) continue;
                if (state.types.isAir[state.typeIndex[i]] == 1)
                {
                    if (state.alive[j] == 1) AirOrder(state, i, ORDER_ATTACK_MOVE, state.x[j], state.y[j], ArrivalRadius(state, i, groupSize));
                    continue;
                }
                if (!CanAttack(state, i, j)) continue;
                ResetForOrder(state, i);
                StartAttack(state, i, j);
            }
        }

        /// Targeting step for a unit on an attack order: the order ends when the target died or, for a unit
        /// target, the owner no longer sees it (milestone-1 section 3.8: moving units are never remembered;
        /// a structure stays known while it stands). Else the target stays, and the order's goal follows it.
        public static void UpdateAttack(WorldState state, int i)
        {
            int j = state.attackTarget[i];
            bool lost = state.alive[j] != 1 || (state.types.isStructure[state.typeIndex[j]] != 1 && !SeesUnitNow(state, state.owner[i], j));
            if (lost)
            {
                ClearOrder(state, i);
                SetTarget(state, i, NO_ENTITY);
                return;
            }
            SetTarget(state, i, j);
            if (TileOf(state, state.x[j], state.y[j]) != TileOf(state, state.goalX[i], state.goalY[i])) StartAttack(state, i, j);
        }

        // --- Hold, guard, patrol, attack ground --------------------------------------------------------

        public static void ExecuteHold(WorldState state, Command command)
        {
            foreach (int i in command.units)
            {
                if (!IsGroundUnit(state, i, command.player)) continue;
                TakeCommandIfHarvester(state, i);
                ClearOrder(state, i);
                state.order[i] = (byte)ORDER_HOLD;
                ResetForOrder(state, i);
                SetTarget(state, i, NO_ENTITY);
            }
        }

        private static bool IsPointOrderUnit(WorldState state, int i, Command command, bool ground)
        {
            return IsGroundUnit(state, i, command.player) && (!ground || state.types.hasWeapon[state.typeIndex[i]] == 1);
        }

        /// Guard, patrol and attack-ground: one flow field for the group, as for a move. Attack-ground takes armed units only.
        public static void ExecutePointOrder(WorldState state, Command command)
        {
            bool ground = command.type == "attackGround";
            int groupSize = 0;
            foreach (int i in command.units)
            {
                if (IsPointOrderUnit(state, i, command, ground)) groupSize += 1;
            }
            if (groupSize == 0) return;
            int kind = command.type == "guard" ? ORDER_GUARD : command.type == "patrol" ? ORDER_PATROL : ORDER_GROUND;
            int width = state.map.width;
            int requested = TileOf(state, command.x, command.y);
            int goalTile = ResolveGoalTile(state.ground, requested);
            int slot = AcquireField(state.flow, goalTile);
            int goalX = goalTile == requested ? command.x : TileCenter(goalTile % width);
            int goalY = goalTile == requested ? command.y : TileCenter(goalTile / width);
            foreach (int i in command.units)
            {
                if (!IsPointOrderUnit(state, i, command, ground)) continue;
                TakeCommandIfHarvester(state, i);
                state.patrolX[i] = state.x[i];
                state.patrolY[i] = state.y[i];
                // Attack-ground fires at the exact point: it never arrives.
                SetOrder(state, i, kind, slot, goalX, goalY, ground ? 0 : ArrivalRadius(state, i, groupSize));
                ResetForOrder(state, i);
                if (ground) SetTarget(state, i, NO_ENTITY);
            }
        }

        /// A patrol at its goal turns back toward its other end.
        public static void TurnPatrol(WorldState state, int i)
        {
            int x = state.patrolX[i];
            int y = state.patrolY[i];
            state.patrolX[i] = state.goalX[i];
            state.patrolY[i] = state.goalY[i];
            StartPointOrder(state, i, ORDER_PATROL, x, y, state.arriveRadius[i]);
        }

        // --- Waypoints (shift) -------------------------------------------------------------------------

        /// Hold, guard, patrol and attack-ground never end, so a queued order replaces them; any other
        /// order, or a capture under way, makes the unit append it.
        private static bool IsBusy(WorldState state, int i)
        {
            int order = state.order[i];
            if (order == ORDER_HOLD || order == ORDER_GUARD || order == ORDER_PATROL || order == ORDER_GROUND) return false;
            return order != ORDER_NONE || state.capturePoint[i] != NO_POINT || state.wpCount[i] > 0;
        }

        private static bool CanTake(WorldState state, int i, Command command)
        {
            if (!IsGroundUnit(state, i, command.player)) return false;
            if (command.order == WAYPOINT_ATTACK) return CanAttack(state, i, command.target);
            if (command.order == WAYPOINT_CAPTURE) return IsInfantry(state, i);
            return true;
        }

        public static void ExecuteWaypoint(WorldState state, Command command)
        {
            int groupSize = 0;
            foreach (int i in command.units)
            {
                if (CanTake(state, i, command)) groupSize += 1;
            }
            if (groupSize == 0) return;
            int x = command.x;
            int y = command.y;
            if (command.order == WAYPOINT_ATTACK)
            {
                // An attack entry keeps the target's serial, so that a dead target's reused index is not attacked.
                // TS stores it in an Int32Array; serials stay far below 2^31, so the unchecked cast keeps the value.
                x = unchecked((int)state.serial[command.target]);
                y = 0;
            }
            else if (command.order == WAYPOINT_CAPTURE)
            {
                x = PointCentre(state.pointTileX[command.target]);
                y = PointCentre(state.pointTileY[command.target]);
            }
            foreach (int i in command.units)
            {
                if (!CanTake(state, i, command)) continue;
                int ref_ = command.order == WAYPOINT_MOVE || command.order == WAYPOINT_ATTACK_MOVE ? ArrivalRadius(state, i, groupSize) : command.target;
                if (!IsBusy(state, i))
                {
                    TakeCommandIfHarvester(state, i);
                    ResetForOrder(state, i);
                    StartWaypoint(state, i, command.order, x, y, ref_);
                    continue;
                }
                int count = state.wpCount[i];
                if (count == WAYPOINT_LIMIT) continue;
                int at = i * WAYPOINT_LIMIT + count;
                state.wpOrder[at] = (byte)command.order;
                state.wpX[at] = x;
                state.wpY[at] = y;
                state.wpRef[at] = ref_;
                state.wpCount[i] = (byte)(count + 1);
            }
        }

        /// Movement step: a unit without an order or a capture under way starts its next queued order; an attack on a gone target is skipped.
        public static void StartNextWaypoint(WorldState state, int i)
        {
            byte[] wpOrder = state.wpOrder;
            int[] wpX = state.wpX;
            int[] wpY = state.wpY;
            int[] wpRef = state.wpRef;
            int baseAt = i * WAYPOINT_LIMIT;
            while (state.wpCount[i] > 0 && state.order[i] == ORDER_NONE && state.capturePoint[i] == NO_POINT)
            {
                int kind = wpOrder[baseAt];
                int x = wpX[baseAt];
                int y = wpY[baseAt];
                int ref_ = wpRef[baseAt];
                int count = state.wpCount[i] - 1;
                for (int k = 0; k < count; k++)
                {
                    wpOrder[baseAt + k] = wpOrder[baseAt + k + 1];
                    wpX[baseAt + k] = wpX[baseAt + k + 1];
                    wpY[baseAt + k] = wpY[baseAt + k + 1];
                    wpRef[baseAt + k] = wpRef[baseAt + k + 1];
                }
                state.wpCount[i] = (byte)count;
                StartWaypoint(state, i, kind, x, y, ref_);
            }
        }

        private static void StartWaypoint(WorldState state, int i, int kind, int x, int y, int ref_)
        {
            if (kind == WAYPOINT_ATTACK)
            {
                if (unchecked((int)state.serial[ref_]) == x && CanAttack(state, i, ref_)) StartAttack(state, i, ref_);
                return;
            }
            StartPointOrder(state, i, kind == WAYPOINT_ATTACK_MOVE ? ORDER_ATTACK_MOVE : ORDER_MOVE, x, y, kind == WAYPOINT_CAPTURE ? CapturerRadius(state, i) : ref_);
            state.ignoredTarget[i] = NO_ENTITY;
            if (kind == WAYPOINT_ATTACK_MOVE) return;
            SetTarget(state, i, NO_ENTITY);
            if (kind == WAYPOINT_CAPTURE) state.capturePoint[i] = ref_;
        }

        /// A queued capture is walked to alone: the radius of a group of one.
        private static int CapturerRadius(WorldState state, int i)
        {
            return ArrivalRadius(state, i, 1);
        }
    }
}
