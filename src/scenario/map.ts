// Seeded map generator. The map is point-symmetric around its center, so both
// players get the same terrain: a horizontal wall across the middle with three
// gaps forces paths to bend, and scattered blocks add local detours.
// Start areas: top-left corner (player 0) and bottom-right corner (player 1).

import type { MapData } from '../sim/index.ts';
import { createRandom } from './random.ts';
import type { Random } from './random.ts';

export type TileRect = { x: number; y: number; width: number; height: number };

export type GeneratedMap = {
  map: MapData;
  startAreas: readonly [TileRect, TileRect];
};

export const MIN_MAP_SIZE = 64;
export const MAX_MAP_SIZE = 1024;
const START_MARGIN_TILES = 4; // distance from the map edge to a start area
const CLEARANCE_TILES = 4; // obstacle-free border around start areas and the wall
const MIN_GAP_WIDTH_TILES = 6;
const MIN_BLOCK_SIDE_TILES = 2;
const BLOCK_ATTEMPTS_PER_PAIR = 4;

export function generateMap(seed: number, size: number, startAreaTiles: number): GeneratedMap {
  if (!Number.isInteger(size) || size < MIN_MAP_SIZE || size > MAX_MAP_SIZE || size % 2 !== 0) {
    throw new Error(`map size must be an even integer in [${MIN_MAP_SIZE}, ${MAX_MAP_SIZE}], got ${size}`);
  }
  if (!Number.isInteger(startAreaTiles) || startAreaTiles < 1) {
    throw new Error(`start area size must be a positive integer, got ${startAreaTiles}`);
  }
  const wallHalfHeight = Math.max(2, size >> 6);
  const wallTop = (size >> 1) - wallHalfHeight;
  const wallBottom = (size >> 1) + wallHalfHeight; // exclusive
  if (START_MARGIN_TILES + startAreaTiles + CLEARANCE_TILES > wallTop) {
    throw new Error(
      `start areas of ${startAreaTiles} tiles do not fit on a ${size}-tile map; use a larger map or fewer units`,
    );
  }

  const startA: TileRect = { x: START_MARGIN_TILES, y: START_MARGIN_TILES, width: startAreaTiles, height: startAreaTiles };
  const startB = mirrorRect(startA, size);
  const keepClear = [
    expandRect(startA, CLEARANCE_TILES),
    expandRect(startB, CLEARANCE_TILES),
    { x: 0, y: wallTop - CLEARANCE_TILES, width: size, height: wallBottom - wallTop + 2 * CLEARANCE_TILES },
  ];

  const passable = new Uint8Array(size * size).fill(1);
  const random = createRandom(seed);
  buildWall(passable, size, wallTop, wallBottom, random);
  scatterBlocks(passable, size, keepClear, random);

  const map: MapData = { width: size, height: size, passable };
  assertStartAreasConnected(map, startA, startB, seed);
  return { map, startAreas: [startA, startB] };
}

function mirrorRect(rect: TileRect, size: number): TileRect {
  return { x: size - rect.x - rect.width, y: size - rect.y - rect.height, width: rect.width, height: rect.height };
}

function expandRect(rect: TileRect, border: number): TileRect {
  return { x: rect.x - border, y: rect.y - border, width: rect.width + 2 * border, height: rect.height + 2 * border };
}

function overlaps(a: TileRect, b: TileRect): boolean {
  return a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;
}

function fillRect(passable: Uint8Array, size: number, rect: TileRect, value: number): void {
  for (let y = rect.y; y < rect.y + rect.height; y++) {
    passable.fill(value, y * size + rect.x, y * size + rect.x + rect.width);
  }
}

// Wall rows are symmetric around the center, so mirroring a gap's columns
// gives the matching gap on the other side.
function buildWall(passable: Uint8Array, size: number, wallTop: number, wallBottom: number, random: Random): void {
  const wallHeight = wallBottom - wallTop;
  fillRect(passable, size, { x: 0, y: wallTop, width: size, height: wallHeight }, 0);

  const gapWidth = Math.max(MIN_GAP_WIDTH_TILES, (size >> 5) << 1); // even, so the center gap is symmetric
  const center = size >> 1;
  const centerGap: TileRect = { x: center - (gapWidth >> 1), y: wallTop, width: gapWidth, height: wallHeight };
  fillRect(passable, size, centerGap, 1);

  const sideGapMinX = size >> 3;
  const sideGapMaxX = centerGap.x - 2 * gapWidth;
  const sideGap: TileRect = {
    x: sideGapMinX + random.nextInt(sideGapMaxX - sideGapMinX + 1),
    y: wallTop,
    width: gapWidth,
    height: wallHeight,
  };
  fillRect(passable, size, sideGap, 1);
  fillRect(passable, size, mirrorRect(sideGap, size), 1);
}

function scatterBlocks(passable: Uint8Array, size: number, keepClear: readonly TileRect[], random: Random): void {
  const pairCount = (size * size) >> 10;
  const maxSide = Math.max(MIN_BLOCK_SIDE_TILES + 1, size >> 5);
  let placed = 0;
  for (let attempt = 0; attempt < pairCount * BLOCK_ATTEMPTS_PER_PAIR && placed < pairCount; attempt++) {
    const width = MIN_BLOCK_SIDE_TILES + random.nextInt(maxSide - MIN_BLOCK_SIDE_TILES + 1);
    const height = MIN_BLOCK_SIDE_TILES + random.nextInt(maxSide - MIN_BLOCK_SIDE_TILES + 1);
    const block: TileRect = {
      x: random.nextInt(size - width + 1),
      y: random.nextInt(size - height + 1),
      width,
      height,
    };
    const mirrored = mirrorRect(block, size);
    if (keepClear.some((zone) => overlaps(zone, block) || overlaps(zone, mirrored))) continue;
    fillRect(passable, size, block, 0);
    fillRect(passable, size, mirrored, 0);
    placed++;
  }
}

// Four-neighbour flood fill. A four-connected path is always walkable for the
// simulation, which allows diagonal steps only without corner cutting.
function floodFill(map: MapData, startTile: number): Uint8Array {
  const { width, height, passable } = map;
  const reached = new Uint8Array(width * height);
  const queue = new Int32Array(width * height);
  let head = 0;
  let tail = 0;
  const visit = (tile: number): void => {
    if (passable[tile] === 1 && reached[tile] === 0) {
      reached[tile] = 1;
      queue[tail++] = tile;
    }
  };
  visit(startTile);
  while (head < tail) {
    const tile = queue[head++];
    const x = tile % width;
    const y = (tile - x) / width;
    if (x > 0) visit(tile - 1);
    if (x < width - 1) visit(tile + 1);
    if (y > 0) visit(tile - width);
    if (y < height - 1) visit(tile + width);
  }
  return reached;
}

function assertStartAreasConnected(map: MapData, startA: TileRect, startB: TileRect, seed: number): void {
  const reached = floodFill(map, startA.y * map.width + startA.x);
  for (const area of [startA, startB]) {
    for (let y = area.y; y < area.y + area.height; y++) {
      for (let x = area.x; x < area.x + area.width; x++) {
        if (reached[y * map.width + x] !== 1) {
          throw new Error(
            `map for seed ${seed} (size ${map.width}) is invalid: start-area tile (${x}, ${y}) is not reachable from the other start area`,
          );
        }
      }
    }
  }
}
