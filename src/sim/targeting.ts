// Target acquisition (tick step 6).
import { ACQUIRE_INTERVAL, AIR_DOCKED, AIR_RETURNING, GUARD_RADIUS, NO_ENTITY, ORDER_ATTACK, ORDER_GROUND, ORDER_GUARD, ORDER_HOLD, ORDER_MOVE } from './constants.ts';
import { tooClose } from './combat.ts';
import { distSq } from './intmath.ts';
import { updateAttack } from './orders.ts';
import { firstColumn, firstRow, lastColumn, lastRow } from './spatial.ts';
import { isPoweredDown } from './power.ts';
import { smokeHides } from './powers.ts';
import { seesUnitNow } from './vision.ts';
import { rangeOf, sightOf } from './upgrades.ts';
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
 * construction does nothing. An indirect weapon (milestone-1 section 3.2) reaches instead as far
 * as its range, at what its owner sees now; it drops a target its owner no longer sees, and
 * a target inside its minimum range. A powered structure without power (section 3.1) drops its target.
 * Aircraft (section 3.5): a docked or returning jet, and a bomber (it bombs only on a run), hold no
 * target; a docked jet is inside its building and cannot be a target.
 * Orders: an attack order keeps its own target (orders.ts updateAttack); an attack-ground order has
 * none; hold position reaches only as far as its weapon range; a guard takes and keeps only enemies
 * within GUARD_RADIUS of its point. An entity inside an enemy smoke (section 3.4) cannot be targeted from outside it.
 */
export function acquireTargets(state: WorldState): void {
  const { alive, typeIndex, order, target, ignoredTarget, constructionLeft, x, y, types, tick } = state;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1 || order[i] === ORDER_MOVE || order[i] === ORDER_GROUND || constructionLeft[i] > 0) continue;
    if (order[i] === ORDER_ATTACK) {
      updateAttack(state, i);
      continue;
    }
    const type = typeIndex[i];
    if (types.hasWeapon[type] !== 1) continue;
    if (isPoweredDown(state, i) || !mayAcquire(state, i, type)) {
      setTarget(state, i, NO_ENTITY);
      continue;
    }
    const sight = acquireReach(state, i);
    const ignored = ignoredTarget[i];
    if (ignored !== NO_ENTITY && distSq(x[i], y[i], x[ignored], y[ignored]) > reachSq(state, sight, ignored)) {
      ignoredTarget[i] = NO_ENTITY;
    }
    const current = target[i];
    if (current !== NO_ENTITY) {
      if (canKeep(state, i, type, current, sight)) continue;
      setTarget(state, i, NO_ENTITY);
    }
    if ((i + tick) % ACQUIRE_INTERVAL === 0) setTarget(state, i, nearestEnemy(state, i));
  }
}

/** A jet holds a target only while flying, and a bomber never: its bombs fall on a run. */
function mayAcquire(state: WorldState, i: number, type: number): boolean {
  const air = state.airState[i];
  return air !== AIR_DOCKED && air !== AIR_RETURNING && state.types.runSpacing[type] === 0;
}

/** How far entity i looks for targets: its weapon range when indirect or holding position, else its sight (both with upgrades). */
function acquireReach(state: WorldState, i: number): number {
  return state.types.indirect[state.typeIndex[i]] === 1 || state.order[i] === ORDER_HOLD ? rangeOf(state, i) : sightOf(state, i);
}

/** Entity j is outside the guard radius of unit i's guard order (false without one). */
function outsideGuard(state: WorldState, i: number, j: number): boolean {
  return state.order[i] === ORDER_GUARD && distSq(state.goalX[i], state.goalY[i], state.x[j], state.y[j]) > GUARD_RADIUS * GUARD_RADIUS;
}

/** A target stays while within reach, outside the minimum range, within a guard's radius and, for an indirect weapon, seen by the owner now. */
function canKeep(state: WorldState, i: number, type: number, j: number, reach: number): boolean {
  if (state.airState[j] === AIR_DOCKED) return false;
  const d = distSq(state.x[i], state.y[i], state.x[j], state.y[j]);
  if (d > reachSq(state, reach, j) || tooClose(state, type, j, d) || outsideGuard(state, i, j) || smokeHides(state, i, j)) return false;
  return state.types.indirect[type] !== 1 || seesUnitNow(state, state.owner[i], j);
}

/**
 * The nearest live enemy of `i` (centre distance) within sight (an indirect weapon: within range,
 * seen by its owner now, and not inside its minimum range), measured to the edge of a
 * structure, whose armor class the weapon's target mask allows; ties go to the lower index. The target the unit gave up chasing is skipped
 * unless it is inside weapon range. Scans only the layers of other teams in the acquisition
 * grid, far enough to see the edge of the largest structure.
 */
function nearestEnemy(state: WorldState, i: number): number {
  const { acquisitionGrid: grid, owner, x, y, types, typeIndex } = state;
  const { bucketStart, entities, columns, cells, layers, layerOf } = grid;
  const type = typeIndex[i];
  const sight = acquireReach(state, i);
  const range = rangeOf(state, i);
  const targets = types.targets[type];
  const indirect = types.indirect[type] === 1;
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
          if (((targets >> types.armorClass[typeIndex[j]]) & 1) === 0 || state.airState[j] === AIR_DOCKED) continue;
          if (j === ignored && d > reachSq(state, range, j)) continue;
          if (tooClose(state, type, j, d)) continue;
          if (indirect && !seesUnitNow(state, owner[i], j)) continue;
          if (outsideGuard(state, i, j) || smokeHides(state, i, j)) continue;
          best = j;
          bestDistSq = d;
        }
      }
    }
  }
  return best;
}
