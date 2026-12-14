// Tech buildings and upgrades of milestone 1 slice 6 (docs/design/milestone-1.md, section 3.3):
// one test per upgrade that it changes exactly the number its button text names, and the
// research rules, in hand-made worlds on the match data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MATCH_ARMOR_TABLE, MATCH_DATA, MATCH_FACTIONS, MATCH_UNIT_TYPES, MATCH_UPGRADES, factionIndex, matchTypeIndex } from '../src/data/match-data.ts';
import {
  FP_ONE,
  RESEARCH_DONE,
  RESEARCH_NONE,
  RESEARCH_QUEUED,
  createWorld,
  issueCommand,
  productionQueueLength,
  researchState,
  spawnStructure,
  spawnUnit,
  step,
  trainRefusal,
  type World,
} from '../src/sim/index.ts';
import { damageOf, deliveryOf, maxHpOf, powerOf, rangeOf, repairCapOf, sightOf, speedOf } from '../src/sim/upgrades.ts';
import { toState } from '../src/sim/world.ts';

const SIDE = 64;
const HALF_TILE = FP_ONE >> 1;
const T = (id: string) => matchTypeIndex(id);
const TYPE_COUNT = MATCH_UNIT_TYPES.length;
const upgradeIndex = (id: string) => MATCH_UPGRADES.findIndex((u) => u.id === id);

function world(factions: string[], credits = 50_000): World {
  return createWorld({
    seed: 3,
    map: { width: SIDE, height: SIDE, passable: new Uint8Array(SIDE * SIDE).fill(1) },
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: factions.map((_, p) => p),
    startCredits: credits,
    factions: MATCH_FACTIONS.map((faction) => faction.mechanisms),
    playerFactions: factions.map(factionIndex),
    upgrades: MATCH_UPGRADES,
  });
}

/** Every type of player 0's faction: structures on a grid, then units in rows. Returns entity per type. */
function spawnFaction(w: World, faction: string): Map<number, number> {
  const entities = new Map<number, number>();
  let sx = 1;
  let sy = 1;
  let ux = 2;
  for (const t of MATCH_FACTIONS[factionIndex(faction)].types) {
    const def = MATCH_UNIT_TYPES[t];
    if (def.structure !== undefined) {
      entities.set(t, spawnStructure(w, t, 0, sx, sy));
      sx += 6;
      if (sx > SIDE - 6) {
        sx = 1;
        sy += 6;
      }
    } else {
      entities.set(t, spawnUnit(w, t, 0, ux * FP_ONE + HALF_TILE, 50 * FP_ONE + HALF_TILE));
      ux += 2;
    }
  }
  return entities;
}

type Stats = Record<string, number>;

/** Every number an upgrade may change, per type of the faction and for the player. */
function stats(w: World, entities: Map<number, number>): Stats {
  const state = toState(w);
  const out: Stats = { harvest: deliveryOf(state, 0, 100) - 100, repair_cap: repairCapOf(state, 0) };
  for (const [t, i] of entities) {
    const id = MATCH_UNIT_TYPES[t].id;
    out[`${id}.max_hp`] = maxHpOf(state, 0, t);
    out[`${id}.sight`] = sightOf(state, i);
    out[`${id}.power`] = powerOf(state, i);
    if (MATCH_UNIT_TYPES[t].structure === undefined) out[`${id}.speed`] = speedOf(state, i);
    if (MATCH_UNIT_TYPES[t].weapon !== null) {
      out[`${id}.damage`] = damageOf(state, i);
      out[`${id}.range`] = rangeOf(state, i);
    }
  }
  return out;
}

/** Researches upgrade `id` in player 0's tech building and steps until the queue is empty. */
function research(w: World, entities: Map<number, number>, faction: string, id: string): void {
  const lab = entities.get(MATCH_FACTIONS[factionIndex(faction)].tech)!;
  issueCommand(w, { tick: w.tick, player: 0, seq: w.tick, type: 'train', structure: lab, typeIndex: TYPE_COUNT + upgradeIndex(id) });
  step(w);
  assert.equal(productionQueueLength(w, lab), 1, `${id} is queued`);
  while (productionQueueLength(w, lab) > 0) step(w);
  assert.equal(researchState(w, 0, upgradeIndex(id)), RESEARCH_DONE);
}

/** The changed numbers: key -> [before, after]. */
function changes(before: Stats, after: Stats): Record<string, readonly [number, number]> {
  const out: Record<string, readonly [number, number]> = {};
  for (const key of Object.keys(before)) if (before[key] !== after[key]) out[key] = [before[key], after[key]];
  return out;
}

const pct = (base: number, percent: number) => [base, Math.trunc((base * (100 + percent)) / 100)] as [number, number];
const hp = (id: string, percent: number) => [`${id}.max_hp`, pct(MATCH_UNIT_TYPES[T(id)].maxHp, percent)] as const;
const dmg = (id: string, percent: number) => [`${id}.damage`, pct(MATCH_UNIT_TYPES[T(id)].weapon!.damage, percent)] as const;
const spd = (id: string, percent: number) => [`${id}.speed`, pct(MATCH_UNIT_TYPES[T(id)].speed, percent)] as const;
const add = (id: string, stat: 'range' | 'sight', base: number, by: number) => [`${id}.${stat}`, [base, base + by]] as const;
const rng = (id: string, by: number) => add(id, 'range', MATCH_UNIT_TYPES[T(id)].weapon!.range, by);
const sgt = (id: string, by: number) => add(id, 'sight', MATCH_UNIT_TYPES[T(id)].sight, by);
const usaUnits = MATCH_FACTIONS[factionIndex('usa')].types.filter((t) => MATCH_UNIT_TYPES[t].structure === undefined).map((t) => MATCH_UNIT_TYPES[t].id);

/**
 * Per upgrade: its faction, the number its text names, and every number that must change (all
 * others must not). A static defence sees exactly its range (section 3.8), so a range upgrade of
 * a defence moves its sight with it.
 */
const EXPECTED: Record<string, { faction: string; named: RegExp; changes: (readonly [string, readonly [number, number]])[] }> = {
  usa_smart_grid: { faction: 'usa', named: /\+10 power/, changes: [['usa_fuel_cell_array.power', [40, 50]]] },
  usa_long_range_optics: { faction: 'usa', named: /\+2 tiles sight/, changes: usaUnits.map((id) => sgt(id, 2 * FP_ONE)) },
  usa_reactive_plating: {
    faction: 'usa',
    named: /\+15% max HP/,
    changes: ['usa_cargo_hauler', 'usa_recon_car', 'usa_strike_tank', 'usa_repair_truck', 'usa_missile_car', 'usa_guided_howitzer', 'usa_attack_helicopter', 'usa_strike_jet', 'usa_kite'].map((id) => hp(id, 15)),
  },
  usa_precision_munitions: {
    faction: 'usa',
    named: /Rocket weapons \+12% damage/,
    changes: ['usa_missile_battery', 'usa_missile_team', 'usa_missile_car', 'usa_attack_helicopter', 'usa_strike_jet'].map((id) => dmg(id, 12)),
  },
  china_refining_line: { faction: 'china', named: /\+25% credits per harvester delivery/, changes: [['harvest', [0, 25]]] },
  china_datalink: {
    faction: 'china',
    named: /\+2 tiles range/,
    changes: [rng('china_drone_launcher', 2 * FP_ONE), rng('china_cannon_tower', 2 * FP_ONE), sgt('china_cannon_tower', 2 * FP_ONE)],
  },
  china_hardened_hulls: {
    faction: 'china',
    named: /Vehicles \+15% max HP/,
    changes: ['china_ore_loader', 'china_drone_launcher', 'china_line_tank', 'china_aa_missile_carrier'].map((id) => hp(id, 15)),
  },
  soviet_thick_armour: { faction: 'soviet', named: /Heavy armour class \+20% max HP/, changes: ['soviet_ore_carrier', 'soviet_breakthrough_tank'].map((id) => hp(id, 20)) },
  soviet_heavy_shells: {
    faction: 'soviet',
    named: /Cannon and Blast weapons \+12% damage/,
    changes: ['soviet_gun_emplacement', 'soviet_breakthrough_tank', 'soviet_salvo_track', 'soviet_assault_gunner'].map((id) => dmg(id, 12)),
  },
  soviet_field_kits: { faction: 'soviet', named: /Field repair cap 50% to 75%/, changes: [['repair_cap', [50, 75]]] },
  iraq_high_output_generators: { faction: 'iraq', named: /Generator Truck \+15 power/, changes: [['iraq_generator_truck.power', [45, 60]]] },
  iraq_all_terrain_tyres: {
    faction: 'iraq',
    named: /Vehicles \+10% speed/,
    changes: ['iraq_generator_truck', 'iraq_ore_runner', 'iraq_fast_attack_car', 'iraq_cavalry_tank', 'iraq_air_defence_truck', 'iraq_wheel_gun'].map((id) => spd(id, 10)),
  },
  iraq_rangefinders: {
    faction: 'iraq',
    named: /Cannon weapons \+1 tile range/,
    changes: [rng('iraq_gun_post', FP_ONE), sgt('iraq_gun_post', FP_ONE), rng('iraq_cavalry_tank', FP_ONE), rng('iraq_wheel_gun', FP_ONE), rng('iraq_ground_attack_jet', FP_ONE)],
  },
};

test('every upgrade of the match data has an expectation, and four, three, three and three per faction', () => {
  assert.deepEqual(Object.keys(EXPECTED).sort(), MATCH_UPGRADES.map((u) => u.id).sort());
  assert.deepEqual(
    MATCH_FACTIONS.map((f) => f.upgrades.length),
    [4, 3, 3, 3],
  );
});

for (const [id, expected] of Object.entries(EXPECTED)) {
  test(`${id}: "${MATCH_DATA.upgradeTexts[upgradeIndex(id)]}" changes exactly that number`, () => {
    assert.match(MATCH_DATA.upgradeTexts[upgradeIndex(id)], expected.named);
    const w = world([expected.faction, 'usa']);
    const entities = spawnFaction(w, expected.faction);
    step(w);
    const before = stats(w, entities);
    research(w, entities, expected.faction, id);
    assert.deepEqual(changes(before, stats(w, entities)), Object.fromEntries(expected.changes));
  });
}

test('research: paid at order, takes its time at full power, one level, only in its own tech building', () => {
  const w = world(['usa', 'china'], 5000);
  spawnStructure(w, T('usa_headquarters'), 0, 1, 1); // +30 power against the lab's -30
  const lab = spawnStructure(w, T('usa_research_lab'), 0, 8, 1);
  const plant = spawnStructure(w, T('usa_vehicle_plant'), 0, 14, 1);
  spawnStructure(w, T('usa_fuel_cell_array'), 0, 20, 1);
  const grid = upgradeIndex('usa_smart_grid');
  const china = upgradeIndex('china_refining_line');
  assert.equal(trainRefusal(w, 0, plant, TYPE_COUNT + grid), 'not-produced');
  assert.equal(trainRefusal(w, 0, lab, TYPE_COUNT + china), 'not-produced');
  issueCommand(w, { tick: 0, player: 0, seq: 0, type: 'train', structure: lab, typeIndex: TYPE_COUNT + grid });
  step(w);
  assert.equal(w.credits[0], 5000 - 600);
  assert.equal(researchState(w, 0, grid), RESEARCH_QUEUED);
  assert.equal(researchState(w, 1, grid), RESEARCH_NONE);
  assert.equal(trainRefusal(w, 0, lab, TYPE_COUNT + grid), 'researching');
  let ticks = 1;
  while (productionQueueLength(w, lab) > 0) {
    step(w);
    ticks += 1;
  }
  assert.equal(ticks, 20 * 30);
  assert.equal(researchState(w, 0, grid), RESEARCH_DONE);
  assert.equal(trainRefusal(w, 0, lab, TYPE_COUNT + grid), 'researched');
});

test('a max hit point upgrade keeps each unit health ratio; new units get the new maximum', () => {
  const w = world(['soviet', 'usa']);
  const entities = spawnFaction(w, 'soviet');
  const tank = entities.get(T('soviet_breakthrough_tank'))!;
  const base = MATCH_UNIT_TYPES[T('soviet_breakthrough_tank')].maxHp;
  w.hp[tank] = base / 2;
  research(w, entities, 'soviet', 'soviet_thick_armour');
  const after = Math.trunc((base * 120) / 100);
  assert.equal(w.hp[tank], Math.trunc(((base / 2) * after) / base));
  const fresh = spawnUnit(w, T('soviet_breakthrough_tank'), 0, 30 * FP_ONE + HALF_TILE, 58 * FP_ONE + HALF_TILE);
  assert.equal(w.hp[fresh], after);
});

test('long-range and support units need the tech building (section 2.5)', () => {
  for (const [unit, tech] of [
    ['usa_long_rifle', 'usa_research_lab'],
    ['usa_guided_howitzer', 'usa_research_lab'],
    ['china_mortar_crew', 'china_planning_bureau'],
    ['soviet_assault_gunner', 'soviet_engineering_bureau'],
    ['iraq_wheel_gun', 'iraq_staff_college'],
  ]) {
    assert.deepEqual(MATCH_UNIT_TYPES[T(unit)].build!.requires, [T(tech)], unit);
  }
});

test('the computer player researches its faction upgrades in data order, and USA puts an Oil Well on a seep (section 3.8, rule 3)', async () => {
  const { readFileSync } = await import('node:fs');
  const { join } = await import('node:path');
  const { createAiPlayer } = await import('../src/ai/index.ts');
  const { parseMapFile } = await import('../src/match/map-file.ts');
  const { createMatch } = await import('../src/match/match.ts');
  const map = parseMapFile(JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8')));
  const factions = ['usa', 'soviet'];
  const match = createMatch({ seed: 2, map, maxTicks: 54_000, factions }, createAiPlayer);
  const order: string[][] = [[], []];
  let wellOnSeep = false;
  while (!match.over) {
    match.step();
    const w = match.world;
    if (w.tick % 30 !== 0) continue;
    factions.forEach((f, p) => {
      for (const u of MATCH_FACTIONS[factionIndex(f)].upgrades) {
        if (researchState(w, p, u) === RESEARCH_DONE && !order[p].includes(MATCH_UPGRADES[u].id)) order[p].push(MATCH_UPGRADES[u].id);
      }
    });
    for (let i = 0; i < w.highWater && !wellOnSeep; i++) {
      if (w.alive[i] !== 1 || w.typeIndex[i] !== T('usa_oil_well')) continue;
      const tx = Math.floor(w.x[i] / FP_ONE) - 1;
      const ty = Math.floor(w.y[i] / FP_ONE) - 1;
      wellOnSeep = map.seeps.some((s) => s.tileX >= tx && s.tileX <= tx + 1 && s.tileY >= ty && s.tileY <= ty + 1);
    }
  }
  factions.forEach((f, p) => {
    const planned = MATCH_FACTIONS[factionIndex(f)].upgradeOrder.map((u) => MATCH_UPGRADES[u].id);
    assert.ok(order[p].length >= 2, `${f} researched ${order[p].length} upgrades`);
    assert.deepEqual(order[p], planned.slice(0, order[p].length), `${f} research order`);
  });
  assert.ok(wellOnSeep, 'USA built an Oil Well over a seep');
});

test('a queued research does not count toward the unit cap', () => {
  const w = createWorld({
    seed: 3,
    map: { width: SIDE, height: SIDE, passable: new Uint8Array(SIDE * SIDE).fill(1) },
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: [0, 1],
    startCredits: 50_000,
    maxUnitsPerPlayer: 1,
    factions: MATCH_FACTIONS.map((faction) => faction.mechanisms),
    playerFactions: [factionIndex('usa'), factionIndex('china')],
    upgrades: MATCH_UPGRADES,
  });
  spawnStructure(w, T('usa_headquarters'), 0, 1, 1);
  const lab = spawnStructure(w, T('usa_research_lab'), 0, 8, 1);
  const barracks = spawnStructure(w, T('usa_training_ground'), 0, 14, 1);
  issueCommand(w, { tick: 0, player: 0, seq: 0, type: 'train', structure: lab, typeIndex: TYPE_COUNT + upgradeIndex('usa_smart_grid') });
  step(w);
  assert.equal(trainRefusal(w, 0, barracks, T('usa_rifleman')), null);
});
