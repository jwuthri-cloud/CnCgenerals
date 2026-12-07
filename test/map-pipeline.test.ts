import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { parseMapFile } from '../src/match/map-file.ts';

type PngImage = { width: number; height: number; channels: number; data: Uint8Array };
type PngModule = { encodePng(image: PngImage): Uint8Array; decodePng(bytes: Uint8Array): PngImage };

// The codec is plain JavaScript under tools/; load it by URL so that the type-check skips it.
const PNG_MODULE_URL = new URL('../tools/lib/png.mjs', import.meta.url).href;
const { encodePng, decodePng } = (await import(PNG_MODULE_URL)) as PngModule;

const ROOT = join(import.meta.dirname, '..');
const MAKE_MAP = join(ROOT, 'tools', 'make-map.mjs');
const BAKE_MAP = join(ROOT, 'tools', 'bake-map.mjs');
const SPIKE_MAP_DIR = join(ROOT, 'maps', 'spike-crossing');
const MAP_FILES = ['height.png', 'blend.png', 'entities.json', 'map.json'];

const HQ_FOOTPRINT = 4;
const BASE_NODE_AMOUNT = 12_000;
const MIDDLE_NODE_AMOUNT = 20_000;

function runTool(script: string, args: readonly string[]): { ok: boolean; output: string } {
  const result = spawnSync(process.execPath, [script, ...args], { encoding: 'utf8' });
  return { ok: result.status === 0, output: result.stdout + result.stderr };
}

function withTempDir(body: (dir: string) => void): void {
  const dir = mkdtempSync(join(tmpdir(), 'map-pipeline-'));
  try {
    body(dir);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

function makeAndBake(mapsDir: string): Map<string, Buffer> {
  const made = runTool(MAKE_MAP, ['--name', 'spike-crossing', '--seed', '1', '--size', '128', '--maps-dir', mapsDir]);
  assert.ok(made.ok, made.output);
  const baked = runTool(BAKE_MAP, ['--name', 'spike-crossing', '--maps-dir', mapsDir]);
  assert.ok(baked.ok, baked.output);
  return new Map(MAP_FILES.map((file) => [file, readFileSync(join(mapsDir, 'spike-crossing', file))]));
}

const PNG_FILES = ['height.png', 'blend.png'];

/**
 * map.json without the hashes of the PNG files: deflate output is not fixed across zlib
 * versions, so a Node upgrade may change the compressed bytes of an unchanged image.
 */
function mapJsonWithoutPngHashes(bytes: Buffer): unknown {
  const parsed = JSON.parse(bytes.toString('utf8')) as { sources: Record<string, string> };
  for (const file of PNG_FILES) delete parsed.sources[file];
  return parsed;
}

test('make and bake give byte-identical files on a second run, with the content of the checked-in map', () => {
  withTempDir((dir) => {
    const first = makeAndBake(join(dir, 'first'));
    const second = makeAndBake(join(dir, 'second'));
    for (const file of MAP_FILES) {
      assert.ok(first.get(file)?.equals(second.get(file) as Buffer), `${file} differs between runs`);
    }
    const checkedIn = (file: string): Buffer => readFileSync(join(SPIKE_MAP_DIR, file));
    for (const file of PNG_FILES) {
      assert.deepEqual(decodePng(first.get(file) as Buffer), decodePng(checkedIn(file)), `${file}: pixels differ from maps/`);
    }
    assert.ok(first.get('entities.json')?.equals(checkedIn('entities.json')), 'entities.json differs from maps/');
    assert.deepEqual(
      mapJsonWithoutPngHashes(first.get('map.json') as Buffer),
      mapJsonWithoutPngHashes(checkedIn('map.json')),
      'map.json differs from maps/ (PNG hashes aside)',
    );
  });
});

function loadSpikeMap(): unknown {
  return JSON.parse(readFileSync(join(SPIKE_MAP_DIR, 'map.json'), 'utf8'));
}

/** Distance in tiles from a headquarters centre to the centre of tile (tileX, tileY). */
function distanceFromHeadquarters(start: { tileX: number; tileY: number }, tileX: number, tileY: number): number {
  const centre = HQ_FOOTPRINT / 2;
  return Math.hypot(tileX + 0.5 - (start.tileX + centre), tileY + 0.5 - (start.tileY + centre));
}

test('the baked spike-crossing map loads, with two starts in opposite corners and the nodes of section 6', () => {
  const { name, map, players, resources } = parseMapFile(loadSpikeMap());
  assert.equal(name, 'spike-crossing');
  assert.equal(map.width, 128);
  assert.equal(map.height, 128);
  assert.deepEqual(players, [
    { tileX: 16, tileY: 16 },
    { tileX: 108, tileY: 108 },
  ]);
  assert.equal(resources.length, 8);
  for (const node of resources) assert.equal(map.passable[node.tileY * map.width + node.tileX], 1);

  players.forEach((start, player) => {
    const own = resources
      .filter((node) => node.amount === BASE_NODE_AMOUNT)
      .map((node) => distanceFromHeadquarters(start, node.tileX, node.tileY))
      .filter((distance) => distance < 40)
      .sort((a, b) => a - b);
    assert.equal(own.length, 3, `player ${player} has three own nodes`);
    assert.ok(own[0] >= 8 && own[1] <= 10, `player ${player}: near nodes at ${own[0]} and ${own[1]} tiles`);
    assert.ok(own[2] >= 23 && own[2] <= 27, `player ${player}: far node at ${own[2]} tiles`);
  });
  const middle = resources.filter((node) => node.amount === MIDDLE_NODE_AMOUNT);
  assert.equal(middle.length, 2);
  for (const node of middle) {
    assert.ok(Math.hypot(node.tileX + 0.5 - 64, node.tileY + 0.5 - 64) <= 10, 'a middle node lies near the centre');
  }
});

test('the spike-crossing map has point symmetry in heights, passable tiles, starts and nodes', () => {
  const heights = decodePng(readFileSync(join(SPIKE_MAP_DIR, 'height.png')));
  assert.equal(heights.channels, 1);
  const { map, players, resources } = parseMapFile(loadSpikeMap());
  const tiles = map.width * map.height;
  for (let tile = 0; tile < tiles; tile++) {
    assert.equal(heights.data[tile], heights.data[tiles - 1 - tile], `height of tile ${tile}`);
    assert.equal(map.passable[tile], map.passable[tiles - 1 - tile], `passable of tile ${tile}`);
  }
  const last = map.width - 1;
  assert.deepEqual(players[1], { tileX: last - (players[0].tileX + HQ_FOOTPRINT - 1), tileY: last - (players[0].tileY + HQ_FOOTPRINT - 1) });
  const key = (node: { tileX: number; tileY: number; amount: number }): string => `${node.tileX},${node.tileY},${node.amount}`;
  const mirrored = resources.map((node) => key({ tileX: last - node.tileX, tileY: last - node.tileY, amount: node.amount }));
  assert.deepEqual(mirrored.sort(), resources.map(key).sort());
});

// Small hand-made maps for the failure checks of the bake.
const SMALL = 40;
const LAND = 60;
const WATER_LEVEL = 48;
const SMALL_STARTS = [
  { tileX: 4, tileY: 4 },
  { tileX: 32, tileY: 32 },
];

type SmallMap = {
  heights: Uint8Array;
  blendWidth: number;
  entities: Record<string, unknown>;
};

function smallMap(): SmallMap {
  return {
    heights: new Uint8Array(SMALL * SMALL).fill(LAND),
    blendWidth: SMALL,
    entities: {
      name: 'small',
      waterLevel: WATER_LEVEL,
      maxSlope: 7,
      players: SMALL_STARTS,
      resources: [{ tileX: 20, tileY: 20, amount: 500 }],
    },
  };
}

function setHeight(map: SmallMap, x: number, y: number, height: number): void {
  map.heights[y * SMALL + x] = height;
}

function writeSmallMap(mapsDir: string, map: SmallMap): string {
  const dir = join(mapsDir, 'small');
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, 'height.png'), encodePng({ width: SMALL, height: SMALL, channels: 1, data: map.heights }));
  const blend = new Uint8Array(map.blendWidth * SMALL * 4).fill(255);
  writeFileSync(join(dir, 'blend.png'), encodePng({ width: map.blendWidth, height: SMALL, channels: 4, data: blend }));
  writeFileSync(join(dir, 'entities.json'), JSON.stringify(map.entities));
  return dir;
}

type BakeResult = { ok: boolean; output: string; mapFile: unknown; sourceHashes: Record<string, string> };

function bakeSmall(map: SmallMap): BakeResult {
  const mapsDir = mkdtempSync(join(tmpdir(), 'map-pipeline-'));
  try {
    const dir = writeSmallMap(mapsDir, map);
    const { ok, output } = runTool(BAKE_MAP, ['--name', 'small', '--maps-dir', mapsDir]);
    const sourceHashes = Object.fromEntries(
      ['height.png', 'blend.png', 'entities.json'].map((file) => [
        file,
        createHash('sha256').update(readFileSync(join(dir, file))).digest('hex'),
      ]),
    );
    const mapFile: unknown = ok ? JSON.parse(readFileSync(join(dir, 'map.json'), 'utf8')) : null;
    return { ok, output, mapFile, sourceHashes };
  } finally {
    rmSync(mapsDir, { recursive: true, force: true });
  }
}

test('the bake applies the water and slope rule and records the source hashes', () => {
  const map = smallMap();
  map.heights.fill(WATER_LEVEL + 3);
  setHeight(map, 12, 25, WATER_LEVEL + 11); // 8 above its 4 neighbours: steeper than maxSlope 7
  setHeight(map, 25, 12, WATER_LEVEL - 1); // under water; only 4 below its neighbours
  setHeight(map, 26, 12, WATER_LEVEL); // at the water level: passable
  const result = bakeSmall(map);
  assert.ok(result.ok, result.output);
  const parsed = parseMapFile(result.mapFile);
  const impassable = [];
  for (let tile = 0; tile < SMALL * SMALL; tile++) {
    if (parsed.map.passable[tile] === 0) impassable.push(`${tile % SMALL},${Math.floor(tile / SMALL)}`);
  }
  assert.deepEqual(impassable.sort(), ['12,24', '11,25', '12,25', '13,25', '12,26', '25,12'].sort());
  assert.deepEqual((result.mapFile as { sources: unknown }).sources, result.sourceHashes);
});

test('the bake fails when the image sizes differ', () => {
  const map = smallMap();
  map.blendWidth = SMALL + 1;
  const result = bakeSmall(map);
  assert.ok(!result.ok);
  assert.match(result.output, /sizes differ: height.png is 40 x 40, blend.png is 41 x 40/);
});

test('the bake fails when a headquarters ring tile is not passable', () => {
  const map = smallMap();
  setHeight(map, 3, 9, 10);
  const result = bakeSmall(map);
  assert.ok(!result.ok);
  assert.match(result.output, /player 0: tile \(\d+, \d+\) of the headquarters footprint or its 2-tile ring is not passable/);
});

test('the bake fails when a start cannot reach another start', () => {
  const map = smallMap();
  for (let x = 0; x < SMALL; x++) setHeight(map, x, 26, 10);
  const result = bakeSmall(map);
  assert.ok(!result.ok);
  assert.match(result.output, /player 1 at \(32, 32\) cannot reach player 0/);
});

test('the bake fails when a node is not on a passable tile', () => {
  const map = smallMap();
  setHeight(map, 20, 20, 10);
  const result = bakeSmall(map);
  assert.ok(!result.ok);
  assert.match(result.output, /resource 0 at \(20, 20\) is not on a passable tile/);
});

test('the bake fails when a node is reachable only by cutting a corner', () => {
  const map = smallMap();
  // Shallow water (within maxSlope of the land) on the four sides keeps the node tile passable;
  // the only way in is a diagonal step between two water tiles, which the movement rule forbids.
  map.heights.fill(WATER_LEVEL + 3);
  for (const [x, y] of [[20, 19], [19, 20], [21, 20], [20, 21]]) setHeight(map, x, y, WATER_LEVEL - 1);
  const result = bakeSmall(map);
  assert.ok(!result.ok);
  assert.match(result.output, /resource 0 at \(20, 20\) cannot be reached from the starts/);
});

test('the bake fails on invalid entities', () => {
  const unknownKey = smallMap();
  unknownKey.entities.extra = 1;
  assert.match(bakeSmall(unknownKey).output, /entities.json: unknown key "extra"/);
  const wrongName = smallMap();
  wrongName.entities.name = 'other';
  assert.match(bakeSmall(wrongName).output, /name "other" does not match --name small/);
  const outside = smallMap();
  outside.entities.resources = [{ tileX: SMALL, tileY: 0, amount: 1 }];
  assert.match(bakeSmall(outside).output, /resources\[0\].tileX: expected a value in \[0, 39\], got 40/);
  const onHeadquarters = smallMap();
  onHeadquarters.entities.resources = [{ tileX: 5, tileY: 5, amount: 1 }];
  assert.match(bakeSmall(onHeadquarters).output, /resource 0 lies on the headquarters footprint of player 0/);
});

// Strict loader: each change below must be rejected with a clear message.
function changed(change: (file: Record<string, unknown>) => void): Record<string, unknown> {
  const file = loadSpikeMap() as Record<string, unknown>;
  change(file);
  return file;
}

function passableBytes(file: Record<string, unknown>): Buffer {
  return Buffer.from(file.passable as string, 'base64');
}

test('parseMapFile rejects invalid map files', () => {
  const cases: [string, (file: Record<string, unknown>) => void, RegExp][] = [
    ['unknown key', (file) => { file.extra = true; }, /invalid map file at root: unknown key "extra"/],
    ['missing key', (file) => { delete file.sources; }, /at root: missing key "sources"/],
    ['other format', (file) => { file.format = 2; }, /at format: expected 1, got 2/],
    ['width as text', (file) => { file.width = '128'; }, /at width: expected an integer, got "128"/],
    ['height out of range', (file) => { file.height = 0; }, /at height: expected a value in \[1, 1024\], got 0/],
    ['passable too short', (file) => { file.passable = passableBytes(file).subarray(1).toString('base64'); }, /expected 16384 bytes \(width \* height\), got 16383/],
    ['passable not base64', (file) => { file.passable = '***'; }, /at passable: expected a string matching/],
    [
      'passable value 2',
      (file) => {
        const bytes = passableBytes(file);
        bytes[5] = 2;
        file.passable = bytes.toString('base64');
      },
      /tile 5 has value 2, expected 0 or 1/,
    ],
    ['one player', (file) => { file.players = (file.players as unknown[]).slice(0, 1); }, /at players: expected 2 to 8 entries, got 1/],
    ['player outside', (file) => { file.players = [{ tileX: 0, tileY: 0 }, { tileX: 128, tileY: 0 }]; }, /players\[1\].tileX: expected a value in \[0, 127\], got 128/],
    ['player with extra key', (file) => { file.players = [{ tileX: 0, tileY: 0, team: 1 }, { tileX: 1, tileY: 0 }]; }, /players\[0\]: unknown key "team"/],
    ['empty node', (file) => { file.resources = [{ tileX: 16, tileY: 27, amount: 0 }]; }, /resources\[0\].amount: expected a value in \[1, 1000000000\], got 0/],
    [
      'two nodes on one tile',
      (file) => { file.resources = [{ tileX: 16, tileY: 27, amount: 5 }, { tileX: 16, tileY: 27, amount: 6 }]; },
      /resources\[1\]: tile \(16, 27\) already has a node/,
    ],
    [
      'node on an impassable tile',
      (file) => {
        const tile = passableBytes(file).indexOf(0);
        file.resources = [{ tileX: tile % 128, tileY: Math.floor(tile / 128), amount: 5 }];
      },
      /resources\[0\]: tile \(\d+, \d+\) is not passable/,
    ],
    ['bad source hash', (file) => { file.sources = { 'height.png': 'x', 'blend.png': 'y', 'entities.json': 'z' }; }, /sources\["height.png"\]: expected a string matching/],
    ['not an object', (file) => { file.sources = []; }, /at sources: expected an object, got an array/],
  ];
  assert.ok(parseMapFile(loadSpikeMap()));
  for (const [label, change, message] of cases) {
    assert.throws(() => parseMapFile(changed(change)), message, label);
  }
  assert.throws(() => parseMapFile(null), /at root: expected an object, got null/);
});
