// Benchmark options read from the page's query string. Contract: docs/spike/render-spec.md, section 4.
import type { BenchOptions } from './types.ts';

type KeysOfType<T> = { [K in keyof BenchOptions]: BenchOptions[K] extends T ? K : never }[keyof BenchOptions];
type NumberKey = KeysOfType<number>;
type FlagKey = KeysOfType<boolean>;

const DEFAULT_OPTIONS: Readonly<BenchOptions> = {
  units: 500,
  infantryShare: 0.4,
  shadows: true,
  bloom: true,
  particles: 20,
  fog: true,
  healthBars: true,
  maxDpr: 2,
  bench: false,
  seconds: 30,
  seed: 1,
  models: false,
};

const MAX_UINT32 = 0xffffffff;
const INTEGER_PATTERN = /^\d+$/;
const DECIMAL_PATTERN = /^\d+(\.\d+)?$/;

type NumberReader = (key: string, raw: string) => number;

function integerIn(min: number, max: number): NumberReader {
  return (key, raw) => {
    if (!INTEGER_PATTERN.test(raw)) throw new Error(`query parameter "${key}" must be a non-negative integer, got "${raw}"`);
    return checkRange(key, Number(raw), min, max);
  };
}

function decimalIn(min: number, max: number): NumberReader {
  return (key, raw) => {
    if (!DECIMAL_PATTERN.test(raw)) throw new Error(`query parameter "${key}" must be a non-negative number, got "${raw}"`);
    return checkRange(key, Number(raw), min, max);
  };
}

function checkRange(key: string, value: number, min: number, max: number): number {
  if (value < min || value > max) throw new Error(`query parameter "${key}" must be between ${min} and ${max}, got ${value}`);
  return value;
}

function readFlag(key: string, raw: string): boolean {
  if (raw === '1') return true;
  if (raw === '0') return false;
  throw new Error(`query parameter "${key}" must be 1 or 0, got "${raw}"`);
}

const NUMBER_READERS: Readonly<Record<NumberKey, NumberReader>> = {
  units: integerIn(1, 20_000),
  infantryShare: decimalIn(0, 1),
  particles: integerIn(0, 1_000),
  maxDpr: decimalIn(0.25, 8),
  seconds: integerIn(1, 3_600),
  seed: integerIn(0, MAX_UINT32),
};

const FLAG_KEYS: Readonly<Record<FlagKey, true>> = {
  shadows: true,
  bloom: true,
  fog: true,
  healthBars: true,
  bench: true,
  models: true,
};

function isNumberKey(key: string): key is NumberKey {
  return Object.hasOwn(NUMBER_READERS, key);
}

function isFlagKey(key: string): key is FlagKey {
  return Object.hasOwn(FLAG_KEYS, key);
}

/** Parses a query string such as "?bench=1&units=500". Unknown, repeated or malformed parameters throw. */
export function readOptions(search: string): BenchOptions {
  const options: BenchOptions = { ...DEFAULT_OPTIONS };
  const seen = new Set<string>();
  for (const [key, raw] of new URLSearchParams(search)) {
    if (seen.has(key)) throw new Error(`query parameter "${key}" is given more than once`);
    seen.add(key);
    if (isNumberKey(key)) {
      options[key] = NUMBER_READERS[key](key, raw);
    } else if (isFlagKey(key)) {
      options[key] = readFlag(key, raw);
    } else {
      throw new Error(`unknown query parameter "${key}"; known: ${Object.keys(DEFAULT_OPTIONS).join(', ')}`);
    }
  }
  return options;
}
