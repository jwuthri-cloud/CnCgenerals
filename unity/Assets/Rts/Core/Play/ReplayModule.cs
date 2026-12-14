// Port of src/play/replay.ts (docs/unity/port-conventions.md).
// Runs a replay file again and checks that it gives the same match (play-spec section 6).
// The file is untrusted: every field is validated before use, and an invalid file throws with
// the path of the bad value. No clock, no randomness and no floating-point value.
//
// C#: the file comes in as a parsed JsonValue (decision 23). A missing key is the C# null (TS
// undefined); a JSON null is a JsonValue of kind Null (conventions 10.9). `value === n` on an
// unknown JSON value is SameNumber(value, n).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using Rts.Matches;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.HashModule;
using static Rts.Sim.CommandsModule;
using static Rts.Play.ProtocolModule;
using static Rts.Play.SessionModule;

namespace Rts.Play
{
    public static class ReplayModule
    {
        // The class's own private constants hide ConstantsModule.INT32_MAX, which comes in by using static. The values are the same.
        private const long UINT32_MAX = 0xffffffff; // above the int range
        private const int INT32_MAX = 0x7fffffff;
        private static readonly string[] REPLAY_KEYS = { "format", "seed", "mapName", "mapSources", "humanPlayer", "commands", "endTick", "hashes", "finalHash", "result" };
        private static readonly string[] RESULT_KEYS = { "seed", "ticks", "winner", "reason", "finalHash", "players" };
        private static readonly string[] RESULT_PLAYER_KEYS = { "credits", "units", "structures", "defeated" };
        /// TS: readonly MatchResult['reason'][]
        private static readonly string[] RESULT_REASONS = { "elimination", "time-limit", "draw" };
        private static readonly string[] COMMAND_HEAD_KEYS = { "tick", "player", "seq", "type" };
        /// TS: Readonly<Record<AnyCommand['type'], readonly string[]>> built with [...COMMAND_HEAD_KEYS, ...].
        /// C#: the spread is written out (head keys first, same order). Lookups only (ContainsKey, indexer); never iterated.
        private static readonly Dictionary<string, string[]> COMMAND_KEYS = new Dictionary<string, string[]>
        {
            { "move", new[] { "tick", "player", "seq", "type", "units", "x", "y" } },
            { "attackMove", new[] { "tick", "player", "seq", "type", "units", "x", "y" } },
            { "stop", new[] { "tick", "player", "seq", "type", "units", "x", "y" } },
            { "build", new[] { "tick", "player", "seq", "type", "typeIndex", "tileX", "tileY" } },
            { "train", new[] { "tick", "player", "seq", "type", "structure", "typeIndex" } },
            { "capture", new[] { "tick", "player", "seq", "type", "units", "point" } },
            { "cancel", new[] { "tick", "player", "seq", "type", "structure", "slot" } },
            { "rally", new[] { "tick", "player", "seq", "type", "structure", "x", "y" } },
            { "fire", new[] { "tick", "player", "seq", "type", "structure", "x", "y" } },
            { "attack", new[] { "tick", "player", "seq", "type", "units", "target" } },
            { "hold", new[] { "tick", "player", "seq", "type", "units" } },
            { "guard", new[] { "tick", "player", "seq", "type", "units", "x", "y" } },
            { "patrol", new[] { "tick", "player", "seq", "type", "units", "x", "y" } },
            { "attackGround", new[] { "tick", "player", "seq", "type", "units", "x", "y" } },
            { "waypoint", new[] { "tick", "player", "seq", "type", "units", "order", "x", "y", "target" } },
            { "buyPower", new[] { "tick", "player", "seq", "type", "power" } },
            { "cast", new[] { "tick", "player", "seq", "type", "power", "x", "y", "units" } },
        };

        public static ReplayCheck RunReplay(JsonValue replay, MatchMap map, Dictionary<string, string> mapSources, AiFactory createAi)
        {
            ReplayHead file = ReadReplayHead(replay, map, mapSources);
            Session session = CreateSession(
                new SessionOptions { seed = file.seed, map = map, mapSources = mapSources, humanPlayer = file.humanPlayer, maxTicks = PLAY_MAX_TICKS },
                createAi);
            WorldState world = session.world;
            // The commands are checked after the session exists: their ranges need the world.
            Command[] commands = ReadCommands(file.commands, file.humanPlayer, file.endTick, world);
            int next = 0;
            while (world.tick < file.endTick)
            {
                // The match ended before the replay did: the final state cannot match.
                if (session.over) return Failed(world, new ReplayMismatch { tick = world.tick, expected = file.finalHash, actual = HashWorld(world) });
                while (next < commands.Length && commands[next].tick == world.tick)
                {
                    IssueCommand(world, commands[next]);
                    next += 1;
                }
                session.Step();
                if (world.tick % HASH_INTERVAL_TICKS == 0)
                {
                    // Integer division, exact here: the tick is a multiple of HASH_INTERVAL_TICKS, and
                    // tick <= endTick keeps the index below hashes.Length.
                    uint expected = file.hashes[world.tick / HASH_INTERVAL_TICKS - 1];
                    uint actual = HashWorld(world);
                    if (actual != expected) return Failed(world, new ReplayMismatch { tick = world.tick, expected = expected, actual = actual });
                }
            }
            uint finalHash = HashWorld(world);
            MatchResult result = session.over ? session.Result() : null;
            if (finalHash != file.finalHash)
            {
                return new ReplayCheck
                {
                    ok = false,
                    mismatch = new ReplayMismatch { tick = file.endTick, expected = file.finalHash, actual = finalHash },
                    finalHash = finalHash,
                    result = result,
                };
            }
            return new ReplayCheck { ok = SameResult(result, file.result), mismatch = null, finalHash = finalHash, result = result };
        }

        private static ReplayCheck Failed(WorldState world, ReplayMismatch mismatch)
        {
            return new ReplayCheck { ok = false, mismatch = mismatch, finalHash = HashWorld(world), result = null };
        }

        // ---------------------------------------------------------------- validation

        /// Every field except the content of the commands, which needs the world for its ranges.
        /// C#: the TS object literal of the result is written as statements in its field order, so the
        /// checks run in the same order (commands after the hash count, the hashes after commands).
        private static ReplayHead ReadReplayHead(JsonValue value, MatchMap map, Dictionary<string, string> mapSources)
        {
            JsonValue file = ExpectRecord(value, "replay", REPLAY_KEYS);
            if (!SameNumber(file.Get("format"), REPLAY_FORMAT))
            {
                throw Fail("replay.format", "expected " + REPLAY_FORMAT + ", got " + Describe(file.Get("format")));
            }
            long seed = ExpectInteger(file.Get("seed"), "replay.seed", 0, UINT32_MAX);
            JsonValue mapName = file.Get("mapName");
            if (mapName == null || mapName.kind != JsonKind.String)
            {
                throw Fail("replay.mapName", "expected a string, got " + Describe(mapName));
            }
            if (mapName.stringValue != map.name)
            {
                throw Fail("replay.mapName", "the replay is of map \"" + mapName.stringValue + "\", not of \"" + map.name + "\"");
            }
            Dictionary<string, string> sources = ReadSources(file.Get("mapSources"), mapSources);
            int players = map.players.Length;
            JsonValue humanValue = file.Get("humanPlayer");
            int? humanPlayer = humanValue != null && humanValue.kind == JsonKind.Null
                ? (int?)null
                : (int)ExpectInteger(humanValue, "replay.humanPlayer", 0, players - 1);
            int endTick = (int)ExpectInteger(file.Get("endTick"), "replay.endTick", 0, PLAY_MAX_TICKS);
            List<JsonValue> hashes = ExpectArray(file.Get("hashes"), "replay.hashes");
            // TS: Math.floor(endTick / HASH_INTERVAL_TICKS); both sides are never negative, so the
            // integer division (truncation) is the floor.
            int hashCount = endTick / HASH_INTERVAL_TICKS;
            if (hashes.Count != hashCount)
            {
                throw Fail("replay.hashes", "expected " + hashCount + " hashes (one per " + HASH_INTERVAL_TICKS + " ticks up to " + endTick + "), got " + hashes.Count);
            }
            List<JsonValue> commands = ExpectArray(file.Get("commands"), "replay.commands");
            uint[] hashValues = new uint[hashes.Count];
            for (int k = 0; k < hashes.Count; k++)
            {
                hashValues[k] = (uint)ExpectInteger(hashes[k], "replay.hashes[" + k + "]", 0, UINT32_MAX);
            }
            uint finalHash = (uint)ExpectInteger(file.Get("finalHash"), "replay.finalHash", 0, UINT32_MAX);
            JsonValue resultValue = file.Get("result");
            MatchResult result = resultValue != null && resultValue.kind == JsonKind.Null ? null : ReadResult(resultValue, players);
            return new ReplayHead
            {
                format = REPLAY_FORMAT,
                seed = seed,
                mapName = mapName.stringValue,
                mapSources = sources,
                humanPlayer = humanPlayer,
                commands = commands,
                endTick = endTick,
                hashes = hashValues,
                finalHash = finalHash,
                result = result,
            };
        }

        /// The replay's map sources; they must equal those of the map it runs on.
        private static Dictionary<string, string> ReadSources(JsonValue value, Dictionary<string, string> expected)
        {
            string[] files = SourceFileOrder(expected); // TS: Object.keys(expected)
            JsonValue sources = ExpectRecord(value, "replay.mapSources", files);
            foreach (string file in files)
            {
                string path = "replay.mapSources[\"" + file + "\"]";
                JsonValue source = sources.Get(file);
                if (source == null || source.kind != JsonKind.String) throw Fail(path, "expected a string, got " + Describe(source));
                if (source.stringValue != expected[file]) throw Fail(path, "the replay was made on another version of the map");
            }
            // TS: { ...sources }, a copy. Filled in the order of files; lookups only.
            Dictionary<string, string> copy = new Dictionary<string, string>();
            foreach (string file in files)
            {
                copy[file] = sources.Get(file).stringValue;
            }
            return copy;
        }

        /// C# only: stands for TS Object.keys(expected) on a Dictionary, whose order C# does not fix
        /// (decision 22). First the entries of MAP_SOURCE_FILES that are keys of expected, in that
        /// order; then every other key, sorted ordinal. The Dictionary is enumerated only to collect
        /// those other keys, which are sorted after, so the result does not depend on its order.
        /// For every map that ReadMapSources gives, this is the key order of the TS object.
        private static string[] SourceFileOrder(Dictionary<string, string> expected)
        {
            List<string> order = new List<string>();
            foreach (string file in MapFileModule.MAP_SOURCE_FILES)
            {
                if (expected.ContainsKey(file)) order.Add(file);
            }
            List<string> others = new List<string>();
            foreach (string key in expected.Keys)
            {
                if (!Js.Includes(MapFileModule.MAP_SOURCE_FILES, key)) others.Add(key);
            }
            Js.StableSort(others, string.CompareOrdinal);
            order.AddRange(others);
            return order.ToArray();
        }

        /// C#: the TS object literal is written as statements in its field order (seed, ticks, winner,
        /// finalHash, players); per player, defeated is checked before credits.
        private static MatchResult ReadResult(JsonValue value, int players)
        {
            JsonValue result = ExpectRecord(value, "replay.result", RESULT_KEYS);
            JsonValue reason = result.Get("reason");
            if (reason == null || reason.kind != JsonKind.String || !Js.Includes(RESULT_REASONS, reason.stringValue))
            {
                throw Fail("replay.result.reason", "expected one of " + string.Join(", ", RESULT_REASONS) + ", got " + Describe(reason));
            }
            List<JsonValue> list = ExpectArray(result.Get("players"), "replay.result.players");
            if (list.Count != players) throw Fail("replay.result.players", "expected " + players + " entries, got " + list.Count);
            uint seed = (uint)ExpectInteger(result.Get("seed"), "replay.result.seed", 0, UINT32_MAX);
            int ticks = (int)ExpectInteger(result.Get("ticks"), "replay.result.ticks", 0, PLAY_MAX_TICKS);
            JsonValue winnerValue = result.Get("winner");
            int? winner = winnerValue != null && winnerValue.kind == JsonKind.Null
                ? (int?)null
                : (int)ExpectInteger(winnerValue, "replay.result.winner", 0, players - 1);
            uint finalHash = (uint)ExpectInteger(result.Get("finalHash"), "replay.result.finalHash", 0, UINT32_MAX);
            MatchPlayerSummary[] summaries = new MatchPlayerSummary[list.Count];
            for (int p = 0; p < list.Count; p++)
            {
                string path = "replay.result.players[" + p + "]";
                JsonValue player = ExpectRecord(list[p], path, RESULT_PLAYER_KEYS);
                JsonValue defeated = player.Get("defeated");
                if (defeated == null || defeated.kind != JsonKind.Bool)
                {
                    throw Fail(path + ".defeated", "expected a boolean, got " + Describe(defeated));
                }
                int credits = (int)ExpectInteger(player.Get("credits"), path + ".credits", 0, INT32_MAX);
                int units = (int)ExpectInteger(player.Get("units"), path + ".units", 0, INT32_MAX);
                int structures = (int)ExpectInteger(player.Get("structures"), path + ".structures", 0, INT32_MAX);
                summaries[p] = new MatchPlayerSummary { credits = credits, units = units, structures = structures, defeated = defeated.boolValue };
            }
            return new MatchResult
            {
                seed = seed,
                ticks = ticks,
                winner = winner,
                reason = reason.stringValue,
                finalHash = finalHash,
                players = summaries,
            };
        }

        /// The commands, checked against the world they will run in: seq = position, the human player's,
        /// ticks not decreasing and below endTick, and every argument in the range issueCommand takes.
        /// C#: TS values.map with a captured `let lastTick`: a for loop with the local before it.
        private static Command[] ReadCommands(List<JsonValue> values, int? humanPlayer, int endTick, WorldState world)
        {
            int lastTick = 0;
            Command[] result = new Command[values.Count];
            for (int k = 0; k < values.Count; k++)
            {
                string path = "replay.commands[" + k + "]";
                JsonValue type = ExpectRecord(values[k], path, null).Get("type");
                if (type == null || type.kind != JsonKind.String || !COMMAND_KEYS.ContainsKey(type.stringValue))
                {
                    throw Fail(
                        path + ".type",
                        "expected move, attackMove, stop, build, train, cancel, capture, rally, fire, attack, hold, guard, patrol, attackGround, waypoint, buyPower or cast, got "
                        + Describe(type));
                }
                JsonValue command = ExpectRecord(values[k], path, COMMAND_KEYS[type.stringValue]);
                // endTick 0 gives the range [0, -1]: every tick fails, as in the TS.
                int tick = (int)ExpectInteger(command.Get("tick"), path + ".tick", lastTick, endTick - 1);
                lastTick = tick;
                if (!SameNumber(command.Get("seq"), k))
                {
                    throw Fail(path + ".seq", "expected " + k + " (the position in the list), got " + Describe(command.Get("seq")));
                }
                if (humanPlayer == null || !SameNumber(command.Get("player"), humanPlayer.Value))
                {
                    // TS: String(humanPlayer) gives "null" for null.
                    string human = humanPlayer == null ? "null" : humanPlayer.Value.ToString();
                    throw Fail(path + ".player", "expected the human player " + human + ", got " + Describe(command.Get("player")));
                }
                result[k] = ReadCommandBody(command, path, new CommandHead { tick = tick, player = humanPlayer.Value, seq = k }, world);
            }
            return result;
        }

        /// C#: each TS literal `{ ...head, type, ... }` is a new Command; the object initializer runs in
        /// text order, so the first bad field throws, as in the TS. Unused fields stay 0 or null.
        private static Command ReadCommandBody(JsonValue command, string path, CommandHead head, WorldState world)
        {
            int width = world.config.map.width;
            int height = world.config.map.height;
            int lastType = world.config.unitTypes.Length - 1;
            string commandType = command.Get("type").stringValue;
            switch (commandType)
            {
                case "build":
                    return new Command
                    {
                        tick = head.tick,
                        player = head.player,
                        seq = head.seq,
                        type = "build",
                        typeIndex = (int)ExpectInteger(command.Get("typeIndex"), path + ".typeIndex", 0, lastType),
                        tileX = (int)ExpectInteger(command.Get("tileX"), path + ".tileX", 0, width - 1),
                        tileY = (int)ExpectInteger(command.Get("tileY"), path + ".tileY", 0, height - 1),
                    };
                case "train":
                    return new Command
                    {
                        tick = head.tick,
                        player = head.player,
                        seq = head.seq,
                        type = "train",
                        structure = (int)ExpectInteger(command.Get("structure"), path + ".structure", 0, world.capacity - 1),
                        typeIndex = (int)ExpectInteger(command.Get("typeIndex"), path + ".typeIndex", 0, lastType + (world.config.upgrades?.Length ?? 0)),
                    };
                case "cancel":
                    return new Command
                    {
                        tick = head.tick,
                        player = head.player,
                        seq = head.seq,
                        type = "cancel",
                        structure = (int)ExpectInteger(command.Get("structure"), path + ".structure", 0, world.capacity - 1),
                        slot = (int)ExpectInteger(command.Get("slot"), path + ".slot", 0, QUEUE_LIMIT - 1),
                    };
                case "fire":
                    return new Command
                    {
                        tick = head.tick,
                        player = head.player,
                        seq = head.seq,
                        type = "fire",
                        structure = (int)ExpectInteger(command.Get("structure"), path + ".structure", 0, world.capacity - 1),
                        x = (int)ExpectInteger(command.Get("x"), path + ".x", 0, (width << FP_SHIFT) - 1),
                        y = (int)ExpectInteger(command.Get("y"), path + ".y", 0, (height << FP_SHIFT) - 1),
                    };
                case "capture":
                    return new Command
                    {
                        tick = head.tick,
                        player = head.player,
                        seq = head.seq,
                        type = "capture",
                        units = ReadUnits(command.Get("units"), path + ".units", world.capacity),
                        point = (int)ExpectInteger(command.Get("point"), path + ".point", 0, world.pointCount - 1),
                    };
                case "rally":
                    return new Command
                    {
                        tick = head.tick,
                        player = head.player,
                        seq = head.seq,
                        type = "rally",
                        structure = (int)ExpectInteger(command.Get("structure"), path + ".structure", 0, world.capacity - 1),
                        x = (int)ExpectInteger(command.Get("x"), path + ".x", 0, (width << FP_SHIFT) - 1),
                        y = (int)ExpectInteger(command.Get("y"), path + ".y", 0, (height << FP_SHIFT) - 1),
                    };
                case "attack":
                    return new Command
                    {
                        tick = head.tick,
                        player = head.player,
                        seq = head.seq,
                        type = "attack",
                        units = ReadUnits(command.Get("units"), path + ".units", world.capacity),
                        target = (int)ExpectInteger(command.Get("target"), path + ".target", 0, world.capacity - 1),
                    };
                case "hold":
                    return new Command { tick = head.tick, player = head.player, seq = head.seq, type = "hold", units = ReadUnits(command.Get("units"), path + ".units", world.capacity) };
                case "guard":
                case "patrol":
                case "attackGround":
                    return new Command
                    {
                        tick = head.tick,
                        player = head.player,
                        seq = head.seq,
                        type = commandType,
                        units = ReadUnits(command.Get("units"), path + ".units", world.capacity),
                        x = (int)ExpectInteger(command.Get("x"), path + ".x", 0, (width << FP_SHIFT) - 1),
                        y = (int)ExpectInteger(command.Get("y"), path + ".y", 0, (height << FP_SHIFT) - 1),
                    };
                case "waypoint":
                    return ReadWaypoint(command, path, head, world);
                case "buyPower":
                    return new Command
                    {
                        tick = head.tick,
                        player = head.player,
                        seq = head.seq,
                        type = "buyPower",
                        power = (int)ExpectInteger(command.Get("power"), path + ".power", 0, (world.config.powers?.Length ?? 0) - 1),
                    };
                case "cast":
                    return new Command
                    {
                        tick = head.tick,
                        player = head.player,
                        seq = head.seq,
                        type = "cast",
                        power = (int)ExpectInteger(command.Get("power"), path + ".power", 0, (world.config.powers?.Length ?? 0) - 1),
                        x = (int)ExpectInteger(command.Get("x"), path + ".x", 0, (width << FP_SHIFT) - 1),
                        y = (int)ExpectInteger(command.Get("y"), path + ".y", 0, (height << FP_SHIFT) - 1),
                        units = ReadUnits(command.Get("units"), path + ".units", world.capacity),
                    };
                case "stop":
                    return new Command
                    {
                        tick = head.tick,
                        player = head.player,
                        seq = head.seq,
                        type = "stop",
                        units = ReadUnits(command.Get("units"), path + ".units", world.capacity),
                        x = (int)ExpectInteger(command.Get("x"), path + ".x", 0, 0),
                        y = (int)ExpectInteger(command.Get("y"), path + ".y", 0, 0),
                    };
                default:
                    // width and height are at most MAX_MAP_SIDE (4096): the shift stays in the int range.
                    return new Command
                    {
                        tick = head.tick,
                        player = head.player,
                        seq = head.seq,
                        type = commandType == "move" ? "move" : "attackMove",
                        units = ReadUnits(command.Get("units"), path + ".units", world.capacity),
                        x = (int)ExpectInteger(command.Get("x"), path + ".x", 0, (width << FP_SHIFT) - 1),
                        y = (int)ExpectInteger(command.Get("y"), path + ".y", 0, (height << FP_SHIFT) - 1),
                    };
            }
        }

        /// As the simulation checks it: a point for a move or attack-move, an entity for an attack, a capture point for a capture.
        private static Command ReadWaypoint(JsonValue command, string path, CommandHead head, WorldState world)
        {
            int width = world.config.map.width;
            int height = world.config.map.height;
            int order = (int)ExpectInteger(command.Get("order"), path + ".order", WAYPOINT_MOVE, WAYPOINT_CAPTURE);
            bool pointOrder = order == WAYPOINT_MOVE || order == WAYPOINT_ATTACK_MOVE;
            int lastTarget = pointOrder ? 0 : order == WAYPOINT_ATTACK ? world.capacity - 1 : world.pointCount - 1;
            return new Command
            {
                tick = head.tick,
                player = head.player,
                seq = head.seq,
                type = "waypoint",
                units = ReadUnits(command.Get("units"), path + ".units", world.capacity),
                order = order,
                x = (int)ExpectInteger(command.Get("x"), path + ".x", 0, pointOrder ? (width << FP_SHIFT) - 1 : 0),
                y = (int)ExpectInteger(command.Get("y"), path + ".y", 0, pointOrder ? (height << FP_SHIFT) - 1 : 0),
                target = (int)ExpectInteger(command.Get("target"), path + ".target", 0, lastTarget),
            };
        }

        /// A non-empty list of distinct entity indices. The order is kept (IssueCommand sorts its own copy).
        private static int[] ReadUnits(JsonValue value, string path, int capacity)
        {
            List<JsonValue> list = ExpectArray(value, path);
            if (list.Count == 0) throw Fail(path, "expected at least one unit");
            byte[] seen = new byte[capacity]; // TS: new Uint8Array(capacity)
            int[] result = new int[list.Count];
            for (int k = 0; k < list.Count; k++)
            {
                int index = (int)ExpectInteger(list[k], path + "[" + k + "]", 0, capacity - 1);
                if (seen[index] == 1) throw Fail(path + "[" + k + "]", "entity " + index + " is listed twice");
                seen[index] = 1;
                result[k] = index;
            }
            return result;
        }

        private static bool SameResult(MatchResult a, MatchResult b)
        {
            // TS: a === b when a side is null: true only when both are null.
            if (a == null || b == null) return a == null && b == null;
            if (!(a.seed == b.seed
                && a.ticks == b.ticks
                && a.winner == b.winner // int?: null == null is true, as TS null === null
                && a.reason == b.reason
                && a.finalHash == b.finalHash
                && a.players.Length == b.players.Length))
            {
                return false;
            }
            // TS: a.players.every(...)
            for (int p = 0; p < a.players.Length; p++)
            {
                MatchPlayerSummary player = a.players[p];
                MatchPlayerSummary other = b.players[p];
                if (!(player.credits == other.credits
                    && player.units == other.units
                    && player.structures == other.structures
                    && player.defeated == other.defeated))
                {
                    return false;
                }
            }
            return true;
        }

        /// TS: fail(...): never. The caller writes `throw Fail(...)`.
        private static SimException Fail(string path, string message)
        {
            return new SimException("invalid replay at " + path + ": " + message);
        }

        /// Text for an error message only. C#: a string is quoted without the escapes of JSON.stringify,
        /// and a number is its text as written (TS String(value)).
        private static string Describe(JsonValue value)
        {
            if (value == null) return "undefined";
            if (value.kind == JsonKind.Null) return "null";
            if (value.kind == JsonKind.Array) return "an array";
            if (value.kind == JsonKind.String) return value.stringValue.Length > 40 ? "a long string" : "\"" + value.stringValue + "\"";
            if (value.kind == JsonKind.Number) return value.numberText;
            if (value.kind == JsonKind.Bool) return value.boolValue ? "true" : "false";
            return "object";
        }

        /// A plain object; with `keys`, exactly those keys.
        private static JsonValue ExpectRecord(JsonValue value, string path, string[] keys)
        {
            if (value == null || value.kind != JsonKind.Object) throw Fail(path, "expected an object, got " + Describe(value));
            JsonValue record = value;
            if (keys == null) return record;
            foreach (string key in record.keys)
            {
                if (!Js.Includes(keys, key)) throw Fail(path, "unknown key \"" + key + "\"");
            }
            foreach (string key in keys)
            {
                if (!record.Has(key)) throw Fail(path, "missing key \"" + key + "\"");
            }
            return record;
        }

        private static List<JsonValue> ExpectArray(JsonValue value, string path)
        {
            if (value == null || value.kind != JsonKind.Array) throw Fail(path, "expected an array, got " + Describe(value));
            return value.items;
        }

        /// TS checks Number.isInteger, with no safe-integer bound. Callers cast the result to int or uint
        /// after the range check. min > max makes every value fail, as in the TS.
        private static long ExpectInteger(JsonValue value, string path, long min, long max)
        {
            if (value == null || value.kind != JsonKind.Number || !value.isInteger)
            {
                throw Fail(path, "expected an integer, got " + Describe(value));
            }
            if (value.intValue < min || value.intValue > max)
            {
                throw Fail(path, "expected a value in [" + min + ", " + max + "], got " + value.numberText);
            }
            return value.intValue;
        }

        /// C# only: TS `value === expected` on an unknown JSON value and a number.
        private static bool SameNumber(JsonValue value, long expected)
        {
            return value != null && value.kind == JsonKind.Number && value.isInteger && value.intValue == expected;
        }
    }

    /// TS: ReplayCheck (exported).
    public sealed class ReplayCheck
    {
        public bool ok;
        /// The first hash that differs; tick = endTick for the final hash. null = no hash differs.
        public ReplayMismatch mismatch;
        public uint finalHash; // HashWorld
        public MatchResult result; // null while the match runs at endTick (and in every early failure)
    }

    /// TS: NonNullable<ReplayCheck['mismatch']>, the inline type { tick; expected; actual }.
    public sealed class ReplayMismatch
    {
        public int tick; // world tick, in [0, PLAY_MAX_TICKS]
        public uint expected; // hash from the file, checked in [0, UINT32_MAX]
        public uint actual; // HashWorld result
    }

    /// TS: ReplayHead = Omit<ReplayFile, 'commands'> & { commands: readonly unknown[] } (not exported; private signatures only).
    internal sealed class ReplayHead
    {
        public int format; // always REPLAY_FORMAT
        public long seed; // checked in [0, UINT32_MAX]
        public string mapName;
        public Dictionary<string, string> mapSources; // a copy; lookups only
        public int? humanPlayer; // player index or null (watch mode)
        public List<JsonValue> commands; // still unchecked JSON values: their ranges need the world
        public int endTick; // in [0, PLAY_MAX_TICKS]
        public uint[] hashes; // endTick / HASH_INTERVAL_TICKS hashes
        public uint finalHash;
        public MatchResult result; // null when the match was not over at endTick
    }

    /// TS: CommandHead = { tick; player; seq } (not exported).
    internal sealed class CommandHead
    {
        public int tick; // in [0, endTick - 1]
        public int player; // the human player
        public int seq; // = position k in the command list
    }
}
