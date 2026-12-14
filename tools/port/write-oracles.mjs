// Writes the files that the C# port is tested against (docs/unity/port-conventions.md, section 9):
//
//   dotnet/oracle/engine-hashes.jsonl        the output of bench/engine-hashes.mjs (20 seeds, 335 hashes each)
//   dotnet/oracle/engine-match-hashes.jsonl  the output of bench/engine-match-hashes.mjs (20 matches)
//   dotnet/oracle/engine-match-resources.jsonl  the match of seed 4 with the setting "Resources per deposit" at 25%
//   dotnet/oracle/unit/cases.txt             inputs and results of small pure functions
//   dotnet/oracle/trace/scenario-seed1.txt   the world hash after every tick of the scenario of seed 1
//   dotnet/oracle/trace/match-seed4.txt      the world hash after every tick of the match of seed 4
//
//   node tools/port/write-oracles.mjs           writes the files
//   node tools/port/write-oracles.mjs --check   fails when a file on disk differs from what the code gives now
//
// It reads the TypeScript sources directly, so it needs no build.
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createAiPlayer } from '../../src/ai/index.ts';
import { createAiRandom, nextUint32, randomBelow } from '../../src/ai/random.ts';
import { parseMapFile } from '../../src/match/map-file.ts';
import { aiSeed, createMatch, oraclePairing } from '../../src/match/match.ts';
import { collectHashes } from '../../src/scenario/hash-sequence.ts';
import { buildScenario, startScenario } from '../../src/scenario/index.ts';
import { createRandom } from '../../src/scenario/random.ts';
import { axisStep } from '../../src/sim/directions.ts';
import { hashWorld, step } from '../../src/sim/index.ts';
import { angleOf, distSq, divTrunc, isqrt, isqrtSmall } from '../../src/sim/intmath.ts';
import { nextRandom, seedRandom } from '../../src/sim/random.ts';
import { axisTile, isFarPoint, isFarTile } from '../../src/sim/symmetry.ts';

const root = fileURLToPath(new URL('../..', import.meta.url));
const check = process.argv.includes('--check');

// The same numbers as the two bench scripts.
const SEEDS = 20;
const UNITS_PER_SIDE = 250;
const SCENARIO_TICKS = 10_020;
// 60 minutes of game time (30 before slice 9: with the rank powers a watched match can run past 30 minutes).
const MATCH_MAX_TICKS = 108_000;
const MATCH_HASH_INTERVAL_TICKS = 300;
// First 12 hex digits of the SHA-256 of the two outputs (docs/handoff.md, section 4). Both changed on
// purpose with milestone-1 slice 2 (the 5 x 5 damage table and target flags; they were 6c4ba2a8afb6
// and ec54a2639667): docs/unity/round-log.md, "Slice 2". The match hashes changed again on purpose with
// slice 3 (four factions; each seed plays the pairing of oraclePairing; was 96dc69fff34f): "Slice 3".
// And with slice 4 (power grid and defences; was 063cf95d0227): "Slice 4". And with slice 5 (capture
// points; was a6dd9af3f327): "Slice 5". And with slice 6 (tech buildings, upgrades and income
// buildings; was fb52e32e9d53): "Slice 6". And with slice 7 (veterancy; was 9e25bdde2d04): "Slice 7". And
// with slice 10 (superweapons and the Iraq Forward Post; was c226bdbbace6): "Slice 10". And with slice 8
// (aircraft and anti-air; was c693e6d3c58c): "Slice 8". And with slice 11 (the balance pass: new numbers in the
// faction data, the AI search past an empty enemy start and the mirrored Siege Cannon offsets; was 6587090e92ae):
// "Balance pass". And with the AI habits (regroup, defend, rebuild, a later first attack, and faction numbers re-tuned;
// was 5bf497712dab): "AI habits". And with slice 9 (player rank and the 16 rank powers, bought and cast by the
// computer player; the matches now run up to 60 minutes, was 30; was 800290506529): "Slice 9".
const EXPECTED_SHA = { 'engine-hashes.jsonl': 'cda4701011d1', 'engine-match-hashes.jsonl': 'fc278a706561' };

const mapJson = JSON.parse(readFileSync(join(root, 'maps/spike-crossing/map.json'), 'utf8'));

function engineHashes() {
  let text = '';
  for (let seed = 1; seed <= SEEDS; seed++) {
    const hashes = collectHashes(startScenario(buildScenario({ seed, unitsPerSide: UNITS_PER_SIDE })), SCENARIO_TICKS);
    text += JSON.stringify({ seed, unitsPerSide: UNITS_PER_SIDE, ticks: SCENARIO_TICKS, hashes }) + '\n';
  }
  return text;
}

function engineMatchHashes() {
  let text = '';
  for (let seed = 1; seed <= SEEDS; seed++) {
    const match = createMatch({ seed, map: parseMapFile(mapJson), maxTicks: MATCH_MAX_TICKS, factions: oraclePairing(seed) }, createAiPlayer);
    const hashes = [];
    while (!match.over) {
      match.step();
      if (match.world.tick % MATCH_HASH_INTERVAL_TICKS === 0) hashes.push(hashWorld(match.world));
    }
    const { winner, reason, ticks, finalHash } = match.result();
    text += JSON.stringify({ seed, winner, reason, ticks, finalHash, hashes }) + '\n';
  }
  return text;
}

/** The parity check of a non-default match setting: the same line form plus resourcePercent. */
const RESOURCE_PARITY = [{ seed: 4, resourcePercent: 25 }];

function engineMatchResources() {
  let text = '';
  for (const { seed, resourcePercent } of RESOURCE_PARITY) {
    const match = createMatch({ seed, map: parseMapFile(mapJson), maxTicks: MATCH_MAX_TICKS, resourcePercent, factions: oraclePairing(seed) }, createAiPlayer);
    const hashes = [];
    while (!match.over) {
      match.step();
      if (match.world.tick % MATCH_HASH_INTERVAL_TICKS === 0) hashes.push(hashWorld(match.world));
    }
    const { winner, reason, ticks, finalHash } = match.result();
    text += JSON.stringify({ seed, resourcePercent, winner, reason, ticks, finalHash, hashes }) + '\n';
  }
  return text;
}

/** The world hash at tick 0 and after every tick, one per line. */
function scenarioTrace(seed) {
  const world = startScenario(buildScenario({ seed, unitsPerSide: UNITS_PER_SIDE }));
  const lines = [hashWorld(world)];
  for (let tick = 1; tick <= SCENARIO_TICKS; tick++) {
    step(world);
    lines.push(hashWorld(world));
  }
  return lines.join('\n') + '\n';
}

function matchTrace(seed) {
  const match = createMatch({ seed, map: parseMapFile(mapJson), maxTicks: MATCH_MAX_TICKS, factions: oraclePairing(seed) }, createAiPlayer);
  const lines = [hashWorld(match.world)];
  while (!match.over) {
    match.step();
    lines.push(hashWorld(match.world));
  }
  return lines.join('\n') + '\n';
}

/** Sample inputs come from a fixed counter-based generator, so the file is the same on every run. */
function sampler() {
  let state = 0x1234abcd;
  const next = () => {
    state = (state + 0x9e3779b9) >>> 0;
    let z = state;
    z = Math.imul(z ^ (z >>> 16), 0x85ebca6b);
    z = Math.imul(z ^ (z >>> 13), 0xc2b2ae35);
    return (z ^ (z >>> 16)) >>> 0;
  };
  return {
    uint32: next,
    int32: () => next() | 0,
    /** A whole number in [0, 2^bits). */
    bits: (bits) => (bits <= 32 ? next() >>> (32 - bits) : (next() >>> (64 - bits)) * 4294967296 + next()),
    below: (bound) => next() % bound,
  };
}

function unitCases() {
  const s = sampler();
  const lines = [];
  const add = (name, args, results) => lines.push(`${name} ${args.join(' ')} => ${[].concat(results).join(' ')}`);
  const bool = (value) => (value ? 1 : 0);

  const edge32 = [0, 1, -1, 2, -2, 0x7fffffff, -0x80000000, 0x7ffffffe, 65535, 65536, -65536, 46341, -46341];
  for (const a of edge32) for (const b of edge32) add('imul', [a, b], Math.imul(a, b));
  for (let k = 0; k < 200; k++) {
    const a = s.int32();
    const b = s.int32();
    add('imul', [a, b], Math.imul(a, b));
  }
  for (const x of [0, 1, 2, 3, 255, 256, 65535, 65536, 0x7fffffff, 0x80000000, 0xffffffff]) add('clz32', [x], Math.clz32(x));
  for (let k = 0; k < 64; k++) {
    const x = s.uint32() >>> s.below(32);
    add('clz32', [x], Math.clz32(x));
  }
  const wide = [0, 1, -1, 2147483647, 2147483648, -2147483648, -2147483649, 4294967295, 4294967296, 4294967297, 2 ** 52, -(2 ** 52), 2 ** 53 - 1];
  for (const x of wide) {
    add('toInt32', [x], x | 0);
    add('toUint32', [x], x >>> 0);
  }
  for (let k = 0; k < 100; k++) {
    const x = s.bits(52) * (s.below(2) === 0 ? 1 : -1);
    add('toInt32', [x], x | 0);
    add('toUint32', [x], x >>> 0);
  }
  for (const a of [0, 1, -1, 7, -7, 8, -8, 1023, -1023, 1024, -1024, 2 ** 40, -(2 ** 40)]) {
    for (const b of [1, -1, 2, -2, 3, -3, 1024, -1024]) add('floorDiv', [a, b], Math.floor(a / b));
  }
  for (const n of [0, 1, 2, 3, 4, 15, 16, 17, 2 ** 31 - 1, 2 ** 31, 2 ** 32 - 1, 2 ** 32, 2 ** 32 + 1, 2 ** 50, 2 ** 52 - 1, 2 ** 52]) add('isqrt', [n], isqrt(n));
  for (let k = 0; k < 400; k++) {
    const n = s.bits(1 + s.below(52));
    add('isqrt', [n], isqrt(n));
    const root = isqrt(n);
    add('isqrt', [root * root], isqrt(root * root));
    if (root > 0) add('isqrt', [root * root - 1], isqrt(root * root - 1));
  }
  for (const n of [0, 1, 2, 3, 4, 15, 16, 17, 2 ** 31 - 1]) add('isqrtSmall', [n], isqrtSmall(n));
  for (let k = 0; k < 400; k++) {
    const n = s.bits(1 + s.below(31));
    add('isqrtSmall', [n], isqrtSmall(n));
  }
  for (const [dx, dy] of [[1, 0], [0, 1], [-1, 0], [0, -1], [1, 1], [-1, 1], [-1, -1], [1, -1], [1024, 1], [1, 1024], [-1024, -1], [3, 4], [2 ** 43, 1], [1, 2 ** 43], [-(2 ** 43), 2 ** 43]]) {
    add('angleOf', [dx, dy], angleOf(dx, dy));
  }
  for (let k = 0; k < 600; k++) {
    const dx = s.bits(1 + s.below(43)) * (s.below(2) === 0 ? 1 : -1);
    const dy = s.bits(1 + s.below(43)) * (s.below(2) === 0 ? 1 : -1);
    if (dx === 0 && dy === 0) continue;
    add('angleOf', [dx, dy], angleOf(dx, dy));
  }
  for (let k = 0; k < 200; k++) {
    const a = s.bits(1 + s.below(52)) * (s.below(2) === 0 ? 1 : -1);
    const b = (1 + s.bits(1 + s.below(30))) * (s.below(2) === 0 ? 1 : -1);
    add('divTrunc', [a, b], divTrunc(a, b));
  }
  for (let k = 0; k < 100; k++) {
    const p = [s.bits(22), s.bits(22), s.bits(22), s.bits(22)];
    add('distSq', p, distSq(p[0], p[1], p[2], p[3]));
  }
  for (const seed of [0, 1, 2, 3, 4, 20, 255, 65536, 0x7fffffff, 0x80000000, 0xffffffff]) add('seedRandom', [seed], seedRandom(seed));
  for (let k = 0; k < 100; k++) {
    const seed = s.uint32();
    add('seedRandom', [seed], seedRandom(seed));
  }
  for (let k = 0; k < 200; k++) {
    const owner = { random: s.uint32() };
    const before = owner.random;
    const value = nextRandom(owner);
    add('nextRandom', [before], [owner.random, value]);
  }
  for (const tiles of [1, 2, 3, 64, 128]) {
    for (const otherTiles of [1, 64, 128]) {
      for (let k = 0; k < 12; k++) {
        const p = k < 6 ? s.below(tiles * 1024) : s.below(tiles + 1) * 1024 === tiles * 1024 ? (tiles * 1024) >> 1 : s.below(tiles) * 1024;
        const other = k % 2 === 0 ? s.below(otherTiles * 1024) : (otherTiles * 1024) >> 1;
        add('axisTile', [p, tiles, other, otherTiles], axisTile(p, tiles, other, otherTiles));
      }
    }
  }
  for (const [tile, count] of [[0, 1], [0, 2], [1, 2], [5, 10], [4, 10], [8191, 16384], [8192, 16384]]) add('isFarTile', [tile, count], bool(isFarTile(tile, count)));
  for (let k = 0; k < 60; k++) {
    const width = 1 + s.below(128);
    const height = 1 + s.below(128);
    const x = k % 3 === 0 ? (width * 1024) >> 1 : s.below(width * 1024);
    const y = k % 2 === 0 ? (height * 1024) >> 1 : s.below(height * 1024);
    add('isFarPoint', [x, y, width, height], bool(isFarPoint(x, y, width, height)));
  }
  for (let direction = 0; direction < 8; direction++) {
    for (const distance of [0, 1, 2, 96, 511, 512, 1024, 16384]) add('axisStep', [direction, distance], axisStep(direction, distance));
  }
  for (let k = 0; k < 100; k++) {
    const random = createAiRandom(s.uint32());
    const before = random.state;
    const value = nextUint32(random);
    add('aiNextUint32', [before], [random.state, value]);
  }
  for (const bound of [1, 2, 3, 7, 100, 1024, 0x200000]) {
    for (let k = 0; k < 20; k++) {
      const random = createAiRandom(s.uint32());
      const before = random.state;
      const value = randomBelow(random, bound);
      add('aiRandomBelow', [before, bound], [random.state, value]);
    }
  }
  for (const seed of [0, 1, 2, 20, 0x7fffffff, 0x80000000, 0xffffffff]) {
    const random = createRandom(seed);
    add('scenarioNextUint32', [seed, 6], Array.from({ length: 6 }, () => random.nextUint32()));
    for (const bound of [1, 2, 10, 1000, 0x7fffffff, 0xffffffff]) {
      const bounded = createRandom(seed);
      add('scenarioNextInt', [seed, bound, 6], Array.from({ length: 6 }, () => bounded.nextInt(bound)));
    }
  }
  for (const matchSeed of [0, 1, 2, 3, 4, 20, 0x7fffffff, 0x80000000, 0xffffffff]) {
    for (const player of [0, 1, 2, 7]) add('aiSeed', [matchSeed, player], aiSeed(matchSeed, player));
  }
  return lines.join('\n') + '\n';
}

function sha12(text) {
  return createHash('sha256').update(text).digest('hex').slice(0, 12);
}

const files = [
  ['dotnet/oracle/engine-hashes.jsonl', engineHashes],
  ['dotnet/oracle/engine-match-hashes.jsonl', engineMatchHashes],
  ['dotnet/oracle/engine-match-resources.jsonl', engineMatchResources],
  ['dotnet/oracle/unit/cases.txt', unitCases],
  ['dotnet/oracle/trace/scenario-seed1.txt', () => scenarioTrace(1)],
  ['dotnet/oracle/trace/match-seed4.txt', () => matchTrace(4)],
];

let failed = false;
for (const [relative, make] of files) {
  const text = make();
  const name = relative.split('/').pop();
  if (EXPECTED_SHA[name] !== undefined && sha12(text) !== EXPECTED_SHA[name]) {
    console.error(`${relative}: the SHA-256 starts with ${sha12(text)}, expected ${EXPECTED_SHA[name]}`);
    failed = true;
    continue;
  }
  const path = join(root, relative);
  if (check) {
    const same = existsSync(path) && readFileSync(path, 'utf8') === text;
    console.log(`${same ? 'same   ' : 'DIFFERS'} ${relative}`);
    if (!same) failed = true;
  } else {
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, text);
    console.log(`wrote ${relative}: ${text.length} bytes, ${text.split('\n').length - 1} lines, sha256 ${sha12(text)}`);
  }
}
process.exit(failed ? 1 : 0);
