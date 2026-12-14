// The power grid and the defences of milestone 1 slice 4 (docs/design/milestone-1.md, sections 3.1,
// 2.2 to 2.5 and 4.2), in hand-made worlds on the match data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MATCH_ARMOR_TABLE, MATCH_FACTIONS, MATCH_UNIT_TYPES, factionIndex, matchTypeIndex } from '../src/data/match-data.ts';
import {
  FP_ONE,
  POWER_BLACKOUT,
  POWER_NORMAL,
  POWER_SHORT,
  createWorld,
  issueCommand,
  powerLevel,
  powerStatus,
  productionQueueLength,
  spawnStructure,
  spawnUnit,
  step,
  superweaponCountdownRuns,
  type World,
} from '../src/sim/index.ts';

const SIDE = 48;
const HALF_TILE = FP_ONE >> 1;
const T = (id: string) => matchTypeIndex(id);

/** An open 48 x 48 map, player p on team p with faction factions[p]. */
function world(factions: string[], credits = 10_000): World {
  return createWorld({
    seed: 7,
    map: { width: SIDE, height: SIDE, passable: new Uint8Array(SIDE * SIDE).fill(1) },
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: factions.map((_, p) => p),
    startCredits: credits,
    factions: MATCH_FACTIONS.map((faction) => faction.mechanisms),
    playerFactions: factions.map(factionIndex),
  });
}

function build(w: World, id: string, owner: number, tileX: number, tileY: number): number {
  return spawnStructure(w, T(id), owner, tileX, tileY);
}

function unit(w: World, id: string, owner: number, tileX: number, tileY: number): number {
  return spawnUnit(w, T(id), owner, tileX * FP_ONE + HALF_TILE, tileY * FP_ONE + HALF_TILE);
}

function steps(w: World, count: number): void {
  for (let k = 0; k < count; k++) step(w);
}

/** Ticks until the first unit of a one-entry queue appears. */
function ticksToTrain(w: World, structure: number, typeIndex: number): number {
  issueCommand(w, { tick: w.tick, player: 0, seq: w.tick, type: 'train', structure, typeIndex });
  const start = w.tick;
  step(w);
  while (productionQueueLength(w, structure) > 0) step(w);
  return w.tick - start;
}

test('levels: normal at supply >= demand (0 and 0 too), short down to half the demand, blackout below', () => {
  assert.equal(powerLevel(0, 0), POWER_NORMAL);
  assert.equal(powerLevel(40, 40), POWER_NORMAL);
  assert.equal(powerLevel(39, 40), POWER_SHORT);
  assert.equal(powerLevel(20, 40), POWER_SHORT);
  assert.equal(powerLevel(19, 40), POWER_BLACKOUT);
  assert.equal(powerLevel(0, 1), POWER_BLACKOUT);
});

test('each state sets the production speed: Patrol Soldier in 150 ticks normal, 200 short, 250 blackout', () => {
  // Iraq: Headquarters +20. Infantry Camp -10 (normal 20/10), plus a Motor Pool -20 (short 20/30), plus a Gun Post -20 (blackout 20/50).
  const w = world(['iraq', 'usa']);
  build(w, 'iraq_headquarters', 0, 2, 2);
  const camp = build(w, 'iraq_infantry_camp', 0, 8, 2);
  const soldier = T('iraq_patrol_soldier');
  steps(w, 1);
  assert.deepEqual(powerStatus(w, 0), { supply: 20, demand: 10, level: POWER_NORMAL, effective: POWER_NORMAL, graceLeft: 0, speed: 100, switchedOff: 0 });
  assert.equal(ticksToTrain(w, camp, soldier), 150);
  build(w, 'iraq_motor_pool', 0, 2, 8);
  steps(w, 1);
  assert.deepEqual([powerStatus(w, 0).level, powerStatus(w, 0).speed, powerStatus(w, 0).switchedOff], [POWER_SHORT, 75, 1]);
  assert.equal(ticksToTrain(w, camp, soldier), 200);
  build(w, 'iraq_gun_post', 0, 8, 8);
  steps(w, 1);
  assert.deepEqual([powerStatus(w, 0).level, powerStatus(w, 0).speed, powerStatus(w, 0).switchedOff], [POWER_BLACKOUT, 60, 1]);
  assert.equal(ticksToTrain(w, camp, soldier), 250);
  assert.equal(superweaponCountdownRuns(w, 0), false, 'the superweapon countdown pauses');
  assert.equal(superweaponCountdownRuns(w, 1), true);
});

test('construction follows the speed too, and a structure under construction neither supplies nor demands', () => {
  const w = world(['china', 'usa']);
  build(w, 'china_headquarters', 0, 2, 2);
  issueCommand(w, { tick: 0, player: 0, seq: 0, type: 'build', typeIndex: T('china_infantry_hall'), tileX: 8, tileY: 2 });
  steps(w, 360);
  assert.equal(powerStatus(w, 0).demand, 0, 'nothing while it is built');
  step(w);
  assert.equal(powerStatus(w, 0).demand, 10, 'complete after 360 ticks at full speed; it counts from the next power step');
  issueCommand(w, { tick: w.tick, player: 0, seq: 1, type: 'build', typeIndex: T('china_infantry_hall'), tileX: 2, tileY: 8 });
  steps(w, 360);
  assert.equal(powerStatus(w, 0).demand, 10, 'blackout: 60% speed, so not complete after 360 ticks');
  steps(w, 600 - 360 + 1);
  assert.equal(powerStatus(w, 0).demand, 20, 'complete after 600 ticks');
});

test('0 and 0: no deficit, no penalty, nothing switched off (the Soviet has no power layer at all)', () => {
  const w = world(['soviet', 'china']);
  build(w, 'soviet_headquarters', 0, 2, 2);
  build(w, 'soviet_tank_works', 0, 8, 2);
  build(w, 'soviet_gun_emplacement', 0, 2, 8);
  build(w, 'china_headquarters', 1, 30, 30);
  steps(w, 2);
  for (const player of [0, 1]) {
    assert.deepEqual(powerStatus(w, player), { supply: 0, demand: 0, level: POWER_NORMAL, effective: POWER_NORMAL, graceLeft: 0, speed: 100, switchedOff: 0 });
  }
});

test('USA grace: a deficit has no effect for 20 s; power back to normal resets the timer', () => {
  const w = world(['usa', 'china']);
  build(w, 'usa_headquarters', 0, 2, 2); // +30
  build(w, 'usa_vehicle_plant', 0, 8, 2); // -20
  build(w, 'usa_missile_battery', 0, 2, 8); // -25: 30 / 45, short
  steps(w, 1);
  assert.deepEqual(powerStatus(w, 0), { supply: 30, demand: 45, level: POWER_SHORT, effective: POWER_NORMAL, graceLeft: 600, speed: 100, switchedOff: 0 });
  steps(w, 599);
  assert.deepEqual([powerStatus(w, 0).effective, powerStatus(w, 0).graceLeft, powerStatus(w, 0).speed], [POWER_NORMAL, 1, 100], 'the last tick of grace');
  steps(w, 1);
  assert.deepEqual([powerStatus(w, 0).effective, powerStatus(w, 0).graceLeft, powerStatus(w, 0).speed, powerStatus(w, 0).switchedOff], [POWER_SHORT, 0, 75, 1]);
  const array = build(w, 'usa_fuel_cell_array', 0, 8, 8); // +40: 70 / 45
  steps(w, 1);
  assert.deepEqual([powerStatus(w, 0).level, powerStatus(w, 0).graceLeft, powerStatus(w, 0).speed], [POWER_NORMAL, 0, 100]);
  w.hp[array] = 0; // destroyed by the next tick's death step
  steps(w, 2);
  assert.deepEqual([powerStatus(w, 0).level, powerStatus(w, 0).effective, powerStatus(w, 0).graceLeft], [POWER_SHORT, POWER_NORMAL, 600], 'a full new grace');
});

test('China surplus: +15% speed at supply >= 150% of demand, none below; 0 supply gives no bonus', () => {
  const w = world(['china', 'usa']);
  build(w, 'china_headquarters', 0, 2, 2);
  steps(w, 1);
  assert.equal(powerStatus(w, 0).speed, 100, '0 and 0: no surplus');
  const hall = build(w, 'china_infantry_hall', 0, 8, 2); // -10
  build(w, 'china_grid_station', 0, 2, 8); // +100
  steps(w, 1);
  assert.equal(powerStatus(w, 0).speed, 115, '100 against 10');
  assert.equal(ticksToTrain(w, hall, T('china_rifle_trooper')), 105, '120 ticks at 115%');
  build(w, 'china_vehicle_works', 0, 14, 2); // -20
  build(w, 'china_cannon_tower', 0, 14, 8); // -25
  steps(w, 1);
  assert.equal(powerStatus(w, 0).speed, 115, '100 against 55: 181%');
  build(w, 'china_cannon_tower', 0, 20, 8); // -25: 100 against 80, 125%
  steps(w, 1);
  assert.deepEqual([powerStatus(w, 0).level, powerStatus(w, 0).speed], [POWER_NORMAL, 100]);
});

test('Iraq Generator Truck: +45 after standing still for 90 ticks, 0 while it moves, back 90 ticks after it stops', () => {
  const w = world(['iraq', 'usa']);
  build(w, 'iraq_headquarters', 0, 2, 2);
  const truck = unit(w, 'iraq_generator_truck', 0, 20, 20);
  steps(w, 90);
  assert.equal(powerStatus(w, 0).supply, 20, 'a new truck is not parked yet');
  steps(w, 1);
  assert.equal(powerStatus(w, 0).supply, 65, 'parked for 90 ticks');
  issueCommand(w, { tick: w.tick, player: 0, seq: 0, type: 'move', units: [truck], x: 30 * FP_ONE, y: 20 * FP_ONE });
  steps(w, 2);
  assert.equal(powerStatus(w, 0).supply, 20, 'moving');
  let moving = 0;
  while (w.state[truck] !== 0) {
    step(w);
    moving += 1;
    assert.equal(powerStatus(w, 0).supply, 20);
  }
  assert.ok(moving > 90, `the move took ${moving} ticks`);
  steps(w, 89);
  assert.equal(powerStatus(w, 0).supply, 20, 'not yet: 90 ticks after it stops');
  steps(w, 2);
  assert.equal(powerStatus(w, 0).supply, 65);
});

/** A defence and one enemy unit at `distance` tiles; runs until one dies. Returns the ticks and the defence's hit points left. */
function fight(factions: string[], setup: (w: World) => void, defenceId: string, enemyId: string, distance: number): { ticks: number; defenceHp: number; enemyHp: number } {
  const w = world(factions);
  setup(w);
  const defence = build(w, defenceId, 0, 20, 20);
  const enemy = unit(w, enemyId, 1, 21 + distance, 21);
  for (let tick = 0; tick < 3000; tick++) {
    step(w);
    if (w.alive[defence] !== 1 || w.alive[enemy] !== 1) break;
  }
  return { ticks: w.tick, defenceHp: w.alive[defence] === 1 ? w.hp[defence] : 0, enemyHp: w.alive[enemy] === 1 ? w.hp[enemy] : 0 };
}

// Shots to kill: damage times the armour percent of section 3.2, at the defence's cooldown. The
// defence acquires on its staggered tick (at most 10 ticks) and fires at once.
const DEFENCE_FIGHTS: [string, string[], string, string, number, (w: World) => void][] = [
  // 50 Rocket against heavy (175%): 87 a shot, 6 shots for 480 hit points, every 45 ticks.
  ['Missile Battery (USA, powered) kills a Strike Tank', ['usa', 'usa'], 'usa_missile_battery', 'usa_strike_tank', 5 * 45, (w) => build(w, 'usa_headquarters', 0, 2, 2)],
  // 45 Cannon against light (100%): 4 shots for 170, every 30 ticks.
  ['Cannon Tower (China, powered) kills a Fast Attack Car', ['china', 'iraq'], 'china_cannon_tower', 'iraq_fast_attack_car', 3 * 30, (w) => build(w, 'china_grid_station', 0, 2, 2)],
  // 60 Cannon against heavy (100%): 7 shots for 420, every 40 ticks; no power needed.
  ['Gun Emplacement (Soviet, unpowered) kills a Cavalry Tank', ['soviet', 'iraq'], 'soviet_gun_emplacement', 'iraq_cavalry_tank', 6 * 40, () => {}],
  // 50 Cannon against infantry (20%): 10 a shot, 12 shots for 120, every 35 ticks.
  ['Gun Post (Iraq, powered) kills a Motor Rifleman', ['iraq', 'soviet'], 'iraq_gun_post', 'soviet_motor_rifleman', 11 * 35, (w) => build(w, 'iraq_headquarters', 0, 2, 2)],
];

for (const [label, factions, defenceId, enemyId, fireTicks, setup] of DEFENCE_FIGHTS) {
  test(`fight: ${label} in ${fireTicks} ticks of fire after it acquires`, () => {
    const result = fight(factions, setup, defenceId, enemyId, 5);
    assert.equal(result.enemyHp, 0, `${enemyId} dies`);
    assert.ok(result.defenceHp > 0, `${defenceId} survives`);
    assert.ok(result.ticks >= fireTicks + 1 && result.ticks <= fireTicks + 11, `took ${result.ticks} ticks`);
  });
}

test('a powered defence without power does not fire (the USA one only once its grace runs out)', () => {
  // No power structure: each defence's demand against no supply is a blackout.
  const china = fight(['china', 'iraq'], () => {}, 'china_cannon_tower', 'iraq_fast_attack_car', 5);
  assert.deepEqual([china.ticks, china.enemyHp], [3000, 170], 'a dark Cannon Tower never fires at the car that shoots it');
  assert.ok(china.defenceHp < 6000); // its max HP (1,200 before the slice 11 balance pass)
  const iraq = fight(['iraq', 'soviet'], () => {}, 'iraq_gun_post', 'soviet_motor_rifleman', 5);
  assert.deepEqual([iraq.ticks, iraq.enemyHp], [3000, 120], 'nor a dark Gun Post');
  const usa = fight(['usa', 'usa'], () => {}, 'usa_missile_battery', 'usa_strike_tank', 5);
  assert.equal(usa.enemyHp, 0, 'in its 20 s of grace the dark Missile Battery still kills the tank');
});
