// Hand-made snapshots for the page-logic tests: a short list of entities fills every array of
// the Snapshot type (src/play/protocol.ts). No dependency on the session or the simulation.
import { FP_ONE, QUEUE_LIMIT, STATE_IDLE } from '../../src/sim/index.ts';
import type { Snapshot } from '../../src/play/protocol.ts';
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
};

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
