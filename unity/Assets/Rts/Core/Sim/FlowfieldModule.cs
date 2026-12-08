// Port of src/sim/flowfield.ts (docs/unity/port-conventions.md).
// Flow fields: one per goal tile, built by a bucket-queue Dijkstra (costs 10 straight, 14
// diagonal) and cached with least-recently-used eviction of fields that no unit uses.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.DirectionsModule;
using static Rts.Sim.SymmetryModule;

namespace Rts.Sim
{
    public static class FlowfieldModule
    {
        // Ring size of the bucket queue: larger than the largest step cost (14).
        private const int BUCKET_COUNT = 16;
        private const int BUCKET_MASK = BUCKET_COUNT - 1;
        private const int NONE = -1;
        private const int UNSEEN = 0;
        private const int QUEUED = 1;
        private const int SETTLED = 2;

        public static FlowCache CreateFlowCache(MapData map)
        {
            // tiles <= 4096 * 4096 = 2^24.
            int tiles = map.width * map.height;
            byte[] stepMask = BuildStepMask(map);
            // TS: Int32Array.from(DIR_DX, (dx, d) => DIR_DY[d] * map.width + dx)
            int[] stepOffset = new int[DIR_DX.Length];
            for (int d = 0; d < DIR_DX.Length; d++) stepOffset[d] = DIR_DY[d] * map.width + DIR_DX[d];
            return new FlowCache
            {
                goalTiles = new List<int>(),
                directions = new List<byte[]>(),
                lastUse = new List<long>(),
                refs = new List<int>(),
                useClock = 0,
                stepMask = stepMask,
                stepOffset = stepOffset,
                cost = new int[tiles],
                mark = new byte[tiles],
                next = new int[tiles],
                prev = new int[tiles],
                bucketHead = new int[BUCKET_COUNT],
            };
        }

        /// The tile itself if passable, otherwise the nearest passable tile by square rings
        /// (Chebyshev distance); ties go to the lowest tile index when `tile` is on the near half of
        /// the map and to the highest on the far half (isFarTile), so the rule commutes with a half turn.
        public static int ResolveGoalTile(MapData map, int tile)
        {
            int width = map.width;
            int height = map.height;
            byte[] passable = map.passable;
            if (passable[tile] == 1) return tile;
            int tx = tile % width;
            // TS: Math.floor(tile / width); tile and width are never negative.
            int ty = tile / width;
            int maxRing = Max(width, height);
            bool farHalf = IsFarTile(tile, width * height);
            for (int ring = 1; ring < maxRing; ring++)
            {
                // Scanning rows top to bottom and columns left to right meets tiles by ascending index:
                // the near half keeps the first passable tile of the ring, the far half the last.
                int found = -1;
                for (int y = ty - ring; y <= ty + ring; y++)
                {
                    if (y < 0 || y >= height) continue;
                    bool fullRow = y == ty - ring || y == ty + ring;
                    int step = fullRow ? 1 : 2 * ring;
                    for (int x = tx - ring; x <= tx + ring; x += step)
                    {
                        if (x < 0 || x >= width || passable[y * width + x] != 1) continue;
                        if (!farHalf) return y * width + x;
                        found = y * width + x;
                    }
                }
                if (found != -1) return found;
            }
            throw new SimException("resolveGoalTile: the map has no passable tile");
        }

        /// Slot of the field toward `goalTile` (passable), building it if needed. Marks it as used.
        public static int AcquireField(FlowCache cache, int goalTile)
        {
            // long: the clock counts every call of the game (see FlowCache.useClock).
            cache.useClock += 1;
            int slot = IndexOf(cache.goalTiles, goalTile);
            if (slot == NONE)
            {
                slot = ChooseSlot(cache);
                cache.goalTiles[slot] = goalTile;
                BuildField(cache, goalTile, cache.directions[slot]);
            }
            cache.lastUse[slot] = cache.useClock;
            return slot;
        }

        public static void AddFieldRef(FlowCache cache, int slot)
        {
            cache.refs[slot] += 1;
        }

        public static void ReleaseFieldRef(FlowCache cache, int slot)
        {
            if (cache.refs[slot] <= 0) throw new SimException("releaseFieldRef: flow field slot " + slot + " has no reference");
            cache.refs[slot] -= 1;
        }

        /// Recomputes the allowed steps of the tiles in [x0, x1] x [y0, y1] and of their neighbours,
        /// after the passable tiles of `map` changed inside that rectangle.
        public static void UpdateStepMask(FlowCache cache, MapData map, int x0, int y0, int x1, int y1)
        {
            int fromX = Max(0, x0 - 1);
            int toX = Min(map.width - 1, x1 + 1);
            int toY = Min(map.height - 1, y1 + 1);
            for (int ty = Max(0, y0 - 1); ty <= toY; ty++)
            {
                // StepBits is in 0..255: the store into the byte array does not wrap.
                for (int tx = fromX; tx <= toX; tx++) cache.stepMask[ty * map.width + tx] = (byte)StepBits(map, tx, ty);
            }
        }

        /// After a change of the step mask: rebuilds every field that an order uses and forgets the
        /// others, so that they are built again with the new mask when a command next asks for them.
        public static void RebuildFieldsInUse(FlowCache cache)
        {
            for (int slot = 0; slot < cache.goalTiles.Count; slot++)
            {
                if (cache.refs[slot] > 0)
                {
                    BuildField(cache, cache.goalTiles[slot], cache.directions[slot]);
                }
                else
                {
                    cache.goalTiles[slot] = NONE;
                    cache.lastUse[slot] = 0;
                }
            }
        }

        /// A forgotten slot if there is one (the lowest); else a new slot while the cache holds fewer
        /// than FLOW_CACHE_SIZE fields; otherwise the least recently used field that no unit uses.
        /// When every field is in use the cache grows, because evicting a field that units still
        /// follow would leave them without directions.
        private static int ChooseSlot(FlowCache cache)
        {
            int forgotten = IndexOf(cache.goalTiles, NONE);
            if (forgotten != NONE) return forgotten;
            int slots = cache.goalTiles.Count;
            if (slots >= FLOW_CACHE_SIZE)
            {
                int victim = NONE;
                for (int s = 0; s < slots; s++)
                {
                    // Strict <: ties go to the lowest slot.
                    if (cache.refs[s] == 0 && (victim == NONE || cache.lastUse[s] < cache.lastUse[victim])) victim = s;
                }
                if (victim != NONE) return victim;
            }
            // Four parallel lists: always grow all four, in this order.
            cache.goalTiles.Add(NONE);
            cache.directions.Add(new byte[cache.cost.Length]);
            cache.lastUse.Add(0);
            cache.refs.Add(0);
            return slots;
        }

        /// The allowed steps of every tile; updateStepMask keeps them current when tiles get blocked or free.
        private static byte[] BuildStepMask(MapData map)
        {
            byte[] mask = new byte[map.width * map.height];
            for (int ty = 0; ty < map.height; ty++)
            {
                for (int tx = 0; tx < map.width; tx++) mask[ty * map.width + tx] = (byte)StepBits(map, tx, ty);
            }
            return mask;
        }

        private static int StepBits(MapData map, int x, int y)
        {
            int bits = 0;
            for (int d = 0; d < DIRECTION_COUNT; d++)
            {
                if (CanStep(map, x, y, d)) bits |= 1 << d;
            }
            return bits;
        }

        /// Moving from (x, y) along `direction` stays on the map, enters a passable tile and cuts no corner.
        private static bool CanStep(MapData map, int x, int y, int direction)
        {
            int width = map.width;
            int height = map.height;
            byte[] passable = map.passable;
            int nx = x + DIR_DX[direction];
            int ny = y + DIR_DY[direction];
            if (nx < 0 || ny < 0 || nx >= width || ny >= height) return false;
            if (passable[ny * width + nx] != 1) return false;
            if (!IsDiagonal(direction)) return true;
            return passable[y * width + nx] == 1 && passable[ny * width + x] == 1;
        }

        // TS parameter `out`: a C# keyword, renamed `out_`.
        private static void BuildField(FlowCache cache, int goalTile, byte[] out_)
        {
            ComputeCosts(cache, goalTile);
            WriteDirections(cache, goalTile, out_);
        }

        private static void ComputeCosts(FlowCache cache, int goalTile)
        {
            int[] cost = cache.cost;
            byte[] mark = cache.mark;
            int[] bucketHead = cache.bucketHead;
            byte[] stepMask = cache.stepMask;
            int[] stepOffset = cache.stepOffset;
            // TS: mark.fill(UNSEEN), with UNSEEN = 0. cost is not cleared between builds.
            Array.Clear(mark, 0, mark.Length);
            // TS: bucketHead.fill(NONE)
            for (int b = 0; b < bucketHead.Length; b++) bucketHead[b] = NONE;
            cost[goalTile] = 0;
            mark[goalTile] = (byte)QUEUED;
            LinkTile(cache, goalTile, 0);
            int queued = 1;
            // current <= the largest cost + 1 < 14 * 2^24 + 1 < 2^28.
            for (int current = 0; queued > 0; current++)
            {
                int bucket = current & BUCKET_MASK;
                while (bucketHead[bucket] != NONE)
                {
                    int tile = bucketHead[bucket];
                    UnlinkTile(cache, tile, bucket);
                    queued -= 1;
                    mark[tile] = (byte)SETTLED;
                    int steps = stepMask[tile];
                    for (int d = 0; d < DIRECTION_COUNT; d++)
                    {
                        if ((steps & (1 << d)) == 0) continue;
                        int neighbor = tile + stepOffset[d];
                        if (mark[neighbor] == SETTLED) continue;
                        int candidate = current + DIR_COST[d];
                        if (mark[neighbor] == QUEUED)
                        {
                            if (candidate >= cost[neighbor]) continue;
                            UnlinkTile(cache, neighbor, cost[neighbor] & BUCKET_MASK);
                        }
                        else
                        {
                            mark[neighbor] = (byte)QUEUED;
                            queued += 1;
                        }
                        cost[neighbor] = candidate;
                        LinkTile(cache, neighbor, candidate & BUCKET_MASK);
                    }
                }
            }
        }

        /// Each reachable tile points to the neighbor with the lowest cost-to-goal plus step cost. Ties
        /// go to the first direction counted from 0 when the goal is on the near half of the map and
        /// from 4 when it is on the far half (isFarTile), so the field toward the half-turned goal is
        /// the half-turned field.
        // TS parameter `out`: a C# keyword, renamed `out_`.
        private static void WriteDirections(FlowCache cache, int goalTile, byte[] out_)
        {
            int[] cost = cache.cost;
            byte[] mark = cache.mark;
            byte[] stepMask = cache.stepMask;
            int[] stepOffset = cache.stepOffset;
            int firstDirection = IsFarTile(goalTile, out_.Length) ? DIRECTION_COUNT >> 1 : 0;
            for (int tile = 0; tile < out_.Length; tile++)
            {
                if (mark[tile] != SETTLED || tile == goalTile)
                {
                    out_[tile] = (byte)NO_PATH;
                    continue;
                }
                int steps = stepMask[tile];
                int best = NO_PATH;
                int bestCost = 0;
                for (int k = 0; k < DIRECTION_COUNT; k++)
                {
                    int d = (k + firstDirection) & (DIRECTION_COUNT - 1);
                    if ((steps & (1 << d)) == 0) continue;
                    int total = cost[tile + stepOffset[d]] + DIR_COST[d];
                    if (best == NO_PATH || total < bestCost)
                    {
                        best = d;
                        bestCost = total;
                    }
                }
                // best is 0..7 or NO_PATH (255): the store does not wrap.
                out_[tile] = (byte)best;
            }
        }

        private static void LinkTile(FlowCache cache, int tile, int bucket)
        {
            int[] next = cache.next;
            int[] prev = cache.prev;
            int[] bucketHead = cache.bucketHead;
            int head = bucketHead[bucket];
            next[tile] = head;
            prev[tile] = NONE;
            if (head != NONE) prev[head] = tile;
            bucketHead[bucket] = tile;
        }

        private static void UnlinkTile(FlowCache cache, int tile, int bucket)
        {
            int[] next = cache.next;
            int[] prev = cache.prev;
            int[] bucketHead = cache.bucketHead;
            if (prev[tile] != NONE) next[prev[tile]] = next[tile];
            else bucketHead[bucket] = next[tile];
            if (next[tile] != NONE) prev[next[tile]] = prev[tile];
        }
    }

    public sealed class FlowCache
    {
        /// Per slot: the goal tile of the field (always passable), or NONE for a forgotten field.
        public List<int> goalTiles;
        /// Per slot: one direction (0 to 7) per tile toward the goal; NO_PATH at the goal and where unreachable.
        public List<byte[]> directions;
        /// Per slot: value of `useClock` when a command last used the field.
        public List<long> lastUse; // long: see useClock
        /// Per slot: number of units whose order uses the field.
        public List<int> refs;
        // long: +1 per AcquireField call for the whole game; no bound below 2^31 is proven (a JS number is exact).
        public long useClock;
        /// Per tile: bit d is set when a step in direction d is allowed (see canStep).
        public byte[] stepMask;
        /// Per direction: tile index offset of one step.
        public int[] stepOffset;
        // Scratch for building, shared by all fields.
        public int[] cost;
        public byte[] mark;
        public int[] next;
        public int[] prev;
        public int[] bucketHead;
    }
}
