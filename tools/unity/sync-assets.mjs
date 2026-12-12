// Copies the models and the map of the browser build into the Unity project (docs/unity/unity-layer.md, section 2).
//
// Models: the 8 models that a match draws. The browser build is the source of truth: the table UNIT_MODEL_IDS of
// src/render/match/unit-models.ts names the model id of each unit type, and public/assets/models.json gives the file
// of each id. For each of these models the tool copies every file of the model's folder from public/assets/models/
// to unity/Assets/Rts/Models/<folder>/. It writes nothing else under unity/Assets/Rts/Models/: a model that only the
// Unity project has, and the two lists models.json and units.json, are left as they are. It never deletes a file.
// Maps: the four files of each map of MAP_NAMES (map.json, entities.json, height.png, blend.png) go from
// maps/<name>/ to unity/Assets/StreamingAssets/Maps/<name>/, where the game reads them as bytes
// (docs/unity/unity-layer.md, section 7.5). The tool never writes or checks the .meta files that Unity makes there.
// The old map folder unity/Assets/Rts/Maps/ must be gone: while it exists, the tool reports it and exits with 1.
//
// Usage: node tools/unity/sync-assets.mjs [--check]
//   --check  copies nothing; exits with code 1 when a copy is missing or differs from its source.

import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, relative, sep } from 'node:path';
import { parseArgs } from 'node:util';

const REPO = join(import.meta.dirname, '..', '..');
const UNIT_MODELS_SOURCE = join(REPO, 'src', 'render', 'match', 'unit-models.ts');
const BROWSER_MANIFEST = join(REPO, 'public', 'assets', 'models.json');
/** The browser manifest gives files relative to public/assets/; every model file is below models/. */
const BROWSER_ASSETS = join(REPO, 'public', 'assets');
const MODELS_PREFIX = 'models/';
const UNITY_MODELS = join(REPO, 'unity', 'Assets', 'Rts', 'Models');
const MAP_NAMES = ['spike-crossing', 'paris'];
/** The files of a map folder; the browser build fetches the same four (src/render/match/map-loader.ts). */
const MAP_FILES = ['map.json', 'entities.json', 'height.png', 'blend.png'];
/** The optional fifth file of a city map. */
const CITY_FILE = 'layout.json';
const BROWSER_MAPS = join(REPO, 'maps');
const UNITY_MAPS = join(REPO, 'unity', 'Assets', 'StreamingAssets', 'Maps');
/** The map folder of an earlier layout; nothing reads it any more. */
const OLD_UNITY_MAPS = join(REPO, 'unity', 'Assets', 'Rts', 'Maps');
/** One name of a path: plain characters, not "." or "..", so that a path cannot leave its folder. */
const SEGMENT_PATTERN = /^[A-Za-z0-9_-][A-Za-z0-9._-]*$/;
const EXPECTED_MODEL_COUNT = 8;

function parseOptions(argv) {
  const { values } = parseArgs({ args: argv, strict: true, options: { check: { type: 'boolean', default: false } } });
  return { check: values.check };
}

function shown(path) {
  return relative(REPO, path).split(sep).join('/');
}

function readJson(path) {
  try {
    return JSON.parse(readFileSync(path, 'utf8'));
  } catch (error) {
    throw new Error(`${shown(path)}: ${error instanceof Error ? error.message : String(error)}`);
  }
}

/** The model ids of the table UNIT_MODEL_IDS (lines of the form `type_id: 'model-id',`), in table order, without repeats. */
function matchModelIds() {
  const text = readFileSync(UNIT_MODELS_SOURCE, 'utf8');
  const table = /export const UNIT_MODEL_IDS[^=]*=\s*\{([^}]*)\}/.exec(text);
  if (table === null) throw new Error(`${shown(UNIT_MODELS_SOURCE)}: the table UNIT_MODEL_IDS was not found`);
  const ids = [];
  for (const line of table[1].split('\n')) {
    const trimmed = line.trim();
    if (trimmed === '' || trimmed.startsWith('//')) continue;
    const pair = /^([a-z0-9_]+):\s*'([a-z0-9-]+)',?$/.exec(trimmed);
    if (pair === null) throw new Error(`${shown(UNIT_MODELS_SOURCE)}: cannot read the line ${JSON.stringify(trimmed)} of UNIT_MODEL_IDS`);
    if (!ids.includes(pair[2])) ids.push(pair[2]);
  }
  if (ids.length !== EXPECTED_MODEL_COUNT) {
    throw new Error(`${shown(UNIT_MODELS_SOURCE)}: UNIT_MODEL_IDS names ${ids.length} model(s), not ${EXPECTED_MODEL_COUNT}; check this tool and the Unity lists`);
  }
  return ids;
}

/** The file of each match model, relative to public/assets/models/, from the browser manifest. */
function matchModelFiles() {
  const models = readJson(BROWSER_MANIFEST).models;
  if (!Array.isArray(models)) throw new Error(`${shown(BROWSER_MANIFEST)}: "models" must be an array`);
  const files = [];
  for (const id of matchModelIds()) {
    const entry = models.find((model) => model !== null && typeof model === 'object' && model.id === id);
    if (entry === undefined) throw new Error(`${shown(BROWSER_MANIFEST)}: the match model "${id}" is not in the list`);
    const file = entry.file;
    if (typeof file !== 'string' || !file.startsWith(MODELS_PREFIX)) {
      throw new Error(`${shown(BROWSER_MANIFEST)}: model "${id}" has the file ${JSON.stringify(file)}; it must start with "${MODELS_PREFIX}"`);
    }
    const inner = file.slice(MODELS_PREFIX.length);
    const segments = inner.split('/');
    // A model lives in its own folder, so that the tool can copy the folder with its textures.
    if (segments.length !== 2 || !segments.every((segment) => SEGMENT_PATTERN.test(segment))) {
      throw new Error(`${shown(BROWSER_MANIFEST)}: model "${id}" has the file ${JSON.stringify(file)}; it must be models/<folder>/<file>`);
    }
    files.push(inner);
  }
  return files;
}

/** Every file below a folder, as paths relative to that folder, sorted. */
function filesBelow(folder) {
  const found = [];
  for (const name of readdirSync(folder).sort()) {
    const path = join(folder, name);
    if (statSync(path).isDirectory()) {
      for (const inner of filesBelow(path)) found.push(join(name, inner));
    } else {
      found.push(name);
    }
  }
  return found;
}

/** The pairs [source, target] to copy: the folders of the match models, then the map files. */
function plannedCopies() {
  const pairs = [];
  for (const file of matchModelFiles()) {
    const folder = file.split('/')[0];
    const sourceFolder = join(BROWSER_ASSETS, 'models', folder);
    if (!existsSync(join(sourceFolder, file.split('/')[1]))) throw new Error(`missing source ${shown(join(sourceFolder, file.split('/')[1]))}`);
    for (const inner of filesBelow(sourceFolder)) {
      pairs.push([join(sourceFolder, inner), join(UNITY_MODELS, folder, inner)]);
    }
  }
  for (const map of MAP_NAMES) {
    for (const file of MAP_FILES) pairs.push([join(BROWSER_MAPS, map, file), join(UNITY_MAPS, map, file)]);
    // The city plan of a city map (tools/make-paris.mjs); the Unity look reads it (CityLayout), the simulation never.
    if (existsSync(join(BROWSER_MAPS, map, CITY_FILE))) pairs.push([join(BROWSER_MAPS, map, CITY_FILE), join(UNITY_MAPS, map, CITY_FILE)]);
  }
  return pairs;
}

function sameBytes(a, b) {
  return existsSync(b) && readFileSync(a).equals(readFileSync(b));
}

function main() {
  const { check } = parseOptions(process.argv.slice(2));
  const pairs = plannedCopies();
  const log = [];
  const problems = [];
  if (existsSync(OLD_UNITY_MAPS)) {
    problems.push(
      `the old map folder ${shown(OLD_UNITY_MAPS)}/ is still there: delete it and ${shown(OLD_UNITY_MAPS)}.meta; the maps now live in ${shown(UNITY_MAPS)}/`,
    );
  }
  let copied = 0;
  for (const [source, target] of pairs) {
    if (!existsSync(source)) {
      problems.push(`missing source ${shown(source)}`);
      continue;
    }
    if (sameBytes(source, target)) continue;
    if (check) {
      problems.push(`${existsSync(target) ? 'differs' : 'missing'}: ${shown(target)}`);
      continue;
    }
    mkdirSync(dirname(target), { recursive: true });
    copyFileSync(source, target);
    copied += 1;
    log.push(`copied ${shown(target)}`);
  }
  for (const line of log) console.log(line);
  for (const line of problems) console.error(line);
  if (problems.length > 0) {
    console.error(
      check ? `${problems.length} problem(s); run node tools/unity/sync-assets.mjs to copy a missing or changed file` : `${problems.length} problem(s)`,
    );
    process.exit(1);
  }
  console.log(check ? `${pairs.length} file(s) up to date` : `${copied} of ${pairs.length} file(s) copied, the rest were up to date`);
}

try {
  main();
} catch (error) {
  console.error(`sync-assets: ${error instanceof Error ? error.message : String(error)}`);
  process.exit(1);
}
