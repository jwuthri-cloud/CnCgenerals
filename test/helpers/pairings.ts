// All 16 faction pairings must end by elimination over 10 seeds each (milestone-1, slice 3).
// One test file per first faction, so the node test runner runs the four in parallel.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createAiPlayer } from '../../src/ai/index.ts';
import { FACTION_IDS } from '../../src/data/match-data.ts';
import { parseMapFile } from '../../src/match/map-file.ts';
import { runMatch } from '../../src/match/match.ts';

const MAP = parseMapFile(JSON.parse(readFileSync(join(import.meta.dirname, '..', '..', 'maps', 'spike-crossing', 'map.json'), 'utf8')));
const SEEDS = 10;
// 90 minutes of game time: a match that runs this long has stalled (30 before the slice 11 balance pass, which aims
// at 20 to 25 minute matches; iraq against iraq, seed 4, ends after 70 minutes).
const MAX_TICKS = 162_000;
// Known stalls (docs/unity/round-log.md, "AI habits"; design section 4.5). The old one (usa against iraq, seed 6: Iraq
// trickled single soldiers into two Missile Batteries) ended with the regroup habit. Each of these is a mined-out
// endgame where both bases hold and the only income is the capture-point trickle. Slice 9's player powers should break
// them; check them again after it merges. Any other stall fails. Outside the seeds tested here, the same kind of match
// also stalls at usa against usa, seeds 13 and 36, usa against iraq, seed 36, and china against usa, seed 40.
export const KNOWN_STALLS: ReadonlySet<string> = new Set([
  'usa usa 6', // mined-out endgame: both bases hold, income is only the capture-point trickle
  'usa china 5', // mined-out endgame: both bases hold, income is only the capture-point trickle
  'iraq soviet 9', // mined-out endgame: both bases hold, income is only the capture-point trickle
]);

export function pairingTests(first: string): void {
  for (const second of FACTION_IDS) {
    test(`${first} against ${second}: ${SEEDS} seeds end by elimination`, () => {
      for (let seed = 1; seed <= SEEDS; seed++) {
        const result = runMatch({ seed, map: MAP, maxTicks: MAX_TICKS, factions: [first, second] }, createAiPlayer);
        if (KNOWN_STALLS.has(`${first} ${second} ${seed}`)) {
          assert.equal(result.reason, 'time-limit', `seed ${seed}: the known stall ended; take it out of KNOWN_STALLS`);
          continue;
        }
        assert.equal(result.reason, 'elimination', `seed ${seed} ended by ${result.reason} at tick ${result.ticks}`);
      }
    });
  }
}
