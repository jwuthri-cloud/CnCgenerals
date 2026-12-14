// Player rank and rank powers, milestone 1 slice 9 (docs/design/milestone-1.md, section 3.4): merit,
// ranks and command points, buying, cooldowns, the targeting rule, and one test per power.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MATCH_ARMOR_TABLE, MATCH_DATA, MATCH_FACTIONS, MATCH_POWERS, MATCH_UNIT_TYPES, factionIndex, matchTypeIndex } from '../src/data/match-data.ts';
import {
  FP_ONE,
  VISION_SEEN,
  buyRefusal,
  castRefusal,
  commandPoints,
  createWorld,
  entityLevel,
  entityMaxHp,
  hashWorld,
  issueCommand,
  ownsPower,
  playerRank,
  powerCooldown,
  powerZones,
  spawnStructure,
  spawnUnit,
  step,
  updateVision,
  visionAt,
  type World,
} from '../src/sim/index.ts';

const SIDE = 48;
const T = (id: string) => matchTypeIndex(id);
const P = (id: string) => MATCH_POWERS.findIndex((p) => p.id === id);
const at = (tile: number) => tile * FP_ONE + (FP_ONE >> 1);
const TOP_MERIT = 12_000;
const LINE_TANK_HP = MATCH_UNIT_TYPES[T('china_line_tank')].maxHp;
const LINE_TANK_COST = MATCH_UNIT_TYPES[T('china_line_tank')].build!.cost;

function world(factions: string[], options: { resources?: { tileX: number; tileY: number; amount: number }[] } = {}): World {
  return createWorld({
    seed: 3,
    map: { width: SIDE, height: SIDE, passable: new Uint8Array(SIDE * SIDE).fill(1) },
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: factions.map((_, p) => p),
    startCredits: 0,
    maxUnitsPerPlayer: 80,
    factions: MATCH_FACTIONS.map((faction) => faction.mechanisms),
    playerFactions: factions.map(factionIndex),
    powers: MATCH_POWERS,
    rankMerit: MATCH_DATA.rankMerit,
    ...(options.resources === undefined ? {} : { resources: options.resources }),
  });
}

function steps(w: World, count: number): void {
  for (let k = 0; k < count; k++) step(w);
}

let seq = 0;
function buy(w: World, player: number, power: number): void {
  issueCommand(w, { tick: w.tick, player, seq: seq++, type: 'buyPower', power });
}
function cast(w: World, player: number, power: number, x = 0, y = 0, units: number[] = []): void {
  issueCommand(w, { tick: w.tick, player, seq: seq++, type: 'cast', power, x, y, units });
}

/** Player `player` at the top rank with power `id` bought (one step runs the buy). */
function owning(w: World, player: number, id: string): number {
  w.merit[player] = TOP_MERIT;
  buy(w, player, P(id));
  step(w);
  assert.equal(ownsPower(w, player, P(id)), true, `${id} bought`);
  return P(id);
}

/** A cast that runs now: the refusal is null, then one step. */
function castNow(w: World, player: number, power: number, x = 0, y = 0, units: number[] = []): void {
  assert.equal(castRefusal(w, player, power, x, y, units), null, 'cast allowed');
  cast(w, player, power, x, y, units);
  step(w);
}

function countOfType(w: World, player: number, type: number): number {
  let n = 0;
  for (let i = 0; i < w.highWater; i++) if (w.alive[i] === 1 && w.owner[i] === player && w.typeIndex[i] === type) n += 1;
  return n;
}

// ---- Rank, points, buying ----

test('the data: 16 powers, 4 per faction, ranks at 0, 2,000, 6,000 and 12,000 merit', () => {
  assert.equal(MATCH_POWERS.length, 16);
  for (let f = 0; f < 4; f++) assert.equal(MATCH_POWERS.filter((p) => p.faction === f).length, 4);
  assert.deepEqual(MATCH_DATA.rankMerit, [0, 2000, 6000, 12000]);
});

test('merit: an enemy destroyed gives its cost to the killer’s owner; ranks and points follow', () => {
  const w = world(['usa', 'china']);
  const tank = spawnUnit(w, T('usa_strike_tank'), 0, at(10), at(10));
  const enemy = spawnUnit(w, T('china_line_tank'), 1, at(14), at(10));
  w.hp[enemy] = 1;
  for (let k = 0; k < 120 && w.alive[enemy] === 1; k++) step(w);
  assert.equal(w.alive[enemy], 0);
  assert.equal(w.merit[0], LINE_TANK_COST);
  assert.equal(w.merit[1], 0);
  assert.equal(w.alive[tank], 1);
  assert.equal(playerRank(w, 0), 1);
  assert.equal(commandPoints(w, 0), 0);
  w.merit[0] = 2000;
  assert.deepEqual([playerRank(w, 0), commandPoints(w, 0)], [2, 1]);
  w.merit[0] = 6000;
  assert.deepEqual([playerRank(w, 0), commandPoints(w, 0)], [3, 2]);
  w.merit[0] = 12000;
  assert.deepEqual([playerRank(w, 0), commandPoints(w, 0)], [4, 3]);
});

test('buying: the checks in order; one point each, at most 3 of the 4; ready at once', () => {
  const w = world(['usa', 'china']);
  assert.equal(buyRefusal(w, 0, P('china_rush_order')), 'faction');
  assert.equal(buyRefusal(w, 0, P('usa_supply_contract')), 'rank');
  w.merit[0] = 2000;
  assert.equal(buyRefusal(w, 0, P('usa_marked_strike')), 'rank');
  buy(w, 0, P('usa_supply_contract'));
  step(w);
  assert.equal(ownsPower(w, 0, P('usa_supply_contract')), true);
  assert.equal(powerCooldown(w, 0, P('usa_supply_contract')), 0);
  assert.equal(buyRefusal(w, 0, P('usa_supply_contract')), 'owned');
  assert.equal(buyRefusal(w, 0, P('usa_survey_kite')), 'points');
  w.merit[0] = TOP_MERIT;
  buy(w, 0, P('usa_survey_kite'));
  buy(w, 0, P('usa_sentry_posture'));
  step(w);
  assert.equal(commandPoints(w, 0), 0);
  assert.equal(buyRefusal(w, 0, P('usa_marked_strike')), 'points');
  const rejected = w.rejected[0];
  buy(w, 0, P('usa_marked_strike'));
  step(w);
  assert.equal(w.rejected[0], rejected + 1);
});

test('cooldowns belong to the player: a cast starts the power’s cooldown; a second cast is refused until it ends', () => {
  const w = world(['usa', 'china']);
  const power = owning(w, 0, 'usa_supply_contract');
  castNow(w, 0, power);
  const cooldown = MATCH_POWERS[power].cooldownTicks;
  assert.equal(powerCooldown(w, 0, power), cooldown - 1);
  assert.equal(castRefusal(w, 0, power, 0, 0, []), 'cooldown');
  steps(w, cooldown - 1);
  assert.equal(castRefusal(w, 0, power, 0, 0, []), null);
});

test('the targeting rule: an aimed power needs a point the player sees now or a remembered enemy structure', () => {
  const w = world(['usa', 'china']);
  spawnStructure(w, T('usa_headquarters'), 0, 2, 2);
  const power = owning(w, 0, 'usa_marked_strike');
  assert.equal(castRefusal(w, 0, power, at(40), at(40), []), 'target');
  assert.equal(castRefusal(w, 0, power, at(5), at(5), []), null);
  // A structure seen once, then out of sight, is remembered: its footprint is a known point.
  const scout = spawnUnit(w, T('usa_recon_car'), 0, at(36), at(36));
  const hq = spawnStructure(w, T('china_headquarters'), 1, 38, 38);
  step(w);
  w.x[scout] = at(4);
  w.y[scout] = at(4);
  steps(w, 120);
  assert.notEqual(visionAt(w, 0, 40 * SIDE + 40), VISION_SEEN);
  assert.equal(castRefusal(w, 0, power, w.x[hq], w.y[hq], []), null);
  assert.equal(castRefusal(w, 0, power, at(30), at(44), []), 'target');
});

// ---- One test per power ----

test('USA Survey Kite: a drone takes off at the Headquarters, flies to any point, stays 15 s and leaves without giving merit', () => {
  const w = world(['usa', 'china']);
  spawnStructure(w, T('usa_headquarters'), 0, 2, 2);
  const power = owning(w, 0, 'usa_survey_kite');
  assert.equal(MATCH_POWERS[power].aim, 1, 'any point, fog or not');
  castNow(w, 0, power, at(40), at(40));
  assert.equal(countOfType(w, 0, T('usa_kite')), 1);
  let arrived = -1;
  for (let k = 0; k < 1200 && countOfType(w, 0, T('usa_kite')) === 1; k++) {
    step(w);
    if (arrived < 0 && visionAt(w, 0, 40 * SIDE + 40) === VISION_SEEN) arrived = w.tick;
  }
  assert.ok(arrived > 0, 'it reached the point and saw it');
  assert.equal(countOfType(w, 0, T('usa_kite')), 0, 'it left');
  assert.equal(w.merit[1], 0);
});

test('USA Supply Contract: +600 credits at once (slice 9 balance: was 1,500)', () => {
  const w = world(['usa', 'china']);
  const power = owning(w, 0, 'usa_supply_contract');
  const before = w.credits[0];
  castNow(w, 0, power);
  assert.equal(w.credits[0], before + 600);
});

test('USA Marked Strike: 3 s after the cast, 450 Blast within 1.5 tiles; the caster earns the merit', () => {
  const w = world(['usa', 'china']);
  spawnUnit(w, T('usa_rifleman'), 0, at(10), at(14));
  const near = spawnUnit(w, T('china_rifle_trooper'), 1, at(10), at(10));
  const tank = spawnUnit(w, T('china_line_tank'), 1, at(11), at(10));
  const far = spawnUnit(w, T('china_line_tank'), 1, at(13), at(10));
  const power = owning(w, 0, 'usa_marked_strike');
  castNow(w, 0, power, at(10), at(10));
  const merit = w.merit[0];
  assert.equal(powerZones(w).length, 1, 'the public marker');
  steps(w, 88);
  assert.equal(w.hp[tank], LINE_TANK_HP, 'nothing before the 3 s');
  step(w);
  step(w);
  assert.equal(w.alive[near], 0, 'infantry: 450 x 175%');
  assert.equal(w.hp[tank], LINE_TANK_HP - 225, 'heavy armour: 450 x 50%');
  assert.equal(w.hp[far], LINE_TANK_HP, 'outside 1.5 tiles');
  assert.equal(w.merit[0] - merit, MATCH_UNIT_TYPES[T('china_rifle_trooper')].build!.cost);
  assert.equal(powerZones(w).length, 0);
});

test('USA Sentry Posture: +2 tiles sight and weapon range for 15 s', () => {
  const w = world(['usa', 'china']);
  const rifle = spawnUnit(w, T('usa_rifleman'), 0, at(10), at(10));
  issueCommand(w, { tick: w.tick, player: 0, seq: seq++, type: 'hold', units: [rifle] });
  // 6 tiles: past the rifle's 5-tile range, inside 7 with the boost.
  const enemy = spawnUnit(w, T('china_line_tank'), 1, at(16), at(10));
  const power = owning(w, 0, 'usa_sentry_posture');
  steps(w, 60);
  assert.equal(w.hp[enemy], LINE_TANK_HP, 'out of range without the boost');
  assert.notEqual(visionAt(w, 0, 10 * SIDE + 18), VISION_SEEN, '8 tiles: outside 7 tiles of sight');
  castNow(w, 0, power);
  steps(w, 60);
  assert.ok(w.hp[enemy] < LINE_TANK_HP, 'in range with the boost');
  assert.equal(visionAt(w, 0, 10 * SIDE + 18), VISION_SEEN, 'seen with 9 tiles of sight');
  steps(w, 15 * 30);
  const hp = w.hp[enemy];
  steps(w, 60);
  assert.equal(w.hp[enemy], hp, 'out of range again after 15 s');
});

test('China Militia Call-up: 6 Rifle Troopers appear at the Headquarters', () => {
  const w = world(['china', 'usa']);
  spawnStructure(w, T('china_headquarters'), 0, 10, 10);
  const power = owning(w, 0, 'china_militia_call_up');
  castNow(w, 0, power);
  assert.equal(countOfType(w, 0, T('china_rifle_trooper')), 6);
});

test('China Rush Order: construction and queues at 1.5 times the speed for 30 s', () => {
  const w = world(['china', 'usa']);
  const power = owning(w, 0, 'china_rush_order');
  const site = spawnStructure(w, T('china_vehicle_works'), 0, 10, 10);
  w.constructionLeft[site] = 5000;
  steps(w, 10);
  const plain = w.constructionLeft[site];
  steps(w, 10);
  assert.equal(plain - w.constructionLeft[site], 10, 'one build tick per tick');
  castNow(w, 0, power);
  const boosted = w.constructionLeft[site];
  steps(w, 10);
  assert.equal(boosted - w.constructionLeft[site], 15, 'one and a half per tick');
});

test('China Signal Jam: enemy units and defences within 6 tiles cannot fire for 8 s', () => {
  const w = world(['china', 'usa']);
  // A target without a weapon, so it never wins the fight and promotes itself.
  const target = spawnUnit(w, T('china_ore_loader'), 0, at(10), at(10));
  const enemy = spawnUnit(w, T('usa_strike_tank'), 1, at(16), at(10));
  const power = owning(w, 0, 'china_signal_jam');
  w.hp[target] = 100_000;
  castNow(w, 0, power, at(10), at(10));
  steps(w, 8 * 30 - 2);
  assert.equal(w.hp[target], 100_000, 'jammed: no shot');
  steps(w, 60);
  assert.ok(w.hp[target] < 100_000, 'fires again after 8 s');
  assert.equal(w.alive[enemy], 1);
});

test('China Air Cover: 2 Cover Drones appear over a known point, attack, and leave after 20 s', () => {
  const w = world(['china', 'usa']);
  spawnUnit(w, T('china_rifle_trooper'), 0, at(20), at(14));
  const enemy = spawnUnit(w, T('usa_strike_tank'), 1, at(20), at(20));
  step(w);
  const power = owning(w, 0, 'china_air_cover');
  castNow(w, 0, power, at(20), at(20));
  assert.equal(countOfType(w, 0, T('china_cover_drone')), 2);
  steps(w, 120);
  assert.ok(w.hp[enemy] < 480 || w.alive[enemy] === 0, 'the drones attack');
  steps(w, 20 * 30);
  assert.equal(countOfType(w, 0, T('china_cover_drone')), 0, 'they left');
});

test('Soviet Road March: all own units +10% speed for 20 s', () => {
  const w = world(['soviet', 'usa']);
  const tank = spawnUnit(w, T('soviet_breakthrough_tank'), 0, at(4), at(10));
  const power = owning(w, 0, 'soviet_road_march');
  issueCommand(w, { tick: w.tick, player: 0, seq: seq++, type: 'move', units: [tank], x: at(44), y: at(10) });
  steps(w, 10);
  let x = w.x[tank];
  step(w);
  assert.equal(w.x[tank] - x, 52);
  castNow(w, 0, power);
  x = w.x[tank];
  step(w);
  assert.equal(w.x[tank] - x, 57, '52 + 10%, truncated');
});

test('Soviet Field Promotion: up to 6 listed own units gain one level; an Ace stays', () => {
  const w = world(['soviet', 'usa']);
  const units = Array.from({ length: 8 }, (_, k) => spawnUnit(w, T('soviet_motor_rifleman'), 0, at(4 + k), at(10)));
  w.xp[units[0]] = 6 * 110; // an Ace
  const power = owning(w, 0, 'soviet_field_promotion');
  assert.equal(castRefusal(w, 0, power, 0, 0, [units[0]]), 'units');
  castNow(w, 0, power, 0, 0, units);
  assert.deepEqual(units.map((i) => entityLevel(w, i)), [3, 1, 1, 1, 1, 1, 1, 0]);
});

test('Soviet Smoke Screen: for 12 s the enemy does not see in, and cannot target a unit inside from outside', () => {
  const w = world(['soviet', 'usa']);
  const tank = spawnUnit(w, T('soviet_breakthrough_tank'), 0, at(15), at(10));
  const enemy = spawnUnit(w, T('usa_rifleman'), 1, at(18), at(10));
  issueCommand(w, { tick: w.tick, player: 1, seq: seq++, type: 'hold', units: [enemy] });
  w.hp[enemy] = 100_000;
  const power = owning(w, 0, 'soviet_smoke_screen');
  // The tank holds fire: only the rifle's shots count here.
  issueCommand(w, { tick: w.tick, player: 0, seq: seq++, type: 'move', units: [tank], x: at(15), y: at(10) });
  // The tank stands 2 tiles inside the 4-tile smoke; the rifle 5 tiles from its centre, outside.
  castNow(w, 0, power, at(13), at(10));
  const hp = w.hp[tank];
  steps(w, 90);
  assert.equal(w.hp[tank], hp, 'not targeted from outside');
  assert.notEqual(visionAt(w, 1, 10 * SIDE + 13), VISION_SEEN, 'the centre is hidden from the enemy');
  assert.equal(visionAt(w, 0, 10 * SIDE + 13), VISION_SEEN, 'the caster still sees it');
  steps(w, 12 * 30);
  assert.ok(w.hp[tank] < hp, 'targeted after the smoke');
});

test('Soviet Armoured Reserve: a Breakthrough Tank appears at the Headquarters', () => {
  const w = world(['soviet', 'usa']);
  spawnStructure(w, T('soviet_headquarters'), 0, 10, 10);
  const power = owning(w, 0, 'soviet_armoured_reserve');
  castNow(w, 0, power);
  assert.equal(countOfType(w, 0, T('soviet_breakthrough_tank')), 1);
});

test('Spawn powers need the Headquarters', () => {
  const w = world(['soviet', 'usa']);
  const power = owning(w, 0, 'soviet_armoured_reserve');
  assert.equal(castRefusal(w, 0, power, 0, 0, []), 'headquarters');
});

/** Ticks until the harvester first carries cargo, with or without Double Shift. */
function firstLoadTick(boosted: boolean): number {
  const w = world(['iraq', 'usa'], { resources: [{ tileX: 12, tileY: 10, amount: 10_000 }] });
  const power = owning(w, 0, 'iraq_double_shift');
  if (boosted) castNow(w, 0, power);
  const harvester = spawnUnit(w, T('iraq_ore_runner'), 0, at(11), at(10));
  for (let k = 1; k <= 600; k++) {
    step(w);
    if (w.cargo[harvester] > 0) return k;
  }
  throw new Error('no load');
}

test('Iraq Double Shift: harvesters gather at triple speed for 60 s', () => {
  const plain = firstLoadTick(false);
  const boosted = firstLoadTick(true);
  assert.equal(plain - boosted, 40, 'the 60-tick gather takes 20');
});

test('Iraq Route Survey: every enemy harvester is seen for 15 s, wherever it is', () => {
  const w = world(['iraq', 'usa']);
  spawnUnit(w, T('iraq_ore_runner'), 0, at(4), at(4));
  const hauler = spawnUnit(w, T('usa_cargo_hauler'), 1, at(40), at(40));
  issueCommand(w, { tick: w.tick, player: 1, seq: seq++, type: 'stop', units: [hauler], x: 0, y: 0 });
  const power = owning(w, 0, 'iraq_route_survey');
  const tile = () => (w.y[hauler] >> 10) * SIDE + (w.x[hauler] >> 10);
  assert.notEqual(visionAt(w, 0, tile()), VISION_SEEN);
  castNow(w, 0, power);
  assert.equal(visionAt(w, 0, tile()), VISION_SEEN);
  steps(w, 15 * 30 + 61);
  assert.notEqual(visionAt(w, 0, tile()), VISION_SEEN, 'not after 15 s and the linger');
});

test('Iraq Field Workshop: own units within 6 tiles regain 100% of max HP over 5 s', () => {
  const w = world(['iraq', 'usa']);
  const tank = spawnUnit(w, T('iraq_cavalry_tank'), 0, at(10), at(10));
  const outside = spawnUnit(w, T('iraq_cavalry_tank'), 0, at(17), at(10));
  w.hp[tank] = 20;
  w.hp[outside] = 20;
  const power = owning(w, 0, 'iraq_field_workshop');
  castNow(w, 0, power, at(10), at(10));
  steps(w, 2 * 30);
  assert.equal(w.hp[tank], 20 + 2 * Math.trunc(entityMaxHp(w, tank) / 5), 'two pulses of 20%');
  steps(w, 3 * 30);
  assert.equal(w.hp[tank], entityMaxHp(w, tank), 'full after 5 s, never above max');
  assert.equal(w.hp[outside], 20);
  assert.equal(powerZones(w).length, 0);
});

test('Iraq Raid Doctrine: +100% damage against harvesters and structures for 30 s', () => {
  const w = world(['iraq', 'usa']);
  const shooter = spawnUnit(w, T('iraq_cavalry_tank'), 0, at(10), at(10));
  issueCommand(w, { tick: w.tick, player: 0, seq: seq++, type: 'hold', units: [shooter] });
  const hauler = spawnUnit(w, T('usa_cargo_hauler'), 1, at(14), at(10));
  issueCommand(w, { tick: w.tick, player: 1, seq: seq++, type: 'stop', units: [hauler], x: 0, y: 0 });
  w.hp[hauler] = 100_000;
  const power = owning(w, 0, 'iraq_raid_doctrine');
  steps(w, 80);
  const plainHit = 100_000 - w.hp[hauler];
  assert.ok(plainHit > 0);
  castNow(w, 0, power);
  const before = w.hp[hauler];
  // Two shots of the same weapon, 40 ticks apart: the hits now are 200% (65 x 200% vs light armour 100%).
  steps(w, 80);
  assert.equal(before - w.hp[hauler], 2 * 130);
});

test('the powers’ state is in the world hash', () => {
  const a = world(['usa', 'china']);
  const b = world(['usa', 'china']);
  assert.equal(hashWorld(a), hashWorld(b));
  a.merit[0] = 1;
  assert.notEqual(hashWorld(a), hashWorld(b));
  updateVision(b);
});
