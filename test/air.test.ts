// Aircraft and anti-air of milestone 1 slice 8 (docs/design/milestone-1.md, section 3.5), in
// hand-made worlds on the match data: the air layer, target flags, jet pads (pads full, building
// lost, rearm time), the bomb run, and fight-time tests where anti-air counters aircraft.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MATCH_ARMOR_TABLE, MATCH_FACTIONS, MATCH_UNIT_TYPES, MATCH_UPGRADES, factionIndex, matchTypeIndex } from '../src/data/match-data.ts';
import {
  AIR_DOCKED,
  AIR_FLYING,
  AIR_RETURNING,
  FP_ONE,
  createWorld,
  entityTarget,
  freePads,
  issueCommand,
  spawnStructure,
  spawnUnit,
  step,
  trainRefusal,
  type World,
} from '../src/sim/index.ts';
import { toState } from '../src/sim/world.ts';

const SIDE = 64;
const HALF = FP_ONE >> 1;
const T = (id: string) => matchTypeIndex(id);
const at = (tile: number) => tile * FP_ONE + HALF;

function world(factions: string[], passable?: Uint8Array): World {
  return createWorld({
    seed: 5,
    map: { width: SIDE, height: SIDE, passable: passable ?? new Uint8Array(SIDE * SIDE).fill(1) },
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: factions.map((_, p) => p),
    startCredits: 100_000,
    factions: MATCH_FACTIONS.map((faction) => faction.mechanisms),
    playerFactions: factions.map(factionIndex),
    upgrades: MATCH_UPGRADES,
  });
}

let seq = 0;
function order(w: World, player: number, type: 'move' | 'attackMove' | 'stop', units: number[], x = 0, y = 0): void {
  issueCommand(w, { tick: w.tick, player, seq: seq++, type, units, x, y });
}

function train(w: World, player: number, structure: number, typeId: string): void {
  issueCommand(w, { tick: w.tick, player, seq: seq++, type: 'train', structure, typeIndex: T(typeId) });
}

function steps(w: World, n: number): void {
  for (let k = 0; k < n; k++) step(w);
}

/** Steps until `done` holds; returns the ticks it took, or fails after `limit`. */
function stepUntil(w: World, done: () => boolean, limit: number, what: string): number {
  for (let k = 0; k < limit; k++) {
    if (done()) return k;
    step(w);
  }
  assert.fail(`${what}: not after ${limit} ticks`);
}

/** The live units of `typeId` owned by `player`, by ascending index. */
function unitsOf(w: World, player: number, typeId: string): number[] {
  const out: number[] = [];
  for (let i = 0; i < w.highWater; i++) {
    if (w.alive[i] === 1 && w.owner[i] === player && w.typeIndex[i] === T(typeId)) out.push(i);
  }
  return out;
}

/** A complete air building of player 0 with `jets` jets trained on its pads (docked, full clips). */
function airBase(w: World, building: string, jet: string, jets: number, tileX = 10, tileY = 10): { s: number; jets: number[] } {
  const s = spawnStructure(w, T(building), 0, tileX, tileY);
  for (let k = 0; k < jets; k++) train(w, 0, s, jet);
  stepUntil(w, () => unitsOf(w, 0, jet).length === jets, 3000, 'jets trained');
  return { s, jets: unitsOf(w, 0, jet) };
}

test('the match data: 15 aircraft and air buildings, jets only from buildings with pads', () => {
  const air = MATCH_UNIT_TYPES.filter((t) => t.air !== undefined).map((t) => t.id);
  assert.deepEqual(air, [
    'usa_attack_helicopter',
    'usa_strike_jet',
    // Summoned by rank powers (slice 9): the Survey Kite and the Cover Drone.
    'usa_kite',
    'china_strike_drone',
    'china_escort_drone',
    'china_spotter_drone',
    'china_drone_bomber',
    'china_cover_drone',
    'soviet_assault_helicopter',
    'soviet_heavy_gunship',
    'iraq_ground_attack_jet',
    'iraq_pursuit_jet',
    'iraq_scout_helicopter',
  ]);
  const pads = Object.fromEntries(MATCH_UNIT_TYPES.filter((t) => (t.structure?.pads ?? 0) > 0).map((t) => [t.id, t.structure!.pads]));
  assert.deepEqual(pads, { usa_flight_line: 3, china_drone_hangar: 5, iraq_jet_apron: 4 });
  // The air building needs the vehicle building; the Heavy Gunship and the Drone Bomber also need the tech building.
  const requires = (id: string) => MATCH_UNIT_TYPES[T(id)].build!.requires.map((r) => MATCH_UNIT_TYPES[r].id);
  assert.deepEqual(requires('usa_flight_line'), ['usa_vehicle_plant']);
  assert.deepEqual(requires('soviet_rotor_pad'), ['soviet_tank_works']);
  assert.deepEqual(requires('soviet_heavy_gunship'), ['soviet_engineering_bureau']);
  assert.deepEqual(requires('china_drone_bomber'), ['china_planning_bureau']);
  // Aircraft are not vehicles: China's Hardened Hulls (vehicles) leaves its drones alone.
  assert.equal(MATCH_UNIT_TYPES[T('china_strike_drone')].vehicle, undefined);
  for (const f of MATCH_FACTIONS) assert.ok(f.buildOrder.some((t) => MATCH_UNIT_TYPES[t].structure?.produces.some((p) => MATCH_UNIT_TYPES[p].air !== undefined)));
});

test('a ground-only weapon never targets an aircraft; an anti-air weapon never targets the ground', () => {
  const w = world(['usa', 'china']);
  const tank = spawnUnit(w, T('china_line_tank'), 1, at(20), at(20));
  const aa = spawnUnit(w, T('china_aa_missile_carrier'), 1, at(20), at(22));
  const heli = spawnUnit(w, T('usa_attack_helicopter'), 0, at(24), at(20));
  spawnUnit(w, T('usa_rifleman'), 0, at(22), at(23));
  steps(w, 60);
  assert.notEqual(entityTarget(w, tank), heli, 'the tank (ground only) never aims at the helicopter');
  assert.equal(entityTarget(w, aa), heli, 'the AA Missile Carrier (air only) aims at the helicopter, not the rifleman');
  assert.ok(w.hp[heli] < MATCH_UNIT_TYPES[T('usa_attack_helicopter')].maxHp);
});

test('aircraft fly straight over blocked tiles; ground units do not', () => {
  const passable = new Uint8Array(SIDE * SIDE).fill(1);
  for (let y = 0; y < SIDE; y++) passable[y * SIDE + 30] = 0; // a wall across the map
  const w = world(['usa', 'china'], passable);
  const heli = spawnUnit(w, T('usa_attack_helicopter'), 0, at(20), at(20));
  const car = spawnUnit(w, T('usa_recon_car'), 0, at(20), at(24));
  order(w, 0, 'move', [heli, car], at(40), at(20));
  steps(w, 300);
  assert.ok(w.x[heli] > at(38), 'the helicopter crossed the wall');
  assert.equal(w.y[heli], at(20), 'in a straight line');
  assert.ok(w.x[car] < at(30), 'the car stays behind the wall');
});

test('a rally point: a new helicopter flies straight to it, over blocked tiles; a new jet stays on its pad', () => {
  const passable = new Uint8Array(SIDE * SIDE).fill(1);
  passable[20 * SIDE + 40] = 0; // the rally tile itself is blocked
  const w = world(['soviet', 'usa'], passable);
  const pad = spawnStructure(w, T('soviet_rotor_pad'), 0, 10, 10);
  const line = spawnStructure(w, T('usa_flight_line'), 1, 10, 40);
  issueCommand(w, { tick: w.tick, player: 0, seq: seq++, type: 'rally', structure: pad, x: at(40), y: at(20) });
  issueCommand(w, { tick: w.tick, player: 1, seq: seq++, type: 'rally', structure: line, x: at(40), y: at(20) });
  train(w, 0, pad, 'soviet_assault_helicopter');
  train(w, 1, line, 'usa_strike_jet');
  stepUntil(w, () => unitsOf(w, 0, 'soviet_assault_helicopter').length === 1 && unitsOf(w, 1, 'usa_strike_jet').length === 1, 3000, 'trained');
  const [heli] = unitsOf(w, 0, 'soviet_assault_helicopter');
  const [jet] = unitsOf(w, 1, 'usa_strike_jet');
  const near = () => (w.x[heli] - at(40)) ** 2 + (w.y[heli] - at(20)) ** 2 <= FP_ONE ** 2;
  stepUntil(w, near, 900, 'the helicopter at the blocked rally tile');
  assert.equal(w.airState[jet], AIR_DOCKED);
});

test('pads full: a jet can be ordered only while a pad of its building is free', () => {
  const w = world(['usa', 'china']);
  const line = spawnStructure(w, T('usa_flight_line'), 0, 10, 10);
  assert.equal(freePads(w, line), 3);
  for (let k = 0; k < 3; k++) train(w, 0, line, 'usa_strike_jet');
  step(w);
  assert.equal(freePads(w, line), 0, 'three queued jets hold the three pads');
  assert.equal(trainRefusal(w, 0, line, T('usa_strike_jet')), 'pads-full');
  assert.equal(trainRefusal(w, 0, line, T('usa_attack_helicopter')), null, 'a helicopter needs no pad');
  stepUntil(w, () => unitsOf(w, 0, 'usa_strike_jet').length === 3, 3000, 'three jets');
  const jets = unitsOf(w, 0, 'usa_strike_jet');
  const state = toState(w);
  assert.deepEqual(jets.map((j) => w.airState[j]), [AIR_DOCKED, AIR_DOCKED, AIR_DOCKED], 'a new jet appears on its pad');
  assert.deepEqual(jets.map((j) => state.pad[j]).sort(), [0, 1, 2]);
  assert.equal(trainRefusal(w, 0, line, T('usa_strike_jet')), 'pads-full');
  state.hp[jets[1]] = 0;
  step(w);
  assert.equal(freePads(w, line), 1, 'a lost jet frees its pad');
  assert.equal(trainRefusal(w, 0, line, T('usa_strike_jet')), null);
});

test('rearm time: 10 s on the pad for a full clip, less for a partial one', () => {
  for (const [jetId, building] of [
    ['usa_strike_jet', 'usa_flight_line'],
    ['china_escort_drone', 'china_drone_hangar'],
    ['iraq_ground_attack_jet', 'iraq_jet_apron'],
  ] as const) {
    const w = world([building.split('_')[0], 'soviet']);
    const { jets } = airBase(w, building, jetId, 1);
    const jet = jets[0];
    const state = toState(w);
    const clip = MATCH_UNIT_TYPES[T(jetId)].air!.clip;
    state.ammo[jet] = 0;
    assert.equal(stepUntil(w, () => w.ammo[jet] === clip, 1000, `${jetId} full`), 300, `${jetId}: an empty clip rearms in 300 ticks`);
    state.ammo[jet] = clip >> 1;
    const partial = stepUntil(w, () => w.ammo[jet] === clip, 1000, `${jetId} partial`);
    assert.equal(partial, (300 / clip) * (clip - (clip >> 1)), `${jetId}: a half clip rearms in proportion`);
  }
});

test('a jet fires its clip, flies home, docks on its own pad and rearms', () => {
  const w = world(['usa', 'soviet']);
  const { s, jets } = airBase(w, 'usa_flight_line', 'usa_strike_jet', 1);
  const jet = jets[0];
  const tank = spawnUnit(w, T('soviet_breakthrough_tank'), 1, at(40), at(40));
  const tankHp = w.hp[tank];
  const pad = { x: w.x[jet], y: w.y[jet] };
  order(w, 0, 'attackMove', [jet], at(40), at(40));
  step(w);
  assert.equal(w.airState[jet], AIR_FLYING, 'the order launches the jet');
  stepUntil(w, () => w.airState[jet] === AIR_RETURNING, 600, 'jet returns');
  assert.equal(w.ammo[jet], 0, 'it goes home with an empty clip');
  // Two 130 Rocket missiles (160 before the slice 11 balance pass) at a heavy target: 175% each.
  assert.equal(tankHp - w.hp[tank], 2 * Math.trunc((130 * 175) / 100));
  stepUntil(w, () => w.airState[jet] === AIR_DOCKED, 600, 'jet docks');
  assert.deepEqual({ x: w.x[jet], y: w.y[jet] }, pad, 'on its own pad');
  assert.equal(toState(w).home[jet], s);
  stepUntil(w, () => w.ammo[jet] === 2, 400, 'jet rearmed');
});

test('a jet on its pad cannot be hit, and dies with its building', () => {
  const w = world(['usa', 'china']);
  const { s, jets } = airBase(w, 'usa_flight_line', 'usa_strike_jet', 2);
  const aa = spawnUnit(w, T('china_aa_missile_carrier'), 1, at(16), at(12));
  steps(w, 120);
  for (const j of jets) {
    assert.equal(w.hp[j], MATCH_UNIT_TYPES[T('usa_strike_jet')].maxHp, 'docked: no hit');
  }
  assert.notEqual(entityTarget(w, aa), jets[0]);
  toState(w).hp[s] = 0;
  step(w);
  assert.equal(w.alive[s], 0);
  assert.deepEqual(jets.map((j) => w.alive[j]), [0, 0], 'both docked jets died with the Flight Line');
});

test('building lost: a flying jet finds another air building with a free pad, else hovers over the Headquarters and cannot rearm', () => {
  const w = world(['usa', 'china']);
  const hq = spawnStructure(w, T('usa_headquarters'), 0, 40, 40);
  const a = airBase(w, 'usa_flight_line', 'usa_strike_jet', 1, 10, 10);
  const b = spawnStructure(w, T('usa_flight_line'), 0, 10, 20);
  const jet = a.jets[0];
  order(w, 0, 'move', [jet], at(30), at(10));
  steps(w, 60);
  const state = toState(w);
  state.ammo[jet] = 0;
  state.hp[a.s] = 0;
  step(w);
  assert.equal(w.alive[jet], 1, 'a flying jet survives its building');
  stepUntil(w, () => w.airState[jet] === AIR_DOCKED, 900, 'docks at the other Flight Line');
  assert.equal(state.home[jet], b);
  // Now the second building goes too, while the jet is out again: with no pad left it hovers over the Headquarters.
  stepUntil(w, () => w.ammo[jet] === 2, 900, 'rearmed');
  order(w, 0, 'move', [jet], at(30), at(10));
  steps(w, 60);
  state.ammo[jet] = 0;
  state.hp[b] = 0;
  steps(w, 900);
  assert.equal(w.airState[jet], AIR_RETURNING);
  assert.equal(w.ammo[jet], 0, 'no pad, no rearming');
  assert.ok(Math.abs(w.x[jet] - w.x[hq]) <= FP_ONE && Math.abs(w.y[jet] - w.y[hq]) <= FP_ONE, 'over the Headquarters');
  // A new Flight Line gives it a pad again.
  spawnStructure(w, T('usa_flight_line'), 0, 50, 10);
  stepUntil(w, () => w.airState[jet] === AIR_DOCKED, 1200, 'docks at the new Flight Line');
});

test('Drone Bomber run: 4 bombs 1.5 tiles apart along the line, then home', () => {
  const w = world(['china', 'usa']);
  spawnStructure(w, T('china_planning_bureau'), 0, 2, 2);
  const { jets } = airBase(w, 'china_drone_hangar', 'china_drone_bomber', 1);
  const bomber = jets[0];
  // Five riflemen on the line, 1.5 tiles apart from the start point; the fifth is past the last bomb.
  const start = { x: at(40), y: at(12) };
  const riflemen = [0, 1, 2, 3, 4].map((k) => spawnUnit(w, T('usa_rifleman'), 1, start.x + k * (FP_ONE + HALF), start.y));
  order(w, 0, 'attackMove', [bomber], start.x, start.y);
  stepUntil(w, () => w.airState[bomber] === AIR_RETURNING, 1200, 'run over');
  steps(w, 1);
  // 120 Blast against infantry is 175%: 210, more than a rifleman's 100.
  assert.deepEqual(riflemen.map((r) => w.alive[r]), [0, 0, 0, 0, 1], 'one bomb on each of the first four');
  assert.equal(w.ammo[bomber], 0);
  stepUntil(w, () => w.airState[bomber] === AIR_DOCKED, 1200, 'home');
});

/** Ticks until one side of the fight has no unit left; the winner's units left. */
function fight(w: World, a: number[], b: number[], limit = 30 * 60): { ticks: number; aLeft: number; bLeft: number } {
  const left = (list: number[]) => list.filter((i) => w.alive[i] === 1).length;
  const ticks = stepUntil(w, () => left(a) === 0 || left(b) === 0, limit, 'fight over');
  return { ticks, aLeft: left(a), bLeft: left(b) };
}

test('fight time: anti-air counters aircraft, aircraft beat ground units that cannot shoot up', () => {
  const report: string[] = [];
  // Attack Helicopter against a Line Tank: the tank cannot hit it.
  {
    const w = world(['usa', 'china']);
    const heli = spawnUnit(w, T('usa_attack_helicopter'), 0, at(20), at(20));
    const tank = spawnUnit(w, T('china_line_tank'), 1, at(26), at(20));
    const r = fight(w, [heli], [tank]);
    assert.equal(r.aLeft, 1);
    assert.equal(w.hp[heli], 360, 'untouched'); // 330 after the slice 11 balance pass, 360 again with the AI habits
    report.push(`Attack Helicopter kills a Line Tank in ${(r.ticks / 30).toFixed(1)} s, untouched`);
  }
  // Two AA Missile Carriers (1,300) against an Attack Helicopter (1,300).
  {
    const w = world(['usa', 'china']);
    const heli = spawnUnit(w, T('usa_attack_helicopter'), 0, at(20), at(20));
    const aa = [spawnUnit(w, T('china_aa_missile_carrier'), 1, at(27), at(19)), spawnUnit(w, T('china_aa_missile_carrier'), 1, at(27), at(21))];
    const r = fight(w, [heli], aa);
    assert.equal(r.bLeft, 2, 'both carriers live');
    report.push(`2 AA Missile Carriers kill an Attack Helicopter in ${(r.ticks / 30).toFixed(1)} s`);
  }
  // AA Gun Track (700) against a Scout Helicopter (650), and against an Assault-class threat it flaks.
  {
    const w = world(['iraq', 'soviet']);
    const heli = spawnUnit(w, T('iraq_scout_helicopter'), 0, at(20), at(20));
    const gun = spawnUnit(w, T('soviet_aa_gun_track'), 1, at(26), at(20));
    const r = fight(w, [heli], [gun]);
    assert.equal(r.bLeft, 1);
    report.push(`AA Gun Track kills a Scout Helicopter in ${(r.ticks / 30).toFixed(1)} s, keeping ${w.hp[gun]} of 360 HP`);
  }
  // Air Defence Truck against a Heavy Gunship: two trucks (1,300) against one gunship (2,000).
  {
    const w = world(['soviet', 'iraq']);
    const ship = spawnUnit(w, T('soviet_heavy_gunship'), 0, at(20), at(20));
    const trucks = [spawnUnit(w, T('iraq_air_defence_truck'), 1, at(29), at(19)), spawnUnit(w, T('iraq_air_defence_truck'), 1, at(29), at(21))];
    const r = fight(w, [ship], trucks);
    assert.equal(r.aLeft, 0);
    report.push(`2 Air Defence Trucks kill a Heavy Gunship in ${(r.ticks / 30).toFixed(1)} s, ${r.bLeft} left`);
  }
  // Missile Battery against a Strike Drone.
  {
    const w = world(['china', 'usa']);
    spawnStructure(w, T('usa_fuel_cell_array'), 1, 2, 2);
    const battery = spawnStructure(w, T('usa_missile_battery'), 1, 20, 20);
    const ship = spawnUnit(w, T('china_strike_drone'), 0, at(27), at(21));
    order(w, 0, 'attackMove', [ship], w.x[battery], w.y[battery]);
    const r = fight(w, [ship], [battery]);
    assert.equal(r.bLeft, 1);
    report.push(`Missile Battery downs a Strike Drone in ${(r.ticks / 30).toFixed(1)} s`);
  }
  // Air to air (section 4.3): one Pursuit Jet sortie (4 x 50 Rocket) kills one Strike Drone (200 HP);
  // two Escort Drones (12 x 35) a Strike Jet (300 HP). Neither shoots the rifleman under the fight.
  for (const [fighter, count, preyId, factions] of [
    ['iraq_pursuit_jet', 1, 'china_strike_drone', ['iraq', 'china']],
    ['china_escort_drone', 2, 'usa_strike_jet', ['china', 'usa']],
  ] as const) {
    const w = world([...factions]);
    const jets = Array.from({ length: count }, (_, k) => spawnUnit(w, T(fighter), 0, at(20), at(19 + 2 * k)));
    const prey = spawnUnit(w, T(preyId), 1, at(30), at(20));
    const rifle = spawnUnit(w, T(factions[1] === 'usa' ? 'usa_rifleman' : 'china_rifle_trooper'), 1, at(24), at(20));
    const rifleHp = w.hp[rifle];
    order(w, 0, 'attackMove', jets, at(30), at(20));
    const r = fight(w, jets, [prey]);
    assert.equal(r.bLeft, 0, `${fighter} downs a ${preyId}`);
    assert.equal(w.hp[rifle], rifleHp, 'a fighter never chooses a ground target');
    report.push(`${count} ${fighter} down a ${preyId} in ${(r.ticks / 30).toFixed(1)} s`);
  }
  console.log(report.join('\n'));
});
