// Hand-made snapshots for the page-logic tests: a short list of entities fills every array of
// the Snapshot type (src/play/protocol.ts). No dependency on the session or the simulation.
import { MATCH_UNIT_TYPES } from '../../src/data/match-data.ts';
import { FP_ONE, QUEUE_LIMIT, STATE_IDLE, VISION_SEEN, VISION_UNSEEN } from '../../src/sim/index.ts';
import { MEMORY_FIELDS, POWER_FIELDS, type Snapshot } from '../../src/play/protocol.ts';
import type { MapRender } from '../../src/play/types.ts';

export type EntitySpec = {
  id: number;
  serial?: number; // default 1
  typeIndex: number;
  owner: number;
  x: number; // fixed point
  y: number;
  state?: number; // default STATE_IDLE
  facing?: number;
  hp?: number; // default 100
  targetRow?: number; // default -1
  constructionLeft?: number;
  cargo?: number;
  queue?: readonly number[]; // type indices, first entry first
  queueTicksLeft?: number;
};

export type SnapshotSpec = {
  tick?: number;
  over?: boolean;
  /** In ascending id. */
  entities?: readonly EntitySpec[];
  /** Per player; the number of players is the length of `credits` (default 2 players with 0 credits). */
  credits?: readonly number[];
  rejected?: readonly number[];
  defeated?: readonly number[];
  resourceAmount?: readonly number[];
  /** The map of the vision; default 40 x 40. */
  map?: { width: number; height: number };
  /**
   * Vision codes per player (width * height each, row-major). Default: what the entities see
   * now, by the rule of src/sim/vision.ts (units and complete structures of the match types;
   * a structure sees from its edge). No tile is remembered.
   */
  vision?: readonly (readonly number[])[];
  /** Remembered enemy structures (Snapshot.memory); default none. */
  memory?: readonly MemorySpec[];
  /** Snapshot.power, POWER_FIELDS numbers per player; default all 0 (normal, no grid). */
  power?: readonly number[];
  points?: readonly number[];
};

export type MemorySpec = { player: number; id: number; serial?: number; typeIndex: number; owner: number; x: number; y: number; hp?: number; constructionLeft?: number };

export const DEFAULT_SNAPSHOT_MAP = { width: 40, height: 40 };

/** Fixed-point centre of a tile on one axis. */
export function tileCentre(tile: number): number {
  return tile * FP_ONE + (FP_ONE >> 1);
}

/** Fixed-point centre of a footprint whose first tile on this axis is `tile`. */
export function footprintCentre(tile: number, footprint: number): number {
  return tile * FP_ONE + footprint * (FP_ONE >> 1);
}

/** A world position in tiles, as fixed point. */
export function fixed(world: number): number {
  return Math.round(world * FP_ONE);
}

function perPlayer(values: readonly number[] | undefined, players: number, name: string): number[] {
  if (values === undefined) return new Array<number>(players).fill(0);
  if (values.length !== players) throw new Error(`makeSnapshot: ${name} needs ${players} entries, got ${values.length}`);
  return [...values];
}

/** What the entities of each player see now, as src/sim/vision.ts reveals it. */
function seenNow(entities: readonly EntitySpec[], players: number, width: number, height: number): Uint8Array {
  const vision = new Uint8Array(players * width * height).fill(VISION_UNSEEN);
  for (const e of entities) {
    const type = MATCH_UNIT_TYPES[e.typeIndex];
    if (type === undefined || e.owner >= players) continue;
    if (type.structure !== undefined && (e.constructionLeft ?? 0) !== 0) continue;
    const reach = type.sight + (type.structure === undefined ? 0 : type.radius);
    for (let tileY = 0; tileY < height; tileY++) {
      for (let tileX = 0; tileX < width; tileX++) {
        const dx = tileX * FP_ONE + (FP_ONE >> 1) - e.x;
        const dy = tileY * FP_ONE + (FP_ONE >> 1) - e.y;
        if (dx * dx + dy * dy <= reach * reach) vision[e.owner * width * height + tileY * width + tileX] = VISION_SEEN;
      }
    }
  }
  return vision;
}

function visionOf(spec: SnapshotSpec, entities: readonly EntitySpec[], players: number): Uint8Array {
  const { width, height } = spec.map ?? DEFAULT_SNAPSHOT_MAP;
  if (spec.vision === undefined) return seenNow(entities, players, width, height);
  if (spec.vision.length !== players) throw new Error(`makeSnapshot: vision needs ${players} players, got ${spec.vision.length}`);
  for (const tiles of spec.vision) {
    if (tiles.length !== width * height) throw new Error(`makeSnapshot: vision needs ${width * height} tiles per player, got ${tiles.length}`);
  }
  return Uint8Array.from(spec.vision.flat());
}

function memoryOf(spec: SnapshotSpec): Int32Array {
  const memory = new Int32Array((spec.memory?.length ?? 0) * MEMORY_FIELDS);
  (spec.memory ?? []).forEach((m, k) => {
    memory.set([m.player, m.id, m.serial ?? 1, m.typeIndex, m.owner, m.x, m.y, m.hp ?? 100, m.constructionLeft ?? 0], k * MEMORY_FIELDS);
  });
  return memory;
}

export function makeSnapshot(spec: SnapshotSpec = {}): Snapshot {
  const entities = spec.entities ?? [];
  entities.forEach((entity, i) => {
    if (i > 0 && entity.id <= entities[i - 1].id) throw new Error(`makeSnapshot: entity ids must ascend, got ${entities[i - 1].id} then ${entity.id}`);
    if ((entity.queue?.length ?? 0) > QUEUE_LIMIT) throw new Error(`makeSnapshot: entity ${entity.id} has more than ${QUEUE_LIMIT} queue entries`);
  });
  const count = entities.length;
  const players = spec.credits?.length ?? 2;
  const queueTypes = new Uint8Array(count * QUEUE_LIMIT);
  entities.forEach((entity, row) => (entity.queue ?? []).forEach((typeIndex, slot) => (queueTypes[row * QUEUE_LIMIT + slot] = typeIndex)));
  const column = <T extends number>(read: (entity: EntitySpec) => T): T[] => entities.map(read);
  return {
    tick: spec.tick ?? 0,
    over: spec.over ?? false,
    count,
    id: Uint16Array.from(column((e) => e.id)),
    serial: Uint32Array.from(column((e) => e.serial ?? 1)),
    typeIndex: Uint8Array.from(column((e) => e.typeIndex)),
    owner: Uint8Array.from(column((e) => e.owner)),
    state: Uint8Array.from(column((e) => e.state ?? STATE_IDLE)),
    x: Int32Array.from(column((e) => e.x)),
    y: Int32Array.from(column((e) => e.y)),
    facing: Uint16Array.from(column((e) => e.facing ?? 0)),
    hp: Int32Array.from(column((e) => e.hp ?? 100)),
    targetRow: Int32Array.from(column((e) => e.targetRow ?? -1)),
    constructionLeft: Int32Array.from(column((e) => e.constructionLeft ?? 0)),
    cargo: Int32Array.from(column((e) => e.cargo ?? 0)),
    queueLength: Uint8Array.from(column((e) => e.queue?.length ?? 0)),
    queueTypes,
    queueTicksLeft: Int32Array.from(column((e) => e.queueTicksLeft ?? 0)),
    credits: Int32Array.from(perPlayer(spec.credits, players, 'credits')),
    rejected: Int32Array.from(perPlayer(spec.rejected, players, 'rejected')),
    defeated: Uint8Array.from(perPlayer(spec.defeated, players, 'defeated')),
    resourceAmount: Int32Array.from(spec.resourceAmount ?? []),
    vision: visionOf(spec, entities, players),
    memory: memoryOf(spec),
    power: Int32Array.from(spec.power ?? new Array<number>(players * POWER_FIELDS).fill(0)),
    points: Int32Array.from(spec.points ?? []),
  };
}

/** A map for the ground tests: the given tile heights, every tile passable, blend weights all grass. */
export function mapRender(width: number, height: number, heights: readonly number[], waterLevel = 0): MapRender {
  const blend = new Uint8Array(width * height * 4);
  for (let tile = 0; tile < width * height; tile++) {
    blend[tile * 4] = 255;
    blend[tile * 4 + 3] = 255;
  }
  return {
    width,
    height,
    heights: Uint8Array.from(heights),
    blend,
    passable: new Uint8Array(width * height).fill(1),
    waterLevel,
  };
}
