// Port of src/play/session.ts (docs/unity/port-conventions.md).
// A match with an optional human player (play-spec section 6): the match of src/match/match.ts,
// plus entity serials (the simulation's), the interval hashes and the human player's commands for the replay.
// No clock, no randomness and no floating-point value: the session is as deterministic as the
// simulation. The computer players come from the factory the caller passes; this file never
// imports src/ai.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using Rts.Matches;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.HashModule;
using static Rts.Sim.CommandsModule;
using static Rts.Data.MatchDataModule;
using static Rts.Matches.MatchModule;
using static Rts.Play.ProtocolModule;

namespace Rts.Play
{
    public static class SessionModule
    {
        /// The snapshot stores type indices in 8 bits and entity indices in 16 bits.
        private const int MAX_TYPES = 255;
        private const int MAX_CAPACITY = 65535;
        private const long UINT32_MAX = 0xffffffffL; // above the int range: long (bound of EntityRef.serial)

        public static Session CreateSession(SessionOptions options, AiFactory createAi)
        {
            long seed = options.seed;
            MatchMap map = options.map;
            Dictionary<string, string> mapSources = options.mapSources;
            int? humanPlayer = options.humanPlayer;
            long maxTicks = options.maxTicks;
            string[] factions = options.factions ?? (humanPlayer == null ? OraclePairing(seed) : null);
            if (humanPlayer != null) RequireInteger(humanPlayer.Value, 0, map.players.Length - 1, "session humanPlayer");
            if (MATCH_UNIT_TYPES.Length > MAX_TYPES)
            {
                throw new SimException("session: the match data has " + MATCH_UNIT_TYPES.Length + " types; a snapshot holds at most " + MAX_TYPES);
            }
            Dictionary<string, string> sources = CopySources(mapSources);
            // The human player's slot gets a player that never acts, so that createMatch keeps its call
            // sequence: with humanPlayer null the session is exactly the match of createMatch.
            // C#: int == int? is false when humanPlayer is null, as `===` against null in JS.
            AiFactory playerFactory = ai => ai.player == humanPlayer ? IdlePlayer(ai.player) : createAi(ai);
            Match match = CreateMatch(new MatchOptions { seed = seed, map = map, maxTicks = maxTicks, resourcePercent = options.resourcePercent, factions = factions, superweapons = options.superweapons }, playerFactory);
            WorldState world = match.world;
            if (world.capacity > MAX_CAPACITY)
            {
                throw new SimException("session: world capacity " + world.capacity + " is above " + MAX_CAPACITY + "; a snapshot holds 16-bit entity indices");
            }
            return new Session(seed, map, sources, humanPlayer, match);
        }

        private static AiPlayer IdlePlayer(int player)
        {
            return new AiPlayer { player = player, Think = world => { } };
        }


        /// TS: Object.entries(sources). The Dictionary has no JS key order; the copy is again a lookup-only
        /// Dictionary, so only which bad key an error names can differ (play decision 22).
        private static Dictionary<string, string> CopySources(Dictionary<string, string> sources)
        {
            // TS: typeof sources !== 'object' || sources === null
            if (sources == null) throw new SimException("session mapSources must be an object");
            Dictionary<string, string> copy = new Dictionary<string, string>();
            foreach (KeyValuePair<string, string> entry in sources)
            {
                string file = entry.Key;
                string hash = entry.Value;
                // TS: typeof hash !== 'string'
                if (hash == null) throw new SimException("session mapSources[\"" + file + "\"] must be a string");
                copy[file] = hash;
            }
            return copy;
        }

        /// TS: `{ ...command }` for build and train; a unit command also gets a copy of its units.
        internal static Command CopyCommand(Command command)
        {
            Command copy = new Command
            {
                tick = command.tick,
                player = command.player,
                seq = command.seq,
                type = command.type,
                units = command.units,
                x = command.x,
                y = command.y,
                typeIndex = command.typeIndex,
                tileX = command.tileX,
                tileY = command.tileY,
                structure = command.structure,
                point = command.point,
                slot = command.slot,
                target = command.target,
                order = command.order,
                power = command.power,
            };
            if (command.type == "build" || command.type == "train" || command.type == "cancel" || command.type == "rally" || command.type == "fire" || command.type == "buyPower") return copy;
            copy.units = Js.Copy(command.units);
            return copy;
        }

        // ---------------------------------------------------------------- intent validation

        /// Throws on an intent that no well-behaved page can send. Staleness is not checked here.
        internal static void ValidateIntent(WorldState world, PlayerIntent intent)
        {
            // TS: typeof intent !== 'object' || intent === null
            if (intent == null) throw new SimException("intent must be an object");
            int width = world.config.map.width;
            int height = world.config.map.height;
            switch (intent.type)
            {
                case "move":
                case "attackMove":
                    ValidateUnitRefs(world, intent.units);
                    // (width << FP_SHIFT) is at most 4096 << 10 = 2^22: int.
                    RequireInteger(intent.x, 0, (width << FP_SHIFT) - 1, "intent.x");
                    RequireInteger(intent.y, 0, (height << FP_SHIFT) - 1, "intent.y");
                    return;
                case "stop":
                    ValidateUnitRefs(world, intent.units);
                    return;
                case "build":
                    RequireInteger(intent.typeIndex, 0, world.config.unitTypes.Length - 1, "intent.typeIndex");
                    RequireInteger(intent.tileX, 0, width - 1, "intent.tileX");
                    RequireInteger(intent.tileY, 0, height - 1, "intent.tileY");
                    return;
                case "train":
                    ValidateRef(world, intent.structure, "intent.structure");
                    // From unitTypes.length on: the research of an upgrade (section 3.3).
                    RequireInteger(intent.typeIndex, 0, world.config.unitTypes.Length + (world.config.upgrades?.Length ?? 0) - 1, "intent.typeIndex");
                    return;
                case "cancel":
                    ValidateRef(world, intent.structure, "intent.structure");
                    RequireInteger(intent.slot, 0, QUEUE_LIMIT - 1, "intent.slot");
                    return;
                case "capture":
                    ValidateUnitRefs(world, intent.units);
                    RequireInteger(intent.point, 0, world.pointCount - 1, "intent.point");
                    return;
                case "rally":
                case "fire":
                    ValidateRef(world, intent.structure, "intent.structure");
                    RequireInteger(intent.x, 0, (width << FP_SHIFT) - 1, "intent.x");
                    RequireInteger(intent.y, 0, (height << FP_SHIFT) - 1, "intent.y");
                    return;
                case "attack":
                    ValidateUnitRefs(world, intent.units);
                    ValidateRef(world, intent.target, "intent.target");
                    return;
                case "hold":
                    ValidateUnitRefs(world, intent.units);
                    return;
                case "buyPower":
                    RequireInteger(intent.power, 0, (world.config.powers?.Length ?? 0) - 1, "intent.power");
                    return;
                case "cast":
                    RequireInteger(intent.power, 0, (world.config.powers?.Length ?? 0) - 1, "intent.power");
                    RequireInteger(intent.x, 0, (width << FP_SHIFT) - 1, "intent.x");
                    RequireInteger(intent.y, 0, (height << FP_SHIFT) - 1, "intent.y");
                    ValidateUnitRefs(world, intent.units);
                    return;
                case "guard":
                case "patrol":
                case "attackGround":
                    ValidateUnitRefs(world, intent.units);
                    RequireInteger(intent.x, 0, (width << FP_SHIFT) - 1, "intent.x");
                    RequireInteger(intent.y, 0, (height << FP_SHIFT) - 1, "intent.y");
                    return;
                case "waypoint":
                    ValidateWaypoint(world, intent);
                    return;
                default:
                    // TS: String(type); a C# null stands for a missing type (JS undefined).
                    throw new SimException(
                        "intent.type must be move, attackMove, stop, build, train, cancel, capture, rally, fire, attack, hold, guard, patrol, attackGround, waypoint, buyPower or cast, got "
                        + (intent.type ?? "undefined"));
            }
        }

        /// A move or attack-move names a point (no target, point -1); an attack a ref (x = y = 0, point -1); a capture a point (x = y = 0, no target).
        private static void ValidateWaypoint(WorldState world, PlayerIntent intent)
        {
            int width = world.config.map.width;
            int height = world.config.map.height;
            ValidateUnitRefs(world, intent.units);
            RequireInteger(intent.order, WAYPOINT_MOVE, WAYPOINT_CAPTURE, "intent.order");
            int order = intent.order;
            bool pointOrder = order == WAYPOINT_MOVE || order == WAYPOINT_ATTACK_MOVE;
            RequireInteger(intent.x, 0, pointOrder ? (width << FP_SHIFT) - 1 : 0, "intent.x");
            RequireInteger(intent.y, 0, pointOrder ? (height << FP_SHIFT) - 1 : 0, "intent.y");
            if (order == WAYPOINT_ATTACK) ValidateRef(world, intent.target, "intent.target");
            else if (intent.target != null) throw new SimException("intent.target must be null unless the order is an attack");
            if (order == WAYPOINT_CAPTURE) RequireInteger(intent.point, 0, world.pointCount - 1, "intent.point");
            else RequireInteger(intent.point, -1, -1, "intent.point");
        }

        private static void ValidateUnitRefs(WorldState world, EntityRef[] units)
        {
            // TS: !Array.isArray(units)
            if (units == null) throw new SimException("intent.units must be an array of entity refs");
            byte[] seen = new byte[world.capacity];
            // An index loop, not forEach: a hole of a sparse array must fail as a missing ref.
            // C#: a null element plays the hole and throws in ValidateRef.
            for (int k = 0; k < units.Length; k++)
            {
                EntityRef ref_ = units[k]; // ref_: TS `ref` (C# keyword)
                ValidateRef(world, ref_, "intent.units[" + k + "]");
                if (seen[ref_.id] == 1) throw new SimException("intent.units lists entity " + ref_.id + " twice");
                seen[ref_.id] = 1;
            }
        }

        private static void ValidateRef(WorldState world, EntityRef ref_, string label)
        {
            // TS: typeof ref !== 'object' || ref === null
            if (ref_ == null) throw new SimException(label + " must be an entity ref { id, serial }");
            RequireInteger(ref_.id, 0, world.capacity - 1, label + ".id");
            // The uint serial widens to long; only a serial of 0 can fail.
            RequireInteger(ref_.serial, 1, UINT32_MAX, label + ".serial");
        }

        /// JS: typeof and Number.isInteger are always true for a typed integer; only the range check is left.
        private static void RequireInteger(long value, long min, long max, string label)
        {
            if (value < min || value > max)
            {
                throw new SimException(label + " must be an integer in [" + min + ", " + max + "], got " + value);
            }
        }
    }

    public sealed class SessionOptions
    {
        public long seed; // CreateMatch checks [0, UINT32_MAX]; long as MatchOptions.seed (conventions 10.2)
        public MatchMap map;
        public Dictionary<string, string> mapSources; // TS Readonly<Record<string, string>>; the type MapFileModule.ReadMapSources returns; lookup only
        public int? humanPlayer; // player index, or null = no human (the session is then exactly CreateMatch)
        public long maxTicks; // CreateMatch checks [1, MAX_SAFE_INTEGER]; long as MatchOptions.maxTicks
        /// The setting "Resources per deposit"; null = 100. The replay file does not carry it yet.
        public int? resourcePercent;
        /// The faction id of each player (MatchModule). Null: a watched session (no human player)
        /// plays OraclePairing(seed), so watching seed 4 is the oracle match; a played one every player "usa".
        /// The replay file does not carry it yet.
        public string[] factions;
        /// The match option `superweapons` (milestone-1 section 3.6); null = on. The replay file does not carry it yet.
        public bool? superweapons;
    }

    /// TS: the object literal of createSession; its closures become methods, the captured state becomes private fields.
    public sealed class Session
    {
        public readonly WorldState world;
        public readonly int? humanPlayer;
        public bool over { get { return match.over; } } // TS: getter over match.over (a live read)
        /// Per entity index (length world.capacity): how many entities have used the index. 0 = never used.
        /// The simulation's VisionModule.EntitySerials.
        public readonly uint[] serial; // TS Uint32Array

        private readonly long seed; // the options seed as given, for the replay
        private readonly MatchMap map;
        private readonly Dictionary<string, string> sources; // CopySources of options.mapSources
        private readonly Match match;
        private readonly List<uint> hashes; // TS number[]: HashWorld after every HASH_INTERVAL_TICKS ticks
        private readonly List<Command> commands; // TS AnyCommand[]: copies, in submit order; seq = index
        /// hashWorld before the first command scheduled for the current tick. hashWorld covers the
        /// pending commands, and a replay leaves out the commands that have not run yet, so its final
        /// hash must be the hash of the world without them. null before the first.
        private TickHash hashBeforeWaiting; // TS { tick, hash } | null

        internal Session(long seed, MatchMap map, Dictionary<string, string> sources, int? humanPlayer, Match match)
        {
            this.world = match.world;
            this.humanPlayer = humanPlayer;
            this.seed = seed;
            this.map = map;
            this.sources = sources;
            this.match = match;
            serial = VisionModule.EntitySerials(world);
            hashes = new List<uint>();
            commands = new List<Command>();
            hashBeforeWaiting = null;
        }

        /// Schedules the intent as a command for the tick of the next step. false = nothing was scheduled.
        public bool Submit(PlayerIntent intent)
        {
            if (humanPlayer == null) throw new SimException("submit: this session has no human player");
            if (match.over) throw new SimException("submit: the match is over at tick " + world.tick);
            SessionModule.ValidateIntent(world, intent);
            Command command = ToCommand(intent, humanPlayer.Value);
            if (command == null) return false;
            // The hash comes before IssueCommand: it is the world without this tick's waiting commands.
            if (hashBeforeWaiting == null || hashBeforeWaiting.tick != world.tick) hashBeforeWaiting = new TickHash { tick = world.tick, hash = HashWorld(world) };
            IssueCommand(world, command);
            commands.Add(SessionModule.CopyCommand(command));
            return true;
        }

        /// The command of a validated intent, with its stale refs dropped; null when nothing is left to order.
        private Command ToCommand(PlayerIntent intent, int player)
        {
            int tick = world.tick;
            int seq = commands.Count;
            switch (intent.type)
            {
                case "move":
                case "attackMove":
                {
                    int[] units = LiveUnitsOf(intent.units, player);
                    return units.Length == 0 ? null : new Command { tick = tick, player = player, seq = seq, type = intent.type, units = units, x = intent.x, y = intent.y };
                }
                case "stop":
                {
                    int[] units = LiveUnitsOf(intent.units, player);
                    return units.Length == 0 ? null : new Command { tick = tick, player = player, seq = seq, type = "stop", units = units, x = 0, y = 0 };
                }
                case "build":
                    return new Command { tick = tick, player = player, seq = seq, type = "build", typeIndex = intent.typeIndex, tileX = intent.tileX, tileY = intent.tileY };
                case "train":
                    if (!IsCurrent(intent.structure)) return null;
                    return new Command { tick = tick, player = player, seq = seq, type = "train", structure = intent.structure.id, typeIndex = intent.typeIndex };
                case "cancel":
                    if (!IsCurrent(intent.structure)) return null;
                    return new Command { tick = tick, player = player, seq = seq, type = "cancel", structure = intent.structure.id, slot = intent.slot };
                case "capture":
                {
                    int[] units = LiveUnitsOf(intent.units, player);
                    return units.Length == 0 ? null : new Command { tick = tick, player = player, seq = seq, type = "capture", units = units, point = intent.point };
                }
                case "rally":
                    if (!IsCurrent(intent.structure)) return null;
                    return new Command { tick = tick, player = player, seq = seq, type = "rally", structure = intent.structure.id, x = intent.x, y = intent.y };
                case "fire":
                    if (!IsCurrent(intent.structure)) return null;
                    return new Command { tick = tick, player = player, seq = seq, type = "fire", structure = intent.structure.id, x = intent.x, y = intent.y };
                case "buyPower":
                    return new Command { tick = tick, player = player, seq = seq, type = "buyPower", power = intent.power };
                case "cast":
                    return new Command { tick = tick, player = player, seq = seq, type = "cast", power = intent.power, x = intent.x, y = intent.y, units = LiveUnitsOf(intent.units, player) };
                case "attack":
                {
                    int[] units = LiveUnitsOf(intent.units, player);
                    return units.Length == 0 || !IsCurrent(intent.target) ? null : new Command { tick = tick, player = player, seq = seq, type = "attack", units = units, target = intent.target.id };
                }
                case "hold":
                {
                    int[] units = LiveUnitsOf(intent.units, player);
                    return units.Length == 0 ? null : new Command { tick = tick, player = player, seq = seq, type = "hold", units = units };
                }
                case "guard":
                case "patrol":
                case "attackGround":
                {
                    int[] units = LiveUnitsOf(intent.units, player);
                    return units.Length == 0 ? null : new Command { tick = tick, player = player, seq = seq, type = intent.type, units = units, x = intent.x, y = intent.y };
                }
                case "waypoint":
                {
                    int[] units = LiveUnitsOf(intent.units, player);
                    if (units.Length == 0) return null;
                    if (intent.order == WAYPOINT_ATTACK)
                    {
                        if (intent.target == null || !IsCurrent(intent.target)) return null;
                        return new Command { tick = tick, player = player, seq = seq, type = "waypoint", units = units, order = intent.order, x = 0, y = 0, target = intent.target.id };
                    }
                    int target = intent.order == WAYPOINT_CAPTURE ? intent.point : 0;
                    return new Command { tick = tick, player = player, seq = seq, type = "waypoint", units = units, order = intent.order, x = intent.x, y = intent.y, target = target };
                }
                default:
                    // Unreachable after ValidateIntent; the TS switch has no default.
                    throw new SimException("session: intent.type " + (intent.type ?? "undefined") + " has no command");
            }
        }

        /// Entity indices of the refs that still name a live unit (not a structure) of the player.
        private int[] LiveUnitsOf(EntityRef[] refs, int player)
        {
            List<int> units = new List<int>();
            foreach (EntityRef ref_ in refs)
            {
                if (!IsCurrent(ref_) || world.owner[ref_.id] != player) continue;
                if (world.config.unitTypes[world.typeIndex[ref_.id]].structure != null) continue;
                units.Add(ref_.id);
            }
            return units.ToArray();
        }

        /// The ref names the entity that lives at its index now.
        private bool IsCurrent(EntityRef ref_)
        {
            return world.alive[ref_.id] == 1 && serial[ref_.id] == ref_.serial;
        }

        /// hashWorld now, without the commands that wait for the current tick.
        private uint FinalHash()
        {
            bool waiting = commands.Count > 0 && commands[commands.Count - 1].tick == world.tick;
            if (!waiting) return HashWorld(world);
            if (hashBeforeWaiting == null || hashBeforeWaiting.tick != world.tick)
            {
                throw new SimException("replay: no hash of tick " + world.tick + " from before its waiting commands");
            }
            return hashBeforeWaiting.hash;
        }

        public void Step()
        {
            match.Step();
            if (world.tick % HASH_INTERVAL_TICKS == 0) hashes.Add(HashWorld(world));
        }

        /// Throws while the match runs.
        public MatchResult Result()
        {
            return match.Result();
        }

        public ReplayFile Replay()
        {
            // A command scheduled for the current tick has not run yet; the next replay holds it, and
            // the final hash is the one of the world before it was scheduled.
            // TS: commands.filter(c => c.tick < world.tick).map(copyCommand).
            List<Command> list = new List<Command>();
            for (int k = 0; k < commands.Count; k++)
            {
                if (commands[k].tick < world.tick) list.Add(SessionModule.CopyCommand(commands[k]));
            }
            // Members in TS literal order; an object initializer runs its assignments in text order.
            return new ReplayFile
            {
                format = REPLAY_FORMAT,
                seed = seed,
                mapName = map.name,
                mapSources = new Dictionary<string, string>(sources),
                humanPlayer = humanPlayer,
                commands = list.ToArray(),
                endTick = world.tick,
                hashes = hashes.ToArray(),
                finalHash = FinalHash(),
                result = match.over ? match.Result() : null,
            };
        }
    }

    /// TS: the anonymous type { tick: number; hash: number } of hashBeforeWaiting.
    internal sealed class TickHash
    {
        public int tick; // world.tick
        public uint hash; // HashWorld value
    }
}
