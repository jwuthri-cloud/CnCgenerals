// Map generator (docs/spike/match-spec.md, section 6). Writes height.png, blend.png and
// entities.json of maps/<name>/ from a seeded integer generator; the same arguments give
// byte-identical files.
//
// Layout: two bases in opposite corners on flattened ground, a river along the other
// diagonal with three fords (a wide one in the middle, a narrow one on each flank), two
// ridges per side that split the roads from each base, and gentle hills. Capture points
// (milestone-1 section 3.7): per player a Pump Station near the base, and on each half a Pump
// Station and a Radar Mast in the middle. Oil seeps: per player two in the base and one in the middle.
// Every feature is built so that a half turn maps the map onto itself.
//
// Usage: node tools/make-map.mjs --name <name> --seed <n> --size <n> [--maps-dir <dir>]

import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { parseArgs } from 'node:util';
import { encodePng } from './lib/png.mjs';
import { MATCH_DATA } from '../src/data/match-data.ts';
import { MAP_MAX_SIDE, MAP_NAME_PATTERN } from '../src/match/map-file.ts';

const MIN_SIZE = 96;
const DEFAULT_MAPS_DIR = join(import.meta.dirname, '..', 'maps');

// Heights are 0..255. The bake marks tiles below WATER_LEVEL, or steeper than MAX_SLOPE
// to a 4-neighbour, as impassable.
const WATER_LEVEL = 48;
const MAX_SLOPE = 7;
const LAND_BASE = 92;
// Hills: two layers of value noise, broad and fine.
const HILL_LAYERS = [
  { layer: 1, spacing: 24, amplitude: 72 },
  { layer: 2, spacing: 9, amplitude: 16 },
];
const RIVER_BED = WATER_LEVEL - 16;

// Feature sizes. River and ford sizes are measured along the diagonal axes
// d = x + y - (size - 1) and t = x - y, where one unit is 1/sqrt(2) of a tile.
const RIVER_HALF_WIDTH = 6;
const RIVER_BANK_SLOPE = 3; // height per d unit outside the river bed
const RIVER_WIGGLE = 10; // largest shift of the river's centre line, in d units
const FORD_TOP = WATER_LEVEL + 10;
const FORD_SLOPE = 5; // height per t unit at the sides of a ford
const CENTRE_FORD_HALF_WIDTH = 14;
const FLANK_FORD_HALF_WIDTH = 7;
// A ridge is a cone-shaped wall, steep everywhere, so that no walkable strip forms on its crest.
const RIDGE_HEIGHT = 60;
const RIDGE_RADIUS = 3; // tiles from the crest line to the foot of a ridge

// Bases: the headquarters centre sits START_MARGIN tiles from two edges.
const START_MARGIN = 18;
const FLAT_RADIUS = 9; // fully flat up to this many tiles from the centre
const FLAT_FADE = 10; // then blends back into the terrain over this many tiles

// Resource nodes of player 0 as offsets from its headquarters' top-left tile.
// Distances from the headquarters centre: about 9.6, 9.6 and 25.7 tiles.
const NEAR_NODE_OFFSETS = [[11, 0], [0, 11]];
const FAR_NODE_OFFSET = [27, -2];
const BASE_NODE_AMOUNT = 12_000;
const MIDDLE_NODE_AMOUNT = 20_000;
const MIDDLE_NODE_SPREAD = 11; // the two middle nodes are this many tiles apart on each axis

// Capture points and oil seeps of player 0. A base offset is from its headquarters' top-left
// tile; a middle position is on a 128-tile map, scaled to the map size. Each lands on the first
// free passable tile found ring by ring around it (placeTile), and is mirrored for player 1.
const BASE_PUMP_OFFSET = [14, 14]; // about 17 tiles from the headquarters centre
const MIDDLE_PUMP_128 = [54, 50];
const MIDDLE_RADAR_128 = [38, 69];
const BASE_SEEP_OFFSETS = [[8, 4], [4, 8]];
const MIDDLE_SEEP_128 = [48, 58];
const POINT_SEARCH_RINGS = 6;

// Positions on a 128-tile map, scaled to the map size.
const FLANK_FORD_T_128 = 54; // t of the flank fords; the middle ford is at t = 0
/** Ridge crest lines of player 0's half. */
const RIDGES_128 = [
  [[30, 47], [47, 30]], // across the direct road from the base to the middle ford
  [[58, 6], [66, 22]], // on the road along the top edge to the flank ford
];

function parseOptions(argv) {
  const { values } = parseArgs({
    args: argv,
    strict: true,
    options: {
      name: { type: 'string' },
      seed: { type: 'string' },
      size: { type: 'string' },
      'maps-dir': { type: 'string' },
    },
  });
  if (values.name === undefined || !MAP_NAME_PATTERN.test(values.name)) {
    throw new Error(`--name must match ${MAP_NAME_PATTERN}, got ${values.name}`);
  }
  return {
    name: values.name,
    seed: parseInteger(values.seed, '--seed', 0, 0xffffffff),
    size: parseInteger(values.size, '--size', MIN_SIZE, MAP_MAX_SIDE),
    mapsDir: values['maps-dir'] ?? DEFAULT_MAPS_DIR,
  };
}

function parseInteger(text, flag, min, max) {
  if (text === undefined || !/^\d+$/.test(text)) throw new Error(`${flag} must be a non-negative integer, got ${text}`);
  const value = Number(text);
  if (value < min || value > max) throw new Error(`${flag} must be in [${min}, ${max}], got ${value}`);
  return value;
}

/** 32-bit integer hash (multiply and xor-shift rounds). */
function mix(h) {
  h ^= h >>> 16;
  h = Math.imul(h, 0x7feb352d);
  h ^= h >>> 15;
  h = Math.imul(h, 0x846ca68b);
  h ^= h >>> 16;
  return h >>> 0;
}

/** A value in 0..255 for one lattice point of one noise layer. */
function latticeValue(seed, layer, ix, iy) {
  let h = mix(seed ^ 0x9e3779b9);
  h = mix(h ^ Math.imul(layer, 0x27d4eb2f));
  h = mix(h ^ Math.imul(ix, 0x165667b1));
  h = mix(h ^ Math.imul(iy, 0x61c88647));
  return h & 0xff;
}

/** Smoothstep weight of `f` in [0, spacing), scaled to 0..1024. */
function smoothWeight(f, spacing) {
  return Math.floor((f * f * (3 * spacing - 2 * f) * 1024) / (spacing * spacing * spacing));
}

/** 2D value noise in 0..amplitude, from lattice points every `spacing` tiles. */
function valueNoise(seed, layer, x, y, spacing, amplitude) {
  const ix = Math.floor(x / spacing);
  const iy = Math.floor(y / spacing);
  const sx = smoothWeight(x - ix * spacing, spacing);
  const sy = smoothWeight(y - iy * spacing, spacing);
  const v00 = latticeValue(seed, layer, ix, iy);
  const v10 = latticeValue(seed, layer, ix + 1, iy);
  const v01 = latticeValue(seed, layer, ix, iy + 1);
  const v11 = latticeValue(seed, layer, ix + 1, iy + 1);
  const top = v00 * 1024 + (v10 - v00) * sx;
  const bottom = v01 * 1024 + (v11 - v01) * sx;
  const value = top * 1024 + (bottom - top) * sy; // 0 .. 255 * 2^20
  return Math.floor((value * amplitude) / (255 << 20));
}

/** 1D value noise in -amplitude..amplitude. */
function lineNoise(seed, layer, t, spacing, amplitude) {
  return valueNoise(seed, layer, t, 0, spacing, 2 * amplitude) - amplitude;
}

function isqrt(n) {
  let root = Math.floor(Math.sqrt(n));
  while (root * root > n) root--;
  while ((root + 1) * (root + 1) <= n) root++;
  return root;
}

function clamp(value, min, max) {
  return Math.max(min, Math.min(max, value));
}

/** Everything that depends on the map size and seed only. */
function createLayout(seed, size) {
  const footprint = startFootprint();
  if (footprint === undefined) throw new Error('match data: the start type is not a structure');
  const last = size - 1;
  const startTile = START_MARGIN - footprint / 2;
  if (!Number.isInteger(startTile)) throw new Error(`headquarters footprint ${footprint} must be even`);
  const scale = (value) => Math.floor((value * size) / 128);
  const ridges = RIDGES_128.map((ridge) => ridge.map(([x, y]) => [scale(x), scale(y)]));
  const flankFord = scale(FLANK_FORD_T_128);
  return {
    seed,
    size,
    last,
    footprint,
    starts: [
      { tileX: startTile, tileY: startTile },
      { tileX: last - (startTile + footprint - 1), tileY: last - (startTile + footprint - 1) },
    ],
    ridges: [...ridges, ...ridges.map((ridge) => ridge.map(([x, y]) => [last - x, last - y]))],
    fords: [
      { t: 0, halfWidth: CENTRE_FORD_HALF_WIDTH },
      { t: flankFord, halfWidth: FLANK_FORD_HALF_WIDTH },
      { t: -flankFord, halfWidth: FLANK_FORD_HALF_WIDTH },
    ],
  };
}

/** Rolling hills; the average with the mirrored tile makes them point-symmetric. */
function hills(layout, x, y) {
  const sample = (px, py) =>
    HILL_LAYERS.reduce(
      (sum, { layer, spacing, amplitude }) => sum + valueNoise(layout.seed, layer, px, py, spacing, amplitude),
      0,
    );
  return LAND_BASE + ((sample(x, y) + sample(layout.last - x, layout.last - y)) >> 1);
}

/** Squared distance in half tiles from the centre of tile (x, y) to the centre of a start footprint. */
function startDistance2(layout, start, x, y) {
  const dx = 2 * x + 1 - (2 * start.tileX + layout.footprint);
  const dy = 2 * y + 1 - (2 * start.tileY + layout.footprint);
  return dx * dx + dy * dy;
}

/** How far the hills blend towards the flat base level: 256 = fully flat, 0 = untouched. */
function flatWeight(layout, x, y) {
  let weight = 0;
  for (const start of layout.starts) {
    const halfTiles = isqrt(startDistance2(layout, start, x, y));
    const fade = (2 * (FLAT_RADIUS + FLAT_FADE) - halfTiles) * 256;
    weight = Math.max(weight, clamp(Math.floor(fade / (2 * FLAT_FADE)), 0, 256));
  }
  return weight;
}

/** Height cap of the river: its bed, banks and fords. Point-symmetric because the wiggle is odd in t. */
function riverCap(layout, x, y) {
  const d = x + y - layout.last;
  const t = x - y;
  // The wiggle is in half d units, so that the banks rise smoothly; g(t) - g(-t) is odd in t.
  const wiggle =
    lineNoise(layout.seed, 3, t, 48, RIVER_WIGGLE) - lineNoise(layout.seed, 3, -t, 48, RIVER_WIGGLE);
  const outsideBed = Math.max(0, Math.abs(2 * d - wiggle) - 2 * RIVER_HALF_WIDTH);
  let cap = RIVER_BED + ((RIVER_BANK_SLOPE * outsideBed) >> 1);
  for (const ford of layout.fords) {
    const fromFord = Math.max(0, Math.abs(t - ford.t) - ford.halfWidth);
    cap = Math.max(cap, FORD_TOP - FORD_SLOPE * fromFord);
  }
  return cap;
}

/** Height the ridges add at (x, y): RIDGE_HEIGHT on a crest line, 0 from RIDGE_RADIUS tiles away. */
function ridgeHeight(layout, x, y) {
  let height = 0;
  for (const [[ax, ay], [bx, by]] of layout.ridges) {
    const vx = bx - ax;
    const vy = by - ay;
    const length2 = vx * vx + vy * vy;
    const along = clamp((x - ax) * vx + (y - ay) * vy, 0, length2);
    // (px, py) is the vector to the nearest crest point times length2; keeps everything in integers.
    const px = (x - ax) * length2 - along * vx;
    const py = (y - ay) * length2 - along * vy;
    // Distance to the crest in 1/16 tiles.
    const distance = isqrt(Math.floor((256 * (px * px + py * py)) / (length2 * length2)));
    const reach = 16 * RIDGE_RADIUS;
    if (distance < reach) height = Math.max(height, Math.floor((RIDGE_HEIGHT * (reach - distance)) / reach));
  }
  return height;
}

function buildHeights(layout) {
  const { size } = layout;
  // One level for both bases keeps them equal; the flat area covers each base centre.
  const centre = layout.starts[0].tileX + layout.footprint / 2;
  const flatLevel = hills(layout, centre, centre);
  const heights = new Uint8Array(size * size);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const weight = flatWeight(layout, x, y);
      const land = (hills(layout, x, y) * (256 - weight) + flatLevel * weight) >> 8;
      const height = Math.min(land, riverCap(layout, x, y)) + ridgeHeight(layout, x, y);
      heights[y * size + x] = clamp(height, 0, 255);
    }
  }
  return heights;
}

function slopeAt(heights, size, x, y) {
  const here = heights[y * size + x];
  let slope = 0;
  if (x > 0) slope = Math.max(slope, Math.abs(here - heights[y * size + x - 1]));
  if (x < size - 1) slope = Math.max(slope, Math.abs(here - heights[y * size + x + 1]));
  if (y > 0) slope = Math.max(slope, Math.abs(here - heights[(y - 1) * size + x]));
  if (y < size - 1) slope = Math.max(slope, Math.abs(here - heights[(y + 1) * size + x]));
  return slope;
}

/** Ground weights for the renderer: red = grass, green = dirt, blue = rock; they sum to 255. */
function buildBlend(layout, heights) {
  const { size } = layout;
  const blend = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const tile = y * size + x;
      const rock = clamp((slopeAt(heights, size, x, y) - 4) * 64, 0, 255);
      const shore = clamp((WATER_LEVEL + 14 - heights[tile]) * 18, 0, 255);
      const dirt = Math.min(255 - rock, Math.max(shore, (flatWeight(layout, x, y) * 3) >> 2));
      blend[tile * 4] = 255 - rock - dirt;
      blend[tile * 4 + 1] = dirt;
      blend[tile * 4 + 2] = rock;
      blend[tile * 4 + 3] = 255;
    }
  }
  return blend;
}

function buildResources(layout) {
  const base = layout.starts[0];
  const node = ([dx, dy], amount) => ({ tileX: base.tileX + dx, tileY: base.tileY + dy, amount });
  const playerZero = [
    ...NEAR_NODE_OFFSETS.map((offset) => node(offset, BASE_NODE_AMOUNT)),
    node(FAR_NODE_OFFSET, BASE_NODE_AMOUNT),
  ];
  const mirror = ({ tileX, tileY, amount }) => ({ tileX: layout.last - tileX, tileY: layout.last - tileY, amount });
  const middleX = (layout.size - 1 - MIDDLE_NODE_SPREAD) >> 1;
  const middle = { tileX: middleX, tileY: middleX + MIDDLE_NODE_SPREAD, amount: MIDDLE_NODE_AMOUNT };
  return [...playerZero, ...playerZero.map(mirror), middle, mirror(middle)];
}

/** The bake's passable rule (tools/bake-map.mjs): not below water, no 4-neighbour more than MAX_SLOPE away. */
function isPassable(heights, size, x, y) {
  return heights[y * size + x] >= WATER_LEVEL && slopeAt(heights, size, x, y) <= MAX_SLOPE;
}

/**
 * The first tile, ring by ring (Chebyshev) around (x, y) and row by row in a ring, that is
 * passable, not used and not its own mirror; it and its mirror become used. Mirrored tiles of a
 * point-symmetric map are passable together, so the mirror needs no check.
 */
function placeTile(layout, heights, used, [x, y]) {
  const { size, last } = layout;
  for (let ring = 0; ring <= POINT_SEARCH_RINGS; ring++) {
    for (let ty = y - ring; ty <= y + ring; ty++) {
      for (let tx = x - ring; tx <= x + ring; tx++) {
        if (Math.max(Math.abs(tx - x), Math.abs(ty - y)) !== ring || tx < 0 || ty < 0 || tx > last || ty > last) continue;
        const tile = ty * size + tx;
        const mirror = (last - ty) * size + (last - tx);
        if (tile === mirror || used.has(tile) || !isPassable(heights, size, tx, ty)) continue;
        used.add(tile);
        used.add(mirror);
        return { tileX: tx, tileY: ty };
      }
    }
  }
  throw new Error(`make-map: no free passable tile within ${POINT_SEARCH_RINGS} tiles of (${x}, ${y})`);
}

/** Tiles of the headquarters footprints with a ring of 2, and the resource nodes: no point or seep goes there. */
function usedTiles(layout, resources) {
  const used = new Set();
  for (const start of layout.starts) {
    for (let y = start.tileY - 2; y < start.tileY + layout.footprint + 2; y++) {
      for (let x = start.tileX - 2; x < start.tileX + layout.footprint + 2; x++) used.add(y * layout.size + x);
    }
  }
  for (const node of resources) used.add(node.tileY * layout.size + node.tileX);
  return used;
}

/** Points and seeps of player 0 and their mirrors; points first, then seeps, each in a fixed order. */
function buildPointsAndSeeps(layout, heights, resources) {
  const base = layout.starts[0];
  const fromBase = ([dx, dy]) => [base.tileX + dx, base.tileY + dy];
  const scaled = ([x, y]) => [Math.floor((x * layout.size) / 128), Math.floor((y * layout.size) / 128)];
  const mirror = ({ tileX, tileY, ...rest }) => ({ ...rest, tileX: layout.last - tileX, tileY: layout.last - tileY });
  const used = usedTiles(layout, resources);
  const point = (kind, at) => ({ kind, ...placeTile(layout, heights, used, at) });
  const playerZeroPoints = [point('pump', fromBase(BASE_PUMP_OFFSET)), point('pump', scaled(MIDDLE_PUMP_128)), point('radar', scaled(MIDDLE_RADAR_128))];
  const playerZeroSeeps = [...BASE_SEEP_OFFSETS.map(fromBase), scaled(MIDDLE_SEEP_128)].map((at) => placeTile(layout, heights, used, at));
  return {
    points: [...playerZeroPoints, ...playerZeroPoints.map(mirror)],
    seeps: [...playerZeroSeeps, ...playerZeroSeeps.map(mirror)],
  };
}

function checkPointSymmetry(heights, size) {
  for (let tile = 0; tile < size * size; tile++) {
    if (heights[tile] !== heights[size * size - 1 - tile]) {
      throw new Error(`make-map: tile ${tile} breaks point symmetry`);
    }
  }
}

function main() {
  const options = parseOptions(process.argv.slice(2));
  const layout = createLayout(options.seed, options.size);
  const heights = buildHeights(layout);
  checkPointSymmetry(heights, options.size);
  const resources = buildResources(layout);
  const { points, seeps } = buildPointsAndSeeps(layout, heights, resources);
  const entities = {
    name: options.name,
    waterLevel: WATER_LEVEL,
    maxSlope: MAX_SLOPE,
    players: layout.starts,
    resources,
    points,
    seeps,
  };
  const dir = join(options.mapsDir, options.name);
  mkdirSync(dir, { recursive: true });
  const size = options.size;
  writeFileSync(join(dir, 'height.png'), encodePng({ width: size, height: size, channels: 1, data: heights }));
  writeFileSync(
    join(dir, 'blend.png'),
    encodePng({ width: size, height: size, channels: 4, data: buildBlend(layout, heights) }),
  );
  writeFileSync(join(dir, 'entities.json'), `${JSON.stringify(entities, null, 2)}\n`);
  console.log(`wrote ${dir}: height.png, blend.png, entities.json (${size} x ${size}, seed ${options.seed})`);
}

main();

/** The footprint of the start structures: every faction's headquarters has the same one, so a map fits every faction. */
function startFootprint() {
  const sides = new Set(MATCH_DATA.factions.map((faction) => MATCH_DATA.unitTypes[faction.startStructure].structure?.footprint));
  if (sides.size !== 1) throw new Error(`match data: the start structures of the factions have different footprints (${[...sides].join(', ')})`);
  return [...sides][0];
}
