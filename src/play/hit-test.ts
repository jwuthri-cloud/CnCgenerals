// What is under a pixel, and which own units a screen box holds (play-spec section 8, "Hit test").

import type { UnitTypeDef } from '../sim/index.ts';
import type { Snapshot } from './protocol.ts';
import type { Hit, HitTester, MatchView, ScreenMapper, Sight } from './types.ts';
import { toWorld } from './convert.ts';

/** A unit is picked at this height above the ground, near the middle of its body. */
const PICK_HEIGHT = 0.6;
const PICK_RADIUS_PX = 16;

export type HitTesterDeps = {
  view: MatchView;
  sight: Sight;
  mapper: ScreenMapper;
  unitTypes: readonly UnitTypeDef[];
  viewer: number | null;
};

export function createHitTester(deps: HitTesterDeps): HitTester {
  const { view, sight, mapper, unitTypes, viewer } = deps;

  function typeOf(snapshot: Snapshot, row: number): UnitTypeDef {
    const unitType = unitTypes[snapshot.typeIndex[row]];
    if (unitType === undefined) throw new Error(`hit test: row ${row} has unknown type index ${snapshot.typeIndex[row]}`);
    return unitType;
  }

  /** The latest snapshot, which the sight must describe. */
  function latestSnapshot(): Snapshot | null {
    const snapshot = view.latest;
    if (snapshot !== null && sight.drawn.length !== snapshot.count) {
      throw new Error(`hit test: the sight has ${sight.drawn.length} rows but the latest snapshot has ${snapshot.count}; update the sight after each push`);
    }
    return snapshot;
  }

  /** Screen pixel of the unit at `row`, at its latest position. */
  function projectUnit(snapshot: Snapshot, row: number): { x: number; y: number } | null {
    const x = toWorld(snapshot.x[row]);
    const z = toWorld(snapshot.y[row]);
    return mapper.project(x, mapper.heightAt(x, z) + PICK_HEIGHT, z);
  }

  function nearestUnit(snapshot: Snapshot, clientX: number, clientY: number): number {
    let best = -1;
    let bestSquared = PICK_RADIUS_PX * PICK_RADIUS_PX;
    for (let row = 0; row < snapshot.count; row++) {
      if (sight.drawn[row] !== 1 || typeOf(snapshot, row).structure !== undefined) continue;
      const pixel = projectUnit(snapshot, row);
      if (pixel === null) continue;
      const squared = (pixel.x - clientX) ** 2 + (pixel.y - clientY) ** 2;
      if (squared < bestSquared || (best < 0 && squared === bestSquared)) {
        best = row;
        bestSquared = squared;
      }
    }
    return best;
  }

  function structureAt(x: number, z: number): number {
    for (const seen of sight.structures) {
      if (!seen.current) continue;
      const footprint = unitTypes[seen.typeIndex]?.structure?.footprint;
      if (footprint === undefined) throw new Error(`hit test: seen structure of type index ${seen.typeIndex} is not a structure type`);
      if (x >= seen.tileX && x < seen.tileX + footprint && z >= seen.tileY && z < seen.tileY + footprint) return seen.row;
    }
    return -1;
  }

  return {
    hitAt(clientX, clientY): Hit {
      const snapshot = latestSnapshot();
      if (snapshot !== null) {
        const unit = nearestUnit(snapshot, clientX, clientY);
        if (unit >= 0) return { kind: 'entity', row: unit };
      }
      const point = mapper.groundAt(clientX, clientY);
      if (point === null) return { kind: 'none' };
      const structure = snapshot === null ? -1 : structureAt(point.x, point.z);
      if (structure >= 0) return { kind: 'entity', row: structure };
      return { kind: 'ground', x: point.x, z: point.z };
    },
    /** The corners may come in any order (a drag can go up or left). */
    unitsInBox(left, top, right, bottom) {
      const snapshot = latestSnapshot();
      if (viewer === null || snapshot === null) return [];
      const minX = Math.min(left, right);
      const maxX = Math.max(left, right);
      const minY = Math.min(top, bottom);
      const maxY = Math.max(top, bottom);
      const rows: number[] = [];
      for (let row = 0; row < snapshot.count; row++) {
        if (snapshot.owner[row] !== viewer || typeOf(snapshot, row).structure !== undefined) continue;
        const pixel = projectUnit(snapshot, row);
        if (pixel !== null && pixel.x >= minX && pixel.x <= maxX && pixel.y >= minY && pixel.y <= maxY) rows.push(row);
      }
      return rows;
    },
  };
}
