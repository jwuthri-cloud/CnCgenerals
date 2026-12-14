// Prints the state of a TypeScript world at given ticks, in the text form that the C# test also writes,
// so that a diff names the first field that differs (docs/unity/port-conventions.md, section 9).
//
//   node tools/port/dump-state.mjs scenario <seed> <tick> [<tick> ...]     two-army scenario, 250 units per side
//   node tools/port/dump-state.mjs match <seed> <tick> [<tick> ...]        match of two computer players on spike-crossing
//
// The ticks must rise. Each dump starts with a line "=== <kind> seed=<seed> tick=<tick>".
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { createAiPlayer } from '../../src/ai/index.ts';
import { parseMapFile } from '../../src/match/map-file.ts';
import { createMatch } from '../../src/match/match.ts';
import { buildScenario, startScenario } from '../../src/scenario/index.ts';
import { step } from '../../src/sim/index.ts';
import { dumpWorld } from './world-dump.mjs';

const UNITS_PER_SIDE = 250;
// 60 minutes of game time (30 before slice 9: the watched match of seed 4 now runs 52 minutes).
const MATCH_MAX_TICKS = 108_000;

const [kind, seedText, ...tickTexts] = process.argv.slice(2);
const seed = Number(seedText);
const ticks = tickTexts.map(Number);
if ((kind !== 'scenario' && kind !== 'match') || !Number.isInteger(seed) || ticks.length === 0 || ticks.some((t) => !Number.isInteger(t) || t < 0)) {
  console.error('usage: node tools/port/dump-state.mjs scenario|match <seed> <tick> [<tick> ...]');
  process.exit(2);
}
for (let k = 1; k < ticks.length; k++) {
  if (ticks[k] <= ticks[k - 1]) {
    console.error('the ticks must rise');
    process.exit(2);
  }
}

let world;
let advance;
if (kind === 'scenario') {
  world = startScenario(buildScenario({ seed, unitsPerSide: UNITS_PER_SIDE }));
  advance = () => step(world);
} else {
  const mapPath = fileURLToPath(new URL('../../maps/spike-crossing/map.json', import.meta.url));
  const match = createMatch({ seed, map: parseMapFile(JSON.parse(readFileSync(mapPath, 'utf8'))), maxTicks: MATCH_MAX_TICKS }, createAiPlayer);
  world = match.world;
  advance = () => {
    if (match.over) throw new Error(`the match of seed ${seed} is over at tick ${world.tick}`);
    match.step();
  };
}

for (const tick of ticks) {
  while (world.tick < tick) advance();
  process.stdout.write(`=== ${kind} seed=${seed} tick=${tick}\n`);
  process.stdout.write(dumpWorld(world));
}
