// Income buildings of milestone 1 slice 6 (docs/design/milestone-1.md, section 3.10): Oil Well
// on seeps (USA only, Q23), Coal Mine, Crypto Farm and the Trade Bazaar share.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MATCH_ARMOR_TABLE, MATCH_FACTIONS, MATCH_UNIT_TYPES, factionIndex, matchTypeIndex } from '../src/data/match-data.ts';
import { FP_ONE, buildRefusal, canPlaceStructure, createWorld, powerStatus, spawnStructure, spawnUnit, step, type World } from '../src/sim/index.ts';

const SIDE = 48;
const HALF_TILE = FP_ONE >> 1;
const T = (id: string) => matchTypeIndex(id);
const SEEP = { tileX: 20, tileY: 20 };

function world(factions: string[], credits = 0): World {
  return createWorld({
    seed: 5,
    map: { width: SIDE, height: SIDE, passable: new Uint8Array(SIDE * SIDE).fill(1) },
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: factions.map((_, p) => p),
    startCredits: credits,
    factions: MATCH_FACTIONS.map((faction) => faction.mechanisms),
    playerFactions: factions.map(factionIndex),
    oilSeeps: [SEEP],
  });
}

function steps(w: World, count: number): void {
  for (let k = 0; k < count; k++) step(w);
}

/** Credits player 0 gains over `ticks` ticks. */
function gain(w: World, ticks: number): number {
  const before = w.credits[0];
  steps(w, ticks);
  return w.credits[0] - before;
}

test('Oil Well: only over an oil seep, and nothing else stands on one; a free seep takes a well again', () => {
  const w = world(['usa', 'china'], 20_000);
  spawnStructure(w, T('usa_headquarters'), 0, 12, 12);
  spawnStructure(w, T('china_headquarters'), 1, 26, 18);
  step(w);
  const well = T('usa_oil_well');
  assert.equal(canPlaceStructure(w, 0, well, 14, 20), false, 'no seep under it');
  for (const [x, y] of [[19, 19], [20, 19], [19, 20], [20, 20]]) assert.equal(canPlaceStructure(w, 0, well, x, y), true, `covers the seep at ${x}, ${y}`);
  assert.equal(canPlaceStructure(w, 0, T('usa_fuel_cell_array'), 20, 20), false, 'a seep blocks other structures');
  assert.equal(canPlaceStructure(w, 1, T('china_coal_mine'), 19, 19), false, 'and other factions');
  assert.equal(buildRefusal(w, 1, well, 20, 20), 'not-buildable', 'only USA has the Oil Well');
  const placed = spawnStructure(w, well, 0, 20, 20);
  assert.equal(canPlaceStructure(w, 0, well, 19, 19), false, 'one well per seep');
  w.hp[placed] = 0;
  step(w);
  assert.equal(canPlaceStructure(w, 0, well, 19, 19), true, 'a destroyed well frees its seep');
});

// Slice 11 balance pass: the Oil Well pays 10 (was 20), 15 for USA with Contracts.
test('Oil Well pays USA 15 every 2 s (10 plus Contracts)', () => {
  const w = world(['usa', 'china']);
  spawnStructure(w, T('usa_oil_well'), 0, 20, 20);
  steps(w, 1);
  assert.equal(gain(w, 600), 150);
});

test('Coal Mine pays 15 every 2 s and supplies 20 power', () => {
  const w = world(['china', 'usa']);
  spawnStructure(w, T('china_coal_mine'), 0, 4, 4);
  steps(w, 1);
  assert.equal(powerStatus(w, 0).supply, 20);
  assert.equal(gain(w, 600), 150);
});

test('Crypto Farm pays 10 every 2 s, 2 more per full minute since completion, up to 30', () => {
  const w = world(['soviet', 'usa']);
  spawnStructure(w, T('soviet_crypto_farm'), 0, 4, 4); // complete at tick 0; payments at ticks 0, 60, ...
  assert.equal(gain(w, 1800), 300); // minute 0: 30 payments of 10
  assert.equal(gain(w, 1800), 360); // minute 1: 12 each
  steps(w, 8 * 1800);
  assert.equal(gain(w, 1800), 900); // minute 10 and on: capped at 30
  steps(w, 1800);
  assert.equal(gain(w, 1800), 900);
});

// The bounty is 15% (10% after the slice 11 balance pass, 15% again with the AI habits).
test('Trade Bazaar pays 12 every 2 s and 15% of the cost of each enemy unit Iraq destroys; two do not stack', () => {
  const w = world(['iraq', 'usa']);
  spawnStructure(w, T('iraq_trade_bazaar'), 0, 4, 4);
  spawnStructure(w, T('iraq_trade_bazaar'), 0, 10, 4);
  steps(w, 1);
  assert.equal(gain(w, 600), 2 * 120);
  // A Cavalry Tank kills an enemy Strike Tank (1,000): 150 credits.
  const tank = spawnUnit(w, T('iraq_cavalry_tank'), 0, 20 * FP_ONE + HALF_TILE, 30 * FP_ONE + HALF_TILE);
  const victim = spawnUnit(w, T('usa_strike_tank'), 1, 24 * FP_ONE + HALF_TILE, 30 * FP_ONE + HALF_TILE);
  w.hp[victim] = 1;
  w.hp[tank] = 10_000;
  let before = 0;
  do {
    before = w.credits[0];
    step(w);
  } while (w.alive[victim] === 1);
  // Payments fall on the ticks that start at a multiple of 60 (two bazaars, 24).
  const payment = (w.tick - 1) % 60 === 0 ? 24 : 0;
  assert.equal(w.credits[0] - before - payment, 150);
});

test('income buildings do not count for survival', () => {
  for (const id of ['usa_oil_well', 'china_coal_mine', 'soviet_crypto_farm', 'iraq_trade_bazaar']) {
    assert.equal(MATCH_UNIT_TYPES[T(id)].structure!.survival, false, id);
  }
});
