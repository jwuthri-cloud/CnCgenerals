// Model manifest (public/assets/models.json) and licence ledger (public/assets/ledger.json): types and strict
// validation. Contract: docs/spike/asset-spec.md, section 5, and section 12.4 for heightTiles.
// Plain data only, no engine imports: tools/check-assets.mjs and tools/make-demo-models.mjs import this file too,
// so the page and the tools apply one set of rules.

export type ModelKind = 'vehicle' | 'building' | 'infantry';

export type TeamColorRule =
  | { mode: 'materials'; materials: string[] }
  | { mode: 'tint'; strength: number }
  | { mode: 'none' };

export type ManifestModel = {
  id: string;
  /** Path of the .glb or .gltf file relative to the manifest's folder, below models/. */
  file: string;
  kind: ModelKind;
  /** Length of the larger horizontal side of the model, in map tiles; null when the model gives heightTiles. */
  lengthTiles: number | null;
  /**
   * Height of the model in map tiles (of its reference pose when it is animated); only for infantry; null when the
   * model gives lengthTiles.
   */
  heightTiles: number | null;
  yawDegrees: number;
  parts: { turret: string | null };
  teamColor: TeamColorRule;
  /** Clip names; only for infantry. */
  animations: { idle: string | null; walk: string | null; fire: string | null };
};

export type Manifest = { models: ManifestModel[] };

/** How a model is scaled: its larger horizontal side or its height is `tiles` long. */
export type ModelScale = { by: 'length' | 'height'; tiles: number };

/** The scale rule of a model. Throws unless the entry gives exactly one of lengthTiles and heightTiles. */
export function modelScale(entry: ManifestModel): ModelScale {
  if (entry.lengthTiles !== null && entry.heightTiles === null) return { by: 'length', tiles: entry.lengthTiles };
  if (entry.heightTiles !== null && entry.lengthTiles === null) return { by: 'height', tiles: entry.heightTiles };
  throw new Error(`${entry.id}: the manifest entry must give exactly one of lengthTiles and heightTiles`);
}

export const LICENCES = ['own', 'CC0-1.0', 'CC-BY-4.0', 'CC-BY-3.0', 'CC-BY-SA-4.0', 'OFL-1.1'] as const;
export type Licence = (typeof LICENCES)[number];

export type LedgerEntry = {
  id: string;
  /** Path of the file relative to the ledger's folder, below models/. */
  file: string;
  sha256: string;
  title: string;
  author: string;
  /** For licence "own": how the file is made; otherwise the URL it was downloaded from. */
  source: string;
  licence: Licence;
  licenceUrl: string;
  /** Date of the download, YYYY-MM-DD; may be empty for licence "own". */
  downloaded: string;
  /** What the project changed in the file. */
  changes: string;
};

export type Ledger = { assets: LedgerEntry[] };

/** Thrown by parseManifest and parseLedger. `problems` has one line per problem, each with the path of the bad value. */
export class AssetDataError extends Error {
  readonly problems: readonly string[];

  constructor(file: string, problems: readonly string[]) {
    const lines = problems.map((problem) => `${file}: ${problem}`);
    super(lines.join('\n'));
    this.name = 'AssetDataError';
    this.problems = lines;
  }
}

const MODEL_KINDS: readonly ModelKind[] = ['vehicle', 'building', 'infantry'];
const TEAM_COLOR_MODES = ['materials', 'tint', 'none'] as const;
const ANIMATION_SLOTS = ['idle', 'walk', 'fire'] as const;

const ID_PATTERN = /^[a-z0-9]+(-[a-z0-9]+)*$/;
const MAX_ID_LENGTH = 64;
/** A relative path below models/: plain name segments only, so it cannot leave the assets folder. */
const FILE_PATTERN = /^models(\/[A-Za-z0-9_-][A-Za-z0-9._-]*)+$/;
const MODEL_FILE_PATTERN = /\.(glb|gltf)$/;
const SHA256_PATTERN = /^[0-9a-f]{64}$/;
const DATE_PATTERN = /^(\d{4})-(\d{2})-(\d{2})$/;
/** A model longer or taller than this many tiles is a mistake in the manifest, not a unit. */
const MAX_SIZE_TILES = 64;
const MAX_SHOWN_VALUE_LENGTH = 60;

type JsonObject = Record<string, unknown>;

/** Collects problems with the path of each bad value, for example "models[2].teamColor.mode". */
class Problems {
  readonly list: string[] = [];

  add(path: string, message: string): void {
    this.list.push(`${path}: ${message}`);
  }
}

function childPath(path: string, key: string | number): string {
  if (typeof key === 'number') return `${path}[${key}]`;
  return path === '' ? key : `${path}.${key}`;
}

function show(value: unknown): string {
  const text = JSON.stringify(value) ?? String(value);
  return text.length > MAX_SHOWN_VALUE_LENGTH ? `${text.slice(0, MAX_SHOWN_VALUE_LENGTH)}...` : text;
}

/** Checks that `value` is an object with exactly the required keys and some of the optional keys. */
function readObject(
  value: unknown,
  path: string,
  required: readonly string[],
  optional: readonly string[],
  problems: Problems,
): JsonObject | null {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    problems.add(path === '' ? '(root)' : path, `must be an object, got ${show(value)}`);
    return null;
  }
  const object = value as JsonObject;
  for (const key of Object.keys(object)) {
    if (!required.includes(key) && !optional.includes(key)) problems.add(childPath(path, key), 'unknown key');
  }
  let complete = true;
  for (const key of required) {
    if (!Object.hasOwn(object, key)) {
      problems.add(childPath(path, key), 'missing');
      complete = false;
    }
  }
  return complete ? object : null;
}

function readArray(object: JsonObject, key: string, path: string, problems: Problems): unknown[] | null {
  const value = object[key];
  if (!Array.isArray(value)) {
    problems.add(childPath(path, key), `must be an array, got ${show(value)}`);
    return null;
  }
  return value;
}

function readString(object: JsonObject, key: string, path: string, problems: Problems): string | null {
  const value = object[key];
  if (typeof value !== 'string') {
    problems.add(childPath(path, key), `must be a string, got ${show(value)}`);
    return null;
  }
  return value;
}

function readNonEmptyString(object: JsonObject, key: string, path: string, problems: Problems): string | null {
  const value = readString(object, key, path, problems);
  if (value === '') {
    problems.add(childPath(path, key), 'must not be empty');
    return null;
  }
  return value;
}

function readNumberIn(object: JsonObject, key: string, path: string, min: number, max: number, problems: Problems): number | null {
  const value = object[key];
  if (typeof value !== 'number' || !Number.isFinite(value) || value < min || value > max) {
    problems.add(childPath(path, key), `must be a number from ${min} to ${max}, got ${show(value)}`);
    return null;
  }
  return value;
}

/** A size in tiles (lengthTiles or heightTiles): above 0 and at most MAX_SIZE_TILES. */
function readSize(object: JsonObject, key: string, path: string, problems: Problems): number | null {
  const value = object[key];
  if (typeof value !== 'number' || !Number.isFinite(value) || value <= 0 || value > MAX_SIZE_TILES) {
    problems.add(childPath(path, key), `must be a number above 0 and at most ${MAX_SIZE_TILES}, got ${show(value)}`);
    return null;
  }
  return value;
}

function readChoice<T extends string>(object: JsonObject, key: string, path: string, choices: readonly T[], problems: Problems): T | null {
  const value = object[key];
  const choice = choices.find((candidate) => candidate === value);
  if (choice === undefined) {
    problems.add(childPath(path, key), `must be one of ${choices.join(', ')}, got ${show(value)}`);
    return null;
  }
  return choice;
}

function readId(object: JsonObject, path: string, problems: Problems): string | null {
  const id = readString(object, 'id', path, problems);
  if (id !== null && (!ID_PATTERN.test(id) || id.length > MAX_ID_LENGTH)) {
    problems.add(childPath(path, 'id'), `must be lowercase words joined by "-" (at most ${MAX_ID_LENGTH} characters), got ${show(id)}`);
    return null;
  }
  return id;
}

function readFile(object: JsonObject, path: string, problems: Problems): string | null {
  const file = readString(object, 'file', path, problems);
  if (file !== null && !FILE_PATTERN.test(file)) {
    problems.add(childPath(path, 'file'), `must be a relative path below models/ made of plain names, got ${show(file)}`);
    return null;
  }
  return file;
}

/** Reports every value that appeared before; `pathOf` gives the path of the value at an index. */
function reportDuplicates(values: readonly (string | null)[], pathOf: (index: number) => string, problems: Problems): void {
  const firstIndex = new Map<string, number>();
  values.forEach((value, index) => {
    if (value === null) return;
    const first = firstIndex.get(value);
    if (first === undefined) firstIndex.set(value, index);
    else problems.add(pathOf(index), `${show(value)} appears twice (also at ${pathOf(first)})`);
  });
}

// ---------------------------------------------------------------------------------------------
// Manifest

/** Validates models.json. Throws AssetDataError naming every problem. */
export function parseManifest(json: unknown): Manifest {
  const problems = new Problems();
  const root = readObject(json, '', ['models'], [], problems);
  const list = root === null ? null : readArray(root, 'models', '', problems);
  const models = (list ?? []).map((value, index) => readModel(value, childPath('models', index), problems));
  reportDuplicates(
    models.map((model) => model?.id ?? null),
    (index) => childPath(childPath('models', index), 'id'),
    problems,
  );
  if (problems.list.length > 0) throw new AssetDataError('models.json', problems.list);
  return { models: models.filter((model) => model !== null) };
}

function readModel(value: unknown, path: string, problems: Problems): ManifestModel | null {
  const object = readObject(value, path, ['id', 'file', 'kind', 'yawDegrees', 'teamColor'], ['lengthTiles', 'heightTiles', 'parts', 'animations'], problems);
  if (object === null) return null;
  const id = readId(object, path, problems);
  const file = readFile(object, path, problems);
  if (file !== null && !MODEL_FILE_PATTERN.test(file)) problems.add(childPath(path, 'file'), `must end in .glb or .gltf, got ${show(file)}`);
  const kind = readChoice(object, 'kind', path, MODEL_KINDS, problems);
  const size = readSizes(object, path, kind, problems);
  const yawDegrees = readNumberIn(object, 'yawDegrees', path, -360, 360, problems);
  const parts = Object.hasOwn(object, 'parts') ? readParts(object['parts'], childPath(path, 'parts'), problems) : { turret: null };
  const teamColor = readTeamColor(object['teamColor'], childPath(path, 'teamColor'), problems);
  const animations = Object.hasOwn(object, 'animations')
    ? readAnimations(object['animations'], childPath(path, 'animations'), problems)
    : { idle: null, walk: null, fire: null };
  if (Object.hasOwn(object, 'animations') && kind !== null && kind !== 'infantry') {
    problems.add(childPath(path, 'animations'), `only infantry has animations, this model is a ${kind}`);
  }
  if (id === null || file === null || kind === null || size === null || yawDegrees === null) return null;
  if (parts === null || teamColor === null || animations === null) return null;
  return { id, file, kind, ...size, yawDegrees, parts, teamColor, animations };
}

/** Exactly one of lengthTiles and heightTiles, and heightTiles only for infantry. */
function readSizes(
  object: JsonObject,
  path: string,
  kind: ModelKind | null,
  problems: Problems,
): Pick<ManifestModel, 'lengthTiles' | 'heightTiles'> | null {
  const hasLength = Object.hasOwn(object, 'lengthTiles');
  const hasHeight = Object.hasOwn(object, 'heightTiles');
  if (!hasLength && !hasHeight) {
    problems.add(childPath(path, 'lengthTiles'), 'missing (infantry may give heightTiles instead)');
    return null;
  }
  if (hasLength && hasHeight) {
    problems.add(childPath(path, 'heightTiles'), 'not allowed together with lengthTiles: give exactly one of them');
    return null;
  }
  if (hasLength) {
    const lengthTiles = readSize(object, 'lengthTiles', path, problems);
    return lengthTiles === null ? null : { lengthTiles, heightTiles: null };
  }
  const heightTiles = readSize(object, 'heightTiles', path, problems);
  if (kind !== null && kind !== 'infantry') {
    problems.add(childPath(path, 'heightTiles'), `only infantry is scaled by its height, this model is a ${kind}`);
    return null;
  }
  return heightTiles === null ? null : { lengthTiles: null, heightTiles };
}

function readParts(value: unknown, path: string, problems: Problems): ManifestModel['parts'] | null {
  const object = readObject(value, path, [], ['turret'], problems);
  if (object === null) return null;
  if (!Object.hasOwn(object, 'turret')) return { turret: null };
  const turret = readNonEmptyString(object, 'turret', path, problems);
  return turret === null ? null : { turret };
}

/** The extra key that each team colour mode needs. */
const TEAM_COLOR_FIELD = { materials: 'materials', tint: 'strength', none: null } as const;

function readTeamColor(value: unknown, path: string, problems: Problems): TeamColorRule | null {
  const object = readObject(value, path, ['mode'], ['materials', 'strength'], problems);
  if (object === null) return null;
  const mode = readChoice(object, 'mode', path, TEAM_COLOR_MODES, problems);
  if (mode === null) return null;
  const needed = TEAM_COLOR_FIELD[mode];
  for (const key of ['materials', 'strength']) {
    if (key !== needed && Object.hasOwn(object, key)) problems.add(childPath(path, key), `not allowed with mode "${mode}"`);
  }
  if (needed !== null && !Object.hasOwn(object, needed)) {
    problems.add(childPath(path, needed), `missing (needed by mode "${mode}")`);
    return null;
  }
  switch (mode) {
    case 'none':
      return { mode };
    case 'tint': {
      const strength = readNumberIn(object, 'strength', path, 0, 1, problems);
      return strength === null ? null : { mode, strength };
    }
    case 'materials': {
      const materials = readMaterialNames(object, path, problems);
      return materials === null ? null : { mode, materials };
    }
  }
}

function readMaterialNames(object: JsonObject, path: string, problems: Problems): string[] | null {
  const list = readArray(object, 'materials', path, problems);
  if (list === null) return null;
  const listPath = childPath(path, 'materials');
  if (list.length === 0) {
    problems.add(listPath, 'must name at least one material');
    return null;
  }
  const names = list.map((value, index) => {
    if (typeof value === 'string' && value !== '') return value;
    problems.add(childPath(listPath, index), `must be a non-empty string, got ${show(value)}`);
    return null;
  });
  const before = problems.list.length;
  reportDuplicates(names, (index) => childPath(listPath, index), problems);
  if (names.includes(null) || problems.list.length > before) return null;
  return names.filter((name) => name !== null);
}

function readAnimations(value: unknown, path: string, problems: Problems): ManifestModel['animations'] | null {
  const object = readObject(value, path, [], ANIMATION_SLOTS, problems);
  if (object === null) return null;
  const animations: ManifestModel['animations'] = { idle: null, walk: null, fire: null };
  let valid = true;
  for (const slot of ANIMATION_SLOTS) {
    if (!Object.hasOwn(object, slot)) continue;
    const name = readNonEmptyString(object, slot, path, problems);
    if (name === null) valid = false;
    else animations[slot] = name;
  }
  return valid ? animations : null;
}

// ---------------------------------------------------------------------------------------------
// Ledger

const LEDGER_KEYS = ['id', 'file', 'sha256', 'title', 'author', 'source', 'licence', 'licenceUrl', 'downloaded', 'changes'] as const;

/** Validates ledger.json, including the licence rules of the contract. Throws AssetDataError naming every problem. */
export function parseLedger(json: unknown): Ledger {
  const problems = new Problems();
  const root = readObject(json, '', ['assets'], [], problems);
  const list = root === null ? null : readArray(root, 'assets', '', problems);
  const entries = (list ?? []).map((value, index) => readLedgerEntry(value, childPath('assets', index), problems));
  reportDuplicates(
    entries.map((entry) => entry?.id ?? null),
    (index) => childPath(childPath('assets', index), 'id'),
    problems,
  );
  reportDuplicates(
    entries.map((entry) => entry?.file ?? null),
    (index) => childPath(childPath('assets', index), 'file'),
    problems,
  );
  if (problems.list.length > 0) throw new AssetDataError('ledger.json', problems.list);
  return { assets: entries.filter((entry) => entry !== null) };
}

function readLedgerEntry(value: unknown, path: string, problems: Problems): LedgerEntry | null {
  const object = readObject(value, path, LEDGER_KEYS, [], problems);
  if (object === null) return null;
  const before = problems.list.length;
  const id = readId(object, path, problems);
  const file = readFile(object, path, problems);
  const sha256 = readString(object, 'sha256', path, problems);
  if (sha256 !== null && !SHA256_PATTERN.test(sha256)) problems.add(childPath(path, 'sha256'), `must be 64 lowercase hex digits, got ${show(sha256)}`);
  const title = readNonEmptyString(object, 'title', path, problems);
  const author = readString(object, 'author', path, problems);
  const source = readString(object, 'source', path, problems);
  const licence = readChoice(object, 'licence', path, LICENCES, problems);
  const licenceUrl = readString(object, 'licenceUrl', path, problems);
  const downloaded = readString(object, 'downloaded', path, problems);
  const changes = readString(object, 'changes', path, problems);
  if (downloaded !== null && downloaded !== '' && !isDate(downloaded)) {
    problems.add(childPath(path, 'downloaded'), `must be a date YYYY-MM-DD, got ${show(downloaded)}`);
  }
  if (licence !== null && licence !== 'own') {
    checkThirdPartyFields(path, licence, { author, source, licenceUrl, downloaded }, problems);
  }
  if (problems.list.length > before) return null;
  if (id === null || file === null || sha256 === null || title === null || author === null || source === null) return null;
  if (licence === null || licenceUrl === null || downloaded === null || changes === null) return null;
  return { id, file, sha256, title, author, source, licence, licenceUrl, downloaded, changes };
}

/** A file under someone else's licence needs its author, where it came from, the licence text and when it was taken. */
function checkThirdPartyFields(
  path: string,
  licence: Licence,
  fields: { author: string | null; source: string | null; licenceUrl: string | null; downloaded: string | null },
  problems: Problems,
): void {
  const rule = `licence ${licence} needs`;
  if (fields.author === '') problems.add(childPath(path, 'author'), `${rule} the author`);
  if (fields.source !== null && !isWebUrl(fields.source)) problems.add(childPath(path, 'source'), `${rule} the http(s) URL of the source, got ${show(fields.source)}`);
  if (fields.licenceUrl !== null && !isWebUrl(fields.licenceUrl)) {
    problems.add(childPath(path, 'licenceUrl'), `${rule} the http(s) URL of the licence, got ${show(fields.licenceUrl)}`);
  }
  if (fields.downloaded === '') problems.add(childPath(path, 'downloaded'), `${rule} the download date`);
}

function isWebUrl(text: string): boolean {
  if (!URL.canParse(text)) return false;
  const { protocol } = new URL(text);
  return protocol === 'https:' || protocol === 'http:';
}

function isDate(text: string): boolean {
  const match = DATE_PATTERN.exec(text);
  if (match === null) return false;
  const [year, month, day] = [Number(match[1]), Number(match[2]), Number(match[3])];
  const date = new Date(Date.UTC(year, month - 1, day));
  return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day;
}

// ---------------------------------------------------------------------------------------------
// Loading

async function fetchJson(url: string): Promise<unknown> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
  const text = await response.text();
  try {
    return JSON.parse(text);
  } catch (error) {
    throw new Error(`${url}: not valid JSON (${error instanceof Error ? error.message : String(error)})`);
  }
}

export async function loadManifest(url: string): Promise<Manifest> {
  return parseManifest(await fetchJson(url));
}

export async function loadLedger(url: string): Promise<Ledger> {
  return parseLedger(await fetchJson(url));
}
