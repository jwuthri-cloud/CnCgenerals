import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const CHECKER = join(import.meta.dirname, '..', 'tools', 'check-sim-purity.mjs');

/** Runs the purity checker on a temporary folder that holds one file with `source`. */
function checkSource(source: string): { ok: boolean; output: string } {
  const dir = mkdtempSync(join(tmpdir(), 'sim-purity-'));
  try {
    writeFileSync(join(dir, 'sample.ts'), source);
    const result = spawnSync(process.execPath, [CHECKER, dir], { encoding: 'utf8' });
    return { ok: result.status === 0, output: result.stdout + result.stderr };
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

const CLEAN_SOURCES = [
  'export const half = (n: number): number => Math.floor(n / 2);',
  'export const ratio = (a: number, b: number): number => Math.trunc((a * 3 + b) / (b * 2));',
  'export const nested = (a: number, b: number): number => Math.floor((a + Math.floor(a / b)) / 2);',
  'export function sum(values: Int32Array): number { let s = 0; for (const v of values) s += v; return s; }',
  'export const shifted = (n: number): number => n >> 1; // a / b in a comment',
  "export const label = 'a / b with Map and Set and globalThis.Math.random()';",
];

for (const source of CLEAN_SOURCES) {
  test(`purity check accepts: ${source.slice(0, 70)}`, () => {
    const { ok, output } = checkSource(source);
    assert.ok(ok, output);
  });
}

const VIOLATIONS: { source: string; reason: RegExp }[] = [
  { source: 'export const r = (): number => Math.random();', reason: /Math\.random is not in the allow-list/ },
  { source: 'export const r = (): number => globalThis.Math.random();', reason: /global objects are not allowed/ },
  { source: 'declare const g: { Math: Math }; export const r = (): number => g.Math.sqrt(2);', reason: /Math\.sqrt is not in the allow-list/ },
  { source: 'export const half = (n: number): number => n / 2;', reason: /division "\/" must be inside Math\.floor/ },
  { source: 'export const f = (n: number): number => Math.max(1, n / 3);', reason: /division "\/" must be inside Math\.floor/ },
  { source: 'export function f(n: number): number { let m = n; m /= 2; return m; }', reason: /division "\/" must be inside Math\.floor/ },
  { source: 'export const m = new Map<number, number>();', reason: /Map is not allowed/ },
  { source: 'export const s = new Set<number>();', reason: /Set is not allowed/ },
  { source: 'export const w = new WeakMap<object, number>();', reason: /WeakMap is not allowed/ },
  { source: 'export const k = (o: object): string[] => Object.keys(o);', reason: /Object\.keys is not allowed/ },
  { source: 'export const e = (o: object): unknown[] => Object.entries(o);', reason: /Object\.entries is not allowed/ },
  { source: 'export function f(o: object): number { let n = 0; for (const k in o) n += k.length; return n; }', reason: /for\.\.\.in is not allowed/ },
  { source: 'export const t = (): number => Date.now();', reason: /Date is a clock/ },
  { source: 'export const f = new Float64Array(4);', reason: /floating-point arrays/ },
  { source: 'export const x = 0.5;', reason: /decimal point or exponent/ },
  { source: "import { readFileSync } from 'node:fs'; export const r = readFileSync;", reason: /import from outside the simulation folder/ },
];

for (const { source, reason } of VIOLATIONS) {
  test(`purity check rejects: ${source.slice(0, 70)}`, () => {
    const { ok, output } = checkSource(source);
    assert.ok(!ok, `expected a violation, got: ${output}`);
    assert.match(output, reason);
  });
}

test('purity check passes on src/sim', () => {
  const result = spawnSync(process.execPath, [CHECKER], { encoding: 'utf8' });
  assert.equal(result.status, 0, result.stdout + result.stderr);
});

const ALLOW_SIM_INDEX = '--allow-sim-index-import';

/**
 * Runs the checker on a temporary folder `ai` that holds one file with `source`, next to a
 * folder `sim` with an index.ts, as src/ai sits next to src/sim.
 */
function checkSiblingSource(source: string, flags: readonly string[]): { ok: boolean; output: string } {
  const root = mkdtempSync(join(tmpdir(), 'sim-purity-'));
  try {
    mkdirSync(join(root, 'sim'));
    writeFileSync(join(root, 'sim', 'index.ts'), 'export const one = 1;');
    mkdirSync(join(root, 'ai', 'nested'), { recursive: true });
    writeFileSync(join(root, 'ai', 'sample.ts'), source);
    writeFileSync(join(root, 'ai', 'nested', 'deep.ts'), "import { one } from '../../sim/index.ts'; export const two = one + one;");
    const result = spawnSync(process.execPath, [CHECKER, ...flags, join(root, 'ai')], { encoding: 'utf8' });
    return { ok: result.status === 0, output: result.stdout + result.stderr };
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
}

const SIM_INDEX_IMPORT = "import { one } from '../sim/index.ts'; import type { World } from '../sim/index.ts'; export const w = (x: World): number => one;";

test(`${ALLOW_SIM_INDEX} accepts imports of ../sim/index.ts, also from a subfolder`, () => {
  const { ok, output } = checkSiblingSource(SIM_INDEX_IMPORT, [ALLOW_SIM_INDEX]);
  assert.ok(ok, output);
  assert.match(output, /OK, 2 files/);
});

test('without the option, an import of ../sim/index.ts is a violation', () => {
  const { ok, output } = checkSiblingSource(SIM_INDEX_IMPORT, []);
  assert.ok(!ok, output);
  assert.match(output, /import from outside the simulation folder: "\.\.\/sim\/index\.ts"/);
  assert.match(output, /import from outside the simulation folder: "\.\.\/\.\.\/sim\/index\.ts"/);
});

const OTHER_IMPORTS = [
  "import { x } from '../sim/world.ts'; export const y = x;",
  "import { x } from '../data/index.ts'; export const y = x;",
  "import { readFileSync } from 'node:fs'; export const r = readFileSync;",
];

for (const source of OTHER_IMPORTS) {
  test(`${ALLOW_SIM_INDEX} still rejects: ${source.slice(0, 50)}`, () => {
    const { ok, output } = checkSiblingSource(source, [ALLOW_SIM_INDEX]);
    assert.ok(!ok, `expected a violation, got: ${output}`);
    assert.match(output, /import from outside the simulation folder/);
  });
}

test(`${ALLOW_SIM_INDEX} keeps every other rule`, () => {
  const { ok, output } = checkSiblingSource("import { one } from '../sim/index.ts'; export const r = one + Math.random();", [ALLOW_SIM_INDEX]);
  assert.ok(!ok, output);
  assert.match(output, /Math\.random is not in the allow-list/);
});

test(`purity check passes on src/ai with ${ALLOW_SIM_INDEX}`, () => {
  const result = spawnSync(process.execPath, [CHECKER, ALLOW_SIM_INDEX, join(import.meta.dirname, '..', 'src', 'ai')], { encoding: 'utf8' });
  assert.equal(result.status, 0, result.stdout + result.stderr);
});

test('purity check rejects an unknown option and a second folder', () => {
  for (const args of [['--unknown', 'src/ai'], ['src/sim', 'src/ai'], ['src/ai', ALLOW_SIM_INDEX]]) {
    const result = spawnSync(process.execPath, [CHECKER, ...args], { encoding: 'utf8' });
    assert.equal(result.status, 1, args.join(' '));
    assert.match(result.stderr, /usage: node tools\/check-sim-purity\.mjs \[--allow-sim-index-import\] \[folder\]/);
  }
});
