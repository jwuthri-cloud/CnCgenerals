// Paris map generator (docs/design/map-paris.md). Writes height.png, blend.png and entities.json of
// maps/paris/ for tools/bake-map.mjs, and layout.json, the tile classes and set pieces that the Unity
// greybox (and later the Paris look) draws. No seed and no noise: the same code gives byte-identical files.
//
// Layout: a compressed central Paris on a 160 x 160 grid. The Seine runs west to east across the middle and
// splits around Île de la Cité and Île Saint-Louis; five stone bridges are the only crossings. Haussmann
// blocks are impassable hip-roofed masses, the streets and boulevards between them are the lanes, and the big
// open places are the base sites. Tile y grows to the north (the game camera shows +z up), so rows 0..79 are the
// left bank (south) and rows 80..159 the right bank. Only the left bank is drawn: the right bank is its mirror
// across the river (row y and row 159 - y are equal), so both players get the same map.
//
// Usage: node tools/make-paris.mjs [--maps-dir <dir>]

import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { parseArgs } from 'node:util';
import { encodePng } from './lib/png.mjs';

const NAME = 'paris';
const SIZE = 160;
const LAST = SIZE - 1;
const HALF = SIZE / 2; // rows 0..79 (left bank) are drawn, rows 80..159 (right bank) are their mirror

// Heights: the bake marks a tile impassable below WATER_LEVEL or when a 4-neighbour differs by more than MAX_SLOPE.
const WATER_LEVEL = 48;
const MAX_SLOPE = 7;
const STREET = 100;
const RIVER_BED = 32;
// A block rises in steps: its edge ring sits MAX_SLOPE above the street (so the street beside it stays passable),
// each ring further in BLOCK_STEP higher (so every block tile with an inner neighbour is impassable).
const BLOCK_EDGE = STREET + MAX_SLOPE;
const BLOCK_STEP = 9;

// Tile classes (one character each in layout.json).
const C = {
  street: 's', // streets, boulevards, quays: passable
  open: 'o', // squares, gardens, base sites: passable
  block: 'b', // Haussmann blocks: impassable
  water: 'w', // the Seine: impassable
  bridge: 'd', // bridge decks: passable
  landmark: 'l', // set pieces: impassable, not buildable
};

// ---- the left bank, rows 0..79 (x, y, w, h are tiles; ranges are inclusive at the start, exclusive at the end)

/** The open places of the left bank; the right bank gets their mirrors (named in the comments). */
const OPEN_RECTS = [
  { name: 'Champ de Mars base site', x: 4, y: 4, w: 44, h: 28 },
  { name: 'Esplanade des Invalides', x: 70, y: 46, w: 30, h: 20 },
  { name: 'Luxembourg gardens', x: 118, y: 24, w: 12, h: 12 },
]; // mirrors: Etoile base site, Concorde and Tuileries, Palais-Royal gardens
/** The round place at the corner of the base site with the Eiffel Tower; its mirror is Place de l'Étoile and the Arc. */
const ETOILE = { x: 40, y: 34, r: 10 };

/** Boulevards as thick lines: [name, x0, y0, x1, y1, width]; mirror names in the comments. */
const LANES = [
  ['Boulevard du Montparnasse', 46, 20, 159, 20, 5], // Grands Boulevards
  ['Avenue de la Motte-Picquet', 47, 38, 74, 52, 5], // Champs-Elysees
  ['Avenue Gustave-Eiffel', 37, 42, 37, 70, 6], // Avenue d'Iena
  ['Avenue Bosquet', 63, 32, 63, 70, 6], // Avenue Montaigne
  ['Boulevard Saint-Germain', 98, 42, 159, 42, 5], // Rue de Rivoli
  ['Boulevard Saint-Michel', 115, 0, 115, 66, 5], // Boulevard de Sebastopol
  ['Rue du Cardinal-Lemoine', 141, 20, 141, 66, 5], // Rue Saint-Antoine
];

/** The Seine: narrow in the west, wider in the east around the islands. Rows given for the left bank only. */
const RIVER_WEST = { x0: 0, x1: 86, top: 72 }; // water rows 72..87
const RIVER_EAST = { x0: 86, x1: SIZE, top: 68 }; // water rows 68..91
const QUAY_WEST = { top: 66 }; // quay road rows 66..71
const QUAY_EAST = { top: 62 }; // quay road rows 62..67

/** The islands (south halves; the mirror completes them). */
const ISLANDS = [
  { name: 'Ile de la Cite', x: 92, y: 73, w: 31 },
  { name: 'Ile Saint-Louis', x: 128, y: 73, w: 25 },
];
/** Blocks on the islands. */
const ISLAND_BLOCKS = [{ x: 133, y: 76, w: 16, h: 4 }];

/** Bridge decks, drawn over the water; the two tiles at the deck's sides stay impassable (parapets). */
const BRIDGES = [
  { name: 'Pont d\'Iena', x: 34, y: 71, w: 6, h: 9 },
  { name: 'Pont Alexandre III', x: 60, y: 71, w: 8, h: 9 },
  { name: 'Pont Neuf', x: 97, y: 67, w: 6, h: 7 },
  { name: 'Pont Marie', x: 138, y: 67, w: 6, h: 7 },
  { name: 'Pont Saint-Louis', x: 121, y: 77, w: 9, h: 3 },
];

/** Set pieces of the left bank, each with its right-bank mirror. Equal footprints keep the halves equal. */
const LANDMARKS = [
  { name: 'Eiffel Tower', mirror: 'Arc de Triomphe', x: 38, y: 32, w: 5, h: 5 },
  { name: 'Invalides dome', mirror: 'Obelisk and fountains', x: 74, y: 54, w: 5, h: 5 },
];
/** Notre-Dame stands on Île de la Cité across the axis: its own mirror. */
const NOTRE_DAME = { name: 'Notre-Dame', x: 110, y: 77, w: 9, h: 6 };

/** Haussmann block grid: a block of BLOCK_W x BLOCK_H tiles every PERIOD_X x PERIOD_Y tiles. */
const PERIOD_X = 13;
const PERIOD_Y = 11;
const BLOCK_W = 10;
const BLOCK_H = 8;
const MIN_BLOCK_SIDE = 3;

// ---- players, resources and planned capture points (left bank; the right bank mirrors them)

const HQ = { tileX: 14, tileY: 14 }; // footprint 4: centre (16, 16)
const RESOURCES_SOUTH = [
  { tileX: 25, tileY: 14, amount: 12_000 },
  { tileX: 14, tileY: 25, amount: 12_000 },
  { tileX: 41, tileY: 12, amount: 12_000 },
  { tileX: 90, tileY: 52, amount: 16_000 }, // Esplanade des Invalides, the forward field (mirror: Tuileries)
  { tileX: 104, tileY: 75, amount: 20_000 }, // Île de la Cité, south of the parvis (mirror: north of it)
];
/** Capture points of design section 3.7: 1 Pump Station near the base, 1 Radar Mast and 1 Pump Station in the middle. */
const CAPTURE_SOUTH = [
  { kind: 'Pump Station', near: 'Eiffel Tower', tileX: 36, tileY: 28 }, // 22.6 tiles from the HQ centre: inside the AI's 25-tile reach
  { kind: 'Radar Mast', near: 'Invalides dome', tileX: 82, tileY: 56 },
  { kind: 'Pump Station', near: 'Notre-Dame', tileX: 114, tileY: 75 },
];
/** The map-file kind of each capture point kind. */
const POINT_KINDS = { 'Pump Station': 'pump', 'Radar Mast': 'radar' };
/** Oil seeps of design section 3.10: 2 in the base site (as spike-crossing, 8 and 4 tiles off the headquarters'
 * corner) and 1 on Île Saint-Louis, south of its block; the mirror gives the right bank's and the island's other. */
const SEEPS_SOUTH = [
  { tileX: 22, tileY: 18 },
  { tileX: 18, tileY: 22 },
  { tileX: 131, tileY: 74 },
];

// ---- grid helpers

const mirrorY = (y) => LAST - y;
const at = (x, y) => y * SIZE + x;

function fillRect(grid, { x, y, w, h }, value) {
  for (let ty = Math.max(0, y); ty < Math.min(HALF, y + h); ty++) {
    for (let tx = Math.max(0, x); tx < Math.min(SIZE, x + w); tx++) grid[at(tx, ty)] = value;
  }
}

function fillDisc(grid, { x, y, r }, value) {
  for (let ty = y - r; ty <= y + r; ty++) {
    for (let tx = x - r; tx <= x + r; tx++) {
      if (tx < 0 || ty < 0 || tx >= SIZE || ty >= HALF) continue;
      if ((tx - x) * (tx - x) + (ty - y) * (ty - y) <= r * r) grid[at(tx, ty)] = value;
    }
  }
}

/** A thick straight line: every tile whose centre is within width/2 of the segment. */
function fillLane(grid, [, x0, y0, x1, y1, width], value) {
  const vx = x1 - x0;
  const vy = y1 - y0;
  const length2 = vx * vx + vy * vy;
  const half2 = (width / 2) * (width / 2);
  for (let ty = 0; ty < HALF; ty++) {
    for (let tx = 0; tx < SIZE; tx++) {
      const px = tx + 0.5 - (x0 + 0.5);
      const py = ty + 0.5 - (y0 + 0.5);
      const along = length2 === 0 ? 0 : Math.max(0, Math.min(1, (px * vx + py * vy) / length2));
      const dx = px - along * vx;
      const dy = py - along * vy;
      if (dx * dx + dy * dy <= half2) grid[at(tx, ty)] = value;
    }
  }
}

/** Builds the class grid of the left bank, then mirrors it onto the right bank. */
function buildClasses() {
  const grid = new Array(SIZE * SIZE).fill(C.street);
  // 1. The block grid everywhere south of the quays.
  for (let ty = 0; ty < HALF; ty++) {
    for (let tx = 0; tx < SIZE; tx++) {
      if (tx % PERIOD_X < BLOCK_W && ty % PERIOD_Y < BLOCK_H) grid[at(tx, ty)] = C.block;
    }
  }
  // 2. Lanes and open places cut through the blocks.
  for (const lane of LANES) fillLane(grid, lane, C.street);
  for (const rect of OPEN_RECTS) fillRect(grid, rect, C.open);
  fillDisc(grid, ETOILE, C.open);
  // 3. Quays and the river.
  fillRect(grid, { x: RIVER_WEST.x0, y: QUAY_WEST.top, w: RIVER_WEST.x1 - RIVER_WEST.x0, h: RIVER_WEST.top - QUAY_WEST.top }, C.street);
  fillRect(grid, { x: RIVER_EAST.x0, y: QUAY_EAST.top, w: RIVER_EAST.x1 - RIVER_EAST.x0, h: RIVER_EAST.top - QUAY_EAST.top }, C.street);
  fillRect(grid, { x: RIVER_WEST.x0, y: RIVER_WEST.top, w: RIVER_WEST.x1 - RIVER_WEST.x0, h: HALF - RIVER_WEST.top }, C.water);
  fillRect(grid, { x: RIVER_EAST.x0, y: RIVER_EAST.top, w: RIVER_EAST.x1 - RIVER_EAST.x0, h: HALF - RIVER_EAST.top }, C.water);
  // 4. Islands, their blocks, bridges and set pieces.
  for (const island of ISLANDS) fillRect(grid, { x: island.x, y: island.y, w: island.w, h: HALF - island.y }, C.open);
  for (const block of ISLAND_BLOCKS) fillRect(grid, block, C.block);
  for (const bridge of BRIDGES) fillRect(grid, bridge, C.bridge);
  for (const landmark of LANDMARKS) fillRect(grid, landmark, C.landmark);
  fillRect(grid, NOTRE_DAME, C.landmark);
  // 5. A leftover piece of block thinner than MIN_BLOCK_SIDE would be passable rubble: make it street.
  dropThinBlocks(grid);
  // 6. Mirror the left bank onto the right bank.
  for (let ty = 0; ty < HALF; ty++) {
    for (let tx = 0; tx < SIZE; tx++) grid[at(tx, mirrorY(ty))] = grid[at(tx, ty)];
  }
  return grid;
}

function dropThinBlocks(grid) {
  const isBlock = (x, y) => x >= 0 && y >= 0 && x < SIZE && y < HALF && grid[at(x, y)] === C.block;
  const run = (x, y, dx, dy) => {
    let n = 0;
    while (isBlock(x + dx * (n + 1), y + dy * (n + 1))) n++;
    return n;
  };
  const thin = [];
  for (let y = 0; y < HALF; y++) {
    for (let x = 0; x < SIZE; x++) {
      if (!isBlock(x, y)) continue;
      const across = 1 + run(x, y, 1, 0) + run(x, y, -1, 0);
      const down = 1 + run(x, y, 0, 1) + run(x, y, 0, -1);
      // Blocks on the mirror axis continue below row 79, so their vertical run is not thin.
      const touchesAxis = y + run(x, y, 0, 1) === HALF - 1;
      if (across < MIN_BLOCK_SIDE || (down < MIN_BLOCK_SIDE && !touchesAxis)) thin.push(at(x, y));
    }
  }
  for (const tile of thin) grid[tile] = C.street;
}

/** Ring index of each raised tile (block or landmark): 0 on its edge, 1 inside that, and so on. */
function ringDistance(grid) {
  const raised = (tile) => grid[tile] === C.block || grid[tile] === C.landmark;
  const ring = new Int32Array(SIZE * SIZE).fill(-1);
  let frontier = [];
  for (let y = 0; y < SIZE; y++) {
    for (let x = 0; x < SIZE; x++) {
      const tile = at(x, y);
      if (!raised(tile)) continue;
      const edge = [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([dx, dy]) => {
        const nx = x + dx;
        const ny = y + dy;
        return nx >= 0 && ny >= 0 && nx < SIZE && ny < SIZE && !raised(at(nx, ny));
      });
      if (edge) {
        ring[tile] = 0;
        frontier.push(tile);
      }
    }
  }
  // Tiles at the map border with no outside neighbour start as ring 0 too, so the border is not a cliff.
  for (let y = 0; y < SIZE; y++) {
    for (let x = 0; x < SIZE; x++) {
      const tile = at(x, y);
      if (raised(tile) && ring[tile] < 0 && (x === 0 || y === 0 || x === LAST || y === LAST)) {
        ring[tile] = 0;
        frontier.push(tile);
      }
    }
  }
  for (let level = 1; frontier.length > 0; level++) {
    const next = [];
    for (const tile of frontier) {
      const x = tile % SIZE;
      const y = (tile - x) / SIZE;
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const nx = x + dx;
        const ny = y + dy;
        if (nx < 0 || ny < 0 || nx >= SIZE || ny >= SIZE) continue;
        const n = at(nx, ny);
        if (raised(n) && ring[n] < 0) {
          ring[n] = level;
          next.push(n);
        }
      }
    }
    frontier = next;
  }
  return ring;
}

function buildHeights(grid) {
  const ring = ringDistance(grid);
  const heights = new Uint8Array(SIZE * SIZE);
  for (let tile = 0; tile < heights.length; tile++) {
    const kind = grid[tile];
    if (kind === C.water) heights[tile] = RIVER_BED;
    else if (kind === C.block || kind === C.landmark) heights[tile] = Math.min(255, BLOCK_EDGE + BLOCK_STEP * ring[tile]);
    else heights[tile] = STREET;
  }
  return heights;
}

/** Ground weights for the current renderers: red = grass (gardens), green = dirt (streets), blue = rock (stone). */
function buildBlend(grid) {
  const blend = new Uint8Array(SIZE * SIZE * 4);
  const weights = {
    [C.open]: [200, 55, 0],
    [C.street]: [0, 200, 55],
    [C.bridge]: [0, 60, 195],
    [C.block]: [0, 0, 255],
    [C.landmark]: [0, 0, 255],
    [C.water]: [0, 255, 0],
  };
  for (let tile = 0; tile < grid.length; tile++) {
    const [r, g, b] = weights[grid[tile]];
    blend.set([r, g, b, 255], tile * 4);
  }
  return blend;
}

function mirrorEntry(entry) {
  return { ...entry, tileY: mirrorY(entry.tileY) };
}

function mirrorFootprint({ x, y, w, h }) {
  return { x, y: SIZE - y - h, w, h };
}

function buildLayout(grid) {
  const rows = [];
  for (let y = 0; y < SIZE; y++) rows.push(grid.slice(y * SIZE, (y + 1) * SIZE).join(''));
  const landmarks = [];
  for (const { name, mirror, x, y, w, h } of LANDMARKS) {
    landmarks.push({ name, x, y, w, h });
    landmarks.push({ name: mirror, ...mirrorFootprint({ x, y, w, h }) });
  }
  landmarks.push({ name: NOTRE_DAME.name, x: NOTRE_DAME.x, y: NOTRE_DAME.y, w: NOTRE_DAME.w, h: NOTRE_DAME.h });
  // A deck that reaches the axis continues into its mirror as one deck; one that stops short has a mirror deck.
  const bridges = BRIDGES.flatMap(({ name, x, y, w, h }) =>
    y + h >= HALF ? [{ name, x, y, w, h: SIZE - 2 * y }] : [{ name, x, y, w, h }, { name, ...mirrorFootprint({ x, y, w, h }) }],
  );
  const capturePoints = [
    ...CAPTURE_SOUTH,
    ...CAPTURE_SOUTH.map((point) => ({ ...mirrorEntry(point), near: mirrorName(point.near) })),
  ];
  return {
    name: NAME,
    size: SIZE,
    legend: { s: 'street', o: 'open', b: 'block', w: 'water', d: 'bridge', l: 'landmark' },
    heights: { street: STREET, riverBed: RIVER_BED, blockEdge: BLOCK_EDGE, blockStep: BLOCK_STEP },
    landmarks,
    bridges,
    capturePoints,
    rows,
  };
}

function mirrorName(name) {
  const landmark = LANDMARKS.find((entry) => entry.name === name);
  return landmark === undefined ? name : landmark.mirror;
}

function checkMirror(heights, grid) {
  for (let y = 0; y < HALF; y++) {
    for (let x = 0; x < SIZE; x++) {
      if (heights[at(x, y)] !== heights[at(x, mirrorY(y))] || grid[at(x, y)] !== grid[at(x, mirrorY(y))]) {
        throw new Error(`make-paris: tile (${x}, ${y}) breaks the mirror symmetry`);
      }
    }
  }
}

function main() {
  const { values } = parseArgs({ args: process.argv.slice(2), strict: true, options: { 'maps-dir': { type: 'string' } } });
  const mapsDir = values['maps-dir'] ?? join(import.meta.dirname, '..', 'maps');
  const grid = buildClasses();
  const heights = buildHeights(grid);
  checkMirror(heights, grid);
  const entities = {
    name: NAME,
    waterLevel: WATER_LEVEL,
    maxSlope: MAX_SLOPE,
    players: [HQ, { tileX: HQ.tileX, tileY: SIZE - HQ.tileY - 4 }],
    resources: [...RESOURCES_SOUTH, ...RESOURCES_SOUTH.map(mirrorEntry)],
    points: [...CAPTURE_SOUTH, ...CAPTURE_SOUTH.map(mirrorEntry)].map(({ kind, tileX, tileY }) => ({ kind: POINT_KINDS[kind], tileX, tileY })),
    seeps: [...SEEPS_SOUTH, ...SEEPS_SOUTH.map(mirrorEntry)],
  };
  const dir = join(mapsDir, NAME);
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, 'height.png'), encodePng({ width: SIZE, height: SIZE, channels: 1, data: heights }));
  writeFileSync(join(dir, 'blend.png'), encodePng({ width: SIZE, height: SIZE, channels: 4, data: buildBlend(grid) }));
  writeFileSync(join(dir, 'entities.json'), `${JSON.stringify(entities, null, 2)}\n`);
  writeFileSync(join(dir, 'layout.json'), `${JSON.stringify(buildLayout(grid), null, 1)}\n`);
  console.log(`wrote ${dir}: height.png, blend.png, entities.json, layout.json (${SIZE} x ${SIZE})`);
}

main();
