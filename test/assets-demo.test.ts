// Demo models (docs/spike/asset-spec.md, sections 8 and 9): tools/make-demo-models.mjs writes byte-identical files
// and keeps the ledger right, and the reader reads the project's demo files: node names, triangle counts,
// materials, skin and animation.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { parseGlb } from '../src/assets/gltf/index.ts';
import type { GltfAsset } from '../src/assets/gltf/index.ts';
import { bakeClip, flattenSkinned, flattenStatic } from '../src/assets/gltf/geometry.ts';

const ROOT = join(import.meta.dirname, '..');
const MAKE_DEMO_MODELS = join(ROOT, 'tools', 'make-demo-models.mjs');
const PROJECT_ASSETS = join(ROOT, 'public', 'assets');
const TANK_FILE = 'models/demo-tank/demo-tank.glb';
const SOLDIER_FILE = 'models/demo-soldier/demo-soldier.glb';
/** Triangles of one box. */
const BOX = 12;
const PNG_SIGNATURE = [137, 80, 78, 71, 13, 10, 26, 10];

type LedgerJson = { assets: Record<string, unknown>[] };

function makeDemoModels(assetsDir: string): void {
  const result = spawnSync(process.execPath, [MAKE_DEMO_MODELS, assetsDir], { encoding: 'utf8' });
  assert.equal(result.status, 0, result.stdout + result.stderr);
}

function withTempDir(body: (dir: string) => void): void {
  const dir = mkdtempSync(join(tmpdir(), 'demo-models-'));
  try {
    body(dir);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

function readLedger(assetsDir: string): LedgerJson {
  return JSON.parse(readFileSync(join(assetsDir, 'ledger.json'), 'utf8')) as LedgerJson;
}

function sha256(bytes: Uint8Array): string {
  return createHash('sha256').update(bytes).digest('hex');
}

function readProjectModel(file: string): GltfAsset {
  return parseGlb(new Uint8Array(readFileSync(join(PROJECT_ASSETS, file))));
}

function triangles(primitives: readonly { indices: Uint32Array }[]): number {
  return primitives.reduce((sum, primitive) => sum + primitive.indices.length / 3, 0);
}

test('make-demo-models writes byte-identical files and ledger on a second run', () => {
  withTempDir((dir) => {
    makeDemoModels(dir);
    const first = [TANK_FILE, SOLDIER_FILE, 'ledger.json'].map((file) => readFileSync(join(dir, file)));
    makeDemoModels(dir);
    const second = [TANK_FILE, SOLDIER_FILE, 'ledger.json'].map((file) => readFileSync(join(dir, file)));
    assert.deepEqual(second, first);

    const ledger = readLedger(dir);
    assert.deepEqual(
      ledger.assets.map((entry) => [entry.id, entry.file, entry.licence, entry.sha256]),
      [
        ['demo-tank', TANK_FILE, 'own', sha256(first[0])],
        ['demo-soldier', SOLDIER_FILE, 'own', sha256(first[1])],
      ],
    );
  });
});

test('make-demo-models matches the committed demo soldier', () => {
  // The soldier holds no compressed data, so its bytes do not depend on the zlib version (the tank's PNG does).
  withTempDir((dir) => {
    makeDemoModels(dir);
    assert.deepEqual(readFileSync(join(dir, SOLDIER_FILE)), readFileSync(join(PROJECT_ASSETS, SOLDIER_FILE)));
  });
});

test('make-demo-models replaces its own ledger entries and keeps the others', () => {
  withTempDir((dir) => {
    const other = {
      id: 'other-model',
      file: 'models/other/other.glb',
      sha256: '0'.repeat(64),
      title: 'Other',
      author: 'Someone',
      source: 'https://example.org/other',
      licence: 'CC0-1.0',
      licenceUrl: 'https://creativecommons.org/publicdomain/zero/1.0/',
      downloaded: '2026-12-01',
      changes: '',
    };
    const outdatedTank = { ...readLedger(PROJECT_ASSETS).assets[0], sha256: 'f'.repeat(64) };
    writeFileSync(join(dir, 'ledger.json'), JSON.stringify({ assets: [outdatedTank, other] }));
    makeDemoModels(dir);
    const ledger = readLedger(dir);
    assert.deepEqual(
      ledger.assets.map((entry) => entry.id),
      ['demo-tank', 'other-model', 'demo-soldier'],
    );
    assert.equal(ledger.assets[0].sha256, sha256(readFileSync(join(dir, TANK_FILE))));
    assert.deepEqual(ledger.assets[1], other);
  });
});

test('make-demo-models refuses a ledger that is not valid', () => {
  withTempDir((dir) => {
    writeFileSync(join(dir, 'ledger.json'), JSON.stringify({ assets: [{ id: 'x' }] }));
    const result = spawnSync(process.execPath, [MAKE_DEMO_MODELS, dir], { encoding: 'utf8' });
    assert.equal(result.status, 1);
    assert.match(result.stderr, /ledger\.json: assets\[0\]\.file: missing/);
  });
});

test('the reader reads the demo tank', () => {
  const tank = readProjectModel(TANK_FILE);
  assert.deepEqual(tank.warnings, []);
  assert.deepEqual(
    tank.nodes.map((node) => [node.name, node.parent]),
    [
      ['Tank', -1],
      ['Hull', 0],
      ['Turret', 1],
      ['Barrel', 2],
    ],
  );
  assert.deepEqual(tank.roots, [0]);
  assert.deepEqual(
    tank.materials.map((material) => [material.name, material.baseColorImage]),
    [
      ['Team', 0],
      ['Dark', -1],
    ],
  );
  assert.equal(tank.images.length, 1);
  assert.equal(tank.images[0].mimeType, 'image/png');
  assert.deepEqual([...tank.images[0].bytes.subarray(0, 8)], PNG_SIGNATURE);

  // Hull: body (Team) and two tracks (Dark); turret (Team); barrel (Dark).
  assert.deepEqual(
    tank.meshes.map((mesh) => [mesh.name, mesh.primitives.map((primitive) => [primitive.material, triangles([primitive])])]),
    [
      ['Hull', [[0, BOX], [1, 2 * BOX]]],
      ['Turret', [[0, BOX]]],
      ['Barrel', [[1, BOX]]],
    ],
  );
  for (const mesh of tank.meshes) {
    for (const primitive of mesh.primitives) {
      assert.notEqual(primitive.normals, null);
      assert.equal(primitive.uvs !== null, primitive.material === 0, 'only the textured material has texture coordinates');
      assert.equal(primitive.joints, null);
    }
  }

  const parts = flattenStatic(tank, ['Turret']);
  assert.deepEqual(
    parts.map((part) => [part.name, triangles(part.primitives)]),
    [
      ['body', 3 * BOX],
      ['Turret', 2 * BOX],
    ],
  );
});

test('the reader reads the demo soldier: skin and idle animation', () => {
  const soldier = readProjectModel(SOLDIER_FILE);
  assert.deepEqual(soldier.warnings, []);
  assert.deepEqual(
    soldier.nodes.map((node) => node.name),
    ['Soldier', 'Body', 'Hips', 'Spine', 'Head', 'ArmLeft', 'ArmRight'],
  );
  assert.deepEqual(
    soldier.materials.map((material) => material.name),
    ['Team', 'Dark', 'Skin'],
  );
  assert.equal(soldier.nodes[1].skin, 0);

  assert.equal(soldier.skins.length, 1);
  const [skin] = soldier.skins;
  assert.deepEqual(skin.joints, [2, 3, 4, 5, 6]);
  assert.equal(skin.inverseBindMatrices.length, 5 * 16);
  // Joint 1 (Spine) rests at y = 0.95 + 0.25: its inverse bind matrix moves it back to the origin.
  assert.equal(skin.inverseBindMatrices[16 + 13], Math.fround(-1.2));

  const primitives = soldier.meshes[0].primitives;
  // Team: torso, two arms, helmet; Dark: two legs; Skin: head.
  assert.deepEqual(
    primitives.map((primitive) => [primitive.material, triangles([primitive])]),
    [
      [0, 4 * BOX],
      [1, 2 * BOX],
      [2, BOX],
    ],
  );
  for (const { positions, joints, weights } of primitives) {
    const vertices = positions.length / 3;
    assert.equal(joints?.length, vertices * 4);
    assert.ok(weights !== null && weights.length === vertices * 4, 'every vertex has 4 weights');
    for (let v = 0; v < vertices; v++) {
      const sum: number = weights[v * 4] + weights[v * 4 + 1] + weights[v * 4 + 2] + weights[v * 4 + 3];
      assert.ok(Math.abs(sum - 1) < 1e-6, `weights of vertex ${v} sum to 1`);
    }
  }

  assert.equal(soldier.animations.length, 1);
  const [idle] = soldier.animations;
  assert.equal(idle.name, 'idle');
  assert.equal(idle.duration, 2);
  assert.deepEqual(
    idle.channels.map((channel) => [soldier.nodes[channel.node].name, channel.path, channel.interpolation]),
    [
      ['Hips', 'translation', 'LINEAR'],
      ['Spine', 'rotation', 'LINEAR'],
      ['Head', 'rotation', 'LINEAR'],
      ['ArmLeft', 'rotation', 'LINEAR'],
    ],
  );

  // The baked clip moves the vertices between the rest pose (t = 0) and the far pose (t = 1).
  const bind = flattenSkinned(soldier);
  const clip = bakeClip(soldier, { animation: 0, fps: 1 });
  const vertexCount = bind.reduce((sum, primitive) => sum + primitive.positions.length / 3, 0);
  assert.equal(clip.vertexCount, vertexCount);
  let largestMove = 0;
  for (let i = 0; i < vertexCount * 3; i++) {
    largestMove = Math.max(largestMove, Math.abs(clip.positions[vertexCount * 3 + i] - clip.positions[i]));
  }
  assert.ok(largestMove > 0.02, `the idle clip moves vertices (largest move ${largestMove})`);
});
