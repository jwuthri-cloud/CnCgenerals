// Milestone 1, slice 2: the shared damage table, target flags and fight times
// (docs/design/milestone-1.md, section 3.2).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  ARMOR_CLASSES,
  ARMOR_TABLE,
  DAMAGE_TYPES,
  RAW_UNIT_DATA,
  TILE,
  UNIT_TYPES,
  unitTypeIndex,
  validateUnitData,
} from '../src/data/index.ts';
import { createWorld, entityTarget, spawnUnit, step } from '../src/sim/index.ts';
import type { UnitTypeDef } from '../src/sim/index.ts';
import { openMap } from './helpers/tiny-world.ts';

const DESIGN_TABLE: Record<string, Record<string, number>> = {
  bullet: { infantry: 100, light: 50, heavy: 20, structure: 20, air: 50 },
  cannon: { infantry: 20, light: 100, heavy: 100, structure: 50, air: 0 },
  rocket: { infantry: 20, light: 100, heavy: 175, structure: 50, air: 100 },
  blast: { infantry: 175, light: 100, heavy: 50, structure: 175, air: 0 },
  flak: { infantry: 50, light: 50, heavy: 20, structure: 20, air: 175 },
};

function percent(damageType: string, armorClass: string): number {
  return ARMOR_TABLE[DAMAGE_TYPES.indexOf(damageType)][ARMOR_CLASSES.indexOf(armorClass)];
}

function rawCopy(): typeof RAW_UNIT_DATA {
  return structuredClone(RAW_UNIT_DATA);
}

test('the shared table is the 5 x 5 table of the design, by name', () => {
  assert.deepEqual([...DAMAGE_TYPES], Object.keys(DESIGN_TABLE));
  assert.deepEqual([...ARMOR_CLASSES], Object.keys(DESIGN_TABLE.bullet));
  for (const [damageType, row] of Object.entries(DESIGN_TABLE)) {
    for (const [armorClass, value] of Object.entries(row)) assert.equal(percent(damageType, armorClass), value, `${damageType} vs ${armorClass}`);
  }
});

test('the table accepts only the percents 0, 20, 50, 100 and 175', () => {
  for (const bad of [10, 25, 150, 200]) {
    const raw = rawCopy();
    raw.armorTable.bullet.light = bad;
    assert.throws(() => validateUnitData(raw), /armorTable\.bullet\.light: expected one of 0, 20, 50, 100, 175/);
  }
  const raw = rawCopy();
  raw.armorTable.bullet.light = 175;
  assert.doesNotThrow(() => validateUnitData(raw));
});

test('the table fails on an unknown or a missing armour class or damage type', () => {
  const extraClass = rawCopy() as unknown as { armorTable: Record<string, Record<string, number>> };
  extraClass.armorTable.flak.naval = 50;
  assert.throws(() => validateUnitData(extraClass), /armorTable\.flak: unknown key "naval"/);
  const missing = rawCopy() as unknown as { armorTable: Record<string, unknown> };
  delete missing.armorTable.flak;
  assert.throws(() => validateUnitData(missing), /armorTable: missing key "flak"/);
});

test('a weapon needs a known target flag: ground, air or both', () => {
  const air = 1 << ARMOR_CLASSES.indexOf('air');
  const all = (1 << ARMOR_CLASSES.length) - 1;
  const masks = (['ground', 'air', 'both'] as const).map((flag) => {
    const raw = rawCopy();
    raw.unitTypes[0].weapon.targets = flag;
    return validateUnitData(raw).unitTypes[0].weapon?.targets;
  });
  assert.deepEqual(masks, [all & ~air, air, all]);
  const unknown = rawCopy() as unknown as { unitTypes: { weapon: Record<string, unknown> }[] };
  unknown.unitTypes[0].weapon.targets = 'naval';
  assert.throws(() => validateUnitData(unknown), /weapon\.targets: unknown name "naval"/);
  const missing = rawCopy() as unknown as { unitTypes: { weapon: Record<string, unknown> }[] };
  delete missing.unitTypes[0].weapon.targets;
  assert.throws(() => validateUnitData(missing), /weapon: missing key "targets"/);
});

test('the four test units use the new types and flags', () => {
  const summary = RAW_UNIT_DATA.unitTypes.map((unit) => [unit.id, unit.weapon.damageType, unit.weapon.targets]);
  assert.deepEqual(summary, [
    ['infantry_rifle', 'bullet', 'ground'],
    ['infantry_rocket', 'rocket', 'both'],
    ['vehicle_scout', 'bullet', 'ground'],
    ['vehicle_tank', 'cannon', 'ground'],
  ]);
});

// --- In the simulation ---------------------------------------------------------------------

const AIR_DUMMY: UnitTypeDef = { id: 'air_dummy', armorClass: ARMOR_CLASSES.indexOf('air'), maxHp: 500, radius: 256, speed: 64, sight: 6 * TILE, weapon: null };
/** The tank's hull without its gun: the fight-time tests measure one side's damage alone. */
const TANK = UNIT_TYPES[unitTypeIndex('vehicle_tank')];
const TANK_HULL: UnitTypeDef = { ...TANK, id: 'tank_hull', weapon: null };
const TYPES = [...UNIT_TYPES, AIR_DUMMY, TANK_HULL];
const AIR = TYPES.length - 2;
const HULL = TYPES.length - 1;

function world() {
  return createWorld({ seed: 3, map: openMap(24, 24), unitTypes: TYPES, armorTable: ARMOR_TABLE, playerTeams: [0, 1] });
}

test('a weapon never acquires a target its flag excludes: rifles ignore aircraft, rockets take them', () => {
  const w = world();
  const rifle = spawnUnit(w, unitTypeIndex('infantry_rifle'), 0, 10 * TILE, 10 * TILE);
  const rocket = spawnUnit(w, unitTypeIndex('infantry_rocket'), 0, 10 * TILE, 11 * TILE);
  const aircraft = spawnUnit(w, AIR, 1, 12 * TILE, 10 * TILE);
  for (let t = 0; t < 30; t++) step(w);
  assert.equal(entityTarget(w, rifle), -1);
  assert.equal(entityTarget(w, rocket), aircraft);
  assert.ok(w.hp[aircraft] < AIR_DUMMY.maxHp);
});

/** Ticks from the first hit on a tank hull to its death, with `count` shooters of `typeId` in range. */
function killTicks(typeId: string, count: number): number {
  const w = world();
  const hull = spawnUnit(w, HULL, 1, 12 * TILE, 12 * TILE);
  for (let k = 0; k < count; k++) spawnUnit(w, unitTypeIndex(typeId), 0, 8 * TILE, (10 + k) * TILE);
  let firstHit = -1;
  for (let t = 0; t < 30 * 300; t++) {
    step(w);
    if (firstHit < 0 && w.hp[hull] < TANK.maxHp) firstHit = w.tick;
    if (w.alive[hull] !== 1) return w.tick - firstHit;
  }
  throw new Error(`${count} ${typeId} did not kill the tank hull in 300 s`);
}

/** Volleys of `count` shooters needed for the tank's hit points, the first at tick 0. */
function formulaTicks(typeId: string, count: number): number {
  const weapon = UNIT_TYPES[unitTypeIndex(typeId)].weapon!;
  const perShot = Math.max(1, Math.trunc((weapon.damage * percent(DAMAGE_TYPES[weapon.damageType], 'heavy')) / 100));
  const volleys = Math.ceil(TANK.maxHp / (perShot * count));
  return (volleys - 1) * weapon.cooldownTicks;
}

/** Shooters acquire on staggered ticks (ACQUIRE_INTERVAL 8), so their volleys may spread by up to 7 ticks. */
function assertFightTime(typeId: string, count: number, expectedTicks: number): number {
  assert.equal(formulaTicks(typeId, count), expectedTicks);
  const ticks = killTicks(typeId, count);
  assert.ok(ticks >= expectedTicks && ticks <= expectedTicks + 7, `${count} ${typeId}: ${ticks} ticks, formula ${expectedTicks}`);
  return ticks;
}

test('right counter: Rocket (175%) kills a heavy tank fast', () => {
  // 40 x 175% = 70 a shot: 6 shots. Five teams need 2 volleys, 1.5 s.
  assertFightTime('infantry_rocket', 5, 45);
});

test('wrong counter: Bullet (20%) barely scratches a heavy tank', () => {
  // 12 x 20% = 2 a shot: 200 shots. Five riflemen need 40 volleys, about 20 s; one alone 100 s.
  const five = assertFightTime('infantry_rifle', 5, 585);
  assertFightTime('infantry_rifle', 1, 2985);
  assert.ok(five > 10 * killTicks('infantry_rocket', 5));
});
