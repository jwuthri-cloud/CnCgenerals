// Port of src/match/match.ts (docs/unity/port-conventions.md).
// Match runner (docs/spike/match-spec.md, section 8): two computer players on a baked map,
// stepped until one side is eliminated or the tick limit is reached. The runner has no clock
// and no randomness of its own; the computer players come from the factory the caller passes,
// so this folder never imports src/ai.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using static Rts.Sim.HashModule;
using static Rts.Sim.DefeatModule;
using static Rts.Sim.VisionModule;
using static Rts.Matches.SetupModule;
using Rts.Data;
using static Rts.Data.MatchDataModule;

namespace Rts.Matches
{
    public static class MatchModule
    {
        private const long UINT32_MAX = 0xffffffff; // above the int range

        /// Fractional part of the golden ratio in 32 bits; spreads small player indices over all bits.
        private const uint PLAYER_SPREAD = 0x9e3779b9; // above the int range: uint

        // JS: Number.MAX_SAFE_INTEGER, the bound of maxTicks.
        private const long MAX_SAFE_INTEGER = 9007199254740991L;

        /// Seed of the computer player of `player`:
        ///   aiSeed = fmix32(matchSeed XOR imul(player + 1, 0x9E3779B9))
        /// where fmix32 is the 32-bit finalizer of MurmurHash3. The XOR inputs of two players differ
        /// (player + 1 times an odd constant is a bijection mod 2^32), and fmix32 is a bijection, so
        /// the two players of one match always get different seeds.
        /// C#: all in uint inside unchecked. On uint, `>>` is the JS `>>>`, and the wrapping product has
        /// the bits of Math.imul; the final `>>> 0` falls away.
        public static uint AiSeed(uint matchSeed, int player)
        {
            unchecked
            {
                uint h = matchSeed ^ ((uint)(player + 1) * PLAYER_SPREAD);
                h ^= h >> 16;
                h = h * 0x85ebca6bu;
                h ^= h >> 13;
                h = h * 0xc2b2ae35u;
                h ^= h >> 16;
                return h;
            }
        }

        /// The factions of the parity matches (the oracle files, bench/engine-match-hashes.mjs): player 0
        /// FACTION_IDS[seed mod 4], player 1 FACTION_IDS[floor(seed / 4) mod 4], so seeds 1 to 16 cover all
        /// 16 pairings. Seed 4, the match the Unity round watches, is USA against China.
        public static string[] OraclePairing(long seed)
        {
            // seed >= 0 (a match seed): C# % and / equal JS % and Math.floor here.
            return new string[] { FACTION_IDS[(int)(seed % 4)], FACTION_IDS[(int)(seed / 4 % 4)] };
        }

        public static Match CreateMatch(MatchOptions options, AiFactory createAi)
        {
            long seed = options.seed;
            MatchMap map = options.map;
            long maxTicks = options.maxTicks;
            string[] factions = options.factions ?? DefaultFactions(map.players.Length);
            RequireInteger(seed, 0, UINT32_MAX, "seed");
            RequireInteger(maxTicks, 1, MAX_SAFE_INTEGER, "maxTicks");
            uint matchSeed = (uint)seed; // in [0, UINT32_MAX] after the check
            // TS: an absent resourcePercent takes the default of setupMatchWorld.
            WorldState world = SetupMatchWorld(matchSeed, map, options.resourcePercent ?? RESOURCE_PERCENT_DEFAULT, factions, options.superweapons ?? true);
            int[] factionOf = PlayerFactionIndices(factions, map.players.Length);
            // Vision of tick 0, so that the first thinks see what the start structures see.
            UpdateVision(world);
            StartTile[] starts = new StartTile[map.players.Length];
            for (int player = 0; player < starts.Length; player++)
            {
                starts[player] = new StartTile { tileX = map.players[player].tileX, tileY = map.players[player].tileY };
            }
            // TS: map.players.map(...): one factory call per player, in index order. TS freezes `starts`;
            // the computer player only reads it.
            AiPlayer[] players = new AiPlayer[map.players.Length];
            for (int player = 0; player < players.Length; player++)
            {
                players[player] = CreateCheckedAi(createAi, new AiOptions { player = player, seed = AiSeed(matchSeed, player), starts = starts, faction = MATCH_FACTIONS[factionOf[player]] });
            }
            return new Match(world, players, maxTicks, matchSeed);
        }

        public static MatchResult RunMatch(MatchOptions options, AiFactory createAi)
        {
            Match match = CreateMatch(options, createAi);
            while (!match.over) match.Step();
            return match.Result();
        }

        private static AiPlayer CreateCheckedAi(AiFactory createAi, AiOptions options)
        {
            int player = options.player;
            AiPlayer ai = createAi(options);
            if (ai.player != player)
            {
                throw new SimException("AI factory returned a player for index " + ai.player + ", expected " + player);
            }
            return ai;
        }

        /// An elimination at the last allowed tick counts as an elimination, not as a time limit.
        /// TS: matchResult; the name clashes with the type MatchResult. internal: class Match calls it.
        internal static MatchResult MatchResult_(WorldState world, uint seed)
        {
            int? winner = null;
            string reason = "time-limit";
            if (IsMatchOver(world))
            {
                int team = WinnerTeam(world);
                reason = team == -1 ? "draw" : "elimination";
                winner = team == -1 ? (int?)null : UndefeatedPlayerOfTeam(world, team);
            }
            // Same order as the TypeScript literal: the hash, then the player summaries.
            uint finalHash = HashWorld(world);
            int[] playerTeams = world.config.playerTeams;
            MatchPlayerSummary[] players = new MatchPlayerSummary[playerTeams.Length];
            for (int player = 0; player < playerTeams.Length; player++) players[player] = PlayerSummary(world, player);
            return new MatchResult
            {
                seed = seed,
                ticks = world.tick,
                winner = winner,
                reason = reason,
                finalHash = finalHash,
                players = players,
            };
        }

        private static int UndefeatedPlayerOfTeam(WorldState world, int team)
        {
            int[] playerTeams = world.config.playerTeams;
            int player = -1;
            for (int p = 0; p < playerTeams.Length; p++)
            {
                if (playerTeams[p] == team && world.defeated[p] == 0)
                {
                    player = p;
                    break;
                }
            }
            if (player == -1) throw new SimException("team " + team + " won but has no undefeated player");
            return player;
        }

        private static MatchPlayerSummary PlayerSummary(WorldState world, int player)
        {
            int units = 0;
            int structures = 0;
            for (int i = 0; i < world.highWater; i++)
            {
                if (world.alive[i] != 1 || world.owner[i] != player) continue;
                if (world.config.unitTypes[world.typeIndex[i]].structure == null) units += 1;
                else structures += 1;
            }
            return new MatchPlayerSummary { credits = world.credits[player], units = units, structures = structures, defeated = world.defeated[player] == 1 };
        }

        /// JS: Number.isInteger is always true for a long; only the range check is left.
        private static void RequireInteger(long value, long min, long max, string label)
        {
            if (value < min || value > max)
            {
                throw new SimException("match option " + label + " must be an integer from " + min + " to " + max + ", got " + value);
            }
        }
    }

    public sealed class MatchOptions
    {
        public long seed; // checked in [0, UINT32_MAX]; long so that a negative value is refused as in the TypeScript
        public MatchMap map;
        public long maxTicks; // checked in [1, Number.MAX_SAFE_INTEGER]
        /// The setting "Resources per deposit" (SetupModule); null = 100, the map's own amounts.
        public int? resourcePercent;
        /// The match option of milestone-1 section 3.6; null = on.
        public bool? superweapons;
        /// The faction id of each player ("usa", "china", "soviet", "iraq"); null = every player "usa".
        public string[] factions;
    }

    /// TS: AiPlayer = { readonly player: number; think(world: World): void }.
    /// The single C# type for it (conventions section 10.1): src/ai/index.ts declares the same shape and uses this class.
    public sealed class AiPlayer
    {
        public int player;
        public Action<WorldState> Think; // TS: think(world)
    }

    /// A start of the map: the top-left tile of a player's start structure. Public map data.
    public sealed class StartTile
    {
        public int tileX;
        public int tileY;
    }

    /// TS: AiOptions = { player: number; seed: number; starts: readonly StartTile[] }, the parameter of AiFactory.
    public sealed class AiOptions
    {
        public int player;
        public uint seed; // an AiSeed result, unsigned 32-bit
        public StartTile[] starts; // by player index
        /// The player's faction, whose data holds the computer player's build order and army mix.
        public FactionData faction;
    }

    /// TS: AiFactory = (options: AiOptions) => AiPlayer.
    public delegate AiPlayer AiFactory(AiOptions options);

    public sealed class MatchResult
    {
        public uint seed;
        public int ticks; // world.tick at the end
        public int? winner; // player index
        public string reason; // "elimination", "time-limit" or "draw"
        public uint finalHash;
        public MatchPlayerSummary[] players;
    }

    /// TS: MatchResult['players'][number].
    public sealed class MatchPlayerSummary
    {
        public int credits;
        public int units;
        public int structures;
        public bool defeated;
    }

    /// `Step()` throws once the match is over, so a caller can never advance a finished world by
    /// mistake. `Result()` throws while the match is still running.
    /// TS: the object literal of createMatch; its closures become methods, the captured state becomes fields.
    public sealed class Match
    {
        public readonly WorldState world;
        public bool over { get; private set; } // TS: getter over the captured `let over`
        private readonly AiPlayer[] players;
        private readonly long maxTicks;
        private readonly uint seed;

        internal Match(WorldState world, AiPlayer[] players, long maxTicks, uint seed)
        {
            this.world = world;
            this.players = players;
            this.maxTicks = maxTicks;
            this.seed = seed;
            over = false;
        }

        public void Step()
        {
            if (over) throw new SimException("match is over at tick " + world.tick + "; step() may not be called again");
            foreach (AiPlayer ai in players) ai.Think(world);
            // The method Step hides the function of StepModule: call it with its class name (conventions section 10.13).
            StepModule.Step(world);
            over = IsMatchOver(world) || world.tick >= maxTicks;
        }

        public MatchResult Result()
        {
            if (!over) throw new SimException("match is still running at tick " + world.tick + "; result() needs a finished match");
            return MatchModule.MatchResult_(world, seed);
        }
    }
}
