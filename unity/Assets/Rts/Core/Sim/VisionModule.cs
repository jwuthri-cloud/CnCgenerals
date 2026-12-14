// Port of src/sim/vision.ts (docs/unity/port-conventions.md).
// Vision (milestone-1 section 3.8): per player and per tile, never seen, remembered or seen now,
// and the enemy structures each player remembers. Updated at the end of every tick (tick step
// 12). Only indirect fire reads it (TargetingModule); it is a pure function of the hashed state of
// earlier ticks, so it is not hashed; the computer player and the
// play layer read it through the query functions below, so the picture and the rules agree.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.UpgradesModule;
using static Rts.Sim.ValidateModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class VisionModule
    {
        private const int HALF_TILE = 1 << (FP_SHIFT - 1);

        /// Stamps the tiles that each player sees now with the current tick, then refreshes the enemy
        /// structures each player remembers. Units and complete structures reveal the tiles whose centre
        /// is within their sight; a structure's sight counts from its edge. Calling it twice in one tick
        /// gives the same state as calling it once.
        public static void UpdateVision(WorldState world)
        {
            WorldState state = ToState(world);
            int area = state.map.width * state.map.height;
            // Smoke (section 3.4): its tiles are never seen now by the caster's enemies, so each reveal skips them.
            bool smoke = state.powerCount > 0 && PowersModule.AnySmoke(state);
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] != 1) continue;
                int type = state.typeIndex[i];
                if (state.types.isStructure[type] == 1 && state.constructionLeft[i] != 0) continue;
                Reveal(state, state.owner[i], state.x[i], state.y[i], SightOf(state, i) + state.types.edgeRadius[type], smoke);
            }
            // Route Survey (section 3.4): while a player's survey boost lasts, it sees the tile under every enemy harvester.
            if (state.powerCount > 0)
            {
                int[] teams = state.config.playerTeams;
                for (int p = 0; p < state.playerCount; p++)
                {
                    if (state.tick >= state.boostUntil[p * BOOST_STATS + BOOST_SURVEY]) continue;
                    for (int i = 0; i < state.highWater; i++)
                    {
                        if (state.alive[i] == 1 && state.types.isHarvester[state.typeIndex[i]] == 1 && teams[state.owner[i]] != teams[p])
                        {
                            state.seenTick[p * area + TileOf(state, state.x[i], state.y[i])] = state.tick;
                        }
                    }
                }
            }
            // A Radar Mast reveals RADAR_SIGHT around its centre to its owner (section 3.7).
            for (int k = 0; k < state.pointCount; k++)
            {
                int owner = state.pointOwner[k];
                if (owner == NEUTRAL || state.pointKind[k] != POINT_RADAR) continue;
                Reveal(state, owner, CaptureModule.PointCentre(state.pointTileX[k]), CaptureModule.PointCentre(state.pointTileY[k]), RADAR_SIGHT, smoke);
            }
            // Superweapons are public (section 3.6): every player sees each one's footprint from the moment it is placed.
            if (state.types.anySuperweapon)
            {
                for (int i = 0; i < state.highWater; i++)
                {
                    if (state.alive[i] == 1 && state.types.superweapon[state.typeIndex[i]] != null) RevealFootprint(state, area, i);
                }
            }
            for (int p = 0; p < state.playerCount; p++) RefreshMemory(state, p);
        }

        /// Stamps the footprint tiles of structure i for every player.
        private static void RevealFootprint(WorldState state, int area, int i)
        {
            int width = state.map.width;
            int footprint = state.types.footprint[state.typeIndex[i]];
            int left = (state.x[i] - footprint * HALF_TILE) >> FP_SHIFT;
            int top = (state.y[i] - footprint * HALF_TILE) >> FP_SHIFT;
            for (int p = 0; p < state.playerCount; p++)
            {
                for (int tileY = top; tileY < top + footprint; tileY++)
                {
                    for (int tileX = left; tileX < left + footprint; tileX++) state.seenTick[p * area + tileY * width + tileX] = state.tick;
                }
            }
        }

        /// Stamps for `player` every tile whose centre is within `reach` (fixed point) of the point (x, y); with `smoke`, not the tiles an enemy smoke covers.
        private static void Reveal(WorldState state, int player, int x, int y, int reach, bool smoke)
        {
            int width = state.map.width;
            int height = state.map.height;
            int baseSlot = player * width * height;
            // long: reach * reach passes 2^31 for a sight above 45 tiles (JavaScript keeps it exact).
            long reachSquared = (long)reach * reach;
            // >> on an int is the arithmetic shift of JavaScript: a floor for negative values too.
            int firstX = Js.Max(0, (x - reach) >> FP_SHIFT);
            int lastX = Js.Min(width - 1, (x + reach) >> FP_SHIFT);
            int firstY = Js.Max(0, (y - reach) >> FP_SHIFT);
            int lastY = Js.Min(height - 1, (y + reach) >> FP_SHIFT);
            int[] seen = state.seenTick;
            for (int tileY = firstY; tileY <= lastY; tileY++)
            {
                long dy = (tileY << FP_SHIFT) + HALF_TILE - y;
                int row = baseSlot + tileY * width;
                for (int tileX = firstX; tileX <= lastX; tileX++)
                {
                    long dx = (tileX << FP_SHIFT) + HALF_TILE - x;
                    if (dx * dx + dy * dy > reachSquared) continue;
                    if (smoke && PowersModule.SmokedFor(state, player, (tileX << FP_SHIFT) + HALF_TILE, (tileY << FP_SHIFT) + HALF_TILE)) continue;
                    seen[row + tileX] = state.tick;
                }
            }
        }

        /// A remembered structure is dropped once a tile of its footprint is seen now; every enemy
        /// structure with a footprint tile seen now is (re)added as it is now, by ascending index. So the
        /// list holds the enemy structures seen now and, before them, the ones last seen earlier.
        private static void RefreshMemory(WorldState state, int player)
        {
            int[] teams = state.config.playerTeams;
            List<StructureMemory> kept = new List<StructureMemory>();
            foreach (StructureMemory memory in state.memory[player])
            {
                if (!FootprintSeen(state, player, memory.x, memory.y, state.types.footprint[memory.typeIndex])) kept.Add(memory);
            }
            for (int i = 0; i < state.highWater; i++)
            {
                if (!IsStructure(state, i) || teams[state.owner[i]] == teams[player]) continue;
                if (!FootprintSeen(state, player, state.x[i], state.y[i], state.types.footprint[state.typeIndex[i]])) continue;
                kept.Add(new StructureMemory
                {
                    entity = i,
                    serial = state.serial[i],
                    typeIndex = state.typeIndex[i],
                    owner = state.owner[i],
                    x = state.x[i],
                    y = state.y[i],
                    hp = state.hp[i],
                    constructionLeft = state.constructionLeft[i],
                });
            }
            state.memory[player] = kept;
        }

        /// The player sees the tile now (within the linger time).
        public static bool TileSeenNow(WorldState state, int player, int tile)
        {
            return SeenNow(state, player, tile);
        }

        private static bool SeenNow(WorldState state, int player, int tile)
        {
            int seen = state.seenTick[player * state.map.width * state.map.height + tile];
            return seen != NEVER_SEEN && state.tick - seen <= VISION_LINGER_TICKS;
        }

        /// SeesEntity without the input checks, for the rules (indirect fire reads its owner's vision).
        public static bool SeesUnitNow(WorldState state, int player, int i)
        {
            int[] teams = state.config.playerTeams;
            if (teams[state.owner[i]] == teams[player]) return true;
            int type = state.typeIndex[i];
            if (state.types.isStructure[type] == 1) return FootprintSeen(state, player, state.x[i], state.y[i], state.types.footprint[type]);
            return SeenNow(state, player, TileOf(state, state.x[i], state.y[i]));
        }

        /// A tile of the footprint centred on (x, y) is seen now. Footprints lie inside the map.
        private static bool FootprintSeen(WorldState state, int player, int x, int y, int footprint)
        {
            int width = state.map.width;
            int left = (x - footprint * HALF_TILE) >> FP_SHIFT;
            int top = (y - footprint * HALF_TILE) >> FP_SHIFT;
            for (int tileY = top; tileY < top + footprint; tileY++)
            {
                for (int tileX = left; tileX < left + footprint; tileX++)
                {
                    if (SeenNow(state, player, tileY * width + tileX)) return true;
                }
            }
            return false;
        }

        // ---- Queries ----

        /// VISION_UNSEEN, VISION_REMEMBERED or VISION_SEEN of one tile (row-major index) for `player`.
        public static int VisionAt(WorldState world, int player, int tile)
        {
            WorldState state = ToState(world);
            RequireInt(player, 0, state.playerCount - 1, "visionAt player");
            RequireInt(tile, 0, state.map.width * state.map.height - 1, "visionAt tile");
            return VisionCode(state, player * state.map.width * state.map.height + tile);
        }

        private static int VisionCode(WorldState state, int slot)
        {
            int seen = state.seenTick[slot];
            if (seen == NEVER_SEEN) return VISION_UNSEEN;
            return state.tick - seen <= VISION_LINGER_TICKS ? VISION_SEEN : VISION_REMEMBERED;
        }

        /// The vision codes of every player: player p's tiles, row-major, at p * width * height.
        public static void WriteVision(WorldState world, byte[] output)
        {
            WorldState state = ToState(world);
            if (output.Length != state.seenTick.Length) throw new SimException("writeVision: out needs " + state.seenTick.Length + " entries, got " + output.Length);
            for (int slot = 0; slot < output.Length; slot++) output[slot] = (byte)VisionCode(state, slot);
        }

        /// Player `player` sees live entity `i` now: an entity of its own team always; another unit when
        /// the tile under it is seen now; another structure when a tile of its footprint is seen now.
        public static bool SeesEntity(WorldState world, int player, int i)
        {
            WorldState state = ToState(world);
            RequireInt(player, 0, state.playerCount - 1, "seesEntity player");
            RequireInt(i, 0, state.capacity - 1, "seesEntity entity");
            if (state.alive[i] != 1) throw new SimException("seesEntity: entity " + i + " is not alive");
            return SeesUnitNow(state, player, i);
        }

        /// The enemy structures that `player` knows of: seen now (as they are) or remembered (as last seen).
        /// The list is replaced, never changed, by the next UpdateVision; callers only read it.
        public static List<StructureMemory> RememberedStructures(WorldState world, int player)
        {
            WorldState state = ToState(world);
            RequireInt(player, 0, state.playerCount - 1, "rememberedStructures player");
            return state.memory[player];
        }

        /// Per entity index: how many entities have used the index; 0 = never used. Read-only.
        public static uint[] EntitySerials(WorldState world)
        {
            return ToState(world).serial;
        }
    }
}
