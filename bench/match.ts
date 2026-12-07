// One match between two computer players (match-spec section 8). Prints one JSON line:
// the MatchResult plus wallMs.
// Usage: node bench/match.ts --seed 1 [--max-ticks 54000] [--map spike-crossing]
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createAiPlayer } from '../src/ai/index.ts';
import { MAP_NAME_PATTERN, parseMapFile } from '../src/match/map-file.ts';
import { runMatch } from '../src/match/match.ts';
import { parseIntegerFlags, requirePositive, takeStringFlag } from './cli-args.ts';

function main(): void {
  const mapFlag = takeStringFlag(process.argv.slice(2), 'map', 'spike-crossing', MAP_NAME_PATTERN);
  const options = parseIntegerFlags(mapFlag.rest, { seed: 1, 'max-ticks': 54_000 });
  requirePositive('max-ticks', options['max-ticks']);
  const mapPath = join(import.meta.dirname, '..', 'maps', mapFlag.value, 'map.json');
  const map = parseMapFile(JSON.parse(readFileSync(mapPath, 'utf8')));

  const start = performance.now();
  const result = runMatch({ seed: options.seed, map, maxTicks: options['max-ticks'] }, createAiPlayer);
  const wallMs = Math.round(performance.now() - start);
  console.log(JSON.stringify({ ...result, wallMs }));
}

main();
