// Target acquisition (tick step 6).
import { ACQUIRE_INTERVAL, NO_ENTITY, ORDER_MOVE } from './constants.ts';
import { distSq } from './intmath.ts';
import { firstColumn, firstRow, lastColumn, lastRow } from './spatial.ts';
import { setTarget } from './world.ts';
import type { WorldState } from './world.ts';

/**
 * Squared reach of `distance` (sight or weapon range) toward entity `target`. For a structure
 * the reach is measured to its edge: the distance between centres may be larger by its radius.
 */
export function reachSq(state: WorldState, distance: number, target: number): number {
  const reach = distance + state.types.edgeRadius[state.typeIndex[target]];
  return reach * reach;
}

/**
 * Armed entities not on a move order drop a target that left their sight, forget an ignored
 * target that left their sight, and search on their staggered tick when they have no
 * target. Dead targets were already cleared in the death step. A structure under
 * construction does nothing.
 */
export function acquireTargets(state: WorldState): void {
  const { alive, typeIndex, order, target, ignoredTarget, constructionLeft, x, y, types, tick } = state;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1 || order[i] === ORDER_MOVE || constructionLeft[i] > 0) continue;
    const type = typeIndex[i];
    if (types.hasWeapon[type] !== 1) continue;
    const sight = types.sight[type];
    const ignored = ignoredTarget[i];
    if (ignored !== NO_ENTITY && distSq(x[i], y[i], x[ignored], y[ignored]) > reachSq(state, sight, ignored)) {
      ignoredTarget[i] = NO_ENTITY;
    }
    const current = target[i];
    if (current !== NO_ENTITY) {
      if (distSq(x[i], y[i], x[current], y[current]) <= reachSq(state, sight, current)) continue;
      setTarget(state, i, NO_ENTITY);
    }
    if ((i + tick) % ACQUIRE_INTERVAL === 0) setTarget(state, i, nearestEnemy(state, i));
  }
}

/**
 * The nearest live enemy of `i` (centre distance) within sight, measured to the edge of a
 * structure, whose armor class the weapon's target mask allows; ties go to the lower index. The target the unit gave up chasing is skipped
 * unless it is inside weapon range. Scans only the layers of other teams in the acquisition
 * grid, far enough to see the edge of the largest structure.
 */
function nearestEnemy(state: WorldState, i: number): number {
  const { acquisitionGrid: grid, owner, x, y, types, typeIndex } = state;
  const { bucketStart, entities, columns, cells, layers, layerOf } = grid;
  const type = typeIndex[i];
  const sight = types.sight[type];
  const range = types.range[type];
  const targets = types.targets[type];
  const ignored = state.ignoredTarget[i];
  const ownLayer = layerOf[owner[i]];
  const px = x[i];
  const py = y[i];
  let best = NO_ENTITY;
  let bestDistSq = 0;
  const searchReach = sight + types.maxEdgeRadius;
  const col0 = firstColumn(grid, px, searchReach);
  const col1 = lastColumn(grid, px, searchReach);
  const row0 = firstRow(grid, py, searchReach);
  const row1 = lastRow(grid, py, searchReach);
  for (let layer = 0; layer < layers; layer++) {
    if (layer === ownLayer) continue;
    for (let row = row0; row <= row1; row++) {
      for (let col = col0; col <= col1; col++) {
        const bucket = layer * cells + row * columns + col;
        for (let k = bucketStart[bucket]; k < bucketStart[bucket + 1]; k++) {
          const j = entities[k];
          const d = distSq(px, py, x[j], y[j]);
          if (best !== NO_ENTITY && (d > bestDistSq || (d === bestDistSq && j > best))) continue;
          if (d > reachSq(state, sight, j)) continue;
          if (((targets >> types.armorClass[typeIndex[j]]) & 1) === 0) continue;
          if (j === ignored && d > reachSq(state, range, j)) continue;
          best = j;
          bestDistSq = d;
        }
      }
    }
  }
  return best;
}
