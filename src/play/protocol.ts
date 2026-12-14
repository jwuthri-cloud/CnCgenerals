// Messages between the match page and its worker, the snapshot the worker sends after a tick,
// and the replay file (contract: docs/spike/play-spec.md, sections 6 and 7).
// Types and constants only: this file runs nothing.

import type { AnyCommand, BuildRefusal } from '../sim/index.ts';
import type { MatchResult } from '../match/match.ts';

/** The replay stores a world hash after every HASH_INTERVAL_TICKS ticks. */
export const HASH_INTERVAL_TICKS = 300;
/** Tick limit of a match on the page: 2 hours of game time. */
export const PLAY_MAX_TICKS = 216_000;
export const REPLAY_FORMAT = 1;

/** Game speed as a multiple of 30 ticks per second; 'max' runs as fast as the worker can. */
export type Speed = 1 | 2 | 4 | 8 | 'max';
export const SPEEDS: readonly Speed[] = [1, 2, 4, 8, 'max'];

/**
 * An entity across slot reuse. `id` is the entity index of the simulation; `serial` counts the
 * entities that have used that index (the first one has serial 1).
 */
export type EntityRef = { id: number; serial: number };

/** What the human player asks for. The session turns it into a command of the simulation. */
export type PlayerIntent =
  | { type: 'move' | 'attackMove'; units: readonly EntityRef[]; x: number; y: number } // x, y: fixed point
  | { type: 'stop'; units: readonly EntityRef[] }
  | { type: 'build'; typeIndex: number; tileX: number; tileY: number } // top-left tile of the footprint
  | { type: 'train'; structure: EntityRef; typeIndex: number }
  | { type: 'cancel'; structure: EntityRef; slot: number } // slot: index into the structure's queue
  | { type: 'capture'; units: readonly EntityRef[]; point: number } // point: index into Snapshot.points
  | { type: 'rally'; structure: EntityRef; x: number; y: number } // x, y: fixed point
  | { type: 'fire'; structure: EntityRef; x: number; y: number } // a superweapon at a fixed-point point
  | { type: 'attack'; units: readonly EntityRef[]; target: EntityRef } // an own target is a force-fire
  | { type: 'hold'; units: readonly EntityRef[] }
  | { type: 'buyPower'; power: number } // power: index into the match's powers (section 3.4)
  | { type: 'cast'; power: number; x: number; y: number; units: readonly EntityRef[] } // x, y: fixed point (0 when unaimed)
  | { type: 'guard' | 'patrol' | 'attackGround'; units: readonly EntityRef[]; x: number; y: number } // x, y: fixed point
  /**
   * A shift-queued order: order WAYPOINT_MOVE or WAYPOINT_ATTACK_MOVE to (x, y) (target null, point -1);
   * WAYPOINT_ATTACK of `target` (x = y = 0, point -1); WAYPOINT_CAPTURE of `point` (x = y = 0, target null).
   */
  | { type: 'waypoint'; units: readonly EntityRef[]; order: number; x: number; y: number; target: EntityRef | null; point: number };

/**
 * The world after a tick, for the page. Row r of every per-entity array describes one live
 * entity; rows are in ascending entity index. Positions are fixed point (1 tile = 1024).
 */
export type Snapshot = {
  /** world.tick: the number of ticks done. */
  tick: number;
  /** The match is over; no later snapshot follows. */
  over: boolean;
  /** Live entities = length of every per-entity array. */
  count: number;
  id: Uint16Array;
  serial: Uint32Array;
  typeIndex: Uint8Array;
  owner: Uint8Array;
  /** STATE_IDLE, STATE_MOVING or STATE_ATTACKING of the simulation. */
  state: Uint8Array;
  x: Int32Array;
  y: Int32Array;
  /** 0..1023; 0 points to +x, 256 to +y. */
  facing: Uint16Array;
  hp: Int32Array;
  /** Row of the entity's target in this snapshot, or -1. */
  targetRow: Int32Array;
  /** Ticks until a structure is complete; 0 = complete or not a structure. */
  constructionLeft: Int32Array;
  /** Credits a harvester carries. */
  cargo: Int32Array;
  /** Entries in the production queue of a structure. */
  queueLength: Uint8Array;
  /**
   * QUEUE_LIMIT type indices per row (QUEUE_LIMIT of src/sim/index.ts), first entry first; entries past
   * queueLength are 0. An entry of types + u researches upgrade u of the match data (section 3.3).
   */
  queueTypes: Uint8Array;
  /** Ticks left of the first queue entry; 0 with a non-empty queue: it waits for a free exit tile. */
  queueTicksLeft: Int32Array;
  /** Per player. */
  credits: Int32Array;
  rejected: Int32Array;
  defeated: Uint8Array;
  /** Credits left per resource node, in the order of the map file. */
  resourceAmount: Int32Array;
  /**
   * What each type costs each player now (production learning included): player p's costs start at
   * p * types. Left out of hand-made snapshots; then the HUD shows the list price.
   */
  unitCosts?: Int32Array;
  /**
   * Research of each upgrade of the match data by each player (RESEARCH_NONE, RESEARCH_QUEUED or
   * RESEARCH_DONE of src/sim/upgrades.ts): player p's start at p * upgrades. Left out of hand-made
   * snapshots; then nothing is researched.
   */
  upgrades?: Uint8Array;
  /** Max hit points of each row with its owner's upgrades. Left out of hand-made snapshots; then the type's. */
  maxHp?: Int32Array;
  /** Veterancy level of each row: 0, or 1 to 3 (Seasoned, Proven, Ace). Left out of hand-made snapshots; then 0. */
  level?: Int32Array;
  /**
   * The rally point of each row, 2 numbers each: x, y fixed point; x is NO_RALLY (-1) for a row
   * without one. Left out of hand-made snapshots; then no row has one.
   */
  rally?: Int32Array;
  /**
   * The orders of each row, PATH_FIELDS numbers each: the number of steps n (0 to PATH_STEPS), then n
   * steps of kind, x, y (fixed point): the current order first, then the queued ones. Kinds: the
   * ORDER_* codes of src/sim/index.ts (1 move, 2 attack-move, 3 attack: at the target's position,
   * 4 hold: at the unit, 5 guard, 6 patrol: its goal, then its other end, 7 attack ground) and
   * PATH_CAPTURE. Left out of hand-made snapshots; then no row has orders.
   */
  path?: Int32Array;
  /**
   * Aircraft (milestone-1 section 3.5), per row: the jet state (AIR_NONE 0, AIR_FLYING 1, AIR_RETURNING 2,
   * AIR_DOCKED 3 of src/sim/constants.ts), and for an air building its free pads (0 for other rows).
   * Left out of hand-made snapshots; then every row is 0.
   */
  air?: Uint8Array;
  freePads?: Uint8Array;
  /**
   * Vision of the simulation (src/sim/vision.ts): per player, width * height codes VISION_UNSEEN,
   * VISION_REMEMBERED or VISION_SEEN, row-major; player p's tiles start at p * width * height.
   */
  vision: Uint8Array;
  /**
   * The enemy structures each player knows of, MEMORY_FIELDS numbers each: player, entity id,
   * serial, type index, owner, x, y (fixed-point centre), hit points, construction ticks left;
   * by player, then in the order of the simulation.
   */
  memory: Int32Array;
  /**
   * Power per player (src/sim/power.ts), POWER_FIELDS numbers each: supply, demand, level, effective
   * level (POWER_NORMAL, POWER_SHORT, POWER_BLACKOUT), grace ticks left, speed percent, switched off (0 or 1).
   */
  power: Int32Array;
  /**
   * Capture points (src/sim/capture.ts), POINT_FIELDS numbers each, in the order of the map file:
   * kind (POINT_PUMP, POINT_RADAR), tileX, tileY, owner (-1 = neutral), capture ticks so far,
   * ticks the capture needs (0 while nobody captures), captor player (-1 = none).
   */
  points: Int32Array;
  /**
   * Superweapons (src/sim/superweapons.ts), public to every player: SUPERWEAPON_FIELDS numbers per
   * live superweapon structure, by entity index: entity id, owner, type index, charge ticks left
   * (0 = ready), paused (1 while complete, charging and its owner's power is off), construction
   * ticks left. Left out of hand-made snapshots; then there are none.
   */
  superweapons?: Int32Array;
  /**
   * The superweapon uses under way, in firing order, STRIKE_FIELDS numbers each: owner, type index
   * of the superweapon, target x, y (fixed point), ticks to the next shot (the first ends the
   * warning), shots left. Left out of hand-made snapshots; then there are none.
   */
  strikes?: Int32Array;
  /** The match option `superweapons` is off: no superweapon can be built. Left out = on. */
  superweaponsOff?: boolean;
  /**
   * Player rank (src/sim/powers.ts, section 3.4), RANK_FIELDS numbers per player: merit, rank (1 up),
   * command points not spent. Left out of hand-made snapshots; then every player is rank 1.
   */
  ranks?: Int32Array;
  /**
   * Rank powers, POWER_STATE_FIELDS numbers per player and power (at (player * powers + power) *
   * POWER_STATE_FIELDS): owned (0 or 1), cooldown ticks left (0 = ready). Left out: none owned.
   */
  powers?: Int32Array;
  /** Per player and boost stat (BOOST_* of the simulation): ticks left of the boost; 0 = off. */
  boosts?: Int32Array;
  /**
   * The power effects at a point under way (strikes before they land, jam, smoke and heal areas),
   * public to every player, ZONE_FIELDS numbers each: caster, power, x, y (fixed point), ticks to
   * the end (a strike: to its landing), ticks since the cast.
   */
  zones?: Int32Array;
};

/** Numbers per player of Snapshot.ranks. */
export const RANK_FIELDS = 3;
/** Numbers per player and power of Snapshot.powers. */
export const POWER_STATE_FIELDS = 2;
/** Numbers per effect of Snapshot.zones. */
export const ZONE_FIELDS = 6;

/** Steps per row of Snapshot.path: the current order and WAYPOINT_LIMIT queued ones. */
export const PATH_STEPS = 9;
/** Numbers per row of Snapshot.path. */
export const PATH_FIELDS = 1 + 3 * PATH_STEPS;
/** A path step to capture a point (after the ORDER_* kinds). */
export const PATH_CAPTURE = 8;

/** Numbers per entry of Snapshot.memory. */
export const MEMORY_FIELDS = 9;
/** Numbers per player of Snapshot.power. */
export const POWER_FIELDS = 7;
/** Numbers per point of Snapshot.points. */
export const POINT_FIELDS = 7;
/** Numbers per superweapon of Snapshot.superweapons. */
export const SUPERWEAPON_FIELDS = 6;
/** Numbers per use of Snapshot.strikes. */
export const STRIKE_FIELDS = 6;

/** Page to worker. */
export type PlayRequest =
  | { kind: 'start'; seed: number; mapJson: unknown; humanPlayer: number | null; speed: Speed; resourcePercent?: number; superweapons?: boolean }
  | { kind: 'intent'; intent: PlayerIntent }
  | { kind: 'speed'; speed: Speed }
  | { kind: 'pause'; paused: boolean }
  /** Would a build of this type at this tile pass its checks now? Answered by a 'probe' event with the same request number. */
  | { kind: 'probe'; request: number; typeIndex: number; tileX: number; tileY: number }
  /** Asks for the replay up to now. Answered by a 'replay' event. */
  | { kind: 'saveReplay' };

/** Worker to page. */
export type PlayEvent =
  | { kind: 'snapshot'; snapshot: Snapshot }
  | { kind: 'probe'; request: number; refusal: BuildRefusal | null }
  | { kind: 'replay'; replay: ReplayFile }
  /** Sent once, after the last snapshot and before the final 'replay' event. */
  | { kind: 'ended'; result: MatchResult }
  /** The worker stopped. */
  | { kind: 'error'; message: string };

/**
 * Everything needed to run a match again: the seed, the map's identity and the human player's
 * commands. The hashes let a second run prove that it is the same match.
 */
export type ReplayFile = {
  format: typeof REPLAY_FORMAT;
  seed: number;
  mapName: string;
  /** SHA-256 of the map's source files, copied from map.json: the replay runs only on that map. */
  mapSources: Record<string, string>;
  humanPlayer: number | null;
  /** The human player's commands as scheduled, in the order they were submitted; seq = position in this list. */
  commands: AnyCommand[];
  /** world.tick when the replay was taken. */
  endTick: number;
  /** hashWorld at ticks 300, 600, ... up to endTick. */
  hashes: number[];
  /** hashWorld at endTick. */
  finalHash: number;
  /** The result when the match was over at endTick, else null. */
  result: MatchResult | null;
};
