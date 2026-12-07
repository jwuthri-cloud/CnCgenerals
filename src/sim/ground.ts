// Blocked tiles (match contract, section 4.1): the map's impassable tiles plus the tiles that
// live structures cover. state.ground.passable holds the result (1 = units may enter).
import { FP_SHIFT, NO_FIELD } from './constants.ts';
import { rebuildFieldsInUse, updateStepMask } from './flowfield.ts';
import { clearOrder } from './world.ts';
import type { WorldState } from './world.ts';

/** Side of the square footprint of structure `i`, in tiles. */
export function footprintOf(state: WorldState, i: number): number {
  return state.types.footprint[state.typeIndex[i]];
}

/** Left tile column of the footprint of structure `i`, whose position is the footprint centre. */
export function footprintTileX(state: WorldState, i: number): number {
  return (state.x[i] - ((footprintOf(state, i) << FP_SHIFT) >> 1)) >> FP_SHIFT;
}

/** Top tile row of the footprint of structure `i`. */
export function footprintTileY(state: WorldState, i: number): number {
  return (state.y[i] - ((footprintOf(state, i) << FP_SHIFT) >> 1)) >> FP_SHIFT;
}

/** Blocks (covered = true) or frees the footprint of structure `i` and marks the ground as changed. */
export function setFootprintBlocked(state: WorldState, i: number, covered: boolean): void {
  const { ground, map } = state;
  const side = footprintOf(state, i);
  const tileX0 = footprintTileX(state, i);
  const tileY0 = footprintTileY(state, i);
  for (let ty = tileY0; ty < tileY0 + side; ty++) {
    for (let tx = tileX0; tx < tileX0 + side; tx++) {
      const tile = ty * map.width + tx;
      // A footprint only ever covers passable map tiles, so freeing restores the map value.
      ground.passable[tile] = covered ? 0 : map.passable[tile];
    }
  }
  updateStepMask(state.flow, ground, tileX0, tileY0, tileX0 + side - 1, tileY0 + side - 1);
  state.groundChanged = true;
}

/**
 * Section 4.1, after the blocked tiles changed: clears every order whose goal tile is now
 * blocked (the unit becomes idle), then rebuilds every flow field that an order still uses.
 */
export function applyGroundChange(state: WorldState): void {
  if (!state.groundChanged) return;
  state.groundChanged = false;
  const { alive, fieldSlot, flow, ground } = state;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1 || fieldSlot[i] === NO_FIELD) continue;
    if (ground.passable[flow.goalTiles[fieldSlot[i]]] !== 1) clearOrder(state, i);
  }
  rebuildFieldsInUse(flow);
}
