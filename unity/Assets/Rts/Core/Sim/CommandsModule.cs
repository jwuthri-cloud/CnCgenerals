// Port of src/sim/commands.ts (docs/unity/port-conventions.md).
// Command validation, scheduling and execution (tick step 1).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.CaptureModule;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.FlowfieldModule;
using static Rts.Sim.HarvestersModule;
using static Rts.Sim.OrdersModule;
using static Rts.Sim.ProductionModule;
using static Rts.Sim.ValidateModule;
using static Rts.Sim.WorldModule;
using static Rts.Sim.AirModule;

namespace Rts.Sim
{
    public static class CommandsModule
    {
        // JS: 4294967295 does not fit an int. Kept to mirror the TypeScript constant; the seq check
        // uses INT32_MAX instead, because Command.seq is an int (conventions 10.3).
        private const long UINT32_MAX = 4294967295L;
        // The order fixes the hash codes: new types go at the end.
        private static readonly string[] COMMAND_TYPES =
        {
            "move", "attackMove", "stop", "build", "train", "capture", "cancel", "rally", "fire",
            "attack", "hold", "guard", "patrol", "attackGround", "waypoint", "buyPower", "cast",
        };

        public static int CommandTypeCode(string type)
        {
            // A null or unknown type gives -1.
            return Js.IndexOf(COMMAND_TYPES, type);
        }

        /// Validates a command of any kind and schedules a copy of it.
        public static void IssueCommand(WorldState world, Command command)
        {
            WorldState state = ToState(world);
            Command scheduled = ValidateCommand(state, command);
            List<Command> pending = state.pending;
            int at = InsertionIndex(pending, scheduled);
            if (at < pending.Count && CompareCommands(pending[at], scheduled) == 0)
            {
                throw new SimException(
                    "issueCommand: a command for tick " + scheduled.tick + ", player " + scheduled.player
                    + ", seq " + scheduled.seq + " is already scheduled");
            }
            pending.Insert(at, scheduled);
            // A build or train command makes the world use the match rules, so its match state is hashed (section 4.10).
            if (scheduled.type == "build" || scheduled.type == "train" || scheduled.type == "cancel" || scheduled.type == "fire" || scheduled.type == "buyPower" || scheduled.type == "cast") state.matchRules = true;
        }

        private static Command ValidateCommand(WorldState state, Command command)
        {
            // TS: typeof command !== 'object' || command === null
            if (command == null) throw new SimException("issueCommand: command must be an object");
            int[] playerTeams = state.config.playerTeams;
            // ConstantsModule.INT32_MAX is named with its class: ValidateModule has a private constant
            // with the same name, and the class name keeps the lookup safe if that ever becomes visible.
            int tick = RequireInt(command.tick, state.tick, ConstantsModule.INT32_MAX, "command.tick (must not be in the past)");
            int player = RequireInt(command.player, 0, playerTeams.Length - 1, "command.player");
            // TS: requireInt(command.seq, 0, UINT32_MAX). Command.seq is an int, so the check
            // becomes [0, INT32_MAX] (conventions 10.3); only the lower bound can fail here.
            int seq = RequireInt(command.seq, 0, ConstantsModule.INT32_MAX, "command.seq");
            if (CommandTypeCode(command.type) < 0)
            {
                throw new SimException(
                    "command.type must be one of " + string.Join(", ", COMMAND_TYPES) + ", got "
                    + (command.type ?? "undefined"));
            }
            if (command.type == "build") return ValidateBuild(state, command, tick, player, seq);
            if (command.type == "train") return ValidateTrain(state, command, tick, player, seq);
            if (command.type == "capture") return ValidateCapture(state, command, tick, player, seq);
            if (command.type == "cancel") return ValidateCancel(state, command, tick, player, seq);
            if (command.type == "rally") return ValidateRally(state, command, tick, player, seq);
            if (command.type == "fire") return ValidateFire(state, command, tick, player, seq);
            if (command.type == "attack") return ValidateAttack(state, command, tick, player, seq);
            if (command.type == "hold") return new Command { tick = tick, player = player, seq = seq, type = "hold", units = ValidateUnitList(state, command.units) };
            if (IsPointOrder(command)) return ValidatePointOrder(state, command, tick, player, seq);
            if (command.type == "waypoint") return ValidateWaypoint(state, command, tick, player, seq);
            if (command.type == "buyPower") return new Command { tick = tick, player = player, seq = seq, type = "buyPower", power = ValidatePower(state, command.power) };
            if (command.type == "cast") return ValidateCast(state, command, tick, player, seq);
            return ValidateUnitCommand(state, command, tick, player, seq);
        }

        private static bool IsPointOrder(Command command)
        {
            return command.type == "guard" || command.type == "patrol" || command.type == "attackGround";
        }

        private static Command ValidateAttack(WorldState state, Command command, int tick, int player, int seq)
        {
            int[] units = ValidateUnitList(state, command.units);
            int target = RequireInt(command.target, 0, state.capacity - 1, "command.target");
            return new Command { tick = tick, player = player, seq = seq, type = "attack", units = units, target = target };
        }

        private static Command ValidatePointOrder(WorldState state, Command command, int tick, int player, int seq)
        {
            MapData map = state.map;
            int[] units = ValidateUnitList(state, command.units);
            int x = RequireInt(command.x, 0, (map.width << FP_SHIFT) - 1, "command.x");
            int y = RequireInt(command.y, 0, (map.height << FP_SHIFT) - 1, "command.y");
            return new Command { tick = tick, player = player, seq = seq, type = command.type, units = units, x = x, y = y };
        }

        /// A move or attack-move waypoint names a point (target 0); an attack names an entity, a capture a point index (x = y = 0).
        private static Command ValidateWaypoint(WorldState state, Command command, int tick, int player, int seq)
        {
            MapData map = state.map;
            int[] units = ValidateUnitList(state, command.units);
            int order = RequireInt(command.order, WAYPOINT_MOVE, WAYPOINT_CAPTURE, "command.order");
            if (order == WAYPOINT_ATTACK || order == WAYPOINT_CAPTURE)
            {
                RequireInt(command.x, 0, 0, "command.x");
                RequireInt(command.y, 0, 0, "command.y");
                int last = order == WAYPOINT_ATTACK ? state.capacity - 1 : state.pointCount - 1;
                if (last < 0) throw new SimException("command.target: the world has no capture points");
                int target = RequireInt(command.target, 0, last, "command.target");
                return new Command { tick = tick, player = player, seq = seq, type = "waypoint", units = units, order = order, x = 0, y = 0, target = target };
            }
            int x = RequireInt(command.x, 0, (map.width << FP_SHIFT) - 1, "command.x");
            int y = RequireInt(command.y, 0, (map.height << FP_SHIFT) - 1, "command.y");
            RequireInt(command.target, 0, 0, "command.target");
            return new Command { tick = tick, player = player, seq = seq, type = "waypoint", units = units, order = order, x = x, y = y, target = 0 };
        }

        private static Command ValidateUnitCommand(WorldState state, Command command, int tick, int player, int seq)
        {
            MapData map = state.map;
            int[] units = ValidateUnitList(state, command.units);
            if (command.type == "stop")
            {
                return new Command { tick = tick, player = player, seq = seq, type = command.type, units = units, x = 0, y = 0 };
            }
            int x = RequireInt(command.x, 0, (map.width << FP_SHIFT) - 1, "command.x");
            int y = RequireInt(command.y, 0, (map.height << FP_SHIFT) - 1, "command.y");
            return new Command { tick = tick, player = player, seq = seq, type = command.type, units = units, x = x, y = y };
        }

        private static Command ValidateBuild(WorldState state, Command command, int tick, int player, int seq)
        {
            MapData map = state.map;
            int typeIndex = RequireInt(command.typeIndex, 0, state.config.unitTypes.Length - 1, "command.typeIndex");
            int tileX = RequireInt(command.tileX, 0, map.width - 1, "command.tileX");
            int tileY = RequireInt(command.tileY, 0, map.height - 1, "command.tileY");
            return new Command { tick = tick, player = player, seq = seq, type = "build", typeIndex = typeIndex, tileX = tileX, tileY = tileY };
        }

        private static Command ValidateTrain(WorldState state, Command command, int tick, int player, int seq)
        {
            int structure = RequireInt(command.structure, 0, state.capacity - 1, "command.structure");
            // Codes from unitTypes.length on research an upgrade (section 3.3).
            int typeIndex = RequireInt(command.typeIndex, 0, state.config.unitTypes.Length + state.upgradeCount - 1, "command.typeIndex");
            return new Command { tick = tick, player = player, seq = seq, type = "train", structure = structure, typeIndex = typeIndex };
        }

        private static Command ValidateCancel(WorldState state, Command command, int tick, int player, int seq)
        {
            int structure = RequireInt(command.structure, 0, state.capacity - 1, "command.structure");
            int slot = RequireInt(command.slot, 0, QUEUE_LIMIT - 1, "command.slot");
            return new Command { tick = tick, player = player, seq = seq, type = "cancel", structure = structure, slot = slot };
        }

        private static Command ValidateCapture(WorldState state, Command command, int tick, int player, int seq)
        {
            int[] units = ValidateUnitList(state, command.units);
            if (state.pointCount == 0) throw new SimException("command.point: the world has no capture points");
            int point = RequireInt(command.point, 0, state.pointCount - 1, "command.point");
            return new Command { tick = tick, player = player, seq = seq, type = "capture", units = units, point = point };
        }

        private static Command ValidateRally(WorldState state, Command command, int tick, int player, int seq)
        {
            MapData map = state.map;
            int structure = RequireInt(command.structure, 0, state.capacity - 1, "command.structure");
            int x = RequireInt(command.x, 0, (map.width << FP_SHIFT) - 1, "command.x");
            int y = RequireInt(command.y, 0, (map.height << FP_SHIFT) - 1, "command.y");
            return new Command { tick = tick, player = player, seq = seq, type = "rally", structure = structure, x = x, y = y };
        }

        private static Command ValidateFire(WorldState state, Command command, int tick, int player, int seq)
        {
            MapData map = state.map;
            int structure = RequireInt(command.structure, 0, state.capacity - 1, "command.structure");
            int x = RequireInt(command.x, 0, (map.width << FP_SHIFT) - 1, "command.x");
            int y = RequireInt(command.y, 0, (map.height << FP_SHIFT) - 1, "command.y");
            return new Command { tick = tick, player = player, seq = seq, type = "fire", structure = structure, x = x, y = y };
        }

        private static int ValidatePower(WorldState state, int power)
        {
            if (state.powerCount == 0) throw new SimException("command.power: the world has no powers");
            return RequireInt(power, 0, state.powerCount - 1, "command.power");
        }

        private static Command ValidateCast(WorldState state, Command command, int tick, int player, int seq)
        {
            MapData map = state.map;
            int power = ValidatePower(state, command.power);
            int x = RequireInt(command.x, 0, (map.width << FP_SHIFT) - 1, "command.x");
            int y = RequireInt(command.y, 0, (map.height << FP_SHIFT) - 1, "command.y");
            return new Command { tick = tick, player = player, seq = seq, type = "cast", power = power, x = x, y = y, units = ValidateUnitList(state, command.units) };
        }

        private static int[] ValidateUnitList(WorldState state, int[] units)
        {
            // TS: !Array.isArray(units)
            if (units == null) throw new SimException("command.units must be an array of entity indices");
            for (int k = 0; k < units.Length; k++)
            {
                int index = units[k];
                // TS: typeof index !== 'number' || !Number.isInteger(index) is always false for an int.
                if (index < 0 || index >= state.capacity)
                {
                    throw new SimException(
                        "command.units[" + k + "] must be an entity index in [0, " + (state.capacity - 1) + "], got " + index);
                }
            }
            int[] copy = Js.Copy(units);
            byte[] mark = state.commandMark;
            int duplicate = NO_ENTITY;
            for (int k = 0; k < copy.Length; k++)
            {
                int index = copy[k];
                if (mark[index] == 1) duplicate = index;
                mark[index] = 1;
            }
            for (int k = 0; k < copy.Length; k++) mark[copy[k]] = 0;
            if (duplicate != NO_ENTITY) throw new SimException("command.units lists entity " + duplicate + " twice");
            // The order of the units has no effect on the result; sorting makes the scheduled command
            // (and so the world hash) the same for every order the caller lists them in.
            Js.StableSort(copy, (a, b) => Js.Compare(a, b));
            return copy;
        }

        private static int CompareCommands(Command a, Command b)
        {
            // JS: a - b; only the sign is used.
            if (a.tick != b.tick) return Js.Compare(a.tick, b.tick);
            if (a.player != b.player) return Js.Compare(a.player, b.player);
            return Js.Compare(a.seq, b.seq);
        }

        /// Index at which `command` keeps `pending` sorted in descending order.
        private static int InsertionIndex(List<Command> pending, Command command)
        {
            int low = 0;
            int high = pending.Count;
            while (low < high)
            {
                int mid = (low + high) >> 1;
                if (CompareCommands(pending[mid], command) > 0) low = mid + 1;
                else high = mid;
            }
            return low;
        }

        /// Runs the commands scheduled for the current tick, ordered by (player, seq).
        public static void RunCommands(WorldState state)
        {
            List<Command> pending = state.pending;
            while (pending.Count > 0 && pending[pending.Count - 1].tick == state.tick)
            {
                // JS: pending.pop()
                Command command = pending[pending.Count - 1];
                pending.RemoveAt(pending.Count - 1);
                if (command == null) throw new SimException("runCommands: pending queue is inconsistent");
                ExecuteCommand(state, command);
            }
        }

        private static void ExecuteCommand(WorldState state, Command command)
        {
            if (command.type == "build") ExecuteBuild(state, command);
            else if (command.type == "train") ExecuteTrain(state, command);
            else if (command.type == "cancel") ExecuteCancel(state, command);
            else if (command.type == "rally") ExecuteRally(state, command);
            else if (command.type == "fire") SuperweaponsModule.ExecuteFire(state, command);
            else if (command.type == "buyPower") PowersModule.ExecuteBuy(state, command);
            else if (command.type == "cast") PowersModule.ExecuteCast(state, command);
            // The units of a defeated player were removed; its unit commands are ignored.
            else if (state.defeated[command.player] == 1) return;
            else if (command.type == "capture") ExecuteCapture(state, command);
            else if (command.type == "attack") ExecuteAttack(state, command);
            else if (command.type == "hold") ExecuteHold(state, command);
            else if (IsPointOrder(command)) ExecutePointOrder(state, command);
            else if (command.type == "waypoint") ExecuteWaypoint(state, command);
            else ExecuteUnitCommand(state, command);
        }

        private static void ExecuteUnitCommand(WorldState state, Command command)
        {
            int[] units = command.units;
            if (command.type == "stop")
            {
                for (int k = 0; k < units.Length; k++)
                {
                    int i = units[k];
                    if (!IsCommandable(state, i, command.player)) continue;
                    TakeCommandIfHarvester(state, i);
                    ClearOrder(state, i);
                    state.capturePoint[i] = NO_POINT;
                    state.wpCount[i] = 0;
                    state.running[i] = 0;
                    SetTarget(state, i, NO_ENTITY);
                    state.ignoredTarget[i] = NO_ENTITY;
                }
                return;
            }
            int groupSize = 0;
            int groundUnits = 0;
            for (int k = 0; k < units.Length; k++)
            {
                if (!IsCommandable(state, units[k], command.player)) continue;
                groupSize += 1;
                if (state.types.isAir[state.typeIndex[units[k]]] != 1) groundUnits += 1;
            }
            if (groupSize == 0) return;
            int width = state.map.width;
            int slot = NO_FIELD;
            int goalX = command.x;
            int goalY = command.y;
            // Ground units follow a flow field; aircraft fly straight to the point itself (section 3.5).
            if (groundUnits > 0)
            {
                int requestedTile = TileOf(state, command.x, command.y);
                int goalTile = ResolveGoalTile(state.ground, requestedTile);
                slot = AcquireField(state.flow, goalTile);
                // An impassable goal tile is replaced by the nearest passable one; aim at that tile's center.
                // goalTile >= 0 and width >= 1: plain % and / (JS: floor of a division of non-negative values).
                goalX = goalTile == requestedTile ? command.x : TileCenter(goalTile % width);
                goalY = goalTile == requestedTile ? command.y : TileCenter(goalTile / width);
            }
            int order = command.type == "move" ? ORDER_MOVE : ORDER_ATTACK_MOVE;
            for (int k = 0; k < units.Length; k++)
            {
                int i = units[k];
                if (!IsCommandable(state, i, command.player)) continue;
                if (state.types.isAir[state.typeIndex[i]] == 1)
                {
                    AirOrder(state, i, order, command.x, command.y, ArrivalRadius(state, i, groupSize));
                    continue;
                }
                TakeCommandIfHarvester(state, i);
                SetOrder(state, i, order, slot, goalX, goalY, ArrivalRadius(state, i, groupSize));
                state.capturePoint[i] = NO_POINT;
                state.wpCount[i] = 0;
                // A new command may lead the unit to where a target it gave up on can be reached.
                state.ignoredTarget[i] = NO_ENTITY;
                if (order == ORDER_MOVE) SetTarget(state, i, NO_ENTITY);
            }
        }

        /// Sets the rally point of a live production structure of the player (one that trains units; a
        /// tech building does not); any other structure, or a defeated player, drops it and counts it in `rejected`.
        private static void ExecuteRally(WorldState state, Command command)
        {
            int s = command.structure;
            int type = state.typeIndex[s];
            bool valid =
                state.defeated[command.player] != 1 &&
                state.alive[s] == 1 &&
                state.owner[s] == command.player &&
                state.types.isStructure[type] == 1 &&
                state.types.produces[type].Length > 0;
            if (!valid)
            {
                state.rejected[command.player] += 1;
                return;
            }
            state.rallyX[s] = command.x;
            state.rallyY[s] = command.y;
        }

        /// Each infantry unit of the list moves to the point's centre, without fighting on the way, and
        /// captures it once there (CaptureModule); other units ignore the command.
        private static void ExecuteCapture(WorldState state, Command command)
        {
            int[] units = command.units;
            int groupSize = 0;
            for (int k = 0; k < units.Length; k++)
            {
                if (IsCapturer(state, units[k], command.player)) groupSize += 1;
            }
            if (groupSize == 0) return;
            int x = PointCentre(state.pointTileX[command.point]);
            int y = PointCentre(state.pointTileY[command.point]);
            int slot = AcquireField(state.flow, ResolveGoalTile(state.ground, TileOf(state, x, y)));
            for (int k = 0; k < units.Length; k++)
            {
                int i = units[k];
                if (!IsCapturer(state, i, command.player)) continue;
                SetOrder(state, i, ORDER_MOVE, slot, x, y, ArrivalRadius(state, i, groupSize));
                state.capturePoint[i] = command.point;
                state.wpCount[i] = 0;
                state.ignoredTarget[i] = NO_ENTITY;
                SetTarget(state, i, NO_ENTITY);
            }
        }

        private static bool IsCapturer(WorldState state, int i, int player)
        {
            return IsCommandable(state, i, player) && IsInfantry(state, i);
        }

        private static void TakeCommandIfHarvester(WorldState state, int i)
        {
            if (state.types.isHarvester[state.typeIndex[i]] == 1) TakeHarvesterCommand(state, i);
        }

        private static int TileCenter(int tileCoordinate)
        {
            // At most 4095 * 1024 + 512 < 2^22.
            return (tileCoordinate << FP_SHIFT) + (FP_ONE >> 1);
        }
    }
}
