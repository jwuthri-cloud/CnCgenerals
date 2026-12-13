// The settings of one match and the page rules that follow from them. Hand-written from src/web/play-options.ts
// (the checks of readPlayOptions on typed values) and src/web/play-page.ts (the human player, the viewer, the
// sight viewer and the speeds of the heads-up display). The query text of the browser build has no twin here:
// unknown or repeated keys and texts such as "1.5" cannot reach a typed value.
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using Rts.Matches;

namespace Rts.Run
{
    public sealed class MatchConfig
    {
        /// The human player (play-page.ts:49).
        public const int HUMAN_PLAYER = 0;
        /// The largest seed (play-options.ts:21, MAX_UINT32).
        public const long MAX_SEED = 0xffffffffL;
        /// play-options.ts:88.
        public const long DEFAULT_SEED = 1;
        /// play-options.ts:84.
        public const int DEFAULT_SPEED = 1;
        /// play-options.ts:92.
        public const string DEFAULT_MAP = "spike-crossing";
        /// The speeds a person may start at and choose while playing; 8 and max are for watching only
        /// (play-options.ts:29, play-page.ts:58). Callers must not write the array.
        public static readonly int[] PLAY_SPEEDS = { 1, 2, 4 };

        /// In [0, MAX_SEED].
        public readonly long seed;
        /// A map name (MapFileModule.IsMapName): the folder of the map's files.
        public readonly string mapName;
        /// True: two computer players, and the person only looks.
        public readonly bool watch;
        /// The start speed: 1, 2, 4, 8 or ProtocolModule.SPEED_MAX.
        public readonly int speed;
        /// Fog of war for the human player. Always false with watch.
        public readonly bool fog;
        /// The setting "Resources per deposit": percent of the map's amounts, in [SetupModule.RESOURCE_PERCENT_MIN,
        /// RESOURCE_PERCENT_MAX] (play-options.ts readResources). 100 is the map's own amounts.
        public readonly int resourcePercent;
        /// The faction id of each player ("usa", "china", "soviet", "iraq"), or null: the session's default
        /// (SessionModule: a watched match plays MatchModule.OraclePairing(seed), a played one every player "usa").
        /// Callers must not write the array.
        public readonly string[] factions;
        /// The match option `superweapons` (milestone-1 section 3.6): false = no superweapon can be built.
        public readonly bool superweapons;

        /// The human player, or null when watching (play-page.ts:240).
        public int? viewer { get; }
        /// The viewer of the sight: the viewer with fog, null without (play-page.ts:252). Null means that everything is seen.
        public int? sightViewer { get; }
        /// The speeds of the heads-up display: ProtocolModule.SPEEDS when watching, else PLAY_SPEEDS (play-page.ts:372).
        /// The same array object as the constant; callers must not write it.
        public int[] speedChoices { get; }

        /// Checks the values in the order of readPlayOptions (play-options.ts:83-92) and throws SimException on the
        /// first that fails: the speed value, the speed that needs watch, fog with watch, the seed, the map name, the resources.
        /// fog: null is the default (true without watch, false with watch). A fog value given with watch is an
        /// error, whatever the value (play-options.ts:86).
        /// factions: null, or one faction id per player of a two-player match (checked by SetupModule.PlayerFactionIndices).
        public static MatchConfig Create(long seed, string mapName, bool watch, int speed, bool? fog,
            int resourcePercent = SetupModule.RESOURCE_PERCENT_DEFAULT, string[] factions = null, bool superweapons = true)
        {
            if (!Js.Includes(ProtocolModule.SPEEDS, speed))
            {
                throw new SimException("match config: speed must be one of 1, 2, 4, 8, max, got " + speed);
            }
            if (!watch && !Js.Includes(PLAY_SPEEDS, speed))
            {
                throw new SimException("match config: speed " + SpeedText(speed) + " needs watch");
            }
            if (watch && fog != null) throw new SimException("match config: fog is not allowed with watch");
            if (seed < 0 || seed > MAX_SEED)
            {
                throw new SimException("match config: seed must be between 0 and " + MAX_SEED + ", got " + seed);
            }
            if (mapName == null || !MapFileModule.IsMapName(mapName))
            {
                throw new SimException("match config: map must be a map name (lowercase letters, digits and hyphens), got \"" + mapName + "\"");
            }
            if (resourcePercent < SetupModule.RESOURCE_PERCENT_MIN || resourcePercent > SetupModule.RESOURCE_PERCENT_MAX)
            {
                throw new SimException("match config: resources must be a percent from " + SetupModule.RESOURCE_PERCENT_MIN
                    + " to " + SetupModule.RESOURCE_PERCENT_MAX + ", got " + resourcePercent);
            }
            if (factions != null)
            {
                try
                {
                    SetupModule.PlayerFactionIndices(factions, SetupModule.MATCH_PLAYER_COUNT);
                }
                catch (SimException error)
                {
                    throw new SimException("match config: " + error.Message);
                }
            }
            // play-options.ts:91: with watch the fog is off; without watch it is on unless the caller says otherwise.
            bool fogValue = watch ? false : (fog ?? true);
            return new MatchConfig(seed, mapName, watch, speed, fogValue, resourcePercent, factions == null ? null : (string[])factions.Clone(), superweapons);
        }

        /// The match of the defaults of readPlayOptions: seed 1, the default map, a person, speed 1, fog on.
        public static MatchConfig Default()
        {
            return Create(DEFAULT_SEED, DEFAULT_MAP, false, DEFAULT_SPEED, null);
        }

        /// The config of "Play again": the next seed, (seed + 1) mod 2^32, and every other value copied. With watch
        /// the fog is passed as null, because Create refuses a fog value with watch.
        public MatchConfig NextMatch()
        {
            long nextSeed = (seed + 1) % (MAX_SEED + 1);
            bool? nextFog = watch ? (bool?)null : fog;
            return Create(nextSeed, mapName, watch, speed, nextFog, resourcePercent, factions, superweapons);
        }

        private MatchConfig(long seed, string mapName, bool watch, int speed, bool fog, int resourcePercent, string[] factions, bool superweapons)
        {
            this.superweapons = superweapons;
            this.factions = factions;
            this.resourcePercent = resourcePercent;
            this.seed = seed;
            this.mapName = mapName;
            this.watch = watch;
            this.speed = speed;
            this.fog = fog;
            viewer = watch ? (int?)null : HUMAN_PLAYER;
            sightViewer = fog ? viewer : null;
            speedChoices = watch ? ProtocolModule.SPEEDS : PLAY_SPEEDS;
        }

        /// A speed as the browser build writes it: "max" for ProtocolModule.SPEED_MAX, else the number.
        private static string SpeedText(int speed)
        {
            return speed == ProtocolModule.SPEED_MAX ? "max" : speed.ToString();
        }
    }
}
