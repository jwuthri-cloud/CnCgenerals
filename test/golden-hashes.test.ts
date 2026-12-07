import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { buildScenario, startScenario } from '../src/scenario/index.ts';
import { collectHashes } from '../src/scenario/hash-sequence.ts';

type Golden = { seed: number; unitsPerSide: number; ticks: number; hashes: number[] };

// Written by `node bench/golden-hashes.ts --seed 1`. Any change to a simulation rule changes
// these hashes; regenerate the file only for an intended rule change, and say so in review.
const GOLDEN_PATH = join(import.meta.dirname, 'fixtures', 'golden-hashes-seed1.json');

test('the seed 1 scenario reproduces the checked-in golden hash sequence', () => {
  const golden = JSON.parse(readFileSync(GOLDEN_PATH, 'utf8')) as Golden;
  const world = startScenario(buildScenario({ seed: golden.seed, unitsPerSide: golden.unitsPerSide }));
  const hashes = collectHashes(world, golden.ticks);
  const firstDifference = hashes.findIndex((hash, k) => hash !== golden.hashes[k]);
  assert.equal(firstDifference, -1, `first difference at hash ${firstDifference} (tick ${firstDifference * 30})`);
  assert.equal(hashes.length, golden.hashes.length);
});
