// Checks the replays of the match page (play-spec section 13) and prints one Markdown table.
// Usage: node bench/play-report.ts
//
// For every results/play-replay-*.json of this build (sourceHash of dist/build-info.json), it
// loads maps/<mapName>/map.json and runs the replay again with the built code in dist/, the
// files the browser ran. A watch match is also compared with runMatch. Reports of other builds
// are listed as "other build" and are not compared. Exit code 1 when a compared report differs.
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { isDeepStrictEqual } from 'node:util';

const projectRoot = join(import.meta.dirname, '..');
const resultsDir = join(projectRoot, 'results');
const distDir = join(projectRoot, 'dist');
const REPORT_PREFIX = 'play-replay-';
const COMMAND_TYPES = ['build', 'train', 'move', 'attackMove', 'stop'] as const;

type ReplayModule = typeof import('../src/play/replay.ts');
type MapFileModule = typeof import('../src/match/map-file.ts');
type MatchModule = typeof import('../src/match/match.ts');
type AiModule = typeof import('../src/ai/index.ts');
type ProtocolModule = typeof import('../src/play/protocol.ts');
type MatchResult = import('../src/match/match.ts').MatchResult;

type Modules = {
  runReplay: ReplayModule['runReplay'];
  parseMapFile: MapFileModule['parseMapFile'];
  readMapSources: MapFileModule['readMapSources'];
  mapNamePattern: RegExp;
  runMatch: MatchModule['runMatch'];
  createAiPlayer: AiModule['createAiPlayer'];
  playMaxTicks: number;
};

type Row = { cells: string[]; differs: boolean };

function readJson(path: string): unknown {
  return JSON.parse(readFileSync(path, 'utf8'));
}

function table(header: string[], rows: string[][]): string {
  const line = (cells: string[]): string => `| ${cells.join(' | ')} |`;
  return [line(header), line(header.map(() => '---')), ...rows.map(line)].join('\n');
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

async function loadModules(): Promise<Modules> {
  const load = (path: string): Promise<unknown> => import(pathToFileURL(join(distDir, path)).href);
  const replay = (await load('src/play/replay.js')) as ReplayModule;
  const mapFile = (await load('src/match/map-file.js')) as MapFileModule;
  const match = (await load('src/match/match.js')) as MatchModule;
  const ai = (await load('src/ai/index.js')) as AiModule;
  const protocol = (await load('src/play/protocol.js')) as ProtocolModule;
  return {
    runReplay: replay.runReplay,
    parseMapFile: mapFile.parseMapFile,
    readMapSources: mapFile.readMapSources,
    mapNamePattern: mapFile.MAP_NAME_PATTERN,
    runMatch: match.runMatch,
    createAiPlayer: ai.createAiPlayer,
    playMaxTicks: protocol.PLAY_MAX_TICKS,
  };
}

/** "build 1, train 3, move 2"; the replay check validates the commands themselves. */
function commandCounts(commands: unknown): string {
  if (!Array.isArray(commands)) return '?';
  const counts = COMMAND_TYPES.map((type) => ({ type, count: commands.filter((c) => isRecord(c) && c.type === type).length }));
  const listed = counts.filter(({ count }) => count > 0).map(({ type, count }) => `${type} ${count}`);
  return listed.length === 0 ? 'none' : listed.join(', ');
}

function describeResult(result: MatchResult | null): string {
  if (result === null) return 'running';
  return result.winner === null ? result.reason : `winner ${result.winner} (${result.reason})`;
}

function checkReport(file: string, report: Record<string, unknown>, modules: Modules): Row {
  const { mode, seed, replay } = report;
  if (mode !== 'watch' && mode !== 'play') throw new Error(`mode must be "watch" or "play", got ${String(mode)}`);
  if (!isRecord(replay)) throw new Error('the report has no replay object');
  const mapName = replay.mapName;
  if (typeof mapName !== 'string' || !modules.mapNamePattern.test(mapName)) {
    throw new Error(`replay.mapName must be a map name, got ${String(mapName)}`);
  }
  if (replay.seed !== seed) throw new Error(`the report seed ${String(seed)} differs from the replay seed ${String(replay.seed)}`);
  const mapJson = readJson(join(projectRoot, 'maps', mapName, 'map.json'));
  const map = modules.parseMapFile(mapJson);
  const check = modules.runReplay(replay, map, modules.readMapSources(mapJson), modules.createAiPlayer);
  const problems: string[] = [];
  if (check.mismatch !== null) {
    const { tick, expected, actual } = check.mismatch;
    problems.push(`hash at tick ${tick}: expected ${expected}, got ${actual}`);
  } else if (!check.ok) {
    problems.push('result differs from the replay');
  }
  if (mode === 'watch' && check.result !== null) {
    const reference = modules.runMatch({ seed: check.result.seed, map, maxTicks: modules.playMaxTicks }, modules.createAiPlayer);
    if (!isDeepStrictEqual(reference, check.result)) problems.push('result differs from runMatch');
  }
  const verdict = problems.length === 0 ? (mode === 'watch' && check.result !== null ? 'equal (and equals runMatch)' : 'equal') : `DIFFERS: ${problems.join('; ')}`;
  return {
    cells: [file, mode, String(seed), commandCounts(replay.commands), String(replay.endTick), describeResult(check.result), verdict],
    differs: problems.length > 0,
  };
}

async function main(): Promise<void> {
  const buildInfo = readJson(join(distDir, 'build-info.json'));
  if (!isRecord(buildInfo) || typeof buildInfo.sourceHash !== 'string') throw new Error('dist/build-info.json has no sourceHash; run "node tools/build.mjs"');
  const sourceHash = buildInfo.sourceHash;
  const modules = await loadModules();
  const files = existsSync(resultsDir)
    ? readdirSync(resultsDir).filter((file) => file.startsWith(REPORT_PREFIX) && file.endsWith('.json')).sort()
    : [];

  console.log(`Build: source hash ${sourceHash.slice(0, 12)}\n`);
  let differing = 0;
  const rows = files.map((file) => {
    let report: unknown;
    try {
      report = readJson(join(resultsDir, file));
    } catch (error) {
      differing += 1;
      return [file, '?', '?', '?', '?', '?', `ERROR: invalid JSON: ${error instanceof Error ? error.message : String(error)}`];
    }
    if (!isRecord(report)) {
      differing += 1;
      return [file, '?', '?', '?', '?', '?', 'ERROR: the report is not an object'];
    }
    if (report.sourceHash !== sourceHash) return [file, String(report.mode), String(report.seed), '', '', '', 'other build, not compared'];
    try {
      const row = checkReport(file, report, modules);
      if (row.differs) differing += 1;
      return row.cells;
    } catch (error) {
      differing += 1;
      return [file, String(report.mode), String(report.seed), '', '', '', `ERROR: ${error instanceof Error ? error.message : String(error)}`];
    }
  });
  console.log('## Replays of the match page\n');
  console.log(table(['Report', 'Mode', 'Seed', 'Commands', 'End tick', 'Result', 'Verdict'], rows));
  if (files.length === 0) console.log('\nNo play-replay reports in results/.');
  if (differing > 0) {
    console.error(`\nplay-report: ${differing} reports differ or are invalid`);
    process.exitCode = 1;
  }
}

await main();
