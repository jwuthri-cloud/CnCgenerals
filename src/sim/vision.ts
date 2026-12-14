// Vision (milestone-1 section 3.8): per player and per tile, never seen, remembered or seen now,
// and the enemy structures each player remembers. Updated at the end of every tick (tick step
// 12). Only indirect fire reads it (targeting.ts); it is a pure function of the hashed state of
// earlier ticks, so it is not hashed; the computer player and the
// play layer read it through the query functions below, so the picture and the rules agree.
import { BOOST_STATS, BOOST_SURVEY, FP_SHIFT, NEUTRAL, NEVER_SEEN, POINT_RADAR, RADAR_SIGHT, VISION_LINGER_TICKS, VISION_REMEMBERED, VISION_SEEN, VISION_UNSEEN } from './constants.ts';
import type { StructureMemory, World } from './types.ts';
import { pointCentre } from './capture.ts';
import { anySmoke, smokedFor } from './powers.ts';
import { requireInt } from './validate.ts';
import { sightOf } from './upgrades.ts';
import { isStructure, tileOf, toState } from './world.ts';
import type { WorldState } from './world.ts';

const HALF_TILE = 1 << (FP_SHIFT - 1);

/**
 * Stamps the tiles that each player sees now with the current tick, then refreshes the enemy
 * structures each player remembers. Units, complete structures and owned Radar Masts reveal the tiles whose centre
 * is within their sight; a structure's sight counts from its edge. Calling it twice in one tick
 * gives the same state as calling it once.
 */
export function updateVision(world: World): void {
  const state = toState(world);
  const area = state.map.width * state.map.height;
  // Smoke (section 3.4): its tiles are never seen now by the caster's enemies, so each reveal skips them.
  const smoke = state.powerCount > 0 && anySmoke(state);
  for (let i = 0; i < state.highWater; i++) {
    if (state.alive[i] !== 1) continue;
    const type = state.typeIndex[i];
    if (state.types.isStructure[type] === 1 && state.constructionLeft[i] !== 0) continue;
    reveal(state, state.owner[i], state.x[i], state.y[i], sightOf(state, i) + state.types.edgeRadius[type], smoke);
  }
  // Route Survey (section 3.4): while a player's survey boost lasts, it sees the tile under every enemy harvester.
  if (state.powerCount > 0) {
    const teams = state.config.playerTeams;
    for (let p = 0; p < state.playerCount; p++) {
      if (state.tick >= state.boostUntil[p * BOOST_STATS + BOOST_SURVEY]) continue;
      for (let i = 0; i < state.highWater; i++) {
        if (state.alive[i] === 1 && state.types.isHarvester[state.typeIndex[i]] === 1 && teams[state.owner[i]] !== teams[p]) {
          state.seenTick[p * area + tileOf(state, state.x[i], state.y[i])] = state.tick;
        }
      }
    }
  }
  // A Radar Mast reveals RADAR_SIGHT around its centre to its owner (section 3.7).
  for (let k = 0; k < state.pointCount; k++) {
    const owner = state.pointOwner[k];
    if (owner === NEUTRAL || state.pointKind[k] !== POINT_RADAR) continue;
    reveal(state, owner, pointCentre(state.pointTileX[k]), pointCentre(state.pointTileY[k]), RADAR_SIGHT, smoke);
  }
  // Superweapons are public (section 3.6): every player sees each one's footprint from the moment it is placed.
  if (state.types.anySuperweapon) {
    for (let i = 0; i < state.highWater; i++) {
      if (state.alive[i] === 1 && state.types.superweapon[state.typeIndex[i]] !== null) revealFootprint(state, area, i);
    }
  }
  for (let p = 0; p < state.playerCount; p++) refreshMemory(state, p);
}

/** Stamps the footprint tiles of structure i for every player. */
function revealFootprint(state: WorldState, area: number, i: number): void {
  const width = state.map.width;
  const footprint = state.types.footprint[state.typeIndex[i]];
  const left = (state.x[i] - footprint * HALF_TILE) >> FP_SHIFT;
  const top = (state.y[i] - footprint * HALF_TILE) >> FP_SHIFT;
  for (let p = 0; p < state.playerCount; p++) {
    for (let tileY = top; tileY < top + footprint; tileY++) {
      for (let tileX = left; tileX < left + footprint; tileX++) state.seenTick[p * area + tileY * width + tileX] = state.tick;
    }
  }
}

/** Stamps for `player` every tile whose centre is within `reach` (fixed point) of the point (x, y); with `smoke`, not the tiles an enemy smoke covers. */
function reveal(state: WorldState, player: number, x: number, y: number, reach: number, smoke: boolean): void {
  const { width, height } = state.map;
  const base = player * width * height;
  const reachSquared = reach * reach;
  const firstX = Math.max(0, (x - reach) >> FP_SHIFT);
  const lastX = Math.min(width - 1, (x + reach) >> FP_SHIFT);
  const firstY = Math.max(0, (y - reach) >> FP_SHIFT);
  const lastY = Math.min(height - 1, (y + reach) >> FP_SHIFT);
  const seen = state.seenTick;
  for (let tileY = firstY; tileY <= lastY; tileY++) {
    const dy = (tileY << FP_SHIFT) + HALF_TILE - y;
    const row = base + tileY * width;
    for (let tileX = firstX; tileX <= lastX; tileX++) {
      const dx = (tileX << FP_SHIFT) + HALF_TILE - x;
      if (dx * dx + dy * dy > reachSquared) continue;
      if (smoke && smokedFor(state, player, (tileX << FP_SHIFT) + HALF_TILE, (tileY << FP_SHIFT) + HALF_TILE)) continue;
      seen[row + tileX] = state.tick;
    }
  }
}

/**
 * A remembered structure is dropped once a tile of its footprint is seen now; every enemy
 * structure with a footprint tile seen now is (re)added as it is now, by ascending index. So the
 * list holds the enemy structures seen now and, before them, the ones last seen earlier.
 */
function refreshMemory(state: WorldState, player: number): void {
  const teams = state.config.playerTeams;
  const kept: StructureMemory[] = [];
  for (const memory of state.memory[player]) {
    if (!footprintSeen(state, player, memory.x, memory.y, state.types.footprint[memory.typeIndex])) kept.push(memory);
  }
  for (let i = 0; i < state.highWater; i++) {
    if (!isStructure(state, i) || teams[state.owner[i]] === teams[player]) continue;
    if (!footprintSeen(state, player, state.x[i], state.y[i], state.types.footprint[state.typeIndex[i]])) continue;
    kept.push(
      Object.freeze({
        entity: i,
        serial: state.serial[i],
        typeIndex: state.typeIndex[i],
        owner: state.owner[i],
        x: state.x[i],
        y: state.y[i],
        hp: state.hp[i],
        constructionLeft: state.constructionLeft[i],
      }),
    );
  }
  state.memory[player] = kept;
}

/** The player sees the tile now (within the linger time). */
export function tileSeenNow(state: WorldState, player: number, tile: number): boolean {
  return seenNow(state, player, tile);
}

function seenNow(state: WorldState, player: number, tile: number): boolean {
  const seen = state.seenTick[player * state.map.width * state.map.height + tile];
  return seen !== NEVER_SEEN && state.tick - seen <= VISION_LINGER_TICKS;
}

/** seesEntity without the input checks, for the rules (indirect fire reads its owner's vision). */
export function seesUnitNow(state: WorldState, player: number, i: number): boolean {
  const teams = state.config.playerTeams;
  if (teams[state.owner[i]] === teams[player]) return true;
  const type = state.typeIndex[i];
  if (state.types.isStructure[type] === 1) return footprintSeen(state, player, state.x[i], state.y[i], state.types.footprint[type]);
  return seenNow(state, player, tileOf(state, state.x[i], state.y[i]));
}

/** A tile of the footprint centred on (x, y) is seen now. Footprints lie inside the map. */
function footprintSeen(state: WorldState, player: number, x: number, y: number, footprint: number): boolean {
  const width = state.map.width;
  const left = (x - footprint * HALF_TILE) >> FP_SHIFT;
  const top = (y - footprint * HALF_TILE) >> FP_SHIFT;
  for (let tileY = top; tileY < top + footprint; tileY++) {
    for (let tileX = left; tileX < left + footprint; tileX++) {
      if (seenNow(state, player, tileY * width + tileX)) return true;
    }
  }
  return false;
}

// ---- Queries ----

/** VISION_UNSEEN, VISION_REMEMBERED or VISION_SEEN of one tile (row-major index) for `player`. */
export function visionAt(world: World, player: number, tile: number): number {
  const state = toState(world);
  requireInt(player, 0, state.playerCount - 1, 'visionAt player');
  requireInt(tile, 0, state.map.width * state.map.height - 1, 'visionAt tile');
  return visionCode(state, player * state.map.width * state.map.height + tile);
}

function visionCode(state: WorldState, slot: number): number {
  const seen = state.seenTick[slot];
  if (seen === NEVER_SEEN) return VISION_UNSEEN;
  return state.tick - seen <= VISION_LINGER_TICKS ? VISION_SEEN : VISION_REMEMBERED;
}

/** The vision codes of every player: player p's tiles, row-major, at p * width * height. */
export function writeVision(world: World, out: Uint8Array): void {
  const state = toState(world);
  if (out.length !== state.seenTick.length) throw new Error(`writeVision: out needs ${state.seenTick.length} entries, got ${out.length}`);
  for (let slot = 0; slot < out.length; slot++) out[slot] = visionCode(state, slot);
}

/**
 * Player `player` sees live entity `i` now: an entity of its own team always; another unit when
 * the tile under it is seen now; another structure when a tile of its footprint is seen now.
 */
export function seesEntity(world: World, player: number, i: number): boolean {
  const state = toState(world);
  requireInt(player, 0, state.playerCount - 1, 'seesEntity player');
  requireInt(i, 0, state.capacity - 1, 'seesEntity entity');
  if (state.alive[i] !== 1) throw new Error(`seesEntity: entity ${i} is not alive`);
  return seesUnitNow(state, player, i);
}

/** The enemy structures that `player` knows of: seen now (as they are) or remembered (as last seen). */
export function rememberedStructures(world: World, player: number): readonly StructureMemory[] {
  const state = toState(world);
  requireInt(player, 0, state.playerCount - 1, 'rememberedStructures player');
  return state.memory[player];
}

/** Per entity index: how many entities have used the index; 0 = never used. Read-only. */
export function entitySerials(world: World): Uint32Array {
  return toState(world).serial;
}
