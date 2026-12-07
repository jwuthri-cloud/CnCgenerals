// Licence ledger check (docs/spike/asset-spec.md, section 5). Prints one line per problem and exits with code 1
// when there is any:
// - models.json or ledger.json is not valid (unknown or missing keys, wrong types, a licence outside the list,
//   missing third-party fields, an id or file listed twice);
// - a file under models/ has no ledger entry;
// - a ledger entry names a missing file or has the wrong hash;
// - a manifest model has no ledger entry for its file, or names a missing file.
// Usage: node tools/check-assets.mjs [assets-dir]   (default: public/assets)

import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { dirname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { AssetDataError, parseLedger, parseManifest } from '../src/render/assets/manifest.ts';

const projectRoot = join(dirname(fileURLToPath(import.meta.url)), '..');
const MODELS_FOLDER = 'models';

function readAssetsDir() {
  const { positionals } = parseArgs({ allowPositionals: true, strict: true, options: {} });
  if (positionals.length > 1) throw new Error('usage: node tools/check-assets.mjs [assets-dir]');
  return resolve(positionals[0] ?? join(projectRoot, 'public', 'assets'));
}

/** Parses and validates one JSON file; returns null after adding its problems. */
function readDataFile(assetsDir, name, parse, problems) {
  const path = join(assetsDir, name);
  if (!existsSync(path)) {
    problems.push(`${name}: file not found`);
    return null;
  }
  let json;
  try {
    json = JSON.parse(readFileSync(path, 'utf8'));
  } catch (error) {
    problems.push(`${name}: not valid JSON (${error.message})`);
    return null;
  }
  try {
    return parse(json);
  } catch (error) {
    if (!(error instanceof AssetDataError)) throw error;
    problems.push(...error.problems);
    return null;
  }
}

/** Files that the operating system writes into folders; they belong to no model and are never referenced. */
const OS_JUNK = new Set(['.DS_Store']);

/**
 * Every file below models/, as a path relative to the assets folder with "/" separators. OS junk (.DS_Store) is
 * skipped. Any other name that starts with "." is a problem: the build copies it and the server serves it, a model
 * could reference it, but no ledger entry can name it. Anything that is neither a file nor a folder is a problem: a
 * symbolic link could point outside the assets folder.
 */
function listModelFiles(assetsDir, problems) {
  const root = join(assetsDir, MODELS_FOLDER);
  if (!existsSync(root)) return [];
  const files = [];
  const walk = (dir) => {
    const entries = readdirSync(dir, { withFileTypes: true }).sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
    for (const entry of entries) {
      if (entry.isFile() && OS_JUNK.has(entry.name)) continue;
      const path = join(dir, entry.name);
      const name = relative(assetsDir, path).split(sep).join('/');
      if (entry.name.startsWith('.')) problems.push(`${name}: hidden file or folder; the build ships it, but a ledger entry cannot name it`);
      else if (entry.isDirectory()) walk(path);
      else if (entry.isFile()) files.push(name);
      else problems.push(`${name}: not a regular file or folder`);
    }
  };
  walk(root);
  return files.sort();
}

function sha256(path) {
  return createHash('sha256').update(readFileSync(path)).digest('hex');
}

/**
 * Ledger entries and manifest models must name a listed file exactly. Looking the name up on disk is not enough:
 * on a case-insensitive file system "M.glb" opens "m.glb", which a case-sensitive server would not.
 */
function checkLedgerFiles(assetsDir, ledger, files, problems) {
  const listed = new Set(ledger.assets.map((entry) => entry.file));
  for (const file of files) {
    if (!listed.has(file)) problems.push(`${file}: no ledger entry`);
  }
  const existing = new Set(files);
  for (const entry of ledger.assets) {
    const path = join(assetsDir, entry.file);
    if (!existing.has(entry.file)) {
      problems.push(`ledger.json: "${entry.id}": file ${entry.file} not found`);
      continue;
    }
    const actual = sha256(path);
    if (actual !== entry.sha256) problems.push(`ledger.json: "${entry.id}": wrong sha256 for ${entry.file}: ledger ${entry.sha256}, file ${actual}`);
  }
}

function checkManifestModels(manifest, ledger, files, problems) {
  const existing = new Set(files);
  for (const model of manifest.models) {
    if (!existing.has(model.file)) problems.push(`models.json: "${model.id}": file ${model.file} not found`);
    if (ledger === null) continue;
    const entry = ledger.assets.find((asset) => asset.id === model.id);
    if (entry === undefined) problems.push(`models.json: "${model.id}": no ledger entry with this id`);
    else if (entry.file !== model.file) problems.push(`models.json: "${model.id}": the ledger entry names ${entry.file}, the manifest ${model.file}`);
  }
}

function main() {
  const assetsDir = readAssetsDir();
  const problems = [];
  const manifest = readDataFile(assetsDir, 'models.json', parseManifest, problems);
  const ledger = readDataFile(assetsDir, 'ledger.json', parseLedger, problems);
  const files = listModelFiles(assetsDir, problems);
  if (ledger !== null) checkLedgerFiles(assetsDir, ledger, files, problems);
  if (manifest !== null) checkManifestModels(manifest, ledger, files, problems);

  if (problems.length > 0) {
    for (const problem of problems) console.error(problem);
    console.error(`check-assets: ${problems.length} problem(s) in ${assetsDir}`);
    process.exit(1);
  }
  console.log(`check-assets: OK, ${manifest.models.length} models, ${ledger.assets.length} ledger entries, ${files.length} files in ${assetsDir}`);
}

try {
  main();
} catch (error) {
  console.error(`check-assets failed: ${error instanceof Error ? error.message : String(error)}`);
  process.exit(1);
}
