// Scenario options read from the page's query string, shared by the browser test pages.

export type RunOptions = {
  seed: number;
  unitsPerSide: number;
  ticks: number;
};

const DEFAULT_OPTIONS: RunOptions = { seed: 1, unitsPerSide: 250, ticks: 3000 };
const MAX_UINT32 = 0xffffffff;

function readInteger(params: URLSearchParams, key: string, fallback: number, min: number, max: number): number {
  const raw = params.get(key);
  if (raw === null) return fallback;
  if (!/^\d+$/.test(raw)) throw new Error(`query parameter "${key}" must be a non-negative integer, got "${raw}"`);
  const value = Number(raw);
  if (value < min || value > max) {
    throw new Error(`query parameter "${key}" must be between ${min} and ${max}, got ${value}`);
  }
  return value;
}

export function readRunOptions(search: string): RunOptions {
  const params = new URLSearchParams(search);
  return {
    seed: readInteger(params, 'seed', DEFAULT_OPTIONS.seed, 0, MAX_UINT32),
    unitsPerSide: readInteger(params, 'unitsPerSide', DEFAULT_OPTIONS.unitsPerSide, 1, Number.MAX_SAFE_INTEGER),
    ticks: readInteger(params, 'ticks', DEFAULT_OPTIONS.ticks, 1, Number.MAX_SAFE_INTEGER),
  };
}
