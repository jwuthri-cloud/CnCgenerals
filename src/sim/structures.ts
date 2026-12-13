// Structures (match contract, sections 3, 4.2 and 4.4): placement, setup spawns, construction
// progress, and the free tiles around a footprint.
import { BUILD_RANGE, FP_SHIFT, INT32_MAX, NO_NODE, NO_TILE } from './constants.ts';
import { applyGroundChange, footprintOf, footprintTileX, footprintTileY, setFootprintBlocked } from './ground.ts';
import { distSq } from './intmath.ts';
import { axisTile, isFarPoint } from './symmetry.ts';
import type { World } from './types.ts';
import { requireInt } from './validate.ts';
import { addEntity, requireFreeIndex, toState } from './world.ts';
import type { WorldState } from './world.ts';

const INT32_MIN = -2147483648;

/** Hit points of a structure when its construction starts. */
export function constructionStartHp(maxHp: number): number {
  return Math.max(1, Math.trunc(maxHp / 10));
}

/**
 * Section 4.4: the footprint of `typeIndex` at (tileX, tileY) is free and its centre is within
 * BUILD_RANGE of the centre of a complete structure of `player`.
 */
export function canPlaceStructure(world: World, player: number, typeIndex: number, tileX: number, tileY: number): boolean {
  const state = toState(world);
  requireInt(player, 0, state.playerCount - 1, 'canPlaceStructure player');
  requireStructureType(state, typeIndex, 'canPlaceStructure');
  requireInt(tileX, INT32_MIN, INT32_MAX, 'canPlaceStructure tileX');
  requireInt(tileY, INT32_MIN, INT32_MAX, 'canPlaceStructure tileY');
  return isPlaceable(state, player, typeIndex, tileX, tileY);
}

/** canPlaceStructure without the input checks. An onSeep structure needs an oil seep under its footprint (section 3.10). */
export function isPlaceable(state: WorldState, player: number, typeIndex: number, tileX: number, tileY: number): boolean {
  if (state.types.onSeep[typeIndex] === 1 && !coversSeep(state, typeIndex, tileX, tileY)) return false;
  return isFootprintFree(state, typeIndex, tileX, tileY) && isInBuildRange(state, player, typeIndex, tileX, tileY);
}

function coversSeep(state: WorldState, typeIndex: number, tileX: number, tileY: number): boolean {
  const { width, height } = state.map;
  const side = state.types.footprint[typeIndex];
  for (let ty = Math.max(0, tileY); ty < Math.min(height, tileY + side); ty++) {
    for (let tx = Math.max(0, tileX); tx < Math.min(width, tileX + side); tx++) {
      if (state.seepAtTile[ty * width + tx] === 1) return true;
    }
  }
  return false;
}

/**
 * Creates a complete structure at no cost, for match setup. Throws when the type is not a
 * structure or the footprint is not free. Flow fields and orders follow the new blocked tiles at once.
 */
export function spawnStructure(world: World, typeIndex: number, owner: number, tileX: number, tileY: number): number {
  const state = toState(world);
  requireStructureType(state, typeIndex, 'spawnStructure');
  requireInt(owner, 0, state.playerCount - 1, 'spawnStructure owner');
  requireInt(tileX, INT32_MIN, INT32_MAX, 'spawnStructure tileX');
  requireInt(tileY, INT32_MIN, INT32_MAX, 'spawnStructure tileY');
  if (!isFootprintFree(state, typeIndex, tileX, tileY)) {
    throw new Error(`spawnStructure: the footprint of type ${typeIndex} at tile (${tileX}, ${tileY}) is not free`);
  }
  requireFreeIndex(state, 'spawnStructure');
  const index = placeStructure(state, typeIndex, owner, tileX, tileY, 0);
  applyGroundChange(state);
  return index;
}

/**
 * Creates a structure whose footprint has been checked, with `constructionTicks` left (0 =
 * complete), and blocks its tiles. The caller applies the ground change.
 */
export function placeStructure(
  state: WorldState,
  typeIndex: number,
  owner: number,
  tileX: number,
  tileY: number,
  constructionTicks: number,
): number {
  const half = (state.types.footprint[typeIndex] << FP_SHIFT) >> 1;
  const index = addEntity(state, typeIndex, owner, (tileX << FP_SHIFT) + half, (tileY << FP_SHIFT) + half);
  if (constructionTicks > 0) {
    state.constructionLeft[index] = constructionTicks;
    state.hp[index] = constructionStartHp(state.types.maxHp[typeIndex]);
  }
  // A superweapon starts its first charge when placed; it counts down once complete (superweapons.ts).
  const superweapon = state.types.superweapon[typeIndex];
  if (superweapon !== null) state.swCharge[index] = superweapon.firstTicks;
  if (state.types.survival[typeIndex] === 1) {
    state.ownedStructure[owner] = 1;
    state.liveStructures[owner] += 1;
  }
  setFootprintBlocked(state, index, true);
  return index;
}

/**
 * One construction tick of structure `i`: constructionLeft falls by 1 and the hit points grow
 * so that, after t of `ticks` construction ticks, the total gain is
 * floor((maxHp - startHp) * t / ticks). Damage taken stays.
 */
export function advanceConstruction(state: WorldState, i: number): void {
  const type = state.typeIndex[i];
  const ticks = state.types.buildTicks[type];
  const maxHp = state.types.maxHp[type];
  const growth = maxHp - constructionStartHp(maxHp);
  const done = ticks - state.constructionLeft[i];
  state.constructionLeft[i] -= 1;
  state.hp[i] += Math.floor((growth * (done + 1)) / ticks) - Math.floor((growth * done) / ticks);
  // An income building counts its minutes from completion (income.ts).
  if (state.constructionLeft[i] === 0 && state.types.incomeCredits[type] > 0) state.stillSince[i] = state.tick;
}

/** The structure is alive and complete. */
export function isCompleteStructure(state: WorldState, i: number): boolean {
  return state.alive[i] === 1 && state.types.isStructure[state.typeIndex[i]] === 1 && state.constructionLeft[i] === 0;
}

/**
 * Of the tiles at Chebyshev distance `ring` from the footprint of structure `s` that are not
 * blocked, the one whose centre is nearest to the fixed-point point (refX, refY); ties go to
 * the lower tile index when the structure's centre is on the near half of the map and to the
 * higher one on the far half (isFarPoint). NO_TILE when there is none.
 */
export function nearestRingTile(state: WorldState, s: number, ring: number, refX: number, refY: number): number {
  const { width, height, passable } = state.ground;
  const side = footprintOf(state, s);
  const left = footprintTileX(state, s) - ring;
  const top = footprintTileY(state, s) - ring;
  const right = left + side - 1 + 2 * ring;
  const bottom = top + side - 1 + 2 * ring;
  let best = NO_TILE;
  let bestDistSq = 0;
  const farHalf = isFarPoint(state.x[s], state.y[s], width, height);
  for (let ty = Math.max(0, top); ty <= Math.min(height - 1, bottom); ty++) {
    const fullRow = ty === top || ty === bottom;
    const step = fullRow ? 1 : right - left;
    for (let tx = left; tx <= right; tx += step) {
      if (tx < 0 || tx >= width) continue;
      const tile = ty * width + tx;
      if (passable[tile] !== 1) continue;
      const d = distSq((tx << FP_SHIFT) + (1 << (FP_SHIFT - 1)), (ty << FP_SHIFT) + (1 << (FP_SHIFT - 1)), refX, refY);
      if (best === NO_TILE || d < bestDistSq || (d === bestDistSq && (farHalf ? tile > best : tile < best))) {
        best = tile;
        bestDistSq = d;
      }
    }
  }
  return best;
}

function requireStructureType(state: WorldState, typeIndex: number, label: string): void {
  requireInt(typeIndex, 0, state.config.unitTypes.length - 1, `${label} typeIndex`);
  if (state.types.isStructure[typeIndex] !== 1) {
    throw new Error(`${label}: type ${typeIndex} (${state.config.unitTypes[typeIndex].id}) is not a structure`);
  }
}

/**
 * The footprint is inside the map, has no blocked tile, no resource node, no capture point, no
 * oil seep unless the type stands on seeps, and no live unit whose centre is on it.
 */
function isFootprintFree(state: WorldState, typeIndex: number, tileX: number, tileY: number): boolean {
  const { width, height, passable } = state.ground;
  const side = state.types.footprint[typeIndex];
  if (tileX < 0 || tileY < 0 || tileX + side > width || tileY + side > height) return false;
  for (let ty = tileY; ty < tileY + side; ty++) {
    for (let tx = tileX; tx < tileX + side; tx++) {
      const tile = ty * width + tx;
      if (passable[tile] !== 1 || state.nodeAtTile[tile] !== NO_NODE) return false;
      if (state.seepAtTile[tile] === 1 && state.types.onSeep[typeIndex] !== 1) return false;
    }
  }
  for (let k = 0; k < state.pointCount; k++) {
    const px = state.pointTileX[k];
    const py = state.pointTileY[k];
    if (px >= tileX && px < tileX + side && py >= tileY && py < tileY + side) return false;
  }
  return !hasUnitCentreIn(state, tileX, tileY, side);
}

function hasUnitCentreIn(state: WorldState, tileX: number, tileY: number, side: number): boolean {
  const { alive, typeIndex, x, y, types } = state;
  const { width, height } = state.ground;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1 || types.isStructure[typeIndex[i]] === 1) continue;
    const tx = axisTile(x[i], width, y[i], height);
    const ty = axisTile(y[i], height, x[i], width);
    if (tx >= tileX && tx < tileX + side && ty >= tileY && ty < tileY + side) return true;
  }
  return false;
}

function isInBuildRange(state: WorldState, player: number, typeIndex: number, tileX: number, tileY: number): boolean {
  const half = (state.types.footprint[typeIndex] << FP_SHIFT) >> 1;
  const centreX = (tileX << FP_SHIFT) + half;
  const centreY = (tileY << FP_SHIFT) + half;
  const rangeSq = BUILD_RANGE * BUILD_RANGE;
  for (let i = 0; i < state.highWater; i++) {
    if (state.owner[i] !== player || !isCompleteStructure(state, i)) continue;
    if (distSq(centreX, centreY, state.x[i], state.y[i]) <= rangeSq) return true;
  }
  return false;
}
