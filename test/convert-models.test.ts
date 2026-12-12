// tools/convert-models.mjs (docs/spike/asset-spec.md, sections 11.3, 11.6, 12.3 and 12.9): in a temporary folder with
// small OBJ and MTL texts, the GLB layout, the ledger update, --check and every error; with a small skinned GLB, the
// soldier recipes and their errors; with a small textured GLB, the copy recipes of section 14.2 and --only; then --check
// on the project's own files when the downloaded sources are on this machine.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { bakeClip, flattenSkinned, nodeWorldMatrices, parseGlb, type GltfAnimation, type GltfAsset } from '../src/assets/gltf/index.ts';
import { flattenStatic } from '../src/assets/gltf/geometry.ts';
import { FLOAT, GltfBuilder, UNSIGNED_SHORT } from './helpers/glb-writer.ts';
import { JOINT_PREFIX, smallSoldierBuilder } from './helpers/small-soldier.ts';

const ROOT = join(import.meta.dirname, '..');
const CONVERT_MODELS = join(ROOT, 'tools', 'convert-models.mjs');
const OBJ_PATH = 'pack/extracted/OBJ/model.obj';
const OUTPUT = 'models/test-model/model.glb';
const ARCHIVE = 'https://example.org/pack.zip';
const ARCHIVE_SHA256 = 'a'.repeat(64);
const COMPONENT_UNSIGNED_SHORT = 5123;
/** Byte offset of the JSON chunk's data in a GLB file: file header (12) and chunk header (8). */
const GLB_JSON_OFFSET = 20;

/**
 * Three pieces: a quad on the ground (material Hull, normals from vn), a triangle above it (material Paint, no
 * normals: the turret) and a triangle off to the side (material Paint, normals from vn). The MTL lists a material
 * that no face uses first, and Paint before Hull.
 */
const OBJ_TEXT = [
  'mtllib model.mtl',
  'o Model',
  'v 0 0 0',
  'v 2 0 0',
  'v 2 0 2',
  'v 0 0 2',
  'v 0.5 1 0.5',
  'v 1.5 1 0.5',
  'v 1 1 1.5',
  'v 3 0 0',
  'v 4 0 0',
  'v 3 0 1',
  'vn 0 2 0',
  'vt 0 0',
  'usemtl Hull',
  'f 1/1/1 4/1/1 3/1/1 2/1/1',
  'usemtl Paint',
  'f 5 6 7',
  'f 8//1 10//1 9//1',
  '',
].join('\n');
const MTL_TEXT = ['newmtl Unused', 'Kd 1 1 1', 'newmtl Paint', 'Kd 0.5 0.25 0.125', 'd 0.5', 'newmtl Hull', 'Kd 0.25 0.5 0.75', ''].join('\n');
const TURRET_PIVOT = [1, 1, 1];

type Json = Record<string, unknown>;
type Box = { min: number[]; max: number[] };
type Part = { name: string; pivot: number[]; boxes: Box[] };
type LedgerJson = { assets: Json[] };

const LEDGER_FIELDS = {
  title: 'Test model',
  author: 'Someone (https://example.org/someone)',
  source: 'https://example.org/pack',
  licence: 'CC-BY-4.0',
  licenceUrl: 'https://creativecommons.org/licenses/by/4.0/',
  downloaded: '2026-12-07',
  changes: 'Converted.',
};

const TURRET: Part = { name: 'Turret', pivot: TURRET_PIVOT, boxes: [{ min: [0, 0.5, 0], max: [2, 2, 2] }] };

function sha256(bytes: Uint8Array | string): string {
  return createHash('sha256').update(bytes).digest('hex');
}

type Folder = { dir: string; incoming: string; assets: string; recipes: string };

/** Writes the sources and a recipe that matches them; `change` edits the recipe before it is written. */
function writeFolder(dir: string, options: { obj?: string; mtl?: string; parts?: Part[]; change?: (recipe: Json) => void } = {}): Folder {
  const obj = options.obj ?? OBJ_TEXT;
  const mtl = options.mtl ?? MTL_TEXT;
  const folder = { dir, incoming: join(dir, 'incoming'), assets: join(dir, 'assets'), recipes: join(dir, 'conversions.json') };
  mkdirSync(join(folder.incoming, 'pack', 'extracted', 'OBJ'), { recursive: true });
  mkdirSync(folder.assets, { recursive: true });
  writeFileSync(join(folder.incoming, OBJ_PATH), obj);
  writeFileSync(join(folder.incoming, 'pack', 'extracted', 'OBJ', 'model.mtl'), mtl);
  const recipe: Json = {
    id: 'test-model',
    source: { obj: OBJ_PATH, objSha256: sha256(obj), mtlSha256: sha256(mtl), archive: ARCHIVE, archiveSha256: ARCHIVE_SHA256 },
    output: OUTPUT,
    parts: options.parts ?? [TURRET],
    ledger: { ...LEDGER_FIELDS },
  };
  options.change?.(recipe);
  writeFileSync(folder.recipes, JSON.stringify({ conversions: [recipe] }));
  return folder;
}

type RunResult = { status: number | null; stdout: string; stderr: string };

function convert(folder: Folder, ...extra: string[]): RunResult {
  const result = spawnSync(
    process.execPath,
    [CONVERT_MODELS, '--recipes', folder.recipes, '--incoming', folder.incoming, '--assets', folder.assets, ...extra],
    { encoding: 'utf8' },
  );
  return { status: result.status, stdout: result.stdout, stderr: result.stderr };
}

function convertOk(folder: Folder, ...extra: string[]): RunResult {
  const result = convert(folder, ...extra);
  assert.equal(result.status, 0, result.stdout + result.stderr);
  return result;
}

/** Runs the tool and expects it to fail with a message that contains `expected`. */
function assertFails(folder: Folder, expected: string, output = OUTPUT): void {
  const result = convert(folder);
  assert.equal(result.status, 1, result.stdout + result.stderr);
  assert.ok(result.stderr.includes(expected), `expected "${expected}" in:\n${result.stderr}`);
  assert.equal(existsSync(join(folder.assets, output)), false, 'a failing run writes no model');
}

function withTempDir(body: (dir: string) => void): void {
  const dir = mkdtempSync(join(tmpdir(), 'convert-models-'));
  try {
    body(dir);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

function readGlb(folder: Folder): Uint8Array {
  return new Uint8Array(readFileSync(join(folder.assets, OUTPUT)));
}

/** The glTF JSON document inside a GLB file. */
function glbJson(bytes: Uint8Array): Json {
  const length = new DataView(bytes.buffer, bytes.byteOffset).getUint32(12, true);
  return JSON.parse(new TextDecoder().decode(bytes.subarray(GLB_JSON_OFFSET, GLB_JSON_OFFSET + length))) as Json;
}

function readLedger(folder: Folder): LedgerJson {
  return JSON.parse(readFileSync(join(folder.assets, 'ledger.json'), 'utf8')) as LedgerJson;
}

/** Positions of a primitive as sorted "x y z" strings, moved by `offset`. */
function points(positions: Float32Array, offset: readonly number[] = [0, 0, 0]): string[] {
  const list: string[] = [];
  for (let i = 0; i < positions.length; i += 3) list.push([0, 1, 2].map((axis) => positions[i + axis] + offset[axis]).join(' '));
  return list.sort();
}

test('convert-models: nodes, part pivot, primitives per material, colours, normals and shared vertices', () => {
  withTempDir((dir) => {
    const folder = writeFolder(dir);
    const result = convertOk(folder);
    assert.match(
      result.stdout,
      /models\/test-model\/model\.glb: 4 triangles; body 2 pieces 3 triangles, Turret 1 pieces 1 triangles; 2 materials; dropped 1 texture coordinates and 0 zero-area triangles; \d+ bytes; sha256 [0-9a-f]{64}/,
    );
    const bytes = readGlb(folder);
    const asset = parseGlb(bytes);
    assert.deepEqual(asset.warnings, []);
    assert.deepEqual(
      asset.nodes.map((node) => [node.name, node.parent, node.mesh, [...node.translation]]),
      [
        ['Body', -1, 0, [0, 0, 0]],
        ['Turret', 0, 1, TURRET_PIVOT],
      ],
    );
    // Only the used materials, in MTL order: Paint, then Hull.
    assert.deepEqual(
      asset.materials.map((material) => [material.name, [...material.baseColor], material.alphaMode, material.metallic, material.roughness]),
      [
        ['Paint', [0.5, 0.25, 0.125, 0.5], 'BLEND', 0, 1],
        ['Hull', [0.25, 0.5, 0.75, 1], 'OPAQUE', 0, 1],
      ],
    );
    const [body, turret] = asset.meshes;
    assert.deepEqual(
      body.primitives.map((primitive) => [primitive.material, primitive.indices.length / 3, primitive.positions.length / 3]),
      [
        [0, 1, 3],
        [1, 2, 4],
      ],
      'the quad is two triangles over four shared vertices',
    );
    assert.deepEqual([...body.primitives[1].normals!], [0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0], 'vn scaled to length 1');
    // The turret's vertices are relative to its pivot; its face has no vn, so it gets the face normal.
    assert.deepEqual(points(turret.primitives[0].positions), ['-0.5 0 -0.5', '0 0 0.5', '0.5 0 -0.5']);
    assert.deepEqual([...turret.primitives[0].normals!], [0, -1, 0, 0, -1, 0, 0, -1, 0]);
    assert.equal(turret.primitives[0].uvs, null, 'texture coordinates are dropped');

    // With the part separated, the reader gives the file's own positions back.
    const [bodyPart, turretPart] = flattenStatic(asset, ['Turret']);
    assert.deepEqual(turretPart.pivot, TURRET_PIVOT);
    assert.deepEqual(points(turretPart.primitives[0].positions, turretPart.pivot), ['0.5 1 0.5', '1 1 1.5', '1.5 1 0.5']);
    assert.deepEqual(
      bodyPart.primitives.flatMap((primitive) => points(primitive.positions)).sort(),
      ['0 0 0', '0 0 2', '2 0 0', '2 0 2', '3 0 0', '3 0 1', '4 0 0'],
    );

    const json = glbJson(bytes);
    assert.deepEqual(json.asset, { version: '2.0', generator: 'tools/convert-models.mjs', copyright: `${LEDGER_FIELDS.author}, ${LEDGER_FIELDS.licence}` });
    const accessors = json.accessors as { componentType: number }[];
    const meshes = json.meshes as { primitives: { indices: number }[] }[];
    for (const mesh of meshes) {
      for (const primitive of mesh.primitives) assert.equal(accessors[primitive.indices].componentType, COMPONENT_UNSIGNED_SHORT, '16-bit indices');
    }
  });
});

/**
 * One corner of a box: a ground triangle (vn up) and a wall triangle (vn -Z) share positions 1 and 2, and a second
 * ground triangle without vn, whose face normal is up, shares positions 1 and 3 with the first.
 */
const BOX_CORNER_OBJ_TEXT = [
  'mtllib model.mtl',
  'v 0 0 0',
  'v 1 0 0',
  'v 0 0 1',
  'v 0 1 0',
  'v -1 0 0',
  'vn 0 1 0',
  'vn 0 0 -1',
  'usemtl Hull',
  'f 1//1 3//1 2//1',
  'f 1//2 2//2 4//2',
  'f 1 5 3',
  '',
].join('\n');

test('convert-models: corners merge only when both the position and the normal are the same', () => {
  withTempDir((dir) => {
    const folder = writeFolder(dir, { obj: BOX_CORNER_OBJ_TEXT, parts: [] });
    convertOk(folder);
    const [primitive] = parseGlb(readGlb(folder)).meshes[0].primitives;
    const vertices: string[] = [];
    for (let i = 0; i < primitive.positions.length; i += 3) {
      vertices.push(`${[...primitive.positions.subarray(i, i + 3)].join(' ')} | ${[...primitive.normals!.subarray(i, i + 3)].join(' ')}`);
    }
    // Positions 1 and 2 are each two vertices, one per normal. The corners of the third triangle at positions 1 and 3
    // get the face normal, which equals vn 1, so they merge with the first triangle's corners.
    assert.deepEqual(vertices.sort(), [
      '-1 0 0 | 0 1 0',
      '0 0 0 | 0 0 -1',
      '0 0 0 | 0 1 0',
      '0 0 1 | 0 1 0',
      '0 1 0 | 0 0 -1',
      '1 0 0 | 0 0 -1',
      '1 0 0 | 0 1 0',
    ]);
    const indices = [...primitive.indices];
    assert.deepEqual([indices[6], indices[8]], [indices[0], indices[1]], 'the third triangle reuses the first one\'s vertices');
  });
});

test('convert-models: a position or normal that is not finite as a 32-bit float is an error that names the vertex', () => {
  withTempDir((dir) => {
    const farPivot = writeFolder(dir, { parts: [{ ...TURRET, pivot: [-1e39, 1, 0] }] });
    assertFails(farPivot, 'test-model: OBJ vertex 5: its position relative to the pivot [1e+39,0,0.5] is outside the range of a 32-bit float');
    // The length of this normal overflows, so scaling it to length 1 gives 0.
    const hugeNormal = writeFolder(dir, { obj: OBJ_TEXT.replace('vn 0 2 0', 'vn 0 1.7e308 1.7e308') });
    assertFails(hugeNormal, 'test-model: OBJ vertex 1: its normal [0,0,0] is not a finite unit vector as 32-bit floats');
  });
});

test('convert-models: a model without parts is one Body node', () => {
  withTempDir((dir) => {
    const folder = writeFolder(dir, { parts: [] });
    convertOk(folder);
    const asset = parseGlb(readGlb(folder));
    assert.deepEqual(
      asset.nodes.map((node) => [node.name, node.children]),
      [['Body', []]],
    );
    assert.equal(
      asset.meshes[0].primitives.reduce((sum, primitive) => sum + primitive.indices.length / 3, 0),
      4,
    );
  });
});

test('convert-models: two runs give the same bytes; the ledger entry is inserted, then replaced in place', () => {
  withTempDir((dir) => {
    const other = {
      id: 'other-model',
      file: 'models/other/other.glb',
      sha256: '0'.repeat(64),
      title: 'Other',
      author: 'this project',
      source: 'somewhere',
      licence: 'own',
      licenceUrl: '',
      downloaded: '',
      changes: '',
    };
    let folder = writeFolder(dir);
    writeFileSync(join(folder.assets, 'ledger.json'), JSON.stringify({ assets: [other] }));
    convertOk(folder);
    const first = readGlb(folder);
    const inserted = readLedger(folder);
    assert.deepEqual(inserted.assets, [other, { id: 'test-model', file: OUTPUT, sha256: sha256(first), ...LEDGER_FIELDS }]);

    const later = { ...other, id: 'later-model', file: 'models/later/later.glb' };
    writeFileSync(join(folder.assets, 'ledger.json'), JSON.stringify({ assets: [...inserted.assets, later] }));
    folder = writeFolder(dir, { change: (recipe) => ((recipe.ledger as Json).title = 'Renamed') });
    convertOk(folder);
    assert.deepEqual(readGlb(folder), first);
    const replaced = readLedger(folder);
    assert.deepEqual(
      replaced.assets.map((entry) => [entry.id, entry.title]),
      [
        ['other-model', 'Other'],
        ['test-model', 'Renamed'],
        ['later-model', 'Other'],
      ],
    );
    assert.equal(readFileSync(join(folder.assets, 'ledger.json'), 'utf8'), `${JSON.stringify(replaced, null, 2)}\n`);
  });
});

test('convert-models --check passes after a run and fails after a byte of the GLB or a ledger field changes', () => {
  withTempDir((dir) => {
    const folder = writeFolder(dir);
    convertOk(folder);
    const ledgerText = readFileSync(join(folder.assets, 'ledger.json'), 'utf8');
    const passed = convertOk(folder, '--check');
    assert.match(passed.stdout, /convert-models: OK, 1 models match their recipes/);
    assert.equal(readFileSync(join(folder.assets, 'ledger.json'), 'utf8'), ledgerText, '--check writes nothing');

    const original = readGlb(folder);
    const changed = new Uint8Array(original);
    changed[changed.length - 1] ^= 0xff;
    writeFileSync(join(folder.assets, OUTPUT), changed);
    const byteChanged = convert(folder, '--check');
    assert.equal(byteChanged.status, 1);
    assert.deepEqual(byteChanged.stderr.split('\n').slice(0, 1), [
      `${OUTPUT}: differs from the conversion (sha256 on disk ${sha256(changed)}, converted ${sha256(original)})`,
    ]);
    assert.deepEqual(readGlb(folder), changed, '--check writes nothing');

    writeFileSync(join(folder.assets, OUTPUT), original);
    const ledger = JSON.parse(ledgerText) as LedgerJson;
    ledger.assets[0].changes = 'Edited by hand.';
    writeFileSync(join(folder.assets, 'ledger.json'), JSON.stringify(ledger));
    const fieldChanged = convert(folder, '--check');
    assert.equal(fieldChanged.status, 1);
    assert.deepEqual(fieldChanged.stderr.split('\n').slice(0, 1), ['ledger.json: "test-model".changes is "Edited by hand.", the recipe gives "Converted."']);
  });
});

test('convert-models: a source with the wrong hash is refused before it is parsed', () => {
  withTempDir((dir) => {
    const folder = writeFolder(dir, { change: (recipe) => ((recipe.source as Json).objSha256 = 'b'.repeat(64)) });
    assertFails(folder, `${join(folder.incoming, OBJ_PATH)}: SHA-256 is ${sha256(OBJ_TEXT)}, the recipe expects ${'b'.repeat(64)}`);
    const mtl = writeFolder(dir, { change: (recipe) => ((recipe.source as Json).mtlSha256 = 'c'.repeat(64)) });
    assertFails(mtl, `the recipe expects ${'c'.repeat(64)}`);
  });
});

test('convert-models: a missing source names the archive, its hash and the folder to extract it into', () => {
  withTempDir((dir) => {
    const folder = writeFolder(dir, { change: (recipe) => ((recipe.source as Json).obj = 'pack/extracted/OBJ/missing.obj') });
    assertFails(
      folder,
      `source file ${join(folder.incoming, 'pack/extracted/OBJ/missing.obj')} not found. It comes from ${ARCHIVE} (SHA-256 ${ARCHIVE_SHA256}): ` +
        `download that archive and extract its files into ${join(folder.incoming, 'pack', 'extracted')}. This tool never downloads.`,
    );
  });
});

test('convert-models: a read error names the source path', () => {
  withTempDir((dir) => {
    const folder = writeFolder(dir, { change: (recipe) => ((recipe.source as Json).obj = 'pack/extracted/OBJ') });
    assertFails(folder, `test-model: ${join(folder.incoming, 'pack/extracted/OBJ')}: EISDIR`);
  });
});

test('convert-models: a piece inside boxes of two parts, and a part without a piece', () => {
  withTempDir((dir) => {
    const twice = writeFolder(dir, { parts: [TURRET, { ...TURRET, name: 'Hatch', pivot: [0, 0, 0] }] });
    assertFails(twice, 'piece 1 (centre [1,1,1]) lies inside boxes of the parts "Turret" and "Hatch"');
    const empty = writeFolder(dir, { parts: [TURRET, { name: 'Antenna', pivot: [0, 0, 0], boxes: [{ min: [9, 9, 9], max: [10, 10, 10] }] }] });
    assertFails(empty, `part "Antenna" has no piece: no piece's centre lies inside its boxes`);
  });
});

test('convert-models: an undefined material and a face without a material are errors', () => {
  withTempDir((dir) => {
    const undefinedMaterial = writeFolder(dir, { obj: OBJ_TEXT.replace('usemtl Hull', 'usemtl Ghost') });
    assertFails(undefinedMaterial, `material "Ghost" is used by a face but ${join(undefinedMaterial.incoming, 'pack/extracted/OBJ/model.mtl')} does not define it`);
    const noMaterial = writeFolder(dir, { obj: OBJ_TEXT.replace('usemtl Hull\n', '') });
    assertFails(noMaterial, 'triangle 0 has no material: a face comes before the first "usemtl" line');
  });
});

test('convert-models: a bad recipe gives one line per problem', () => {
  withTempDir((dir) => {
    const folder = writeFolder(dir, {
      change: (recipe) => {
        recipe.extra = true;
        delete recipe.parts;
      },
    });
    const result = convert(folder);
    assert.equal(result.status, 1);
    const recipes = folder.recipes;
    assert.deepEqual(result.stderr.trim().split('\n'), [
      `convert-models failed: ${recipes}: conversions[0].extra: unknown key`,
      `${recipes}: conversions[0].parts: missing`,
    ]);

    const second = writeFolder(dir, {
      change: (recipe) => {
        recipe.output = 'models/other-id/model.glb';
        (recipe.source as Json).obj = '../outside.obj';
        recipe.parts = [{ name: 'Body', pivot: [0, 0], boxes: [] }];
      },
    });
    const lines = convert(second).stderr.trim().split('\n');
    assert.deepEqual(lines, [
      `convert-models failed: ${recipes}: conversions[0].source.obj: must be a relative path without "..", "\\", a leading "/" or a control character, got "../outside.obj"`,
      `${recipes}: conversions[0].output: must be models/test-model/<name>.glb, got "models/other-id/model.glb"`,
      `${recipes}: conversions[0].parts[0].name: "Body" is reserved for the rest of the model`,
      `${recipes}: conversions[0].parts[0].pivot: must be three finite numbers, got [0,0]`,
      `${recipes}: conversions[0].parts[0].boxes: must hold at least one box`,
    ]);

    const control = writeFolder(dir, { change: (recipe) => ((recipe.source as Json).obj = `${OBJ_PATH}\u0000x`) });
    assert.deepEqual(convert(control).stderr.trim().split('\n'), [
      `convert-models failed: ${recipes}: conversions[0].source.obj: must be a relative path without "..", "\\", a leading "/" or a control character, got ${JSON.stringify(`${OBJ_PATH}\u0000x`)}`,
    ]);

    const licence = writeFolder(dir, { change: (recipe) => ((recipe.ledger as Json).licence = 'MIT') });
    assert.deepEqual(convert(licence).stderr.trim().split('\n'), [
      `convert-models failed: ${recipes}: conversions[0]: its ledger entry is not valid: licence: must be one of own, CC0-1.0, CC-BY-4.0, CC-BY-3.0, CC-BY-SA-4.0, OFL-1.1, got "MIT"`,
    ]);
  });
});

// ---------------------------------------------------------------------------------------------
// Soldier recipes (section 12.3), with the small skinned model of test/helpers/small-soldier.ts

type WeaponPart = { name: string; color: number[]; positions: number[]; normals: number[]; indices: number[] };
type SoldierRigModule = { buildSoldier(asset: GltfAsset, kind: string): { animations: GltfAnimation[]; weapon: { joint: number; parts: WeaponPart[] } } };

// The rig is plain JavaScript under tools/; load it by URL so that the type-check skips it.
const RIG_URL = new URL('../tools/lib/soldier-rig.mjs', import.meta.url).href;
const { buildSoldier } = (await import(RIG_URL)) as SoldierRigModule;

const SOLDIER_FOLDER = 'soldier-pack';
const SOLDIER_GLB = `${SOLDIER_FOLDER}/soldier.glb`;
const SOLDIER_PAGE = 'https://example.org/models/soldier';
const SOLDIER_OUTPUT = 'models/test-soldier/soldier.glb';
/** Per kind: the joint that carries the weapon, the weapon's materials and its triangles. */
const SOLDIER_KINDS: Record<string, { joint: string; parts: string[]; triangles: number }> = {
  rifle: { joint: 'RightHand', parts: ['Weapon_Gun', 'Weapon_Wood'], triangles: 72 },
  rocket: { joint: 'Spine2', parts: ['Weapon_Tube', 'Weapon_Gun'], triangles: 60 },
};
const CLIP_NAMES = ['idle', 'walk', 'fire'];
const CLIP_FPS = 30;
/** The small soldier: one triangle per joint, 16 joints, two materials. */
const SMALL_SOLDIER_TRIANGLES = 16;
const SMALL_SOLDIER_MATERIALS = 2;
/** Positions go through 32-bit floats and two matrices; the rest pose and a joint's frame agree up to this. */
const POSITION_TOLERANCE = 1e-5;
/** A weapon vertex moves at least this far during the clips: the check of its path is not empty. */
const LEAST_WEAPON_TRAVEL = 0.01;
/** The first bytes of a PNG file: enough for the reader to take it as an image. */
const PNG_SIGNATURE = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];

type Builder = ReturnType<typeof smallSoldierBuilder>;

/** Writes the source GLB and a soldier recipe that matches it; `change` edits the recipe before it is written. */
function writeSoldierFolder(dir: string, options: { builder?: Builder; kind?: string; change?: (recipe: Json) => void } = {}): Folder {
  const glb = (options.builder ?? smallSoldierBuilder()).toGlb();
  const folder = { dir, incoming: join(dir, 'incoming'), assets: join(dir, 'assets'), recipes: join(dir, 'conversions.json') };
  mkdirSync(join(folder.incoming, SOLDIER_FOLDER), { recursive: true });
  mkdirSync(folder.assets, { recursive: true });
  writeFileSync(join(folder.incoming, SOLDIER_GLB), glb);
  const recipe: Json = {
    id: 'test-soldier',
    source: { glb: SOLDIER_GLB, glbSha256: sha256(glb), page: SOLDIER_PAGE },
    output: SOLDIER_OUTPUT,
    soldier: options.kind ?? 'rifle',
    ledger: { ...LEDGER_FIELDS },
  };
  options.change?.(recipe);
  writeFileSync(folder.recipes, JSON.stringify({ conversions: [recipe] }));
  return folder;
}

/** A small soldier whose JSON `edit` changes before it is written. */
function editedSoldier(edit: (json: Json, builder: Builder) => void): Builder {
  const builder = smallSoldierBuilder();
  edit(builder.json, builder);
  return builder;
}

const withoutAnimations = (asset: GltfAsset): GltfAsset => ({ ...asset, animations: [] });

function largestDifference(a: ArrayLike<number>, b: ArrayLike<number>): number {
  assert.equal(a.length, b.length);
  let largest = 0;
  for (let i = 0; i < a.length; i++) largest = Math.max(largest, Math.abs(a[i] - b[i]));
  return largest;
}

/** A point in the frame of a joint whose world matrix (16 numbers from `offset`) has no scale: R^T x (point - t). */
function inJointFrame(world: Float32Array, offset: number, point: ArrayLike<number>): number[] {
  const relative = [0, 1, 2].map((axis) => point[axis] - world[offset + 12 + axis]);
  return [0, 1, 2].map((column) => [0, 1, 2].reduce((sum, axis) => sum + world[offset + column * 4 + axis] * relative[axis], 0));
}

test('convert-models: a soldier recipe keeps the source\'s nodes, mesh, materials and skin, and adds the clips and the weapon', () => {
  for (const [kind, expected] of Object.entries(SOLDIER_KINDS)) {
    withTempDir((dir) => {
      const folder = writeSoldierFolder(dir, { kind });
      const result = convertOk(folder);
      assert.match(
        result.stdout,
        new RegExp(
          `models/test-soldier/soldier\\.glb: ${SMALL_SOLDIER_TRIANGLES + expected.triangles} triangles \\(body ${SMALL_SOLDIER_TRIANGLES}, ${kind} ${expected.triangles} ` +
            `on joint "mixamorig:${expected.joint}"\\); 4 materials; 16 joints; dropped the texture coordinates of 48 vertices and the source's animations: "mixamo\\.com"; ` +
            `clips idle: 33 frames, .*; walk: 14 frames, .*; fire: 12 frames, .*; \\d+ bytes; sha256 [0-9a-f]{64}`,
        ),
      );
      const bytes = new Uint8Array(readFileSync(join(folder.assets, SOLDIER_OUTPUT)));
      const output = parseGlb(bytes);
      const source = parseGlb(smallSoldierBuilder().toGlb());
      const soldier = buildSoldier(source, kind);
      assert.deepEqual(output.warnings, []);
      assert.deepEqual(output.roots, source.roots);
      assert.deepEqual(output.nodes, source.nodes);
      assert.deepEqual(output.skins, source.skins);
      assert.deepEqual(output.images, []);

      // The source's materials, then one per weapon part: its colour, not metallic, fully rough.
      assert.deepEqual(output.materials.slice(0, SMALL_SOLDIER_MATERIALS), source.materials);
      assert.deepEqual(
        output.materials.slice(SMALL_SOLDIER_MATERIALS).map((material) => [material.name, [...material.baseColor], material.metallic, material.roughness, material.alphaMode]),
        soldier.weapon.parts.map((part) => [part.name, [...part.color, 1], 0, 1, 'OPAQUE']),
      );
      assert.deepEqual(
        soldier.weapon.parts.map((part) => part.name),
        expected.parts,
      );

      // Only the three clips: the source's own animation is gone.
      assert.deepEqual(
        output.animations.map((animation) => animation.name),
        CLIP_NAMES,
      );
      assert.deepEqual(
        output.animations.map((animation) => animation.channels),
        soldier.animations.map((animation) => animation.channels),
      );

      // The source's primitives without texture coordinates, then one skinned primitive per weapon part.
      const [mesh] = output.meshes;
      const sourcePrimitives = source.meshes[0].primitives;
      assert.deepEqual(
        mesh.primitives.slice(0, sourcePrimitives.length),
        sourcePrimitives.map((primitive) => ({ ...primitive, uvs: null })),
      );
      const jointNumber = source.skins[0].joints.indexOf(soldier.weapon.joint);
      mesh.primitives.slice(sourcePrimitives.length).forEach((primitive, index) => {
        const part = soldier.weapon.parts[index];
        const vertices = part.positions.length / 3;
        assert.equal(primitive.material, SMALL_SOLDIER_MATERIALS + index);
        assert.deepEqual(primitive.indices, Uint32Array.from(part.indices));
        assert.deepEqual(primitive.joints, Uint16Array.from({ length: vertices * 4 }, (_, i) => (i % 4 === 0 ? jointNumber : 0)));
        assert.deepEqual(primitive.weights, Float32Array.from({ length: vertices * 4 }, (_, i) => (i % 4 === 0 ? 1 : 0)));
        assert.equal(primitive.uvs, null);
      });

      // At rest: the source's body as it was, and the weapon where buildSoldier put it.
      const rest = flattenSkinned(withoutAnimations(output));
      flattenSkinned(withoutAnimations(source)).forEach((group, index) => assert.deepEqual(rest[index], { ...group, uvs: null }));
      soldier.weapon.parts.forEach((part, index) => {
        const group = rest[SMALL_SOLDIER_MATERIALS + index];
        assert.ok(largestDifference(group.positions, part.positions) <= POSITION_TOLERANCE, `${part.name}: rest positions`);
        assert.ok(largestDifference(group.normals, part.normals) <= POSITION_TOLERANCE, `${part.name}: rest normals`);
      });

      const json = glbJson(bytes);
      assert.deepEqual(json.asset, { version: '2.0', generator: 'tools/convert-models.mjs', copyright: `${LEDGER_FIELDS.author}, ${LEDGER_FIELDS.licence}` });
      assert.deepEqual(readLedger(folder).assets, [{ id: 'test-soldier', file: SOLDIER_OUTPUT, sha256: sha256(bytes), ...LEDGER_FIELDS }]);

      convertOk(folder);
      assert.deepEqual(new Uint8Array(readFileSync(join(folder.assets, SOLDIER_OUTPUT))), bytes, 'two runs give the same bytes');
      assert.match(convertOk(folder, '--check').stdout, /convert-models: OK, 1 models match their recipes/);
    });
  }
});

test('convert-models: a baked frame moves every weapon vertex exactly as its joint moves', () => {
  for (const kind of Object.keys(SOLDIER_KINDS)) {
    withTempDir((dir) => {
      const folder = writeSoldierFolder(dir, { kind });
      convertOk(folder);
      const output = parseGlb(new Uint8Array(readFileSync(join(folder.assets, SOLDIER_OUTPUT))));
      const joint = output.nodes.findIndex((node) => node.name === `${JOINT_PREFIX}${SOLDIER_KINDS[kind].joint}`);
      const rest = flattenSkinned(withoutAnimations(output));
      const weaponGroups = rest.slice(SMALL_SOLDIER_MATERIALS);
      const firstWeaponVertex = rest.slice(0, SMALL_SOLDIER_MATERIALS).reduce((sum, group) => sum + group.positions.length / 3, 0);
      const restPositions = weaponGroups.flatMap((group) => [...group.positions]);
      const restWorld = nodeWorldMatrices(output);
      const restLocal = Array.from({ length: restPositions.length / 3 }, (_, v) => inJointFrame(restWorld, joint * 16, restPositions.slice(v * 3, v * 3 + 3)));
      let travel = 0;
      output.animations.forEach((animation, index) => {
        const baked = bakeClip(output, { animation: index, fps: CLIP_FPS });
        for (let frame = 0; frame < baked.frames; frame++) {
          const world = nodeWorldMatrices(output, { animation: index, time: frame / CLIP_FPS });
          restLocal.forEach((local, v) => {
            const at = (frame * baked.vertexCount + firstWeaponVertex + v) * 3;
            const position = baked.positions.subarray(at, at + 3);
            travel = Math.max(travel, largestDifference(position, restPositions.slice(v * 3, v * 3 + 3)));
            assert.ok(
              largestDifference(inJointFrame(world, joint * 16, position), local) <= POSITION_TOLERANCE,
              `${kind} ${animation.name} frame ${frame} weapon vertex ${v} stays where it is on its joint`,
            );
          });
        }
      });
      assert.ok(travel >= LEAST_WEAPON_TRAVEL, `${kind}: the weapon moves (largest travel ${travel})`);
    });
  }
});

test('convert-models: a soldier source that is missing names the page to download it from by hand', () => {
  withTempDir((dir) => {
    const folder = writeSoldierFolder(dir, { change: (recipe) => ((recipe.source as Json).glb = `${SOLDIER_FOLDER}/missing.glb`) });
    assertFails(
      folder,
      `source file ${join(folder.incoming, SOLDIER_FOLDER, 'missing.glb')} not found. Download it by hand from ${SOLDIER_PAGE} ` +
        `(the file host refuses command-line clients) and save it as missing.glb in ${join(folder.incoming, SOLDIER_FOLDER)}. This tool never downloads.`,
      SOLDIER_OUTPUT,
    );
  });
});

test('convert-models: a soldier source with the wrong hash is refused before it is parsed', () => {
  withTempDir((dir) => {
    // Bytes that parseGlb refuses: a tool that parsed before it checked the hash would fail on the GLB header instead.
    const garbage = 'garbage';
    const folder = writeSoldierFolder(dir, { change: (recipe) => ((recipe.source as Json).glbSha256 = 'b'.repeat(64)) });
    writeFileSync(join(folder.incoming, SOLDIER_GLB), garbage);
    assertFails(folder, `${join(folder.incoming, SOLDIER_GLB)}: SHA-256 is ${sha256(garbage)}, the recipe expects ${'b'.repeat(64)}`, SOLDIER_OUTPUT);
  });
});

test('convert-models: a soldier source that the conversion cannot take whole is an error', () => {
  withTempDir((dir) => {
    const fails = (builder: Builder, expected: string): void => {
      const folder = writeSoldierFolder(dir, { builder });
      assertFails(folder, `test-soldier: ${join(folder.incoming, SOLDIER_GLB)}: ${expected}`, SOLDIER_OUTPUT);
    };
    const nodes = (json: Json): Json[] => json.nodes as Json[];
    const primitives = (json: Json): Json[] => (json.meshes as { primitives: Json[] }[])[0].primitives;
    fails(
      editedSoldier((json) => (json.extensionsUsed = ['EXT_test'])),
      'the reader dropped data (extension EXT_test dropped); the conversion would lose it without saying so',
    );
    fails(
      editedSoldier((json) => (json.skins as Json[]).push({ ...(json.skins as Json[])[0] })),
      'needs exactly one skin, found 2',
    );
    fails(
      editedSoldier((json) => {
        (nodes(json)[0].children as number[]).push(nodes(json).push({ name: 'Copy', mesh: 0, skin: 0 }) - 1);
      }),
      'needs exactly one node with a mesh, found 2',
    );
    fails(
      editedSoldier((json) => delete nodes(json)[1].skin),
      'the mesh node "Soldier" does not use the skin',
    );
    fails(
      editedSoldier((_, builder) => builder.addImage(Uint8Array.from(PNG_SIGNATURE), 'image/png')),
      'has 1 image(s); a soldier conversion writes no textures',
    );
    fails(
      editedSoldier((json, builder) => {
        const attributes = primitives(json)[0].attributes as Record<string, number>;
        const count = (json.accessors as { count: number }[])[attributes.POSITION].count;
        attributes.COLOR_0 = builder.addAccessor({ type: 'VEC4', componentType: FLOAT, values: new Array<number>(count * 4).fill(1) });
      }),
      'mesh 0 "Soldier" primitive 0 has vertex colours, which a soldier conversion does not keep',
    );
    fails(
      editedSoldier((json) => delete (primitives(json)[1].attributes as Json).NORMAL),
      'mesh 0 "Soldier" primitive 1 has no normals',
    );
    // A mesh that no node uses still goes into the output, so it needs joints and weights too.
    fails(
      editedSoldier((json, builder) => {
        const { POSITION, NORMAL } = primitives(json)[0].attributes as Record<string, number>;
        const indices = builder.addAccessor({ type: 'SCALAR', componentType: UNSIGNED_SHORT, values: [0, 1, 2] });
        builder.add('meshes', { name: 'Loose', primitives: [{ attributes: { POSITION, NORMAL }, indices }] });
      }),
      'mesh 1 "Loose" primitive 0 has no joints, weights',
    );
  });
});

test('convert-models: a weapon joint outside the skin\'s joint list, and an error of the rig, stop the conversion', () => {
  withTempDir((dir) => {
    const skinJoints = ['Hips', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head', 'LeftArm', 'LeftForeArm', 'LeftHand', 'RightArm', 'RightForeArm'];
    const outside = writeSoldierFolder(dir, { builder: smallSoldierBuilder({ skinJoints }) });
    const rightHand = parseGlb(smallSoldierBuilder().toGlb()).nodes.findIndex((node) => node.name === `${JOINT_PREFIX}RightHand`);
    assertFails(outside, `test-soldier: the weapon joint "mixamorig:RightHand" (node ${rightHand}) is not in the skin's joint list`, SOLDIER_OUTPUT);
    const noHips = editedSoldier((json) => {
      const hips = (json.nodes as Json[]).find((node) => node.name === `${JOINT_PREFIX}Hips`) as Json;
      hips.name = `${JOINT_PREFIX}Pelvis`;
    });
    assertFails(writeSoldierFolder(dir, { builder: noHips }), 'test-soldier: soldier rig: the skeleton must have the one root joint "mixamorig:Hips"', SOLDIER_OUTPUT);
  });
});

test('convert-models: a bad soldier recipe, and a recipe that mixes both forms, give one line per problem', () => {
  withTempDir((dir) => {
    const firstLines = (change: (recipe: Json) => void): string[] => convert(writeSoldierFolder(dir, { change })).stderr.trim().split('\n');
    const recipes = join(dir, 'conversions.json');
    assert.deepEqual(
      firstLines((recipe) => {
        recipe.soldier = 'tank';
        (recipe.source as Json).page = 'poly.pizza/m/1';
        (recipe.source as Json).glb = 'soldier.glb';
      }),
      [
        `convert-models failed: ${recipes}: conversions[0].source.glb: must be <download folder>/<file>.glb, got "soldier.glb"`,
        `${recipes}: conversions[0].source.page: must be an http(s) URL, got "poly.pizza/m/1"`,
        `${recipes}: conversions[0].soldier: must be one of rifle, rocket, got "tank"`,
      ],
    );
    assert.deepEqual(
      firstLines((recipe) => ((recipe.source as Json).glb = '../soldier.glb')),
      [`convert-models failed: ${recipes}: conversions[0].source.glb: must be a relative path without "..", "\\", a leading "/" or a control character, got "../soldier.glb"`],
    );
    assert.deepEqual(
      firstLines((recipe) => (recipe.parts = [])),
      [`convert-models failed: ${recipes}: conversions[0]: mixes the OBJ form (parts) and the soldier form (soldier, source.glb, source.glbSha256, source.page); a recipe has one form`],
    );
    assert.deepEqual(
      firstLines((recipe) => ((recipe.source as Json).obj = OBJ_PATH)),
      [
        `convert-models failed: ${recipes}: conversions[0]: mixes the OBJ form (source.obj) and the soldier form (soldier, source.glb, source.glbSha256, source.page); a recipe has one form`,
      ],
    );
  });
});

// ---------------------------------------------------------------------------------------------
// Copy recipes (section 14.2), with a small textured GLB

type PngModule = { encodePng(image: { width: number; height: number; channels: number; data: Uint8Array }): Uint8Array; decodePng(bytes: Uint8Array): { width: number; height: number; channels: number; data: Uint8Array } };
const PNG_URL = new URL('../tools/lib/png.mjs', import.meta.url).href;
const { encodePng, decodePng } = (await import(PNG_URL)) as PngModule;

const COPY_FOLDER = 'sketchfab/copy-model';
const COPY_GLB = `${COPY_FOLDER}/model.glb`;
const COPY_PAGE = 'https://example.org/models/copy-model';
const COPY_OUTPUT = 'models/test-copy/model.glb';
/** An RGB image of 8 x 4 pixels: pixel (x, y) has red 10 x, green 20 y and blue 7. */
const BASE_PIXELS = { width: 8, height: 4, channels: 3, data: Uint8Array.from({ length: 8 * 4 * 3 }, (_, i) => [10 * (Math.floor(i / 3) % 8), 20 * Math.floor(i / 24), 7][i % 3]) };
/** A JPEG start: SOI, then a start-of-frame marker of 16 x 16 pixels. Enough for the reader and for the size. */
const JPEG_16 = Uint8Array.from([0xff, 0xd8, 0xff, 0xc0, 0x00, 0x11, 0x08, 0x00, 0x10, 0x00, 0x10, 0x03, ...new Array(12).fill(0)]);

type CopySource = { base?: Uint8Array; baseMime?: string; uvOnPlain?: boolean };

/**
 * Root node "Root" with child "Hull" (mesh "Hull": a textured triangle with material "Painted") and child "Extra"
 * (mesh "Extra": a triangle with material "Plain", which has no texture but texture coordinates). "Painted" has a
 * base colour texture (image 0), a normal texture (image 1) and a metallic-roughness texture (image 2).
 */
function copySourceBuilder(options: CopySource = {}): GltfBuilder {
  const builder = new GltfBuilder();
  builder.addImage(options.base ?? encodePng(BASE_PIXELS), options.baseMime ?? 'image/png', 'base');
  builder.addImage(encodePng({ width: 2, height: 2, channels: 3, data: new Uint8Array(12).fill(128) }), 'image/png', 'normal');
  builder.addImage(encodePng({ width: 2, height: 2, channels: 3, data: new Uint8Array(12).fill(64) }), 'image/png', 'roughness');
  builder.json.textures = [{ source: 0 }, { source: 1 }, { source: 2 }];
  builder.add('materials', {
    name: 'Painted',
    pbrMetallicRoughness: { baseColorTexture: { index: 0 }, metallicRoughnessTexture: { index: 2 } },
    normalTexture: { index: 1 },
  });
  builder.add('materials', { name: 'Plain', pbrMetallicRoughness: { baseColorFactor: [0.5, 0.25, 0.125, 1] }, emissiveFactor: [0.25, 0, 0] });
  const triangle = (material: number, z: number, uvs: boolean): Record<string, unknown> => {
    const attributes: Record<string, number> = {
      POSITION: builder.addAccessor({ type: 'VEC3', componentType: FLOAT, values: [0, 0, z, 1, 0, z, 0, 1, z] }),
      NORMAL: builder.addAccessor({ type: 'VEC3', componentType: FLOAT, values: [0, 0, 1, 0, 0, 1, 0, 0, 1] }),
    };
    if (uvs) attributes.TEXCOORD_0 = builder.addAccessor({ type: 'VEC2', componentType: FLOAT, values: [0, 0, 1, 0, 0, 1] });
    return { attributes, indices: builder.addAccessor({ type: 'SCALAR', componentType: UNSIGNED_SHORT, values: [0, 1, 2] }), material };
  };
  builder.add('meshes', { name: 'Hull', primitives: [triangle(0, 0, true)] });
  builder.add('meshes', { name: 'Extra', primitives: [triangle(1, 1, options.uvOnPlain ?? true)] });
  builder.add('nodes', { name: 'Root', children: [1, 2], rotation: [0, 0.6, 0, 0.8] });
  builder.add('nodes', { name: 'Hull', mesh: 0, translation: [1, 2, 3] });
  builder.add('nodes', { name: 'Extra', mesh: 1 });
  builder.json.scenes = [{ nodes: [0] }];
  builder.json.scene = 0;
  return builder;
}

function writeCopyFolder(dir: string, options: CopySource & { change?: (recipe: Json) => void } = {}): Folder {
  const glb = copySourceBuilder(options).toGlb();
  const folder = { dir, incoming: join(dir, 'incoming'), assets: join(dir, 'assets'), recipes: join(dir, 'conversions.json') };
  mkdirSync(join(folder.incoming, COPY_FOLDER), { recursive: true });
  mkdirSync(folder.assets, { recursive: true });
  writeFileSync(join(folder.incoming, COPY_GLB), glb);
  const recipe: Json = {
    id: 'test-copy',
    source: { glb: COPY_GLB, glbSha256: sha256(glb), page: COPY_PAGE },
    output: COPY_OUTPUT,
    maxTextureSize: 2,
    ledger: { ...LEDGER_FIELDS },
  };
  options.change?.(recipe);
  writeFileSync(folder.recipes, JSON.stringify({ conversions: [recipe] }));
  return folder;
}

/** Half the width and height: each pixel the rounded mean of 2 x 2 pixels, per channel. */
function halveReference(image: { width: number; height: number; channels: number; data: Uint8Array }): { width: number; height: number; channels: number; data: Uint8Array } {
  const width = image.width / 2;
  const height = image.height / 2;
  const data = new Uint8Array(width * height * image.channels);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      for (let c = 0; c < image.channels; c++) {
        let sum = 2;
        for (const [dx, dy] of [[0, 0], [1, 0], [0, 1], [1, 1]]) sum += image.data[((2 * y + dy) * image.width + 2 * x + dx) * image.channels + c];
        data[(y * width + x) * image.channels + c] = Math.floor(sum / 4);
      }
    }
  }
  return { width, height, channels: image.channels, data };
}

function readCopy(folder: Folder): GltfAsset {
  return parseGlb(new Uint8Array(readFileSync(join(folder.assets, COPY_OUTPUT))));
}

test('convert-models: a copy recipe keeps nodes, meshes and material factors, and only the base colour texture, halved to the limit', () => {
  withTempDir((dir) => {
    const folder = writeCopyFolder(dir);
    const result = convertOk(folder);
    assert.match(
      result.stdout,
      /models\/test-copy\/model\.glb: 2 triangles; 2 materials; 0 skins; 0 animations; dropped meshes: none; base colour textures: 8x4 halved to 2x1; dropped 2 images, 1 normal and emissive textures, the texture coordinates of 1 untextured primitives; reader warnings of the source: metallic-roughness textures dropped; \d+ bytes; sha256 [0-9a-f]{64}/,
    );
    const source = parseGlb(copySourceBuilder().toGlb());
    const copy = readCopy(folder);
    assert.deepEqual(copy.warnings, [], 'the copy says everything that it holds');
    assert.deepEqual(copy.nodes, source.nodes);
    assert.deepEqual(copy.roots, source.roots);
    assert.deepEqual(copy.materials, [
      { ...source.materials[0], normalImage: -1 },
      source.materials[1],
    ]);
    assert.deepEqual(copy.meshes[0], source.meshes[0], 'the textured primitive keeps its texture coordinates');
    assert.deepEqual(copy.meshes[1], { ...source.meshes[1], primitives: [{ ...source.meshes[1].primitives[0], uvs: null }] });
    assert.equal(copy.images.length, 1);
    assert.equal(copy.images[0].name, 'base');
    const halved = decodePng(copy.images[0].bytes);
    assert.deepEqual([halved.width, halved.height, halved.channels], [2, 1, 3]);
    assert.deepEqual([...halved.data], [...halveReference(halveReference(BASE_PIXELS)).data], 'two halvings of the source pixels');
    // By hand: the first halving gives red 5, 25, 45, 65 and green 10, 50; the second red 15 and 55, green 30.
    assert.deepEqual([...halved.data], [15, 30, 7, 55, 30, 7]);
    assert.deepEqual(readLedger(folder).assets, [{ id: 'test-copy', file: COPY_OUTPUT, sha256: sha256(readFileSync(join(folder.assets, COPY_OUTPUT))), ...LEDGER_FIELDS }]);
    convertOk(folder, '--check');
  });
});

test('convert-models: a copy recipe with keepNormalMaps keeps the normal texture and its image', () => {
  withTempDir((dir) => {
    const folder = writeCopyFolder(dir, { change: (recipe) => {
      recipe.maxTextureSize = 8;
      recipe.keepNormalMaps = true;
    } });
    assert.match(convertOk(folder).stdout, /dropped 1 images, 0 normal and emissive textures/);
    const copy = readCopy(folder);
    assert.deepEqual(copy.warnings, []);
    assert.deepEqual(copy.images.map(({ name }) => name), ['base', 'normal']);
    assert.deepEqual([copy.materials[0].baseColorImage, copy.materials[0].normalImage], [0, 1]);
  });
  withTempDir((dir) => {
    const result = convert(writeCopyFolder(dir, { change: (recipe) => (recipe.keepNormalMaps = 'yes') }));
    assert.match(result.stderr, /keepNormalMaps: must be true, or be left out, got "yes"/);
  });
});

test('convert-models: a copy recipe copies an image that fits byte for byte, and gives the same bytes twice', () => {
  withTempDir((dir) => {
    const folder = writeCopyFolder(dir, { change: (recipe) => (recipe.maxTextureSize = 8) });
    assert.match(convertOk(folder).stdout, /base colour textures: 8x4 image\/png kept;/);
    const first = readFileSync(join(folder.assets, COPY_OUTPUT));
    assert.deepEqual(readCopy(folder).images[0].bytes, encodePng(BASE_PIXELS));
    convertOk(folder);
    assert.deepEqual(readFileSync(join(folder.assets, COPY_OUTPUT)), first);
  });
});

test('convert-models: a copy recipe drops the meshes that it names; a name that matches no mesh is an error', () => {
  withTempDir((dir) => {
    const folder = writeCopyFolder(dir, { change: (recipe) => (recipe.dropMeshes = ['Extra']) });
    assert.match(convertOk(folder).stdout, /: 1 triangles; 2 materials; 0 skins; 0 animations; dropped meshes: "Extra";/);
    const copy = readCopy(folder);
    assert.deepEqual(copy.meshes.map(({ name }) => name), ['Hull']);
    assert.deepEqual(copy.nodes.map(({ name, mesh }) => [name, mesh]), [['Root', -1], ['Hull', 0], ['Extra', -1]], 'the node keeps its place without a mesh');
  });
  withTempDir((dir) => {
    assertFails(writeCopyFolder(dir, { change: (recipe) => (recipe.dropMeshes = ['Turret']) }), 'dropMeshes: "Turret" matches 0 meshes, it must match exactly one', COPY_OUTPUT);
  });
});

test('convert-models: a copy recipe refuses a texture above the limit that it cannot halve', () => {
  withTempDir((dir) => {
    assertFails(writeCopyFolder(dir, { base: JPEG_16, baseMime: 'image/jpeg' }), 'image 0: 16 x 16 image/jpeg is above maxTextureSize 2, and only a PNG can be halved', COPY_OUTPUT);
  });
  withTempDir((dir) => {
    const odd = encodePng({ width: 6, height: 6, channels: 3, data: new Uint8Array(108) });
    assertFails(writeCopyFolder(dir, { base: odd }), 'image 0: 3 x 3 has an odd side and cannot be halved', COPY_OUTPUT);
  });
});

test('convert-models: a copy source that is missing names its page; one with the wrong hash is refused', () => {
  withTempDir((dir) => {
    const folder = writeCopyFolder(dir, { change: (recipe) => ((recipe.source as Json).glb = `${COPY_FOLDER}/missing.glb`) });
    assertFails(folder, `source file ${join(folder.incoming, COPY_FOLDER, 'missing.glb')} not found. Download it by hand from ${COPY_PAGE} and save it as missing.glb`, COPY_OUTPUT);
  });
  withTempDir((dir) => {
    assertFails(writeCopyFolder(dir, { change: (recipe) => ((recipe.source as Json).glbSha256 = 'b'.repeat(64)) }), `the recipe expects ${'b'.repeat(64)}`, COPY_OUTPUT);
  });
});

test('convert-models: a bad copy recipe gives one line per problem', () => {
  withTempDir((dir) => {
    const lines = (change: (recipe: Json) => void): string[] => convert(writeCopyFolder(dir, { change })).stderr.trim().split('\n');
    const recipes = join(dir, 'conversions.json');
    assert.deepEqual(
      lines((recipe) => {
        recipe.maxTextureSize = 0;
        recipe.dropMeshes = ['Hull', 'Hull', ''];
      }),
      [
        `convert-models failed: ${recipes}: conversions[0].maxTextureSize: must be an integer from 1 to 4096, got 0`,
        `${recipes}: conversions[0].dropMeshes[1]: "Hull" appears twice`,
        `${recipes}: conversions[0].dropMeshes[2]: must be a non-empty string, got ""`,
      ],
    );
    assert.deepEqual(lines((recipe) => (recipe.soldier = 'rifle')), [
      `convert-models failed: ${recipes}: conversions[0]: mixes the soldier form (soldier) and the copy form (maxTextureSize); a recipe has one form`,
    ]);
    assert.deepEqual(lines((recipe) => (recipe.parts = [])), [
      `convert-models failed: ${recipes}: conversions[0]: mixes the OBJ form (parts) and the copy form (maxTextureSize, source.glb, source.glbSha256, source.page); a recipe has one form`,
    ]);
  });
});

type WeaponPartsModule = { weaponParts(kind: string, origin: number[], turns: [string, number][]): WeaponPart[] };
const { weaponParts } = (await import(RIG_URL)) as WeaponPartsModule;

/** The small skinned soldier as a copy source; `weapon` goes into the recipe. */
function writeArmedCopyFolder(dir: string, weapon: unknown): Folder {
  const glb = smallSoldierBuilder().toGlb();
  const folder = { dir, incoming: join(dir, 'incoming'), assets: join(dir, 'assets'), recipes: join(dir, 'conversions.json') };
  mkdirSync(join(folder.incoming, COPY_FOLDER), { recursive: true });
  mkdirSync(folder.assets, { recursive: true });
  writeFileSync(join(folder.incoming, COPY_GLB), glb);
  const recipe = { id: 'test-copy', source: { glb: COPY_GLB, glbSha256: sha256(glb), page: COPY_PAGE }, output: COPY_OUTPUT, maxTextureSize: 2, weapon, ledger: { ...LEDGER_FIELDS } };
  writeFileSync(folder.recipes, JSON.stringify({ conversions: [recipe] }));
  return folder;
}

test('convert-models: a copy recipe with a weapon adds its boxes as primitives rigid to the joint, at the place the recipe gives', () => {
  const origin = [-0.7, 1.4, 0.05];
  const turns: [string, number][] = [['x', 20], ['y', 10]];
  withTempDir((dir) => {
    const folder = writeArmedCopyFolder(dir, { kind: 'rifle', joint: `${JOINT_PREFIX}RightHand`, origin, turns });
    assert.match(convertOk(folder).stdout, new RegExp(`weapon: rifle, 72 triangles on joint "${JOINT_PREFIX}RightHand" in mesh "Soldier";`));
    const source = parseGlb(smallSoldierBuilder().toGlb());
    const copy = readCopy(folder);
    assert.deepEqual(copy.warnings, []);
    assert.deepEqual(copy.materials.map(({ name }) => name), [...source.materials.map(({ name }) => name), 'Weapon_Gun', 'Weapon_Wood']);
    assert.deepEqual(copy.animations, source.animations, 'the file keeps its own clips');
    const [mesh] = copy.meshes;
    const weapon = mesh.primitives.slice(source.meshes[0].primitives.length);
    const expected = weaponParts('rifle', origin, turns);
    assert.deepEqual(weapon.map(({ material }) => copy.materials[material].name), expected.map(({ name }) => name));
    // At rest, world(joint) x inverseBind(joint) takes each weapon vertex back to the place that weaponParts gives.
    const skin = copy.skins[0];
    const jointNumber = skin.joints.findIndex((node) => copy.nodes[node].name === `${JOINT_PREFIX}RightHand`);
    const world = nodeWorldMatrices(copy);
    const jointNode = skin.joints[jointNumber];
    let largest = 0;
    weapon.forEach((primitive, index) => {
      assert.ok(primitive.joints?.every((joint, i) => (i % 4 === 0 ? joint === jointNumber : joint === 0)), 'every vertex on the one joint');
      assert.ok(primitive.weights?.every((weight, i) => weight === (i % 4 === 0 ? 1 : 0)), 'with weight 1');
      for (let v = 0; v < primitive.positions.length / 3; v++) {
        const p = [0, 1, 2].map((axis) => primitive.positions[v * 3 + axis]);
        const bind = [0, 1, 2].map((row) => [0, 1, 2].reduce((sum, k) => sum + skin.inverseBindMatrices[jointNumber * 16 + k * 4 + row] * p[k], skin.inverseBindMatrices[jointNumber * 16 + 12 + row]));
        const model = [0, 1, 2].map((row) => [0, 1, 2].reduce((sum, k) => sum + world[jointNode * 16 + k * 4 + row] * bind[k], world[jointNode * 16 + 12 + row]));
        for (let axis = 0; axis < 3; axis++) largest = Math.max(largest, Math.abs(model[axis] - expected[index].positions[v * 3 + axis]));
      }
    });
    assert.ok(largest < POSITION_TOLERANCE, `weapon vertices off by ${largest}`);
  });
});

test('convert-models: a weapon on a joint that is not there, and a bad weapon in a recipe, are errors', () => {
  withTempDir((dir) => {
    assertFails(writeArmedCopyFolder(dir, { kind: 'rocket', joint: 'Nowhere', origin: [0, 1, 0], turns: [] }), 'weapon.joint "Nowhere" matches 0 nodes, it must match exactly one', COPY_OUTPUT);
  });
  withTempDir((dir) => {
    const result = convert(writeArmedCopyFolder(dir, { kind: 'sword', joint: `${JOINT_PREFIX}RightHand`, origin: [0, 1], turns: [['w', 5]] }));
    const recipes = join(dir, 'conversions.json');
    assert.deepEqual(result.stderr.trim().split('\n'), [
      `convert-models failed: ${recipes}: conversions[0].weapon.kind: must be one of rifle, rocket, got "sword"`,
      `${recipes}: conversions[0].weapon.origin: must be three finite numbers, got [0,1]`,
      `${recipes}: conversions[0].weapon.turns[0]: must be [axis, degrees] with axis x, y or z, got ["w",5]`,
    ]);
  });
});

test('convert-models --only converts only the recipes it names; an unknown id is an error', () => {
  withTempDir((dir) => {
    const folder = writeCopyFolder(dir, {
      change: (recipe) => {
        // A second recipe whose source is missing: --only leaves it alone.
        writeFileSync(join(dir, 'second.json'), JSON.stringify({ ...recipe, id: 'test-missing', output: 'models/test-missing/model.glb', source: { ...(recipe.source as Json), glb: `${COPY_FOLDER}/missing.glb` } }));
      },
    });
    const recipes = JSON.parse(readFileSync(folder.recipes, 'utf8')) as { conversions: Json[] };
    recipes.conversions.push(JSON.parse(readFileSync(join(dir, 'second.json'), 'utf8')) as Json);
    writeFileSync(folder.recipes, JSON.stringify(recipes));
    assert.equal(convert(folder).status, 1, 'without --only the missing source stops the run');
    convertOk(folder, '--only', 'test-copy');
    assert.deepEqual(readLedger(folder).assets.map(({ id }) => id), ['test-copy']);
    convertOk(folder, '--check', '--only', 'test-copy');
    const unknown = convert(folder, '--only', 'test-copy,nothing');
    assert.equal(unknown.status, 1);
    assert.match(unknown.stderr, /--only: no recipe with the id "nothing"/);
  });
});

// ---------------------------------------------------------------------------------------------
// The project's own files

const PROJECT_INCOMING = join(ROOT, 'assets', 'incoming');
type ProjectSource = { obj?: string; glb?: string };
const projectRecipes = (JSON.parse(readFileSync(join(ROOT, 'assets', 'conversions.json'), 'utf8')) as { conversions: { id: string; source: ProjectSource }[] }).conversions;

/** The files a recipe reads: a GLB, or an OBJ and its MTL (in both packs the MTL lies next to the OBJ with the same base name). */
function sourceFiles(source: ProjectSource): string[] {
  if (source.glb !== undefined) return [source.glb];
  if (source.obj !== undefined) return [source.obj, source.obj.replace(/\.obj$/, '.mtl')];
  throw new Error(`a recipe of assets/conversions.json has neither source.glb nor source.obj: ${JSON.stringify(source)}`);
}

const projectSources = [...new Set(projectRecipes.flatMap(({ source }) => sourceFiles(source)))];
const missingSources = projectSources.filter((source) => !existsSync(join(PROJECT_INCOMING, source)));

const copyRecipeIds = (JSON.parse(readFileSync(join(ROOT, 'assets', 'conversions.json'), 'utf8')) as { conversions: Json[] }).conversions
  .filter((recipe) => 'maxTextureSize' in recipe)
  .map((recipe) => recipe.id as string);
const missingCopySources = projectRecipes.filter(({ id }) => copyRecipeIds.includes(id)).flatMap(({ source }) => sourceFiles(source)).filter((source) => !existsSync(join(PROJECT_INCOMING, source)));

test(
  'convert-models --check --only passes on the project files of the copy recipes',
  { skip: missingCopySources.length > 0 ? `the downloaded sources are not in assets/incoming (missing: ${missingCopySources.join(', ')})` : false },
  () => {
    assert.equal(copyRecipeIds.length, 8, `the seven Sketchfab models (the factory went with the free-source buildings), the soldier twice: ${copyRecipeIds.join(', ')}`);
    const result = spawnSync(process.execPath, [CONVERT_MODELS, '--check', '--only', copyRecipeIds.join(',')], { encoding: 'utf8' });
    assert.equal(result.status, 0, result.stdout + result.stderr);
    assert.match(result.stdout, /convert-models: OK, 8 models match their recipes/);
  },
);

test(
  'convert-models --check passes on the project files, the soldiers included',
  { skip: missingSources.length > 0 ? `the downloaded sources are not in assets/incoming (missing: ${missingSources.join(', ')})` : false },
  () => {
    const ids = projectRecipes.map(({ id }) => id);
    assert.ok(ids.includes('soldier-rifle-jtoastie') && ids.includes('soldier-rocket-jtoastie'), `the recipes hold both soldiers: ${ids.join(', ')}`);
    const result = spawnSync(process.execPath, [CONVERT_MODELS, '--check'], { encoding: 'utf8' });
    assert.equal(result.status, 0, result.stdout + result.stderr);
    assert.match(result.stdout, new RegExp(`convert-models: OK, ${projectRecipes.length} models match their recipes`));
  },
);
