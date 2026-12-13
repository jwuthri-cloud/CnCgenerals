// The match session (play-spec section 6): without a human it is the match of createMatch;
// serials; every rule of submit, with one test per reason to throw and per reason to drop.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, test } from 'node:test';
import { createAiPlayer } from '../src/ai/index.ts';
import { MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import { parseMapFile, readMapSources, type MatchMap } from '../src/match/map-file.ts';
import { createMatch, oraclePairing, runMatch, type AiFactory } from '../src/match/match.ts';
import { HASH_INTERVAL_TICKS, REPLAY_FORMAT, type EntityRef, type PlayerIntent } from '../src/play/protocol.ts';
import { createSession, type Session } from '../src/play/session.ts';
import { takeSnapshot } from '../src/play/snapshot.ts';
import { FP_ONE, hashWorld, type AnyCommand, type World } from '../src/sim/index.ts';

const MAX_TICKS = 54_000;
const HEADQUARTERS = matchTypeIndex('usa_headquarters');
const HARVESTER = matchTypeIndex('usa_cargo_hauler');
const RIFLEMAN = matchTypeIndex('usa_rifleman');
const BARRACKS = matchTypeIndex('usa_training_ground');

const mapJson: unknown = JSON.parse(readFileSync(join(import.meta.dirname, '..', 'maps', 'spike-crossing', 'map.json'), 'utf8'));
const MAP: MatchMap = parseMapFile(mapJson);
const MAP_SOURCES = readMapSources(mapJson);

const passive: AiFactory = ({ player }) => ({ player, think() {} });

function humanSession(options: { maxTicks?: number; createAi?: AiFactory } = {}): Session {
  return createSession(
    { seed: 7, map: MAP, mapSources: MAP_SOURCES, humanPlayer: 0, maxTicks: options.maxTicks ?? MAX_TICKS },
    options.createAi ?? passive,
  );
}

function refOf(session: Session, index: number): EntityRef {
  return { id: index, serial: session.serial[index] };
}

/** Live entities of a player and type, by ascending index. */
function entitiesOf(world: World, player: number, typeIndex: number): number[] {
  const list: number[] = [];
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] === 1 && world.owner[i] === player && world.typeIndex[i] === typeIndex) list.push(i);
  }
  return list;
}

/** The commands the session scheduled, after one step so that the replay holds them. */
function scheduledAfterStep(session: Session): AnyCommand[] {
  session.step();
  return session.replay().commands;
}

describe('a session without a human player', () => {
  for (const seed of [1, 2, 3]) {
    test(`equals createMatch of the oracle pairing for seed ${seed}: interval hashes and result`, () => {
      const factions = oraclePairing(seed);
      const match = createMatch({ seed, map: MAP, maxTicks: MAX_TICKS, factions }, createAiPlayer);
      const expectedHashes: number[] = [];
      while (!match.over) {
        match.step();
        if (match.world.tick % HASH_INTERVAL_TICKS === 0) expectedHashes.push(hashWorld(match.world));
      }
      const session = createSession({ seed, map: MAP, mapSources: MAP_SOURCES, humanPlayer: null, maxTicks: MAX_TICKS }, createAiPlayer);
      while (!session.over) session.step();
      const replay = session.replay();
      assert.deepEqual(replay.hashes, expectedHashes);
      assert.deepEqual(session.result(), match.result());
      assert.deepEqual(session.result(), runMatch({ seed, map: MAP, maxTicks: MAX_TICKS, factions }, createAiPlayer));
      assert.equal(replay.endTick, match.world.tick);
      assert.equal(replay.finalHash, match.result().finalHash);
      assert.deepEqual(replay.result, match.result());
      assert.deepEqual(replay.commands, []);
    });
  }

  test('creates a computer player for every player except the human one, in ascending order', () => {
    const created: number[] = [];
    const recording: AiFactory = (options) => {
      created.push(options.player);
      return passive(options);
    };
    createSession({ seed: 3, map: MAP, mapSources: MAP_SOURCES, humanPlayer: null, maxTicks: 10 }, recording);
    assert.deepEqual(created, [0, 1]);
    created.length = 0;
    createSession({ seed: 3, map: MAP, mapSources: MAP_SOURCES, humanPlayer: 0, maxTicks: 10 }, recording);
    assert.deepEqual(created, [1]);
    created.length = 0;
    createSession({ seed: 3, map: MAP, mapSources: MAP_SOURCES, humanPlayer: 1, maxTicks: 10 }, recording);
    assert.deepEqual(created, [0]);
  });
});

describe('createSession', () => {
  test('throws for a human player that is not a player index', () => {
    for (const humanPlayer of [2, -1, 0.5, Number.NaN]) {
      assert.throws(
        () => createSession({ seed: 1, map: MAP, mapSources: MAP_SOURCES, humanPlayer, maxTicks: 10 }, passive),
        /session humanPlayer must be an integer in \[0, 1\]/,
      );
    }
  });

  test('step() throws once the match is over; result() throws while it runs', () => {
    const session = humanSession({ maxTicks: 2 });
    assert.throws(() => session.result(), /still running at tick 0/);
    session.step();
    assert.equal(session.over, false);
    session.step();
    assert.equal(session.over, true);
    assert.equal(session.result().reason, 'time-limit');
    assert.throws(() => session.step(), /match is over at tick 2/);
  });
});

describe('serials', () => {
  test('every setup entity has serial 1; an index never used has 0', () => {
    const session = humanSession();
    const { world } = session;
    for (let i = 0; i < world.capacity; i++) assert.equal(session.serial[i], i < world.highWater ? 1 : 0, `index ${i}`);
    assert.equal(session.serial.length, world.capacity);
  });

  test('a serial grows by 1 each time its index comes alive again (a full match)', () => {
    const session = createSession({ seed: 1, map: MAP, mapSources: MAP_SOURCES, humanPlayer: null, maxTicks: MAX_TICKS }, createAiPlayer);
    const { world } = session;
    const births = new Uint32Array(world.capacity);
    const wasAlive = new Uint8Array(world.capacity);
    const countBirths = (): void => {
      for (let i = 0; i < world.capacity; i++) {
        if (world.alive[i] === 1 && wasAlive[i] === 0) births[i] += 1;
        wasAlive[i] = world.alive[i];
      }
    };
    countBirths();
    while (!session.over) {
      session.step();
      countBirths();
      assert.deepEqual(session.serial, births, `tick ${world.tick}`);
    }
    assert.ok(Math.max(...session.serial) >= 2, 'the match reused at least one index');
  });
});

describe('submit', () => {
  test('throws without a human player', () => {
    const session = createSession({ seed: 1, map: MAP, mapSources: MAP_SOURCES, humanPlayer: null, maxTicks: 10 }, passive);
    assert.throws(() => session.submit({ type: 'stop', units: [] }), /no human player/);
  });

  test('throws when the match is over', () => {
    const session = humanSession({ maxTicks: 1 });
    session.step();
    assert.throws(() => session.submit({ type: 'stop', units: [] }), /match is over at tick 1/);
  });

  const malformed: [string, unknown, RegExp][] = [
    ['not an object', null, /intent must be an object/],
    ['an unknown type', { type: 'teleport', units: [] }, /intent.type must be/],
    ['units not an array', { type: 'stop', units: 3 }, /intent.units must be an array/],
    ['a unit that is not a ref', { type: 'stop', units: [5] }, /intent.units\[0\] must be an entity ref/],
    ['an entity index outside the world', { type: 'stop', units: [{ id: 8192, serial: 1 }] }, /intent.units\[0\].id/],
    ['a negative entity index', { type: 'stop', units: [{ id: -1, serial: 1 }] }, /intent.units\[0\].id/],
    ['serial 0', { type: 'stop', units: [{ id: 2, serial: 0 }] }, /intent.units\[0\].serial/],
    ['a serial that is not an integer', { type: 'stop', units: [{ id: 2, serial: 1.5 }] }, /intent.units\[0\].serial/],
    ['a duplicate unit', { type: 'stop', units: [{ id: 2, serial: 1 }, { id: 2, serial: 1 }] }, /lists entity 2 twice/],
    ['x that is not an integer', { type: 'move', units: [], x: 10.5, y: 10 }, /intent.x/],
    ['x outside the map', { type: 'move', units: [], x: 128 * FP_ONE, y: 10 }, /intent.x/],
    ['y outside the map', { type: 'attackMove', units: [], x: 10, y: -1 }, /intent.y/],
    ['y missing', { type: 'attackMove', units: [], x: 10 }, /intent.y/],
    ['a build type index out of range', { type: 'build', typeIndex: MATCH_UNIT_TYPES.length, tileX: 1, tileY: 1 }, /intent.typeIndex/],
    ['a build tile outside the map', { type: 'build', typeIndex: BARRACKS, tileX: 128, tileY: 1 }, /intent.tileX/],
    ['a build tile that is not a number', { type: 'build', typeIndex: BARRACKS, tileX: 1, tileY: '2' }, /intent.tileY/],
    ['a train structure that is not a ref', { type: 'train', structure: 0, typeIndex: HARVESTER }, /intent.structure must be/],
    ['a train type index out of range', { type: 'train', structure: { id: 0, serial: 1 }, typeIndex: -1 }, /intent.typeIndex/],
  ];
  for (const [reason, intent, message] of malformed) {
    test(`throws on a malformed intent: ${reason}`, () => {
      const session = humanSession();
      assert.throws(() => session.submit(intent as PlayerIntent), message);
      assert.deepEqual(scheduledAfterStep(session), [], 'nothing was scheduled');
    });
  }

  test('throws on a sparse units array (as structuredClone and postMessage keep it): the hole is a missing ref', () => {
    const session = humanSession();
    const [a] = entitiesOf(session.world, 0, HARVESTER);
    const units = structuredClone([, refOf(session, a)]) as EntityRef[];
    assert.throws(() => session.submit({ type: 'move', units, x: 100, y: 100 }), /intent.units\[0\] must be an entity ref/);
    assert.deepEqual(scheduledAfterStep(session), [], 'nothing was scheduled');
  });

  test('a move with fresh units is scheduled at the current tick with seq 0, 1, ...', () => {
    const session = humanSession();
    const [a, b] = entitiesOf(session.world, 0, HARVESTER);
    session.step();
    assert.equal(session.submit({ type: 'move', units: [refOf(session, b), refOf(session, a)], x: 30 * FP_ONE, y: 20 * FP_ONE }), true);
    assert.equal(session.submit({ type: 'stop', units: [refOf(session, a)] }), true);
    const commands = scheduledAfterStep(session);
    assert.deepEqual(commands, [
      { tick: 1, player: 0, seq: 0, type: 'move', units: [b, a], x: 30 * FP_ONE, y: 20 * FP_ONE },
      { tick: 1, player: 0, seq: 1, type: 'stop', units: [a], x: 0, y: 0 },
    ]);
  });

  test('drops a unit ref with a wrong serial', () => {
    const session = humanSession();
    const [a, b] = entitiesOf(session.world, 0, HARVESTER);
    assert.equal(session.submit({ type: 'move', units: [{ id: a, serial: 2 }], x: 5000, y: 5000 }), false);
    assert.equal(session.submit({ type: 'attackMove', units: [{ id: a, serial: 2 }, refOf(session, b)], x: 5000, y: 5000 }), true);
    assert.deepEqual(scheduledAfterStep(session).map((command) => (command.type === 'attackMove' ? command.units : null)), [[b]]);
  });

  test('drops a unit ref whose entity is dead', () => {
    const session = humanSession();
    const [a, b] = entitiesOf(session.world, 0, HARVESTER);
    const stale = refOf(session, a);
    session.world.hp[a] = 0;
    session.step();
    assert.equal(session.world.alive[a], 0);
    assert.equal(session.serial[a], stale.serial, 'the index has not been reused');
    assert.equal(session.submit({ type: 'stop', units: [stale] }), false);
    assert.equal(session.submit({ type: 'stop', units: [stale, refOf(session, b)] }), true);
    assert.deepEqual(scheduledAfterStep(session).map((command) => (command.type === 'stop' ? command.units : null)), [[b]]);
  });

  test('drops a unit ref of another player', () => {
    const session = humanSession();
    const [enemy] = entitiesOf(session.world, 1, HARVESTER);
    assert.equal(session.submit({ type: 'move', units: [refOf(session, enemy)], x: 5000, y: 5000 }), false);
    assert.deepEqual(scheduledAfterStep(session), []);
  });

  test('drops a unit ref that names a structure', () => {
    const session = humanSession();
    const [headquarters] = entitiesOf(session.world, 0, HEADQUARTERS);
    assert.equal(session.submit({ type: 'stop', units: [refOf(session, headquarters)] }), false);
    assert.deepEqual(scheduledAfterStep(session), []);
  });

  test('a move, attack-move or stop without units schedules nothing', () => {
    const session = humanSession();
    assert.equal(session.submit({ type: 'move', units: [], x: 5000, y: 5000 }), false);
    assert.equal(session.submit({ type: 'attackMove', units: [], x: 5000, y: 5000 }), false);
    assert.equal(session.submit({ type: 'stop', units: [] }), false);
    assert.deepEqual(scheduledAfterStep(session), []);
  });

  test('a train with a stale structure ref schedules nothing', () => {
    const session = humanSession();
    const [headquarters] = entitiesOf(session.world, 0, HEADQUARTERS);
    assert.equal(session.submit({ type: 'train', structure: { id: headquarters, serial: 2 }, typeIndex: HARVESTER }), false);
    assert.equal(session.submit({ type: 'train', structure: { id: 300, serial: 1 }, typeIndex: HARVESTER }), false, 'a free index');
    assert.deepEqual(scheduledAfterStep(session), []);
  });

  test('a train with a current structure ref is scheduled; the simulation pays and queues it', () => {
    const session = humanSession();
    const [headquarters] = entitiesOf(session.world, 0, HEADQUARTERS);
    const credits = session.world.credits[0];
    assert.equal(session.submit({ type: 'train', structure: refOf(session, headquarters), typeIndex: HARVESTER }), true);
    assert.deepEqual(scheduledAfterStep(session), [{ tick: 0, player: 0, seq: 0, type: 'train', structure: headquarters, typeIndex: HARVESTER }]);
    assert.equal(session.world.credits[0], credits - MATCH_UNIT_TYPES[HARVESTER].build!.cost);
  });

  test('the simulation checks a scheduled build or train and counts a failure in rejected', () => {
    const session = humanSession();
    const [enemyHeadquarters] = entitiesOf(session.world, 1, HEADQUARTERS);
    assert.equal(session.submit({ type: 'build', typeIndex: BARRACKS, tileX: 100, tileY: 100 }), true, 'out of build range');
    assert.equal(session.submit({ type: 'train', structure: refOf(session, enemyHeadquarters), typeIndex: RIFLEMAN }), true);
    assert.equal(scheduledAfterStep(session).length, 2);
    assert.equal(session.world.rejected[0], 2);
  });

  test('a command for the current tick joins the replay after the next step', () => {
    const session = humanSession();
    const [a] = entitiesOf(session.world, 0, HARVESTER);
    session.submit({ type: 'stop', units: [refOf(session, a)] });
    assert.deepEqual(session.replay().commands, []);
    session.step();
    assert.equal(session.replay().commands.length, 1);
  });
});

describe('replay()', () => {
  test('holds the identity of the match and copies of its lists', () => {
    const session = humanSession();
    const [a] = entitiesOf(session.world, 0, HARVESTER);
    session.submit({ type: 'move', units: [refOf(session, a)], x: 5000, y: 6000 });
    for (let k = 0; k < HASH_INTERVAL_TICKS; k++) session.step();
    const replay = session.replay();
    assert.equal(replay.format, REPLAY_FORMAT);
    assert.equal(replay.seed, 7);
    assert.equal(replay.mapName, 'spike-crossing');
    assert.deepEqual(replay.mapSources, MAP_SOURCES);
    assert.equal(replay.humanPlayer, 0);
    assert.equal(replay.endTick, HASH_INTERVAL_TICKS);
    assert.equal(replay.hashes.length, 1);
    assert.equal(replay.hashes[0], hashWorld(session.world));
    assert.equal(replay.finalHash, hashWorld(session.world));
    assert.equal(replay.result, null);
    replay.hashes.push(1);
    replay.mapSources['height.png'] = 'changed';
    const command = replay.commands[0];
    if (command.type !== 'move') throw new Error('expected a move');
    (command.units as number[]).push(99);
    const again = session.replay();
    assert.equal(again.hashes.length, 1);
    assert.equal(again.mapSources['height.png'], MAP_SOURCES['height.png']);
    assert.deepEqual(again.commands[0], { tick: 0, player: 0, seq: 0, type: 'move', units: [a], x: 5000, y: 6000 });
  });
});

describe('a rally intent', () => {
  test('becomes a rally command, shows in the snapshot, and a stale structure ref drops it', () => {
    const session = humanSession();
    const [headquarters] = entitiesOf(session.world, 0, HEADQUARTERS);
    const x = 30 * FP_ONE + 5;
    const y = 34 * FP_ONE + 7;
    assert.equal(session.submit({ type: 'rally', structure: { id: headquarters, serial: session.serial[headquarters] + 1 }, x, y }), false);
    assert.equal(session.submit({ type: 'rally', structure: refOf(session, headquarters), x, y }), true);
    assert.throws(() => session.submit({ type: 'rally', structure: refOf(session, headquarters), x: -1, y }), /intent\.x/);
    assert.deepEqual(scheduledAfterStep(session), [{ tick: 0, player: 0, seq: 0, type: 'rally', structure: headquarters, x, y }]);
    const snapshot = takeSnapshot(session);
    const row = Array.from(snapshot.id).indexOf(headquarters);
    assert.deepEqual([snapshot.rally![row * 2], snapshot.rally![row * 2 + 1]], [x, y]);
  });
});
