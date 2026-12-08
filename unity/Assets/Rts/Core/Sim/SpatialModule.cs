// Port of src/sim/spatial.ts (docs/unity/port-conventions.md).
// Uniform grids of buckets over live entities, rebuilt each tick with a counting sort.
// A grid has one or more layers of square cells; each entity goes into the layer of its
// owner. Each bucket lists its entities by ascending index. A grid may leave out some types.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;

namespace Rts.Sim
{
    public static class SpatialModule
    {
        // A grid over a map of `widthTiles` x `heightTiles` with cells of 2^tilesPerCellShift tiles.
        // `layerOf` gives the layer of each player; its largest value plus one is the layer count.
        // `skipType` marks the types left out of the grid.
        public static SpatialGrid CreateGrid(
            int widthTiles,
            int heightTiles,
            int tilesPerCellShift,
            byte[] layerOf,
            byte[] skipType,
            int capacity)
        {
            int columns = (widthTiles + (1 << tilesPerCellShift) - 1) >> tilesPerCellShift;
            int rows = (heightTiles + (1 << tilesPerCellShift) - 1) >> tilesPerCellShift;
            // cells <= 2048 * 2048 = 2^22 for a map side <= 4096 and tilesPerCellShift >= 1.
            int cells = columns * rows;
            int layers = 1;
            foreach (byte layer in layerOf) layers = Max(layers, layer + 1);
            return new SpatialGrid
            {
                cellShift = FP_SHIFT + tilesPerCellShift,
                columns = columns,
                rows = rows,
                cells = cells,
                layers = layers,
                layerOf = layerOf,
                skipType = skipType,
                // layers <= 256: the product stays below 2^31 for tilesPerCellShift >= 1 (checked: throws past it).
                bucketStart = new int[layers * cells + 1],
                entities = new int[capacity],
                entityBucket = new int[capacity],
            };
        }

        /// First grid column touched by [x - reach, x + reach], clamped to the grid.
        public static int FirstColumn(SpatialGrid grid, int x, int reach)
        {
            // x - reach can be negative: >> on int is the arithmetic shift in both languages.
            return Max(0, (x - reach) >> grid.cellShift);
        }

        public static int LastColumn(SpatialGrid grid, int x, int reach)
        {
            return Min(grid.columns - 1, (x + reach) >> grid.cellShift);
        }

        public static int FirstRow(SpatialGrid grid, int y, int reach)
        {
            return Max(0, (y - reach) >> grid.cellShift);
        }

        public static int LastRow(SpatialGrid grid, int y, int reach)
        {
            return Min(grid.rows - 1, (y + reach) >> grid.cellShift);
        }

        public static void RebuildGrid(
            SpatialGrid grid,
            byte[] alive,
            ushort[] typeIndex,
            byte[] owner,
            int[] x,
            int[] y,
            int highWater)
        {
            int cellShift = grid.cellShift;
            int columns = grid.columns;
            int cells = grid.cells;
            byte[] layerOf = grid.layerOf;
            byte[] skipType = grid.skipType;
            int[] bucketStart = grid.bucketStart;
            int[] entities = grid.entities;
            int[] entityBucket = grid.entityBucket;
            int buckets = bucketStart.Length - 1;
            // TS: bucketStart.fill(0), the last entry included.
            Array.Clear(bucketStart, 0, bucketStart.Length);
            int count = 0;
            for (int i = 0; i < highWater; i++)
            {
                if (alive[i] != 1 || skipType[typeIndex[i]] == 1) continue;
                int bucket = layerOf[owner[i]] * cells + (y[i] >> cellShift) * columns + (x[i] >> cellShift);
                entityBucket[i] = bucket;
                bucketStart[bucket] += 1;
                count += 1;
            }
            // Running sum: bucketStart[b] becomes the end of bucket b.
            for (int b = 1; b < buckets; b++) bucketStart[b] += bucketStart[b - 1];
            bucketStart[buckets] = count;
            // Filling each bucket from its end with descending indices leaves bucketStart[b] at the
            // start of bucket b and the bucket in ascending index order.
            for (int i = highWater - 1; i >= 0; i--)
            {
                if (alive[i] != 1 || skipType[typeIndex[i]] == 1) continue;
                int bucket = entityBucket[i];
                bucketStart[bucket] -= 1;
                entities[bucketStart[bucket]] = i;
            }
        }
    }

    public sealed class SpatialGrid
    {
        /// Cell side in fixed point is 1 << cellShift.
        public int cellShift;
        public int columns;
        public int rows;
        /// Cells per layer: columns * rows.
        public int cells;
        public int layers;
        /// Layer per player.
        public byte[] layerOf;
        /// Per type: 1 = entities of this type are not in the grid.
        public byte[] skipType;
        /// Bucket b = layer * cells + cell holds entities[bucketStart[b] .. bucketStart[b + 1] - 1].
        public int[] bucketStart;
        public int[] entities;
        /// Scratch: the bucket of each live entity, written by the counting pass.
        public int[] entityBucket;
    }
}
