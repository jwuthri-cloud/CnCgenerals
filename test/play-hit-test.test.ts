// Page logic: what is under a pixel and which own units a box holds (play-spec section 8, "Hit test").
// A fake top-down ScreenMapper: pixel = world * 10, so 16 pixels = 1.6 tiles.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import { createHitTester } from '../src/play/hit-test.ts';
import { createSight } from '../src/play/sight.ts';
import { createMatchView } from '../src/play/view.ts';
import type { ScreenMapper } from '../src/play/types.ts';
import type { Snapshot } from '../src/play/protocol.ts';
import { fixed, footprintCentre, makeSnapshot, type EntitySpec } from './helpers/snapshots.ts';

const HQ = matchTypeIndex('usa_headquarters');
const RIFLE = matchTypeIndex('usa_rifleman');
const TANK = matchTypeIndex('usa_strike_tank');
const MAP = { width: 40, height: 40 };
const PIXELS_PER_TILE = 10;

type Projected = { x: number; y: number; z: number };

function topDownMapper(hidden: (point: Projected) => boolean = () => false): ScreenMapper & { projected: Projected[] } {
  const projected: Projected[] = [];
  return {
    projected,
    groundAt(clientX, clientY) {
      const x = clientX / PIXELS_PER_TILE;
      const z = clientY / PIXELS_PER_TILE;
      return x >= 0 && z >= 0 && x <= MAP.width && z <= MAP.height ? { x, z } : null;
    },
    project(x, y, z) {
      projected.push({ x, y, z });
      return hidden({ x, y, z }) ? null : { x: x * PIXELS_PER_TILE, y: z * PIXELS_PER_TILE };
    },
    heightAt: () => 2,
  };
}

function unit(id: number, owner: number, x: number, z: number, typeIndex = RIFLE): EntitySpec {
  return { id, typeIndex, owner, x: fixed(x), y: fixed(z) };
}

function headquarters(id: number, owner: number, tileX: number, tileY: number): EntitySpec {
  return { id, typeIndex: HQ, owner, x: footprintCentre(tileX, 4), y: footprintCentre(tileY, 4) };
}

function setup(snapshots: Snapshot[], viewer: number | null, mapper = topDownMapper()) {
  const view = createMatchView(1);
  const sight = createSight(MAP, MATCH_UNIT_TYPES, viewer);
  snapshots.forEach((snapshot, i) => {
    view.push(snapshot, i * 33);
    sight.update(snapshot);
  });
  return { hits: createHitTester({ view, sight, mapper, unitTypes: MATCH_UNIT_TYPES, viewer }), mapper, view, sight };
}

test('the nearest drawn unit within 16 pixels wins, projected 0.6 above the ground', () => {
  const { hits, mapper } = setup([makeSnapshot({ entities: [unit(0, 0, 10, 10), unit(1, 0, 10.5, 10), unit(2, 0, 11.2, 10)] })], 0);
  assert.deepEqual(hits.hitAt(108, 100), { kind: 'entity', row: 1 });
  assert.deepEqual(hits.hitAt(101, 100), { kind: 'entity', row: 0 });
  assert.ok(mapper.projected.every((point) => Math.abs(point.y - 2.6) < 1e-12), 'height of the ground + 0.6');
});

test('a unit exactly 16 pixels away is hit; 17 pixels away is not', () => {
  const { hits } = setup([makeSnapshot({ entities: [unit(0, 0, 10, 10)] })], 0);
  assert.deepEqual(hits.hitAt(116, 100), { kind: 'entity', row: 0 });
  assert.deepEqual(hits.hitAt(100, 117), { kind: 'ground', x: 10, z: 11.7 });
});

test('units that are not drawn, or behind the camera, are not hit', () => {
  const hidden = topDownMapper((point) => point.x > 20);
  // Viewer 0 sees 6 tiles around (10, 10): the enemy at (30, 30) is not drawn.
  const { hits } = setup([makeSnapshot({ entities: [unit(0, 0, 10, 10), unit(1, 1, 30, 30), unit(2, 0, 25, 10)] })], 0, hidden);
  assert.deepEqual(hits.hitAt(300, 300), { kind: 'ground', x: 30, z: 30 });
  assert.deepEqual(hits.hitAt(250, 100), { kind: 'ground', x: 25, z: 10 });
});

test('positions come from the latest snapshot, not the interpolated one', () => {
  const first = makeSnapshot({ tick: 1, entities: [unit(0, 0, 10, 10)] });
  const second = makeSnapshot({ tick: 2, entities: [unit(0, 0, 20, 10)] });
  const { hits } = setup([first, second], 0);
  assert.deepEqual(hits.hitAt(200, 100), { kind: 'entity', row: 0 });
  assert.equal(hits.hitAt(150, 100).kind, 'ground');
});

test('a ground point inside the footprint of a current drawn structure hits that structure', () => {
  // HQ of player 1 at tiles 12..15 is in view of the unit at (10, 10).
  const { hits } = setup([makeSnapshot({ entities: [unit(0, 0, 10, 10), headquarters(1, 1, 12, 8)] })], 0);
  assert.deepEqual(hits.hitAt(155, 119), { kind: 'entity', row: 1 });
  assert.deepEqual(hits.hitAt(160, 100), { kind: 'ground', x: 16, z: 10 }, 'the footprint ends at tile 16');
});

test('a unit is preferred to the structure under it', () => {
  const { hits } = setup([makeSnapshot({ entities: [headquarters(0, 0, 10, 10), unit(1, 0, 12, 12)] })], 0);
  assert.deepEqual(hits.hitAt(121, 121), { kind: 'entity', row: 1 });
  assert.deepEqual(hits.hitAt(105, 105), { kind: 'entity', row: 0 });
});

test('a remembered structure (current: false) is not hit', () => {
  const seen = makeSnapshot({ tick: 1, entities: [unit(0, 0, 10, 10), headquarters(1, 1, 12, 8)] });
  const hq = headquarters(1, 1, 12, 8);
  // The simulation remembers the headquarters for player 0 once its unit has gone.
  const away = makeSnapshot({ tick: 2, entities: [unit(0, 0, 10, 35), hq], memory: [{ player: 0, ...hq }] });
  const { hits, sight } = setup([seen, away], 0);
  assert.equal(sight.structures[0].current, false);
  assert.deepEqual(hits.hitAt(130, 100), { kind: 'ground', x: 13, z: 10 });
});

test('no unit and no ground: none', () => {
  const { hits } = setup([makeSnapshot({ entities: [unit(0, 0, 10, 10)] })], 0);
  assert.deepEqual(hits.hitAt(-50, 100), { kind: 'none' });
});

test('unitsInBox: own units (not structures) inside the box, ascending, corners in any order', () => {
  const entities = [
    headquarters(0, 0, 10, 10),
    unit(1, 0, 11, 11),
    unit(2, 1, 12, 12),
    unit(3, 0, 13, 13, TANK),
    unit(4, 0, 30, 30),
    unit(5, 0, 15, 15),
  ];
  const { hits } = setup([makeSnapshot({ entities })], 0);
  assert.deepEqual(hits.unitsInBox(100, 100, 150, 150), [1, 3, 5]);
  assert.deepEqual(hits.unitsInBox(150, 150, 100, 100), [1, 3, 5]);
  assert.deepEqual(hits.unitsInBox(100, 100, 129, 140), [1]);
});

test('unitsInBox with viewer null is empty', () => {
  const { hits } = setup([makeSnapshot({ entities: [unit(0, 0, 10, 10)] })], null);
  assert.deepEqual(hits.unitsInBox(0, 0, 400, 400), []);
  assert.deepEqual(hits.hitAt(100, 100), { kind: 'entity', row: 0 }, 'a spectator still hits drawn units');
});

test('a sight that was not updated with the latest snapshot throws', () => {
  const { hits, view } = setup([makeSnapshot({ tick: 1, entities: [unit(0, 0, 10, 10)] })], 0);
  view.push(makeSnapshot({ tick: 2, entities: [unit(0, 0, 10, 10), unit(1, 0, 12, 12)] }), 50);
  assert.throws(() => hits.hitAt(100, 100), /update the sight/);
});
