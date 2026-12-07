// Tick-cost benchmark (sim-spec section 11). Prints one JSON line.
// Usage: node bench/sim-tick-bench.ts --units 500 --ticks 3000 --seed 1 [--repeat 3]
import { countAlive, hashWorld, step } from '../src/sim/index.ts';
import { buildScenario, startScenario } from '../src/scenario/index.ts';
import { parseIntegerFlags, requirePositive } from './cli-args.ts';

type RepeatResult = {
  stepMs: number[];
  firstTickMs: number;
  aliveEnd: [number, number];
  finalHash: number;
};

function runOnce(seed: number, unitsPerSide: number, ticks: number): RepeatResult {
  const scenario = buildScenario({ seed, unitsPerSide });
  if (scenario.commands.length === 0) throw new Error('The scenario has no commands, so there is no first tick');
  // "First tick" is the tick that runs the first commands.
  const firstCommandTick = Math.min(...scenario.commands.map((c) => c.tick));
  const world = startScenario(scenario);
  if (firstCommandTick < world.tick || firstCommandTick >= world.tick + ticks) {
    throw new Error(`The first command tick ${firstCommandTick} is outside the measured ticks`);
  }

  const stepMs = new Array<number>(ticks);
  let firstTickMs = Number.NaN;
  for (let i = 0; i < ticks; i++) {
    const tick = world.tick;
    const start = performance.now();
    step(world);
    const elapsed = performance.now() - start;
    stepMs[i] = elapsed;
    if (tick === firstCommandTick) firstTickMs = elapsed;
  }
  return {
    stepMs,
    firstTickMs,
    aliveEnd: [countAlive(world, 0), countAlive(world, 1)],
    finalHash: hashWorld(world),
  };
}

/** Nearest-rank percentile of an ascending array. */
function percentile(sorted: readonly number[], p: number): number {
  return sorted[Math.max(0, Math.ceil((p / 100) * sorted.length) - 1)];
}

function ms(value: number): number {
  return Number(value.toFixed(3));
}

function main(): void {
  const options = parseIntegerFlags(process.argv.slice(2), { units: 500, ticks: 3000, seed: 1, repeat: 1 });
  requirePositive('units', options.units);
  requirePositive('ticks', options.ticks);
  requirePositive('repeat', options.repeat);
  if (options.units % 2 !== 0) throw new Error(`--units is the total of two equal armies and must be even, got ${options.units}`);
  if (options.seed > 0xffffffff) throw new Error(`--seed must be an unsigned 32-bit integer, got ${options.seed}`);

  const results: RepeatResult[] = [];
  for (let r = 0; r < options.repeat; r++) results.push(runOnce(options.seed, options.units / 2, options.ticks));

  const last = results[results.length - 1];
  for (const result of results) {
    if (result.finalHash !== last.finalHash) {
      throw new Error(`Repeats ended with different hashes (${results.map((x) => x.finalHash).join(', ')}): the simulation is not deterministic`);
    }
  }

  const all = results.flatMap((r) => r.stepMs).sort((a, b) => a - b);
  const mean = all.reduce((sum, v) => sum + v, 0) / all.length;
  const report = {
    units: options.units,
    ticks: options.ticks,
    seed: options.seed,
    repeat: options.repeat,
    firstTickMs: ms(results[0].firstTickMs),
    firstTickMsByRepeat: results.map((r) => ms(r.firstTickMs)),
    p50Ms: ms(percentile(all, 50)),
    p95Ms: ms(percentile(all, 95)),
    p99Ms: ms(percentile(all, 99)),
    maxMs: ms(all[all.length - 1]),
    meanMs: ms(mean),
    aliveEnd: last.aliveEnd,
    finalHash: last.finalHash,
    node: process.version,
  };
  console.log(JSON.stringify(report));
}

main();
