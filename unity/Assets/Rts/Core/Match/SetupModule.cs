// Port of src/match/setup.ts (docs/unity/port-conventions.md).
// Match setup (docs/spike/match-spec.md, section 8): the world from a baked map and the
// match data, one complete start structure per player and its start harvesters.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.WorldModule;
using static Rts.Sim.StructuresModule;
using static Rts.Sim.SymmetryModule;
using static Rts.Data.MatchDataModule;

namespace Rts.Matches
{
    public static class SetupModule
    {
        public const int MATCH_PLAYER_COUNT = 2;

        /// Match setting "Resources per deposit": every node of the map holds amount * percent / 100 credits
        /// (rounded down, at least 1, at most MAP_MAX_RESOURCE_AMOUNT), so near and middle nodes keep their ratio.
        /// 100 is the map's own amounts: the world is the same as without the setting.
        public const int RESOURCE_PERCENT_MIN = 10;
        public const int RESOURCE_PERCENT_MAX = 400;
        public const int RESOURCE_PERCENT_DEFAULT = 100;

        /// The exit-tile rule (section 4.5) searches rings 1 to 3 around the footprint.
        /// C#: hides ConstantsModule.EXIT_RING_LIMIT (same value), as the TypeScript declares its own.
        private const int EXIT_RING_LIMIT = 3;
        private const int HALF_TILE = FP_ONE >> 1;

        /// Every player of a match plays the default faction unless the match names one per player.
        public static string[] DefaultFactions(int players = MATCH_PLAYER_COUNT)
        {
            string[] factions = new string[players];
            for (int p = 0; p < players; p++) factions[p] = DEFAULT_FACTION;
            return factions;
        }

        /// The faction indices of faction ids, one per player; throws on a wrong count or an unknown id.
        public static int[] PlayerFactionIndices(string[] factions, int players)
        {
            if (factions == null || factions.Length != players)
            {
                throw new SimException("match setup: expected one faction per player (" + players + "), got " + (factions == null ? "null" : string.Join(",", factions)));
            }
            int[] indices = new int[factions.Length];
            for (int p = 0; p < factions.Length; p++) indices[p] = FactionIndex(factions[p]);
            return indices;
        }

        /// Creates the world of a match: player p plays on team p with faction factions[p], gets a
        /// complete start structure of its faction at its start tile and MATCH_START.harvesterCount
        /// harvesters of its faction next to it. factions: null = DefaultFactions().
        public static WorldState SetupMatchWorld(uint seed, MatchMap matchMap, int resourcePercent = RESOURCE_PERCENT_DEFAULT, string[] factions = null, bool superweapons = true)
        {
            if (factions == null) factions = DefaultFactions();
            if (matchMap.players.Length != MATCH_PLAYER_COUNT)
            {
                throw new SimException(
                    "match setup: map \"" + matchMap.name + "\" has " + matchMap.players.Length
                    + " players; a match needs exactly " + MATCH_PLAYER_COUNT);
            }
            int[] playerFactions = PlayerFactionIndices(factions, matchMap.players.Length);
            FactionDef[] mechanisms = new FactionDef[MATCH_FACTIONS.Length];
            for (int f = 0; f < mechanisms.Length; f++) mechanisms[f] = MATCH_FACTIONS[f].mechanisms;
            int[] playerTeams = new int[matchMap.players.Length];
            for (int player = 0; player < playerTeams.Length; player++) playerTeams[player] = player;
            WorldState world = CreateWorld(new SimConfig
            {
                seed = seed,
                map = matchMap.map,
                unitTypes = MATCH_UNIT_TYPES,
                armorTable = MATCH_ARMOR_TABLE,
                playerTeams = playerTeams,
                resources = ScaleResources(matchMap.resources, resourcePercent),
                startCredits = MATCH_START.credits,
                maxUnitsPerPlayer = MATCH_START.maxUnitsPerPlayer,
                factions = mechanisms,
                playerFactions = playerFactions,
                capturePoints = matchMap.points,
                upgrades = MATCH_UPGRADES,
                oilSeeps = SeepTiles(matchMap.seeps),
                // Match option `superweapons` (section 3.6): off = no superweapon can be built.
                superweapons = superweapons,
                // Player rank and rank powers (section 3.4).
                powers = MATCH_POWERS,
                rankMerit = MATCH_DATA.rankMerit,
            });
            // Every start structure is placed before any harvester, so no harvester can stand on
            // the footprint of a structure that is placed later.
            int[] structures = new int[matchMap.players.Length];
            for (int player = 0; player < matchMap.players.Length; player++)
            {
                MatchMapPlayer start = matchMap.players[player];
                structures[player] = SpawnStructure(world, MATCH_FACTIONS[playerFactions[player]].startStructure, player, start.tileX, start.tileY);
            }
            byte[] blocked = BlockedTiles(world);
            for (int player = 0; player < structures.Length; player++)
            {
                int structure = structures[player];
                for (int n = 0; n < MATCH_START.harvesterCount; n++)
                {
                    int tile = SetupExitTile(world, blocked, structure);
                    blocked[tile] = 1;
                    int width = world.config.map.width;
                    // tile >= 0 and width >= 1: plain division is Math.floor here.
                    int harvester = MATCH_FACTIONS[playerFactions[player]].startHarvester;
                    SpawnUnit(world, harvester, player, TileCentre(tile % width), TileCentre(tile / width));
                }
            }
            return world;
        }

        /// TS passes matchMap.seeps ({ tileX, tileY }[]) as is; C# copies it into the simulation's SeepTile.
        private static SeepTile[] SeepTiles(MatchMapPlayer[] seeps)
        {
            SeepTile[] tiles = new SeepTile[seeps.Length];
            for (int k = 0; k < seeps.Length; k++) tiles[k] = new SeepTile { tileX = seeps[k].tileX, tileY = seeps[k].tileY };
            return tiles;
        }

        /// The nodes with the amounts of the setting; throws when percent is not in [MIN, MAX].
        /// C#: an int is always an integer, so only the range check of the TypeScript stays.
        public static ResourceNode[] ScaleResources(ResourceNode[] resources, int percent)
        {
            if (percent < RESOURCE_PERCENT_MIN || percent > RESOURCE_PERCENT_MAX)
            {
                throw new SimException(
                    "match setup: resources per deposit must be an integer percent from " + RESOURCE_PERCENT_MIN + " to "
                    + RESOURCE_PERCENT_MAX + ", got " + percent);
            }
            ResourceNode[] scaled = new ResourceNode[resources.Length];
            for (int n = 0; n < resources.Length; n++)
            {
                ResourceNode node = resources[n];
                // long: amount <= 1e9 times percent <= 400 passes 2^31. Both sides are positive: `/` is Math.floor.
                long amount = Max(1L, (long)node.amount * percent / 100);
                scaled[n] = new ResourceNode { tileX = node.tileX, tileY = node.tileY, amount = (int)Min(MapFileModule.MAP_MAX_RESOURCE_AMOUNT, amount) };
            }
            return scaled;
        }

        private static int TileCentre(int tile)
        {
            return (tile << FP_SHIFT) + HALF_TILE;
        }

        /// 1 where the map tile is impassable or a live structure covers it (section 4.1).
        private static byte[] BlockedTiles(WorldState world)
        {
            int width = world.config.map.width;
            byte[] passable = world.config.map.passable;
            byte[] blocked = new byte[passable.Length];
            for (int tile = 0; tile < passable.Length; tile++) blocked[tile] = (byte)(passable[tile] == 1 ? 0 : 1);
            for (int i = 0; i < world.highWater; i++)
            {
                int side = FootprintSide(world, i);
                if (world.alive[i] != 1 || side == 0) continue;
                int left = FootprintLeft(world.x[i], side);
                int top = FootprintLeft(world.y[i], side);
                for (int ty = top; ty < top + side; ty++)
                {
                    for (int tx = left; tx < left + side; tx++) blocked[ty * width + tx] = 1;
                }
            }
            return blocked;
        }

        /// Footprint side in tiles, or 0 when entity i is not a structure.
        private static int FootprintSide(WorldState world, int i)
        {
            return world.config.unitTypes[world.typeIndex[i]].structure?.footprint ?? 0;
        }

        /// Inverse of the position rule of section 3: position = tile * 1024 + footprint * 512.
        private static int FootprintLeft(int position, int side)
        {
            return (position - side * HALF_TILE) >> FP_SHIFT;
        }

        /// The exit-tile rule of section 4.5 with `blocked` as the blocked tiles: of the free tiles at
        /// Chebyshev distance 1 from the footprint, the one whose centre is nearest to the centre point
        /// of the map, ties to the lower tile index when the structure's centre is on the near half of
        /// the map and to the higher one on the far half (isFarPoint); then rings 2 and 3. The setup
        /// marks each chosen tile as blocked, so applying the rule twice gives two different tiles.
        private static int SetupExitTile(WorldState world, byte[] blocked, int structure)
        {
            int width = world.config.map.width;
            int height = world.config.map.height;
            int side = FootprintSide(world, structure);
            int left = FootprintLeft(world.x[structure], side);
            int top = FootprintLeft(world.y[structure], side);
            int centreX = (width << FP_SHIFT) >> 1;
            int centreY = (height << FP_SHIFT) >> 1;
            bool farHalf = IsFarPoint(world.x[structure], world.y[structure], width, height);
            for (int ring = 1; ring <= EXIT_RING_LIMIT; ring++)
            {
                int best = -1;
                long bestDistSq = 0;
                for (int ty = top - ring; ty <= top + side - 1 + ring; ty++)
                {
                    for (int tx = left - ring; tx <= left + side - 1 + ring; tx++)
                    {
                        bool onRing = ty == top - ring || ty == top + side - 1 + ring || tx == left - ring || tx == left + side - 1 + ring;
                        if (!onRing || tx < 0 || ty < 0 || tx >= width || ty >= height) continue;
                        int tile = ty * width + tx;
                        if (blocked[tile] == 1) continue;
                        int dx = TileCentre(tx) - centreX;
                        int dy = TileCentre(ty) - centreY;
                        // long: dx * dx + dy * dy passes 2^31 on large maps (exact in JavaScript).
                        long distSq = (long)dx * dx + (long)dy * dy;
                        if (best == -1 || distSq < bestDistSq || (distSq == bestDistSq && (farHalf ? tile > best : tile < best)))
                        {
                            best = tile;
                            bestDistSq = distSq;
                        }
                    }
                }
                if (best != -1) return best;
            }
            throw new SimException(
                "match setup: no free tile within " + EXIT_RING_LIMIT + " tiles of the start structure at tile (" + left + ", " + top + ")");
        }
    }
}
