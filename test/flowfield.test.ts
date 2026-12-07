import { test } from 'node:test';
import assert from 'node:assert/strict';
import { FLOW_CACHE_SIZE } from '../src/sim/constants.ts';
import { acquireField, addFieldRef, createFlowCache, resolveGoalTile } from '../src/sim/flowfield.ts';
import { blockTile, openMap } from './helpers/tiny-world.ts';

const DIRECTION_MINUS_X = 4;

test('flow costs are 10 per straight step and 14 per diagonal step', () => {
  const map = openMap(8, 8);
  const cache = createFlowCache(map);
  acquireField(cache, 0);
  const costAt = (x: number, y: number): number => cache.cost[y * map.width + x];
  assert.equal(costAt(3, 0), 30);
  assert.equal(costAt(3, 3), 42);
  assert.equal(costAt(3, 1), 34);
  assert.equal(costAt(7, 2), 78);
});

test('a flow direction never cuts the corner of a blocked tile', () => {
  const map = openMap(8, 8);
  blockTile(map, 1, 0);
  const cache = createFlowCache(map);
  const slot = acquireField(cache, 0);
  // The diagonal from (1, 1) to the goal (0, 0) would pass the corner of the blocked (1, 0).
  assert.equal(cache.directions[slot][1 * map.width + 1], DIRECTION_MINUS_X);
});

test('an impassable goal resolves to the nearest passable tile by rings, ties to the lowest index', () => {
  const map = openMap(9, 9);
  for (let y = 3; y <= 5; y++) {
    for (let x = 3; x <= 5; x++) blockTile(map, x, y);
  }
  assert.equal(resolveGoalTile(map, 4 * 9 + 4), 2 * 9 + 2);
  blockTile(map, 2, 2);
  assert.equal(resolveGoalTile(map, 4 * 9 + 4), 2 * 9 + 3);
  assert.equal(resolveGoalTile(map, 0), 0, 'a passable goal is kept');
});

/** A cache on a map with enough tiles for FLOW_CACHE_SIZE + 1 distinct goals. */
function filledCache(): ReturnType<typeof createFlowCache> {
  const cache = createFlowCache(openMap(16, 16));
  for (let goal = 0; goal < FLOW_CACHE_SIZE; goal++) assert.equal(acquireField(cache, goal), goal);
  return cache;
}

test('the flow cache evicts the least recently used field that no unit uses', () => {
  const cache = filledCache();
  assert.equal(acquireField(cache, 0), 0, 'a cached field is reused');
  const slot = acquireField(cache, FLOW_CACHE_SIZE);
  assert.equal(slot, 1, 'goal 1 is now the least recently used field');
  assert.equal(cache.goalTiles.length, FLOW_CACHE_SIZE);
  assert.ok(cache.goalTiles.includes(0), 'the recently used goal 0 stays');
  assert.ok(!cache.goalTiles.includes(1));
});

test('the flow cache skips fields in use and grows only when every field is in use', () => {
  const cache = filledCache();
  addFieldRef(cache, 0);
  assert.equal(acquireField(cache, FLOW_CACHE_SIZE), 1, 'goal 0 is in use, so goal 1 is evicted');
  for (let slot = 0; slot < FLOW_CACHE_SIZE; slot++) {
    if (slot !== 0) addFieldRef(cache, slot);
  }
  assert.equal(acquireField(cache, FLOW_CACHE_SIZE + 1), FLOW_CACHE_SIZE, 'a new slot is added');
  assert.equal(cache.goalTiles.length, FLOW_CACHE_SIZE + 1);
});
