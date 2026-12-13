// Match feed (play-spec section 11 "Feed"): the drawn units of the view as a UnitFeed. Hand-made snapshots, a fake
// view and a fake sight; no other page module is needed.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import type { UnitTypeDef } from '../src/sim/index.ts';
import type { Snapshot } from '../src/play/protocol.ts';
import type { GroundPoint, MatchView, Sight } from '../src/play/types.ts';
import { createMatchFeed } from '../src/render/match/feed.ts';
import {
  KIND_INFANTRY_RIFLE,
  KIND_INFANTRY_ROCKET,
  KIND_VEHICLE_HARVESTER,
  KIND_VEHICLE_SCOUT,
  KIND_VEHICLE_TANK,
} from '../src/render/types.ts';

const TILE = 1024;

function unitType(id: string, maxHp: number, structure = false): UnitTypeDef {
  return {
    id,
    armorClass: 0,
    maxHp,
    radius: structure ? 2 * TILE : TILE / 2,
    speed: structure ? 0 : 64,
    sight: 6 * TILE,
    weapon: null,
    ...(structure ? { structure: { footprint: 4, dropOff: true, produces: [] } } : {}),
  };
}

const HEADQUARTERS = 0;
const HARVESTER = 1;
const RIFLE = 2;
const ROCKET = 3;
const SCOUT = 4;
const TANK = 5;
const UNIT_TYPES: readonly UnitTypeDef[] = [
  unitType('usa_headquarters', 3000, true),
  unitType('usa_cargo_hauler', 300),
  unitType('usa_rifleman', 100),
  unitType('usa_missile_team', 90),
  unitType('usa_recon_car', 250),
  unitType('usa_strike_tank', 600),
];

type Row = { id: number; serial?: number; type: number; owner?: number; state?: number; x: number; y: number; facing?: number; hp: number; target?: number };

function snapshot(tick: number, rows: readonly Row[]): Snapshot {
  const count = rows.length;
  const column = <T>(make: (n: number) => T, fill: (out: T) => void): T => {
    const out = make(count);
    fill(out);
    return out;
  };
  return {
    tick,
    over: false,
    count,
    id: column((n) => new Uint16Array(n), (out) => rows.forEach((r, i) => (out[i] = r.id))),
    serial: column((n) => new Uint32Array(n), (out) => rows.forEach((r, i) => (out[i] = r.serial ?? 1))),
    typeIndex: column((n) => new Uint8Array(n), (out) => rows.forEach((r, i) => (out[i] = r.type))),
    owner: column((n) => new Uint8Array(n), (out) => rows.forEach((r, i) => (out[i] = r.owner ?? 0))),
    state: column((n) => new Uint8Array(n), (out) => rows.forEach((r, i) => (out[i] = r.state ?? 0))),
    x: column((n) => new Int32Array(n), (out) => rows.forEach((r, i) => (out[i] = r.x))),
    y: column((n) => new Int32Array(n), (out) => rows.forEach((r, i) => (out[i] = r.y))),
    facing: column((n) => new Uint16Array(n), (out) => rows.forEach((r, i) => (out[i] = r.facing ?? 0))),
    hp: column((n) => new Int32Array(n), (out) => rows.forEach((r, i) => (out[i] = r.hp))),
    targetRow: column((n) => new Int32Array(n), (out) => rows.forEach((r, i) => (out[i] = r.target ?? -1))),
    constructionLeft: new Int32Array(count),
    cargo: new Int32Array(count),
    queueLength: new Uint8Array(count),
    queueTypes: new Uint8Array(count * 5),
    queueTicksLeft: new Int32Array(count),
    credits: new Int32Array(2),
    rejected: new Int32Array(2),
    defeated: new Uint8Array(2),
    resourceAmount: new Int32Array(0),
    vision: new Uint8Array(0), // no sight of a viewer reads it here
    memory: new Int32Array(0),
    power: new Int32Array(14),
    points: new Int32Array(0),
  };
}

/** A view whose rows are matched by the test's `previousRows` table and whose alpha is fixed. */
function fakeView(latest: Snapshot | null, previous: Snapshot | null, previousRows: readonly number[] = [], alpha = 0.25): MatchView & { alphaCalls: number[] } {
  const alphaCalls: number[] = [];
  return {
    latest,
    previous,
    speed: 1,
    alphaCalls,
    push(): void {
      throw new Error('not used');
    },
    alpha(nowMs: number): number {
      alphaCalls.push(nowMs);
      return alpha;
    },
    rowOf(): number {
      throw new Error('not used');
    },
    previousRow(row: number): number {
      return previous === null ? -1 : (previousRows[row] ?? -1);
    },
    positionOf(): GroundPoint {
      throw new Error('not used');
    },
  };
}

function fakeSight(drawn: readonly number[]): Sight {
  return {
    viewer: 0,
    tiles: new Uint8Array(0),
    drawn: Uint8Array.from(drawn),
    structures: [],
    update(): void {
      throw new Error('not used');
    },
    isVisible(): boolean {
      throw new Error('not used');
    },
  };
}

test('every drawn unit gets the kind of its type id; structures and undrawn units are left out', () => {
  const latest = snapshot(10, [
    { id: 0, type: HEADQUARTERS, x: 20 * TILE, y: 20 * TILE, hp: 3000 },
    { id: 1, type: HARVESTER, x: 3 * TILE, y: 4 * TILE, hp: 300 },
    { id: 2, type: RIFLE, x: 5 * TILE, y: 5 * TILE, hp: 100, owner: 1, state: 2 },
    { id: 3, type: ROCKET, x: 6 * TILE, y: 5 * TILE, hp: 90 },
    { id: 4, type: SCOUT, x: 7 * TILE, y: 5 * TILE, hp: 250, state: 1 },
    { id: 5, type: TANK, x: 8 * TILE, y: 5 * TILE, hp: 600 },
    { id: 6, type: TANK, x: 9 * TILE, y: 5 * TILE, hp: 600, owner: 1 },
  ]);
  const feed = createMatchFeed(fakeView(latest, null), fakeSight([1, 1, 1, 1, 1, 1, 0]), UNIT_TYPES, 16);
  feed.update(0);
  assert.equal(feed.count, 5);
  assert.deepEqual(Array.from(feed.row.subarray(0, 5)), [1, 2, 3, 4, 5]);
  assert.deepEqual(Array.from(feed.kind.subarray(0, 5)), [
    KIND_VEHICLE_HARVESTER,
    KIND_INFANTRY_RIFLE,
    KIND_INFANTRY_ROCKET,
    KIND_VEHICLE_SCOUT,
    KIND_VEHICLE_TANK,
  ]);
  assert.deepEqual(Array.from(feed.owner.subarray(0, 5)), [0, 1, 0, 0, 0]);
  assert.deepEqual(Array.from(feed.state.subarray(0, 5)), [0, 2, 0, 1, 0]);
  assert.equal(feed.x[0], 3);
  assert.equal(feed.z[0], 4);
});

test('a unit type without a drawn kind throws when the feed is created; a structure type needs none', () => {
  const view = fakeView(null, null);
  assert.throws(() => createMatchFeed(view, fakeSight([]), [...UNIT_TYPES, unitType('walker', 50)], 8), /unit type "walker" has no drawn kind/);
  assert.doesNotThrow(() => createMatchFeed(view, fakeSight([]), [...UNIT_TYPES, unitType('tower', 900, true)], 8));
});

test('hit points: max(1, round(255 * hp / maxHp))', () => {
  const latest = snapshot(1, [
    { id: 0, type: HARVESTER, x: 0, y: 0, hp: 300 },
    { id: 1, type: HARVESTER, x: 0, y: 0, hp: 150 },
    { id: 2, type: HARVESTER, x: 0, y: 0, hp: 1 },
    { id: 3, type: TANK, x: 0, y: 0, hp: 1 },
    { id: 4, type: TANK, x: 0, y: 0, hp: 299 },
  ]);
  const feed = createMatchFeed(fakeView(latest, null), fakeSight([1, 1, 1, 1, 1]), UNIT_TYPES, 8);
  feed.update(0);
  // 127.5 rounds up; 255 / 300 = 0.85 rounds to 1; 255 / 600 = 0.425 rounds to 0 and becomes 1.
  assert.deepEqual(Array.from(feed.hp.subarray(0, 5)), [255, 128, 1, 1, Math.round((255 * 299) / 600)]);
});

test('facing in radians; aim points at the target, else equals the facing', () => {
  const latest = snapshot(1, [
    { id: 0, type: TANK, x: 10 * TILE, y: 10 * TILE, facing: 256, hp: 600, target: 1 },
    { id: 1, type: TANK, x: 7 * TILE, y: 10 * TILE, facing: 512, hp: 600, owner: 1 },
    { id: 2, type: SCOUT, x: 4 * TILE, y: 4 * TILE, facing: 128, hp: 250, target: 3 },
    { id: 3, type: RIFLE, x: 4 * TILE, y: 4 * TILE, hp: 100, owner: 1 },
  ]);
  const feed = createMatchFeed(fakeView(latest, null), fakeSight([1, 1, 1, 1]), UNIT_TYPES, 8);
  feed.update(0);
  assert.equal(feed.facing[0], Math.fround(Math.PI / 2));
  assert.equal(feed.aim[0], Math.fround(Math.PI), 'the target lies on -x');
  assert.equal(feed.aim[1], feed.facing[1], 'no target: aim = facing');
  assert.equal(feed.facing[1], Math.fround(Math.PI));
  assert.equal(feed.aim[2], Math.fround(Math.PI / 4), 'a target on the same point: aim = facing');
});

test('the aim of a target that is not drawn still points at it', () => {
  const latest = snapshot(1, [
    { id: 0, type: TANK, x: 2 * TILE, y: 2 * TILE, hp: 600, target: 1 },
    { id: 1, type: TANK, x: 2 * TILE, y: 6 * TILE, hp: 600, owner: 1 },
  ]);
  const feed = createMatchFeed(fakeView(latest, null), fakeSight([1, 0]), UNIT_TYPES, 8);
  feed.update(0);
  assert.equal(feed.count, 1);
  assert.equal(feed.aim[0], Math.fround(Math.PI / 2));
});

test('previous positions come from view.previousRow; a new entity starts at its latest position', () => {
  const previous = snapshot(4, [
    { id: 3, type: TANK, x: 1 * TILE, y: 2 * TILE, hp: 600 },
    { id: 5, type: RIFLE, x: 8 * TILE, y: 8 * TILE, hp: 100 },
  ]);
  const latest = snapshot(5, [
    { id: 2, type: SCOUT, x: 30 * TILE, y: 31 * TILE, hp: 250 },
    { id: 3, type: TANK, x: 1.5 * TILE, y: 2.25 * TILE, hp: 600 },
    { id: 5, type: RIFLE, x: 9 * TILE, y: 8 * TILE, hp: 100 },
  ]);
  const feed = createMatchFeed(fakeView(latest, previous, [-1, 0, 1]), fakeSight([1, 1, 1]), UNIT_TYPES, 8);
  feed.update(0);
  assert.deepEqual([feed.prevX[0], feed.prevZ[0], feed.x[0], feed.z[0]], [30, 31, 30, 31]);
  assert.deepEqual([feed.prevX[1], feed.prevZ[1], feed.x[1], feed.z[1]], [1, 2, 1.5, 2.25]);
  assert.deepEqual([feed.prevX[2], feed.prevZ[2], feed.x[2], feed.z[2]], [8, 8, 9, 8]);
});

test('without a previous snapshot every previous position is the latest one', () => {
  const latest = snapshot(0, [{ id: 0, type: TANK, x: 5 * TILE, y: 6 * TILE, hp: 600 }]);
  const feed = createMatchFeed(fakeView(latest, null), fakeSight([1]), UNIT_TYPES, 8);
  feed.update(0);
  assert.deepEqual([feed.prevX[0], feed.prevZ[0]], [5, 6]);
});

test('update rebuilds from the view and returns view.alpha(nowMs)', () => {
  const view = fakeView(snapshot(3, [{ id: 0, type: TANK, x: TILE, y: TILE, hp: 600 }]), null, [], 0.4);
  const sight = fakeSight([1]);
  const feed = createMatchFeed(view, sight, UNIT_TYPES, 8);
  assert.equal(feed.count, 0, 'nothing before the first update');
  assert.equal(feed.update(1234), 0.4);
  assert.deepEqual(view.alphaCalls, [1234]);
  assert.equal(feed.count, 1);
  sight.drawn[0] = 0;
  feed.update(1250);
  assert.equal(feed.count, 0, 'the next update follows the sight');
});

test('no snapshot yet: an empty feed', () => {
  const feed = createMatchFeed(fakeView(null, null, [], 1), fakeSight([]), UNIT_TYPES, 8);
  assert.equal(feed.update(0), 1);
  assert.equal(feed.count, 0);
});

test('more drawn units than the capacity throws; a bad capacity throws', () => {
  const rows = [0, 1, 2].map((id) => ({ id, type: RIFLE, x: TILE, y: TILE, hp: 100 }));
  const feed = createMatchFeed(fakeView(snapshot(1, rows), null), fakeSight([1, 1, 1]), UNIT_TYPES, 2);
  assert.throws(() => feed.update(0), /more than 2 drawn units/);
  assert.throws(() => createMatchFeed(fakeView(null, null), fakeSight([]), UNIT_TYPES, 0), /capacity must be a positive integer/);
  assert.throws(() => createMatchFeed(fakeView(null, null), fakeSight([]), UNIT_TYPES, 1.5), /capacity must be a positive integer/);
});
