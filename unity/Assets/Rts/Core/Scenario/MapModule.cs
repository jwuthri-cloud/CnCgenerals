// Port of src/scenario/map.ts (docs/unity/port-conventions.md).
// Seeded map generator. The map is point-symmetric around its center, so both
// players get the same terrain: a horizontal wall across the middle with three
// gaps forces paths to bend, and scattered blocks add local detours.
// Start areas: top-left corner (player 0) and bottom-right corner (player 1).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using static Rts.Scenarios.RandomModule;

namespace Rts.Scenarios
{
    public static class MapModule
    {
        public const int MIN_MAP_SIZE = 64;
        public const int MAX_MAP_SIZE = 1024;
        private const int START_MARGIN_TILES = 4; // distance from the map edge to a start area
        private const int CLEARANCE_TILES = 4; // obstacle-free border around start areas and the wall
        private const int MIN_GAP_WIDTH_TILES = 6;
        private const int MIN_BLOCK_SIDE_TILES = 2;
        private const int BLOCK_ATTEMPTS_PER_PAIR = 4;

        /// seed: [0, 2^32 - 1], so a long; it goes to CreateRandom, which checks it.
        public static GeneratedMap GenerateMap(long seed, int size, int startAreaTiles)
        {
            // TS: Number.isInteger(size) and Number.isInteger(startAreaTiles) are always true for an int (conventions 5).
            if (size < MIN_MAP_SIZE || size > MAX_MAP_SIZE || size % 2 != 0)
            {
                throw new SimException("map size must be an even integer in [" + MIN_MAP_SIZE + ", " + MAX_MAP_SIZE + "], got " + size);
            }
            if (startAreaTiles < 1)
            {
                throw new SimException("start area size must be a positive integer, got " + startAreaTiles);
            }
            int wallHalfHeight = Max(2, size >> 6);
            int wallTop = (size >> 1) - wallHalfHeight;
            int wallBottom = (size >> 1) + wallHalfHeight; // exclusive
            // long: startAreaTiles has no upper bound here, and JS keeps the exact sum.
            if ((long)START_MARGIN_TILES + startAreaTiles + CLEARANCE_TILES > wallTop)
            {
                throw new SimException(
                    "start areas of " + startAreaTiles + " tiles do not fit on a " + size + "-tile map; use a larger map or fewer units");
            }

            TileRect startA = new TileRect { x = START_MARGIN_TILES, y = START_MARGIN_TILES, width = startAreaTiles, height = startAreaTiles };
            TileRect startB = MirrorRect(startA, size);
            TileRect[] keepClear =
            {
                ExpandRect(startA, CLEARANCE_TILES),
                ExpandRect(startB, CLEARANCE_TILES),
                new TileRect { x = 0, y = wallTop - CLEARANCE_TILES, width = size, height = wallBottom - wallTop + 2 * CLEARANCE_TILES },
            };

            byte[] passable = FilledBytes(size * size, 1);
            ScenarioRandom random = CreateRandom(seed);
            BuildWall(passable, size, wallTop, wallBottom, random);
            ScatterBlocks(passable, size, keepClear, random);

            MapData map = new MapData { width = size, height = size, passable = passable };
            AssertStartAreasConnected(map, startA, startB, seed);
            return new GeneratedMap { map = map, startAreas = new TileRect[] { startA, startB } };
        }

        private static TileRect MirrorRect(TileRect rect, int size)
        {
            return new TileRect { x = size - rect.x - rect.width, y = size - rect.y - rect.height, width = rect.width, height = rect.height };
        }

        private static TileRect ExpandRect(TileRect rect, int border)
        {
            return new TileRect { x = rect.x - border, y = rect.y - border, width = rect.width + 2 * border, height = rect.height + 2 * border };
        }

        private static bool Overlaps(TileRect a, TileRect b)
        {
            return a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;
        }

        private static void FillRect(byte[] passable, int size, TileRect rect, int value)
        {
            for (int y = rect.y; y < rect.y + rect.height; y++)
            {
                // JS: passable.fill(value, start, end), end exclusive. Every rect lies inside the map, so the
                // indices are never negative and never pass the length (no clamping case of JS).
                int start = y * size + rect.x;
                int end = y * size + rect.x + rect.width;
                for (int i = start; i < end; i++) passable[i] = (byte)value;
            }
        }

        // Wall rows are symmetric around the center, so mirroring a gap's columns
        // gives the matching gap on the other side.
        private static void BuildWall(byte[] passable, int size, int wallTop, int wallBottom, ScenarioRandom random)
        {
            int wallHeight = wallBottom - wallTop;
            FillRect(passable, size, new TileRect { x = 0, y = wallTop, width = size, height = wallHeight }, 0);

            int gapWidth = Max(MIN_GAP_WIDTH_TILES, (size >> 5) << 1); // even, so the center gap is symmetric
            int center = size >> 1;
            TileRect centerGap = new TileRect { x = center - (gapWidth >> 1), y = wallTop, width = gapWidth, height = wallHeight };
            FillRect(passable, size, centerGap, 1);

            int sideGapMinX = size >> 3;
            int sideGapMaxX = centerGap.x - 2 * gapWidth;
            // The one random draw of the wall.
            int sideGapX = sideGapMinX + random.NextInt(sideGapMaxX - sideGapMinX + 1);
            TileRect sideGap = new TileRect { x = sideGapX, y = wallTop, width = gapWidth, height = wallHeight };
            FillRect(passable, size, sideGap, 1);
            FillRect(passable, size, MirrorRect(sideGap, size), 1);
        }

        private static void ScatterBlocks(byte[] passable, int size, TileRect[] keepClear, ScenarioRandom random)
        {
            int pairCount = (size * size) >> 10;
            int maxSide = Max(MIN_BLOCK_SIDE_TILES + 1, size >> 5);
            int placed = 0;
            for (int attempt = 0; attempt < pairCount * BLOCK_ATTEMPTS_PER_PAIR && placed < pairCount; attempt++)
            {
                // Four draws per attempt, in this order: width, height, x, y. They happen also when the block is rejected.
                int width = MIN_BLOCK_SIDE_TILES + random.NextInt(maxSide - MIN_BLOCK_SIDE_TILES + 1);
                int height = MIN_BLOCK_SIDE_TILES + random.NextInt(maxSide - MIN_BLOCK_SIDE_TILES + 1);
                int blockX = random.NextInt(size - width + 1);
                int blockY = random.NextInt(size - height + 1);
                TileRect block = new TileRect { x = blockX, y = blockY, width = width, height = height };
                TileRect mirrored = MirrorRect(block, size);
                // TS: keepClear.some((zone) => overlaps(zone, block) || overlaps(zone, mirrored))
                bool blocked = false;
                for (int z = 0; z < keepClear.Length; z++)
                {
                    TileRect zone = keepClear[z];
                    if (Overlaps(zone, block) || Overlaps(zone, mirrored))
                    {
                        blocked = true;
                        break;
                    }
                }
                if (blocked) continue;
                FillRect(passable, size, block, 0);
                FillRect(passable, size, mirrored, 0);
                placed++;
            }
        }

        // Four-neighbour flood fill. A four-connected path is always walkable for the
        // simulation, which allows diagonal steps only without corner cutting.
        private static byte[] FloodFill(MapData map, int startTile)
        {
            int width = map.width;
            int height = map.height;
            byte[] passable = map.passable;
            byte[] reached = new byte[width * height];
            int[] queue = new int[width * height];
            int head = 0;
            int tail = 0;
            // TS: the closure `visit`; a local function captures `tail` by reference.
            void Visit(int tile)
            {
                if (passable[tile] == 1 && reached[tile] == 0)
                {
                    reached[tile] = 1;
                    queue[tail++] = tile;
                }
            }
            Visit(startTile);
            while (head < tail)
            {
                int tile = queue[head++];
                int x = tile % width;
                int y = (tile - x) / width; // exact and never negative
                if (x > 0) Visit(tile - 1);
                if (x < width - 1) Visit(tile + 1);
                if (y > 0) Visit(tile - width);
                if (y < height - 1) Visit(tile + width);
            }
            return reached;
        }

        private static void AssertStartAreasConnected(MapData map, TileRect startA, TileRect startB, long seed)
        {
            byte[] reached = FloodFill(map, startA.y * map.width + startA.x);
            TileRect[] areas = { startA, startB };
            foreach (TileRect area in areas)
            {
                for (int y = area.y; y < area.y + area.height; y++)
                {
                    for (int x = area.x; x < area.x + area.width; x++)
                    {
                        if (reached[y * map.width + x] != 1)
                        {
                            throw new SimException(
                                "map for seed " + seed + " (size " + map.width + ") is invalid: start-area tile (" + x + ", " + y
                                + ") is not reachable from the other start area");
                        }
                    }
                }
            }
        }
    }

    public sealed class TileRect
    {
        public int x;
        public int y;
        public int width;
        public int height;
    }

    public sealed class GeneratedMap
    {
        public MapData map;
        public TileRect[] startAreas; // TS: readonly [TileRect, TileRect]; always length 2
    }
}
