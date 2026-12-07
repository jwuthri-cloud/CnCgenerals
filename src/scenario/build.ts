// Two-army scenario builder. Pure data: it needs no simulation code at run time,
// so it can be built and inspected without a world.

import type { Command, SimConfig } from '../sim/index.ts';
import { ARMOR_TABLE, TILE, UNIT_TYPES, unitTypeIndex } from '../data/index.ts';
import { generateMap } from './map.ts';
import type { TileRect } from './map.ts';

export type ScenarioOptions = {
  seed: number;
  unitsPerSide: number; // 250 gives 500 units in total
  mapSize?: number; // tiles per side, default 256
};

export type ScenarioSpawn = { typeIndex: number; owner: number; x: number; y: number };

export type Scenario = {
  config: SimConfig;
  spawns: readonly ScenarioSpawn[];
  // Command.units holds entity indices. In a fresh world the n-th spawn gets
  // index n; startScenario checks this.
  commands: readonly Command[];
};

const DEFAULT_MAP_SIZE = 256;
const MAX_SEED = 0xffffffff;
const GROUPS_PER_ARMY = 3;
const MAX_UNITS_PER_SIDE = 4096; // two armies fill the simulation's default capacity of 8192 entities
const MIN_START_AREA_TILES = 12; // wide enough for three distinct goal tiles
const UNIT_SPACING = TILE + (TILE >> 1);
const PLAYER_TEAMS = [0, 1];
const OPTION_KEYS = ['seed', 'unitsPerSide', 'mapSize'];

// Repeating army composition: 4 rifles, 2 rocket infantry, 2 scouts, 2 tanks per 10 units.
const ARMY_MIX = [
  'infantry_rifle',
  'infantry_rifle',
  'infantry_rocket',
  'vehicle_scout',
  'vehicle_tank',
  'infantry_rifle',
  'infantry_rifle',
  'infantry_rocket',
  'vehicle_scout',
  'vehicle_tank',
].map(unitTypeIndex);

type Point = { x: number; y: number };

export function buildScenario(options: ScenarioOptions): Scenario {
  const { seed, unitsPerSide, mapSize } = validateOptions(options);
  const columns = gridColumns(unitsPerSide);
  const armyTiles = ceilDiv(columns * UNIT_SPACING, TILE);
  const { map, startAreas } = generateMap(seed, mapSize, Math.max(MIN_START_AREA_TILES, armyTiles));

  const mapExtent = mapSize * TILE;
  const mirror = (point: Point): Point => ({ x: mapExtent - point.x, y: mapExtent - point.y });
  const armyPositions = formationPositions(startAreas[0], unitsPerSide, columns);
  const goals = goalPoints(startAreas[1]);

  const spawns: ScenarioSpawn[] = [];
  const commands: Command[] = [];
  for (const player of PLAYER_TEAMS.keys()) {
    // Player 1 is the point mirror of player 0, like the map.
    const place = player === 0 ? (point: Point) => point : mirror;
    const firstIndex = spawns.length;
    armyPositions.forEach((position, i) => {
      const { x, y } = place(position);
      spawns.push({ typeIndex: ARMY_MIX[i % ARMY_MIX.length], owner: player, x, y });
    });
    goals.forEach((goal, group) => {
      const { x, y } = place(goal);
      const units = groupMembers(group, unitsPerSide).map((i) => firstIndex + i);
      commands.push({ tick: 0, player, seq: group, type: 'attackMove', units, x, y });
    });
  }

  const config: SimConfig = { seed, map, unitTypes: UNIT_TYPES, armorTable: ARMOR_TABLE, playerTeams: [...PLAYER_TEAMS] };
  return { config, spawns, commands };
}

function validateOptions(options: ScenarioOptions): Required<ScenarioOptions> {
  for (const key of Object.keys(options)) {
    if (!OPTION_KEYS.includes(key)) throw new Error(`unknown scenario option "${key}"`);
  }
  const { seed, unitsPerSide, mapSize = DEFAULT_MAP_SIZE } = options;
  if (!Number.isInteger(seed) || seed < 0 || seed > MAX_SEED) {
    throw new Error(`scenario seed must be an unsigned 32-bit integer, got ${seed}`);
  }
  if (!Number.isInteger(unitsPerSide) || unitsPerSide < GROUPS_PER_ARMY || unitsPerSide > MAX_UNITS_PER_SIDE) {
    throw new Error(
      `unitsPerSide must be an integer in [${GROUPS_PER_ARMY}, ${MAX_UNITS_PER_SIDE}], got ${unitsPerSide}`,
    );
  }
  // generateMap checks the map size itself.
  return { seed, unitsPerSide, mapSize };
}

function ceilDiv(numerator: number, denominator: number): number {
  return Math.floor((numerator + denominator - 1) / denominator);
}

// Smallest column count that makes a square-ish block.
function gridColumns(count: number): number {
  let columns = 1;
  while (columns * columns < count) columns++;
  return columns;
}

// Row-major block from the area's top-left corner, one unit per spacing cell,
// each unit at the cell center.
function formationPositions(area: TileRect, count: number, columns: number): Point[] {
  const originX = area.x * TILE + (UNIT_SPACING >> 1);
  const originY = area.y * TILE + (UNIT_SPACING >> 1);
  return Array.from({ length: count }, (_, i) => ({
    x: originX + (i % columns) * UNIT_SPACING,
    y: originY + Math.floor(i / columns) * UNIT_SPACING,
  }));
}

// Tile centers spread along the area's anti-diagonal, across the line of approach.
function goalPoints(area: TileRect): Point[] {
  const centerX = area.x + (area.width >> 1);
  const centerY = area.y + (area.height >> 1);
  const step = Math.floor(area.width / GROUPS_PER_ARMY);
  return Array.from({ length: GROUPS_PER_ARMY }, (_, group) => {
    const offset = (group - (GROUPS_PER_ARMY >> 1)) * step;
    return {
      x: (centerX + offset) * TILE + (TILE >> 1),
      y: (centerY - offset) * TILE + (TILE >> 1),
    };
  });
}

// Contiguous, near-equal slices of the army in spawn order (bands of rows in the block).
function groupMembers(group: number, count: number): number[] {
  const start = Math.floor((group * count) / GROUPS_PER_ARMY);
  const end = Math.floor(((group + 1) * count) / GROUPS_PER_ARMY);
  return Array.from({ length: end - start }, (_, i) => start + i);
}
