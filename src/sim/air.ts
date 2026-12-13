// Aircraft (milestone-1 section 3.5): jet pads, clips, the flight home, rearming and the bomb run.
// The air layer's movement is in movement.ts; this file keeps the jets' state.
import {
  AIR_DOCKED,
  AIR_FLYING,
  AIR_NONE,
  AIR_REACH,
  AIR_RETURNING,
  FP_SHIFT,
  HOME_RETRY_INTERVAL,
  NO_ENTITY,
  NO_PAD,
  QUEUE_LIMIT,
  STATE_IDLE,
} from './constants.ts';
import { blastAt } from './combat.ts';
import { distSq, divTrunc, isqrt } from './intmath.ts';
import { isCompleteStructure } from './structures.ts';
import { isFarPoint } from './symmetry.ts';
import type { World } from './types.ts';
import { requireInt } from './validate.ts';
import { clearOrder, setTarget, toState } from './world.ts';
import type { WorldState } from './world.ts';

/** Pads of air building `s` that no live jet owns and no jet in its queue will take. */
export function freePadCount(state: WorldState, s: number): number {
  const { types, typeIndex } = state;
  const pads = types.pads[typeIndex[s]];
  if (pads === 0) return 0;
  let used = 0;
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] === 1 && state.home[i] === s) used += 1;
  }
  const typeCount = types.isJet.length;
  for (let k = 0; k < state.queueLength[s]; k++) {
    const entry = state.queueType[s * QUEUE_LIMIT + k];
    if (entry < typeCount && types.isJet[entry] === 1) used += 1;
  }
  return pads - used;
}

/** Free pads of air building `structure` for a new jet (0 for any other entity). */
export function freePads(world: World, structure: number): number {
  const state = toState(world);
  requireInt(structure, 0, state.capacity - 1, 'freePads structure');
  return state.alive[structure] === 1 && state.types.isStructure[state.typeIndex[structure]] === 1 ? freePadCount(state, structure) : 0;
}

/** The lowest pad of `s` that no live jet owns, or NO_PAD. */
function firstFreePad(state: WorldState, s: number): number {
  const pads = state.types.pads[state.typeIndex[s]];
  for (let k = 0; k < pads; k++) {
    let taken = false;
    for (let i = 0; i < state.highWater && !taken; i++) {
      if (state.alive[i] === 1 && state.home[i] === s && state.pad[i] === k) taken = true;
    }
    if (!taken) return k;
  }
  return NO_PAD;
}

/**
 * The centre of pad k of air building `s`: the pads stand in a row across the middle of the
 * footprint, from the west edge, or from the east edge on the far half of the map (half-turn symmetry).
 */
export function padX(state: WorldState, s: number, k: number): number {
  const radius = state.types.radius[state.typeIndex[s]];
  const pads = state.types.pads[state.typeIndex[s]];
  const offset = -radius + divTrunc((2 * k + 1) * radius, pads);
  return isFarPoint(state.x[s], state.y[s], state.map.width, state.map.height) ? state.x[s] - offset : state.x[s] + offset;
}

export function padY(state: WorldState, s: number): number {
  return state.y[s];
}

/** Gives jet `i` pad `k` of `s` and sets it down there, docked. */
export function dock(state: WorldState, i: number, s: number, k: number): void {
  state.home[i] = s;
  state.pad[i] = k;
  state.x[i] = padX(state, s, k);
  state.y[i] = padY(state, s);
  state.airState[i] = AIR_DOCKED;
  state.state[i] = STATE_IDLE;
  state.rearmTimer[i] = 0;
  state.running[i] = 0;
  clearOrder(state, i);
  setTarget(state, i, NO_ENTITY);
}

/** Puts a new jet on the lowest free pad of `s`; false when no pad is free. */
export function dockNewJet(state: WorldState, i: number, s: number): boolean {
  const k = firstFreePad(state, s);
  if (k === NO_PAD) return false;
  dock(state, i, s, k);
  return true;
}

/**
 * A pad for jet `i`, which has none: the nearest own complete air building with a free pad that
 * trains its type (ties to the lower index), whose lowest free pad it then owns. False with none.
 */
function findHome(state: WorldState, i: number): boolean {
  const { alive, owner, typeIndex, types, x, y } = state;
  let best = NO_ENTITY;
  let bestDistSq = 0;
  for (let s = 0; s < state.highWater; s++) {
    if (alive[s] !== 1 || owner[s] !== owner[i] || types.pads[typeIndex[s]] === 0 || !isCompleteStructure(state, s)) continue;
    if (!types.produces[typeIndex[s]].includes(typeIndex[i]) || freePadCount(state, s) <= 0) continue;
    const d = distSq(x[i], y[i], x[s], y[s]);
    if (best === NO_ENTITY || d < bestDistSq) {
      best = s;
      bestDistSq = d;
    }
  }
  if (best === NO_ENTITY) return false;
  state.home[i] = best;
  state.pad[i] = firstFreePad(state, best);
  return true;
}

/** Sends jet `i` home: it drops its order and target and flies to its pad. */
function startReturn(state: WorldState, i: number): void {
  state.airState[i] = AIR_RETURNING;
  state.running[i] = 0;
  clearOrder(state, i);
  setTarget(state, i, NO_ENTITY);
  state.ignoredTarget[i] = NO_ENTITY;
  if (state.home[i] === NO_ENTITY) findHome(state, i);
}

/**
 * A move or attack-move reaches jet `i`: a docked jet takes off, and a returning jet with shots
 * left turns back. False for a returning jet with an empty clip, which ignores the order.
 */
export function launchJet(state: WorldState, i: number): boolean {
  const air = state.airState[i];
  if (air === AIR_NONE || air === AIR_FLYING) return true;
  if (air === AIR_RETURNING && state.ammo[i] === 0) return false;
  state.airState[i] = AIR_FLYING;
  state.rearmTimer[i] = 0;
  return true;
}

/**
 * A bomb run (section 3.5): the bomber flies to (x, y) and drops one bomb there and one every
 * runSpacing further on, along the line from where it is now through (x, y). When it already
 * stands on (x, y), the line runs east, or west on the far half of the map.
 */
export function startRun(state: WorldState, i: number, x: number, y: number): void {
  const spacing = state.types.runSpacing[state.typeIndex[i]];
  const dx = x - state.x[i];
  const dy = y - state.y[i];
  if (dx === 0 && dy === 0) {
    state.runStepX[i] = isFarPoint(x, y, state.map.width, state.map.height) ? -spacing : spacing;
    state.runStepY[i] = 0;
  } else {
    const length = isqrt(dx * dx + dy * dy);
    state.runStepX[i] = divTrunc(dx * spacing, length);
    state.runStepY[i] = divTrunc(dy * spacing, length);
  }
  state.running[i] = 1;
}

/**
 * Tick step 7b, after combat, by ascending index:
 * - a docked jet gains one round every rearmTicks / clip ticks until its clip is full;
 * - a bomber on a run that reaches its point drops a bomb there (a splash of its weapon) and
 *   heads for the next point; the last bomb ends the run;
 * - a flying jet goes home when its clip is empty, or when it has fired and has no target and no run;
 * - a returning jet without a pad looks for one now and then.
 */
export function advanceAir(state: WorldState): void {
  if (!state.types.anyAir) return;
  const { alive, airState, ammo, types, typeIndex } = state;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1 || airState[i] === AIR_NONE) continue;
    const type = typeIndex[i];
    const clip = types.clip[type];
    if (airState[i] === AIR_DOCKED) {
      if (ammo[i] >= clip) continue;
      state.rearmTimer[i] += 1;
      if (state.rearmTimer[i] >= Math.trunc(types.rearmTicks[type] / clip)) {
        state.rearmTimer[i] = 0;
        ammo[i] += 1;
      }
      continue;
    }
    if (airState[i] === AIR_RETURNING) {
      if (state.home[i] === NO_ENTITY && (i + state.tick) % HOME_RETRY_INTERVAL === 0) findHome(state, i);
      continue;
    }
    if (state.running[i] === 1) {
      if (ammo[i] > 0 && distSq(state.x[i], state.y[i], state.goalX[i], state.goalY[i]) <= AIR_REACH * AIR_REACH) dropBomb(state, i);
      if (ammo[i] > 0) continue;
    }
    if (ammo[i] === 0 || (ammo[i] < clip && state.target[i] === NO_ENTITY && state.running[i] === 0)) startReturn(state, i);
  }
}

/** One bomb at the bomber's goal; the goal moves on by one step, inside the map. */
function dropBomb(state: WorldState, i: number): void {
  blastAt(state, i, state.goalX[i], state.goalY[i]);
  state.ammo[i] -= 1;
  state.lastCombatTick[i] = state.tick;
  const maxX = (state.map.width << FP_SHIFT) - 1;
  const maxY = (state.map.height << FP_SHIFT) - 1;
  state.goalX[i] = Math.min(maxX, Math.max(1, state.goalX[i] + state.runStepX[i]));
  state.goalY[i] = Math.min(maxY, Math.max(1, state.goalY[i] + state.runStepY[i]));
}

/**
 * The point a returning jet flies to: its pad, else (no pad) its nearest own drop-off structure
 * (ties to the lower index; the Headquarters is one), else where it is. Docks it when it is
 * within AIR_REACH of its pad. Writes the point to out[0], out[1]; returns false once docked.
 */
export function returnPoint(state: WorldState, i: number, out: Int32Array): boolean {
  const home = state.home[i];
  if (home !== NO_ENTITY) {
    const px = padX(state, home, state.pad[i]);
    const py = padY(state, home);
    if (distSq(state.x[i], state.y[i], px, py) <= AIR_REACH * AIR_REACH) {
      dock(state, i, home, state.pad[i]);
      return false;
    }
    out[0] = px;
    out[1] = py;
    return true;
  }
  const { alive, owner, typeIndex, types, x, y } = state;
  let best = NO_ENTITY;
  let bestDistSq = 0;
  for (let s = 0; s < state.highWater; s++) {
    if (alive[s] !== 1 || owner[s] !== owner[i] || types.isStructure[typeIndex[s]] !== 1 || types.isDropOff[typeIndex[s]] !== 1) continue;
    const d = distSq(x[i], y[i], x[s], y[s]);
    if (best === NO_ENTITY || d < bestDistSq) {
      best = s;
      bestDistSq = d;
    }
  }
  out[0] = best === NO_ENTITY ? x[i] : x[best];
  out[1] = best === NO_ENTITY ? y[i] : y[best];
  return true;
}

/**
 * Death step: the jets docked on an air building that dies die with it; a jet whose building
 * is gone loses its pad (it finds another when it next flies home).
 */
export function killDockedJets(state: WorldState): void {
  if (!state.types.anyAir) return;
  const { alive, hp, home, airState } = state;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1 || airState[i] !== AIR_DOCKED || hp[i] <= 0) continue;
    const s = home[i];
    if (s !== NO_ENTITY && hp[s] <= 0) {
      hp[i] = 0;
      state.killer[i] = state.killer[s];
    }
  }
}

/** After the deaths: a live jet whose building died has no pad, and a docked one (none should be left) flies. */
export function clearLostHomes(state: WorldState): void {
  if (!state.types.anyAir) return;
  const { alive, home } = state;
  for (let i = 0; i < state.highWater; i++) {
    if (alive[i] !== 1 || home[i] === NO_ENTITY || alive[home[i]] === 1) continue;
    home[i] = NO_ENTITY;
    state.pad[i] = NO_PAD;
    if (state.airState[i] === AIR_DOCKED) state.airState[i] = AIR_FLYING;
  }
}

