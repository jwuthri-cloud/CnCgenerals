// Page logic: the controller's selection, modes, orders, placement and training (play-spec section 9).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import type { BuildRefusal } from '../src/sim/index.ts';
import { createController } from '../src/play/controller.ts';
import { createSight } from '../src/play/sight.ts';
import { createMatchView } from '../src/play/view.ts';
import type { EntityRef, PlayerIntent, Snapshot } from '../src/play/protocol.ts';
import type { Hit, MarkerKind, Notice } from '../src/play/types.ts';
import { fixed, footprintCentre, makeSnapshot, type EntitySpec } from './helpers/snapshots.ts';

const HQ = matchTypeIndex('usa_headquarters');
const BARRACKS = matchTypeIndex('usa_training_ground');
const FACTORY = matchTypeIndex('usa_vehicle_plant');
const RIFLE = matchTypeIndex('usa_rifleman');
const ROCKET = matchTypeIndex('usa_missile_team');
const TANK = matchTypeIndex('usa_strike_tank');
const MAP = { width: 64, height: 64 };

// Rows of the base snapshot equal the entity ids.
const OWN_HQ = 0;
const OWN_BARRACKS = 1;
const RIFLE_A = 2;
const RIFLE_B = 3;
const OWN_TANK = 4;
const ENEMY_RIFLE = 5;
const ENEMY_HQ = 6;
const BARRACKS_BUILDING = 7;

function structure(id: number, owner: number, typeIndex: number, tileX: number, tileY: number, extra: Partial<EntitySpec> = {}): EntitySpec {
  const footprint = MATCH_UNIT_TYPES[typeIndex].structure!.footprint;
  return { id, typeIndex, owner, x: footprintCentre(tileX, footprint), y: footprintCentre(tileY, footprint), ...extra };
}

function unit(id: number, owner: number, typeIndex: number, x: number, z: number, extra: Partial<EntitySpec> = {}): EntitySpec {
  return { id, typeIndex, owner, x: fixed(x), y: fixed(z), ...extra };
}

function baseEntities(): EntitySpec[] {
  return [
    structure(0, 0, HQ, 4, 4),
    structure(1, 0, BARRACKS, 10, 4),
    unit(2, 0, RIFLE, 5.5, 12.5),
    unit(3, 0, RIFLE, 7.5, 12.5),
    unit(4, 0, TANK, 9.5, 12.5),
    unit(5, 1, RIFLE, 20.5, 20.5),
    structure(6, 1, HQ, 40, 40),
    structure(7, 0, BARRACKS, 16, 4, { constructionLeft: 100 }),
  ];
}

type SnapshotChange = { entities?: EntitySpec[]; credits?: number[]; rejected?: number[]; points?: number[] };

function harness(first: SnapshotChange = {}) {
  const view = createMatchView(1);
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  const sent: PlayerIntent[] = [];
  const probes: [number, number, number, number][] = [];
  const markers: [number, number, MarkerKind][] = [];
  const notices: Notice[] = [];
  const controller = createController({
    viewer: 0,
    view,
    sight,
    unitTypes: MATCH_UNIT_TYPES,
    maxUnitsPerPlayer: 80,
    map: MAP,
    send: (intent) => sent.push(intent),
    probe: (request, typeIndex, tileX, tileY) => probes.push([request, typeIndex, tileX, tileY]),
    marker: (x, z, kind) => markers.push([x, z, kind]),
    notify: (notice) => notices.push(notice),
  });
  let tick = 0;
  function push(change: SnapshotChange = {}, ticks = 1): Snapshot {
    tick += ticks;
    const snapshot = makeSnapshot({
      tick,
      map: MAP,
      entities: change.entities ?? baseEntities(),
      credits: change.credits ?? [5000, 5000],
      rejected: change.rejected ?? [0, 0],
      points: change.points,
    });
    view.push(snapshot, tick * 33);
    sight.update(snapshot);
    controller.onSnapshot();
    return snapshot;
  }
  push(first);
  return { controller, view, sent, probes, markers, notices, push };
}

const ref = (id: number, serial = 1): EntityRef => ({ id, serial });
const entity = (row: number): Hit => ({ kind: 'entity', row });
const ground = (x: number, z: number): Hit => ({ kind: 'ground', x, z });
const NONE: Hit = { kind: 'none' };

/** Puts the controller in place mode for a barracks with the ghost on tiles (20, 20). */
function placing(h: ReturnType<typeof harness>) {
  h.controller.startPlacing(BARRACKS);
  h.controller.pointerMove(ground(21.5, 21.5));
  const request = h.probes[h.probes.length - 1][0];
  return request;
}

// --- Selection ---------------------------------------------------------------------------------

test('a click on an own unit selects it; each change adds 1 to revision', () => {
  const { controller } = harness();
  assert.equal(controller.selectionKind, 'none');
  const start = controller.revision;
  controller.leftClick(entity(RIFLE_A), false);
  assert.deepEqual(controller.selection, [ref(2)]);
  assert.equal(controller.selectionKind, 'units');
  assert.equal(controller.revision, start + 1);
  controller.leftClick(entity(RIFLE_B), false);
  assert.deepEqual(controller.selection, [ref(3)]);
  assert.equal(controller.revision, start + 2);
  controller.leftClick(entity(RIFLE_B), false);
  assert.equal(controller.revision, start + 2, 'the same selection is no change');
});

test('shift-click adds a unit to a unit selection or removes it', () => {
  const { controller } = harness();
  controller.leftClick(entity(RIFLE_A), true);
  assert.deepEqual(controller.selection, [ref(2)], 'shift on an empty selection selects');
  controller.leftClick(entity(OWN_TANK), true);
  assert.deepEqual(controller.selection, [ref(2), ref(4)]);
  controller.leftClick(entity(RIFLE_A), true);
  assert.deepEqual(controller.selection, [ref(4)]);
  controller.leftClick(entity(OWN_TANK), true);
  assert.deepEqual(controller.selection, []);
  assert.equal(controller.selectionKind, 'none');
});

test('shift-click on a unit replaces a structure selection; a click on an own structure selects it alone', () => {
  const { controller } = harness();
  controller.leftClick(entity(RIFLE_A), false);
  controller.leftClick(entity(OWN_BARRACKS), true);
  assert.deepEqual(controller.selection, [ref(1)]);
  assert.equal(controller.selectionKind, 'structure');
  controller.leftClick(entity(RIFLE_B), true);
  assert.deepEqual(controller.selection, [ref(3)]);
  assert.equal(controller.selectionKind, 'units');
  controller.leftClick(entity(BARRACKS_BUILDING), false);
  assert.deepEqual(controller.selection, [ref(7)], 'a structure under construction can be selected');
});

test('a click on anything else clears the selection; with shift nothing changes', () => {
  for (const hit of [entity(ENEMY_RIFLE), entity(ENEMY_HQ), ground(30, 30), NONE]) {
    const { controller } = harness();
    controller.leftClick(entity(RIFLE_A), false);
    const revision = controller.revision;
    controller.leftClick(hit, true);
    assert.deepEqual(controller.selection, [ref(2)]);
    assert.equal(controller.revision, revision);
    controller.leftClick(hit, false);
    assert.deepEqual(controller.selection, []);
    assert.equal(controller.revision, revision + 1);
    controller.leftClick(hit, false);
    assert.equal(controller.revision, revision + 1, 'clearing an empty selection is no change');
  }
});

test('boxSelect: only own units count; without shift they replace the selection', () => {
  const { controller } = harness();
  controller.boxSelect([OWN_HQ, RIFLE_A, ENEMY_RIFLE, OWN_TANK, RIFLE_A], false);
  assert.deepEqual(controller.selection, [ref(2), ref(4)]);
  controller.boxSelect([RIFLE_B], false);
  assert.deepEqual(controller.selection, [ref(3)]);
  controller.boxSelect([ENEMY_RIFLE, OWN_BARRACKS], false);
  assert.deepEqual(controller.selection, [], 'no own unit: the selection is cleared');
});

test('boxSelect with shift adds to a unit selection and replaces a structure selection only with rows left', () => {
  const { controller } = harness();
  controller.leftClick(entity(RIFLE_A), false);
  controller.boxSelect([RIFLE_A, OWN_TANK], true);
  assert.deepEqual(controller.selection, [ref(2), ref(4)]);
  controller.leftClick(entity(OWN_BARRACKS), false);
  const revision = controller.revision;
  controller.boxSelect([ENEMY_RIFLE], true);
  assert.deepEqual(controller.selection, [ref(1)]);
  assert.equal(controller.revision, revision);
  controller.boxSelect([RIFLE_B, ENEMY_RIFLE], true);
  assert.deepEqual(controller.selection, [ref(3)]);
  assert.equal(controller.selectionKind, 'units');
});

test('doubleClick on an own unit selects the own units of its type among those on screen', () => {
  const entities = [...baseEntities(), unit(8, 0, RIFLE, 30, 30), unit(9, 1, RIFLE, 31, 31), unit(10, 0, RIFLE, 60, 60)];
  const { controller } = harness({ entities });
  controller.doubleClick(entity(RIFLE_A), [RIFLE_A, RIFLE_B, OWN_TANK, 8, 9]);
  assert.deepEqual(controller.selection, [ref(2), ref(3), ref(8)]);
  for (const hit of [entity(ENEMY_RIFLE), entity(OWN_HQ), ground(1, 1), NONE]) {
    controller.doubleClick(hit, [OWN_TANK]);
    assert.deepEqual(controller.selection, [ref(2), ref(3), ref(8)], `${hit.kind} changes nothing`);
  }
});

test('doubleClick keeps the hit unit when it is not among the units on screen', () => {
  const entities = [...baseEntities(), unit(8, 0, RIFLE, 30, 30)];
  const { controller } = harness({ entities });
  controller.doubleClick(entity(RIFLE_B), []);
  assert.deepEqual(controller.selection, [ref(3)], 'alone on screen: the hit unit only');
  controller.doubleClick(entity(8), [RIFLE_A, OWN_TANK]);
  assert.deepEqual(controller.selection, [ref(2), ref(8)], 'ascending rows');
});

test('groups: assign stores a copy; recall selects the entities that still live', () => {
  const h = harness();
  const { controller } = h;
  controller.boxSelect([RIFLE_A, RIFLE_B], false);
  controller.assignGroup(1);
  controller.leftClick(entity(OWN_BARRACKS), false);
  controller.assignGroup(9);
  controller.leftClick(entity(OWN_TANK), false);
  controller.recallGroup(1);
  assert.deepEqual(controller.selection, [ref(2), ref(3)]);
  controller.recallGroup(9);
  assert.deepEqual(controller.selection, [ref(1)]);
  assert.equal(controller.selectionKind, 'structure');
  // Rifle A dies; its index is reused by a new unit.
  h.push({ entities: baseEntities().map((e) => (e.id === 2 ? { ...e, serial: 2 } : e)) });
  controller.recallGroup(1);
  assert.deepEqual(controller.selection, [ref(3)]);
});

test('groups: a group with no live entity changes nothing; a number outside 1 to 9 throws', () => {
  const h = harness();
  h.controller.leftClick(entity(RIFLE_A), false);
  h.controller.assignGroup(2);
  h.controller.leftClick(entity(OWN_TANK), false);
  h.push({ entities: baseEntities().filter((e) => e.id !== 2) });
  const revision = h.controller.revision;
  h.controller.recallGroup(2);
  h.controller.recallGroup(3);
  assert.deepEqual(h.controller.selection, [ref(4)]);
  assert.equal(h.controller.revision, revision);
  for (const bad of [0, 10, 1.5]) {
    assert.throws(() => h.controller.assignGroup(bad), /group/);
    assert.throws(() => h.controller.recallGroup(bad), /group/);
  }
});

test('onSnapshot drops dead entities and entities the viewer no longer owns from the selection', () => {
  const h = harness();
  h.controller.boxSelect([RIFLE_A, RIFLE_B, OWN_TANK], false);
  const revision = h.controller.revision;
  h.push();
  assert.equal(h.controller.revision, revision, 'nothing gone, no change');
  const entities = baseEntities()
    .filter((e) => e.id !== 3)
    .map((e) => (e.id === 4 ? { ...e, owner: 1 } : e));
  h.push({ entities });
  assert.deepEqual(h.controller.selection, [ref(2)]);
  assert.equal(h.controller.revision, revision + 1);
  h.push({ entities: entities.filter((e) => e.id !== 2) });
  assert.equal(h.controller.selectionKind, 'none');
});

// --- Orders ------------------------------------------------------------------------------------

test('right click with units: attack on another player, move on an own entity or the ground', () => {
  const h = harness();
  h.controller.boxSelect([RIFLE_A, RIFLE_B], false);
  h.controller.rightClick(entity(ENEMY_RIFLE));
  h.controller.rightClick(entity(OWN_TANK));
  h.controller.rightClick(ground(12.25, 3.5));
  h.controller.rightClick(NONE);
  const units = [ref(2), ref(3)];
  assert.deepEqual(h.sent, [
    { type: 'attack', units, target: ref(ENEMY_RIFLE) },
    { type: 'move', units, x: fixed(9.5), y: fixed(12.5) },
    { type: 'move', units, x: 12544, y: 3584 },
  ]);
  assert.deepEqual(h.markers, [
    [20.5, 20.5, 'attack'],
    [9.5, 12.5, 'move'],
    [12.25, 3.5, 'move'],
  ]);
});

test('orders need a unit selection', () => {
  const h = harness();
  h.controller.rightClick(ground(5, 5));
  h.controller.stop();
  h.controller.orderTo(5, 5);
  h.controller.startAttackMove();
  assert.equal(h.controller.mode.kind, 'idle');
  h.controller.leftClick(entity(OWN_BARRACKS), false);
  h.controller.stop();
  h.controller.orderTo(5, 5);
  h.controller.startAttackMove();
  assert.equal(h.controller.mode.kind, 'idle');
  assert.deepEqual(h.sent, []);
  assert.deepEqual(h.markers, []);
});

test('a right-click on the ground with a production structure selected sets its rally point', () => {
  const h = harness();
  h.controller.leftClick(entity(OWN_BARRACKS), false);
  h.controller.rightClick(ground(5.5, 20.25));
  assert.deepEqual(h.sent, [{ type: 'rally', structure: ref(OWN_BARRACKS), x: 5632, y: 20736 }]);
  assert.deepEqual(h.markers, [[5.5, 20.25, 'move']]);
});

test('no rally on an entity or with units selected', () => {
  const h = harness();
  h.controller.leftClick(entity(OWN_BARRACKS), false);
  // An enemy or an own entity under the pointer: no rally (a structure cannot attack or capture).
  h.controller.rightClick(entity(ENEMY_RIFLE));
  h.controller.rightClick(entity(RIFLE_A));
  h.controller.rightClick(NONE);
  // Units selected: a right-click on an enemy attacks, never a rally.
  h.controller.leftClick(entity(RIFLE_A), false);
  h.controller.rightClick(entity(ENEMY_RIFLE));
  assert.deepEqual(
    h.sent.map((intent) => intent.type),
    ['attack'],
  );
});

test('shift + right click queues a move, an attack or a capture; without shift the order replaces the queue', () => {
  const h = harness({ points: [0, 30, 30, -1, 0, 0, -1] });
  h.controller.boxSelect([RIFLE_A, RIFLE_B], false);
  const units = [ref(2), ref(3)];
  h.controller.rightClick(ground(12.25, 3.5), true);
  h.controller.rightClick(entity(ENEMY_RIFLE), true);
  h.controller.rightClick(ground(30.5, 30.5), true);
  h.controller.rightClick(ground(1, 2));
  assert.deepEqual(h.sent, [
    { type: 'waypoint', units, order: 1, x: 12544, y: 3584, target: null, point: -1 },
    { type: 'waypoint', units, order: 3, x: 0, y: 0, target: ref(ENEMY_RIFLE), point: -1 },
    { type: 'waypoint', units, order: 4, x: 0, y: 0, target: null, point: 0 },
    { type: 'move', units, x: fixed(1), y: fixed(2) },
  ]);
  assert.deepEqual(h.markers.map((m) => m[2]), ['move', 'attack', 'move', 'move']);
});

test('ctrl + right click force-fires: an own unit is attacked, the ground is fired at', () => {
  const h = harness();
  h.controller.leftClick(entity(OWN_TANK), false);
  h.controller.rightClick(entity(RIFLE_A), false, true);
  h.controller.rightClick(ground(12.25, 3.5), false, true);
  assert.deepEqual(h.sent, [
    { type: 'attack', units: [ref(OWN_TANK)], target: ref(RIFLE_A) },
    { type: 'attackGround', units: [ref(OWN_TANK)], x: 12544, y: 3584 },
  ]);
  assert.deepEqual(h.markers, [
    [5.5, 12.5, 'attack'],
    [12.25, 3.5, 'attack'],
  ]);
});

test('hold, guard, patrol and force-fire from the command bar', () => {
  const h = harness();
  // A function, so that an assertion on the mode does not narrow its type for the next one.
  const modeKind = (): string => h.controller.mode.kind;
  h.controller.hold();
  h.controller.startPatrol();
  assert.equal(modeKind(), 'idle', 'no units: no mode');
  h.controller.leftClick(entity(OWN_TANK), false);
  const units = [ref(OWN_TANK)];
  h.controller.hold();
  h.controller.startPatrol();
  assert.equal(modeKind(), 'patrol');
  h.controller.leftClick(ground(30, 30), false);
  h.controller.startGuard();
  h.controller.leftClick(entity(RIFLE_A), false);
  h.controller.startForceFire();
  h.controller.leftClick(entity(OWN_HQ), false);
  h.controller.startAttackMove();
  h.controller.leftClick(ground(8, 8), true);
  assert.equal(modeKind(), 'attackMove', 'shift keeps the attack-move mode');
  h.controller.leftClick(ground(9, 9), false);
  assert.equal(modeKind(), 'idle');
  h.controller.startGuard();
  h.controller.rightClick(ground(1, 1));
  assert.equal(modeKind(), 'idle', 'a right click leaves the mode');
  assert.deepEqual(h.sent, [
    { type: 'hold', units },
    { type: 'patrol', units, x: fixed(30), y: fixed(30) },
    { type: 'guard', units, x: fixed(5.5), y: fixed(12.5) },
    { type: 'attack', units, target: ref(OWN_HQ) },
    { type: 'waypoint', units, order: 2, x: fixed(8), y: fixed(8), target: null, point: -1 },
    { type: 'attackMove', units, x: fixed(9), y: fixed(9) },
  ]);
  assert.deepEqual(h.markers.map((m) => m[2]), ['patrol', 'guard', 'attack', 'attack', 'attack']);
});

test('positions are floored to fixed point and clamped to the map', () => {
  const h = harness();
  h.controller.leftClick(entity(OWN_TANK), false);
  h.controller.orderTo(-3, 64.2);
  h.controller.orderTo(1.00049, 2.9999);
  assert.deepEqual(h.sent, [
    { type: 'move', units: [ref(4)], x: 0, y: 64 * 1024 - 1 },
    { type: 'move', units: [ref(4)], x: 1024, y: 3071 },
  ]);
});

test('attack-move mode: a left click on the ground or an entity orders it and returns to idle', () => {
  const h = harness();
  h.controller.leftClick(entity(OWN_TANK), false);
  const revision = h.controller.revision;
  h.controller.startAttackMove();
  assert.deepEqual(h.controller.mode, { kind: 'attackMove' });
  assert.equal(h.controller.revision, revision + 1);
  h.controller.leftClick(NONE, false);
  assert.equal(h.controller.mode.kind, 'attackMove', 'a click on nothing keeps the mode');
  h.controller.leftClick(ground(30, 31), false);
  assert.equal(h.controller.mode.kind, 'idle');
  h.controller.startAttackMove();
  h.controller.leftClick(entity(RIFLE_A), false);
  assert.deepEqual(h.sent, [
    { type: 'attackMove', units: [ref(4)], x: fixed(30), y: fixed(31) },
    { type: 'attackMove', units: [ref(4)], x: fixed(5.5), y: fixed(12.5) },
  ]);
  assert.deepEqual(h.markers.map((m) => m[2]), ['attack', 'attack']);
  assert.deepEqual(h.controller.selection, [ref(4)], 'the click does not select');
});

test('attack-move mode: right click or cancel returns to idle with no order', () => {
  const h = harness();
  h.controller.leftClick(entity(OWN_TANK), false);
  h.controller.startAttackMove();
  h.controller.rightClick(entity(ENEMY_RIFLE));
  assert.equal(h.controller.mode.kind, 'idle');
  h.controller.startAttackMove();
  h.controller.cancel();
  assert.equal(h.controller.mode.kind, 'idle');
  assert.deepEqual(h.controller.selection, [ref(4)], 'cancel in a mode keeps the selection');
  assert.deepEqual(h.sent, []);
});

test('attack-move mode ends when the selection has no unit left', () => {
  const h = harness();
  h.controller.leftClick(entity(OWN_TANK), false);
  h.controller.startAttackMove();
  h.push({ entities: baseEntities().filter((e) => e.id !== 4) });
  assert.equal(h.controller.mode.kind, 'idle');
  h.controller.leftClick(ground(3, 3), false);
  assert.deepEqual(h.sent, []);
});

test('stop sends stop for the selection; orderTo attack-moves in attack-move mode, else moves', () => {
  const h = harness();
  h.controller.boxSelect([RIFLE_A, OWN_TANK], false);
  h.controller.stop();
  h.controller.orderTo(8, 9);
  h.controller.startAttackMove();
  h.controller.orderTo(10, 11);
  assert.equal(h.controller.mode.kind, 'idle');
  const units = [ref(2), ref(4)];
  assert.deepEqual(h.sent, [
    { type: 'stop', units },
    { type: 'move', units, x: fixed(8), y: fixed(9) },
    { type: 'attackMove', units, x: fixed(10), y: fixed(11) },
  ]);
  assert.deepEqual(h.markers, [
    [8, 9, 'move'],
    [10, 11, 'attack'],
  ]);
});

test('an intent holds a copy of the selection', () => {
  const h = harness();
  h.controller.boxSelect([RIFLE_A, OWN_TANK], false);
  h.controller.stop();
  h.controller.leftClick(entity(RIFLE_B), false);
  assert.deepEqual(h.sent[0], { type: 'stop', units: [ref(2), ref(4)] });
  assert.notEqual((h.sent[0] as { units: readonly EntityRef[] }).units, h.controller.selection);
});

// --- Placing a structure -------------------------------------------------------------------------

test('startPlacing: place mode with a pending refusal and no tile before the pointer meets the ground', () => {
  const h = harness();
  h.controller.leftClick(entity(OWN_TANK), false);
  h.controller.startAttackMove();
  h.controller.startPlacing(BARRACKS);
  assert.deepEqual(h.controller.mode, { kind: 'place', typeIndex: BARRACKS, footprint: 3, tile: null, refusal: 'pending' });
  assert.deepEqual(h.probes, []);
});

test('startPlacing does nothing when the build button is disabled or the type has none', () => {
  const h = harness({ credits: [100, 5000] });
  h.controller.startPlacing(BARRACKS);
  h.controller.startPlacing(RIFLE);
  assert.equal(h.controller.mode.kind, 'idle');
  const poor = harness({ entities: baseEntities().filter((e) => e.id !== 1 && e.id !== 7) });
  poor.controller.startPlacing(FACTORY);
  assert.equal(poor.controller.mode.kind, 'idle', 'the factory needs a complete barracks');
  assert.throws(() => h.controller.startPlacing(99), /unknown type index/);
});

test('startPlacing uses the tile under the last pointer position and probes it', () => {
  const h = harness();
  h.controller.pointerMove(ground(10.2, 7.9));
  assert.equal(h.controller.mode.kind, 'idle');
  assert.deepEqual(h.probes, [], 'no probe outside place mode');
  h.controller.startPlacing(BARRACKS);
  assert.deepEqual(h.controller.mode, { kind: 'place', typeIndex: BARRACKS, footprint: 3, tile: { x: 9, y: 6 }, refusal: 'pending' });
  assert.deepEqual(h.probes, [[1, BARRACKS, 9, 6]]);
  h.controller.cancel();
  h.controller.pointerMove(NONE);
  h.controller.startPlacing(BARRACKS);
  assert.equal((h.controller.mode as { tile: unknown }).tile, null, 'the pointer left the ground');
});

test('a pointer position of an earlier placement is not used by the next one', () => {
  const h = harness();
  placing(h);
  h.controller.cancel();
  const probes = h.probes.length;
  h.controller.startPlacing(BARRACKS);
  assert.deepEqual(h.controller.mode, { kind: 'place', typeIndex: BARRACKS, footprint: 3, tile: null, refusal: 'pending' });
  assert.equal(h.probes.length, probes, 'no probe of the old site');
  h.controller.cancel();
  h.controller.leftClick(entity(OWN_TANK), false);
  h.controller.startPlacing(BARRACKS);
  h.controller.pointerMove(ground(21.5, 21.5));
  h.controller.startAttackMove();
  assert.equal(h.controller.mode.kind, 'attackMove');
  h.controller.cancel();
  h.controller.startPlacing(FACTORY);
  assert.equal((h.controller.mode as { tile: unknown }).tile, null, 'any way out of place mode forgets the pointer');
});

test('pointerMove in place mode: rounded, clamped tile; a probe only when the tile changes', () => {
  const h = harness();
  h.controller.startPlacing(BARRACKS);
  h.controller.pointerMove(ground(10.2, 7.9));
  h.controller.pointerMove(ground(10.4, 7.6));
  h.controller.pointerMove(NONE);
  h.controller.pointerMove(ground(0.3, 63.9));
  h.controller.pointerMove(entity(ENEMY_RIFLE)); // (20.5, 20.5) -> round(19) = 19
  assert.deepEqual(h.probes, [
    [1, BARRACKS, 9, 6],
    [2, BARRACKS, 0, 61],
    [3, BARRACKS, 19, 19],
  ]);
  assert.deepEqual(h.controller.mode, { kind: 'place', typeIndex: BARRACKS, footprint: 3, tile: { x: 19, y: 19 }, refusal: 'pending' });
});

test('onProbe: the answer of the last request sets the refusal; older answers are ignored', () => {
  const h = harness();
  const request = placing(h);
  h.controller.onProbe(request, 'placement');
  assert.equal((h.controller.mode as { refusal: unknown }).refusal, 'placement');
  h.controller.pointerMove(ground(30.5, 30.5));
  const revision = h.controller.revision;
  h.controller.onProbe(request, null);
  assert.equal((h.controller.mode as { refusal: unknown }).refusal, 'pending', 'an old answer');
  assert.equal(h.controller.revision, revision);
  h.controller.onProbe(request + 1, null);
  assert.equal((h.controller.mode as { refusal: unknown }).refusal, null);
  assert.equal(h.controller.revision, revision + 1);
  h.controller.cancel();
  h.controller.onProbe(request + 1, 'credits');
  assert.deepEqual(h.controller.mode, { kind: 'idle' }, 'an answer outside place mode is ignored');
  assert.throws(() => h.controller.onProbe(request + 1, 'nonsense' as BuildRefusal), /unknown build refusal/);
});

test('onProbe with the refusal the mode already has changes nothing, not even the revision', () => {
  const h = harness();
  const request = placing(h);
  h.controller.onProbe(request, null);
  h.push({}, 6);
  const revision = h.controller.revision;
  h.controller.onProbe(request + 1, null);
  assert.equal(h.controller.revision, revision);
  h.controller.onProbe(request + 1, 'credits');
  assert.equal(h.controller.revision, revision + 1);
});

test('a left click with refusal null builds and returns to idle; with shift it stays and probes again', () => {
  const h = harness();
  let request = placing(h);
  h.controller.onProbe(request, null);
  h.controller.leftClick(ground(21.5, 21.5), true);
  assert.deepEqual(h.sent, [{ type: 'build', typeIndex: BARRACKS, tileX: 20, tileY: 20 }]);
  assert.equal(h.controller.mode.kind, 'place');
  assert.equal((h.controller.mode as { refusal: unknown }).refusal, 'pending');
  assert.deepEqual(h.probes[h.probes.length - 1], [request + 1, BARRACKS, 20, 20]);
  request = request + 1;
  h.controller.onProbe(request, null);
  h.controller.leftClick(ground(21.5, 21.5), false);
  assert.equal(h.sent.length, 2);
  assert.equal(h.controller.mode.kind, 'idle');
});

test('a left click while the probe is pending or refused sends nothing and reports cannot-place', () => {
  const h = harness();
  h.controller.leftClick(entity(OWN_TANK), false);
  h.controller.startPlacing(BARRACKS);
  h.controller.leftClick(ground(5, 5), false); // no tile yet
  const request = placing(h);
  h.controller.leftClick(ground(21.5, 21.5), false); // pending
  h.controller.onProbe(request, 'placement');
  h.controller.leftClick(ground(21.5, 21.5), false);
  assert.deepEqual(h.sent, []);
  assert.deepEqual(h.notices, ['cannot-place', 'cannot-place', 'cannot-place']);
  assert.equal(h.controller.mode.kind, 'place');
  assert.deepEqual(h.controller.selection, [ref(4)], 'clicks in place mode do not select');
});

test('right click or cancel leaves place mode', () => {
  const h = harness();
  h.controller.leftClick(entity(OWN_TANK), false);
  placing(h);
  h.controller.rightClick(ground(3, 3));
  assert.equal(h.controller.mode.kind, 'idle');
  placing(h);
  h.controller.cancel();
  assert.equal(h.controller.mode.kind, 'idle');
  assert.deepEqual(h.controller.selection, [ref(4)]);
  assert.deepEqual(h.sent, [], 'the right click gave no order');
});

test('onSnapshot repeats the probe 6 ticks after the last one, keeping the refusal until the answer', () => {
  const h = harness();
  const request = placing(h);
  h.controller.onProbe(request, null);
  h.push({}, 5);
  assert.equal(h.probes.length, 1);
  h.push({}, 1);
  assert.deepEqual(h.probes[1], [request + 1, BARRACKS, 20, 20]);
  assert.equal((h.controller.mode as { refusal: unknown }).refusal, null);
  h.push({}, 3);
  assert.equal(h.probes.length, 2);
  h.controller.onProbe(request, 'credits');
  assert.equal((h.controller.mode as { refusal: unknown }).refusal, null, 'the answer of the older probe is ignored');
});

test('no repeated probe without a tile or outside place mode', () => {
  const h = harness();
  h.controller.startPlacing(BARRACKS);
  h.push({}, 10);
  h.controller.cancel();
  h.push({}, 10);
  assert.deepEqual(h.probes, []);
});

// --- Training ----------------------------------------------------------------------------------

test('train sends a train intent for the selected own complete structure when the button is enabled', () => {
  const h = harness();
  h.controller.leftClick(entity(OWN_BARRACKS), false);
  h.controller.train(ROCKET);
  assert.deepEqual(h.sent, [{ type: 'train', structure: ref(1), typeIndex: ROCKET }]);
});

test('train does nothing without a valid structure selection or with a disabled button', () => {
  const full = baseEntities().map((e) => (e.id === 1 ? { ...e, queue: [RIFLE, RIFLE, RIFLE, RIFLE, RIFLE] } : e));
  const cases: { name: string; setup: SnapshotChange; select: number[]; typeIndex: number }[] = [
    { name: 'no selection', setup: {}, select: [], typeIndex: RIFLE },
    { name: 'units selected', setup: {}, select: [RIFLE_A], typeIndex: RIFLE },
    { name: 'under construction', setup: {}, select: [BARRACKS_BUILDING], typeIndex: RIFLE },
    { name: 'not produced here', setup: {}, select: [OWN_BARRACKS], typeIndex: TANK },
    { name: 'credits', setup: { credits: [50, 0] }, select: [OWN_BARRACKS], typeIndex: RIFLE },
    { name: 'queue full', setup: { entities: full }, select: [OWN_BARRACKS], typeIndex: RIFLE },
  ];
  for (const c of cases) {
    const h = harness(c.setup);
    for (const row of c.select) h.controller.leftClick(entity(row), false);
    h.controller.train(c.typeIndex);
    assert.deepEqual(h.sent, [], c.name);
  }
  assert.throws(() => harness().controller.train(-1), /unknown type index/);
});

test('cancelEntry sends a cancel intent for a filled slot of the selected own structure only', () => {
  const queued = baseEntities().map((e) => (e.id === 1 ? { ...e, queue: [RIFLE, ROCKET] } : e));
  const h = harness({ entities: queued });
  h.controller.cancelEntry(1);
  assert.deepEqual(h.sent, [], 'no selection');
  h.controller.leftClick(entity(OWN_BARRACKS), false);
  h.controller.cancelEntry(2);
  h.controller.cancelEntry(-1);
  assert.deepEqual(h.sent, [], 'empty slot');
  h.controller.cancelEntry(1);
  assert.deepEqual(h.sent, [{ type: 'cancel', structure: ref(1), slot: 1 }]);
});

// --- Other -------------------------------------------------------------------------------------

test('cancel in idle mode clears the selection', () => {
  const h = harness();
  h.controller.leftClick(entity(RIFLE_A), false);
  h.controller.cancel();
  assert.deepEqual(h.controller.selection, []);
  assert.equal(h.controller.mode.kind, 'idle');
});

test('onSnapshot reports rejected commands when the counter of the viewer grows', () => {
  const h = harness({ rejected: [2, 0] });
  assert.deepEqual(h.notices, [], 'no snapshot before the first');
  h.push({ rejected: [2, 5] });
  assert.deepEqual(h.notices, [], 'another player');
  h.push({ rejected: [3, 5] });
  assert.deepEqual(h.notices, ['rejected']);
  h.push({ rejected: [3, 5] });
  assert.deepEqual(h.notices, ['rejected']);
});

test('a hit row outside the latest snapshot throws', () => {
  const h = harness();
  assert.throws(() => h.controller.leftClick(entity(8), false), /outside/);
  assert.throws(() => h.controller.boxSelect([-1], false), /outside/);
});

test('a right-click on a capture point with infantry selected orders a capture; vehicles alone move; own points move', () => {
  // A neutral pump at tile (12, 12) and a pump of the viewer at (30, 12): kind, tileX, tileY, owner, progress, needed, captor.
  const h = harness({ points: [0, 12, 12, -1, 0, 0, -1, 0, 30, 12, 0, 0, 0, -1] });
  h.controller.boxSelect([RIFLE_A, OWN_TANK], false);
  assert.equal(h.controller.capturePointAt(ground(12.9, 12.6)), 0);
  assert.equal(h.controller.capturePointAt(ground(14, 12.5)), -1, 'more than 1 tile away');
  assert.equal(h.controller.capturePointAt(ground(30.5, 12.5)), -1, 'its own point');
  h.controller.rightClick(ground(12.9, 12.6));
  assert.deepEqual(h.sent.at(-1), { type: 'capture', units: [{ id: 2, serial: 1 }, { id: 4, serial: 1 }], point: 0 });
  assert.deepEqual(h.markers.at(-1), [12.5, 12.5, 'move']);
  h.controller.boxSelect([OWN_TANK], false);
  assert.equal(h.controller.capturePointAt(ground(12.5, 12.5)), -1, 'no infantry selected');
  h.controller.rightClick(ground(12.5, 12.5));
  assert.equal(h.sent.at(-1)?.type, 'move');
});
