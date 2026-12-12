// tools/check-assets.mjs (docs/spike/asset-spec.md, sections 5 and 9): passes on the project's files and prints one
// clear line for each kind of problem. Every failing case edits a copy of public/assets in a temporary folder.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, unlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const ROOT = join(import.meta.dirname, '..');
const CHECK_ASSETS = join(ROOT, 'tools', 'check-assets.mjs');
const PROJECT_ASSETS = join(ROOT, 'public', 'assets');

type JsonRecord = Record<string, unknown>;
type ManifestJson = { models: JsonRecord[] };
type LedgerJson = { assets: JsonRecord[] };

type CheckResult = { status: number | null; stdout: string; problems: string[] };

function runCheck(assetsDir?: string): CheckResult {
  const result = spawnSync(process.execPath, [CHECK_ASSETS, ...(assetsDir === undefined ? [] : [assetsDir])], { encoding: 'utf8' });
  // The last line of stderr is the summary; the lines before it are the problems.
  const lines = result.stderr.split('\n').filter((line) => line !== '');
  const problems = lines.filter((line) => !line.startsWith('check-assets: '));
  return { status: result.status, stdout: result.stdout, problems };
}

/** Copies the project's assets to a temporary folder, applies `edit`, runs the check and removes the folder. */
function checkEditedCopy(edit: (dir: string) => void): CheckResult {
  const dir = mkdtempSync(join(tmpdir(), 'check-assets-'));
  try {
    cpSync(PROJECT_ASSETS, dir, { recursive: true });
    edit(dir);
    return runCheck(dir);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

function editManifest(dir: string, change: (manifest: ManifestJson) => void): void {
  const path = join(dir, 'models.json');
  const manifest = JSON.parse(readFileSync(path, 'utf8')) as ManifestJson;
  change(manifest);
  writeFileSync(path, JSON.stringify(manifest));
}

function editLedger(dir: string, change: (ledger: LedgerJson) => void): void {
  const path = join(dir, 'ledger.json');
  const ledger = JSON.parse(readFileSync(path, 'utf8')) as LedgerJson;
  change(ledger);
  writeFileSync(path, JSON.stringify(ledger));
}

function assertFails(result: CheckResult, expected: readonly string[]): void {
  assert.equal(result.status, 1, `expected exit code 1, got ${result.status}; stdout: ${result.stdout}`);
  assert.deepEqual(result.problems, expected);
}

const TANK_FILE = 'models/demo-tank/demo-tank.glb';
const SOLDIER_FILE = 'models/demo-soldier/demo-soldier.glb';

/** The project's own manifest and ledger: the checks below count against them, so adding a model breaks no test. */
const PROJECT_MODELS = (JSON.parse(readFileSync(join(PROJECT_ASSETS, 'models.json'), 'utf8')) as ManifestJson).models.length;
const PROJECT_LEDGER_ENTRIES = (JSON.parse(readFileSync(join(PROJECT_ASSETS, 'ledger.json'), 'utf8')) as LedgerJson).assets.length;

test('check-assets passes on the project files', () => {
  const result = runCheck();
  assert.equal(result.status, 0, result.problems.join('\n'));
  // Every ledger entry names one file, and every file has an entry.
  const summary = `check-assets: OK, ${PROJECT_MODELS} models, ${PROJECT_LEDGER_ENTRIES} ledger entries, ${PROJECT_LEDGER_ENTRIES} files in `;
  assert.ok(result.stdout.startsWith(summary), `expected "${summary}...", got "${result.stdout}"`);
  // The two demo models are the project's own; a manifest or ledger that lost them is a broken checkout.
  assert.ok(PROJECT_MODELS >= 2 && PROJECT_LEDGER_ENTRIES >= 2);
});

test('check-assets: a model file without a ledger entry', () => {
  const result = checkEditedCopy((dir) => writeFileSync(join(dir, 'models', 'demo-tank', 'extra.bin'), 'x'));
  assertFails(result, ['models/demo-tank/extra.bin: no ledger entry']);
});

test('check-assets: .DS_Store is skipped, symbolic links are refused', () => {
  const result = checkEditedCopy((dir) => {
    writeFileSync(join(dir, 'models', '.DS_Store'), 'x');
    symlinkSync(join(ROOT, 'package.json'), join(dir, 'models', 'demo-tank', 'link.glb'));
  });
  assertFails(result, ['models/demo-tank/link.glb: not a regular file or folder']);
});

test('check-assets: other hidden files and folders are problems, because the build ships them', () => {
  const result = checkEditedCopy((dir) => {
    writeFileSync(join(dir, 'models', 'demo-tank', '.tex.png'), 'x');
    mkdirSync(join(dir, 'models', 'demo-tank', '.x'));
    writeFileSync(join(dir, 'models', 'demo-tank', '.x', 'tex.png'), 'x');
  });
  assertFails(result, [
    'models/demo-tank/.tex.png: hidden file or folder; the build ships it, but a ledger entry cannot name it',
    'models/demo-tank/.x: hidden file or folder; the build ships it, but a ledger entry cannot name it',
  ]);
});

test('check-assets: file names must match in case, also on a case-insensitive file system', () => {
  const alias = 'models/demo-tank/Demo-Tank.glb';
  const result = checkEditedCopy((dir) => {
    editLedger(dir, (ledger) => ledger.assets.push({ ...ledger.assets[0], id: 'tank-alias', file: alias, licence: 'own' }));
    editManifest(dir, (manifest) => manifest.models.push({ ...manifest.models[0], id: 'tank-alias', file: alias }));
  });
  assertFails(result, [`ledger.json: "tank-alias": file ${alias} not found`, `models.json: "tank-alias": file ${alias} not found`]);
});

test('check-assets: a ledger entry whose file is missing', () => {
  const result = checkEditedCopy((dir) => unlinkSync(join(dir, SOLDIER_FILE)));
  assertFails(result, [
    `ledger.json: "demo-soldier": file ${SOLDIER_FILE} not found`,
    `models.json: "demo-soldier": file ${SOLDIER_FILE} not found`,
  ]);
});

test('check-assets: a wrong hash', () => {
  let ledgerHash = '';
  let fileHash = '';
  const result = checkEditedCopy((dir) => {
    const path = join(dir, TANK_FILE);
    const bytes = readFileSync(path);
    bytes[bytes.length - 1] ^= 0xff;
    writeFileSync(path, bytes);
    ledgerHash = String((JSON.parse(readFileSync(join(dir, 'ledger.json'), 'utf8')) as LedgerJson).assets[0].sha256);
    fileHash = createHash('sha256').update(bytes).digest('hex');
  });
  assertFails(result, [`ledger.json: "demo-tank": wrong sha256 for ${TANK_FILE}: ledger ${ledgerHash}, file ${fileHash}`]);
});

test('check-assets: a licence outside the list', () => {
  const result = checkEditedCopy((dir) => editLedger(dir, (ledger) => (ledger.assets[0].licence = 'MIT')));
  assertFails(result, ['ledger.json: assets[0].licence: must be one of own, CC0-1.0, CC-BY-4.0, CC-BY-3.0, CC-BY-SA-4.0, OFL-1.1, got "MIT"']);
});

test('check-assets: a missing ledger field, and the fields a third-party licence needs', () => {
  const missing = checkEditedCopy((dir) => editLedger(dir, (ledger) => delete ledger.assets[1].changes));
  assertFails(missing, ['ledger.json: assets[1].changes: missing']);

  const thirdParty = checkEditedCopy((dir) =>
    editLedger(dir, (ledger) => Object.assign(ledger.assets[0], { licence: 'CC-BY-4.0', author: '', source: 'a website', downloaded: '' })),
  );
  assertFails(thirdParty, [
    'ledger.json: assets[0].author: licence CC-BY-4.0 needs the author',
    'ledger.json: assets[0].source: licence CC-BY-4.0 needs the http(s) URL of the source, got "a website"',
    'ledger.json: assets[0].licenceUrl: licence CC-BY-4.0 needs the http(s) URL of the licence, got ""',
    'ledger.json: assets[0].downloaded: licence CC-BY-4.0 needs the download date',
  ]);

  const complete = checkEditedCopy((dir) =>
    editLedger(dir, (ledger) =>
      Object.assign(ledger.assets[0], {
        licence: 'CC0-1.0',
        author: 'Someone',
        source: 'https://example.org/tank',
        licenceUrl: 'https://creativecommons.org/publicdomain/zero/1.0/',
        downloaded: '2026-12-01',
      }),
    ),
  );
  assert.equal(complete.status, 0, complete.problems.join('\n'));
});

test('check-assets: a manifest model without a ledger entry', () => {
  const result = checkEditedCopy((dir) => editLedger(dir, (ledger) => ledger.assets.splice(1, 1)));
  assertFails(result, [`${SOLDIER_FILE}: no ledger entry`, 'models.json: "demo-soldier": no ledger entry with this id']);
});

test('check-assets: a manifest model that names a missing file', () => {
  const result = checkEditedCopy((dir) => editManifest(dir, (manifest) => (manifest.models[0].file = 'models/demo-tank/missing.glb')));
  assertFails(result, [
    'models.json: "demo-tank": file models/demo-tank/missing.glb not found',
    `models.json: "demo-tank": the ledger entry names ${TANK_FILE}, the manifest models/demo-tank/missing.glb`,
  ]);
});

test('check-assets: an id that appears twice', () => {
  const ledger = checkEditedCopy((dir) => editLedger(dir, (data) => (data.assets[1].id = 'demo-tank')));
  assertFails(ledger, ['ledger.json: assets[1].id: "demo-tank" appears twice (also at assets[0].id)']);

  const manifest = checkEditedCopy((dir) => editManifest(dir, (data) => data.models.push({ ...data.models[0] })));
  assertFails(manifest, [`models.json: models[${PROJECT_MODELS}].id: "demo-tank" appears twice (also at models[0].id)`]);
});

test('check-assets: unknown keys, wrong types and bad values in the manifest', () => {
  const result = checkEditedCopy((dir) =>
    editManifest(dir, (manifest) => {
      Object.assign(manifest.models[0], { colour: 'red', lengthTiles: '2.2', animations: { idle: 'idle' } });
      manifest.models[1].teamColor = { mode: 'tint' };
      manifest.models[1].file = '../ledger.json';
    }),
  );
  assertFails(result, [
    'models.json: models[0].colour: unknown key',
    'models.json: models[0].lengthTiles: must be a number above 0 and at most 64, got "2.2"',
    'models.json: models[0].animations: only infantry has animations, this model is a vehicle',
    'models.json: models[1].file: must be a relative path below models/ made of plain names, got "../ledger.json"',
    'models.json: models[1].teamColor.strength: missing (needed by mode "tint")',
  ]);
});

test('check-assets: heightTiles only for infantry, exactly one of lengthTiles and heightTiles, in range', () => {
  const models = (JSON.parse(readFileSync(join(PROJECT_ASSETS, 'models.json'), 'utf8')) as ManifestJson).models;
  // The first model of each kind that gives lengthTiles. The manifest has no building since 2026-12-11, so the
  // building is a copy of a vehicle without parts, pushed after the soldiers.
  const [vehicle, infantry] = ['vehicle', 'infantry'].map((kind) =>
    models.findIndex((model) => model.kind === kind && Object.hasOwn(model, 'lengthTiles')),
  );
  const plainVehicle = models.findIndex((model) => model.kind === 'vehicle' && !Object.hasOwn(model, 'parts'));
  const building = PROJECT_MODELS + 3;
  const result = checkEditedCopy((dir) =>
    editManifest(dir, (manifest) => {
      // Valid: an infantry model that gives its height instead of its length.
      const tall: JsonRecord = { ...manifest.models[infantry], id: 'tall-soldier', heightTiles: 1 };
      delete tall.lengthTiles;
      const shed: JsonRecord = { ...manifest.models[plainVehicle], id: 'shed', kind: 'building' };
      manifest.models.push(tall, { ...tall, id: 'giant-soldier', heightTiles: 65 }, { ...tall, id: 'flat-soldier', heightTiles: 0 }, shed);
      manifest.models[vehicle].heightTiles = 2;
      delete manifest.models[vehicle].lengthTiles;
      delete shed.lengthTiles;
      manifest.models[infantry].heightTiles = 1;
    }),
  );
  const problems: [number, string][] = [
    [vehicle, `models[${vehicle}].heightTiles: only infantry is scaled by its height, this model is a vehicle`],
    [building, `models[${building}].lengthTiles: missing (infantry may give heightTiles instead)`],
    [infantry, `models[${infantry}].heightTiles: not allowed together with lengthTiles: give exactly one of them`],
    [PROJECT_MODELS + 1, `models[${PROJECT_MODELS + 1}].heightTiles: must be a number above 0 and at most 64, got 65`],
    [PROJECT_MODELS + 2, `models[${PROJECT_MODELS + 2}].heightTiles: must be a number above 0 and at most 64, got 0`],
  ];
  assertFails(result, problems.sort((a, b) => a[0] - b[0]).map(([, problem]) => `models.json: ${problem}`));
});

test('check-assets: a file that is not JSON', () => {
  const result = checkEditedCopy((dir) => writeFileSync(join(dir, 'ledger.json'), '{ "assets": '));
  assert.equal(result.status, 1);
  assert.equal(result.problems.length, 1);
  assert.match(result.problems[0], /^ledger\.json: not valid JSON \(/);
});
