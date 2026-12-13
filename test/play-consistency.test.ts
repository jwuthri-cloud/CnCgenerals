// Consistency of the HUD model with the simulation (play-spec section 14): on states of real matches,
// buildButtons and trainButtons enable a button exactly when buildRefusal (without the placement check)
// or trainRefusal returns null, and a disabled button names the refusal the simulation gives.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { createAiPlayer } from '../src/ai/index.ts';
import { MATCH_START, MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import { parseMapFile, readMapSources } from '../src/match/map-file.ts';
import type { AiFactory } from '../src/match/match.ts';
import { buildButtons, trainButtons } from '../src/play/hud-model.ts';
import type { Snapshot } from '../src/play/protocol.ts';
import { createSession, type Session } from '../src/play/session.ts';
import { takeSnapshot } from '../src/play/snapshot.ts';
import { buildRefusal, canPlaceStructure, trainRefusal, type World } from '../src/sim/index.ts';

const mapJson: unknown = JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8'));
const MAP = parseMapFile(mapJson);
const MAP_SOURCES = readMapSources(mapJson);
const MAX_TICKS = 54_000;
const SAMPLE_EVERY_TICKS = 97;
const HUMAN = 0;
const BARRACKS = matchTypeIndex('usa_training_ground');
const RIFLEMAN = matchTypeIndex('usa_rifleman');
const CAP = MATCH_START.maxUnitsPerPlayer;

/** How often each verdict was compared, so that the test shows which refusals the states reached. */
type Coverage = Map<string, number>;

function count(coverage: Coverage, key: string): void {
  coverage.set(key, (coverage.get(key) ?? 0) + 1);
}

/** The button's verdict in the simulation's words: null when enabled, else its reason. */
function expectedBuildVerdict(world: World, player: number, typeIndex: number): string | null {
  // Any tile: the placement check is the last one, and the build buttons do not repeat it.
  const refusal = buildRefusal(world, player, typeIndex, 0, 0);
  return refusal === 'placement' ? null : refusal;
}

/** Compares every button of every live player with the simulation; defeated players are left out (play-spec 10). */
function checkState(session: Session, snapshot: Snapshot, coverage: Coverage): void {
  const { world } = session;
  for (let player = 0; player < snapshot.credits.length; player++) {
    if (snapshot.defeated[player] === 1) continue;
    for (const button of buildButtons(snapshot, player, MATCH_UNIT_TYPES)) {
      const expected = expectedBuildVerdict(world, player, button.typeIndex);
      assert.equal(button.reason, expected, `tick ${snapshot.tick}, player ${player}, build ${button.id}`);
      assert.equal(button.enabled, expected === null);
      count(coverage, `build:${expected ?? 'enabled'}`);
    }
    for (let row = 0; row < snapshot.count; row++) {
      const structure = MATCH_UNIT_TYPES[snapshot.typeIndex[row]].structure;
      if (structure === undefined || snapshot.owner[row] !== player || snapshot.constructionLeft[row] !== 0) continue;
      const buttons = trainButtons(snapshot, player, MATCH_UNIT_TYPES, CAP, row);
      // A tech building shows one research button per upgrade (code types + u), any other structure what it produces.
      const codes = structure.researches?.map((u) => MATCH_UNIT_TYPES.length + u) ?? [];
      assert.deepEqual(buttons.map((button) => button.typeIndex), codes.length > 0 ? codes : structure.produces);
      for (const button of buttons) {
        const expected = trainRefusal(world, player, snapshot.id[row], button.typeIndex);
        assert.equal(button.reason, expected, `tick ${snapshot.tick}, player ${player}, structure ${snapshot.id[row]}, train ${button.id}`);
        assert.equal(button.enabled, expected === null);
        count(coverage, `train:${expected ?? 'enabled'}`);
      }
    }
  }
}

/** Steps the session to its end, checking the state after every SAMPLE_EVERY_TICKS ticks and after `act`. */
function playAndCheck(session: Session, coverage: Coverage, act: (session: Session) => void = () => {}): void {
  while (!session.over) {
    act(session);
    session.step();
    if (session.world.tick % SAMPLE_EVERY_TICKS === 0 || session.over) checkState(session, takeSnapshot(session), coverage);
  }
}

function liveOf(world: World, player: number, typeIndex: number): number[] {
  const list: number[] = [];
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] === 1 && world.owner[i] === player && world.typeIndex[i] === typeIndex) list.push(i);
  }
  return list;
}

function firstBarracksSite(world: World): { tileX: number; tileY: number } {
  const { width, height } = world.config.map;
  for (let tileY = 0; tileY < height; tileY++) {
    for (let tileX = 0; tileX < width; tileX++) {
      if (canPlaceStructure(world, HUMAN, BARRACKS, tileX, tileY)) return { tileX, tileY };
    }
  }
  throw new Error('no tile for a barracks');
}

test('the buttons agree with the simulation in three computer-player matches', () => {
  const coverage: Coverage = new Map();
  for (const seed of [1, 2, 3]) {
    const session = createSession({ seed, map: MAP, mapSources: MAP_SOURCES, humanPlayer: null, maxTicks: MAX_TICKS }, createAiPlayer);
    checkState(session, takeSnapshot(session), coverage);
    playAndCheck(session, coverage);
  }
  for (const key of ['build:enabled', 'build:credits', 'build:requires', 'train:enabled', 'train:credits']) {
    assert.ok((coverage.get(key) ?? 0) > 0, `the matches never reached ${key}: ${JSON.stringify([...coverage])}`);
  }
});

test('the buttons agree with the simulation while a human fills a barracks queue against the computer', () => {
  const coverage: Coverage = new Map();
  const session = createSession({ seed: 5, map: MAP, mapSources: MAP_SOURCES, humanPlayer: HUMAN, maxTicks: 6_000 }, createAiPlayer);
  playAndCheck(session, coverage, trainRiflemen(1));
  for (const key of ['train:enabled', 'train:queue-full', 'build:requires']) {
    assert.ok((coverage.get(key) ?? 0) > 0, `the scripted match never reached ${key}: ${JSON.stringify([...coverage])}`);
  }
});

test('the buttons agree with the simulation when a human reaches the unit cap', () => {
  const coverage: Coverage = new Map();
  const passive: AiFactory = ({ player }) => ({ player, think() {} });
  const session = createSession({ seed: 9, map: MAP, mapSources: MAP_SOURCES, humanPlayer: HUMAN, maxTicks: 15_000 }, passive);
  playAndCheck(session, coverage, trainRiflemen(4));
  assert.ok((coverage.get('train:unit-cap') ?? 0) > 0, `the scripted match never reached the unit cap: ${JSON.stringify([...coverage])}`);
});

/**
 * A human script: builds barracks until it has `barracks` of them (an attempt every 300 ticks), and every 30 ticks
 * queues one more rifleman at each, so that queues fill, credits run low and the unit count grows.
 */
function trainRiflemen(barracks: number): (session: Session) => void {
  return ({ world, serial, submit }) => {
    if (world.tick % 300 === 0 && liveOf(world, HUMAN, BARRACKS).length < barracks) {
      submit({ type: 'build', typeIndex: BARRACKS, ...firstBarracksSite(world) });
    }
    if (world.tick % 30 !== 0) return;
    for (const structure of liveOf(world, HUMAN, BARRACKS)) {
      submit({ type: 'train', structure: { id: structure, serial: serial[structure] }, typeIndex: RIFLEMAN });
    }
  };
}
