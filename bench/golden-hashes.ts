// Writes results/golden-hashes-seed<seed>.json for comparison with the browser hash page.
// Usage: node bench/golden-hashes.ts [--seed 1] [--units-per-side 250] [--ticks 1500]
// hashes[k] is hashWorld after 30 * k ticks (k = 0 is the world right after startScenario).
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { buildScenario, startScenario } from '../src/scenario/index.ts';
import { parseIntegerFlags, requirePositive } from './cli-args.ts';
import { collectHashes } from '../src/scenario/hash-sequence.ts';

function main(): void {
  const options = parseIntegerFlags(process.argv.slice(2), { seed: 1, 'units-per-side': 250, ticks: 1500 });
  requirePositive('units-per-side', options['units-per-side']);
  if (options.seed > 0xffffffff) throw new Error(`--seed must be an unsigned 32-bit integer, got ${options.seed}`);

  const unitsPerSide = options['units-per-side'];
  const world = startScenario(buildScenario({ seed: options.seed, unitsPerSide }));
  const hashes = collectHashes(world, options.ticks);

  const resultsDir = join(import.meta.dirname, '..', 'results');
  mkdirSync(resultsDir, { recursive: true });
  const outPath = join(resultsDir, `golden-hashes-seed${options.seed}.json`);
  const golden = { seed: options.seed, unitsPerSide, ticks: options.ticks, hashes };
  writeFileSync(outPath, `${JSON.stringify(golden, null, 2)}\n`);
  console.log(`Wrote ${hashes.length} hashes to ${outPath}`);
}

main();
