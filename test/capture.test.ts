// Capture points of milestone 1 slice 5 (docs/design/milestone-1.md, section 3.7, and rule 6 of
// section 3.8): capture, pause, reset, enemy points, the first-capture bonus, Pump Station income
// with the USA Contracts bonus, the Radar Mast, the map's points and the computer player's rule.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createAiBrain } from '../src/ai/index.ts';
import type { AiPlayer } from '../src/ai/index.ts';
import { MATCH_ARMOR_TABLE, MATCH_FACTIONS, MATCH_UNIT_TYPES, factionIndex, matchTypeIndex } from '../src/data/match-data.ts';
import { parseMapFile } from '../src/match/map-file.ts';
import { createMatch, type AiOptions } from '../src/match/match.ts';
import {
  FP_ONE,
  NEUTRAL,
  POINT_PUMP,
  POINT_RADAR,
  VISION_SEEN,
  canPlaceStructure,
  createWorld,
  issueCommand,
  pointStatus,
  spawnStructure,
  spawnUnit,
  step,
  visionAt,
  type AnyCommand,
  type CapturePoint,
  type World,
} from '../src/sim/index.ts';

const SIDE = 48;
const HALF_TILE = FP_ONE >> 1;
const T = (id: string) => matchTypeIndex(id);
const PUMP: CapturePoint = { kind: POINT_PUMP, tileX: 20, tileY: 20 };
const RADAR: CapturePoint = { kind: POINT_RADAR, tileX: 30, tileY: 20 };

/** An open 48 x 48 map with a Pump Station at (20, 20) and a Radar Mast at (30, 20); player p on team p. */
function world(factions: string[], credits = 0): World {
  return createWorld({
    seed: 7,
    map: { width: SIDE, height: SIDE, passable: new Uint8Array(SIDE * SIDE).fill(1) },
    unitTypes: MATCH_UNIT_TYPES,
    armorTable: MATCH_ARMOR_TABLE,
    playerTeams: factions.map((_, p) => p),
    startCredits: credits,
    factions: MATCH_FACTIONS.map((faction) => faction.mechanisms),
    playerFactions: factions.map(factionIndex),
    capturePoints: [PUMP, RADAR],
  });
}

function unit(w: World, id: string, owner: number, tileX: number, tileY: number): number {
  return spawnUnit(w, T(id), owner, tileX * FP_ONE + HALF_TILE, tileY * FP_ONE + HALF_TILE);
}

function steps(w: World, count: number): void {
  for (let k = 0; k < count; k++) step(w);
}

let seq = 0;
function capture(w: World, player: number, units: number[], point: number): void {
  issueCommand(w, { tick: w.tick, player, seq: seq++, type: 'capture', units, point });
}

/** Steps until a unit of `player` captures `point` (progress 1); throws after `limit` ticks. */
function untilCapturing(w: World, point: number, player: number, limit = 120): void {
  for (let k = 0; k < limit; k++) {
    step(w);
    if (pointStatus(w, point).captor === player) return;
  }
  throw new Error(`no unit of player ${player} captures point ${point} within ${limit} ticks`);
}

test('a neutral point takes 10 s; the first capture pays 300 once, an enemy point takes 20 s', () => {
  const w = world(['china', 'soviet']);
  const a = unit(w, 'china_rifle_trooper', 0, 22, 20);
  capture(w, 0, [a], 0);
  untilCapturing(w, 0, 0);
  assert.deepEqual(pointStatus(w, 0), { kind: POINT_PUMP, tileX: 20, tileY: 20, owner: NEUTRAL, progress: 1, needed: 300, captor: 0 });
  steps(w, 298);
  assert.equal(w.pointOwner[0], NEUTRAL, 'one tick short');
  const before = w.credits[0];
  step(w);
  assert.equal(w.pointOwner[0], 0);
  assert.equal(w.capturePoint[a], -1, 'the order is done');
  assert.equal(w.credits[0] - before, 300 + (w.tick % 60 === 0 ? 20 : 0), 'first-capture bonus');

  // The enemy takes it back: 20 s, and no bonus, since the point was claimed.
  w.hp[a] = 0; // the defender falls; enemy infantry nearby would pause the capture
  const b = unit(w, 'soviet_motor_rifleman', 1, 18, 20);
  step(w);
  capture(w, 1, [b], 0);
  untilCapturing(w, 0, 1);
  assert.equal(pointStatus(w, 0).needed, 600);
  steps(w, 598);
  assert.equal(w.pointOwner[0], 0);
  const credits = w.credits[1];
  step(w);
  assert.equal(w.pointOwner[0], 1);
  assert.equal(w.credits[1] - credits, w.tick % 60 === 0 ? 20 : 0, 'no second bonus');
});

test('progress pauses while enemy infantry is within 3 tiles, and goes on when it leaves', () => {
  const w = world(['china', 'iraq']);
  const a = unit(w, 'china_rifle_trooper', 0, 20, 20);
  capture(w, 0, [a], 0);
  untilCapturing(w, 0, 0);
  steps(w, 9);
  assert.equal(pointStatus(w, 0).progress, 10);
  // An enemy vehicle does not pause it; enemy infantry does (both unarmed here, so the captor takes no damage).
  unit(w, 'iraq_ore_runner', 1, 21, 22);
  steps(w, 5);
  assert.equal(pointStatus(w, 0).progress, 15, 'a vehicle does not pause it');
  const enemy = unit(w, 'iraq_recovery_crew', 1, 20, 23);
  w.hp[enemy] = 1_000_000; // it outlasts the captor's fire
  steps(w, 30);
  assert.equal(pointStatus(w, 0).progress, 15, 'paused, not reset');
  w.hp[enemy] = 0;
  steps(w, 5);
  assert.equal(pointStatus(w, 0).progress, 20);
});

test('progress resets when the captor moves or takes damage; a vehicle cannot capture', () => {
  const w = world(['china', 'soviet']);
  const a = unit(w, 'china_rifle_trooper', 0, 20, 20);
  const tank = unit(w, 'china_line_tank', 0, 24, 24);
  capture(w, 0, [a, tank], 0);
  untilCapturing(w, 0, 0);
  assert.equal(w.capturePoint[tank], -1, 'a vehicle ignores the order');
  steps(w, 49);
  assert.equal(pointStatus(w, 0).progress, 50);
  w.hp[a] -= 1;
  step(w);
  assert.equal(pointStatus(w, 0).progress, 1, 'damage restarts it');
  steps(w, 20);
  issueCommand(w, { tick: w.tick, player: 0, seq: seq++, type: 'move', units: [a], x: 30 * FP_ONE, y: 30 * FP_ONE });
  step(w);
  assert.deepEqual([pointStatus(w, 0).progress, pointStatus(w, 0).captor, w.capturePoint[a]], [0, NEUTRAL, -1], 'a new order ends it');
});

test('Pump Station income: 20 credits every 2 s, 30 for the USA (Contracts)', () => {
  for (const [faction, income] of [['usa', 30], ['china', 20]] as const) {
    const w = world([faction, 'soviet']);
    w.pointOwner[0] = 0;
    w.pointOwner[1] = 0; // a Radar Mast pays nothing
    steps(w, 1);
    const start = w.credits[0];
    steps(w, 600);
    assert.equal(w.credits[0] - start, 10 * income, faction);
  }
});

test('a Radar Mast reveals 14 tiles around it to its owner only', () => {
  const w = world(['usa', 'china']);
  const tile = (x: number, y: number) => y * SIDE + x;
  step(w);
  assert.notEqual(visionAt(w, 0, tile(43, 20)), VISION_SEEN);
  w.pointOwner[1] = 0;
  step(w);
  assert.equal(visionAt(w, 0, tile(43, 20)), VISION_SEEN, '13 tiles east');
  assert.notEqual(visionAt(w, 0, tile(45, 20)), VISION_SEEN, '15 tiles east');
  assert.notEqual(visionAt(w, 1, tile(43, 20)), VISION_SEEN, 'not the other player');
});

test('no structure may cover a point; points are not entities, so they never count for survival', () => {
  const w = world(['usa', 'china'], 10_000);
  spawnStructure(w, T('usa_headquarters'), 0, 14, 14);
  assert.equal(canPlaceStructure(w, 0, T('usa_training_ground'), 19, 19), false);
  assert.equal(canPlaceStructure(w, 0, T('usa_training_ground'), 21, 19), true);
  const hq = spawnStructure(w, T('china_headquarters'), 1, 40, 40);
  w.pointOwner[0] = 1;
  w.pointOwner[1] = 1;
  w.hp[hq] = 0;
  steps(w, 2);
  assert.equal(w.defeated[1], 1, 'a player with points and no structure is out');
});

// ---- The map and the computer player ----

const MAP = parseMapFile(JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8')));

test('spike-crossing: per player a Pump Station near the base, a Pump Station and a Radar Mast in the middle; seeps mirrored', () => {
  const last = MAP.map.width - 1;
  assert.equal(MAP.points.length, 6);
  const half = MAP.points.length / 2;
  MAP.points.slice(0, half).forEach((point, k) => {
    assert.deepEqual(MAP.points[half + k], { kind: point.kind, tileX: last - point.tileX, tileY: last - point.tileY });
  });
  assert.deepEqual(MAP.points.map((p) => p.kind), [POINT_PUMP, POINT_PUMP, POINT_RADAR, POINT_PUMP, POINT_PUMP, POINT_RADAR]);
  const hq = (p: number) => ({ x: MAP.players[p].tileX + 2, y: MAP.players[p].tileY + 2 });
  const distance = (p: number, point: CapturePoint) => Math.hypot(point.tileX + 0.5 - hq(p).x, point.tileY + 0.5 - hq(p).y);
  assert.ok(distance(0, MAP.points[0]) < 25 && distance(1, MAP.points[3]) < 25, 'the base pumps are within the computer player reach');
  assert.ok(MAP.points.filter((point) => distance(0, point) < 25).length === 1, 'one point near each base');
  assert.equal(MAP.seeps.length, 6);
  MAP.seeps.slice(0, 3).forEach((seep, k) => assert.deepEqual(MAP.seeps[3 + k], { tileX: last - seep.tileX, tileY: last - seep.tileY }));
});

/** A match of computer players; every capture command goes to `log` with its tick. */
function loggedMatch(seed: number, factions: string[], log: { tick: number; command: AnyCommand }[]) {
  const createAi = (options: AiOptions): AiPlayer => {
    const brain = createAiBrain(options);
    return {
      player: brain.player,
      think: (w) =>
        brain.think(w, (world, command) => {
          if (command.type === 'capture') log.push({ tick: world.tick, command });
          issueCommand(world, command);
        }),
    };
  };
  return createMatch({ seed, map: MAP, maxTicks: 54_000, factions }, createAi);
}

test('rule 6: early, one infantry unit to the neutral point near its headquarters; it takes it', () => {
  const log: { tick: number; command: AnyCommand }[] = [];
  const match = loggedMatch(1, ['usa', 'china'], log);
  const near = [0, 3]; // the base pumps of players 0 and 1
  while (match.world.tick < 3600 && !(match.world.pointOwner[0] === 0 && match.world.pointOwner[3] === 1)) match.step();
  assert.deepEqual([match.world.pointOwner[0], match.world.pointOwner[3]], [0, 1], 'both base pumps are taken within 2 minutes');
  for (const { command } of log) {
    assert.ok(command.type === 'capture');
    assert.equal(command.units.length, 1, 'one unit per point');
    assert.equal(command.point, near[command.player], 'only its near point');
    const type = MATCH_UNIT_TYPES[match.world.typeIndex[command.units[0]]];
    assert.ok(type.vehicle !== true && type.structure === undefined, `${type.id} is infantry`);
  }
});

test('rule 6: later, it retakes a point it owned and lost, even far from its base', () => {
  const log: { tick: number; command: AnyCommand }[] = [];
  const match = loggedMatch(1, ['usa', 'china'], log);
  const w = match.world;
  while (w.pointOwner[0] !== 0) match.step();
  w.pointOwner[1] = 0; // a middle pump, 48 tiles away, as if player 0 had taken it
  for (let k = 0; k < 30; k++) match.step();
  w.pointOwner[0] = 1;
  w.pointOwner[1] = 1;
  const from = log.length;
  for (let k = 0; k < 30; k++) match.step();
  const retakes = log.slice(from).filter(({ command }) => command.player === 0).map(({ command }) => (command.type === 'capture' ? command.point : -1));
  assert.deepEqual(retakes.toSorted(), [0, 1]);
});

test('the Unity copy of spike-crossing (StreamingAssets) equals maps/: the game plays the same points', () => {
  for (const file of ['map.json', 'entities.json']) {
    const source = readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', file));
    const copy = readFileSync(join(import.meta.dirname, '..', 'unity', 'Assets', 'StreamingAssets', 'Maps', 'spike-crossing', file));
    assert.ok(source.equals(copy), `${file} differs; copy maps/spike-crossing/${file} to unity/Assets/StreamingAssets/Maps/spike-crossing/`);
  }
});
