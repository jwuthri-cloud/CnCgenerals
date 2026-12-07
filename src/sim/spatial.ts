// Uniform grids of buckets over live entities, rebuilt each tick with a counting sort.
// A grid has one or more layers of square cells; each entity goes into the layer of its
// owner. Each bucket lists its entities by ascending index. A grid may leave out some types.
import { FP_SHIFT } from './constants.ts';

export type SpatialGrid = {
  /** Cell side in fixed point is 1 << cellShift. */
  readonly cellShift: number;
  readonly columns: number;
  readonly rows: number;
  /** Cells per layer: columns * rows. */
  readonly cells: number;
  readonly layers: number;
  /** Layer per player. */
  readonly layerOf: Uint8Array;
  /** Per type: 1 = entities of this type are not in the grid. */
  readonly skipType: Uint8Array;
  /** Bucket b = layer * cells + cell holds entities[bucketStart[b] .. bucketStart[b + 1] - 1]. */
  readonly bucketStart: Int32Array;
  readonly entities: Int32Array;
  /** Scratch: the bucket of each live entity, written by the counting pass. */
  readonly entityBucket: Int32Array;
};

/**
 * A grid over a map of `widthTiles` x `heightTiles` with cells of 2^tilesPerCellShift tiles.
 * `layerOf` gives the layer of each player; its largest value plus one is the layer count.
 * `skipType` marks the types left out of the grid.
 */
export function createGrid(
  widthTiles: number,
  heightTiles: number,
  tilesPerCellShift: number,
  layerOf: Uint8Array,
  skipType: Uint8Array,
  capacity: number,
): SpatialGrid {
  const columns = (widthTiles + (1 << tilesPerCellShift) - 1) >> tilesPerCellShift;
  const rows = (heightTiles + (1 << tilesPerCellShift) - 1) >> tilesPerCellShift;
  const cells = columns * rows;
  let layers = 1;
  for (const layer of layerOf) layers = Math.max(layers, layer + 1);
  return {
    cellShift: FP_SHIFT + tilesPerCellShift,
    columns,
    rows,
    cells,
    layers,
    layerOf,
    skipType,
    bucketStart: new Int32Array(layers * cells + 1),
    entities: new Int32Array(capacity),
    entityBucket: new Int32Array(capacity),
  };
}

/** First grid column touched by [x - reach, x + reach], clamped to the grid. */
export function firstColumn(grid: SpatialGrid, x: number, reach: number): number {
  return Math.max(0, (x - reach) >> grid.cellShift);
}

export function lastColumn(grid: SpatialGrid, x: number, reach: number): number {
  return Math.min(grid.columns - 1, (x + reach) >> grid.cellShift);
}

export function firstRow(grid: SpatialGrid, y: number, reach: number): number {
  return Math.max(0, (y - reach) >> grid.cellShift);
}

export function lastRow(grid: SpatialGrid, y: number, reach: number): number {
  return Math.min(grid.rows - 1, (y + reach) >> grid.cellShift);
}

export function rebuildGrid(
  grid: SpatialGrid,
  alive: Uint8Array,
  typeIndex: Uint16Array,
  owner: Uint8Array,
  x: Int32Array,
  y: Int32Array,
  highWater: number,
): void {
  const { cellShift, columns, cells, layerOf, skipType, bucketStart, entities, entityBucket } = grid;
  const buckets = bucketStart.length - 1;
  bucketStart.fill(0);
  let count = 0;
  for (let i = 0; i < highWater; i++) {
    if (alive[i] !== 1 || skipType[typeIndex[i]] === 1) continue;
    const bucket = layerOf[owner[i]] * cells + (y[i] >> cellShift) * columns + (x[i] >> cellShift);
    entityBucket[i] = bucket;
    bucketStart[bucket] += 1;
    count += 1;
  }
  // Running sum: bucketStart[b] becomes the end of bucket b.
  for (let b = 1; b < buckets; b++) bucketStart[b] += bucketStart[b - 1];
  bucketStart[buckets] = count;
  // Filling each bucket from its end with descending indices leaves bucketStart[b] at the
  // start of bucket b and the bucket in ascending index order.
  for (let i = highWater - 1; i >= 0; i--) {
    if (alive[i] !== 1 || skipType[typeIndex[i]] === 1) continue;
    const bucket = entityBucket[i];
    bucketStart[bucket] -= 1;
    entities[bucketStart[bucket]] = i;
  }
}
