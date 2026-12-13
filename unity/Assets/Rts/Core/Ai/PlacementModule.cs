// Port of src/ai/placement.ts (docs/unity/port-conventions.md).
// Placement of new structures (match contract, section 7, rule 7): a fixed square spiral
// around an anchor structure, mirrored on the far half of the map. A site must pass
// canPlaceStructure, keep a free ring of one tile around the footprint (so the base never
// seals itself), stay clear of resource nodes, and stay off the harvest lanes.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.StructuresModule;

namespace Rts.Ai
{
    public static class PlacementModule
    {
        public const int NO_SITE = -1;

        private const int SPIRAL_RINGS = 12;
        private const int HALF_TILE = FP_ONE >> 1;
        private const int NODE_CLEARANCE_TILES = 3;
        // Harvest lanes: straight lines from each own drop-off to the nodes within LANE_REACH_TILES
        // of it, kept free of structures for LANE_HALF_WIDTH_TILES on each side. Harvesters travel
        // both ways along them, and two of them that meet head-on in a corridor one tile wide block
        // each other for good.
        private const int LANE_REACH_TILES = 28;
        private const int LANE_HALF_WIDTH_TILES = 2;

        /// (dx, dy) pairs: ring 0, then each ring from its top-left corner, clockwise.
        private static readonly int[] SPIRAL = SquareSpiral(SPIRAL_RINGS);

        private static int[] SquareSpiral(int rings)
        {
            List<int> offsets = new List<int> { 0, 0 };
            for (int r = 1; r <= rings; r++)
            {
                for (int dx = -r; dx <= r; dx++)
                {
                    offsets.Add(dx);
                    offsets.Add(-r);
                }
                for (int dy = -r + 1; dy <= r; dy++)
                {
                    offsets.Add(r);
                    offsets.Add(dy);
                }
                for (int dx = r - 1; dx >= -r; dx--)
                {
                    offsets.Add(dx);
                    offsets.Add(r);
                }
                for (int dy = r - 1; dy >= -r + 1; dy--)
                {
                    offsets.Add(-r);
                    offsets.Add(dy);
                }
            }
            return offsets.ToArray();
        }

        /// A site for a structure that stands on an oil seep (milestone-1 section 3.10, rule 3 of 3.8):
        /// the seeps nearest to the anchor first (ties to the lower tile index on the near half of the map,
        /// to the higher one on the far half), and for each the footprints that cover it, mirrored on the
        /// far half; the first that canPlaceStructure accepts. NO_SITE when there is none.
        public static int FindSeepSite(WorldState world, int player, Roles roles, int typeIndex, int anchor)
        {
            int width = world.config.map.width;
            int height = world.config.map.height;
            SeepTile[] seeps = world.config.oilSeeps ?? new SeepTile[0];
            int side = roles.footprint[typeIndex];
            bool far = SymmetryModule.IsFarPoint(world.x[anchor], world.y[anchor], width, height);
            // TS: seeps.map(...).sort((a, b) => a.d - b.d || tile order): a total order, so any sort gives the same list.
            List<int> order = new List<int>();
            for (int k = 0; k < seeps.Length; k++) order.Add(k);
            long[] d = new long[seeps.Length];
            int[] tile = new int[seeps.Length];
            for (int k = 0; k < seeps.Length; k++)
            {
                long dx = (long)seeps[k].tileX * FP_ONE + HALF_TILE - world.x[anchor];
                long dy = (long)seeps[k].tileY * FP_ONE + HALF_TILE - world.y[anchor];
                d[k] = dx * dx + dy * dy;
                tile[k] = seeps[k].tileY * width + seeps[k].tileX;
            }
            order.Sort((a, b) => d[a] != d[b] ? d[a].CompareTo(d[b]) : far ? tile[b].CompareTo(tile[a]) : tile[a].CompareTo(tile[b]));
            foreach (int k in order)
            {
                SeepTile seep = seeps[k];
                for (int m = 0; m < side * side; m++)
                {
                    int dx = m % side;
                    int dy = m / side;
                    int tileX = far ? seep.tileX - (side - 1) + dx : seep.tileX - dx;
                    int tileY = far ? seep.tileY - (side - 1) + dy : seep.tileY - dy;
                    if (tileX < 0 || tileY < 0) continue;
                    if (CanPlaceStructure(world, player, typeIndex, tileX, tileY)) return tileY * width + tileX;
                }
            }
            return NO_SITE;
        }

        /// The first site of the spiral around structure `anchor` where `typeIndex` can be built,
        /// as the tile index of the footprint's top-left tile; NO_SITE when there is none.
        /// `blocked` is scratch space of width * height bytes.
        public static int FindSite(WorldState world, int player, Roles roles, int typeIndex, int anchor, byte[] blocked)
        {
            int width = world.config.map.width;
            int height = world.config.map.height;
            MarkBlockedTiles(world, roles, blocked);
            int side = roles.footprint[typeIndex];
            for (int k = 0; k < SPIRAL.Length; k += 2)
            {
                int tileX = SpiralTile(world.x[anchor], SPIRAL[k], side, width);
                int tileY = SpiralTile(world.y[anchor], SPIRAL[k + 1], side, height);
                if (!HasFreeRing(world, blocked, tileX, tileY, side)) continue;
                if (IsNearNode(world, tileX, tileY, side)) continue;
                if (IsOnHarvestLane(world, player, roles, tileX, tileY, side)) continue;
                // tileY * width + tileX < 4096 * 4096: fits an int.
                if (CanPlaceStructure(world, player, typeIndex, tileX, tileY)) return tileY * width + tileX;
            }
            return NO_SITE;
        }

        /// Top-left tile, on one axis, of a footprint of `side` tiles whose centre is `offset` tiles
        /// from the anchor's centre `anchor` (fixed point). On the far half of the map the spiral is
        /// mirrored: the site is the mirror image of the one found from the mirrored anchor, so bases
        /// at point-symmetric starts get point-symmetric layouts.
        private static int SpiralTile(int anchor, int offset, int side, int mapSide)
        {
            int mapLength = mapSide << FP_SHIFT;
            bool nearHalf = 2 * anchor < mapLength;
            int fromEdge = nearHalf ? anchor : mapLength - anchor;
            // Rounds the footprint centre to the nearest tile boundary or tile centre that fits the side.
            // The sum can be negative: >> is the arithmetic shift (floor) in both languages; never a division.
            int tile = (fromEdge + (offset << FP_SHIFT) - (side << (FP_SHIFT - 1)) + HALF_TILE) >> FP_SHIFT;
            return nearHalf ? tile : mapSide - side - tile;
        }

        /// Map tiles that are impassable or covered by a live structure.
        private static void MarkBlockedTiles(WorldState world, Roles roles, byte[] blocked)
        {
            int width = world.config.map.width;
            byte[] passable = world.config.map.passable;
            for (int t = 0; t < passable.Length; t++) blocked[t] = (byte)(passable[t] == 1 ? 0 : 1);
            for (int i = 0; i < world.highWater; i++)
            {
                if (world.alive[i] != 1) continue;
                int side = roles.footprint[world.typeIndex[i]];
                if (side == 0) continue;
                // A structure's centre is tileX * FP_ONE + side * FP_ONE / 2.
                int left = (world.x[i] >> FP_SHIFT) - (side >> 1);
                int top = (world.y[i] >> FP_SHIFT) - (side >> 1);
                for (int ty = top; ty < top + side; ty++) FillRange(blocked, 1, ty * width + left, ty * width + left + side);
            }
        }

        /// JS: TypedArray.prototype.fill(value, start, end). A negative index counts from the end,
        /// both indices are clamped to [0, length], and it never throws.
        private static void FillRange(byte[] a, byte value, int start, int end)
        {
            int length = a.Length;
            int first = start < 0 ? Max(length + start, 0) : Min(start, length);
            int stop = end < 0 ? Max(length + end, 0) : Min(end, length);
            for (int t = first; t < stop; t++) a[t] = value;
        }

        /// The footprint and the ring of one tile around it are inside the map and not blocked.
        private static bool HasFreeRing(WorldState world, byte[] blocked, int tileX, int tileY, int side)
        {
            int width = world.config.map.width;
            int height = world.config.map.height;
            if (tileX < 1 || tileY < 1 || tileX + side + 1 > width || tileY + side + 1 > height) return false;
            for (int ty = tileY - 1; ty <= tileY + side; ty++)
            {
                for (int tx = tileX - 1; tx <= tileX + side; tx++)
                {
                    if (blocked[ty * width + tx] == 1) return false;
                }
            }
            return true;
        }

        /// A resource node lies within NODE_CLEARANCE_TILES (Chebyshev) of the footprint.
        private static bool IsNearNode(WorldState world, int tileX, int tileY, int side)
        {
            int low = -NODE_CLEARANCE_TILES;
            for (int n = 0; n < world.resourceCount; n++)
            {
                int dx = world.resourceTileX[n] - tileX;
                int dy = world.resourceTileY[n] - tileY;
                if (dx >= low && dx < side + NODE_CLEARANCE_TILES && dy >= low && dy < side + NODE_CLEARANCE_TILES) return true;
            }
            return false;
        }

        /// The footprint, grown by LANE_HALF_WIDTH_TILES, touches a harvest lane of the player.
        private static bool IsOnHarvestLane(WorldState world, int player, Roles roles, int tileX, int tileY, int side)
        {
            int left = tileX - LANE_HALF_WIDTH_TILES;
            int top = tileY - LANE_HALF_WIDTH_TILES;
            int right = tileX + side - 1 + LANE_HALF_WIDTH_TILES;
            int bottom = tileY + side - 1 + LANE_HALF_WIDTH_TILES;
            int width = world.config.map.width;
            int height = world.config.map.height;
            for (int d = 0; d < world.highWater; d++)
            {
                if (world.alive[d] != 1 || world.owner[d] != player || roles.isDropOff[world.typeIndex[d]] != 1) continue;
                int fromX = MirroredTileOf(world.x[d], width);
                int fromY = MirroredTileOf(world.y[d], height);
                for (int n = 0; n < world.resourceCount; n++)
                {
                    int dx = world.resourceTileX[n] - fromX;
                    int dy = world.resourceTileY[n] - fromY;
                    int steps = Max(Abs(dx), Abs(dy));
                    if (steps > LANE_REACH_TILES) continue;
                    // One sample per tile along the longer axis covers every tile the line crosses.
                    for (int k = 0; k <= steps; k++)
                    {
                        // JS: Math.trunc(a / b); C# int division cuts toward zero too. |dx * k| <= 28 * 28.
                        int x = fromX + (dx * k) / Max(1, steps);
                        int y = fromY + (dy * k) / Max(1, steps);
                        if (x >= left && x <= right && y >= top && y <= bottom) return true;
                    }
                }
            }
            return false;
        }

        /// The tile, on one axis, that holds the fixed-point `position`. A position on a tile boundary
        /// (the centre of an even footprint) goes to the tile on the side of the nearer map edge, so
        /// that point-symmetric positions give point-symmetric tiles.
        private static int MirroredTileOf(int position, int mapSide)
        {
            bool nearHalf = 2 * position < (mapSide << FP_SHIFT);
            return nearHalf ? position >> FP_SHIFT : (position - 1) >> FP_SHIFT;
        }
    }
}
