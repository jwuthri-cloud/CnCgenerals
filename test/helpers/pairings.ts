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
// 30 minutes of game time: a match that runs this long has stalled.
const MAX_TICKS = 54_000;

export function pairingTests(first: string): void {
  for (const second of FACTION_IDS) {
    test(`${first} against ${second}: ${SEEDS} seeds end by elimination`, () => {
      for (let seed = 1; seed <= SEEDS; seed++) {
        const result = runMatch({ seed, map: MAP, maxTicks: MAX_TICKS, factions: [first, second] }, createAiPlayer);
        assert.equal(result.reason, 'elimination', `seed ${seed} ended by ${result.reason} at tick ${result.ticks}`);
      }
    });
  }
}
