// Snapshots (play-spec section 7): every field against the world, rows in ascending entity
// index, target rows, queues, new arrays of exactly `count` entries, and the transfer buffers.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { createAiPlayer } from '../src/ai/index.ts';
import { MATCH_UNIT_TYPES } from '../src/data/match-data.ts';
import { parseMapFile, readMapSources } from '../src/match/map-file.ts';
import type { Snapshot } from '../src/play/protocol.ts';
import { createSession, type Session } from '../src/play/session.ts';
import { snapshotBuffers, takeSnapshot } from '../src/play/snapshot.ts';
import {
  QUEUE_LIMIT,
  entityTarget,
  productionQueueEntry,
  productionQueueLength,
  productionTicksLeft,
  rememberedStructures,
  unitCost,
  visionAt,
} from '../src/sim/index.ts';

const mapJson: unknown = JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8'));
const MAP = parseMapFile(mapJson);
const MAP_SOURCES = readMapSources(mapJson);

const PER_ENTITY_FIELDS = [
  'id',
  'serial',
  'typeIndex',
  'owner',
  'state',
  'x',
  'y',
  'facing',
  'hp',
  'targetRow',
  'constructionLeft',
  'cargo',
  'queueLength',
  'queueTicksLeft',
] as const;

function watchSession(seed: number): Session {
  return createSession({ seed, map: MAP, mapSources: MAP_SOURCES, humanPlayer: null, maxTicks: 54_000 }, createAiPlayer);
}

/** Steps until `until` holds, at most `limit` ticks. */
function stepUntil(session: Session, until: () => boolean, limit: number): void {
  for (let k = 0; k < limit && !until(); k++) session.step();
  if (!until()) throw new Error(`condition not reached within ${limit} ticks`);
}

/** Compares every field of the snapshot with the world and the inspect functions. */
function assertMatchesWorld(snapshot: Snapshot, session: Session): void {
  const { world } = session;
  assert.equal(snapshot.tick, world.tick);
  assert.equal(snapshot.over, session.over);
  const live: number[] = [];
  for (let i = 0; i < world.highWater; i++) if (world.alive[i] === 1) live.push(i);
  assert.equal(snapshot.count, live.length);
  assert.deepEqual(Array.from(snapshot.id), live, 'rows in ascending entity index');
  for (const field of PER_ENTITY_FIELDS) assert.equal(snapshot[field].length, snapshot.count, `${field} has count entries`);
  assert.equal(snapshot.queueTypes.length, snapshot.count * QUEUE_LIMIT);
  live.forEach((i, row) => {
    const at = `row ${row} (entity ${i})`;
    assert.equal(snapshot.serial[row], session.serial[i], `${at} serial`);
    assert.equal(snapshot.typeIndex[row], world.typeIndex[i], `${at} typeIndex`);
    assert.equal(snapshot.owner[row], world.owner[i], `${at} owner`);
    assert.equal(snapshot.state[row], world.state[i], `${at} state`);
    assert.equal(snapshot.x[row], world.x[i], `${at} x`);
    assert.equal(snapshot.y[row], world.y[i], `${at} y`);
    assert.equal(snapshot.facing[row], world.facing[i], `${at} facing`);
    assert.equal(snapshot.hp[row], world.hp[i], `${at} hp`);
    assert.equal(snapshot.constructionLeft[row], world.constructionLeft[i], `${at} constructionLeft`);
    assert.equal(snapshot.cargo[row], world.cargo[i], `${at} cargo`);
    const target = entityTarget(world, i);
    assert.equal(snapshot.targetRow[row], target === -1 ? -1 : live.indexOf(target), `${at} targetRow`);
    const length = productionQueueLength(world, i);
    assert.equal(snapshot.queueLength[row], length, `${at} queueLength`);
    for (let slot = 0; slot < QUEUE_LIMIT; slot++) {
      const expected = slot < length ? productionQueueEntry(world, i, slot) : 0;
      assert.equal(snapshot.queueTypes[row * QUEUE_LIMIT + slot], expected, `${at} queue slot ${slot}`);
    }
    assert.equal(snapshot.queueTicksLeft[row], productionTicksLeft(world, i), `${at} queueTicksLeft`);
  });
  assert.deepEqual(Array.from(snapshot.credits), Array.from(world.credits));
  assert.deepEqual(Array.from(snapshot.rejected), Array.from(world.rejected));
  assert.deepEqual(Array.from(snapshot.defeated), Array.from(world.defeated));
  assert.deepEqual(Array.from(snapshot.resourceAmount), Array.from(world.resourceAmount));
  const area = world.config.map.width * world.config.map.height;
  assert.equal(snapshot.vision.length, world.credits.length * area);
  for (let player = 0; player < world.credits.length; player++) {
    for (let tile = 0; tile < area; tile += 97) assert.equal(snapshot.vision[player * area + tile], visionAt(world, player, tile), `vision of player ${player}, tile ${tile}`);
  }
  const memory: number[] = [];
  for (let player = 0; player < world.credits.length; player++) {
    for (const m of rememberedStructures(world, player)) memory.push(player, m.entity, m.serial, m.typeIndex, m.owner, m.x, m.y, m.hp, m.constructionLeft);
  }
  assert.deepEqual(Array.from(snapshot.memory), memory);
}

test('the snapshot of tick 0 holds the setup', () => {
  const session = watchSession(1);
  const snapshot = takeSnapshot(session);
  assertMatchesWorld(snapshot, session);
  assert.equal(snapshot.count, 6, 'two headquarters and four harvesters');
  assert.equal(snapshot.over, false);
});

test('every field matches the world during a match, with targets and queues', () => {
  const session = watchSession(1);
  const { world } = session;
  let sawTarget = false;
  let sawQueue = false;
  let sawConstruction = false;
  let sawCargo = false;
  for (let checks = 0; checks < 200 && !session.over; checks++) {
    for (let k = 0; k < 50 && !session.over; k++) session.step();
    const snapshot = takeSnapshot(session);
    assertMatchesWorld(snapshot, session);
    sawTarget ||= snapshot.targetRow.some((row) => row !== -1);
    sawQueue ||= snapshot.queueLength.some((length) => length > 1);
    sawConstruction ||= snapshot.constructionLeft.some((left) => left > 0);
    sawCargo ||= snapshot.cargo.some((cargo) => cargo > 0);
  }
  assert.ok(sawTarget && sawQueue && sawConstruction && sawCargo, 'the match showed targets, queues, construction and cargo');
  assert.ok(world.tick > 0);
});

test('a target row names the row of the target entity', () => {
  const session = watchSession(2);
  stepUntil(session, () => takeSnapshot(session).targetRow.some((row) => row !== -1), 54_000);
  const snapshot = takeSnapshot(session);
  for (let row = 0; row < snapshot.count; row++) {
    const targetRow = snapshot.targetRow[row];
    if (targetRow === -1) continue;
    assert.equal(snapshot.id[targetRow], entityTarget(session.world, snapshot.id[row]));
    assert.notEqual(snapshot.owner[targetRow], snapshot.owner[row], 'a target is an enemy');
  }
});

test('rows of entities that are not structures have an empty queue', () => {
  const session = watchSession(3);
  for (let k = 0; k < 600; k++) session.step();
  const snapshot = takeSnapshot(session);
  for (let row = 0; row < snapshot.count; row++) {
    if (MATCH_UNIT_TYPES[snapshot.typeIndex[row]].structure !== undefined) continue;
    assert.equal(snapshot.queueLength[row], 0);
    assert.equal(snapshot.queueTicksLeft[row], 0);
    for (let slot = 0; slot < QUEUE_LIMIT; slot++) assert.equal(snapshot.queueTypes[row * QUEUE_LIMIT + slot], 0);
  }
});

test('the last snapshot of a finished match says over', () => {
  const session = watchSession(1);
  while (!session.over) session.step();
  const snapshot = takeSnapshot(session);
  assert.equal(snapshot.over, true);
  assertMatchesWorld(snapshot, session);
});

test('each call makes new arrays, and snapshotBuffers lists each buffer once', () => {
  const session = watchSession(1);
  for (let k = 0; k < 30; k++) session.step();
  const first = takeSnapshot(session);
  const second = takeSnapshot(session);
  const buffers = snapshotBuffers(first);
  assert.equal(buffers.length, 36, 'the arrays, unitCosts, upgrades, maxHp, air, freePads, level, path, power, points, superweapons, strikes, ranks, powers, boosts and zones');
  const types = session.world.config.unitTypes.length;
  assert.deepEqual(Array.from(first.unitCosts!), Array.from({ length: 2 * types }, (_, k) => unitCost(session.world, Math.trunc(k / types), k % types)));
  assert.equal(new Set(buffers).size, buffers.length, 'no buffer twice');
  for (const buffer of snapshotBuffers(second)) assert.ok(!buffers.includes(buffer), 'the second snapshot has its own buffers');
  // Changing one snapshot leaves the world and the other snapshot as they are.
  first.x[0] += 1;
  first.credits[0] += 1;
  assert.equal(second.x[0], session.world.x[0]);
  assert.equal(second.credits[0], session.world.credits[0]);
  // The buffers can be moved by structuredClone, as postMessage moves them.
  const moved = structuredClone(second, { transfer: snapshotBuffers(second) });
  assert.equal(second.x.length, 0, 'the transferred arrays are detached');
  assertMatchesWorld(moved, session);
});
