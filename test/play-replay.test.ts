// Replays (play-spec section 6): a match with scripted human intents runs again from its replay
// with equal hashes; a changed command, hash, seed or map gives a mismatch or a throw; one test
// per malformed field.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, test } from 'node:test';
import { createAiPlayer } from '../src/ai/index.ts';
import { MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import { parseMapFile, readMapSources, type MatchMap } from '../src/match/map-file.ts';
import { PLAY_MAX_TICKS, type EntityRef, type ReplayFile } from '../src/play/protocol.ts';
import { runReplay } from '../src/play/replay.ts';
import { createSession, type Session } from '../src/play/session.ts';
import { FP_ONE, canPlaceStructure, type World } from '../src/sim/index.ts';

const HEADQUARTERS = matchTypeIndex('usa_headquarters');
const BARRACKS = matchTypeIndex('usa_training_ground');
const HARVESTER = matchTypeIndex('usa_cargo_hauler');
const RIFLEMAN = matchTypeIndex('usa_rifleman');
const HUMAN = 0;
const SCRIPTED_TICKS = 3000;

const mapJson: unknown = JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8'));
const MAP: MatchMap = parseMapFile(mapJson);
const MAP_SOURCES = readMapSources(mapJson);

function entitiesOf(world: World, player: number, typeIndex: number): number[] {
  const list: number[] = [];
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] === 1 && world.owner[i] === player && world.typeIndex[i] === typeIndex) list.push(i);
  }
  return list;
}

function refs(session: Session, indices: readonly number[]): EntityRef[] {
  return indices.map((id) => ({ id, serial: session.serial[id] }));
}

/** The first tile in row order around the headquarters where a barracks may stand now. */
function barracksSite(world: World, headquarters: number): { tileX: number; tileY: number } {
  const centreX = world.x[headquarters] >> 10;
  const centreY = world.y[headquarters] >> 10;
  for (let tileY = centreY - 8; tileY <= centreY + 8; tileY++) {
    for (let tileX = centreX + 4; tileX <= centreX + 10; tileX++) {
      if (canPlaceStructure(world, HUMAN, BARRACKS, tileX, tileY)) return { tileX, tileY };
    }
  }
  throw new Error('scripted human: no tile for a barracks');
}

/**
 * A human player as a script of intents: a barracks and a harvester at once, three riflemen
 * when the barracks is complete, then a move, an attack-move and a stop of one rifleman, and a
 * move of a harvester.
 */
function scriptedHuman(session: Session): () => void {
  const { world } = session;
  let ordersGiven = 0;
  let riflemenTrained = false;
  let firstOrderTick = -1;
  return () => {
    const [headquarters] = entitiesOf(world, HUMAN, HEADQUARTERS);
    if (world.tick === 0) {
      const site = barracksSite(world, headquarters);
      session.submit({ type: 'build', typeIndex: BARRACKS, ...site });
      session.submit({ type: 'train', structure: refs(session, [headquarters])[0], typeIndex: HARVESTER });
      return;
    }
    const [barracks] = entitiesOf(world, HUMAN, BARRACKS);
    if (!riflemenTrained && barracks !== undefined && world.constructionLeft[barracks] === 0) {
      for (let k = 0; k < 3; k++) session.submit({ type: 'train', structure: refs(session, [barracks])[0], typeIndex: RIFLEMAN });
      riflemenTrained = true;
    }
    const riflemen = entitiesOf(world, HUMAN, RIFLEMAN);
    if (ordersGiven === 0 && riflemen.length === 3) {
      session.submit({ type: 'move', units: refs(session, riflemen), x: 30 * FP_ONE, y: 34 * FP_ONE });
      session.submit({ type: 'move', units: refs(session, entitiesOf(world, HUMAN, HARVESTER).slice(0, 1)), x: 22 * FP_ONE, y: 26 * FP_ONE });
      firstOrderTick = world.tick;
      ordersGiven = 1;
    } else if (ordersGiven === 1 && world.tick === firstOrderTick + 300) {
      session.submit({ type: 'attackMove', units: refs(session, riflemen), x: 64 * FP_ONE, y: 64 * FP_ONE });
      ordersGiven = 2;
    } else if (ordersGiven === 2 && world.tick === firstOrderTick + 420) {
      session.submit({ type: 'stop', units: refs(session, riflemen.slice(0, 1)) });
      ordersGiven = 3;
    }
  };
}

/** The replay of a scripted match of SCRIPTED_TICKS ticks, through JSON as a file would be. */
function scriptedReplay(): ReplayFile {
  const session = createSession({ seed: 11, map: MAP, mapSources: MAP_SOURCES, humanPlayer: HUMAN, maxTicks: PLAY_MAX_TICKS }, createAiPlayer);
  const human = scriptedHuman(session);
  while (session.world.tick < SCRIPTED_TICKS) {
    human();
    session.step();
  }
  return JSON.parse(JSON.stringify(session.replay())) as ReplayFile;
}

const SCRIPTED = scriptedReplay();

/** A deep copy of the scripted replay with one change, as plain JSON data. */
function damaged(change: (replay: Record<string, any>) => void): unknown {
  const copy = JSON.parse(JSON.stringify(SCRIPTED)) as Record<string, any>;
  change(copy);
  return copy;
}

function check(replay: unknown) {
  return runReplay(replay, MAP, MAP_SOURCES, createAiPlayer);
}

describe('a scripted match', () => {
  test('gives every kind of command', () => {
    const counts = new Map<string, number>();
    for (const command of SCRIPTED.commands) counts.set(command.type, (counts.get(command.type) ?? 0) + 1);
    assert.deepEqual(Object.fromEntries(counts), { build: 1, train: 4, move: 2, attackMove: 1, stop: 1 });
    assert.equal(SCRIPTED.endTick, SCRIPTED_TICKS);
    assert.equal(SCRIPTED.hashes.length, SCRIPTED_TICKS / 300);
    assert.equal(SCRIPTED.result, null);
  });

  test('runs again from its replay with equal hashes', () => {
    const result = check(SCRIPTED);
    assert.deepEqual(result, { ok: true, mismatch: null, finalHash: SCRIPTED.finalHash, result: null });
  });

  test('the barracks, the riflemen and the moved units are in the world of the replay', () => {
    const session = createSession({ seed: 11, map: MAP, mapSources: MAP_SOURCES, humanPlayer: HUMAN, maxTicks: PLAY_MAX_TICKS }, createAiPlayer);
    const human = scriptedHuman(session);
    while (session.world.tick < SCRIPTED_TICKS) {
      human();
      session.step();
    }
    assert.equal(entitiesOf(session.world, HUMAN, BARRACKS).length, 1);
    assert.equal(entitiesOf(session.world, HUMAN, HARVESTER).length, 3);
    assert.ok(entitiesOf(session.world, HUMAN, RIFLEMAN).length > 0, 'riflemen were trained');
    assert.equal(session.world.rejected[HUMAN], 0, 'no command of the script was rejected');
  });

  test('a finished watch match runs again with the same result', () => {
    const session = createSession({ seed: 2, map: MAP, mapSources: MAP_SOURCES, humanPlayer: null, maxTicks: PLAY_MAX_TICKS }, createAiPlayer);
    while (!session.over) session.step();
    const replay = JSON.parse(JSON.stringify(session.replay())) as ReplayFile;
    assert.equal(replay.result?.reason, 'elimination');
    assert.deepEqual(check(replay), { ok: true, mismatch: null, finalHash: replay.finalHash, result: session.result() });
    // A watch replay that claims more ticks than the match lasted ends early: a mismatch.
    const longer = { ...replay, endTick: replay.endTick + 300, hashes: [...replay.hashes, 0] };
    const early = check(longer);
    assert.equal(early.ok, false);
    assert.deepEqual(early.mismatch, { tick: replay.endTick, expected: replay.finalHash, actual: replay.finalHash });
  });
});

describe('the unit orders', () => {
  test('attack, hold, guard, patrol, attack ground and every waypoint kind run again from the replay', () => {
    const session = createSession({ seed: 11, map: MAP, mapSources: MAP_SOURCES, humanPlayer: HUMAN, maxTicks: PLAY_MAX_TICKS }, createAiPlayer);
    const human = scriptedHuman(session);
    const { world } = session;
    let given = false;
    while (world.tick < SCRIPTED_TICKS) {
      human();
      const riflemen = entitiesOf(world, HUMAN, RIFLEMAN);
      if (!given && riflemen.length === 3 && world.tick > 1500) {
        const [a, b, c] = refs(session, riflemen);
        const enemy = refs(session, entitiesOf(world, 1, HEADQUARTERS))[0];
        const point = (k: number): number => k * FP_ONE + 300;
        const submitted = [
          session.submit({ type: 'attack', units: [a], target: enemy }),
          session.submit({ type: 'waypoint', units: [a], order: 1, x: point(20), y: point(20), target: null, point: -1 }),
          session.submit({ type: 'waypoint', units: [a], order: 2, x: point(24), y: point(20), target: null, point: -1 }),
          session.submit({ type: 'waypoint', units: [a], order: 3, x: 0, y: 0, target: enemy, point: -1 }),
          session.submit({ type: 'waypoint', units: [a], order: 4, x: 0, y: 0, target: null, point: 0 }),
          session.submit({ type: 'hold', units: [b] }),
          session.submit({ type: 'guard', units: [c], x: point(26), y: point(30) }),
          session.submit({ type: 'patrol', units: [b], x: point(30), y: point(30) }),
          session.submit({ type: 'attackGround', units: [c], x: point(28), y: point(31) }),
        ];
        assert.deepEqual(submitted, Array(submitted.length).fill(true));
        given = true;
      }
      session.step();
    }
    assert.ok(given, 'the orders were given');
    const replay = JSON.parse(JSON.stringify(session.replay())) as ReplayFile;
    const types = new Set(replay.commands.map((command) => command.type));
    for (const type of ['attack', 'waypoint', 'hold', 'guard', 'patrol', 'attackGround']) assert.ok(types.has(type as never), type);
    assert.deepEqual(check(replay), { ok: true, mismatch: null, finalHash: replay.finalHash, result: null });
    const changed = JSON.parse(JSON.stringify(replay)) as Record<string, any>;
    changed.commands.find((command: { type: string }) => command.type === 'patrol').x += 3 * FP_ONE;
    assert.equal(check(changed).ok, false, 'a changed patrol point gives a mismatch');
  });
});

describe('a changed replay gives a mismatch or a throw', () => {
  test('a changed move target', () => {
    const replay = damaged((copy) => {
      const move = copy.commands.find((command: { type: string }) => command.type === 'move');
      move.x += 6 * FP_ONE;
    });
    const result = check(replay);
    assert.equal(result.ok, false);
    assert.notEqual(result.mismatch, null);
  });

  test('a changed interval hash', () => {
    const replay = damaged((copy) => {
      copy.hashes[3] = (copy.hashes[3] + 1) >>> 0;
    });
    assert.deepEqual(check(replay).mismatch, { tick: 1200, expected: (SCRIPTED.hashes[3] + 1) >>> 0, actual: SCRIPTED.hashes[3] });
  });

  test('a changed final hash', () => {
    const replay = damaged((copy) => {
      copy.finalHash = (copy.finalHash + 1) >>> 0;
    });
    assert.deepEqual(check(replay).mismatch, { tick: SCRIPTED_TICKS, expected: (SCRIPTED.finalHash + 1) >>> 0, actual: SCRIPTED.finalHash });
  });

  test('a changed seed', () => {
    const result = check(damaged((copy) => (copy.seed = 12)));
    assert.equal(result.ok, false);
    assert.equal(result.mismatch?.tick, 300);
  });

  test('a changed end tick', () => {
    const result = check(damaged((copy) => (copy.endTick = SCRIPTED_TICKS + 1)));
    assert.equal(result.ok, false);
    assert.equal(result.mismatch?.tick, SCRIPTED_TICKS + 1);
  });

  test('a result for a match that is not over', () => {
    const result = check(
      damaged((copy) => {
        copy.result = { seed: 11, ticks: SCRIPTED_TICKS, winner: 0, reason: 'elimination', finalHash: copy.finalHash, players: [
          { credits: 0, units: 0, structures: 1, defeated: false },
          { credits: 0, units: 0, structures: 0, defeated: true },
        ] };
      }),
    );
    assert.deepEqual(result, { ok: false, mismatch: null, finalHash: SCRIPTED.finalHash, result: null });
  });

  test('another map name', () => {
    assert.throws(() => check(damaged((copy) => (copy.mapName = 'other-map'))), /replay.mapName: the replay is of map "other-map"/);
  });

  test('other map sources', () => {
    const replay = damaged((copy) => (copy.mapSources['height.png'] = '0'.repeat(64)));
    assert.throws(() => check(replay), /replay.mapSources\["height.png"\]: the replay was made on another version of the map/);
    const otherMap = { ...MAP_SOURCES, 'blend.png': '1'.repeat(64) };
    assert.throws(() => runReplay(SCRIPTED, MAP, otherMap, createAiPlayer), /replay.mapSources\["blend.png"\]/);
  });

  test('another human player', () => {
    assert.throws(() => check(damaged((copy) => (copy.humanPlayer = 1))), /replay.commands\[0\].player: expected the human player 1/);
    assert.throws(() => check(damaged((copy) => (copy.humanPlayer = null))), /replay.commands\[0\].player: expected the human player null/);
  });

  test('a removed command', () => {
    assert.throws(() => check(damaged((copy) => copy.commands.splice(1, 1))), /replay.commands\[1\].seq: expected 1/);
  });
});

describe('a malformed replay throws with the path of the bad value', () => {
  const firstOf = (type: string) => (copy: Record<string, any>) => copy.commands.find((command: { type: string }) => command.type === type);
  const cases: [string, (copy: Record<string, any>) => void, RegExp][] = [
    ['a missing key', (copy) => delete copy.finalHash, /at replay: missing key "finalHash"/],
    ['an unknown key', (copy) => (copy.extra = 1), /at replay: unknown key "extra"/],
    ['format', (copy) => (copy.format = 2), /at replay.format: expected 1, got 2/],
    ['seed below 0', (copy) => (copy.seed = -1), /at replay.seed/],
    ['seed not an integer', (copy) => (copy.seed = 1.5), /at replay.seed: expected an integer/],
    ['mapName not a string', (copy) => (copy.mapName = 5), /at replay.mapName: expected a string/],
    ['mapSources not an object', (copy) => (copy.mapSources = 'x'), /at replay.mapSources: expected an object/],
    ['mapSources with an extra file', (copy) => (copy.mapSources['extra.png'] = 'x'), /at replay.mapSources: unknown key "extra.png"/],
    ['humanPlayer out of range', (copy) => (copy.humanPlayer = 2), /at replay.humanPlayer/],
    ['humanPlayer as text', (copy) => (copy.humanPlayer = '0'), /at replay.humanPlayer: expected an integer/],
    ['endTick below 0', (copy) => (copy.endTick = -300), /at replay.endTick/],
    ['endTick above the tick limit', (copy) => (copy.endTick = PLAY_MAX_TICKS + 300), /at replay.endTick/],
    ['hashes not an array', (copy) => (copy.hashes = {}), /at replay.hashes: expected an array/],
    ['one hash too few', (copy) => copy.hashes.pop(), /at replay.hashes: expected 10 hashes/],
    ['a hash that is not an integer', (copy) => (copy.hashes[2] = 'abc'), /at replay.hashes\[2\]: expected an integer/],
    ['a hash above 32 bits', (copy) => (copy.hashes[2] = 2 ** 32), /at replay.hashes\[2\]/],
    ['finalHash as text', (copy) => (copy.finalHash = '1'), /at replay.finalHash/],
    ['result not an object', (copy) => (copy.result = 3), /at replay.result: expected an object/],
    ['commands not an array', (copy) => (copy.commands = null), /at replay.commands: expected an array/],
    ['a command that is not an object', (copy) => (copy.commands[0] = 7), /at replay.commands\[0\]: expected an object/],
    ['an unknown command type', (copy) => (copy.commands[0].type = 'teleport'), /at replay.commands\[0\].type/],
    ['a command with an extra key', (copy) => (copy.commands[0].units = []), /at replay.commands\[0\]: unknown key "units"/],
    ['a command with a missing key', (copy) => delete copy.commands[0].tileY, /at replay.commands\[0\]: missing key "tileY"/],
    ['a wrong seq', (copy) => (copy.commands[0].seq = 1), /at replay.commands\[0\].seq: expected 0/],
    ['a decreasing tick', (copy) => (copy.commands[copy.commands.length - 1].tick = 1), /at replay.commands\[\d+\].tick/],
    ['a tick at endTick', (copy) => (copy.commands[copy.commands.length - 1].tick = SCRIPTED_TICKS), /at replay.commands\[\d+\].tick/],
    ['a tick that is not an integer', (copy) => (copy.commands[0].tick = 0.5), /at replay.commands\[0\].tick: expected an integer/],
    ['a build tile outside the map', (copy) => (firstOf('build')(copy).tileX = 128), /at replay.commands\[0\].tileX/],
    ['a build type index out of range', (copy) => (firstOf('build')(copy).typeIndex = MATCH_UNIT_TYPES.length), /at replay.commands\[0\].typeIndex/],
    ['a train structure outside the world', (copy) => (firstOf('train')(copy).structure = 8192), /at replay.commands\[1\].structure/],
    ['a move without units', (copy) => (firstOf('move')(copy).units = []), /at replay.commands\[\d+\].units: expected at least one unit/],
    ['a move with a unit twice', (copy) => {
      const move = firstOf('move')(copy);
      move.units = [move.units[0], move.units[0]];
    }, /at replay.commands\[\d+\].units\[1\]: entity \d+ is listed twice/],
    ['a unit outside the world', (copy) => (firstOf('attackMove')(copy).units[0] = 8192), /at replay.commands\[\d+\].units\[0\]/],
    ['a move target outside the map', (copy) => (firstOf('move')(copy).y = 128 * FP_ONE), /at replay.commands\[\d+\].y/],
    ['a stop with a target point', (copy) => (firstOf('stop')(copy).x = 5), /at replay.commands\[\d+\].x/],
  ];
  for (const [name, change, message] of cases) {
    test(name, () => {
      assert.throws(() => check(damaged(change)), message);
    });
  }

  test('a malformed result', () => {
    const result = (change: (result: Record<string, any>) => void) =>
      damaged((copy) => {
        copy.result = { seed: 11, ticks: 3000, winner: null, reason: 'draw', finalHash: 0, players: [
          { credits: 0, units: 0, structures: 0, defeated: true },
          { credits: 0, units: 0, structures: 0, defeated: true },
        ] };
        change(copy.result);
      });
    assert.doesNotThrow(() => check(result(() => {})));
    assert.throws(() => check(result((r) => (r.reason = 'surrender'))), /at replay.result.reason/);
    assert.throws(() => check(result((r) => (r.winner = 2))), /at replay.result.winner/);
    assert.throws(() => check(result((r) => r.players.pop())), /at replay.result.players: expected 2 entries/);
    assert.throws(() => check(result((r) => (r.players[1].defeated = 1))), /at replay.result.players\[1\].defeated/);
    assert.throws(() => check(result((r) => (r.players[0].credits = -1))), /at replay.result.players\[0\].credits/);
    assert.throws(() => check(result((r) => delete r.ticks)), /at replay.result: missing key "ticks"/);
  });

  test('a replay that is not an object', () => {
    assert.throws(() => check(null), /at replay: expected an object, got null/);
    assert.throws(() => check([]), /at replay: expected an object, got an array/);
  });
});

describe('a replay taken while human commands wait for the current tick', () => {
  function sessionAt(ticks: number): Session {
    const session = createSession({ seed: 1, map: MAP, mapSources: MAP_SOURCES, humanPlayer: HUMAN, maxTicks: PLAY_MAX_TICKS }, createAiPlayer);
    for (let k = 0; k < ticks; k++) session.step();
    return session;
  }

  test('runs again with equal hashes: its final hash leaves out the waiting commands', () => {
    const session = sessionAt(50);
    const [harvester] = entitiesOf(session.world, HUMAN, HARVESTER);
    assert.equal(session.submit({ type: 'move', units: refs(session, [harvester]), x: 20_000, y: 20_000 }), true);
    assert.equal(session.submit({ type: 'stop', units: refs(session, [harvester]) }), true);
    const replay = session.replay();
    assert.equal(replay.commands.length, 0);
    assert.equal(replay.endTick, 50);
    const result = check(JSON.parse(JSON.stringify(replay)));
    assert.equal(result.mismatch, null);
    assert.equal(result.ok, true);
  });

  test('on an interval tick, after earlier commands: equal hashes, and the next replay holds the commands', () => {
    const session = sessionAt(299);
    const [headquarters] = entitiesOf(session.world, HUMAN, HEADQUARTERS);
    session.submit({ type: 'train', structure: refs(session, [headquarters])[0], typeIndex: HARVESTER });
    session.step();
    const site = barracksSite(session.world, headquarters);
    session.submit({ type: 'build', typeIndex: BARRACKS, ...site });
    const waiting = session.replay();
    assert.equal(waiting.endTick, 300);
    assert.equal(waiting.commands.length, 1);
    assert.equal(check(JSON.parse(JSON.stringify(waiting))).ok, true);
    session.step();
    const after = session.replay();
    assert.equal(after.commands.length, 2);
    assert.equal(check(JSON.parse(JSON.stringify(after))).ok, true);
  });
});
