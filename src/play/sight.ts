// What one player sees: the fog of war, the entities that are drawn and the structures it
// knows of (play-spec section 8). The fog and the remembered structures are the simulation's
// vision (src/sim/vision.ts), carried by the snapshot: one computation for the picture and the
// rules. With viewer null everything is in view.

import { FP_ONE, STATE_ATTACKING, type UnitTypeDef } from '../sim/index.ts';
import { MEMORY_FIELDS, type EntityRef, type Snapshot } from './protocol.ts';
import { VISION_UNSEEN, VISION_VISIBLE, type SeenStructure, type Sight } from './types.ts';

const HALF_TILE = FP_ONE >> 1;
/** Above any serial (a Uint32), so that `id * SERIAL_SPAN + serial` names one entity across slot reuse. */
const SERIAL_SPAN = 2 ** 32;

type MapSize = { width: number; height: number };

function entityKey(ref: EntityRef): number {
  return ref.id * SERIAL_SPAN + ref.serial;
}

function checkMapSize(map: MapSize): void {
  for (const side of [map.width, map.height]) {
    if (!Number.isInteger(side) || side < 1) throw new Error(`sight: map sides must be positive integers, got ${map.width} x ${map.height}`);
  }
}

function checkViewer(viewer: number | null): void {
  if (viewer !== null && (!Number.isInteger(viewer) || viewer < 0)) {
    throw new Error(`sight: viewer must be null or a player index, got ${viewer}`);
  }
}

export function createSight(map: MapSize, unitTypes: readonly UnitTypeDef[], viewer: number | null): Sight {
  checkMapSize(map);
  checkViewer(viewer);
  const { width, height } = map;
  const tiles = new Uint8Array(width * height).fill(viewer === null ? VISION_VISIBLE : VISION_UNSEEN);
  let drawnBuffer = new Uint8Array(256);
  let drawn = drawnBuffer.subarray(0, 0);
  let structures: SeenStructure[] = [];
  const drawnNow = new Set<number>();

  function typeOf(snapshot: Snapshot, row: number): UnitTypeDef {
    const typeIndex = snapshot.typeIndex[row];
    const unitType = unitTypes[typeIndex];
    if (unitType === undefined) throw new Error(`sight: row ${row} has unknown type index ${typeIndex}`);
    return unitType;
  }

  function footprintOf(typeIndex: number): number {
    const footprint = unitTypes[typeIndex]?.structure?.footprint;
    if (footprint === undefined) throw new Error(`sight: type index ${typeIndex} is not a structure type`);
    return footprint;
  }

  /** Tile coordinate of a fixed-point position on one axis. */
  function tileOf(fixed: number, side: number, what: string): number {
    const tile = Math.floor(fixed / FP_ONE);
    if (tile < 0 || tile >= side) throw new Error(`sight: ${what} position ${fixed} is outside the map`);
    return tile;
  }

  /** Copies the viewer's tiles from the simulation's vision. */
  function updateTiles(snapshot: Snapshot, player: number): void {
    const area = width * height;
    const players = snapshot.credits.length;
    if (snapshot.vision.length !== players * area) {
      throw new Error(`sight: the snapshot has ${snapshot.vision.length} vision entries, a ${width} x ${height} map of ${players} players needs ${players * area}`);
    }
    tiles.set(snapshot.vision.subarray(player * area, (player + 1) * area));
  }

  function footprintCorner(x: number, y: number, footprint: number, what: string): { tileX: number; tileY: number } {
    const tileX = (x - footprint * HALF_TILE) / FP_ONE;
    const tileY = (y - footprint * HALF_TILE) / FP_ONE;
    if (!Number.isInteger(tileX) || !Number.isInteger(tileY)) {
      throw new Error(`sight: ${what} is not centred on its footprint`);
    }
    return { tileX, tileY };
  }

  function anyTileInView(tileX: number, tileY: number, footprint: number): boolean {
    for (let y = Math.max(0, tileY); y < Math.min(height, tileY + footprint); y++) {
      for (let x = Math.max(0, tileX); x < Math.min(width, tileX + footprint); x++) {
        if (tiles[y * width + x] === VISION_VISIBLE) return true;
      }
    }
    return false;
  }

  /**
   * A unit that attacks one of the player's entities is drawn even under the fog, so that the
   * player sees what hits it. Its tile stays as it is.
   */
  function attacksPlayer(snapshot: Snapshot, row: number, player: number): boolean {
    if (snapshot.state[row] !== STATE_ATTACKING) return false;
    const target = snapshot.targetRow[row];
    if (target === -1) return false;
    if (target < 0 || target >= snapshot.count) {
      throw new Error(`sight: row ${row} has target row ${target}, the snapshot has ${snapshot.count} rows`);
    }
    return snapshot.owner[target] === player;
  }

  function isDrawn(snapshot: Snapshot, row: number, player: number): boolean {
    if (snapshot.owner[row] === player) return true;
    const footprint = typeOf(snapshot, row).structure?.footprint;
    if (footprint === undefined) {
      const tileX = tileOf(snapshot.x[row], width, 'unit');
      const tileY = tileOf(snapshot.y[row], height, 'unit');
      return tiles[tileY * width + tileX] === VISION_VISIBLE || attacksPlayer(snapshot, row, player);
    }
    const { tileX, tileY } = footprintCorner(snapshot.x[row], snapshot.y[row], footprint, `structure at row ${row}`);
    return anyTileInView(tileX, tileY, footprint);
  }

  function seenStructure(snapshot: Snapshot, row: number, footprint: number): SeenStructure {
    return {
      ref: { id: snapshot.id[row], serial: snapshot.serial[row] },
      typeIndex: snapshot.typeIndex[row],
      owner: snapshot.owner[row],
      ...footprintCorner(snapshot.x[row], snapshot.y[row], footprint, `structure at row ${row}`),
      hp: snapshot.hp[row],
      constructionLeft: snapshot.constructionLeft[row],
      current: true,
      row,
    };
  }

  /** Entry `k` of snapshot.memory as a structure that is not drawn now. */
  function rememberedStructure(memory: Int32Array, k: number): SeenStructure {
    const at = k * MEMORY_FIELDS;
    const typeIndex = memory[at + 3];
    return {
      ref: { id: memory[at + 1], serial: memory[at + 2] },
      typeIndex,
      owner: memory[at + 4],
      ...footprintCorner(memory[at + 5], memory[at + 6], footprintOf(typeIndex), `remembered structure ${k}`),
      hp: memory[at + 7],
      constructionLeft: memory[at + 8],
      current: false,
      row: -1,
    };
  }

  function resizeDrawn(count: number): void {
    if (count > drawnBuffer.length) drawnBuffer = new Uint8Array(Math.max(count, drawnBuffer.length * 2));
    drawn = drawnBuffer.subarray(0, count);
  }

  function updateAsPlayer(snapshot: Snapshot, player: number): void {
    updateTiles(snapshot, player);
    drawnNow.clear();
    const list: SeenStructure[] = [];
    for (let row = 0; row < snapshot.count; row++) {
      const visible = isDrawn(snapshot, row, player);
      drawn[row] = visible ? 1 : 0;
      const footprint = typeOf(snapshot, row).structure?.footprint;
      if (!visible || footprint === undefined) continue;
      const seen = seenStructure(snapshot, row, footprint);
      list.push(seen);
      drawnNow.add(entityKey(seen.ref));
    }
    const { memory } = snapshot;
    if (memory.length % MEMORY_FIELDS !== 0) throw new Error(`sight: snapshot.memory has ${memory.length} numbers, not a multiple of ${MEMORY_FIELDS}`);
    for (let k = 0; k < memory.length / MEMORY_FIELDS; k++) {
      if (memory[k * MEMORY_FIELDS] !== player) continue;
      const remembered = rememberedStructure(memory, k);
      if (!drawnNow.has(entityKey(remembered.ref))) list.push(remembered);
    }
    list.sort((a, b) => entityKey(a.ref) - entityKey(b.ref));
    structures = list;
  }

  function updateAsSpectator(snapshot: Snapshot): void {
    drawn.fill(1);
    const list: SeenStructure[] = [];
    for (let row = 0; row < snapshot.count; row++) {
      const footprint = typeOf(snapshot, row).structure?.footprint;
      if (footprint !== undefined) list.push(seenStructure(snapshot, row, footprint));
    }
    structures = list;
  }

  return {
    viewer,
    tiles,
    get drawn() {
      return drawn;
    },
    get structures() {
      return structures;
    },
    update(snapshot) {
      if (viewer !== null && viewer >= snapshot.credits.length) {
        throw new Error(`sight: viewer ${viewer} is not a player of the snapshot (${snapshot.credits.length} players)`);
      }
      resizeDrawn(snapshot.count);
      if (viewer === null) updateAsSpectator(snapshot);
      else updateAsPlayer(snapshot, viewer);
    },
    isVisible(x, z) {
      if (!Number.isFinite(x) || !Number.isFinite(z)) throw new Error(`sight: isVisible needs a finite point, got (${x}, ${z})`);
      if (x < 0 || z < 0 || x >= width || z >= height) return false;
      return tiles[Math.floor(z) * width + Math.floor(x)] === VISION_VISIBLE;
    },
  };
}
