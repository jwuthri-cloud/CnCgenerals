// The faction mechanisms of milestone 1 slice 3 (docs/design/milestone-1.md, sections 2.1, 3.2,
// 3.4 and 3.9), one test each, in hand-made worlds on the match data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MATCH_ARMOR_TABLE, MATCH_FACTIONS, MATCH_UNIT_TYPES, factionIndex, matchTypeIndex } from '../src/data/match-data.ts';
import {
  FP_ONE,
  buildRefusal,
  createWorld,
  issueCommand,
  spawnStructure,
  spawnUnit,
  step,
  unitCost,
  updateVision,
  type UnitTypeDef,
  type World,
} from '../src/sim/index.ts';
import { toState } from '../src/sim/world.ts';

const SIDE = 48;
const HALF_TILE = FP_ONE >> 1;
const T = (id: string) => matchTypeIndex(id);

/** An open 48 x 48 map, player p on team p with faction factions[p], no credits unless given. */
function world(factions: string[], options: { credits?: number; unitTypes?: readonly UnitTypeDef[]; resources?: { tileX: number; tileY: number; amount: number }[] } = {}): World {
  return createWorld({
    seed: 7,
    map: { width: SIDE, height: SIDE, passable: new Uint8Array(SIDE * SIDE).fill(1) },
    unitTypes: options.unitTypes ?? MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: factions.map((_, p) => p),
    startCredits: options.credits ?? 0,
    resources: options.resources,
    factions: MATCH_FACTIONS.map((faction) => faction.mechanisms),
    playerFactions: factions.map(factionIndex),
  });
}

function at(w: World, id: string, owner: number, tileX: number, tileY: number): number {
  return spawnUnit(w, T(id), owner, tileX * FP_ONE + HALF_TILE, tileY * FP_ONE + HALF_TILE);
}

function steps(w: World, count: number): void {
  for (let k = 0; k < count; k++) step(w);
}

test('China production learning: every 5 units of a type trained cut its cost by 4%, down to -20%', () => {
  const w = world(['china', 'usa'], { credits: 10_000 });
  const hall = spawnStructure(w, T('china_infantry_hall'), 0, 10, 10);
  spawnStructure(w, T('china_grid_station'), 0, 20, 10); // power on: no penalty (the surplus speeds it up)
  const trooper = T('china_rifle_trooper');
  assert.equal(unitCost(w, 0, trooper), 100);
  for (let seq = 0; seq < 5; seq++) issueCommand(w, { tick: 0, player: 0, seq, type: 'train', structure: hall, typeIndex: trooper });
  steps(w, 1);
  assert.equal(w.credits[0], 10_000 - 5 * 100, 'paid at order, at the cost before any unit is trained');
  steps(w, 4 * 120 + 120);
  assert.equal(unitCost(w, 0, trooper), 96, 'five trained: 4% off');
  assert.equal(unitCost(w, 0, T('china_rocket_trooper')), 200, 'learning is per type'); // 220 before the slice 11 balance pass
  const trained = toState(w).trained;
  const types = MATCH_UNIT_TYPES.length;
  trained[trooper] = 14;
  assert.equal(unitCost(w, 0, trooper), 92, 'fourteen: two steps of five');
  trained[trooper] = 25;
  assert.equal(unitCost(w, 0, trooper), 80);
  trained[trooper] = 500;
  assert.equal(unitCost(w, 0, trooper), 80, 'never more than 20% off');
  trained[types + T('usa_rifleman')] = 50;
  assert.equal(unitCost(w, 1, T('usa_rifleman')), 120, 'the USA does not learn');
  issueCommand(w, { tick: w.tick, player: 0, seq: 10, type: 'train', structure: hall, typeIndex: trooper });
  const before = w.credits[0];
  steps(w, 1);
  assert.equal(before - w.credits[0], 80, 'the train command pays the learned cost');
});

test('Soviet field repair: out of combat for 5 s, +2% of max hit points per second, up to 50%', () => {
  const w = world(['soviet', 'usa']);
  const rifleman = at(w, 'soviet_motor_rifleman', 0, 10, 10); // 120 hit points
  const usa = at(w, 'usa_rifleman', 1, 40, 40);
  w.hp[rifleman] = 10;
  w.hp[usa] = 10;
  steps(w, 150);
  assert.equal(w.hp[rifleman], 10, 'nothing before 150 calm ticks');
  steps(w, 1); // tick 150
  assert.equal(w.hp[rifleman], 12);
  steps(w, 30); // tick 180
  assert.equal(w.hp[rifleman], 14);
  w.hp[rifleman] = 59;
  steps(w, 30);
  assert.equal(w.hp[rifleman], 60, 'capped at 50%');
  steps(w, 90);
  assert.equal(w.hp[rifleman], 60);
  w.hp[rifleman] = 30;
  toState(w).lastCombatTick[rifleman] = w.tick; // as if it was just hit
  steps(w, 120);
  assert.equal(w.hp[rifleman], 30, 'not while it was in combat in the last 5 s');
  assert.equal(w.hp[usa], 10, 'the USA has no field repair');
});

test('USA Repair Truck: +6 hit points per second to every own vehicle within 3 tiles, not infantry, not itself', () => {
  const w = world(['usa', 'usa']);
  const truck = at(w, 'usa_repair_truck', 0, 10, 10);
  const tank = at(w, 'usa_strike_tank', 0, 12, 10);
  const hauler = at(w, 'usa_cargo_hauler', 0, 10, 12);
  const rifleman = at(w, 'usa_rifleman', 0, 11, 11);
  const far = at(w, 'usa_strike_tank', 0, 20, 10);
  const nearlyFull = at(w, 'usa_recon_car', 0, 10, 8);
  for (const i of [truck, tank, hauler, rifleman, far]) w.hp[i] = 50;
  w.hp[nearlyFull] = 178; // max 180
  steps(w, 1); // tick 0 is a repair tick
  assert.deepEqual(
    [truck, tank, hauler, rifleman, far, nearlyFull].map((i) => w.hp[i]),
    [50, 56, 56, 50, 50, 180],
  );
  steps(w, 29);
  assert.equal(w.hp[tank], 56, 'once per second');
  steps(w, 1);
  assert.equal(w.hp[tank], 62);

  // An enemy vehicle next to the truck is not repaired (no own armed unit here, so nothing fires).
  const other = world(['usa', 'usa']);
  at(other, 'usa_repair_truck', 0, 10, 10);
  const enemy = at(other, 'usa_cargo_hauler', 1, 11, 10);
  other.hp[enemy] = 50;
  steps(other, 31);
  assert.equal(other.hp[enemy], 50);
});

test('Iraq Recovery Crew: +8 hit points per second to the nearest damaged own vehicle within 2 tiles only', () => {
  const w = world(['iraq', 'usa']);
  const crew = at(w, 'iraq_recovery_crew', 0, 10, 10);
  const full = at(w, 'iraq_cavalry_tank', 0, 11, 10);
  const near = at(w, 'iraq_wheel_gun', 0, 10, 11);
  const farther = at(w, 'iraq_fast_attack_car', 0, 11, 11);
  w.hp[near] = 100;
  w.hp[farther] = 100;
  steps(w, 1);
  assert.deepEqual([w.hp[full], w.hp[near], w.hp[farther], w.hp[crew]], [420, 108, 100, 90]);
});

// The refund is 25% (15% after the slice 11 balance pass, 25% again with the AI habits).
test('Iraq recovery refund: a destroyed Iraq vehicle returns 25% of its cost; infantry and other factions nothing', () => {
  const w = world(['iraq', 'usa']);
  const tank = at(w, 'iraq_cavalry_tank', 0, 10, 10); // 850
  const soldier = at(w, 'iraq_patrol_soldier', 0, 12, 10);
  const runner = at(w, 'iraq_ore_runner', 0, 14, 10); // 550
  const usaTank = at(w, 'usa_strike_tank', 1, 30, 30);
  for (const i of [tank, soldier, runner, usaTank]) w.hp[i] = 0;
  steps(w, 1);
  assert.deepEqual([w.credits[0], w.credits[1]], [212 + 137, 0]);
  assert.equal(w.alive[tank], 0);
});

test('Iraq any-structure drop-off: harvesters unload at an Infantry Camp; a USA Training Ground takes nothing', () => {
  for (const [faction, structure, harvester, expectIncome] of [
    ['iraq', 'iraq_infantry_camp', 'iraq_ore_runner', true],
    ['usa', 'usa_training_ground', 'usa_cargo_hauler', false],
  ] as const) {
    const w = world([faction, 'usa'], { resources: [{ tileX: 20, tileY: 11, amount: 5000 }] });
    spawnStructure(w, T(structure), 0, 10, 10);
    at(w, harvester, 0, 14, 11);
    steps(w, 1200);
    assert.equal(w.credits[0] > 0, expectIncome, faction);
  }
});

test('Iraq shared lessons: the killer gains the victim cost as XP, other own armed units within 4 tiles 25% of it', () => {
  for (const faction of ['iraq', 'usa']) {
    const w = world([faction, 'usa']);
    const killer = at(w, faction === 'iraq' ? 'iraq_patrol_soldier' : 'usa_rifleman', 0, 10, 10);
    // Iraq: armed, but its weapon hits only aircraft, so it cannot take the kill itself.
    const near = at(w, faction === 'iraq' ? 'iraq_air_defence_truck' : 'usa_missile_car', 0, 13, 12);
    const far = at(w, faction === 'iraq' ? 'iraq_air_defence_truck' : 'usa_missile_car', 0, 20, 10);
    const victim = at(w, 'usa_rifleman', 1, 13, 10); // cost 120
    w.hp[victim] = 1;
    updateVision(w);
    steps(w, 20);
    assert.equal(w.alive[victim], 0, `${faction}: the victim died`);
    const xp = [w.xp[killer], w.xp[near], w.xp[far]];
    if (faction === 'iraq') assert.deepEqual(xp, [120, 30, 0]);
    // The USA cars can shoot, so any of the three may take the kill; nobody gets a share.
    else assert.equal(xp[0] + xp[1] + xp[2], 120, 'the USA shares nothing: the killer has the whole XP');
  }
});

test('a player builds only structures of its own faction', () => {
  const w = world(['usa', 'china'], { credits: 10_000 });
  spawnStructure(w, T('usa_headquarters'), 0, 4, 4);
  spawnStructure(w, T('china_headquarters'), 1, 30, 30);
  assert.equal(buildRefusal(w, 0, T('china_infantry_hall'), 9, 4), 'not-buildable');
  assert.equal(buildRefusal(w, 0, T('usa_training_ground'), 9, 4), null);
  assert.equal(buildRefusal(w, 1, T('china_infantry_hall'), 24, 30), null);
});

test('survival (section 3.9): a structure that does not count keeps nobody in the match', () => {
  const tg = T('usa_training_ground');
  const types = MATCH_UNIT_TYPES.map((type, t) =>
    t === tg && type.structure !== undefined ? { ...type, structure: { ...type.structure, survival: false } } : type,
  );
  const w = world(['usa', 'usa'], { unitTypes: types });
  const hq = spawnStructure(w, T('usa_headquarters'), 0, 4, 4);
  spawnStructure(w, tg, 0, 10, 4);
  spawnStructure(w, T('usa_headquarters'), 1, 30, 30);
  spawnStructure(w, tg, 1, 36, 36); // a second one for player 1 keeps nothing either
  steps(w, 1);
  assert.deepEqual([w.defeated[0], w.defeated[1]], [0, 0]);
  w.hp[hq] = 0;
  steps(w, 1);
  assert.deepEqual([w.defeated[0], w.defeated[1]], [1, 0], 'the Training Ground left does not count');

  const only = world(['usa', 'usa'], { unitTypes: types });
  spawnStructure(only, tg, 0, 10, 4);
  steps(only, 1);
  assert.equal(only.defeated[0], 0, 'a player that never owned a counting structure is never defeated');
});

test('indirect fire: at what the owner sees within range, never inside the minimum range; splash spares own units', () => {
  // Seen by a spotter: the howitzer (sight 7, range 13) hits a hauler 11 tiles away and the one next to it.
  const w = world(['usa', 'usa']);
  const howitzer = at(w, 'usa_guided_howitzer', 0, 10, 10);
  const spotter = at(w, 'usa_repair_truck', 0, 22, 11); // unarmed, sight 7; light armour: blast would hurt it
  const victim = at(w, 'usa_cargo_hauler', 1, 21, 10);
  const neighbour = at(w, 'usa_cargo_hauler', 1, 21, 11);
  const away = at(w, 'usa_cargo_hauler', 1, 24, 10);
  updateVision(w);
  steps(w, 10);
  assert.deepEqual([w.hp[victim], w.hp[neighbour], w.hp[away], w.hp[spotter]], [330, 330, 450, 250], 'blast 120 at 100% on light armour');
  assert.equal(w.hp[howitzer], 240);

  // Unseen: nothing happens.
  const blind = world(['usa', 'usa']);
  at(blind, 'usa_guided_howitzer', 0, 10, 10);
  const unseen = at(blind, 'usa_cargo_hauler', 1, 21, 10);
  updateVision(blind);
  steps(blind, 40);
  assert.equal(blind.hp[unseen], 450, 'outside sight and not seen by the owner');

  // Inside the minimum range of 4 tiles: no shot.
  const close = world(['usa', 'usa']);
  at(close, 'usa_guided_howitzer', 0, 10, 10);
  const near = at(close, 'usa_cargo_hauler', 1, 13, 10);
  updateVision(close);
  steps(close, 40);
  assert.equal(close.hp[near], 450, '3 tiles: inside the minimum range');
});
