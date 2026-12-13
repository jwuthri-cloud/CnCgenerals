// Map baker (docs/spike/match-spec.md, section 6). Reads height.png, blend.png and
// entities.json of maps/<name>/, checks that the map is playable, and writes map.json,
// the only map file the simulation reads.
//
// Usage: node tools/bake-map.mjs --name <name> [--maps-dir <dir>]

import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { parseArgs } from 'node:util';
import { decodePng } from './lib/png.mjs';
import { MATCH_DATA } from '../src/data/match-data.ts';
import {
  MAP_FORMAT,
  MAP_MAX_PLAYERS,
  MAP_MAX_POINTS,
  MAP_MAX_SEEPS,
  MAP_MAX_RESOURCE_AMOUNT,
  MAP_MAX_RESOURCES,
  MAP_MIN_PLAYERS,
  MAP_NAME_PATTERN,
  MAP_SOURCE_FILES,
  POINT_KIND_NAMES,
  parseMapFile,
} from '../src/match/map-file.ts';

const DEFAULT_MAPS_DIR = join(import.meta.dirname, '..', 'maps');
const HEADQUARTERS_RING = 2; // tiles around a headquarters footprint that must be passable

const ENTITY_KEYS = ['name', 'waterLevel', 'maxSlope', 'players', 'resources'];
const PLAYER_KEYS = ['tileX', 'tileY'];
const RESOURCE_KEYS = ['tileX', 'tileY', 'amount'];
// Optional: a map without them has no capture points or oil seeps.
const OPTIONAL_ENTITY_KEYS = ['points', 'seeps'];
const POINT_KEYS = ['kind', 'tileX', 'tileY'];

// 8 directions; a diagonal step needs both side tiles passable, as in the simulation.
const STEPS = [
  [1, 0, 10], [-1, 0, 10], [0, 1, 10], [0, -1, 10],
  [1, 1, 14], [1, -1, 14], [-1, 1, 14], [-1, -1, 14],
];

function parseOptions(argv) {
  const { values } = parseArgs({
    args: argv,
    strict: true,
    options: { name: { type: 'string' }, 'maps-dir': { type: 'string' } },
  });
  if (values.name === undefined || !MAP_NAME_PATTERN.test(values.name)) {
    throw new Error(`--name must match ${MAP_NAME_PATTERN}, got ${values.name}`);
  }
  return { name: values.name, mapsDir: values['maps-dir'] ?? DEFAULT_MAPS_DIR };
}

function fail(message) {
  throw new Error(`bake-map: ${message}`);
}

function expectRecord(value, path, keys, optional = []) {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) fail(`${path}: expected an object`);
  for (const key of Object.keys(value)) if (!keys.includes(key) && !optional.includes(key)) fail(`${path}: unknown key "${key}"`);
  for (const key of keys) if (!Object.hasOwn(value, key)) fail(`${path}: missing key "${key}"`);
  return value;
}

function expectInteger(value, path, min, max) {
  if (!Number.isSafeInteger(value)) fail(`${path}: expected an integer, got ${JSON.stringify(value)}`);
  if (value < min || value > max) fail(`${path}: expected a value in [${min}, ${max}], got ${value}`);
  return value;
}

function expectArray(value, path, min, max) {
  if (!Array.isArray(value)) fail(`${path}: expected an array`);
  if (value.length < min || value.length > max) fail(`${path}: expected ${min} to ${max} entries, got ${value.length}`);
  return value;
}

function parseEntities(text, name, size) {
  let json;
  try {
    json = JSON.parse(text);
  } catch (error) {
    fail(`entities.json is not valid JSON (${error.message})`);
  }
  const raw = expectRecord(json, 'entities.json', ENTITY_KEYS, OPTIONAL_ENTITY_KEYS);
  if (raw.name !== name) fail(`entities.json: name ${JSON.stringify(raw.name)} does not match --name ${name}`);
  const tile = (entry, path, keys) => {
    const record = expectRecord(entry, path, keys);
    return {
      tileX: expectInteger(record.tileX, `${path}.tileX`, 0, size.width - 1),
      tileY: expectInteger(record.tileY, `${path}.tileY`, 0, size.height - 1),
      record,
    };
  };
  return {
    name,
    waterLevel: expectInteger(raw.waterLevel, 'entities.json waterLevel', 0, 255),
    maxSlope: expectInteger(raw.maxSlope, 'entities.json maxSlope', 0, 255),
    players: expectArray(raw.players, 'entities.json players', MAP_MIN_PLAYERS, MAP_MAX_PLAYERS).map((entry, i) => {
      const { tileX, tileY } = tile(entry, `entities.json players[${i}]`, PLAYER_KEYS);
      return { tileX, tileY };
    }),
    resources: expectArray(raw.resources, 'entities.json resources', 0, MAP_MAX_RESOURCES).map((entry, i) => {
      const path = `entities.json resources[${i}]`;
      const { tileX, tileY, record } = tile(entry, path, RESOURCE_KEYS);
      return { tileX, tileY, amount: expectInteger(record.amount, `${path}.amount`, 1, MAP_MAX_RESOURCE_AMOUNT) };
    }),
    points:
      raw.points === undefined
        ? undefined
        : expectArray(raw.points, 'entities.json points', 0, MAP_MAX_POINTS).map((entry, i) => {
            const path = `entities.json points[${i}]`;
            const { tileX, tileY, record } = tile(entry, path, POINT_KEYS);
            if (!POINT_KIND_NAMES.includes(record.kind)) fail(`${path}.kind: expected one of ${POINT_KIND_NAMES.join(', ')}`);
            return { kind: record.kind, tileX, tileY };
          }),
    seeps:
      raw.seeps === undefined
        ? undefined
        : expectArray(raw.seeps, 'entities.json seeps', 0, MAP_MAX_SEEPS).map((entry, i) => {
            const { tileX, tileY } = tile(entry, `entities.json seeps[${i}]`, PLAYER_KEYS);
            return { tileX, tileY };
          }),
  };
}

function readImages(dir) {
  const height = decodePng(readFileSync(join(dir, 'height.png')));
  const blend = decodePng(readFileSync(join(dir, 'blend.png')));
  if (height.channels !== 1) fail(`height.png must be 8-bit grayscale, has ${height.channels} channels`);
  if (blend.channels !== 4) fail(`blend.png must be 8-bit RGBA, has ${blend.channels} channels`);
  if (height.width !== blend.width || height.height !== blend.height) {
    fail(`sizes differ: height.png is ${height.width} x ${height.height}, blend.png is ${blend.width} x ${blend.height}`);
  }
  for (let i = 3; i < blend.data.length; i += 4) {
    if (blend.data[i] !== 255) fail(`blend.png: pixel ${(i - 3) / 4} has alpha ${blend.data[i]}, expected 255`);
  }
  return height;
}

/** Passable rule: not below water and no 4-neighbour more than maxSlope higher or lower. */
function computePassable(heightImage, waterLevel, maxSlope) {
  const { width, height, data } = heightImage;
  const passable = new Uint8Array(width * height);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const here = data[y * width + x];
      const steep = (nx, ny) =>
        nx >= 0 && ny >= 0 && nx < width && ny < height && Math.abs(here - data[ny * width + nx]) > maxSlope;
      const blocked = here < waterLevel || steep(x - 1, y) || steep(x + 1, y) || steep(x, y - 1) || steep(x, y + 1);
      passable[y * width + x] = blocked ? 0 : 1;
    }
  }
  return passable;
}

function headquartersFootprint() {
  const footprint = startFootprint();
  if (footprint === undefined) fail('match data: the start type is not a structure');
  return footprint;
}

function checkStarts(map, players, resources, footprint) {
  players.forEach((player, i) => {
    const from = { x: player.tileX - HEADQUARTERS_RING, y: player.tileY - HEADQUARTERS_RING };
    const to = { x: player.tileX + footprint - 1 + HEADQUARTERS_RING, y: player.tileY + footprint - 1 + HEADQUARTERS_RING };
    for (let y = from.y; y <= to.y; y++) {
      for (let x = from.x; x <= to.x; x++) {
        if (x < 0 || y < 0 || x >= map.width || y >= map.height || map.passable[y * map.width + x] !== 1) {
          fail(`player ${i}: tile (${x}, ${y}) of the headquarters footprint or its ${HEADQUARTERS_RING}-tile ring is not passable`);
        }
      }
    }
    const inFootprint = (tileX, tileY) =>
      tileX >= player.tileX && tileX < player.tileX + footprint && tileY >= player.tileY && tileY < player.tileY + footprint;
    resources.forEach((node, j) => {
      if (inFootprint(node.tileX, node.tileY)) fail(`resource ${j} lies on the headquarters footprint of player ${i}`);
    });
    players.slice(i + 1).forEach((other, k) => {
      const overlap =
        Math.abs(other.tileX - player.tileX) < footprint && Math.abs(other.tileY - player.tileY) < footprint;
      if (overlap) fail(`the headquarters footprints of players ${i} and ${i + 1 + k} overlap`);
    });
  });
}

/** Path cost (10 per straight step, 14 per diagonal step) from `origin` to every tile; -1 = unreachable. */
function pathCosts(map, origin) {
  const { width, height, passable } = map;
  const cost = new Int32Array(width * height).fill(-1);
  const buckets = [[origin]];
  cost[origin] = 0;
  for (let current = 0; current < buckets.length; current++) {
    for (const tile of buckets[current] ?? []) {
      if (cost[tile] !== current) continue;
      const x = tile % width;
      const y = (tile - x) / width;
      for (const [dx, dy, stepCost] of STEPS) {
        const nx = x + dx;
        const ny = y + dy;
        if (nx < 0 || ny < 0 || nx >= width || ny >= height || passable[ny * width + nx] !== 1) continue;
        if (dx !== 0 && dy !== 0 && (passable[y * width + nx] !== 1 || passable[ny * width + x] !== 1)) continue;
        const next = ny * width + nx;
        const nextCost = current + stepCost;
        if (cost[next] !== -1 && cost[next] <= nextCost) continue;
        cost[next] = nextCost;
        (buckets[nextCost] ??= []).push(next);
      }
    }
  }
  return cost;
}

/** Checks reachability and returns the path cost between the first two starts. */
function checkReachability(map, players, resources) {
  const tileOf = ({ tileX, tileY }) => tileY * map.width + tileX;
  resources.forEach((node, i) => {
    if (map.passable[tileOf(node)] !== 1) fail(`resource ${i} at (${node.tileX}, ${node.tileY}) is not on a passable tile`);
  });
  const seen = new Set();
  resources.forEach((node, i) => {
    if (seen.has(tileOf(node))) fail(`resource ${i} at (${node.tileX}, ${node.tileY}) shares its tile with another node`);
    seen.add(tileOf(node));
  });
  // The movement rule is symmetric, so one search from the first start covers every start.
  const cost = pathCosts(map, tileOf(players[0]));
  players.forEach((player, i) => {
    if (cost[tileOf(player)] < 0) fail(`player ${i} at (${player.tileX}, ${player.tileY}) cannot reach player 0`);
  });
  resources.forEach((node, i) => {
    if (cost[tileOf(node)] < 0) fail(`resource ${i} at (${node.tileX}, ${node.tileY}) cannot be reached from the starts`);
  });
  return cost[tileOf(players[1])];
}

function sha256(bytes) {
  return createHash('sha256').update(bytes).digest('hex');
}

function main() {
  const options = parseOptions(process.argv.slice(2));
  const dir = join(options.mapsDir, options.name);
  const sources = Object.fromEntries(MAP_SOURCE_FILES.map((file) => [file, readFileSync(join(dir, file))]));
  const heightImage = readImages(dir);
  const entities = parseEntities(sources['entities.json'].toString('utf8'), options.name, heightImage);
  const map = {
    width: heightImage.width,
    height: heightImage.height,
    passable: computePassable(heightImage, entities.waterLevel, entities.maxSlope),
  };
  // Points and seeps follow the rules of resource nodes: off the headquarters, passable, reachable.
  const sites = [...entities.resources, ...(entities.points ?? []), ...(entities.seeps ?? [])];
  checkStarts(map, entities.players, sites, headquartersFootprint());
  const startCost = checkReachability(map, entities.players, entities.resources);
  checkReachability(map, entities.players, [...(entities.points ?? []), ...(entities.seeps ?? [])]);

  const mapFile = {
    format: MAP_FORMAT,
    name: entities.name,
    width: map.width,
    height: map.height,
    passable: Buffer.from(map.passable).toString('base64'),
    players: entities.players,
    resources: entities.resources,
    ...(entities.points === undefined ? {} : { points: entities.points }),
    ...(entities.seeps === undefined ? {} : { seeps: entities.seeps }),
    sources: Object.fromEntries(MAP_SOURCE_FILES.map((file) => [file, sha256(sources[file])])),
  };
  // The loader of the game must accept what the baker writes.
  parseMapFile(mapFile);
  writeFileSync(join(dir, 'map.json'), `${JSON.stringify(mapFile, null, 2)}\n`);

  const passableCount = map.passable.reduce((sum, value) => sum + value, 0);
  const share = ((100 * passableCount) / map.passable.length).toFixed(1);
  console.log(
    `wrote ${join(dir, 'map.json')}: ${map.width} x ${map.height}, ${share}% passable, ` +
      `path between starts 0 and 1: ${(startCost / 10).toFixed(1)} tiles`,
  );
}

main();

/** The footprint of the start structures: every faction's headquarters has the same one, so a map fits every faction. */
function startFootprint() {
  const sides = new Set(MATCH_DATA.factions.map((faction) => MATCH_DATA.unitTypes[faction.startStructure].structure?.footprint));
  if (sides.size !== 1) throw new Error(`match data: the start structures of the factions have different footprints (${[...sides].join(', ')})`);
  return [...sides][0];
}
