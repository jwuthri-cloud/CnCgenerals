// Unit veterancy of milestone 1 slice 7 (docs/design/milestone-1.md, section 3.4): XP thresholds,
// each level's bonus in the bonus channel, promotion heal, level skip, kill XP by victim level,
// Soviet hardening and Iraq shared lessons, in hand-made worlds on the match data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MATCH_ARMOR_TABLE, MATCH_FACTIONS, MATCH_UNIT_TYPES, MATCH_UPGRADES, factionIndex, matchTypeIndex } from '../src/data/match-data.ts';
import { FP_ONE, createWorld, entityLevel, entityMaxHp, spawnStructure, spawnUnit, step, updateVision, type World } from '../src/sim/index.ts';
import { completeResearch, damageOf } from '../src/sim/upgrades.ts';
import { gainXp, killXp } from '../src/sim/veterancy.ts';
import { toState } from '../src/sim/world.ts';

const SIDE = 48;
const HALF_TILE = FP_ONE >> 1;
const T = (id: string) => matchTypeIndex(id);
const costOf = (id: string) => MATCH_UNIT_TYPES[T(id)].build!.cost;

function world(factions: string[]): World {
  return createWorld({
    seed: 5,
    map: { width: SIDE, height: SIDE, passable: new Uint8Array(SIDE * SIDE).fill(1) },
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: factions.map((_, p) => p),
    startCredits: 0,
    factions: MATCH_FACTIONS.map((faction) => faction.mechanisms),
    playerFactions: factions.map(factionIndex),
    upgrades: MATCH_UPGRADES,
  });
}

function at(w: World, id: string, owner: number, tileX: number, tileY: number): number {
  return spawnUnit(w, T(id), owner, tileX * FP_ONE + HALF_TILE, tileY * FP_ONE + HALF_TILE);
}

function steps(w: World, count: number): void {
  for (let k = 0; k < count; k++) step(w);
}

test('levels Seasoned, Proven and Ace at 1x, 3x and 6x the unit cost in XP', () => {
  const w = world(['usa', 'usa']);
  const tank = at(w, 'usa_strike_tank', 0, 10, 10);
  const cost = costOf('usa_strike_tank');
  const cases: [number, number][] = [[0, 0], [cost - 1, 0], [cost, 1], [3 * cost - 1, 1], [3 * cost, 2], [6 * cost - 1, 2], [6 * cost, 3], [100 * cost, 3]];
  for (const [xp, level] of cases) {
    w.xp[tank] = xp;
    assert.equal(entityLevel(w, tank), level, `${xp} XP`);
  }
});

test('each level adds 15% max HP and 12% damage in the bonus channel, with upgrades', () => {
  const w = world(['usa', 'usa']);
  const tank = at(w, 'usa_strike_tank', 0, 10, 10); // 480 HP, 75 damage
  const state = toState(w);
  const cost = costOf('usa_strike_tank');
  const xpFor = [0, cost, 3 * cost, 6 * cost];
  const hp = [480, 552, 624, 696];
  const damage = [75, 84, 93, 102];
  for (let level = 0; level <= 3; level++) {
    w.xp[tank] = xpFor[level];
    assert.equal(entityMaxHp(w, tank), hp[level], `max HP at level ${level}`);
    assert.equal(damageOf(state, tank), damage[level], `damage at level ${level}`);
  }
  // Reactive Plating (+15% HP) and Precision Munitions (+12% rocket damage; the tank's cannon is not a rocket).
  completeResearch(state, 0, MATCH_UPGRADES.findIndex((u) => u.id === 'usa_reactive_plating'));
  w.xp[tank] = cost;
  assert.equal(entityMaxHp(w, tank), 480 * (100 + 15 + 15) / 100, 'the upgrade and level 1 add up: +30%');
});

test('a promotion keeps the health ratio and heals 25% of the new max HP', () => {
  const w = world(['usa', 'usa']);
  const tank = at(w, 'usa_strike_tank', 0, 10, 10);
  const state = toState(w);
  w.hp[tank] = 240; // half of 480
  gainXp(state, tank, costOf('usa_strike_tank') - 1);
  assert.equal(w.hp[tank], 240, 'no promotion, no heal');
  gainXp(state, tank, 1);
  assert.equal(entityLevel(w, tank), 1);
  assert.equal(w.hp[tank], 276 + 138, 'half of 552, plus 25% of 552');
  w.hp[tank] = 550;
  gainXp(state, tank, 2 * costOf('usa_strike_tank'));
  assert.equal(w.hp[tank], 624, 'the heal stops at the new max HP');
});

test('one kill can skip a level; the heal counts each level gained', () => {
  const w = world(['usa', 'usa']);
  const rifleman = at(w, 'usa_rifleman', 0, 10, 10); // 100 HP, cost 120
  const state = toState(w);
  w.hp[rifleman] = 10;
  gainXp(state, rifleman, 3 * 120);
  assert.equal(entityLevel(w, rifleman), 2, 'from 0 straight to Proven');
  assert.equal(w.hp[rifleman], 13 + 65, '10% of 130, plus 2 x 25% of 130');
});

test('kill XP is the victim cost times (100 + 50 x its level) / 100, to the killing unit; nothing under construction', () => {
  const w = world(['usa', 'usa']);
  const state = toState(w);
  const victim = at(w, 'usa_rifleman', 1, 20, 20);
  assert.equal(killXp(state, victim), 120);
  w.xp[victim] = 3 * 120;
  assert.equal(killXp(state, victim), 240, 'a Proven victim is worth double');
  w.xp[victim] = 6 * 120;
  assert.equal(killXp(state, victim), 300);
  const site = spawnStructure(w, T('usa_training_ground'), 1, 30, 30);
  assert.equal(killXp(state, site), costOf('usa_training_ground'), 'a structure gives its cost');
  w.constructionLeft[site] = 10;
  assert.equal(killXp(state, site), 0);

  const killer = at(w, 'usa_strike_tank', 0, 10, 10);
  const target = at(w, 'usa_strike_tank', 1, 14, 10);
  w.xp[target] = costOf('usa_strike_tank'); // Seasoned: 1500 XP to its killer
  w.hp[target] = 1;
  updateVision(w);
  steps(w, 20);
  assert.equal(w.alive[target], 0);
  assert.equal(w.xp[killer], 1500);
  assert.equal(entityLevel(w, killer), 1);
});

test('Soviet hardening: XP = damage survived x cost / (2 x max HP), per hit; other factions gain none', () => {
  for (const faction of ['soviet', 'usa']) {
    const w = world([faction, 'usa']);
    // A truck that hits only aircraft, so it never takes a kill itself.
    const truck = at(w, 'iraq_air_defence_truck', 0, 10, 10); // 230 HP, cost 650, light armour
    at(w, 'usa_rifleman', 1, 13, 10); // 12 bullet x 50% = 6 per hit
    updateVision(w);
    steps(w, 200);
    const hits = (230 - w.hp[truck]) / 6;
    assert.ok(w.alive[truck] === 1 && hits >= 5, `${faction}: the truck took ${hits} hits and lives`);
    assert.equal(w.xp[truck], faction === 'soviet' ? hits * Math.trunc((6 * 650 * 50) / (100 * 230)) : 0, faction);
  }
});

test('Iraq shared lessons pass on 25% of a levelled victim\'s kill XP, never twice', () => {
  const w = world(['iraq', 'usa']);
  const killer = at(w, 'iraq_patrol_soldier', 0, 10, 10);
  const near = at(w, 'iraq_air_defence_truck', 0, 13, 12);
  const victim = at(w, 'usa_rifleman', 1, 13, 10);
  w.xp[victim] = 120; // Seasoned: 180 kill XP
  w.hp[victim] = 1;
  updateVision(w);
  steps(w, 20);
  assert.equal(w.alive[victim], 0);
  assert.equal(w.xp[killer], 180);
  assert.equal(w.xp[near], 45);
});
