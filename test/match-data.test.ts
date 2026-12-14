// The match data of milestone 1 slice 3 (docs/design/milestone-1.md, sections 2, 4 and 5): four
// faction files of one shape, strictly validated, on the shared damage table.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ARMOR_TABLE, TILE } from '../src/data/index.ts';
import {
  FACTION_IDS,
  MATCH_ARMOR_TABLE,
  MATCH_DATA,
  MATCH_FACTIONS,
  MATCH_START,
  MATCH_TYPE_NAMES,
  MATCH_UNIT_TYPES,
  RAW_MATCH_DATA,
  factionIndex,
  matchTypeIndex,
  validateMatchData,
} from '../src/data/match-data.ts';

const ARMOR = (name: string) => MATCH_DATA.armorClasses.indexOf(name);

test('the four factions in file order, each with its own types, all on the shared damage table', () => {
  assert.deepEqual(FACTION_IDS, ['usa', 'china', 'soviet', 'iraq']);
  assert.deepEqual(MATCH_ARMOR_TABLE, ARMOR_TABLE);
  assert.deepEqual(
    MATCH_FACTIONS.map((faction) => faction.types.length),
    // Slice 9: USA and China each gain a type summoned by a rank power.
    [21, 21, 18, 21],
  );
  MATCH_FACTIONS.forEach((faction, f) => {
    for (const t of faction.types) {
      assert.equal(MATCH_UNIT_TYPES[t].faction, f, MATCH_UNIT_TYPES[t].id);
      assert.ok(MATCH_UNIT_TYPES[t].id.startsWith(`${faction.id}_`));
    }
  });
  assert.equal(MATCH_TYPE_NAMES.length, MATCH_UNIT_TYPES.length);
  assert.equal(factionIndex('iraq'), 3);
  assert.throws(() => factionIndex('rome'), /unknown faction id "rome"/);
  assert.throws(() => matchTypeIndex('tower'), /unknown match type id "tower"/);
});

test('the match constants of section 4: 3,000 credits, a cap of 80, two harvesters', () => {
  assert.deepEqual(MATCH_START, { credits: 3000, maxUnitsPerPlayer: 80, harvesterCount: 2 });
});

test('each faction starts with its Headquarters and harvester, and builds the infantry, the vehicle, the tech, then the air building (Iraq: a Forward Post before the tech)', () => {
  const ids = (list: readonly number[]) => list.map((t) => MATCH_UNIT_TYPES[t].id);
  assert.deepEqual(
    MATCH_FACTIONS.map((f) => [MATCH_UNIT_TYPES[f.startStructure].id, MATCH_UNIT_TYPES[f.startHarvester].id, ...ids(f.buildOrder)]),
    [
      ['usa_headquarters', 'usa_cargo_hauler', 'usa_training_ground', 'usa_vehicle_plant', 'usa_research_lab', 'usa_flight_line'],
      ['china_headquarters', 'china_ore_loader', 'china_infantry_hall', 'china_vehicle_works', 'china_planning_bureau', 'china_drone_hangar'],
      ['soviet_headquarters', 'soviet_ore_carrier', 'soviet_muster_hall', 'soviet_tank_works', 'soviet_engineering_bureau', 'soviet_rotor_pad'],
      ['iraq_headquarters', 'iraq_ore_runner', 'iraq_infantry_camp', 'iraq_motor_pool', 'iraq_forward_post', 'iraq_staff_college', 'iraq_jet_apron'],
    ],
  );
});

test('structures of section 4.2: hit points, cost, time; only Iraq makes every structure a drop-off', () => {
  // Hit points: 5 times the first guesses of section 4.2 since the slice 11 balance pass.
  const rows: [string, number, number, number, boolean][] = [
    ['usa_headquarters', 15000, 3000, 1800, true],
    ['usa_training_ground', 6000, 500, 450, false],
    ['usa_vehicle_plant', 9000, 1200, 750, false],
    ['china_headquarters', 16000, 3000, 1800, true],
    ['china_infantry_hall', 5500, 400, 360, false],
    ['china_vehicle_works', 9000, 1000, 660, false],
    ['soviet_headquarters', 19000, 3000, 1800, true],
    ['soviet_muster_hall', 7000, 550, 450, false],
    ['soviet_tank_works', 11000, 1400, 840, false],
    ['iraq_headquarters', 15000, 3000, 1800, true],
    ['iraq_infantry_camp', 5000, 450, 360, true],
    ['iraq_motor_pool', 8000, 1100, 660, true],
  ];
  for (const [id, maxHp, cost, ticks, dropOff] of rows) {
    const type = MATCH_UNIT_TYPES[matchTypeIndex(id)];
    assert.deepEqual([type.maxHp, type.build?.cost, type.build?.ticks, type.structure?.dropOff, type.structure?.survival], [maxHp, cost, ticks, dropOff, true], id);
    assert.equal(type.armorClass, ARMOR('structure'), id);
  }
});

test('power of section 4.2: supply and demand, power structures count for survival, defences do not', () => {
  const power = (id: string) => MATCH_UNIT_TYPES[matchTypeIndex(id)].power;
  assert.deepEqual(
    ['usa_headquarters', 'usa_fuel_cell_array', 'usa_training_ground', 'usa_vehicle_plant', 'usa_missile_battery'].map(power),
    [30, 40, -10, -20, -25],
  );
  assert.deepEqual(['china_headquarters', 'china_grid_station', 'china_infantry_hall', 'china_vehicle_works', 'china_cannon_tower'].map(power), [
    undefined,
    100,
    -10,
    -20,
    -25,
  ]);
  assert.deepEqual(['iraq_headquarters', 'iraq_generator_truck', 'iraq_infantry_camp', 'iraq_motor_pool', 'iraq_gun_post'].map(power), [20, 45, -10, -20, -20]);
  for (const id of MATCH_FACTIONS[2].types.map((t) => MATCH_UNIT_TYPES[t].id)) assert.equal(power(id), undefined, `${id}: the Soviet has no power layer`);
  const rows: [string, number, number, number, number, number, string, number, string, boolean][] = [
    // id, hp (5 times section 4.2's guess since the slice 11 balance pass), cost, ticks, footprint, damage, type, range in tiles, targets, powered
    ['usa_missile_battery', 5000, 900, 600, 2, 50, 'rocket', 9, 'both', true],
    ['china_cannon_tower', 6000, 600, 450, 2, 45, 'cannon', 8, 'ground', true],
    ['soviet_gun_emplacement', 8000, 700, 450, 2, 60, 'cannon', 8, 'ground', false],
    ['iraq_gun_post', 5000, 550, 360, 2, 50, 'cannon', 7, 'ground', true],
  ];
  const mask = { ground: 0b01111, both: 0b11111 } as Record<string, number>;
  for (const [id, maxHp, cost, ticks, footprint, damage, kind, range, targets, powered] of rows) {
    const type = MATCH_UNIT_TYPES[matchTypeIndex(id)];
    assert.deepEqual([type.maxHp, type.build?.cost, type.build?.ticks, type.structure?.footprint, type.structure?.survival], [maxHp, cost, ticks, footprint, false], id);
    assert.equal(type.structure?.powered, powered ? true : undefined, id);
    assert.deepEqual([type.weapon?.damage, type.weapon?.damageType, type.weapon?.range, type.weapon?.targets], [damage, MATCH_DATA.damageTypes.indexOf(kind), range * TILE, mask[targets]], id);
    assert.equal(type.sight, range * TILE, `${id}: a defence sees exactly its range`);
  }
  assert.equal(MATCH_UNIT_TYPES[matchTypeIndex('iraq_gun_post')].structure?.dropOff, true, 'every Iraq structure is a drop-off');
  for (const id of ['usa_fuel_cell_array', 'china_grid_station']) assert.equal(MATCH_UNIT_TYPES[matchTypeIndex(id)].structure?.survival, true, id);
  const truck = MATCH_UNIT_TYPES[matchTypeIndex('iraq_generator_truck')];
  assert.deepEqual([truck.maxHp, truck.build?.cost, truck.build?.ticks, truck.speed, truck.weapon, truck.vehicle], [300, 450, 270, 90, null, true]);
  assert.ok(MATCH_UNIT_TYPES[MATCH_FACTIONS[3].startStructure].structure?.produces.includes(matchTypeIndex('iraq_generator_truck')), 'trained at the Iraq HQ');
  assert.deepEqual(
    MATCH_FACTIONS.map((f) => [f.powerSource === -1 ? null : MATCH_UNIT_TYPES[f.powerSource].id, MATCH_UNIT_TYPES[f.defence].id, f.defenceCount]),
    [
      ['usa_fuel_cell_array', 'usa_missile_battery', 2],
      ['china_grid_station', 'china_cannon_tower', 2],
      [null, 'soviet_gun_emplacement', 2],
      ['iraq_generator_truck', 'iraq_gun_post', 2],
    ],
  );
});

test('harvester shapes of section 4.1: load, gather time, speed, armour', () => {
  const rows: [string, number, number, number, string, number][] = [
    ['usa_cargo_hauler', 300, 75, 80, 'light', 700],
    // Slice 11 balance pass: Ore Loader load 150 -> 200, Ore Runner 200 -> 170; AI habits: Ore Loader 200 -> 170,
    // Ore Runner 170 -> 200 (docs/unity/round-log.md, "AI habits").
    ['china_ore_loader', 170, 45, 96, 'light', 350],
    ['soviet_ore_carrier', 500, 120, 56, 'heavy', 1000],
    ['iraq_ore_runner', 200, 60, 110, 'light', 550],
  ];
  for (const [id, capacity, gatherTicks, speed, armour, cost] of rows) {
    const type = MATCH_UNIT_TYPES[matchTypeIndex(id)];
    assert.deepEqual(
      [type.harvester, type.speed, type.armorClass, type.build?.cost, type.weapon, type.vehicle],
      [{ capacity, gatherTicks }, speed, ARMOR(armour), cost, null, true],
      id,
    );
  }
});

test('weapons of section 4.1: indirect fire with minimum range and splash, the AA trucks hit air only', () => {
  const howitzer = MATCH_UNIT_TYPES[matchTypeIndex('usa_guided_howitzer')].weapon;
  assert.deepEqual(howitzer, {
    damage: 120,
    damageType: MATCH_DATA.damageTypes.indexOf('blast'),
    targets: 0b01111,
    range: 13 * TILE,
    cooldownTicks: 150,
    minRange: 4 * TILE,
    splash: TILE,
    indirect: true,
  });
  assert.equal(MATCH_UNIT_TYPES[matchTypeIndex('iraq_air_defence_truck')].weapon?.targets, 1 << ARMOR('air'));
  assert.equal(MATCH_UNIT_TYPES[matchTypeIndex('soviet_assault_gunner')].weapon?.splash, TILE);
  assert.equal(MATCH_UNIT_TYPES[matchTypeIndex('soviet_assault_gunner')].weapon?.indirect, false);
  assert.equal(MATCH_UNIT_TYPES[matchTypeIndex('usa_rifleman')].vehicle, undefined, 'infantry is not a vehicle');
});

test('repair units and the faction mechanisms come out as the simulation shapes', () => {
  assert.deepEqual(MATCH_UNIT_TYPES[matchTypeIndex('usa_repair_truck')].repair, { range: 3 * TILE, hpPerSecond: 6, single: false });
  assert.deepEqual(MATCH_UNIT_TYPES[matchTypeIndex('iraq_recovery_crew')].repair, { range: 2 * TILE, hpPerSecond: 8, single: true });
  const off = {
    learningEvery: 0,
    learningPercent: 0,
    learningMaxPercent: 0,
    fieldRepairCapPercent: 0,
    fieldRepairDelayTicks: 0,
    fieldRepairPercentPerSecond: 0,
    refundPercent: 0,
    sharedXpPercent: 0,
    sharedXpRadius: 0,
    hardeningPercent: 0,
    powerGraceTicks: 0,
    powerSurplusPercent: 0,
    powerSurplusSpeed: 0,
    powerParkTicks: 0,
    contractsPercent: 0,
  };
  assert.deepEqual(
    MATCH_FACTIONS.map((faction) => faction.mechanisms),
    [
      { ...off, powerGraceTicks: 600, contractsPercent: 50 },
      { ...off, learningEvery: 5, learningPercent: 4, learningMaxPercent: 20, powerSurplusPercent: 150, powerSurplusSpeed: 115 },
      { ...off, fieldRepairCapPercent: 50, fieldRepairDelayTicks: 150, fieldRepairPercentPerSecond: 2, hardeningPercent: 50 },
      // The refund: 25, 15 after the slice 11 balance pass, 25 again with the AI habits.
      { ...off, refundPercent: 25, sharedXpPercent: 25, sharedXpRadius: 4 * TILE, powerParkTicks: 90 },
    ],
  );
});

test('the army mix weights only own army types; with aircraft in the game, the anti-air trucks are trained too', () => {
  MATCH_FACTIONS.forEach((faction) => {
    faction.armyWeight.forEach((weight, t) => {
      if (weight > 0) assert.ok(faction.types.includes(t) && MATCH_UNIT_TYPES[t].structure === undefined && MATCH_UNIT_TYPES[t].harvester === undefined);
    });
  });
  assert.equal(MATCH_FACTIONS[1].armyWeight[matchTypeIndex('china_aa_missile_carrier')], 1);
  assert.equal(MATCH_FACTIONS[3].armyWeight[matchTypeIndex('iraq_air_defence_truck')], 1);
  // The unarmed Spotter Drone is not trained by the computer player.
  assert.equal(MATCH_FACTIONS[1].armyWeight[matchTypeIndex('china_spotter_drone')], 0);
});

test('valid raw data passes and gives the exported data', () => {
  assert.deepEqual(validateMatchData(structuredClone(RAW_MATCH_DATA)), MATCH_DATA);
});

// ---- bad data ----

type RawFaction = { types: Record<string, unknown>[]; [key: string]: unknown };
type Raw = { factions: RawFaction[]; start: Record<string, unknown>; [key: string]: unknown };

function rawCopy(): Raw {
  return structuredClone(RAW_MATCH_DATA) as unknown as Raw;
}

function faction(raw: Raw, id: string): RawFaction {
  const entry = raw.factions.find((candidate) => candidate.id === id);
  if (entry === undefined) throw new Error(`test: no raw faction ${id}`);
  return entry;
}

function type(raw: Raw, id: string): Record<string, unknown> {
  const entry = raw.factions.flatMap((f) => f.types).find((candidate) => candidate.id === id);
  if (entry === undefined) throw new Error(`test: no raw type ${id}`);
  return entry;
}

function block(raw: Raw, id: string, key: string): Record<string, unknown> {
  return type(raw, id)[key] as Record<string, unknown>;
}

function record(value: unknown): Record<string, unknown> {
  return value as Record<string, unknown>;
}

const BAD_DATA: [string, (raw: Raw) => void, RegExp][] = [
  ['unknown root key', (raw) => { raw.extra = 1; }, /at root: unknown key "extra"/],
  ['missing factions', (raw) => { delete (raw as Record<string, unknown>).factions; }, /at root: missing key "factions"/],
  ['unknown faction key', (raw) => { faction(raw, 'china').power = 'surplus'; }, /factions\[1\]: unknown key "power"/],
  ['unknown mechanism key', (raw) => { record(faction(raw, 'usa').mechanisms).grace = 20; }, /factions\[0\].mechanisms: unknown key "grace"/],
  ['unknown drop-off rule', (raw) => { record(faction(raw, 'usa').mechanisms).dropOff = 'anywhere'; }, /mechanisms.dropOff: unknown name "anywhere"/],
  ['learning without a percent', (raw) => { delete record(record(faction(raw, 'china').mechanisms).productionLearning).percent; }, /productionLearning: missing key "percent"/],
  ['refund above 100', (raw) => { record(faction(raw, 'iraq').mechanisms).recoveryRefundPercent = 101; }, /recoveryRefundPercent: expected a value in \[0, 100\], got 101/],
  ['duplicate faction id', (raw) => { raw.factions.push(structuredClone(raw.factions[0])); }, /factions\[4\].types\[0\].id: duplicate id "usa_headquarters"/],
  ['unknown type key', (raw) => { type(raw, 'usa_rifleman').power = 5; }, /factions\[0\].types\[8\]: unknown key "power"/],
  ['missing type key', (raw) => { delete type(raw, 'usa_rifleman').repair; }, /factions\[0\].types\[8\]: missing key "repair"/],
  ['id of another faction', (raw) => { type(raw, 'usa_rifleman').id = 'china_rifleman'; }, /expected an id that starts with "usa_", got "china_rifleman"/],
  ['missing name', (raw) => { type(raw, 'usa_rifleman').name = ''; }, /types\[8\].name: expected a non-empty trimmed text/],
  ['unused type', (raw) => { block(raw, 'usa_training_ground', 'structure').produces = ['usa_rifleman', 'usa_missile_team']; }, /no structure of the faction produces usa_long_rifle; an unused type/],
  ['produces another faction', (raw) => { block(raw, 'usa_training_ground', 'structure').produces = ['china_rifle_trooper']; }, /produces\[0\]: unknown name "china_rifle_trooper"/],
  ['produces a structure', (raw) => { block(raw, 'usa_headquarters', 'structure').produces = ['usa_training_ground', 'usa_cargo_hauler']; }, /produces\[0\]: usa_training_ground is a structure/],
  ['requires a unit', (raw) => { block(raw, 'usa_vehicle_plant', 'build').requires = ['usa_rifleman']; }, /build.requires\[0\]: usa_rifleman is not a structure/],
  ['dropOff under any_structure', (raw) => { block(raw, 'iraq_motor_pool', 'structure').dropOff = true; }, /the faction makes every structure a drop-off; expected null/],
  ['dropOff null under listed', (raw) => { block(raw, 'usa_vehicle_plant', 'structure').dropOff = null; }, /structure.dropOff: expected a boolean, got object/],
  ['survival missing', (raw) => { delete block(raw, 'usa_vehicle_plant', 'structure').survival; }, /structure: missing key "survival"/],
  ['footprint 9', (raw) => { block(raw, 'usa_training_ground', 'structure').footprint = 9; }, /structure.footprint: expected a value in \[1, 8\], got 9/],
  ['structure radius', (raw) => { type(raw, 'usa_training_ground').radius = 1024; }, /a structure with footprint 3 needs radius 1536, got 1024/],
  ['structure class on a unit', (raw) => { type(raw, 'usa_rifleman').armorClass = 'structure'; }, /a structure, and only a structure, has the armour class "structure"/],
  ['weapon without indirect', (raw) => { delete block(raw, 'usa_rifleman', 'weapon').indirect; }, /weapon: missing key "indirect"/],
  ['minimum range at the range', (raw) => { block(raw, 'usa_guided_howitzer', 'weapon').minRange = 13 * TILE; }, /weapon.minRange: expected a value in \[0, 13311\], got 13312/],
  ['direct fire beyond sight', (raw) => { block(raw, 'usa_guided_howitzer', 'weapon').indirect = false; }, /range 13312 exceeds sight 7168; only an indirect weapon may outrange its sight/],
  ['armed harvester', (raw) => { type(raw, 'usa_cargo_hauler').repair = { range: 1024, hpPerSecond: 1, targets: 'all' }; }, /harvester: a harvester is a unit without a weapon or a repair block/],
  ['repair targets', (raw) => { block(raw, 'usa_repair_truck', 'repair').targets = 'some'; }, /repair.targets: unknown name "some"/],
  ['no build block', (raw) => { type(raw, 'usa_rifleman').build = null; }, /types\[8\].build: expected an object, got null/],
  ['start harvester not a harvester', (raw) => { record(faction(raw, 'usa').start).harvester = 'usa_rifleman'; }, /start.structure: usa_headquarters must be a drop-off structure that trains the start harvester/],
  ['build order of a unit', (raw) => { record(faction(raw, 'usa').ai).buildOrder = ['usa_rifleman']; }, /ai.buildOrder\[0\]: usa_rifleman is not a structure to build/],
  ['army mix of a structure', (raw) => { record(record(faction(raw, 'usa').ai).armyMix).usa_vehicle_plant = 1; }, /ai.armyMix: unknown key "usa_vehicle_plant"/],
  ['army mix missing a unit', (raw) => { delete record(record(faction(raw, 'usa').ai).armyMix).usa_long_rifle; }, /ai.armyMix: missing key "usa_long_rifle"/],
  ['unknown power model', (raw) => { record(faction(raw, 'usa').mechanisms).power = { model: 'nuclear' }; }, /mechanisms.power.model: unknown name "nuclear"/],
  ['grace without its ticks', (raw) => { record(faction(raw, 'usa').mechanisms).power = { model: 'grace' }; }, /mechanisms.power: missing key "graceTicks"/],
  ['surplus speed of 100', (raw) => { record(record(faction(raw, 'china').mechanisms).power).speedPercent = 100; }, /power.speedPercent: expected a value in \[101, 1000\], got 100/],
  ['power under the model none', (raw) => { block(raw, 'soviet_muster_hall', 'structure').power = -10; }, /the faction has no power layer; expected no power/],
  ['mobile power on an armed unit', (raw) => { record(record(faction(raw, 'iraq').mechanisms).power).unit = 'iraq_wheel_gun'; }, /iraq_wheel_gun must be a unit without a weapon/],
  ['powered without a weapon', (raw) => { block(raw, 'usa_fuel_cell_array', 'structure').powered = true; }, /only a structure with a weapon is powered/],
  ['structure power missing', (raw) => { delete block(raw, 'usa_vehicle_plant', 'structure').power; }, /structure: missing key "power"/],
  ['defence sight beyond range', (raw) => { type(raw, 'usa_missile_battery').sight = 10 * TILE; }, /a structure with a weapon sees exactly its range 9216/],
  ['power source that gives no power', (raw) => { record(faction(raw, 'usa').ai).power = 'usa_training_ground'; }, /ai.power: usa_training_ground does not supply power/],
  ['power source missing on a grid', (raw) => { record(faction(raw, 'china').ai).power = null; }, /ai.power: a faction with a power layer names its power source/],
  ['defence without a weapon', (raw) => { record(faction(raw, 'usa').ai).defence = 'usa_fuel_cell_array'; }, /ai.defence: usa_fuel_cell_array is not a structure with a weapon/],
  ['upgrade of another faction', (raw) => { (faction(raw, 'usa').upgrades as Record<string, unknown>[])[0].id = 'china_smart_grid'; }, /upgrades\[0\].id: expected an id that starts with "usa_"/],
  ['upgrade without a type', (raw) => { (faction(raw, 'usa').upgrades as Record<string, unknown>[])[2].applies = 'damage_types'; }, /upgrades\[2\].to: the upgrade changes no type of its faction/],
  ['player stat on types', (raw) => { (faction(raw, 'china').upgrades as Record<string, unknown>[])[0].applies = 'units'; }, /stat "harvest" needs applies "player"/],
  ['upgrade text missing', (raw) => { delete (faction(raw, 'usa').upgrades as Record<string, unknown>[])[0].text; }, /upgrades\[0\]: missing key "text"/],
  ['ai upgrade unknown', (raw) => { record(faction(raw, 'usa').ai).upgrades = ['usa_teleport']; }, /ai.upgrades\[0\]: unknown name "usa_teleport"/],
  ['tech building that trains', (raw) => { faction(raw, 'usa').tech = 'usa_training_ground'; }, /tech: usa_training_ground must be a structure that counts for survival and trains nothing/],
  ['income building that counts for survival', (raw) => { record(faction(raw, 'usa').income).structure = 'usa_fuel_cell_array'; }, /income.structure: usa_fuel_cell_array must be a structure that does not count for survival/],
  ['income that grows without a cap', (raw) => { record(faction(raw, 'soviet').income).cap = 10; }, /a pay that grows needs a cap above credits/],
  ['start credits negative', (raw) => { raw.start.credits = -5; }, /start.credits: expected a value in \[0, 1000000000\], got -5/],
  ['start key unknown', (raw) => { raw.start.structure = 'usa_headquarters'; }, /at start: unknown key "structure"/],
];

for (const [label, change, message] of BAD_DATA) {
  test(`bad match data is rejected: ${label}`, () => {
    const raw = rawCopy();
    change(raw);
    assert.throws(() => validateMatchData(raw), message);
  });
}
