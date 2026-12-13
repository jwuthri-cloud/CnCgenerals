// Match stats for the slice 8 round (aircraft): AI against AI over the 16 pairings on spike-crossing.
//   node tools/air-stats.mjs [seeds=10] [first-faction ...]
// Prints per match: factions, winner, reason, minutes, and per side the aircraft built and lost; then the
// match-length median and range, wins per faction outside the mirrors, and aircraft built and lost per faction.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createAiPlayer } from '../src/ai/index.ts';
import { FACTION_IDS, MATCH_UNIT_TYPES } from '../src/data/match-data.ts';
import { parseMapFile } from '../src/match/map-file.ts';
import { createMatch } from '../src/match/match.ts';
import { entitySerials } from '../src/sim/index.ts';

const root = join(import.meta.dirname, '..');
const map = parseMapFile(JSON.parse(readFileSync(join(root, 'maps', 'spike-crossing', 'map.json'), 'utf8')));
const seeds = Number(process.argv[2] ?? 10);
const firsts = process.argv.length > 3 ? process.argv.slice(3) : FACTION_IDS;
const isAir = MATCH_UNIT_TYPES.map((t) => t.air !== undefined);
const lengths = [];
const wins = Object.fromEntries(FACTION_IDS.map((f) => [f, 0]));
const built = Object.fromEntries(FACTION_IDS.map((f) => [f, 0]));
const lost = Object.fromEntries(FACTION_IDS.map((f) => [f, 0]));
const byType = {};
for (const first of firsts) {
  for (const second of FACTION_IDS) {
    for (let seed = 1; seed <= seeds; seed++) {
      const factions = [first, second];
      const match = createMatch({ seed, map, maxTicks: 54_000, factions }, createAiPlayer);
      const w = match.world;
      const seen = new Map();
      const counts = [{ built: 0, lost: 0 }, { built: 0, lost: 0 }];
      while (!match.over) {
        match.step();
        const serials = entitySerials(w);
        for (const [key, owner] of seen) {
          const i = Math.floor(key / 2 ** 32);
          if (w.alive[i] !== 1 || serials[i] !== key % 2 ** 32) {
            counts[owner].lost += 1;
            seen.delete(key);
          }
        }
        for (let i = 0; i < w.highWater; i++) {
          if (w.alive[i] !== 1 || !isAir[w.typeIndex[i]]) continue;
          const key = i * 2 ** 32 + serials[i];
          if (!seen.has(key)) {
            seen.set(key, w.owner[i]);
            counts[w.owner[i]].built += 1;
            const id = MATCH_UNIT_TYPES[w.typeIndex[i]].id;
            byType[id] = (byType[id] ?? 0) + 1;
          }
        }
      }
      const r = match.result();
      const minutes = r.ticks / 1800;
      lengths.push(minutes);
      if (first !== second && r.winner !== null) wins[factions[r.winner]] += 1;
      for (let p = 0; p < 2; p++) {
        built[factions[p]] += counts[p].built;
        lost[factions[p]] += counts[p].lost;
      }
      console.log(`${first} v ${second} seed ${seed}: winner ${r.winner} ${r.reason} ${minutes.toFixed(1)} min; air built ${counts[0].built}/${counts[1].built} lost ${counts[0].lost}/${counts[1].lost}`);
    }
  }
}
lengths.sort((a, b) => a - b);
const median = lengths.length % 2 === 1 ? lengths[(lengths.length - 1) / 2] : (lengths[lengths.length / 2 - 1] + lengths[lengths.length / 2]) / 2;
console.log(`matches ${lengths.length}; median ${median.toFixed(1)} min (${lengths[0].toFixed(1)} to ${lengths.at(-1).toFixed(1)})`);
console.log('wins outside mirrors', JSON.stringify(wins));
console.log('aircraft built', JSON.stringify(built));
console.log('aircraft lost', JSON.stringify(lost));
console.log('by type', JSON.stringify(byType));
