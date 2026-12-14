// Page logic: the command bar and top bar model (play-spec section 10).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MATCH_DATA, MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import { RESEARCH_DONE, RESEARCH_QUEUED, type UnitTypeDef } from '../src/sim/index.ts';
import {
  TYPE_LABELS,
  buildButtons,
  formatClock,
  isHeadquarters,
  playerStats,
  powerView,
  queueOf,
  selectionRings,
  shownBuildButtons,
  summarize,
  trainButtons,
} from '../src/play/hud-model.ts';
import { createMatchView } from '../src/play/view.ts';
import { fixed, footprintCentre, makeSnapshot, type EntitySpec } from './helpers/snapshots.ts';

const HQ = matchTypeIndex('usa_headquarters');
const BARRACKS = matchTypeIndex('usa_training_ground');
const FACTORY = matchTypeIndex('usa_vehicle_plant');
const HARVESTER = matchTypeIndex('usa_cargo_hauler');
const RIFLE = matchTypeIndex('usa_rifleman');
const ROCKET = matchTypeIndex('usa_missile_team');
const SCOUT = matchTypeIndex('usa_recon_car');
const TANK = matchTypeIndex('usa_strike_tank');
const LONG_RIFLE = matchTypeIndex('usa_long_rifle');
const CAP = 80;
/** A unit of player 0 and one of player 1: the snapshot then tells each player's faction (USA). */
const PRESENT = [
  { id: 90, typeIndex: HARVESTER, owner: 0, x: fixed(30), y: fixed(30) },
  { id: 91, typeIndex: HARVESTER, owner: 1, x: fixed(32), y: fixed(30) },
];

function structure(id: number, owner: number, typeIndex: number, tileX: number, extra: Partial<EntitySpec> = {}): EntitySpec {
  const footprint = MATCH_UNIT_TYPES[typeIndex].structure!.footprint;
  return { id, typeIndex, owner, x: footprintCentre(tileX, footprint), y: footprintCentre(4, footprint), ...extra };
}

function unit(id: number, owner: number, typeIndex: number, extra: Partial<EntitySpec> = {}): EntitySpec {
  return { id, typeIndex, owner, x: fixed(10 + id), y: fixed(20), ...extra };
}

function reasons(buttons: { reason: string | null }[]): (string | null)[] {
  return buttons.map((b) => b.reason);
}

test('labels of the USA types come from the faction file', () => {
  assert.deepEqual(
    MATCH_UNIT_TYPES.slice(0, 16).map((unitType) => TYPE_LABELS[unitType.id]),
    [
      'Headquarters',
      'Training Ground',
      'Vehicle Plant',
      'Fuel Cell Array',
      'Missile Battery',
      'Research Lab',
      'Oil Well',
      'Cargo Hauler',
      'Rifleman',
      'Missile Team',
      'Recon Car',
      'Strike Tank',
      'Repair Truck',
      'Long Rifle',
      'Missile Car',
      'Guided Howitzer',
    ],
  );
  assert.equal(TYPE_LABELS[MATCH_UNIT_TYPES[matchTypeIndex('iraq_motor_pool')].id], 'Motor Pool');
});

test("buildButtons: only the player's faction's structures", () => {
  const china = matchTypeIndex('china_ore_loader');
  const snapshot = makeSnapshot({ credits: [10_000, 0], entities: [{ id: 0, typeIndex: china, owner: 0, x: fixed(30), y: fixed(30) }] });
  assert.deepEqual(
    buildButtons(snapshot, 0, MATCH_UNIT_TYPES).map((b) => b.id),
    ['china_headquarters', 'china_infantry_hall', 'china_vehicle_works', 'china_grid_station', 'china_cannon_tower', 'china_planning_bureau', 'china_coal_mine', 'china_drone_hangar', 'china_swarm_launcher'],
  );
});

test('isHeadquarters: the structure that trains the harvester, in every faction', () => {
  const headquarters = MATCH_UNIT_TYPES.filter((unitType) => isHeadquarters(unitType, MATCH_UNIT_TYPES)).map((unitType) => unitType.id);
  assert.deepEqual(headquarters, ['usa_headquarters', 'china_headquarters', 'soviet_headquarters', 'iraq_headquarters']);
});

test('shownBuildButtons: with nothing or the headquarters selected; none for units or another structure', () => {
  const snapshot = makeSnapshot({
    credits: [10_000, 0],
    entities: [structure(0, 0, HQ, 2), structure(1, 0, BARRACKS, 10), unit(2, 0, RIFLE)],
  });
  const all = buildButtons(snapshot, 0, MATCH_UNIT_TYPES);
  assert.equal(all.length, 9);
  assert.equal(all[8].id, 'usa_glide_strike_silo', 'the superweapon is a headquarters button too (slice 10)');
  assert.deepEqual(shownBuildButtons(snapshot, 0, MATCH_UNIT_TYPES, 'none', -1), all);
  assert.deepEqual(shownBuildButtons(snapshot, 0, MATCH_UNIT_TYPES, 'structure', 0), all);
  assert.deepEqual(shownBuildButtons(snapshot, 0, MATCH_UNIT_TYPES, 'structure', 1), []);
  assert.deepEqual(shownBuildButtons(snapshot, 0, MATCH_UNIT_TYPES, 'structure', -1), []);
  assert.deepEqual(shownBuildButtons(snapshot, 0, MATCH_UNIT_TYPES, 'units', -1), []);
});

test('buildButtons: one per buildable structure type, ascending, with cost, seconds and hotkeys', () => {
  const buttons = buildButtons(makeSnapshot({ credits: [10_000, 0], entities: PRESENT }), 0, MATCH_UNIT_TYPES);
  assert.deepEqual(
    buttons.map((b) => [b.typeIndex, b.id, b.label, b.cost, b.seconds, b.hotkey]),
    [
      [HQ, 'usa_headquarters', 'Headquarters', 3000, 60, 'Z'],
      [BARRACKS, 'usa_training_ground', 'Training Ground', 500, 15, 'X'],
      [FACTORY, 'usa_vehicle_plant', 'Vehicle Plant', 1200, 25, 'C'],
      [matchTypeIndex('usa_fuel_cell_array'), 'usa_fuel_cell_array', 'Fuel Cell Array', 400, 10, 'V'],
      [matchTypeIndex('usa_missile_battery'), 'usa_missile_battery', 'Missile Battery', 900, 20, 'B'],
      [matchTypeIndex('usa_research_lab'), 'usa_research_lab', 'Research Lab', 1500, 30, 'N'],
      [matchTypeIndex('usa_oil_well'), 'usa_oil_well', 'Oil Well', 1600, 25, 'M'], // 2,700 before the slice 11 balance pass
      [matchTypeIndex('usa_flight_line'), 'usa_flight_line', 'Flight Line', 1400, 30, 'Q'],
      [matchTypeIndex('usa_glide_strike_silo'), 'usa_glide_strike_silo', 'Glide Strike Silo', 4500, 90, 'W'],
    ],
  );
});

test('buildButtons: requires (with the missing labels) comes before credits', () => {
  const nothing = buildButtons(makeSnapshot({ credits: [100, 0], entities: PRESENT }), 0, MATCH_UNIT_TYPES);
  assert.deepEqual(reasons(nothing), ['credits', 'requires', 'requires', 'requires', 'requires', 'requires', 'requires', 'requires', 'requires']);
  assert.deepEqual(nothing[1].missing, ['Headquarters']);
  assert.deepEqual(nothing[2].missing, ['Training Ground']);
  assert.equal(nothing[1].enabled, false);

  const withHq = buildButtons(makeSnapshot({ credits: [600, 0], entities: [structure(0, 0, HQ, 2)] }), 0, MATCH_UNIT_TYPES);
  assert.deepEqual(reasons(withHq), ['credits', null, 'requires', null, 'credits', 'requires', 'credits', 'requires', 'requires']);
  assert.deepEqual(withHq[5].missing, ['Vehicle Plant']);
  assert.deepEqual(withHq[1].missing, []);
  assert.equal(withHq[1].enabled, true);
});

test('buildButtons: a structure under construction or of another player satisfies nothing', () => {
  const snapshot = makeSnapshot({
    credits: [5000, 5000],
    entities: [structure(0, 0, HQ, 2, { constructionLeft: 10 }), structure(1, 1, HQ, 10), structure(2, 1, BARRACKS, 20)],
  });
  assert.deepEqual(reasons(buildButtons(snapshot, 0, MATCH_UNIT_TYPES)), [null, 'requires', 'requires', 'requires', 'requires', 'requires', 'requires', 'requires', 'requires']);
  assert.deepEqual(reasons(buildButtons(snapshot, 1, MATCH_UNIT_TYPES)), [null, null, null, null, null, 'requires', null, 'requires', 'requires']);
});

test('trainButtons: one per produced type with hotkeys by position; empty for anything but a complete own structure', () => {
  const snapshot = makeSnapshot({
    credits: [5000, 5000],
    entities: [
      structure(0, 0, BARRACKS, 2),
      structure(1, 0, BARRACKS, 8, { constructionLeft: 5 }),
      structure(2, 1, BARRACKS, 14),
      unit(3, 0, RIFLE),
      structure(4, 0, HQ, 20),
    ],
  });
  const buttons = trainButtons(snapshot, 0, MATCH_UNIT_TYPES, CAP, 0);
  assert.deepEqual(
    buttons.map((b) => [b.typeIndex, b.label, b.cost, b.seconds, b.hotkey, b.enabled]),
    [
      [RIFLE, 'Rifleman', 120, 5, 'Z', true],
      [ROCKET, 'Missile Team', 300, 8, 'X', true],
      [LONG_RIFLE, 'Long Rifle', 400, 10, 'C', false],
    ],
  );
  assert.deepEqual(trainButtons(snapshot, 0, MATCH_UNIT_TYPES, CAP, 1), [], 'under construction');
  assert.deepEqual(trainButtons(snapshot, 0, MATCH_UNIT_TYPES, CAP, 2), [], "another player's structure");
  assert.deepEqual(trainButtons(snapshot, 0, MATCH_UNIT_TYPES, CAP, 3), [], 'a unit');
  assert.deepEqual(
    trainButtons(snapshot, 0, MATCH_UNIT_TYPES, CAP, 4).map((b) => b.typeIndex),
    [HARVESTER],
  );
  assert.throws(() => trainButtons(snapshot, 0, MATCH_UNIT_TYPES, CAP, 5), /outside/);
});

test('trainButtons: credits, then queue-full, then unit-cap', () => {
  const full = [RIFLE, RIFLE, RIFLE, RIFLE, RIFLE];
  const at = (credits: number, queue: number[], cap: number) =>
    reasons(trainButtons(makeSnapshot({ credits: [credits, 0], entities: [structure(0, 0, BARRACKS, 2, { queue })] }), 0, MATCH_UNIT_TYPES, cap, 0));
  // The Long Rifle needs the Research Lab (section 2.5): requires comes before every other reason.
  assert.deepEqual(at(150, [], CAP), [null, 'credits', 'requires']);
  assert.deepEqual(at(50, full, 5), ['credits', 'credits', 'requires'], 'credits before queue-full and unit-cap');
  assert.deepEqual(at(5000, full, 5), ['queue-full', 'queue-full', 'requires'], 'queue-full before unit-cap');
  assert.deepEqual(at(5000, [RIFLE, RIFLE], 2), ['unit-cap', 'unit-cap', 'requires']);
  assert.deepEqual(at(5000, [RIFLE, RIFLE], 3), [null, null, 'requires']);
});

test('trainButtons: the cost and the credits check use the snapshot cost after production learning', () => {
  const list = MATCH_UNIT_TYPES[RIFLE].build!.cost;
  const snapshot = makeSnapshot({ credits: [list - 1, 0], entities: [structure(0, 0, BARRACKS, 2)] });
  const unitCosts = Int32Array.from({ length: 2 * MATCH_UNIT_TYPES.length }, (_, k) => MATCH_UNIT_TYPES[k % MATCH_UNIT_TYPES.length].build?.cost ?? 0);
  unitCosts[RIFLE] = list - 10;
  const before = trainButtons(snapshot, 0, MATCH_UNIT_TYPES, CAP, 0)[0];
  assert.deepEqual([before.cost, before.reason], [list, 'credits'], 'no unitCosts: list price');
  const after = trainButtons({ ...snapshot, unitCosts }, 0, MATCH_UNIT_TYPES, CAP, 0)[0];
  assert.deepEqual([after.cost, after.reason], [list - 10, null]);
});

test('trainButtons: requires comes first, with the missing labels', () => {
  // A variant of the match data in which the tank also needs a barracks.
  const types: UnitTypeDef[] = MATCH_UNIT_TYPES.map((unitType, i) =>
    i === TANK ? { ...unitType, build: { ...unitType.build!, requires: [BARRACKS] } } : unitType,
  );
  const snapshot = makeSnapshot({ credits: [10, 0], entities: [structure(0, 0, FACTORY, 2)] });
  const buttons = trainButtons(snapshot, 0, types, CAP, 0);
  assert.deepEqual(reasons(buttons), ['credits', 'requires', 'credits', 'credits', 'requires']);
  assert.deepEqual(buttons[1].missing, ['Training Ground']);
  assert.deepEqual(buttons.slice(0, 2).map((b) => b.typeIndex), [SCOUT, TANK]);
});

test('the unit cap counts live non-structure units plus every queue entry of the player', () => {
  const entities = [
    structure(0, 0, BARRACKS, 2, { queue: [RIFLE] }),
    structure(1, 0, HQ, 8, { queue: [HARVESTER, HARVESTER] }),
    unit(2, 0, HARVESTER),
    unit(3, 0, TANK),
    unit(4, 1, RIFLE),
    structure(5, 1, BARRACKS, 20, { queue: [RIFLE, RIFLE, RIFLE] }),
  ];
  const snapshot = makeSnapshot({ credits: [5000, 5000], entities });
  // 1 + 2 queued, 2 units: 5.
  assert.deepEqual(reasons(trainButtons(snapshot, 0, MATCH_UNIT_TYPES, 5, 0)), ['unit-cap', 'unit-cap', 'requires']);
  assert.deepEqual(reasons(trainButtons(snapshot, 0, MATCH_UNIT_TYPES, 6, 0)), [null, null, 'requires']);
});

test('queueOf: entries, progress of the first entry, waiting', () => {
  const entities = [
    structure(0, 0, BARRACKS, 2, { queue: [ROCKET, RIFLE], queueTicksLeft: 63 }),
    structure(1, 0, BARRACKS, 8, { queue: [RIFLE], queueTicksLeft: 0 }),
    structure(2, 0, BARRACKS, 14),
  ];
  const snapshot = makeSnapshot({ entities });
  assert.deepEqual(queueOf(snapshot, 0, MATCH_UNIT_TYPES), {
    entries: [
      { typeIndex: ROCKET, label: 'Missile Team' },
      { typeIndex: RIFLE, label: 'Rifleman' },
    ],
    progress: 1 - 63 / 240,
    waiting: false,
  });
  assert.deepEqual(queueOf(snapshot, 1, MATCH_UNIT_TYPES), { entries: [{ typeIndex: RIFLE, label: 'Rifleman' }], progress: 1, waiting: true });
  assert.deepEqual(queueOf(snapshot, 2, MATCH_UNIT_TYPES), { entries: [], progress: 0, waiting: false });
});

test('summarize: titles, groups by ascending type, details for one entity', () => {
  const entities = [
    structure(0, 0, BARRACKS, 2, { hp: 500, constructionLeft: 90 }),
    unit(1, 0, TANK, { hp: 700 }),
    unit(2, 0, RIFLE, { hp: 80 }),
    unit(3, 0, RIFLE, { hp: 60 }),
    unit(4, 0, RIFLE, { hp: 50 }),
    unit(5, 0, HARVESTER, { hp: 300, cargo: 120 }),
    structure(6, 0, HQ, 20, { hp: 3000 }),
  ];
  const snapshot = makeSnapshot({ entities });
  const rifleMax = MATCH_UNIT_TYPES[RIFLE].maxHp;
  const tankMax = MATCH_UNIT_TYPES[TANK].maxHp;

  const riflemen = summarize(snapshot, [2, 3, 4], MATCH_UNIT_TYPES);
  assert.equal(riflemen.title, '3 Riflemen');
  assert.deepEqual(riflemen.groups, [{ typeIndex: RIFLE, label: 'Rifleman', count: 3, hp: 190, maxHp: 3 * rifleMax }]);
  assert.equal(riflemen.single, null);

  const mixed = summarize(snapshot, [4, 1, 2, 3, 5], MATCH_UNIT_TYPES);
  assert.equal(mixed.title, '5 units');
  assert.deepEqual(mixed.groups.map((g) => [g.typeIndex, g.count]), [[HARVESTER, 1], [RIFLE, 3], [TANK, 1]]);

  const tank = summarize(snapshot, [1], MATCH_UNIT_TYPES);
  assert.equal(tank.title, 'Strike Tank');
  assert.deepEqual(tank.single, { hp: 700, maxHp: tankMax, level: 0, levelName: '', cargo: null, construction: null });

  assert.deepEqual(summarize(snapshot, [5], MATCH_UNIT_TYPES).single, { hp: 300, maxHp: 450, level: 0, levelName: '', cargo: { carried: 120, capacity: 300 }, construction: null });
  assert.deepEqual(summarize(snapshot, [0], MATCH_UNIT_TYPES), {
    title: 'Training Ground',
    // Max HP 6,000: 1,200 before the slice 11 balance pass.
    groups: [{ typeIndex: BARRACKS, label: 'Training Ground', count: 1, hp: 500, maxHp: 6000 }],
    single: { hp: 500, maxHp: 6000, level: 0, levelName: '', cargo: null, construction: 1 - 90 / 450 },
  });
  assert.equal(summarize(snapshot, [6], MATCH_UNIT_TYPES).single?.construction, null);
  assert.deepEqual(summarize(snapshot, [], MATCH_UNIT_TYPES), { title: '', groups: [], single: null });
  assert.equal(summarize(makeSnapshot({ entities: [unit(0, 0, SCOUT), unit(1, 0, SCOUT)] }), [0, 1], MATCH_UNIT_TYPES).title, '2 Recon Cars');
});

test('playerStats: credits, live units, the cap, structures, defeat', () => {
  const entities = [structure(0, 0, HQ, 2, { queue: [HARVESTER] }), structure(1, 0, BARRACKS, 8, { constructionLeft: 3 }), unit(2, 0, RIFLE), unit(3, 1, RIFLE)];
  const snapshot = makeSnapshot({ credits: [1234, 99], defeated: [0, 1], entities });
  assert.deepEqual(playerStats(snapshot, 0, MATCH_UNIT_TYPES, CAP), { credits: 1234, units: 1, unitCap: CAP, structures: 2, defeated: false });
  assert.deepEqual(playerStats(snapshot, 1, MATCH_UNIT_TYPES, CAP), { credits: 99, units: 1, unitCap: CAP, structures: 0, defeated: true });
  assert.throws(() => playerStats(snapshot, 2, MATCH_UNIT_TYPES, CAP), /not a player/);
});

test('formatClock: game time as m:ss', () => {
  assert.equal(formatClock(0), '0:00');
  assert.equal(formatClock(29), '0:00');
  assert.equal(formatClock(30), '0:01');
  assert.equal(formatClock(1800), '1:00');
  assert.equal(formatClock(30 * 125 + 29), '2:05');
  assert.equal(formatClock(216_000), '120:00');
  assert.throws(() => formatClock(-1), /non-negative/);
  assert.throws(() => formatClock(1.5), /non-negative/);
});

test('selectionRings: a ring per unit at its interpolated position, a square per structure; gone entities are skipped', () => {
  const view = createMatchView(1);
  view.push(makeSnapshot({ tick: 1, entities: [unit(0, 0, TANK, { x: fixed(4), y: fixed(6) })] }), 0);
  view.push(
    makeSnapshot({ tick: 2, entities: [unit(0, 0, TANK, { x: fixed(6), y: fixed(8) }), structure(1, 0, BARRACKS, 10)] }),
    33,
  );
  const rings = selectionRings(
    view,
    [
      { id: 0, serial: 1 },
      { id: 1, serial: 1 },
      { id: 2, serial: 1 },
    ],
    MATCH_UNIT_TYPES,
    0.5,
  );
  assert.deepEqual(rings, [
    { x: 5, z: 7, size: (2.6 * MATCH_UNIT_TYPES[TANK].radius) / 1024, square: false },
    { x: 11.5, z: 5.5, size: 3, square: true },
  ]);
});

test('powerView: the bar, the grace in whole seconds, the tooltip list and the minimap switch', () => {
  // Per player: supply, demand, level, effective, grace ticks left, speed, switched off.
  const snapshot = makeSnapshot({ credits: [0, 0, 0], power: [30, 45, 1, 0, 451, 100, 0, 20, 50, 2, 2, 0, 60, 1, 0, 0, 0, 0, 0, 100, 0] });
  assert.deepEqual(powerView(snapshot, 0), { shown: true, supply: 30, demand: 45, level: 'short', graceSeconds: 16, speed: 100, switchedOff: [], minimap: true });
  assert.deepEqual(powerView(snapshot, 1), {
    shown: true,
    supply: 20,
    demand: 50,
    level: 'blackout',
    graceSeconds: 0,
    speed: 60,
    switchedOff: ['Powered defences', 'Minimap', 'Superweapon countdown'],
    minimap: false,
  });
  assert.equal(powerView(snapshot, 2).shown, false, '0 and 0: no power layer to show');
  assert.equal(powerView(snapshot, 2).minimap, true);
  assert.throws(() => powerView(snapshot, 3), /player 3 is not a player/);
});

test('trainButtons of a tech building: one research button per upgrade with its exact effect text; researched, researching, credits, queue-full', () => {
  const LAB = matchTypeIndex('usa_research_lab');
  const U = MATCH_DATA.upgrades.length;
  const code = (id: string) => MATCH_UNIT_TYPES.length + MATCH_DATA.upgrades.findIndex((u) => u.id === id);
  const snapshot = makeSnapshot({ credits: [1200, 0], entities: [structure(0, 0, LAB, 2, { queue: [code('usa_smart_grid')], queueTicksLeft: 300 })] });
  const upgrades = new Uint8Array(2 * U);
  upgrades[MATCH_DATA.upgrades.findIndex((u) => u.id === 'usa_smart_grid')] = RESEARCH_QUEUED;
  upgrades[MATCH_DATA.upgrades.findIndex((u) => u.id === 'usa_long_range_optics')] = RESEARCH_DONE;
  const buttons = trainButtons({ ...snapshot, upgrades }, 0, MATCH_UNIT_TYPES, CAP, 0);
  assert.deepEqual(
    buttons.map((b) => [b.typeIndex, b.id, b.label, b.cost, b.seconds, b.hotkey, b.reason, b.effect]),
    [
      [code('usa_smart_grid'), 'usa_smart_grid', 'Smart Grid', 600, 20, 'Z', 'researching', 'Fuel Cell Array +10 power'],
      [code('usa_long_range_optics'), 'usa_long_range_optics', 'Long-Range Optics', 1000, 30, 'X', 'researched', 'All units +2 tiles sight'],
      [code('usa_reactive_plating'), 'usa_reactive_plating', 'Reactive Plating', 1500, 45, 'C', 'credits', 'Vehicles and aircraft +15% max HP'],
      [code('usa_precision_munitions'), 'usa_precision_munitions', 'Precision Munitions', 1800, 50, 'V', 'credits', 'Rocket weapons +12% damage'],
    ],
  );
  // The research shows as the building's queue: its name and its progress.
  assert.deepEqual(queueOf(snapshot, 0, MATCH_UNIT_TYPES), { entries: [{ typeIndex: code('usa_smart_grid'), label: 'Smart Grid' }], progress: 0.5, waiting: false });
  const full = makeSnapshot({ credits: [9000, 0], entities: [structure(0, 0, LAB, 2, { queue: [RIFLE, RIFLE, RIFLE, RIFLE, RIFLE] })] });
  assert.deepEqual(reasons(trainButtons(full, 0, MATCH_UNIT_TYPES, CAP, 0)), ['queue-full', 'queue-full', 'queue-full', 'queue-full']);
});

test('summarize reads the max hit points with upgrades from the snapshot', () => {
  const snapshot = makeSnapshot({ credits: [0, 0], entities: [unit(0, 0, TANK, { hp: 500 })] });
  assert.equal(summarize(snapshot, [0], MATCH_UNIT_TYPES).single?.maxHp, MATCH_UNIT_TYPES[TANK].maxHp);
  assert.equal(summarize({ ...snapshot, maxHp: Int32Array.of(552) }, [0], MATCH_UNIT_TYPES).single?.maxHp, 552);
});

test('summarize names the veterancy level of a single unit from the snapshot', () => {
  const snapshot = makeSnapshot({ credits: [0, 0], entities: [unit(0, 0, TANK, { hp: 500 })] });
  assert.deepEqual([summarize(snapshot, [0], MATCH_UNIT_TYPES).single?.level, summarize(snapshot, [0], MATCH_UNIT_TYPES).single?.levelName], [0, '']);
  const names = [1, 2, 3].map((level) => summarize({ ...snapshot, level: Int32Array.of(level) }, [0], MATCH_UNIT_TYPES).single?.levelName);
  assert.deepEqual(names, ['Seasoned', 'Proven', 'Ace']);
});
