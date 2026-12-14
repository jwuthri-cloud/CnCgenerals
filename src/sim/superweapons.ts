// Superweapons (milestone-1 section 3.6): the fire command, the charge and the shots. Tick step 8,
// after combat and before movement: the charge counts down while the structure is complete and its
// owner's power is on, then each use under way fires the shots that are due.
import { FP_SHIFT, NO_ANCHOR, NO_ENTITY, NO_TILE, SW_AIM_POINT, SW_AIM_REINFORCE, SW_AIM_UNIT } from './constants.ts';
import { divTrunc } from './intmath.ts';
import { nextRandom } from './random.ts';
import { exitTile, unitsAndQueuedEntries } from './production.ts';
import { isCompleteStructure } from './structures.ts';
import { isFarPoint } from './symmetry.ts';
import { reachSq } from './targeting.ts';
import type { FireCommand, FireRefusal, SuperweaponDef, SuperweaponStrike, World } from './types.ts';
import { requireInt } from './validate.ts';
import { gainXp } from './veterancy.ts';
import { addEntity, hasFreeIndex, toState } from './world.ts';
import type { WorldState } from './world.ts';

/** The superweapon of entity i's type, or null. */
export function superweaponOf(state: WorldState, i: number): SuperweaponDef | null {
  return state.types.superweapon[state.typeIndex[i]];
}

/** The player owns a live superweapon, complete or not (at most one per player). */
export function ownsSuperweapon(state: WorldState, player: number): boolean {
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] === 1 && state.owner[i] === player && superweaponOf(state, i) !== null) return true;
  }
  return false;
}

/**
 * The first failed check of a fire command, or null: the player is not defeated; the structure is
 * its own complete superweapon; it is charged; a reinforce targets an own complete anchor structure.
 */
export function fireCheck(state: WorldState, player: number, structure: number, x: number, y: number): FireRefusal | null {
  if (state.defeated[player] === 1) return 'defeated';
  const sw = state.alive[structure] === 1 ? superweaponOf(state, structure) : null;
  if (sw === null || state.owner[structure] !== player || !isCompleteStructure(state, structure)) return 'structure';
  if (state.swCharge[structure] > 0) return 'charging';
  if (sw.aim === SW_AIM_REINFORCE && anchorAt(state, player, sw, x, y) === NO_ANCHOR) return 'target';
  return null;
}

/** The own complete structure of an anchor type whose footprint holds (x, y), lowest index first; NO_ANCHOR if none. */
function anchorAt(state: WorldState, player: number, sw: SuperweaponDef, x: number, y: number): number {
  for (let i = 0; i < state.highWater; i++) {
    if (state.owner[i] !== player || !isCompleteStructure(state, i) || !sw.anchors.includes(state.typeIndex[i])) continue;
    const half = (state.types.footprint[state.typeIndex[i]] << FP_SHIFT) >> 1;
    if (x >= state.x[i] - half && x < state.x[i] + half && y >= state.y[i] - half && y < state.y[i] + half) return i;
  }
  return NO_ANCHOR;
}

/** Runs a fire command; a failed check drops it and counts it in `rejected`. */
export function executeFire(state: WorldState, command: FireCommand): void {
  const { player, structure, x, y } = command;
  if (fireCheck(state, player, structure, x, y) !== null) {
    state.rejected[player] += 1;
    return;
  }
  const sw = superweaponOf(state, structure)!;
  state.swCharge[structure] = sw.rechargeTicks;
  state.strikes.push({
    player,
    source: structure,
    typeIndex: state.typeIndex[structure],
    x,
    y,
    anchor: sw.aim === SW_AIM_REINFORCE ? anchorAt(state, player, sw, x, y) : NO_ANCHOR,
    nextTick: state.tick + sw.warningTicks,
    shotsLeft: sw.aim === SW_AIM_REINFORCE ? 1 : sw.shots,
  });
}

/**
 * Tick step 8. Charges count down by ascending index (complete structures whose owner's power is
 * on, section 3.1). Then each use under way, in firing order, fires its shot when due; a finished
 * use is dropped. The effect goes on if its superweapon dies; a reinforce needs its anchor alive.
 */
export function advanceSuperweapons(state: WorldState): void {
  if (!state.types.anySuperweapon) return;
  for (let i = 0; i < state.highWater; i++) {
    if (state.swCharge[i] > 0 && isCompleteStructure(state, i) && state.switchedOff[state.owner[i]] === 0) state.swCharge[i] -= 1;
  }
  let kept = 0;
  for (let k = 0; k < state.strikes.length; k++) {
    const strike = state.strikes[k];
    if (strike.nextTick === state.tick) {
      fireShot(state, strike);
      strike.shotsLeft -= 1;
      strike.nextTick += state.types.superweapon[strike.typeIndex]!.intervalTicks;
    }
    if (strike.shotsLeft > 0) state.strikes[kept++] = strike;
  }
  state.strikes.length = kept;
}

function fireShot(state: WorldState, strike: { player: number; source: number; typeIndex: number; x: number; y: number; anchor: number }): void {
  const sw = state.types.superweapon[strike.typeIndex]!;
  if (sw.aim === SW_AIM_REINFORCE) {
    reinforce(state, strike.player, strike.anchor, sw);
    return;
  }
  // The superweapon is named as the killer while it stands (section 3.4 gives a structure no XP).
  const source = strike.source;
  const standing = state.alive[source] === 1 && state.typeIndex[source] === strike.typeIndex && state.owner[source] === strike.player;
  const killer = standing ? source : NO_ENTITY;
  if (sw.aim === SW_AIM_UNIT) {
    const victim = seededUnit(state, strike.player, strike.x, strike.y, sw);
    if (victim !== NO_ENTITY) hit(state, killer, victim, sw);
    return;
  }
  let x = strike.x;
  let y = strike.y;
  if (sw.spread > 0) {
    const side = 2 * sw.spread + 1;
    let dx = 0;
    let dy = 0;
    do {
      dx = (nextRandom(state) % side) - sw.spread;
      dy = (nextRandom(state) % side) - sw.spread;
    } while (dx * dx + dy * dy > sw.spread * sw.spread);
    // The half turn of the map turns the offset too, so a match and its swapped-starts twin stay symmetric (section 5).
    if (isFarPoint(strike.x, strike.y, state.map.width, state.map.height)) {
      dx = -dx;
      dy = -dy;
    }
    x = Math.min((state.map.width << FP_SHIFT) - 1, Math.max(0, x + dx));
    y = Math.min((state.map.height << FP_SHIFT) - 1, Math.max(0, y + dy));
  }
  blast(state, strike.player, killer, x, y, sw);
}

/** SW_AIM_POINT: every live enemy entity of an allowed armour class within the radius (to a structure's edge), by ascending index. */
function blast(state: WorldState, player: number, killer: number, x: number, y: number, sw: SuperweaponDef): void {
  for (let j = 0; j < state.highWater; j++) {
    if (!isTarget(state, player, j, sw)) continue;
    const dx = state.x[j] - x;
    const dy = state.y[j] - y;
    if (dx * dx + dy * dy <= reachSq(state, sw.radius, j)) hit(state, killer, j, sw);
  }
}

/** SW_AIM_UNIT: a seeded live enemy unit (not a structure) within the spread of (x, y), centre distance; NO_ENTITY when there is none. */
function seededUnit(state: WorldState, player: number, x: number, y: number, sw: SuperweaponDef): number {
  const candidates: number[] = [];
  const spreadSq = sw.spread * sw.spread;
  for (let j = 0; j < state.highWater; j++) {
    if (!isTarget(state, player, j, sw) || state.types.isStructure[state.typeIndex[j]] === 1) continue;
    const dx = state.x[j] - x;
    const dy = state.y[j] - y;
    if (dx * dx + dy * dy <= spreadSq) candidates.push(j);
  }
  return candidates.length === 0 ? NO_ENTITY : candidates[nextRandom(state) % candidates.length];
}

function isTarget(state: WorldState, player: number, j: number, sw: SuperweaponDef): boolean {
  if (state.alive[j] !== 1 || state.hp[j] <= 0) return false;
  const teams = state.config.playerTeams;
  if (teams[state.owner[j]] === teams[player]) return false;
  return ((sw.targets >> state.types.armorClass[state.typeIndex[j]]) & 1) === 1;
}

/** One hit: damage times the armour percent, truncated, at least 1; the hit that brings the victim to 0 names its killer. */
function hit(state: WorldState, killer: number, victim: number, sw: SuperweaponDef): void {
  const percent = state.armorPercent[sw.damageType * state.armorClasses + state.types.armorClass[state.typeIndex[victim]]];
  state.hp[victim] -= Math.max(1, divTrunc(sw.damage * percent, 100));
  state.lastCombatTick[victim] = state.tick;
  if (state.hp[victim] <= 0) state.killer[victim] = killer;
}

/**
 * SW_AIM_REINFORCE: the units appear one by one on the exit tile of the anchor (the production rule),
 * while the anchor stands, the player is under its unit cap and the world has room. Each arrives
 * with XP equal to its cost: Seasoned (section 3.4), at the full max HP of that level.
 */
function reinforce(state: WorldState, player: number, anchor: number, sw: SuperweaponDef): void {
  if (anchor === NO_ANCHOR || state.alive[anchor] !== 1 || state.owner[anchor] !== player) return;
  const cap = state.config.maxUnitsPerPlayer;
  const width = state.ground.width;
  const half = 1 << (FP_SHIFT - 1);
  for (const type of sw.units) {
    if (cap !== undefined && unitsAndQueuedEntries(state, player) >= cap) return;
    if (!hasFreeIndex(state)) return;
    const tile = exitTile(state, anchor);
    if (tile === NO_TILE) return;
    const i = addEntity(state, type, player, ((tile % width) << FP_SHIFT) + half, (Math.floor(tile / width) << FP_SHIFT) + half);
    gainXp(state, i, state.types.buildCost[type]); // level 1, at its full raised max HP
  }
}

// ---- Queries ----

/** Ticks of charge left of superweapon entity i (0 = ready); 0 for an entity that is not a superweapon. */
export function superweaponCharge(world: World, i: number): number {
  const state = toState(world);
  requireInt(i, 0, state.capacity - 1, 'superweaponCharge entity');
  return state.alive[i] === 1 && superweaponOf(state, i) !== null ? state.swCharge[i] : 0;
}

/** The uses under way, in firing order: public to every player (section 3.6). */
export function superweaponStrikes(world: World): readonly SuperweaponStrike[] {
  return toState(world).strikes.map((s) => Object.freeze({ ...s }));
}

/** Why a fire command with these arguments would be rejected if it ran now, or null. */
export function fireRefusal(world: World, player: number, structure: number, x: number, y: number): FireRefusal | null {
  const state = toState(world);
  requireInt(player, 0, state.playerCount - 1, 'fireRefusal player');
  requireInt(structure, 0, state.capacity - 1, 'fireRefusal structure');
  requireInt(x, 0, (state.map.width << FP_SHIFT) - 1, 'fireRefusal x');
  requireInt(y, 0, (state.map.height << FP_SHIFT) - 1, 'fireRefusal y');
  return fireCheck(state, player, structure, x, y);
}
