// Runs a replay file again and checks that it gives the same match (play-spec section 6).
// The file is untrusted: every field is validated before use, and an invalid file throws with
// the path of the bad value. No clock, no randomness and no floating-point value.

import type { MatchMap } from '../match/map-file.ts';
import type { AiFactory, MatchResult } from '../match/match.ts';
import {
  FP_SHIFT,
  QUEUE_LIMIT,
  WAYPOINT_ATTACK,
  WAYPOINT_ATTACK_MOVE,
  WAYPOINT_CAPTURE,
  WAYPOINT_MOVE,
  hashWorld,
  issueCommand,
  type AnyCommand,
  type World,
} from '../sim/index.ts';
import { HASH_INTERVAL_TICKS, PLAY_MAX_TICKS, REPLAY_FORMAT, type ReplayFile } from './protocol.ts';
import { createSession } from './session.ts';

export type ReplayCheck = {
  ok: boolean;
  /** The first hash that differs; tick = endTick for the final hash. */
  mismatch: { tick: number; expected: number; actual: number } | null;
  finalHash: number;
  result: MatchResult | null;
};

const UINT32_MAX = 0xffff_ffff;
const INT32_MAX = 0x7fff_ffff;
const REPLAY_KEYS = ['format', 'seed', 'mapName', 'mapSources', 'humanPlayer', 'commands', 'endTick', 'hashes', 'finalHash', 'result'];
const RESULT_KEYS = ['seed', 'ticks', 'winner', 'reason', 'finalHash', 'players'];
const RESULT_PLAYER_KEYS = ['credits', 'units', 'structures', 'defeated'];
const RESULT_REASONS: readonly MatchResult['reason'][] = ['elimination', 'time-limit', 'draw'];
const COMMAND_HEAD_KEYS = ['tick', 'player', 'seq', 'type'];
const COMMAND_KEYS: Readonly<Record<AnyCommand['type'], readonly string[]>> = {
  move: [...COMMAND_HEAD_KEYS, 'units', 'x', 'y'],
  attackMove: [...COMMAND_HEAD_KEYS, 'units', 'x', 'y'],
  stop: [...COMMAND_HEAD_KEYS, 'units', 'x', 'y'],
  build: [...COMMAND_HEAD_KEYS, 'typeIndex', 'tileX', 'tileY'],
  train: [...COMMAND_HEAD_KEYS, 'structure', 'typeIndex'],
  capture: [...COMMAND_HEAD_KEYS, 'units', 'point'],
  cancel: [...COMMAND_HEAD_KEYS, 'structure', 'slot'],
  rally: [...COMMAND_HEAD_KEYS, 'structure', 'x', 'y'],
  fire: [...COMMAND_HEAD_KEYS, 'structure', 'x', 'y'],
  attack: [...COMMAND_HEAD_KEYS, 'units', 'target'],
  hold: [...COMMAND_HEAD_KEYS, 'units'],
  guard: [...COMMAND_HEAD_KEYS, 'units', 'x', 'y'],
  patrol: [...COMMAND_HEAD_KEYS, 'units', 'x', 'y'],
  attackGround: [...COMMAND_HEAD_KEYS, 'units', 'x', 'y'],
  waypoint: [...COMMAND_HEAD_KEYS, 'units', 'order', 'x', 'y', 'target'],
  buyPower: [...COMMAND_HEAD_KEYS, 'power'],
  cast: [...COMMAND_HEAD_KEYS, 'power', 'x', 'y', 'units'],
};

export function runReplay(
  replay: unknown,
  map: MatchMap,
  mapSources: Readonly<Record<string, string>>,
  createAi: AiFactory,
): ReplayCheck {
  const file = readReplayHead(replay, map, mapSources);
  const session = createSession(
    { seed: file.seed, map, mapSources, humanPlayer: file.humanPlayer, maxTicks: PLAY_MAX_TICKS },
    createAi,
  );
  const { world } = session;
  const commands = readCommands(file.commands, file.humanPlayer, file.endTick, world);
  let next = 0;
  while (world.tick < file.endTick) {
    // The match ended before the replay did: the final state cannot match.
    if (session.over) return failed(world, { tick: world.tick, expected: file.finalHash, actual: hashWorld(world) });
    while (next < commands.length && commands[next].tick === world.tick) {
      issueCommand(world, commands[next]);
      next += 1;
    }
    session.step();
    if (world.tick % HASH_INTERVAL_TICKS === 0) {
      const expected = file.hashes[world.tick / HASH_INTERVAL_TICKS - 1];
      const actual = hashWorld(world);
      if (actual !== expected) return failed(world, { tick: world.tick, expected, actual });
    }
  }
  const finalHash = hashWorld(world);
  const result = session.over ? session.result() : null;
  if (finalHash !== file.finalHash) {
    return { ok: false, mismatch: { tick: file.endTick, expected: file.finalHash, actual: finalHash }, finalHash, result };
  }
  return { ok: sameResult(result, file.result), mismatch: null, finalHash, result };
}

function failed(world: World, mismatch: NonNullable<ReplayCheck['mismatch']>): ReplayCheck {
  return { ok: false, mismatch, finalHash: hashWorld(world), result: null };
}

// ---------------------------------------------------------------- validation

type ReplayHead = Omit<ReplayFile, 'commands'> & { commands: readonly unknown[] };

/** Every field except the content of the commands, which needs the world for its ranges. */
function readReplayHead(value: unknown, map: MatchMap, mapSources: Readonly<Record<string, string>>): ReplayHead {
  const file = expectRecord(value, 'replay', REPLAY_KEYS);
  if (file.format !== REPLAY_FORMAT) fail('replay.format', `expected ${REPLAY_FORMAT}, got ${describe(file.format)}`);
  const seed = expectInteger(file.seed, 'replay.seed', 0, UINT32_MAX);
  if (typeof file.mapName !== 'string') fail('replay.mapName', `expected a string, got ${describe(file.mapName)}`);
  if (file.mapName !== map.name) fail('replay.mapName', `the replay is of map "${file.mapName}", not of "${map.name}"`);
  const sources = readSources(file.mapSources, mapSources);
  const players = map.players.length;
  const humanPlayer = file.humanPlayer === null ? null : expectInteger(file.humanPlayer, 'replay.humanPlayer', 0, players - 1);
  const endTick = expectInteger(file.endTick, 'replay.endTick', 0, PLAY_MAX_TICKS);
  const hashes = expectArray(file.hashes, 'replay.hashes');
  const hashCount = Math.floor(endTick / HASH_INTERVAL_TICKS);
  if (hashes.length !== hashCount) {
    fail('replay.hashes', `expected ${hashCount} hashes (one per ${HASH_INTERVAL_TICKS} ticks up to ${endTick}), got ${hashes.length}`);
  }
  return {
    format: REPLAY_FORMAT,
    seed,
    mapName: file.mapName,
    mapSources: sources,
    humanPlayer,
    commands: expectArray(file.commands, 'replay.commands'),
    endTick,
    hashes: hashes.map((hash, k) => expectInteger(hash, `replay.hashes[${k}]`, 0, UINT32_MAX)),
    finalHash: expectInteger(file.finalHash, 'replay.finalHash', 0, UINT32_MAX),
    result: file.result === null ? null : readResult(file.result, players),
  };
}

/** The replay's map sources; they must equal those of the map it runs on. */
function readSources(value: unknown, expected: Readonly<Record<string, string>>): Record<string, string> {
  const files = Object.keys(expected);
  const sources = expectRecord(value, 'replay.mapSources', files);
  for (const file of files) {
    const path = `replay.mapSources["${file}"]`;
    if (typeof sources[file] !== 'string') fail(path, `expected a string, got ${describe(sources[file])}`);
    if (sources[file] !== expected[file]) fail(path, 'the replay was made on another version of the map');
  }
  return { ...(sources as Record<string, string>) };
}

function readResult(value: unknown, players: number): MatchResult {
  const result = expectRecord(value, 'replay.result', RESULT_KEYS);
  const reason = result.reason;
  if (!RESULT_REASONS.includes(reason as MatchResult['reason'])) {
    fail('replay.result.reason', `expected one of ${RESULT_REASONS.join(', ')}, got ${describe(reason)}`);
  }
  const list = expectArray(result.players, 'replay.result.players');
  if (list.length !== players) fail('replay.result.players', `expected ${players} entries, got ${list.length}`);
  return {
    seed: expectInteger(result.seed, 'replay.result.seed', 0, UINT32_MAX),
    ticks: expectInteger(result.ticks, 'replay.result.ticks', 0, PLAY_MAX_TICKS),
    winner: result.winner === null ? null : expectInteger(result.winner, 'replay.result.winner', 0, players - 1),
    reason: reason as MatchResult['reason'],
    finalHash: expectInteger(result.finalHash, 'replay.result.finalHash', 0, UINT32_MAX),
    players: list.map((entry, p) => {
      const path = `replay.result.players[${p}]`;
      const player = expectRecord(entry, path, RESULT_PLAYER_KEYS);
      if (typeof player.defeated !== 'boolean') fail(`${path}.defeated`, `expected a boolean, got ${describe(player.defeated)}`);
      return {
        credits: expectInteger(player.credits, `${path}.credits`, 0, INT32_MAX),
        units: expectInteger(player.units, `${path}.units`, 0, INT32_MAX),
        structures: expectInteger(player.structures, `${path}.structures`, 0, INT32_MAX),
        defeated: player.defeated,
      };
    }),
  };
}

/**
 * The commands, checked against the world they will run in: seq = position, the human player's,
 * ticks not decreasing and below endTick, and every argument in the range issueCommand takes.
 */
function readCommands(values: readonly unknown[], humanPlayer: number | null, endTick: number, world: World): AnyCommand[] {
  let lastTick = 0;
  return values.map((value, k) => {
    const path = `replay.commands[${k}]`;
    const type = expectRecord(value, path, null).type;
    if (typeof type !== 'string' || !Object.hasOwn(COMMAND_KEYS, type)) {
      fail(
        `${path}.type`,
        `expected move, attackMove, stop, build, train, cancel, capture, rally, fire, attack, hold, guard, patrol, attackGround, waypoint, buyPower or cast, got ${describe(type)}`,
      );
    }
    const command = expectRecord(value, path, COMMAND_KEYS[type as AnyCommand['type']]);
    const tick = expectInteger(command.tick, `${path}.tick`, lastTick, endTick - 1);
    lastTick = tick;
    if (command.seq !== k) fail(`${path}.seq`, `expected ${k} (the position in the list), got ${describe(command.seq)}`);
    if (humanPlayer === null || command.player !== humanPlayer) {
      fail(`${path}.player`, `expected the human player ${String(humanPlayer)}, got ${describe(command.player)}`);
    }
    return readCommandBody(command, path, { tick, player: humanPlayer, seq: k }, world);
  });
}

type CommandHead = { tick: number; player: number; seq: number };

function readCommandBody(command: Record<string, unknown>, path: string, head: CommandHead, world: World): AnyCommand {
  const { width, height } = world.config.map;
  const lastType = world.config.unitTypes.length - 1;
  switch (command.type) {
    case 'build':
      return {
        ...head,
        type: 'build',
        typeIndex: expectInteger(command.typeIndex, `${path}.typeIndex`, 0, lastType),
        tileX: expectInteger(command.tileX, `${path}.tileX`, 0, width - 1),
        tileY: expectInteger(command.tileY, `${path}.tileY`, 0, height - 1),
      };
    case 'train':
      return {
        ...head,
        type: 'train',
        structure: expectInteger(command.structure, `${path}.structure`, 0, world.capacity - 1),
        typeIndex: expectInteger(command.typeIndex, `${path}.typeIndex`, 0, lastType + (world.config.upgrades?.length ?? 0)),
      };
    case 'cancel':
      return {
        ...head,
        type: 'cancel',
        structure: expectInteger(command.structure, `${path}.structure`, 0, world.capacity - 1),
        slot: expectInteger(command.slot, `${path}.slot`, 0, QUEUE_LIMIT - 1),
      };
    case 'fire':
      return {
        ...head,
        type: 'fire',
        structure: expectInteger(command.structure, `${path}.structure`, 0, world.capacity - 1),
        x: expectInteger(command.x, `${path}.x`, 0, (width << FP_SHIFT) - 1),
        y: expectInteger(command.y, `${path}.y`, 0, (height << FP_SHIFT) - 1),
      };
    case 'capture':
      return {
        ...head,
        type: 'capture',
        units: readUnits(command.units, `${path}.units`, world.capacity),
        point: expectInteger(command.point, `${path}.point`, 0, world.pointCount - 1),
      };
    case 'rally':
      return {
        ...head,
        type: 'rally',
        structure: expectInteger(command.structure, `${path}.structure`, 0, world.capacity - 1),
        x: expectInteger(command.x, `${path}.x`, 0, (width << FP_SHIFT) - 1),
        y: expectInteger(command.y, `${path}.y`, 0, (height << FP_SHIFT) - 1),
      };
    case 'attack':
      return {
        ...head,
        type: 'attack',
        units: readUnits(command.units, `${path}.units`, world.capacity),
        target: expectInteger(command.target, `${path}.target`, 0, world.capacity - 1),
      };
    case 'hold':
      return { ...head, type: 'hold', units: readUnits(command.units, `${path}.units`, world.capacity) };
    case 'guard':
    case 'patrol':
    case 'attackGround':
      return {
        ...head,
        type: command.type,
        units: readUnits(command.units, `${path}.units`, world.capacity),
        x: expectInteger(command.x, `${path}.x`, 0, (width << FP_SHIFT) - 1),
        y: expectInteger(command.y, `${path}.y`, 0, (height << FP_SHIFT) - 1),
      };
    case 'waypoint':
      return readWaypoint(command, path, head, world);
    case 'buyPower':
      return { ...head, type: 'buyPower', power: expectInteger(command.power, `${path}.power`, 0, (world.config.powers?.length ?? 0) - 1) };
    case 'cast':
      return {
        ...head,
        type: 'cast',
        power: expectInteger(command.power, `${path}.power`, 0, (world.config.powers?.length ?? 0) - 1),
        x: expectInteger(command.x, `${path}.x`, 0, (width << FP_SHIFT) - 1),
        y: expectInteger(command.y, `${path}.y`, 0, (height << FP_SHIFT) - 1),
        units: readUnits(command.units, `${path}.units`, world.capacity),
      };
    case 'stop':
      return {
        ...head,
        type: 'stop',
        units: readUnits(command.units, `${path}.units`, world.capacity),
        x: expectInteger(command.x, `${path}.x`, 0, 0),
        y: expectInteger(command.y, `${path}.y`, 0, 0),
      };
    default:
      return {
        ...head,
        type: command.type === 'move' ? 'move' : 'attackMove',
        units: readUnits(command.units, `${path}.units`, world.capacity),
        x: expectInteger(command.x, `${path}.x`, 0, (width << FP_SHIFT) - 1),
        y: expectInteger(command.y, `${path}.y`, 0, (height << FP_SHIFT) - 1),
      };
  }
}

/** As the simulation checks it: a point for a move or attack-move, an entity for an attack, a capture point for a capture. */
function readWaypoint(command: Record<string, unknown>, path: string, head: CommandHead, world: World): AnyCommand {
  const { width, height } = world.config.map;
  const order = expectInteger(command.order, `${path}.order`, WAYPOINT_MOVE, WAYPOINT_CAPTURE);
  const pointOrder = order === WAYPOINT_MOVE || order === WAYPOINT_ATTACK_MOVE;
  const lastTarget = pointOrder ? 0 : order === WAYPOINT_ATTACK ? world.capacity - 1 : world.pointCount - 1;
  return {
    ...head,
    type: 'waypoint',
    units: readUnits(command.units, `${path}.units`, world.capacity),
    order,
    x: expectInteger(command.x, `${path}.x`, 0, pointOrder ? (width << FP_SHIFT) - 1 : 0),
    y: expectInteger(command.y, `${path}.y`, 0, pointOrder ? (height << FP_SHIFT) - 1 : 0),
    target: expectInteger(command.target, `${path}.target`, 0, lastTarget),
  };
}

/** A non-empty list of distinct entity indices. */
function readUnits(value: unknown, path: string, capacity: number): number[] {
  const list = expectArray(value, path);
  if (list.length === 0) fail(path, 'expected at least one unit');
  const seen = new Uint8Array(capacity);
  return list.map((entry, k) => {
    const index = expectInteger(entry, `${path}[${k}]`, 0, capacity - 1);
    if (seen[index] === 1) fail(`${path}[${k}]`, `entity ${index} is listed twice`);
    seen[index] = 1;
    return index;
  });
}

function sameResult(a: MatchResult | null, b: MatchResult | null): boolean {
  if (a === null || b === null) return a === b;
  return (
    a.seed === b.seed &&
    a.ticks === b.ticks &&
    a.winner === b.winner &&
    a.reason === b.reason &&
    a.finalHash === b.finalHash &&
    a.players.length === b.players.length &&
    a.players.every((player, p) => {
      const other = b.players[p];
      return (
        player.credits === other.credits &&
        player.units === other.units &&
        player.structures === other.structures &&
        player.defeated === other.defeated
      );
    })
  );
}

function fail(path: string, message: string): never {
  throw new Error(`invalid replay at ${path}: ${message}`);
}

function describe(value: unknown): string {
  if (value === null) return 'null';
  if (Array.isArray(value)) return 'an array';
  if (typeof value === 'string') return value.length > 40 ? 'a long string' : JSON.stringify(value);
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  return typeof value;
}

/** A plain object; with `keys`, exactly those keys. */
function expectRecord(value: unknown, path: string, keys: readonly string[] | null): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) fail(path, `expected an object, got ${describe(value)}`);
  const record = value as Record<string, unknown>;
  if (keys === null) return record;
  for (const key of Object.keys(record)) {
    if (!keys.includes(key)) fail(path, `unknown key "${key}"`);
  }
  for (const key of keys) {
    if (!Object.hasOwn(record, key)) fail(path, `missing key "${key}"`);
  }
  return record;
}

function expectArray(value: unknown, path: string): readonly unknown[] {
  if (!Array.isArray(value)) fail(path, `expected an array, got ${describe(value)}`);
  return value;
}

function expectInteger(value: unknown, path: string, min: number, max: number): number {
  if (typeof value !== 'number' || !Number.isInteger(value)) fail(path, `expected an integer, got ${describe(value)}`);
  if (value < min || value > max) fail(path, `expected a value in [${min}, ${max}], got ${value}`);
  return value;
}
