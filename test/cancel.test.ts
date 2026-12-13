// Cancel of a production queue entry (docs/design/milestone-1.md: "paid at order, full refund on
// cancel"; upgrades "paid at order, refunded on cancel"), in hand-made worlds on the match data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MATCH_ARMOR_TABLE, MATCH_FACTIONS, MATCH_UNIT_TYPES, MATCH_UPGRADES, factionIndex, matchTypeIndex } from '../src/data/match-data.ts';
import {
  RESEARCH_NONE,
  RESEARCH_QUEUED,
  createWorld,
  issueCommand,
  productionQueueEntry,
  productionQueueLength,
  productionTicksLeft,
  researchState,
  spawnStructure,
  step,
  trainRefusal,
  unitCost,
  type World,
} from '../src/sim/index.ts';
import { toState } from '../src/sim/world.ts';

const SIDE = 48;
const T = (id: string) => matchTypeIndex(id);
const TYPE_COUNT = MATCH_UNIT_TYPES.length;
const upgradeIndex = (id: string) => MATCH_UPGRADES.findIndex((u) => u.id === id);

function world(factions: string[], credits = 10_000): World {
  return createWorld({
    seed: 5,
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

let seq = 0;
function train(w: World, structure: number, typeIndex: number, player = 0): void {
  issueCommand(w, { tick: w.tick, player, seq: seq++, type: 'train', structure, typeIndex });
}
function cancel(w: World, structure: number, slot: number, player = 0): void {
  issueCommand(w, { tick: w.tick, player, seq: seq++, type: 'cancel', structure, slot });
}

/** A USA base with power: HQ, barracks and research lab. */
function usaBase(w: World): { barracks: number; lab: number } {
  spawnStructure(w, T('usa_headquarters'), 0, 1, 1);
  const barracks = spawnStructure(w, T('usa_training_ground'), 0, 8, 1);
  const lab = spawnStructure(w, T('usa_research_lab'), 0, 14, 1);
  spawnStructure(w, T('usa_fuel_cell_array'), 0, 20, 1);
  return { barracks, lab };
}

test('cancel refunds exactly the paid cost and empties the slot', () => {
  const w = world(['usa', 'china']);
  const { barracks } = usaBase(w);
  const rifleman = T('usa_rifleman');
  const cost = unitCost(w, 0, rifleman);
  train(w, barracks, rifleman);
  step(w);
  assert.equal(w.credits[0], 10_000 - cost);
  step(w);
  cancel(w, barracks, 0);
  step(w);
  assert.equal(w.credits[0], 10_000);
  assert.equal(productionQueueLength(w, barracks), 0);
  assert.equal(w.rejected[0], 0);
});

test('China: cancel refunds the learned price that was paid, not the list price or the price now', () => {
  const w = world(['china', 'usa']);
  const hall = spawnStructure(w, T('china_infantry_hall'), 0, 10, 10);
  spawnStructure(w, T('china_grid_station'), 0, 20, 10);
  const trooper = T('china_rifle_trooper');
  const trained = toState(w).trained;
  trained[trooper] = 5; // 4% off
  const paid = unitCost(w, 0, trooper);
  assert.equal(paid, 96);
  train(w, hall, trooper);
  step(w);
  trained[trooper] = 25; // the price drops to 80 while the entry waits
  assert.equal(unitCost(w, 0, trooper), 80);
  cancel(w, hall, 0);
  step(w);
  assert.equal(w.credits[0], 10_000, 'back to the start: the 96 paid comes back');
});

test('cancelling a research refunds it and makes the upgrade available again', () => {
  const w = world(['usa', 'china']);
  const { lab } = usaBase(w);
  const grid = upgradeIndex('usa_smart_grid');
  train(w, lab, TYPE_COUNT + grid);
  step(w);
  assert.equal(researchState(w, 0, grid), RESEARCH_QUEUED);
  assert.equal(trainRefusal(w, 0, lab, TYPE_COUNT + grid), 'researching');
  cancel(w, lab, 0);
  step(w);
  assert.equal(w.credits[0], 10_000);
  assert.equal(researchState(w, 0, grid), RESEARCH_NONE);
  assert.equal(trainRefusal(w, 0, lab, TYPE_COUNT + grid), null);
});

test('cancelling the entry in production starts the next one from its full build time', () => {
  const w = world(['usa', 'china']);
  const { barracks } = usaBase(w);
  const rifleman = T('usa_rifleman');
  const rocket = T('usa_missile_team');
  train(w, barracks, rifleman);
  train(w, barracks, rocket);
  train(w, barracks, rifleman);
  for (let k = 0; k < 10; k++) step(w);
  cancel(w, barracks, 0);
  step(w);
  assert.equal(productionQueueLength(w, barracks), 2);
  assert.equal(productionQueueEntry(w, barracks, 0), rocket);
  assert.equal(productionQueueEntry(w, barracks, 1), rifleman);
  // The next entry starts in the cancel tick and advances in the same tick's production step.
  const ticks = MATCH_UNIT_TYPES[rocket].build!.ticks;
  assert.ok(productionTicksLeft(w, barracks) >= ticks - 2 && productionTicksLeft(w, barracks) <= ticks, `${productionTicksLeft(w, barracks)} of ${ticks}`);
});

test('cancelling a later entry leaves the one in production alone', () => {
  const w = world(['usa', 'china']);
  const { barracks } = usaBase(w);
  const rifleman = T('usa_rifleman');
  const rocket = T('usa_missile_team');
  train(w, barracks, rifleman);
  train(w, barracks, rocket);
  for (let k = 0; k < 5; k++) step(w);
  const left = productionTicksLeft(w, barracks);
  cancel(w, barracks, 1);
  step(w);
  assert.equal(productionQueueLength(w, barracks), 1);
  assert.equal(productionQueueEntry(w, barracks, 0), rifleman);
  assert.ok(productionTicksLeft(w, barracks) < left);
  assert.equal(w.credits[0], 10_000 - unitCost(w, 0, rifleman));
});

test('an empty slot or a foreign structure is rejected and refunds nothing', () => {
  const w = world(['usa', 'usa']);
  const { barracks } = usaBase(w);
  train(w, barracks, T('usa_rifleman'));
  step(w);
  const credits = [w.credits[0], w.credits[1]];
  cancel(w, barracks, 1);
  cancel(w, barracks, 0, 1);
  step(w);
  assert.deepEqual([w.credits[0], w.credits[1]], credits);
  assert.equal(productionQueueLength(w, barracks), 1);
  assert.deepEqual([w.rejected[0], w.rejected[1]], [1, 1]);
});

test('the computer player never cancels', async () => {
  const { readFileSync } = await import('node:fs');
  const { join } = await import('node:path');
  const { createAiPlayer } = await import('../src/ai/index.ts');
  const { parseMapFile } = await import('../src/match/map-file.ts');
  const { createMatch } = await import('../src/match/match.ts');
  const map = parseMapFile(JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8')));
  let cancels = 0;
  const match = createMatch({ seed: 4, map, maxTicks: 18_000, factions: ['china', 'usa'] }, (options) => {
    const ai = createAiPlayer(options);
    return {
      player: ai.player,
      think(w) {
        ai.think(w);
        cancels += toState(w).pending.filter((command) => command.type === 'cancel').length;
      },
    };
  });
  while (!match.over) match.step();
  assert.equal(cancels, 0);
});
