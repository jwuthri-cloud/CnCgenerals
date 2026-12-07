// Full-match gate (match-spec sections 1 and 8): runs seeds 1 to N, prints a Markdown table,
// writes one JSON line per seed (the MatchResult plus wallMs) to
// results/match-gate-seeds1-<N>.jsonl (overwritten), and exits with code 1 unless every seed
// ended by elimination.
// Usage: node bench/match-gate.ts [--seeds 20] [--max-ticks 54000] [--map spike-crossing]
import { appendFileSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { createAiPlayer } from '../src/ai/index.ts';
import { MAP_NAME_PATTERN, parseMapFile } from '../src/match/map-file.ts';
import { runMatch } from '../src/match/match.ts';
import { TICKS_PER_SECOND } from '../src/sim/index.ts';
import { parseIntegerFlags, requirePositive, takeStringFlag } from './cli-args.ts';

const TICKS_PER_MINUTE = TICKS_PER_SECOND * 60;

function main(): void {
  const mapFlag = takeStringFlag(process.argv.slice(2), 'map', 'spike-crossing', MAP_NAME_PATTERN);
  const options = parseIntegerFlags(mapFlag.rest, { seeds: 20, 'max-ticks': 54_000 });
  requirePositive('seeds', options.seeds);
  requirePositive('max-ticks', options['max-ticks']);
  const projectRoot = join(import.meta.dirname, '..');
  const map = parseMapFile(JSON.parse(readFileSync(join(projectRoot, 'maps', mapFlag.value, 'map.json'), 'utf8')));

  const resultsDir = join(projectRoot, 'results');
  mkdirSync(resultsDir, { recursive: true });
  const outPath = join(resultsDir, `match-gate-seeds1-${options.seeds}.jsonl`);
  writeFileSync(outPath, '');

  console.log(`Map ${mapFlag.value}, seeds 1 to ${options.seeds}, max ${options['max-ticks']} ticks`);
  console.log('');
  console.log('| Seed | Winner | Reason | Ticks | Minutes | Final hash | Wall ms |');
  console.log('|---:|---:|---|---:|---:|---:|---:|');
  let eliminations = 0;
  for (let seed = 1; seed <= options.seeds; seed++) {
    const start = performance.now();
    const result = runMatch({ seed, map, maxTicks: options['max-ticks'] }, createAiPlayer);
    const wallMs = Math.round(performance.now() - start);
    appendFileSync(outPath, `${JSON.stringify({ ...result, wallMs })}\n`);
    if (result.reason === 'elimination') eliminations += 1;
    const minutes = (result.ticks / TICKS_PER_MINUTE).toFixed(2);
    const winner = result.winner === null ? '-' : String(result.winner);
    console.log(`| ${seed} | ${winner} | ${result.reason} | ${result.ticks} | ${minutes} | ${result.finalHash} | ${wallMs} |`);
  }
  console.log('');
  console.log(`${eliminations} of ${options.seeds} seeds ended by elimination. Results: ${outPath}`);
  if (eliminations !== options.seeds) process.exitCode = 1;
}

main();
