// Loader for baked map files, maps/<name>/map.json (docs/spike/match-spec.md, section 6).
// Strict: unknown or missing keys, wrong types, wrong lengths and values out of range
// are errors. Uses atob and no Node API, so it also runs in a browser.

import type { CapturePoint, MapData, ResourceNode } from '../sim/index.ts';

export type MatchMap = {
  name: string;
  map: MapData;
  players: { tileX: number; tileY: number }[];
  resources: ResourceNode[];
  /** Capture points (milestone-1 section 3.7); kind is the index of its name in POINT_KIND_NAMES. */
  points: CapturePoint[];
  /** Oil seeps: tiles where only a USA Oil Well may stand (slice 6). */
  seeps: { tileX: number; tileY: number }[];
};

// Limits of a map file, shared with the map tools and the command-line runners.
export const MAP_FORMAT = 1;
export const MAP_MAX_SIDE = 1024;
export const MAP_MIN_PLAYERS = 2;
export const MAP_MAX_PLAYERS = 8;
export const MAP_MAX_RESOURCES = 4096;
export const MAP_MAX_RESOURCE_AMOUNT = 1_000_000_000;
export const MAP_MAX_POINTS = 64;
export const MAP_MAX_SEEPS = 64;
/** Point kinds in the file, by the simulation's kind index (POINT_PUMP = 0, POINT_RADAR = 1). */
export const POINT_KIND_NAMES = ['pump', 'radar'] as const;
export const MAP_SOURCE_FILES = ['height.png', 'blend.png', 'entities.json'] as const;
/** Map names are folder names under maps/: lowercase letters, digits and hyphens. */
export const MAP_NAME_PATTERN = /^[a-z0-9][a-z0-9-]*$/;

const MAP_KEYS = ['format', 'name', 'width', 'height', 'passable', 'players', 'resources', 'sources'] as const;
// Keys a map may leave out; a map without them has no capture points or oil seeps.
const OPTIONAL_MAP_KEYS = ['points', 'seeps'] as const;
const POINT_KEYS = ['kind', 'tileX', 'tileY'] as const;
const PLAYER_KEYS = ['tileX', 'tileY'] as const;
const RESOURCE_KEYS = ['tileX', 'tileY', 'amount'] as const;

const BASE64_PATTERN = /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/;
const SHA256_PATTERN = /^[0-9a-f]{64}$/;

type RawRecord = Record<string, unknown>;

function fail(path: string, message: string): never {
  throw new Error(`invalid map file at ${path}: ${message}`);
}

function describe(value: unknown): string {
  if (value === null) return 'null';
  if (Array.isArray(value)) return 'an array';
  if (typeof value === 'string') return value.length > 40 ? 'a string' : JSON.stringify(value);
  if (typeof value === 'number') return String(value);
  return typeof value;
}

function expectRecord(value: unknown, path: string, keys: readonly string[], optional: readonly string[] = []): RawRecord {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    fail(path, `expected an object, got ${describe(value)}`);
  }
  const record = value as RawRecord;
  for (const key of Object.keys(record)) {
    if (!keys.includes(key) && !optional.includes(key)) fail(path, `unknown key "${key}"`);
  }
  for (const key of keys) {
    if (!Object.hasOwn(record, key)) fail(path, `missing key "${key}"`);
  }
  return record;
}

function expectArray(value: unknown, path: string, minLength: number, maxLength: number): readonly unknown[] {
  if (!Array.isArray(value)) fail(path, `expected an array, got ${describe(value)}`);
  if (value.length < minLength || value.length > maxLength) {
    fail(path, `expected ${minLength} to ${maxLength} entries, got ${value.length}`);
  }
  return value;
}

function expectInteger(value: unknown, path: string, min: number, max: number): number {
  if (typeof value !== 'number' || !Number.isSafeInteger(value)) {
    fail(path, `expected an integer, got ${describe(value)}`);
  }
  if (value < min || value > max) fail(path, `expected a value in [${min}, ${max}], got ${value}`);
  return value;
}

function expectString(value: unknown, path: string, pattern: RegExp): string {
  if (typeof value !== 'string' || !pattern.test(value)) {
    fail(path, `expected a string matching ${pattern}, got ${describe(value)}`);
  }
  return value;
}

function decodePassable(value: unknown, width: number, height: number): Uint8Array {
  const text = expectString(value, 'passable', BASE64_PATTERN);
  const binary = atob(text);
  if (binary.length !== width * height) {
    fail('passable', `expected ${width * height} bytes (width * height), got ${binary.length}`);
  }
  const passable = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    const byte = binary.charCodeAt(i);
    if (byte > 1) fail('passable', `tile ${i} has value ${byte}, expected 0 or 1`);
    passable[i] = byte;
  }
  return passable;
}

function parsePlayers(value: unknown, width: number, height: number): MatchMap['players'] {
  return expectArray(value, 'players', MAP_MIN_PLAYERS, MAP_MAX_PLAYERS).map((entry, i) => {
    const path = `players[${i}]`;
    const player = expectRecord(entry, path, PLAYER_KEYS);
    return {
      tileX: expectInteger(player.tileX, `${path}.tileX`, 0, width - 1),
      tileY: expectInteger(player.tileY, `${path}.tileY`, 0, height - 1),
    };
  });
}

function parseResources(value: unknown, map: MapData): ResourceNode[] {
  const resources = expectArray(value, 'resources', 0, MAP_MAX_RESOURCES).map((entry, i) => {
    const path = `resources[${i}]`;
    const node = expectRecord(entry, path, RESOURCE_KEYS);
    const resource: ResourceNode = {
      tileX: expectInteger(node.tileX, `${path}.tileX`, 0, map.width - 1),
      tileY: expectInteger(node.tileY, `${path}.tileY`, 0, map.height - 1),
      amount: expectInteger(node.amount, `${path}.amount`, 1, MAP_MAX_RESOURCE_AMOUNT),
    };
    if (map.passable[resource.tileY * map.width + resource.tileX] !== 1) {
      fail(path, `tile (${resource.tileX}, ${resource.tileY}) is not passable`);
    }
    return resource;
  });
  const seen = new Set<number>();
  resources.forEach((resource, i) => {
    const tile = resource.tileY * map.width + resource.tileX;
    if (seen.has(tile)) fail(`resources[${i}]`, `tile (${resource.tileX}, ${resource.tileY}) already has a node`);
    seen.add(tile);
  });
  return resources;
}

/** A passable tile per entry, one entry per tile. */
function parseTiles<T extends { tileX: number; tileY: number }>(
  value: unknown,
  name: string,
  max: number,
  map: MapData,
  read: (record: RawRecord, path: string) => T,
  keys: readonly string[],
): T[] {
  if (value === undefined) return [];
  const seen = new Set<number>();
  return expectArray(value, name, 0, max).map((entry, i) => {
    const path = `${name}[${i}]`;
    const record = expectRecord(entry, path, keys);
    const item = read(record, path);
    const tile = item.tileY * map.width + item.tileX;
    if (map.passable[tile] !== 1) fail(path, `tile (${item.tileX}, ${item.tileY}) is not passable`);
    if (seen.has(tile)) fail(path, `tile (${item.tileX}, ${item.tileY}) is used twice`);
    seen.add(tile);
    return item;
  });
}

function parsePoints(value: unknown, map: MapData): CapturePoint[] {
  return parseTiles(value, 'points', MAP_MAX_POINTS, map, (record, path) => {
    const kind = POINT_KIND_NAMES.indexOf(record.kind as (typeof POINT_KIND_NAMES)[number]);
    if (kind < 0) fail(`${path}.kind`, `expected one of ${POINT_KIND_NAMES.join(', ')}, got ${describe(record.kind)}`);
    return {
      kind,
      tileX: expectInteger(record.tileX, `${path}.tileX`, 0, map.width - 1),
      tileY: expectInteger(record.tileY, `${path}.tileY`, 0, map.height - 1),
    };
  }, POINT_KEYS);
}

function parseSeeps(value: unknown, map: MapData): MatchMap['seeps'] {
  return parseTiles(value, 'seeps', MAP_MAX_SEEPS, map, (record, path) => ({
    tileX: expectInteger(record.tileX, `${path}.tileX`, 0, map.width - 1),
    tileY: expectInteger(record.tileY, `${path}.tileY`, 0, map.height - 1),
  }), PLAYER_KEYS);
}

/** The SHA-256 of each source file, keyed by file name. */
function parseSources(value: unknown): Record<string, string> {
  const sources = expectRecord(value, 'sources', MAP_SOURCE_FILES);
  const hashes: Record<string, string> = {};
  for (const file of MAP_SOURCE_FILES) hashes[file] = expectString(sources[file], `sources["${file}"]`, SHA256_PATTERN);
  return hashes;
}

export function parseMapFile(json: unknown): MatchMap {
  const file = expectRecord(json, 'root', MAP_KEYS, OPTIONAL_MAP_KEYS);
  if (file.format !== MAP_FORMAT) fail('format', `expected ${MAP_FORMAT}, got ${describe(file.format)}`);
  const name = expectString(file.name, 'name', MAP_NAME_PATTERN);
  const width = expectInteger(file.width, 'width', 1, MAP_MAX_SIDE);
  const height = expectInteger(file.height, 'height', 1, MAP_MAX_SIDE);
  const map: MapData = { width, height, passable: decodePassable(file.passable, width, height) };
  const players = parsePlayers(file.players, width, height);
  const resources = parseResources(file.resources, map);
  const points = parsePoints(file.points, map);
  const seeps = parseSeeps(file.seeps, map);
  parseSources(file.sources);
  return { name, map, players, resources, points, seeps };
}

/**
 * The validated `sources` block of a map file: the SHA-256 of each source file the map was
 * baked from. A replay names the map by these hashes. The rest of the file is checked as well.
 */
export function readMapSources(json: unknown): Record<string, string> {
  parseMapFile(json);
  return parseSources((json as RawRecord).sources);
}
