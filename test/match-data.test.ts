import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ARMOR_TABLE, TILE, UNIT_TYPES } from '../src/data/index.ts';
import {
  MATCH_ARMOR_TABLE,
  MATCH_DATA,
  MATCH_START,
  MATCH_UNIT_TYPES,
  RAW_MATCH_DATA,
  matchTypeIndex,
  validateMatchData,
} from '../src/data/match-data.ts';

const COMBAT_IDS = ['infantry_rifle', 'infantry_rocket', 'vehicle_scout', 'vehicle_tank'];

test('the match data holds the types of section 5 in order', () => {
  assert.deepEqual(
    MATCH_UNIT_TYPES.map((unitType) => unitType.id),
    ['headquarters', 'barracks', 'factory', 'harvester', ...COMBAT_IDS],
  );
  assert.deepEqual(MATCH_ARMOR_TABLE, ARMOR_TABLE);
  assert.equal(matchTypeIndex('factory'), 2);
  assert.throws(() => matchTypeIndex('tower'), /unknown match type id "tower"/);
});

test('structures have the footprint, cost, prerequisites and products of section 5', () => {
  const structureClass = MATCH_DATA.armorClasses.indexOf('structure');
  const expected = [
    { id: 'headquarters', footprint: 4, maxHp: 3000, cost: 3000, ticks: 1800, requires: [], produces: ['harvester'], dropOff: true },
    { id: 'barracks', footprint: 3, maxHp: 1200, cost: 500, ticks: 450, requires: ['headquarters'], produces: ['infantry_rifle', 'infantry_rocket'], dropOff: false },
    { id: 'factory', footprint: 3, maxHp: 1800, cost: 1200, ticks: 750, requires: ['barracks'], produces: ['vehicle_scout', 'vehicle_tank'], dropOff: false },
  ];
  for (const row of expected) {
    const unitType = MATCH_UNIT_TYPES[matchTypeIndex(row.id)];
    assert.equal(unitType.armorClass, structureClass, row.id);
    assert.equal(unitType.weapon, null, row.id);
    assert.equal(unitType.maxHp, row.maxHp, row.id);
    assert.equal(unitType.radius, row.footprint * 512, row.id);
    assert.equal(unitType.speed, 0, row.id);
    assert.deepEqual(unitType.structure, {
      footprint: row.footprint,
      dropOff: row.dropOff,
      produces: row.produces.map(matchTypeIndex),
    });
    assert.deepEqual(unitType.build, { cost: row.cost, ticks: row.ticks, requires: row.requires.map(matchTypeIndex) });
    assert.equal(unitType.harvester, undefined, row.id);
  }
});

test('the harvester and the combat units match section 5', () => {
  assert.deepEqual(MATCH_UNIT_TYPES[matchTypeIndex('harvester')], {
    id: 'harvester',
    armorClass: MATCH_DATA.armorClasses.indexOf('light'),
    maxHp: 300,
    radius: 512,
    speed: 72,
    sight: 5 * TILE,
    weapon: null,
    harvester: { capacity: 250, gatherTicks: 90 },
    build: { cost: 500, ticks: 300, requires: [] },
  });
  const builds: Record<string, [number, number]> = {
    infantry_rifle: [100, 150],
    infantry_rocket: [200, 210],
    vehicle_scout: [400, 300],
    vehicle_tank: [800, 450],
  };
  for (const id of COMBAT_IDS) {
    const base = UNIT_TYPES.find((unitType) => unitType.id === id);
    const [cost, ticks] = builds[id];
    assert.deepEqual(MATCH_UNIT_TYPES[matchTypeIndex(id)], { ...base, build: { cost, ticks, requires: [] } }, id);
  }
});

test('the match constants are those of section 5', () => {
  assert.deepEqual(MATCH_START, {
    credits: 2500,
    maxUnitsPerPlayer: 80,
    structure: matchTypeIndex('headquarters'),
    harvester: matchTypeIndex('harvester'),
    harvesterCount: 2,
  });
});

// Each change to a copy of the raw data must be rejected with the given message.
type Raw = {
  unitTypes: Record<string, unknown>[];
  start: Record<string, unknown>;
  [key: string]: unknown;
};

function rawCopy(): Raw {
  return structuredClone(RAW_MATCH_DATA) as unknown as Raw;
}

function unit(raw: Raw, id: string): Record<string, unknown> {
  const entry = raw.unitTypes.find((candidate) => candidate.id === id);
  if (entry === undefined) throw new Error(`test: no raw type ${id}`);
  return entry;
}

function block(raw: Raw, id: string, key: 'structure' | 'harvester' | 'build'): Record<string, unknown> {
  return unit(raw, id)[key] as Record<string, unknown>;
}

const BAD_DATA: [string, (raw: Raw) => void, RegExp][] = [
  ['unknown root key', (raw) => { raw.extra = 1; }, /at root: unknown key "extra"/],
  ['missing start', (raw: Record<string, unknown>) => { delete raw.start; }, /at root: missing key "start"/],
  ['unknown unit key', (raw) => { unit(raw, 'barracks').power = 5; }, /unitTypes\[1\]: unknown key "power"/],
  ['missing build key', (raw) => { delete unit(raw, 'harvester').build; }, /unitTypes\[3\]: missing key "build"/],
  ['cost as text', (raw) => { block(raw, 'factory', 'build').cost = '1200'; }, /unitTypes\[2\].build.cost: expected an integer, got "1200"/],
  ['negative cost', (raw) => { block(raw, 'factory', 'build').cost = -1; }, /build.cost: expected a value in \[0, 1000000\], got -1/],
  ['zero build ticks', (raw) => { block(raw, 'barracks', 'build').ticks = 0; }, /build.ticks: expected a value in \[1, 100000\], got 0/],
  ['footprint 9', (raw) => { block(raw, 'barracks', 'structure').footprint = 9; }, /structure.footprint: expected a value in \[1, 8\], got 9/],
  ['dropOff as number', (raw) => { block(raw, 'barracks', 'structure').dropOff = 1; }, /structure.dropOff: expected a boolean, got number/],
  ['structure radius', (raw) => { unit(raw, 'barracks').radius = 1024; }, /unitTypes\[1\].radius: a structure with footprint 3 needs radius 1536, got 1024/],
  ['structure speed', (raw) => { unit(raw, 'factory').speed = 10; }, /unitTypes\[2\].speed: a structure needs speed 0, got 10/],
  ['unit speed 0', (raw) => { unit(raw, 'vehicle_tank').speed = 0; }, /unitTypes\[7\].speed: expected a value in \[1, 1024\], got 0/],
  ['zero capacity', (raw) => { block(raw, 'harvester', 'harvester').capacity = 0; }, /harvester.capacity: expected a value in \[1, 1000000\], got 0/],
  ['zero gather ticks', (raw) => { block(raw, 'harvester', 'harvester').gatherTicks = 0; }, /harvester.gatherTicks: expected a value in \[1, 100000\], got 0/],
  [
    'armed harvester',
    (raw) => { unit(raw, 'harvester').weapon = { damage: 5, damageType: 'bullet', targets: 'ground', range: 1024, cooldownTicks: 10 }; },
    /unitTypes\[3\].harvester: a harvester cannot have a weapon/,
  ],
  [
    'structure harvester',
    (raw) => { unit(raw, 'barracks').harvester = { capacity: 10, gatherTicks: 10 }; },
    /unitTypes\[1\].harvester: a structure cannot be a harvester/,
  ],
  ['produces unknown id', (raw) => { block(raw, 'barracks', 'structure').produces = ['infantry_laser']; }, /produces\[0\]: unknown name "infantry_laser"/],
  ['produces a structure', (raw) => { block(raw, 'headquarters', 'structure').produces = ['barracks']; }, /unitTypes\[0\].structure.produces\[0\]: barracks is a structure/],
  ['produces a type without build', (raw) => { unit(raw, 'vehicle_scout').build = null; }, /unitTypes\[2\].structure.produces\[0\]: vehicle_scout has no build block/],
  ['produces twice', (raw) => { block(raw, 'factory', 'structure').produces = ['vehicle_tank', 'vehicle_tank']; }, /produces\[1\]: duplicate id "vehicle_tank"/],
  ['requires a unit', (raw) => { block(raw, 'factory', 'build').requires = ['harvester']; }, /unitTypes\[2\].build.requires\[0\]: harvester is not a structure/],
  ['requires as text', (raw) => { block(raw, 'factory', 'build').requires = 'barracks'; }, /build.requires: expected an array, got string/],
  ['duplicate id', (raw) => { unit(raw, 'factory').id = 'barracks'; }, /unitTypes\[2\].id: duplicate id "barracks"/],
  ['unknown armor class', (raw) => { unit(raw, 'factory').armorClass = 'concrete'; }, /unitTypes\[2\].armorClass: unknown name "concrete"/],
  ['start type not a structure', (raw) => { raw.start.structure = 'harvester'; }, /start.structure: harvester is not a structure/],
  ['start harvester not a harvester', (raw) => { raw.start.harvester = 'vehicle_scout'; }, /start.harvester: vehicle_scout is not a harvester/],
  ['start credits negative', (raw) => { raw.start.credits = -5; }, /start.credits: expected a value in \[0, 1000000000\], got -5/],
  ['unit cap 0', (raw) => { raw.start.maxUnitsPerPlayer = 0; }, /start.maxUnitsPerPlayer: expected a value in \[1, 10000\], got 0/],
  ['start key unknown', (raw) => { raw.start.power = 5; }, /at start: unknown key "power"/],
];

test('valid raw data passes and gives the exported data', () => {
  assert.deepEqual(validateMatchData(rawCopy()), MATCH_DATA);
});

for (const [label, change, message] of BAD_DATA) {
  test(`bad match data is rejected: ${label}`, () => {
    const raw = rawCopy();
    change(raw);
    assert.throws(() => validateMatchData(raw), message);
  });
}
