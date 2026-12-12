// The match setting "Resources per deposit" (src/match/setup.ts): validation and integer scaling.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { createAiPlayer } from '../src/ai/index.ts';
import { parseMapFile } from '../src/match/map-file.ts';
import { createMatch, oraclePairing, runMatch } from '../src/match/match.ts';
import { RESOURCE_PERCENT_DEFAULT, scaleResources } from '../src/match/setup.ts';

const MAP = parseMapFile(JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8')));
const NODES = [
  { tileX: 1, tileY: 2, amount: 12_000 },
  { tileX: 3, tileY: 4, amount: 20_000 },
  { tileX: 5, tileY: 6, amount: 7 },
];

test('scaling keeps the near/middle ratio, rounds down and keeps at least 1', () => {
  assert.deepEqual(scaleResources(NODES, 50).map((n) => n.amount), [6_000, 10_000, 3]);
  assert.deepEqual(scaleResources(NODES, 10).map((n) => n.amount), [1_200, 2_000, 1]);
  assert.deepEqual(scaleResources(NODES, 400).map((n) => n.amount), [48_000, 80_000, 28]);
  assert.deepEqual(scaleResources(NODES, 100), NODES);
  assert.equal(scaleResources([{ tileX: 0, tileY: 0, amount: 1_000_000_000 }], 400)[0].amount, 1_000_000_000);
});

test('the setting is validated at the setup boundary', () => {
  for (const bad of [9, 401, 50.5, -1, Number.NaN]) {
    assert.throws(() => scaleResources(NODES, bad), /resources per deposit/);
    assert.throws(() => createMatch({ seed: 1, map: MAP, maxTicks: 10, resourcePercent: bad }, createAiPlayer), /resources per deposit/);
  }
});

test('the default is the map: same world as without the setting', () => {
  const plain = createMatch({ seed: 4, map: MAP, maxTicks: 10 }, createAiPlayer).world;
  const set = createMatch({ seed: 4, map: MAP, maxTicks: 10, resourcePercent: RESOURCE_PERCENT_DEFAULT }, createAiPlayer).world;
  assert.deepEqual([...set.resourceAmount], [...plain.resourceAmount]);
  const low = createMatch({ seed: 4, map: MAP, maxTicks: 10, resourcePercent: 50 }, createAiPlayer).world;
  assert.deepEqual([...low.resourceAmount], MAP.resources.map((n) => Math.floor(n.amount / 2)));
});

test('the parity match (dotnet/oracle/engine-match-resources.jsonl) still gives its result', () => {
  const lines = readFileSync(join(import.meta.dirname, '..', 'dotnet', 'oracle', 'engine-match-resources.jsonl'), 'utf8').trim().split('\n');
  const { seed, resourcePercent, winner, reason, ticks, finalHash } = JSON.parse(lines[0]);
  const result = runMatch({ seed, map: MAP, maxTicks: 54_000, resourcePercent, factions: oraclePairing(seed) }, createAiPlayer);
  assert.deepEqual({ winner: result.winner, reason: result.reason, ticks: result.ticks, finalHash: result.finalHash }, { winner, reason, ticks, finalHash });
});
