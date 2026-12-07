import { test } from 'node:test';
import assert from 'node:assert/strict';
import { nextRandom, seedRandom } from '../src/sim/random.ts';

function draw(seed: number, count: number): number[] {
  const owner = { random: seedRandom(seed) };
  return Array.from({ length: count }, () => nextRandom(owner));
}

test('the random stream gives the same unsigned 32-bit sequence for the same seed', () => {
  const values = draw(7, 1000);
  assert.deepEqual(draw(7, 1000), values);
  assert.ok(values.every((v) => Number.isInteger(v) && v >= 0 && v <= 0xffffffff));
  assert.ok(new Set(values).size > 990, 'values do not repeat in a short run');
  assert.notDeepEqual(draw(8, 4), values.slice(0, 4), 'a nearby seed gives another sequence');
});

test('the random stream is pinned: these values must not change across engines or edits', () => {
  assert.equal(seedRandom(0), 2_462_723_854);
  assert.deepEqual(draw(0, 4), [2_673_918_951, 1_525_398_398, 1_851_933_717, 1_087_923_286]);
});
