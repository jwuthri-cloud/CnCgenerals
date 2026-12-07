// Reads the browser reports in results/ and prints the gate tables (Markdown).
// Usage: node bench/gate-report.ts
//
// - Determinism (gate-hash-*.json): recomputes every hash sequence in Node from the same built code
//   (dist/, the files the browser ran) and compares. A report from another build is listed as "other build"
//   and is not compared: build again and repeat the browser run.
// - Tick timing (worker-timing-*.json) and frame time (render-bench-*.json): one row per report of this build.
// Exit code 1 when a compared hash sequence differs.
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { browserName } from './browser-name.ts';

const projectRoot = join(import.meta.dirname, '..');
const resultsDir = join(projectRoot, 'results');
const distDir = join(projectRoot, 'dist');

type ScenarioModule = typeof import('../src/scenario/index.ts');
type HashSequenceModule = typeof import('../src/scenario/hash-sequence.ts');

type Stats = { p50: number; p95: number; p99: number; max: number; mean: number };

type HashReport = {
  sourceHash: string;
  userAgent: string;
  unitsPerSide: number;
  ticks: number;
  runs: { seed: number; hashes: number[] }[];
};

type TimingReport = {
  sourceHash: string;
  userAgent: string;
  unitsPerSide: number;
  ticks: number;
  firstTickMs: number;
  p50Ms: number;
  p95Ms: number;
  p99Ms: number;
  maxMs: number;
};

type RenderReport = {
  sourceHash: string;
  userAgent: string;
  options: {
    units: number;
    shadows: boolean;
    bloom: boolean;
    particles: number;
    fog: boolean;
    healthBars: boolean;
    maxDpr: number;
    seconds: number;
  };
  frames: number;
  frameMs: Stats;
  cpuMs: Stats;
  gpuMs: Stats | null;
  over16: number;
  over33: number;
  drawCalls: number;
  canvas: [number, number];
};

function readJson(path: string): unknown {
  return JSON.parse(readFileSync(path, 'utf8'));
}

/** Reports whose file name starts with `<name>-`, oldest first (the names carry a UTC time stamp). */
function readReports<T extends { sourceHash: string }>(name: string): { file: string; report: T }[] {
  return readdirSync(resultsDir)
    .filter((file) => file.startsWith(`${name}-`) && file.endsWith('.json'))
    .sort()
    .map((file) => ({ file, report: readJson(join(resultsDir, file)) as T }));
}

function table(header: string[], rows: string[][]): string {
  const line = (cells: string[]): string => `| ${cells.join(' | ')} |`;
  return [line(header), line(header.map(() => '---')), ...rows.map(line)].join('\n');
}

function ms(value: number, digits = 2): string {
  return value.toFixed(digits);
}

/** The options of a render run that differ from the gate scene, for example "shadows off". */
function describeRenderOptions(options: RenderReport['options']): string {
  const changes: string[] = [];
  if (!options.shadows) changes.push('shadows off');
  if (!options.bloom) changes.push('bloom off');
  if (options.particles !== 20) changes.push(`${options.particles} particle systems`);
  if (!options.fog) changes.push('fog off');
  if (!options.healthBars) changes.push('health bars off');
  if (options.maxDpr !== 2) changes.push(`pixel ratio cap ${options.maxDpr}`);
  return changes.length === 0 ? 'gate scene' : changes.join(', ');
}

async function main(): Promise<void> {
  const build = readJson(join(distDir, 'build-info.json')) as { sourceHash: string };
  const load = (path: string): Promise<unknown> => import(pathToFileURL(join(distDir, path)).href);
  const { buildScenario, startScenario } = (await load('src/scenario/index.js')) as ScenarioModule;
  const { collectHashes } = (await load('src/scenario/hash-sequence.js')) as HashSequenceModule;
  const isThisBuild = (report: { sourceHash: string }): boolean => report.sourceHash === build.sourceHash;

  console.log(`Build: source hash ${build.sourceHash.slice(0, 12)}\n`);

  // Node reference sequences, computed once per scenario.
  const references = new Map<string, number[]>();
  const reference = (seed: number, unitsPerSide: number, ticks: number): number[] => {
    const key = `${seed}/${unitsPerSide}/${ticks}`;
    let hashes = references.get(key);
    if (hashes === undefined) {
      hashes = collectHashes(startScenario(buildScenario({ seed, unitsPerSide })), ticks);
      references.set(key, hashes);
    }
    return hashes;
  };

  let mismatches = 0;
  const hashRows = readReports<HashReport>('gate-hash').map(({ file, report }) => {
    const scenario = `${report.runs.length} seeds x ${report.ticks} ticks, ${2 * report.unitsPerSide} units`;
    if (!isThisBuild(report)) return [browserName(report.userAgent), scenario, 'other build, not compared', file];
    const differing: string[] = [];
    for (const run of report.runs) {
      const expected = reference(run.seed, report.unitsPerSide, report.ticks);
      const first = expected.findIndex((hash, i) => hash !== run.hashes[i]);
      if (first !== -1 || expected.length !== run.hashes.length) {
        differing.push(first === -1 ? `seed ${run.seed}: length` : `seed ${run.seed}: first at hash ${first}`);
      }
    }
    mismatches += differing.length;
    const verdict = differing.length === 0 ? '0 mismatches' : `${differing.length} MISMATCHES (${differing.join('; ')})`;
    return [browserName(report.userAgent), scenario, verdict, file];
  });
  console.log('## Determinism: browser against Node\n');
  console.log(table(['Browser', 'Scenario', 'Result', 'Report'], hashRows));

  const timingRows = readReports<TimingReport>('worker-timing')
    .filter(({ report }) => isThisBuild(report))
    .map(({ file, report }) => [
      browserName(report.userAgent),
      String(2 * report.unitsPerSide),
      String(report.ticks),
      ms(report.firstTickMs, 1),
      ms(report.p50Ms, 3),
      ms(report.p95Ms, 3),
      ms(report.p99Ms, 3),
      ms(report.maxMs, 1),
      file,
    ]);
  console.log('\n## Tick time in a Web Worker (ms)\n');
  console.log(table(['Browser', 'Units', 'Ticks', 'First tick', 'p50', 'p95', 'p99', 'Max', 'Report'], timingRows));

  const renderRows = readReports<RenderReport>('render-bench')
    .filter(({ report }) => isThisBuild(report))
    .map(({ file, report }) => [
      browserName(report.userAgent),
      String(report.options.units),
      describeRenderOptions(report.options),
      `${report.canvas[0]} x ${report.canvas[1]}`,
      String(Math.round(report.frames / report.options.seconds)),
      ms(report.frameMs.p50),
      ms(report.frameMs.p95),
      ms(report.frameMs.p99),
      `${report.over16} / ${report.frames}`,
      ms(report.cpuMs.p95),
      report.gpuMs === null ? 'no timer' : ms(report.gpuMs.p95),
      String(report.drawCalls),
      file,
    ]);
  console.log('\n## Frame time (ms)\n');
  console.log(
    table(
      ['Browser', 'Units', 'Scene', 'Canvas', 'Frames/s', 'Frame p50', 'Frame p95', 'Frame p99', 'Over 16.7 ms', 'CPU p95', 'GPU p95', 'Draw calls', 'Report'],
      renderRows,
    ),
  );

  if (mismatches > 0) {
    console.error(`\ngate-report: ${mismatches} hash sequences differ from Node`);
    process.exitCode = 1;
  }
}

await main();
