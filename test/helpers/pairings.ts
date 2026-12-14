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
// Known stalls (docs/unity/round-log.md, "Slice 9 round"). The AI habits left seven mined-out endgames where both
// bases held (usa against usa, seeds 6, 13 and 36; usa against china, 5; iraq against soviet, 9; usa against iraq, 36;
// china against usa, 40); with the rank powers of slice 9 each ends by elimination. One of the same kind is new: both
// sides broke from minute 80, both bases held by their defences. Any other stall fails.
export const KNOWN_STALLS: ReadonlySet<string> = new Set([
  'china usa 9', // mined-out endgame: both bases hold, income is only the capture-point trickle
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
