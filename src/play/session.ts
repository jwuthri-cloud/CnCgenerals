// A match with an optional human player (play-spec section 6): the match of src/match/match.ts,
// plus entity serials, the interval hashes and the human player's commands for the replay.
// No clock, no randomness and no floating-point value: the session is as deterministic as the
// simulation. The computer players come from the factory the caller passes; this file never
// imports src/ai.

import { MATCH_UNIT_TYPES } from '../data/match-data.ts';
import type { MatchMap } from '../match/map-file.ts';
import { createMatch, oraclePairing, type AiFactory, type AiPlayer, type MatchResult } from '../match/match.ts';
import {
  FP_SHIFT,
  QUEUE_LIMIT,
  WAYPOINT_ATTACK,
  WAYPOINT_ATTACK_MOVE,
  WAYPOINT_CAPTURE,
  WAYPOINT_MOVE,
  entitySerials,
  hashWorld,
  issueCommand,
  type AnyCommand,
  type World,
} from '../sim/index.ts';
import { HASH_INTERVAL_TICKS, REPLAY_FORMAT, type EntityRef, type PlayerIntent, type ReplayFile } from './protocol.ts';

export type SessionOptions = {
  seed: number;
  map: MatchMap;
  mapSources: Readonly<Record<string, string>>;
  humanPlayer: number | null;
  maxTicks: number;
  /** The setting "Resources per deposit" (src/match/setup.ts); absent = 100. The replay file does not carry it yet. */
  resourcePercent?: number;
  /**
   * The faction id of each player (src/match/match.ts). Absent: a watched session (no human player)
   * plays oraclePairing(seed), so watching seed 4 is the oracle match; a played one every player 'usa'.
   * The replay file does not carry it yet.
   */
  factions?: readonly string[];
  /** The match option `superweapons` (milestone-1 section 3.6); absent = on. The replay file does not carry it yet. */
  superweapons?: boolean;
};

export type Session = {
  readonly world: World;
  readonly humanPlayer: number | null;
  readonly over: boolean;
  /** Per entity index (length world.capacity): how many entities have used the index. 0 = never used. The simulation's entitySerials. */
  readonly serial: Uint32Array;
  /** Schedules the intent as a command for the tick of the next step. false = nothing was scheduled. */
  submit(intent: PlayerIntent): boolean;
  step(): void;
  /** Throws while the match runs. */
  result(): MatchResult;
  replay(): ReplayFile;
};

/** The snapshot stores type indices in 8 bits and entity indices in 16 bits. */
const MAX_TYPES = 255;
const MAX_CAPACITY = 65_535;
const UINT32_MAX = 0xffff_ffff;

export function createSession(options: SessionOptions, createAi: AiFactory): Session {
  const { seed, map, mapSources, humanPlayer, maxTicks, resourcePercent } = options;
  const factions = options.factions ?? (humanPlayer === null ? oraclePairing(seed) : undefined);
  if (humanPlayer !== null) requireInteger(humanPlayer, 0, map.players.length - 1, 'session humanPlayer');
  if (MATCH_UNIT_TYPES.length > MAX_TYPES) {
    throw new Error(`session: the match data has ${MATCH_UNIT_TYPES.length} types; a snapshot holds at most ${MAX_TYPES}`);
  }
  const sources = copySources(mapSources);
  // The human player's slot gets a player that never acts, so that createMatch keeps its call
  // sequence: with humanPlayer null the session is exactly the match of createMatch.
  const playerFactory: AiFactory = (ai) => (ai.player === humanPlayer ? idlePlayer(ai.player) : createAi(ai));
  const match = createMatch({ seed, map, maxTicks, resourcePercent, factions, superweapons: options.superweapons }, playerFactory);
  const { world } = match;
  if (world.capacity > MAX_CAPACITY) {
    throw new Error(`session: world capacity ${world.capacity} is above ${MAX_CAPACITY}; a snapshot holds 16-bit entity indices`);
  }
  const serial = entitySerials(world);
  const hashes: number[] = [];
  const commands: AnyCommand[] = [];
  /**
   * hashWorld before the first command scheduled for the current tick. hashWorld covers the
   * pending commands, and a replay leaves out the commands that have not run yet, so its final
   * hash must be the hash of the world without them.
   */
  let hashBeforeWaiting: { tick: number; hash: number } | null = null;

  function submit(intent: PlayerIntent): boolean {
    if (humanPlayer === null) throw new Error('submit: this session has no human player');
    if (match.over) throw new Error(`submit: the match is over at tick ${world.tick}`);
    validateIntent(world, intent);
    const command = toCommand(intent, humanPlayer);
    if (command === null) return false;
    if (hashBeforeWaiting === null || hashBeforeWaiting.tick !== world.tick) hashBeforeWaiting = { tick: world.tick, hash: hashWorld(world) };
    issueCommand(world, command);
    commands.push(copyCommand(command));
    return true;
  }

  /** The command of a validated intent, with its stale refs dropped; null when nothing is left to order. */
  function toCommand(intent: PlayerIntent, player: number): AnyCommand | null {
    const head = { tick: world.tick, player, seq: commands.length };
    switch (intent.type) {
      case 'move':
      case 'attackMove': {
        const units = liveUnitsOf(intent.units, player);
        return units.length === 0 ? null : { ...head, type: intent.type, units, x: intent.x, y: intent.y };
      }
      case 'stop': {
        const units = liveUnitsOf(intent.units, player);
        return units.length === 0 ? null : { ...head, type: 'stop', units, x: 0, y: 0 };
      }
      case 'build':
        return { ...head, type: 'build', typeIndex: intent.typeIndex, tileX: intent.tileX, tileY: intent.tileY };
      case 'train':
        if (!isCurrent(intent.structure)) return null;
        return { ...head, type: 'train', structure: intent.structure.id, typeIndex: intent.typeIndex };
      case 'cancel':
        if (!isCurrent(intent.structure)) return null;
        return { ...head, type: 'cancel', structure: intent.structure.id, slot: intent.slot };
      case 'capture': {
        const units = liveUnitsOf(intent.units, player);
        return units.length === 0 ? null : { ...head, type: 'capture', units, point: intent.point };
      }
      case 'rally':
        if (!isCurrent(intent.structure)) return null;
        return { ...head, type: 'rally', structure: intent.structure.id, x: intent.x, y: intent.y };
      case 'fire':
        if (!isCurrent(intent.structure)) return null;
        return { ...head, type: 'fire', structure: intent.structure.id, x: intent.x, y: intent.y };
      case 'buyPower':
        return { ...head, type: 'buyPower', power: intent.power };
      case 'cast':
        return { ...head, type: 'cast', power: intent.power, x: intent.x, y: intent.y, units: liveUnitsOf(intent.units, player) };
      case 'attack': {
        const units = liveUnitsOf(intent.units, player);
        return units.length === 0 || !isCurrent(intent.target) ? null : { ...head, type: 'attack', units, target: intent.target.id };
      }
      case 'hold': {
        const units = liveUnitsOf(intent.units, player);
        return units.length === 0 ? null : { ...head, type: 'hold', units };
      }
      case 'guard':
      case 'patrol':
      case 'attackGround': {
        const units = liveUnitsOf(intent.units, player);
        return units.length === 0 ? null : { ...head, type: intent.type, units, x: intent.x, y: intent.y };
      }
      case 'waypoint': {
        const units = liveUnitsOf(intent.units, player);
        if (units.length === 0) return null;
        if (intent.order === WAYPOINT_ATTACK) {
          if (intent.target === null || !isCurrent(intent.target)) return null;
          return { ...head, type: 'waypoint', units, order: intent.order, x: 0, y: 0, target: intent.target.id };
        }
        const target = intent.order === WAYPOINT_CAPTURE ? intent.point : 0;
        return { ...head, type: 'waypoint', units, order: intent.order, x: intent.x, y: intent.y, target };
      }
    }
  }

  /** Entity indices of the refs that still name a live unit (not a structure) of the player. */
  function liveUnitsOf(refs: readonly EntityRef[], player: number): number[] {
    const units: number[] = [];
    for (const ref of refs) {
      if (!isCurrent(ref) || world.owner[ref.id] !== player) continue;
      if (world.config.unitTypes[world.typeIndex[ref.id]].structure !== undefined) continue;
      units.push(ref.id);
    }
    return units;
  }

  /** The ref names the entity that lives at its index now. */
  function isCurrent(ref: EntityRef): boolean {
    return world.alive[ref.id] === 1 && serial[ref.id] === ref.serial;
  }

  /** hashWorld now, without the commands that wait for the current tick. */
  function finalHash(): number {
    const waiting = commands.length > 0 && commands[commands.length - 1].tick === world.tick;
    if (!waiting) return hashWorld(world);
    if (hashBeforeWaiting === null || hashBeforeWaiting.tick !== world.tick) {
      throw new Error(`replay: no hash of tick ${world.tick} from before its waiting commands`);
    }
    return hashBeforeWaiting.hash;
  }

  return {
    world,
    humanPlayer,
    get over() {
      return match.over;
    },
    serial,
    submit,
    step() {
      match.step();
      if (world.tick % HASH_INTERVAL_TICKS === 0) hashes.push(hashWorld(world));
    },
    result: () => match.result(),
    replay(): ReplayFile {
      return {
        format: REPLAY_FORMAT,
        seed,
        mapName: map.name,
        mapSources: { ...sources },
        humanPlayer,
        // A command scheduled for the current tick has not run yet; the next replay holds it, and
        // the final hash is the one of the world before it was scheduled.
        commands: commands.filter((command) => command.tick < world.tick).map(copyCommand),
        endTick: world.tick,
        hashes: hashes.slice(),
        finalHash: finalHash(),
        result: match.over ? match.result() : null,
      };
    },
  };
}

function idlePlayer(player: number): AiPlayer {
  return { player, think() {} };
}

function copySources(sources: Readonly<Record<string, string>>): Record<string, string> {
  if (typeof sources !== 'object' || sources === null) throw new Error('session mapSources must be an object');
  const copy: Record<string, string> = {};
  for (const [file, hash] of Object.entries(sources)) {
    if (typeof hash !== 'string') throw new Error(`session mapSources["${file}"] must be a string`);
    copy[file] = hash;
  }
  return copy;
}

function copyCommand(command: AnyCommand): AnyCommand {
  if (
    command.type === 'build' ||
    command.type === 'train' ||
    command.type === 'cancel' ||
    command.type === 'rally' ||
    command.type === 'fire' ||
    command.type === 'buyPower'
  ) {
    return { ...command };
  }
  return { ...command, units: command.units.slice() };
}

// ---------------------------------------------------------------- intent validation

/** Throws on an intent that no well-behaved page can send. Staleness is not checked here. */
function validateIntent(world: World, intent: PlayerIntent): void {
  if (typeof intent !== 'object' || intent === null) throw new Error('intent must be an object');
  const { width, height } = world.config.map;
  switch (intent.type) {
    case 'move':
    case 'attackMove':
      validateUnitRefs(world, intent.units);
      requireInteger(intent.x, 0, (width << FP_SHIFT) - 1, 'intent.x');
      requireInteger(intent.y, 0, (height << FP_SHIFT) - 1, 'intent.y');
      return;
    case 'stop':
      validateUnitRefs(world, intent.units);
      return;
    case 'build':
      requireInteger(intent.typeIndex, 0, world.config.unitTypes.length - 1, 'intent.typeIndex');
      requireInteger(intent.tileX, 0, width - 1, 'intent.tileX');
      requireInteger(intent.tileY, 0, height - 1, 'intent.tileY');
      return;
    case 'train':
      validateRef(world, intent.structure, 'intent.structure');
      // From unitTypes.length on: the research of an upgrade (section 3.3).
      requireInteger(intent.typeIndex, 0, world.config.unitTypes.length + (world.config.upgrades?.length ?? 0) - 1, 'intent.typeIndex');
      return;
    case 'cancel':
      validateRef(world, intent.structure, 'intent.structure');
      requireInteger(intent.slot, 0, QUEUE_LIMIT - 1, 'intent.slot');
      return;
    case 'capture':
      validateUnitRefs(world, intent.units);
      requireInteger(intent.point, 0, world.pointCount - 1, 'intent.point');
      return;
    case 'rally':
    case 'fire':
      validateRef(world, intent.structure, 'intent.structure');
      requireInteger(intent.x, 0, (width << FP_SHIFT) - 1, 'intent.x');
      requireInteger(intent.y, 0, (height << FP_SHIFT) - 1, 'intent.y');
      return;
    case 'attack':
      validateUnitRefs(world, intent.units);
      validateRef(world, intent.target, 'intent.target');
      return;
    case 'hold':
      validateUnitRefs(world, intent.units);
      return;
    case 'buyPower':
      requireInteger(intent.power, 0, (world.config.powers?.length ?? 0) - 1, 'intent.power');
      return;
    case 'cast':
      requireInteger(intent.power, 0, (world.config.powers?.length ?? 0) - 1, 'intent.power');
      requireInteger(intent.x, 0, (width << FP_SHIFT) - 1, 'intent.x');
      requireInteger(intent.y, 0, (height << FP_SHIFT) - 1, 'intent.y');
      validateUnitRefs(world, intent.units);
      return;
    case 'guard':
    case 'patrol':
    case 'attackGround':
      validateUnitRefs(world, intent.units);
      requireInteger(intent.x, 0, (width << FP_SHIFT) - 1, 'intent.x');
      requireInteger(intent.y, 0, (height << FP_SHIFT) - 1, 'intent.y');
      return;
    case 'waypoint':
      validateWaypoint(world, intent);
      return;
    default:
      throw new Error(
        `intent.type must be move, attackMove, stop, build, train, cancel, capture, rally, fire, attack, hold, guard, patrol, attackGround, waypoint, buyPower or cast, got ${String((intent as { type: unknown }).type)}`,
      );
  }
}

/** A move or attack-move names a point (no target, point -1); an attack a ref (x = y = 0, point -1); a capture a point (x = y = 0, no target). */
function validateWaypoint(world: World, intent: Extract<PlayerIntent, { type: 'waypoint' }>): void {
  const { width, height } = world.config.map;
  validateUnitRefs(world, intent.units);
  requireInteger(intent.order, WAYPOINT_MOVE, WAYPOINT_CAPTURE, 'intent.order');
  const order = intent.order;
  const pointOrder = order === WAYPOINT_MOVE || order === WAYPOINT_ATTACK_MOVE;
  requireInteger(intent.x, 0, pointOrder ? (width << FP_SHIFT) - 1 : 0, 'intent.x');
  requireInteger(intent.y, 0, pointOrder ? (height << FP_SHIFT) - 1 : 0, 'intent.y');
  if (order === WAYPOINT_ATTACK) validateRef(world, intent.target as EntityRef, 'intent.target');
  else if (intent.target !== null) throw new Error('intent.target must be null unless the order is an attack');
  if (order === WAYPOINT_CAPTURE) requireInteger(intent.point, 0, world.pointCount - 1, 'intent.point');
  else requireInteger(intent.point, -1, -1, 'intent.point');
}

function validateUnitRefs(world: World, units: readonly EntityRef[]): void {
  if (!Array.isArray(units)) throw new Error('intent.units must be an array of entity refs');
  const seen = new Uint8Array(world.capacity);
  // An index loop, not forEach: a hole of a sparse array must fail as a missing ref.
  for (let k = 0; k < units.length; k++) {
    const ref = units[k];
    validateRef(world, ref, `intent.units[${k}]`);
    if (seen[ref.id] === 1) throw new Error(`intent.units lists entity ${ref.id} twice`);
    seen[ref.id] = 1;
  }
}

function validateRef(world: World, ref: EntityRef, label: string): void {
  if (typeof ref !== 'object' || ref === null) throw new Error(`${label} must be an entity ref { id, serial }`);
  requireInteger(ref.id, 0, world.capacity - 1, `${label}.id`);
  requireInteger(ref.serial, 1, UINT32_MAX, `${label}.serial`);
}

function requireInteger(value: unknown, min: number, max: number, label: string): void {
  if (typeof value !== 'number' || !Number.isInteger(value) || value < min || value > max) {
    throw new Error(`${label} must be an integer in [${min}, ${max}], got ${String(value)}`);
  }
}
