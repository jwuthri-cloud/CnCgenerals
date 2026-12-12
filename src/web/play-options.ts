// Query options of the match page (docs/spike/play-spec.md, section 13), parsed strictly: an unknown,
// repeated or malformed parameter throws.
import { MAP_NAME_PATTERN } from '../match/map-file.ts';
import { RESOURCE_PERCENT_DEFAULT, RESOURCE_PERCENT_MAX, RESOURCE_PERCENT_MIN } from '../match/setup.ts';
import type { Speed } from '../play/protocol.ts';

export type PlayOptions = {
  seed: number;
  /** Two computer players; the person only looks. */
  watch: boolean;
  speed: Speed;
  /** Fog of war for the human player. Always false in watch mode, where the sight shows everything. */
  fog: boolean;
  map: string;
  /** The setting "Resources per deposit": percent of the map's amounts (src/match/setup.ts). */
  resources: number;
  shadows: boolean;
  bloom: boolean;
  maxDpr: number;
  /** Unit types drawn by their models (src/render/match/unit-models.ts); false = built-in shapes only, the control for frame-time comparisons. */
  models: boolean;
};

const MAX_UINT32 = 0xffffffff;
const INTEGER_PATTERN = /^\d+$/;
const DECIMAL_PATTERN = /^\d+(\.\d+)?$/;
const KNOWN_KEYS = ['seed', 'watch', 'speed', 'fog', 'map', 'resources', 'shadows', 'bloom', 'maxDpr', 'models'] as const;
type Key = (typeof KNOWN_KEYS)[number];

const SPEED_VALUES: Readonly<Record<string, Speed>> = { '1': 1, '2': 2, '4': 4, '8': 8, max: 'max' };
/** Speeds a human match may start at; the faster ones are for watching only. */
const PLAY_SPEEDS: ReadonlySet<Speed> = new Set<Speed>([1, 2, 4]);

function isKnownKey(key: string): key is Key {
  return (KNOWN_KEYS as readonly string[]).includes(key);
}

function readFlag(key: string, raw: string): boolean {
  if (raw === '1') return true;
  if (raw === '0') return false;
  throw new Error(`query parameter "${key}" must be 1 or 0, got "${raw}"`);
}

function readSeed(raw: string): number {
  if (!INTEGER_PATTERN.test(raw)) throw new Error(`query parameter "seed" must be a non-negative integer, got "${raw}"`);
  const seed = Number(raw);
  if (seed > MAX_UINT32) throw new Error(`query parameter "seed" must be between 0 and ${MAX_UINT32}, got ${raw}`);
  return seed;
}

function readSpeed(raw: string): Speed {
  const speed = Object.hasOwn(SPEED_VALUES, raw) ? SPEED_VALUES[raw] : undefined;
  if (speed === undefined) {
    throw new Error(`query parameter "speed" must be one of ${Object.keys(SPEED_VALUES).join(', ')}, got "${raw}"`);
  }
  return speed;
}

function readMaxDpr(raw: string): number {
  if (!DECIMAL_PATTERN.test(raw)) throw new Error(`query parameter "maxDpr" must be a non-negative number, got "${raw}"`);
  const value = Number(raw);
  if (value < 0.25 || value > 8) throw new Error(`query parameter "maxDpr" must be between 0.25 and 8, got ${raw}`);
  return value;
}

function readResources(raw: string): number {
  const value = INTEGER_PATTERN.test(raw) ? Number(raw) : Number.NaN;
  if (!(value >= RESOURCE_PERCENT_MIN && value <= RESOURCE_PERCENT_MAX)) {
    throw new Error(`query parameter "resources" must be a percent from ${RESOURCE_PERCENT_MIN} to ${RESOURCE_PERCENT_MAX}, got "${raw}"`);
  }
  return value;
}

function readMapName(raw: string): string {
  if (!MAP_NAME_PATTERN.test(raw)) {
    throw new Error(`query parameter "map" must be a map name (lowercase letters, digits and hyphens), got "${raw}"`);
  }
  return raw;
}

/** Parses a query string such as "?watch=1&seed=3&speed=max". */
export function readPlayOptions(search: string): PlayOptions {
  const raw = new Map<Key, string>();
  for (const [key, value] of new URLSearchParams(search)) {
    if (!isKnownKey(key)) throw new Error(`unknown query parameter "${key}"; known: ${KNOWN_KEYS.join(', ')}`);
    if (raw.has(key)) throw new Error(`query parameter "${key}" is given more than once`);
    raw.set(key, value);
  }
  const read = <T>(key: Key, parse: (value: string) => T, fallback: T): T => {
    const value = raw.get(key);
    return value === undefined ? fallback : parse(value);
  };

  const watch = read('watch', (value) => readFlag('watch', value), false);
  const speed = read('speed', readSpeed, 1);
  if (!watch && !PLAY_SPEEDS.has(speed)) throw new Error(`query parameter "speed=${String(speed)}" needs watch=1`);
  if (watch && raw.has('fog')) throw new Error('query parameter "fog" is not allowed with watch=1');
  return {
    seed: read('seed', readSeed, 1),
    watch,
    speed,
    fog: watch ? false : read('fog', (value) => readFlag('fog', value), true),
    map: read('map', readMapName, 'spike-crossing'),
    resources: read('resources', readResources, RESOURCE_PERCENT_DEFAULT),
    shadows: read('shadows', (value) => readFlag('shadows', value), true),
    bloom: read('bloom', (value) => readFlag('bloom', value), true),
    maxDpr: read('maxDpr', readMaxDpr, 2),
    models: read('models', (value) => readFlag('models', value), true),
  };
}
