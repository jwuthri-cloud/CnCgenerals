// The Paris map (docs/design/map-paris.md): the checked-in files are what tools/make-paris.mjs and
// tools/bake-map.mjs make, and the map is a mirror across the river, so both players get the same ground.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { parseMapFile } from '../src/match/map-file.ts';

const ROOT = join(import.meta.dirname, '..');
const PARIS = join(ROOT, 'maps', 'paris');
// The PNG bytes depend on the zlib version (see map-pipeline.test.ts), so only these are compared byte for byte.
const TEXT_FILES = ['entities.json', 'layout.json'];

function run(script: string, args: readonly string[]): void {
  const result = spawnSync(process.execPath, [join(ROOT, 'tools', script), ...args], { encoding: 'utf8' });
  assert.equal(result.status, 0, result.stdout + result.stderr);
}

test('make-paris and bake-map remake the checked-in Paris files', () => {
  const dir = mkdtempSync(join(tmpdir(), 'map-paris-'));
  try {
    run('make-paris.mjs', ['--maps-dir', dir]);
    run('bake-map.mjs', ['--name', 'paris', '--maps-dir', dir]);
    for (const file of TEXT_FILES) {
      assert.equal(readFileSync(join(dir, 'paris', file), 'utf8'), readFileSync(join(PARIS, file), 'utf8'), file);
    }
    const made = JSON.parse(readFileSync(join(dir, 'paris', 'map.json'), 'utf8'));
    const checkedIn = JSON.parse(readFileSync(join(PARIS, 'map.json'), 'utf8'));
    assert.equal(made.passable, checkedIn.passable);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('Paris is a mirror across the river: passable tiles, starts and nodes', () => {
  const { map, players, resources } = parseMapFile(JSON.parse(readFileSync(join(PARIS, 'map.json'), 'utf8')));
  const { width, height, passable } = map;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      assert.equal(passable[y * width + x], passable[(height - 1 - y) * width + x], `tile (${x}, ${y})`);
    }
  }
  const footprint = 4;
  assert.deepEqual(players[1], { tileX: players[0].tileX, tileY: height - footprint - players[0].tileY });
  const key = (n: { tileX: number; tileY: number; amount: number }) => `${n.tileX},${n.tileY},${n.amount}`;
  const mirrored = resources.map((n) => key({ ...n, tileY: height - 1 - n.tileY })).sort();
  assert.deepEqual(mirrored, resources.map(key).sort());
});

test('Paris has the capture points and oil seeps of design 3.7 and 3.10, mirrored across the river', () => {
  const { map, points, seeps } = parseMapFile(JSON.parse(readFileSync(join(PARIS, 'map.json'), 'utf8')));
  assert.deepEqual(points.map((p) => p.kind).toSorted(), [0, 0, 0, 0, 1, 1]); // 0 pump, 1 radar (map-file.ts)
  assert.equal(seeps.length, 6);
  const key = (t: { tileX: number; tileY: number; kind?: number }) => `${t.kind ?? -1},${t.tileX},${t.tileY}`;
  for (const sites of [points, seeps]) {
    const mirrored = sites.map((t) => key({ ...t, tileY: map.height - 1 - t.tileY })).sort();
    assert.deepEqual(mirrored, sites.map(key).sort());
  }
});

test('the Unity copy of Paris (StreamingAssets) equals maps/: the game plays the same map', () => {
  for (const file of ['map.json', 'entities.json', 'layout.json']) {
    const copy = readFileSync(join(ROOT, 'unity', 'Assets', 'StreamingAssets', 'Maps', 'paris', file));
    assert.ok(readFileSync(join(PARIS, file)).equals(copy), `${file} differs; copy maps/paris/${file} to unity/Assets/StreamingAssets/Maps/paris/`);
  }
});
