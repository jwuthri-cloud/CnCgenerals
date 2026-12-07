// Prints the hash sequences of the two-army scenario, one JSON line per seed, for comparing JavaScript engines
// outside a browser. Plain JavaScript that reads the built code in dist/, so every engine runs the same files
// (run "node tools/build.mjs" first).
//
//   node bench/engine-hashes.mjs > results/engine-hashes-node.jsonl
//   /System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc -m bench/engine-hashes.mjs > results/engine-hashes-jsc.jsonl
//   cmp results/engine-hashes-node.jsonl results/engine-hashes-jsc.jsonl
//
// The scenario matches the browser gate run (src/web/gate-page.ts): seeds 1 to 20, 250 units per side,
// 10,020 ticks, one hash every 30 ticks.
import { buildScenario, startScenario } from '../dist/src/scenario/index.js';
import { collectHashes } from '../dist/src/scenario/hash-sequence.js';

const SEEDS = 20;
const UNITS_PER_SIDE = 250;
const TICKS = 10_020;

// `print` is the output function of the jsc shell; Node and Deno have console.log.
const writeLine = typeof print === 'function' ? print : console.log;

for (let seed = 1; seed <= SEEDS; seed++) {
  const hashes = collectHashes(startScenario(buildScenario({ seed, unitsPerSide: UNITS_PER_SIDE })), TICKS);
  writeLine(JSON.stringify({ seed, unitsPerSide: UNITS_PER_SIDE, ticks: TICKS, hashes }));
}
