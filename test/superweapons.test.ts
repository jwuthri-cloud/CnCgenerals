// Superweapons and the Iraq Forward Post, milestone 1 slice 10 (docs/design/milestone-1.md, sections
// 3.6, 2.5 and 3.9): charge and pause, the match option, one per player, the four effects, the
// public reveal, and the computer player's use.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { MATCH_ARMOR_TABLE, MATCH_FACTIONS, MATCH_UNIT_TYPES, factionIndex, matchTypeIndex } from '../src/data/match-data.ts';
import {
  FP_ONE,
  VISION_SEEN,
  VISION_UNSEEN,
  buildRefusal,
  canPlaceStructure,
  createWorld,
  entityLevel,
  entityMaxHp,
  issueCommand,
  rememberedStructures,
  spawnStructure,
  spawnUnit,
  step,
  superweaponCharge,
  superweaponStrikes,
  visionAt,
  type AnyCommand,
  type World,
} from '../src/sim/index.ts';
import { createAiBrain } from '../src/ai/brain.ts';
import { createMatch } from '../src/match/match.ts';
import { parseMapFile } from '../src/match/map-file.ts';
import { createSession } from '../src/play/session.ts';
import { takeSnapshot } from '../src/play/snapshot.ts';
import { buildButtons, fireButton, strikeMarkers, superweaponCountdowns, superweaponWarnings } from '../src/play/hud-model.ts';

const SIDE = 48;
const T = (id: string) => matchTypeIndex(id);
const at = (tile: number) => tile * FP_ONE + (FP_ONE >> 1);
const FIRST = 320 * 30;
const RECHARGE = 280 * 30;
const WARNING = 90;

function world(factions: string[], options: { credits?: number; superweapons?: boolean; cap?: number } = {}): World {
  return createWorld({
    seed: 9,
    map: { width: SIDE, height: SIDE, passable: new Uint8Array(SIDE * SIDE).fill(1) },
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: factions.map((_, p) => p),
    startCredits: options.credits ?? 0,
    factions: MATCH_FACTIONS.map((faction) => faction.mechanisms),
    playerFactions: factions.map(factionIndex),
    ...(options.cap === undefined ? {} : { maxUnitsPerPlayer: options.cap }),
    ...(options.superweapons === undefined ? {} : { superweapons: options.superweapons }),
  });
}

function steps(w: World, count: number): void {
  for (let k = 0; k < count; k++) step(w);
}

let seq = 0;
function fire(w: World, player: number, structure: number, x: number, y: number): void {
  issueCommand(w, { tick: w.tick, player, seq: seq++, type: 'fire', structure, x, y });
}

/** Steps until superweapon s is charged (at most `limit` ticks). */
function charge(w: World, s: number, limit = FIRST + 200): void {
  for (let k = 0; k < limit && superweaponCharge(w, s) > 0; k++) step(w);
  assert.equal(superweaponCharge(w, s), 0, 'charged');
}

test('the charge: 320 s from completion, only while complete; 280 s after each use', () => {
  const w = world(['soviet', 'usa'], { credits: 10_000 });
  spawnStructure(w, T('soviet_headquarters'), 0, 2, 2);
  spawnStructure(w, T('soviet_engineering_bureau'), 0, 8, 2);
  const cannon = spawnStructure(w, T('soviet_siege_cannon'), 0, 2, 8);
  assert.equal(superweaponCharge(w, cannon), FIRST);
  steps(w, FIRST - 1);
  assert.equal(superweaponCharge(w, cannon), 1);
  step(w);
  assert.equal(superweaponCharge(w, cannon), 0, 'ready after exactly 320 s');
  fire(w, 0, cannon, at(30), at(30));
  step(w);
  assert.equal(superweaponCharge(w, cannon), RECHARGE - 1, 'the use starts the 280 s recharge, counted from its own tick');
  // A second one under construction: refused (one per player); after the first dies, a new one waits for completion.
  assert.equal(buildRefusal(w, 0, T('soviet_siege_cannon'), 8, 8), 'limit');
  w.hp[cannon] = 0;
  step(w);
  issueCommand(w, { tick: w.tick, player: 0, seq: seq++, type: 'build', typeIndex: T('soviet_siege_cannon'), tileX: 8, tileY: 8 });
  steps(w, 100);
  const built = w.highWater - 1;
  assert.equal(w.typeIndex[built], T('soviet_siege_cannon'));
  assert.ok(w.constructionLeft[built] > 0);
  assert.equal(superweaponCharge(w, built), FIRST, 'no charge while under construction');
});

test('the countdown pauses while its owner is Short or in Blackout (after the USA grace), and runs again', () => {
  const w = world(['usa', 'china']);
  spawnStructure(w, T('usa_headquarters'), 0, 2, 2); // +30
  const silo = spawnStructure(w, T('usa_glide_strike_silo'), 0, 2, 8); // -60: Short
  steps(w, 2000);
  assert.equal(superweaponCharge(w, silo), FIRST - 600, 'it runs for the 20 s grace, then pauses');
  spawnStructure(w, T('usa_fuel_cell_array'), 0, 8, 2); // +40: normal
  steps(w, 100);
  assert.equal(superweaponCharge(w, silo), FIRST - 700);

  const china = world(['china', 'usa']);
  spawnStructure(china, T('china_headquarters'), 0, 2, 2); // 0 supply
  const launcher = spawnStructure(china, T('china_swarm_launcher'), 0, 2, 8); // Blackout, no grace
  steps(china, 300);
  assert.equal(superweaponCharge(china, launcher), FIRST);
});

test('match option superweapons off: no superweapon can be built, the menu has none, the computer player builds none', () => {
  const w = world(['usa', 'china'], { credits: 10_000, superweapons: false });
  spawnStructure(w, T('usa_headquarters'), 0, 2, 2);
  spawnStructure(w, T('usa_research_lab'), 0, 8, 2);
  assert.equal(buildRefusal(w, 0, T('usa_glide_strike_silo'), 2, 8), 'not-buildable');
  issueCommand(w, { tick: w.tick, player: 0, seq: seq++, type: 'build', typeIndex: T('usa_glide_strike_silo'), tileX: 2, tileY: 8 });
  step(w);
  assert.equal(w.rejected[0], 1);
  const on = world(['usa', 'china'], { credits: 10_000 });
  spawnStructure(on, T('usa_headquarters'), 0, 2, 2);
  spawnStructure(on, T('usa_research_lab'), 0, 8, 2);
  assert.equal(buildRefusal(on, 0, T('usa_glide_strike_silo'), 2, 8), null);

  const mapJson = JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8'));
  const map = parseMapFile(mapJson);
  const ids = (snapshot: ReturnType<typeof takeSnapshot>) => buildButtons(snapshot, 0, MATCH_UNIT_TYPES).map((b) => b.id);
  const offSession = createSession({ seed: 4, map, mapSources: {}, humanPlayer: 0, maxTicks: 100, superweapons: false }, () => ({ player: 1, think() {} }));
  assert.ok(!ids(takeSnapshot(offSession)).includes('usa_glide_strike_silo'));
  const onSession = createSession({ seed: 4, map, mapSources: {}, humanPlayer: 0, maxTicks: 100 }, () => ({ player: 1, think() {} }));
  assert.ok(ids(takeSnapshot(onSession)).includes('usa_glide_strike_silo'));

  const superweapons = new Set(MATCH_FACTIONS.map((f) => f.superweapon));
  for (const factions of [['usa', 'china'], ['soviet', 'iraq']]) {
    const builds: number[] = [];
    const match = createMatch({ seed: 3, map, maxTicks: 30_000, factions, superweapons: false }, (o) => {
      const brain = createAiBrain(o);
      return {
        player: o.player,
        think: (wd) =>
          brain.think(wd, (w2, c) => {
            if (c.type === 'build') builds.push(c.typeIndex);
            issueCommand(w2, c);
          }),
      };
    });
    while (!match.over) match.step();
    assert.ok(builds.length > 0);
    assert.ok(!builds.some((t) => superweapons.has(t)), `${factions}: no superweapon build with the option off`);
  }
});

// Slice 11 balance pass: structures have 5 times their HP, so the Glide strike does 7,000 (was 1,400) and a Siege
// Cannon shell 2,500 (was 500): the same structures fall as before.
test('Glide Strike Silo: after the 3 s marker, 7,000 Blast within 2.5 tiles; most structures fall, a Headquarters survives', () => {
  const w = world(['usa', 'china']);
  spawnStructure(w, T('usa_headquarters'), 0, 2, 2);
  spawnStructure(w, T('usa_fuel_cell_array'), 0, 8, 2);
  const silo = spawnStructure(w, T('usa_glide_strike_silo'), 0, 2, 8);
  const hq = spawnStructure(w, T('china_headquarters'), 1, 30, 30); // centre (32, 32)
  const hall = spawnStructure(w, T('china_infantry_hall'), 1, 34, 31); // edge 2.04 tiles away
  const near = spawnUnit(w, T('china_rifle_trooper'), 1, Math.round(29.6 * FP_ONE), 32 * FP_ONE); // 2.4 tiles
  const far = spawnUnit(w, T('china_rifle_trooper'), 1, 26 * FP_ONE, 32 * FP_ONE); // 6 tiles
  charge(w, silo);
  fire(w, 0, silo, 32 * FP_ONE, 32 * FP_ONE);
  steps(w, WARNING);
  assert.deepEqual(
    superweaponStrikes(w).map((s) => [s.player, s.typeIndex, s.x, s.y, s.shotsLeft]),
    [[0, T('usa_glide_strike_silo'), 32 * FP_ONE, 32 * FP_ONE, 1]],
    'the marker is public during the warning',
  );
  assert.equal(w.hp[hq], 16000, 'nothing before the warning ends');
  step(w);
  assert.equal(w.hp[hq], 16000 - 12250, 'the Headquarters survives 7,000 x 175%');
  assert.equal(w.alive[hall], 0, 'the Infantry Hall falls');
  assert.equal(w.alive[near], 0);
  assert.equal(w.hp[far], 90, 'outside the circle: untouched');
  assert.deepEqual(superweaponStrikes(w), []);
});

test('Swarm Launcher: 24 munitions over 12 s, each 120 Rocket on a seeded enemy unit within 8 tiles; structures untouched', () => {
  const w = world(['china', 'usa']);
  spawnStructure(w, T('china_headquarters'), 0, 2, 2);
  spawnStructure(w, T('china_grid_station'), 0, 8, 2);
  const launcher = spawnStructure(w, T('china_swarm_launcher'), 0, 2, 8);
  const hq = spawnStructure(w, T('usa_headquarters'), 1, 34, 30);
  const haulers: number[] = [];
  for (let k = 0; k < 8; k++) haulers.push(spawnUnit(w, T('usa_cargo_hauler'), 1, at(28 + (k % 4)), at(28 + Math.floor(k / 4))));
  const outside = spawnUnit(w, T('usa_cargo_hauler'), 1, at(38), at(42)); // more than 8 tiles from (30, 30)
  charge(w, launcher);
  fire(w, 0, launcher, 30 * FP_ONE, 30 * FP_ONE);
  const start = w.tick;
  const total = () => haulers.reduce((sum, h) => sum + (w.alive[h] === 1 ? w.hp[h] : 0), 0);
  const hits: number[] = [];
  let before = total();
  for (let k = 0; k < WARNING + 24 * 15 + 30; k++) {
    step(w);
    const now = total();
    if (now < before) hits.push(w.tick - 1 - start);
    before = now;
  }
  assert.deepEqual(hits, Array.from({ length: 24 }, (_, k) => WARNING + 15 * k), 'one munition every 0.5 s after the warning');
  assert.equal(w.hp[hq], 15000, 'no structure is hit');
  assert.equal(w.hp[outside], 450);
  // Each hit is 120 (Rocket against Light 100%); a destroyed hauler takes no more.
  const lost = haulers.reduce((sum, h) => sum + 450 - (w.alive[h] === 1 ? w.hp[h] : 0), 0);
  assert.ok(lost > 24 * 120 - 8 * 30 && lost <= 24 * 120, `${lost} hit points lost`);
});

test('Siege Cannon: 3 shells 4 s apart, each 2,500 Blast within 3 tiles of a seeded point within 3 tiles', () => {
  const w = world(['soviet', 'usa']);
  spawnStructure(w, T('soviet_headquarters'), 0, 2, 2);
  const cannon = spawnStructure(w, T('soviet_siege_cannon'), 0, 2, 8);
  const hq = spawnStructure(w, T('usa_headquarters'), 1, 30, 30); // centre (32, 32): always within 3 tiles of its edge
  const far = spawnUnit(w, T('usa_cargo_hauler'), 1, at(40), at(32)); // 8.5 tiles: out of any shell's reach
  charge(w, cannon);
  fire(w, 0, cannon, 32 * FP_ONE, 32 * FP_ONE);
  const start = w.tick;
  const drops: [number, number][] = [];
  let before = w.hp[hq];
  for (let k = 0; k < WARNING + 2 * 120 + 30; k++) {
    step(w);
    if (w.hp[hq] < before) drops.push([w.tick - 1 - start, before - w.hp[hq]]);
    before = w.hp[hq];
  }
  assert.deepEqual(drops, [[WARNING, 4375], [WARNING + 120, 4375], [WARNING + 240, 4375]], '2,500 x 175% each, 4 s apart');
  assert.equal(w.hp[far], 450);
});

test('Reserve Depot: 3 Cavalry Tanks, 2 Launcher Crews and 1 Air Defence Truck appear next to an own Headquarters or Forward Post, Seasoned; the unit cap holds', () => {
  const setup = (cap?: number) => {
    const w = world(['iraq', 'usa'], { cap });
    spawnStructure(w, T('iraq_headquarters'), 0, 2, 2); // +20
    const post = spawnStructure(w, T('iraq_forward_post'), 0, 20, 20); // -5
    const depot = spawnStructure(w, T('iraq_reserve_depot'), 0, 2, 8); // -60
    spawnUnit(w, T('iraq_generator_truck'), 0, at(10), at(3));
    spawnUnit(w, T('iraq_generator_truck'), 0, at(11), at(3));
    const enemy = spawnStructure(w, T('usa_headquarters'), 1, 40, 40);
    charge(w, depot, FIRST + 200);
    return { w, post, depot, enemy };
  };
  const { w, post, depot, enemy } = setup();
  fire(w, 0, depot, w.x[enemy], w.y[enemy]);
  step(w);
  assert.equal(w.rejected[0], 1, 'an enemy structure is not a target');
  fire(w, 0, depot, w.x[depot], w.y[depot]);
  step(w);
  assert.equal(w.rejected[0], 2, 'the depot itself is not a target');
  assert.equal(superweaponCharge(w, depot), 0, 'a refused use keeps the charge');
  const before = w.highWater;
  fire(w, 0, depot, w.x[post] + 100, w.y[post] - 100);
  steps(w, WARNING + 1);
  const arrived: string[] = [];
  for (let i = before; i < w.highWater; i++) {
    if (w.alive[i] !== 1) continue;
    arrived.push(MATCH_UNIT_TYPES[w.typeIndex[i]].id);
    assert.equal(w.owner[i], 0);
    assert.equal(w.xp[i], MATCH_UNIT_TYPES[w.typeIndex[i]].build!.cost, 'XP of one own cost: Seasoned');
    const dx = Math.abs(w.x[i] - w.x[post]);
    const dy = Math.abs(w.y[i] - w.y[post]);
    assert.ok(dx <= 5 * FP_ONE && dy <= 5 * FP_ONE, 'next to the Forward Post');
  }
  assert.deepEqual(arrived, ['iraq_cavalry_tank', 'iraq_cavalry_tank', 'iraq_cavalry_tank', 'iraq_launcher_crew', 'iraq_launcher_crew', 'iraq_air_defence_truck']);
  assert.equal(superweaponCharge(w, depot), RECHARGE - WARNING - 1);

  const capped = setup(5); // 2 trucks: room for 3
  const first = capped.w.highWater;
  fire(capped.w, 0, capped.depot, capped.w.x[capped.post], capped.w.y[capped.post]);
  steps(capped.w, WARNING + 1);
  assert.equal(capped.w.highWater - first, 3, 'units over the cap are not created');
});

test('Reserve Depot units arrive at veterancy level 1 (Seasoned) with its +15% max HP, at full health', () => {
  const w = world(['iraq', 'usa'], {});
  spawnStructure(w, T('iraq_headquarters'), 0, 2, 2);
  const post = spawnStructure(w, T('iraq_forward_post'), 0, 20, 20);
  const depot = spawnStructure(w, T('iraq_reserve_depot'), 0, 2, 8);
  spawnUnit(w, T('iraq_generator_truck'), 0, at(10), at(3));
  spawnUnit(w, T('iraq_generator_truck'), 0, at(11), at(3));
  spawnStructure(w, T('usa_headquarters'), 1, 40, 40);
  charge(w, depot, FIRST + 200);
  const before = w.highWater;
  fire(w, 0, depot, w.x[post], w.y[post]);
  steps(w, WARNING + 1);
  assert.equal(w.highWater - before, 6);
  for (let i = before; i < w.highWater; i++) {
    const base = MATCH_UNIT_TYPES[w.typeIndex[i]].maxHp;
    assert.equal(entityLevel(w, i), 1, `${MATCH_UNIT_TYPES[w.typeIndex[i]].id} is Seasoned`);
    assert.equal(entityMaxHp(w, i), Math.trunc((base * 115) / 100));
    assert.equal(w.hp[i], entityMaxHp(w, i), 'arrives at full health');
  }
});

test('a superweapon is public: every player sees its footprint from the moment it is placed, and its countdown', () => {
  const w = world(['china', 'usa'], { credits: 10_000 });
  spawnStructure(w, T('china_headquarters'), 0, 2, 2);
  spawnStructure(w, T('china_planning_bureau'), 0, 8, 2);
  spawnStructure(w, T('usa_headquarters'), 1, 40, 40);
  issueCommand(w, { tick: w.tick, player: 0, seq: seq++, type: 'build', typeIndex: T('china_swarm_launcher'), tileX: 2, tileY: 10 });
  step(w);
  const launcher = w.highWater - 1;
  assert.ok(w.constructionLeft[launcher] > 0);
  assert.equal(visionAt(w, 1, 10 * SIDE + 2), VISION_SEEN, 'the footprint, under construction');
  assert.equal(visionAt(w, 1, 10 * SIDE + 6), VISION_UNSEEN, 'only its footprint');
  assert.deepEqual(rememberedStructures(w, 1).map((m) => m.typeIndex), [T('china_swarm_launcher')]);
});

test('HUD: countdowns in the top bar for every player, warnings at 60 s and 10 s, the fire button and the public marker', () => {
  const mapJson = JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8'));
  const map = parseMapFile(mapJson);
  const session = createSession({ seed: 4, map, mapSources: {}, humanPlayer: 1, maxTicks: 20_000, factions: ['soviet', 'usa'] }, () => ({ player: 0, think() {} }));
  const w = session.world;
  let site = 0;
  while (!canPlaceStructure(w, 0, T('soviet_siege_cannon'), site % 60, Math.floor(site / 60))) site++;
  const cannon = spawnStructure(w, T('soviet_siege_cannon'), 0, site % 60, Math.floor(site / 60));
  session.step();
  let previous = takeSnapshot(session);
  assert.deepEqual(superweaponCountdowns(previous), [{ owner: 0, typeIndex: T('soviet_siege_cannon'), label: 'Siege Cannon', seconds: 320, state: 'charging' }]);
  const heard: string[] = [];
  while (superweaponCharge(w, cannon) > 0) {
    session.step();
    const latest = takeSnapshot(session);
    heard.push(...superweaponWarnings(previous, latest, 1));
    previous = latest;
  }
  assert.deepEqual(heard, ['Enemy Siege Cannon: 60 seconds', 'Enemy Siege Cannon: 10 seconds']);
  assert.equal(superweaponCountdowns(previous)[0].state, 'ready');
  const row = Array.from(previous.id).indexOf(cannon);
  assert.equal(fireButton(previous, 1, row), null, 'not the viewer’s');
  assert.deepEqual(fireButton(previous, 0, row), { label: 'Fire', enabled: true, seconds: 0, reason: null, reinforce: false });
  issueCommand(w, { tick: w.tick, player: 0, seq: 1_000, type: 'fire', structure: cannon, x: 10 * FP_ONE, y: 12 * FP_ONE } as AnyCommand);
  session.step();
  const fired = takeSnapshot(session);
  assert.deepEqual(superweaponWarnings(previous, fired, 1), ['Enemy Siege Cannon fired']);
  assert.deepEqual(strikeMarkers(fired), [{ owner: 0, typeIndex: T('soviet_siege_cannon'), x: 10, z: 12, radius: 6, seconds: 3, shotsLeft: 3, started: false }]);
});

test('Forward Post: a cheap drop-off that extends the build range and does not count for survival', () => {
  const w = world(['iraq', 'usa']);
  const hq = spawnStructure(w, T('iraq_headquarters'), 0, 2, 2); // centre (4, 4)
  assert.equal(canPlaceStructure(w, 0, T('iraq_gun_post'), 26, 2), false, 'beyond 14 tiles of the Headquarters');
  const post = spawnStructure(w, T('iraq_forward_post'), 0, 14, 2); // centre (15, 3)
  assert.equal(MATCH_UNIT_TYPES[T('iraq_forward_post')].structure!.dropOff, true);
  assert.deepEqual(MATCH_UNIT_TYPES[T('iraq_forward_post')].build, { cost: 350, ticks: 300, requires: [T('iraq_headquarters')] });
  assert.equal(canPlaceStructure(w, 0, T('iraq_gun_post'), 26, 2), true, 'within 14 tiles of the Forward Post');
  spawnStructure(w, T('usa_headquarters'), 1, 40, 40);
  w.hp[hq] = 0;
  step(w);
  assert.equal(w.alive[post], 0, 'the post alone keeps nobody in the match');
  assert.equal(w.defeated[0], 1);
});

/** A hand-made position where player 0 owns a charged superweapon; the brain thinks once. */
function aiFires(faction: string, build: (w: World) => void): { commands: AnyCommand[]; w: World } {
  const w = world([faction, 'usa']);
  build(w);
  const plan = MATCH_FACTIONS[factionIndex(faction)];
  const brain = createAiBrain({ player: 0, seed: 1, starts: [{ tileX: 2, tileY: 2 }, { tileX: 40, tileY: 40 }], faction: plan });
  const s = Array.from({ length: w.highWater }, (_, i) => i).find((i) => w.typeIndex[i] === plan.superweapon && w.alive[i] === 1)!;
  charge(w, s, FIRST + 200);
  while (w.tick % 15 !== 0) step(w);
  const commands: AnyCommand[] = [];
  brain.think(w, (_w, c) => commands.push(c));
  return { commands: commands.filter((c) => c.type === 'fire'), w };
}

test('the computer player fires a charged superweapon only at a known target', () => {
  // USA: the enemy Headquarters is not known yet, so the silo holds; once seen, it fires at it.
  const blind = aiFires('usa', (w) => {
    spawnStructure(w, T('usa_headquarters'), 0, 2, 2);
    spawnStructure(w, T('usa_fuel_cell_array'), 0, 8, 2);
    spawnStructure(w, T('usa_fuel_cell_array'), 0, 8, 5);
    spawnStructure(w, T('usa_research_lab'), 0, 12, 2);
    spawnStructure(w, T('usa_glide_strike_silo'), 0, 2, 8);
    spawnStructure(w, T('usa_headquarters'), 1, 40, 40);
  });
  assert.deepEqual(blind.commands, []);
  const seen = aiFires('usa', (w) => {
    spawnStructure(w, T('usa_headquarters'), 0, 2, 2);
    spawnStructure(w, T('usa_fuel_cell_array'), 0, 8, 2);
    spawnStructure(w, T('usa_fuel_cell_array'), 0, 8, 5);
    spawnStructure(w, T('usa_research_lab'), 0, 12, 2);
    spawnStructure(w, T('usa_glide_strike_silo'), 0, 2, 8);
    spawnStructure(w, T('china_headquarters'), 1, 40, 40);
    spawnUnit(w, T('usa_recon_car'), 0, at(36), at(38)); // a spotter
  });
  assert.equal(seen.commands.length, 1);
  const [memory] = rememberedStructures(seen.w, 0);
  assert.deepEqual(seen.commands.map((c) => c.type === 'fire' && [c.x, c.y]), [[memory.x, memory.y]]);
  // Iraq: the Reserve Depot at its own Forward Post nearest to the enemy start.
  const iraq = aiFires('iraq', (w) => {
    spawnStructure(w, T('iraq_headquarters'), 0, 2, 2);
    spawnStructure(w, T('iraq_reserve_depot'), 0, 2, 8);
    spawnStructure(w, T('iraq_forward_post'), 0, 20, 20);
    spawnUnit(w, T('iraq_generator_truck'), 0, at(10), at(3));
    spawnUnit(w, T('iraq_generator_truck'), 0, at(11), at(3));
    spawnStructure(w, T('usa_headquarters'), 1, 40, 40);
  });
  assert.deepEqual(iraq.commands.map((c) => c.type === 'fire' && [c.x, c.y]), [[21 * FP_ONE, 21 * FP_ONE]]);
});
