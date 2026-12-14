// Prints, for seeds 1 to 20, the result of a full match between two computer players on maps/spike-crossing
// and the world hash every 300 ticks, one JSON line per seed. For comparing JavaScript engines outside a
// browser: the rules, the economy and the computer player must give the same match on every engine. Each seed
// plays the faction pairing of oraclePairing (src/match/match.ts), so the 20 matches cover all 16 pairings.
// Plain JavaScript that reads the built code in dist/ (run "node tools/build.mjs" first).
//
//   node bench/engine-match-hashes.mjs > results/engine-match-hashes-node.jsonl
//   /System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc -m bench/engine-match-hashes.mjs > results/engine-match-hashes-jsc.jsonl
//   deno run --allow-read bench/engine-match-hashes.mjs > results/engine-match-hashes-deno.jsonl
//   cmp results/engine-match-hashes-node.jsonl results/engine-match-hashes-jsc.jsonl
import mapJson from '../maps/spike-crossing/map.json' with { type: 'json' };
import { createAiPlayer } from '../dist/src/ai/index.js';
import { parseMapFile } from '../dist/src/match/map-file.js';
import { createMatch, oraclePairing } from '../dist/src/match/match.js';
import { hashWorld } from '../dist/src/sim/index.js';

const SEEDS = 20;
// 60 minutes of game time (30 before slice 9: the watched match of seed 4 now runs 52 minutes).
const MAX_TICKS = 108_000;
const HASH_INTERVAL_TICKS = 300;

// The jsc shell has no atob (a web API, not part of the language); the map loader needs it for base64.
if (typeof atob !== 'function') {
  const ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
  globalThis.atob = (text) => {
    let bits = 0;
    let bitCount = 0;
    let bytes = '';
    for (const character of text) {
      if (character === '=') break;
      const value = ALPHABET.indexOf(character);
      if (value < 0) throw new Error(`atob: bad base64 character "${character}"`);
      bits = (bits << 6) | value;
      bitCount += 6;
      if (bitCount >= 8) {
        bitCount -= 8;
        bytes += String.fromCharCode((bits >> bitCount) & 0xff);
      }
    }
    return bytes;
  };
}

// `print` is the output function of the jsc shell; Node and Deno have console.log.
const writeLine = typeof print === 'function' ? print : console.log;

for (let seed = 1; seed <= SEEDS; seed++) {
  const match = createMatch({ seed, map: parseMapFile(mapJson), maxTicks: MAX_TICKS, factions: oraclePairing(seed) }, createAiPlayer);
  const hashes = [];
  while (!match.over) {
    match.step();
    if (match.world.tick % HASH_INTERVAL_TICKS === 0) hashes.push(hashWorld(match.world));
  }
  const { winner, reason, ticks, finalHash } = match.result();
  writeLine(JSON.stringify({ seed, winner, reason, ticks, finalHash, hashes }));
}
