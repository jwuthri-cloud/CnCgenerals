// Page logic: fog of war, drawn entities and remembered structures (play-spec section 8, "Sight").
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import { STATE_ATTACKING, STATE_IDLE, STATE_MOVING } from '../src/sim/index.ts';
import { createSight } from '../src/play/sight.ts';
import { VISION_EXPLORED, VISION_UNSEEN, VISION_VISIBLE, type Sight } from '../src/play/types.ts';
import { footprintCentre, makeSnapshot, tileCentre, type EntitySpec, type MemorySpec } from './helpers/snapshots.ts';

const HQ = matchTypeIndex('usa_headquarters'); // 4 x 4, sight 8 tiles + radius 2 tiles
const BARRACKS = matchTypeIndex('usa_training_ground'); // 3 x 3
// A unit with a sight of 6 tiles, the radius the tile checks below are drawn for.
const RIFLE = matchTypeIndex('iraq_recovery_crew'); // sight 6 tiles
const MAP = { width: 40, height: 40 };

function unitAt(id: number, owner: number, tileX: number, tileY: number, typeIndex = RIFLE): EntitySpec {
  return { id, typeIndex, owner, x: tileCentre(tileX), y: tileCentre(tileY) };
}

function structureAt(id: number, owner: number, typeIndex: number, tileX: number, tileY: number, extra: Partial<EntitySpec> = {}): EntitySpec {
  const footprint = MATCH_UNIT_TYPES[typeIndex].structure!.footprint;
  return { id, typeIndex, owner, x: footprintCentre(tileX, footprint), y: footprintCentre(tileY, footprint), ...extra };
}

function tile(sight: Sight, x: number, y: number): number {
  return sight.tiles[y * MAP.width + x];
}

test('a unit sees the tiles whose centre is within its sight', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  assert.ok(sight.tiles.every((value) => value === VISION_UNSEEN));
  sight.update(makeSnapshot({ entities: [unitAt(0, 0, 10, 10)] }));
  assert.equal(tile(sight, 16, 10), VISION_VISIBLE, 'distance 6');
  assert.equal(tile(sight, 17, 10), VISION_UNSEEN, 'distance 7');
  assert.equal(tile(sight, 14, 14), VISION_VISIBLE, '4, 4: 32 <= 36');
  assert.equal(tile(sight, 15, 14), VISION_UNSEEN, '5, 4: 41 > 36');
  assert.equal(tile(sight, 4, 10), VISION_VISIBLE);
  assert.equal(tile(sight, 3, 10), VISION_UNSEEN);
});

test('a structure under construction sees nothing (the default vision of the hand-made snapshots follows the simulation)', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  sight.update(makeSnapshot({ entities: [structureAt(0, 0, HQ, 4, 4, { constructionLeft: 500 })] }));
  assert.ok(sight.tiles.every((value) => value === VISION_UNSEEN));
});

test("the tiles are the viewer's part of the simulation's vision, remembered tiles included", () => {
  const area = MAP.width * MAP.height;
  const vision = [new Array<number>(area).fill(VISION_UNSEEN), new Array<number>(area).fill(VISION_VISIBLE)];
  vision[0][5 * MAP.width + 5] = VISION_EXPLORED;
  vision[0][5 * MAP.width + 25] = VISION_VISIBLE;
  for (const viewer of [0, 1]) {
    const sight = createSight(MAP, MATCH_UNIT_TYPES, viewer);
    sight.update(makeSnapshot({ tick: 2, entities: [unitAt(0, 0, 25, 5), unitAt(1, 1, 30, 30)], vision }));
    assert.deepEqual([...sight.tiles], vision[viewer], `viewer ${viewer}`);
  }
  const wrong = createSight({ width: 8, height: 8 }, MATCH_UNIT_TYPES, 0);
  assert.throws(() => wrong.update(makeSnapshot()), /3200 vision entries, a 8 x 8 map of 2 players needs 128/);
});

test('drawn: own entities always; another unit when the tile under its centre is in view', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  sight.update(
    makeSnapshot({
      entities: [unitAt(0, 0, 10, 10), unitAt(1, 1, 16, 10), unitAt(2, 1, 17, 10), unitAt(3, 0, 39, 39)],
    }),
  );
  assert.deepEqual([...sight.drawn], [1, 1, 0, 1]);
});

test('drawn: another structure when at least one footprint tile is in view', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  // The unit sees up to tile 16 on its row; the barracks covers tiles 16..18, centre at 17.5.
  sight.update(makeSnapshot({ entities: [unitAt(0, 0, 10, 11), structureAt(1, 1, BARRACKS, 16, 10), structureAt(2, 1, BARRACKS, 17, 10)] }));
  assert.deepEqual([...sight.drawn], [1, 1, 0]);
  assert.equal(sight.structures.length, 1);
  assert.deepEqual(sight.structures[0], {
    ref: { id: 1, serial: 1 },
    typeIndex: BARRACKS,
    owner: 1,
    tileX: 16,
    tileY: 10,
    hp: 100,
    constructionLeft: 0,
    current: true,
    row: 1,
  });
});

// ---- attackers are revealed ----

// The viewer's barracks at tiles 2..4 sees 7.5 tiles from its centre (3.5, 3.5); the enemy tank
// at tile (20, 3) is far outside that.
const TANK = matchTypeIndex('usa_strike_tank');

function attacker(targetRow: number, state = STATE_ATTACKING): EntitySpec {
  return { ...unitAt(5, 1, 20, 3, TANK), state, targetRow };
}

test('a unit that attacks an entity of the viewer is drawn under the fog; its tile stays unseen', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  sight.update(makeSnapshot({ entities: [structureAt(1, 0, BARRACKS, 2, 2), attacker(0)] }));
  assert.deepEqual([...sight.drawn], [1, 1]);
  assert.equal(tile(sight, 20, 3), VISION_UNSEEN);
  assert.equal(sight.isVisible(20.5, 3.5), false);
});

test('an attacker is not revealed when its target is not the viewer\'s, when it has no target or when it does not attack', () => {
  const viewerBarracks = structureAt(1, 0, BARRACKS, 2, 2);
  const thirdPlayerUnit = unitAt(3, 2, 30, 30);
  const cases: { name: string; enemy: EntitySpec }[] = [
    { name: 'target of a third player', enemy: attacker(1) },
    { name: 'target of its own player', enemy: attacker(3) },
    { name: 'no target', enemy: attacker(-1) },
    { name: 'idle with a target', enemy: attacker(0, STATE_IDLE) },
    { name: 'moving with a target', enemy: attacker(0, STATE_MOVING) },
  ];
  for (const { name, enemy } of cases) {
    const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
    const ownUnitOfTarget = unitAt(6, 1, 25, 3);
    sight.update(makeSnapshot({ entities: [viewerBarracks, thirdPlayerUnit, enemy, ownUnitOfTarget], credits: [0, 0, 0] }));
    assert.equal(sight.drawn[2], 0, name);
  }
});

test('an attacker is hidden again in the next update once it stops attacking', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  const barracks = structureAt(1, 0, BARRACKS, 2, 2);
  sight.update(makeSnapshot({ tick: 1, entities: [barracks, attacker(0)] }));
  assert.equal(sight.drawn[1], 1);
  sight.update(makeSnapshot({ tick: 2, entities: [barracks, attacker(-1, STATE_IDLE)] }));
  assert.equal(sight.drawn[1], 0);
  assert.equal(tile(sight, 20, 3), VISION_UNSEEN, 'never explored');
});

test('a target row outside the snapshot throws', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  assert.throws(() => sight.update(makeSnapshot({ entities: [structureAt(1, 0, BARRACKS, 2, 2), attacker(2)] })), /row 1 has target row 2, the snapshot has 2 rows/);
});

test('own structures are always listed as current', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  sight.update(makeSnapshot({ entities: [structureAt(4, 0, HQ, 30, 30, { constructionLeft: 9, hp: 300 })] }));
  assert.deepEqual(sight.structures, [
    { ref: { id: 4, serial: 1 }, typeIndex: HQ, owner: 0, tileX: 30, tileY: 30, hp: 300, constructionLeft: 9, current: true, row: 0 },
  ]);
});

/** The barracks of player 1 at tiles 14..16, 10..12, as player 0 remembers it. */
function rememberedBarracks(id: number, extra: Partial<MemorySpec> = {}): MemorySpec {
  const { x, y } = structureAt(id, 1, BARRACKS, 14, 10);
  return { player: 0, id, typeIndex: BARRACKS, owner: 1, x, y, hp: 500, constructionLeft: 199, ...extra };
}

test('a structure out of view is listed as the simulation remembers it', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  const enemy = structureAt(7, 1, BARRACKS, 14, 10, { hp: 600, constructionLeft: 198 });
  // The scout has left; the barracks has changed since, unseen.
  sight.update(makeSnapshot({ tick: 3, entities: [unitAt(0, 0, 10, 30), enemy], memory: [rememberedBarracks(7), { ...rememberedBarracks(7), player: 1, hp: 1 }] }));
  const expected = { ref: { id: 7, serial: 1 }, typeIndex: BARRACKS, owner: 1, tileX: 14, tileY: 10, hp: 500, constructionLeft: 199, current: false, row: -1 };
  assert.deepEqual(sight.structures, [expected], 'only the memory of the viewer counts');
  assert.deepEqual([...sight.drawn], [1, 0]);
  // Seen again: current, with the real values, even while the simulation's memory still lists it.
  sight.update(makeSnapshot({ tick: 5, entities: [unitAt(0, 0, 10, 11), { ...enemy, hp: 950, constructionLeft: 0 }], memory: [rememberedBarracks(7, { hp: 950, constructionLeft: 0 })] }));
  assert.deepEqual(sight.structures, [{ ...expected, hp: 950, constructionLeft: 0, current: true, row: 1 }]);
});

test('a remembered structure is listed even after it died; once the simulation forgets it, it leaves the list', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  sight.update(makeSnapshot({ tick: 2, entities: [unitAt(0, 0, 10, 30)], memory: [rememberedBarracks(7)] }));
  assert.equal(sight.structures.length, 1);
  assert.equal(sight.structures[0].current, false);
  sight.update(makeSnapshot({ tick: 3, entities: [unitAt(0, 0, 10, 11)] }));
  assert.deepEqual(sight.structures, []);
});

test('a remembered structure is kept when its index is reused elsewhere; the list is ordered by entity index', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  const second = structureAt(9, 1, BARRACKS, 12, 14);
  sight.update(
    makeSnapshot({
      tick: 2,
      entities: [
        unitAt(0, 0, 10, 30),
        structureAt(1, 0, BARRACKS, 30, 30),
        structureAt(3, 1, BARRACKS, 14, 10),
        unitAt(5, 0, 30, 20),
        { ...structureAt(9, 1, BARRACKS, 33, 21), serial: 2 },
      ],
      memory: [rememberedBarracks(3), { ...rememberedBarracks(9), x: second.x, y: second.y }],
    }),
  );
  const list = sight.structures.map((s) => [s.ref.id, s.ref.serial, s.current, s.row]);
  assert.deepEqual(list, [
    [1, 1, true, 1],
    [3, 1, false, -1],
    [9, 1, false, -1],
    [9, 2, true, 4],
  ]);
});

test('viewer null: every tile in view, every entity drawn, every structure current', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, null);
  assert.ok(sight.tiles.every((value) => value === VISION_VISIBLE));
  sight.update(makeSnapshot({ entities: [unitAt(0, 1, 39, 39), structureAt(1, 1, HQ, 30, 2), structureAt(2, 0, BARRACKS, 2, 30)] }));
  assert.deepEqual([...sight.drawn], [1, 1, 1]);
  assert.deepEqual(
    sight.structures.map((s) => [s.ref.id, s.current, s.row]),
    [
      [1, true, 1],
      [2, true, 2],
    ],
  );
  assert.equal(sight.isVisible(39.9, 0), true);
});

test('isVisible: the tile under the point is in view; false outside the map', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  sight.update(makeSnapshot({ tick: 1, entities: [unitAt(0, 0, 10, 10)] }));
  sight.update(makeSnapshot({ tick: 2, entities: [unitAt(0, 0, 30, 30)] }));
  assert.equal(sight.isVisible(30.99, 30.01), true);
  assert.equal(sight.isVisible(10.5, 10.5), false, 'explored is not in view');
  assert.equal(sight.isVisible(-0.01, 30), false);
  assert.equal(sight.isVisible(30, 40), false);
  assert.throws(() => sight.isVisible(Number.NaN, 1), /finite/);
});

test('drawn has one entry per row of the last update', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  const many = Array.from({ length: 300 }, (_, i) => unitAt(i, 0, i % 40, Math.floor(i / 40)));
  sight.update(makeSnapshot({ tick: 1, entities: many }));
  assert.equal(sight.drawn.length, 300);
  sight.update(makeSnapshot({ tick: 2, entities: many.slice(0, 3) }));
  assert.equal(sight.drawn.length, 3);
});

test('invalid input throws', () => {
  assert.throws(() => createSight({ width: 0, height: 4 }, MATCH_UNIT_TYPES, 0), /positive integers/);
  assert.throws(() => createSight(MAP, MATCH_UNIT_TYPES, -1), /viewer/);
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 0);
  assert.throws(() => sight.update(makeSnapshot({ entities: [{ ...unitAt(0, 0, 1, 1), typeIndex: 99 }] })), /unknown type index/);
  assert.throws(() => sight.update(makeSnapshot({ entities: [unitAt(0, 0, 1, 1), { ...unitAt(1, 1, 1, 1), x: -5 }] })), /outside the map/);
});

test('a viewer that is not a player of the snapshot throws on update', () => {
  const sight = createSight(MAP, MATCH_UNIT_TYPES, 7);
  assert.throws(() => sight.update(makeSnapshot({ entities: [unitAt(0, 0, 1, 1)] })), /viewer 7 is not a player of the snapshot \(2 players\)/);
  const last = createSight(MAP, MATCH_UNIT_TYPES, 2);
  assert.throws(() => last.update(makeSnapshot({ entities: [unitAt(0, 0, 1, 1)] })), /viewer 2/);
  assert.doesNotThrow(() => last.update(makeSnapshot({ entities: [unitAt(0, 2, 1, 1)], credits: [0, 0, 0] })));
});
