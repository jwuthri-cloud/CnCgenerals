// A UnitFeed view that holds only what one player can see: all of the player's own units, then the enemy units
// inside the fog-of-war vision. The unit parts draw from this view, so enemies outside vision are hidden
// (docs/spike/render-spec.md, section 5 "Fog of war").
//
// Own units come first and keep their relative order, so their indices in the view stay stable while enemies
// enter and leave vision; only enemy indices shift.
import type { UnitFeed } from './types.ts';

export type Vision = { isVisible(x: number, z: number): boolean };

export function createVisibleFeed(source: UnitFeed, viewer: number, vision: Vision): UnitFeed {
  const capacity = source.capacity;
  const view: UnitFeed = {
    capacity,
    count: 0,
    kind: new Uint8Array(capacity),
    owner: new Uint8Array(capacity),
    state: new Uint8Array(capacity),
    hp: new Uint8Array(capacity),
    prevX: new Float32Array(capacity),
    prevZ: new Float32Array(capacity),
    x: new Float32Array(capacity),
    z: new Float32Array(capacity),
    facing: new Float32Array(capacity),
    aim: new Float32Array(capacity),
    update(nowMs: number): number {
      const alpha = source.update(nowMs);
      let count = 0;
      for (let i = 0; i < source.count; i++) {
        if (source.owner[i] === viewer) copyUnit(i, count++);
      }
      for (let i = 0; i < source.count; i++) {
        // Vision is judged at the latest tick position, the same position the fog mask is built from.
        if (source.owner[i] !== viewer && vision.isVisible(source.x[i], source.z[i])) copyUnit(i, count++);
      }
      view.count = count;
      return alpha;
    },
  };

  function copyUnit(from: number, to: number): void {
    view.kind[to] = source.kind[from];
    view.owner[to] = source.owner[from];
    view.state[to] = source.state[from];
    view.hp[to] = source.hp[from];
    view.prevX[to] = source.prevX[from];
    view.prevZ[to] = source.prevZ[from];
    view.x[to] = source.x[from];
    view.z[to] = source.z[from];
    view.facing[to] = source.facing[from];
    view.aim[to] = source.aim[from];
  }

  return view;
}
