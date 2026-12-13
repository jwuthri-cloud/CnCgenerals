// Placement of new structures (match contract, section 7, rule 7): a fixed square spiral
// around an anchor structure, mirrored on the far half of the map. A site must pass
// canPlaceStructure, keep a free ring of one tile around the footprint (so the base never
// seals itself), stay clear of resource nodes, and stay off the harvest lanes.
import { FP_ONE, FP_SHIFT, canPlaceStructure, isFarPoint } from '../sim/index.ts';
import type { World } from '../sim/index.ts';
import type { Roles } from './roles.ts';

export const NO_SITE = -1;

const SPIRAL_RINGS = 12;
const HALF_TILE = FP_ONE >> 1;
const NODE_CLEARANCE_TILES = 3;
// Harvest lanes: straight lines from each own drop-off to the nodes within LANE_REACH_TILES
// of it, kept free of structures for LANE_HALF_WIDTH_TILES on each side. Harvesters travel
// both ways along them, and two of them that meet head-on in a corridor one tile wide block
// each other for good.
const LANE_REACH_TILES = 28;
const LANE_HALF_WIDTH_TILES = 2;

/** (dx, dy) pairs: ring 0, then each ring from its top-left corner, clockwise. */
const SPIRAL = squareSpiral(SPIRAL_RINGS);

function squareSpiral(rings: number): Int32Array {
  const offsets: number[] = [0, 0];
  for (let r = 1; r <= rings; r++) {
    for (let dx = -r; dx <= r; dx++) offsets.push(dx, -r);
    for (let dy = -r + 1; dy <= r; dy++) offsets.push(r, dy);
    for (let dx = r - 1; dx >= -r; dx--) offsets.push(dx, r);
    for (let dy = r - 1; dy >= -r + 1; dy--) offsets.push(-r, dy);
  }
  return Int32Array.from(offsets);
}

/**
 * The first site of the spiral around structure `anchor` where `typeIndex` can be built,
 * as the tile index of the footprint's top-left tile; NO_SITE when there is none.
 * `blocked` is scratch space of width * height bytes.
 */
export function findSite(
  world: World,
  player: number,
  roles: Roles,
  typeIndex: number,
  anchor: number,
  blocked: Uint8Array,
): number {
  const { width, height } = world.config.map;
  markBlockedTiles(world, roles, blocked);
  const side = roles.footprint[typeIndex];
  for (let k = 0; k < SPIRAL.length; k += 2) {
    const tileX = spiralTile(world.x[anchor], SPIRAL[k], side, width);
    const tileY = spiralTile(world.y[anchor], SPIRAL[k + 1], side, height);
    if (!hasFreeRing(world, blocked, tileX, tileY, side)) continue;
    if (isNearNode(world, tileX, tileY, side)) continue;
    if (isOnHarvestLane(world, player, roles, tileX, tileY, side)) continue;
    if (canPlaceStructure(world, player, typeIndex, tileX, tileY)) return tileY * width + tileX;
  }
  return NO_SITE;
}

/**
 * A site for a structure that stands on an oil seep (milestone-1 section 3.10, rule 3 of 3.8):
 * the seeps nearest to the anchor first (ties to the lower tile index on the near half of the map,
 * to the higher one on the far half), and for each the footprints that cover it, mirrored on the
 * far half; the first that canPlaceStructure accepts. NO_SITE when there is none.
 */
export function findSeepSite(world: World, player: number, roles: Roles, typeIndex: number, anchor: number): number {
  const { width, height } = world.config.map;
  const seeps = world.config.oilSeeps ?? [];
  const side = roles.footprint[typeIndex];
  const far = isFarPoint(world.x[anchor], world.y[anchor], width, height);
  const order = seeps
    .map((seep) => {
      const dx = seep.tileX * FP_ONE + HALF_TILE - world.x[anchor];
      const dy = seep.tileY * FP_ONE + HALF_TILE - world.y[anchor];
      return { seep, d: dx * dx + dy * dy, tile: seep.tileY * width + seep.tileX };
    })
    .sort((a, b) => a.d - b.d || (far ? b.tile - a.tile : a.tile - b.tile));
  for (const { seep } of order) {
    for (let k = 0; k < side * side; k++) {
      const dx = k % side;
      const dy = Math.trunc(k / side);
      const tileX = far ? seep.tileX - (side - 1) + dx : seep.tileX - dx;
      const tileY = far ? seep.tileY - (side - 1) + dy : seep.tileY - dy;
      if (tileX < 0 || tileY < 0) continue;
      if (canPlaceStructure(world, player, typeIndex, tileX, tileY)) return tileY * width + tileX;
    }
  }
  return NO_SITE;
}

/**
 * Top-left tile, on one axis, of a footprint of `side` tiles whose centre is `offset` tiles
 * from the anchor's centre `anchor` (fixed point). On the far half of the map the spiral is
 * mirrored: the site is the mirror image of the one found from the mirrored anchor, so bases
 * at point-symmetric starts get point-symmetric layouts.
 */
function spiralTile(anchor: number, offset: number, side: number, mapSide: number): number {
  const mapLength = mapSide << FP_SHIFT;
  const nearHalf = 2 * anchor < mapLength;
  const fromEdge = nearHalf ? anchor : mapLength - anchor;
  // Rounds the footprint centre to the nearest tile boundary or tile centre that fits the side.
  const tile = (fromEdge + (offset << FP_SHIFT) - (side << (FP_SHIFT - 1)) + HALF_TILE) >> FP_SHIFT;
  return nearHalf ? tile : mapSide - side - tile;
}

/** Map tiles that are impassable or covered by a live structure. */
function markBlockedTiles(world: World, roles: Roles, blocked: Uint8Array): void {
  const { width, passable } = world.config.map;
  for (let t = 0; t < passable.length; t++) blocked[t] = passable[t] === 1 ? 0 : 1;
  for (let i = 0; i < world.highWater; i++) {
    if (world.alive[i] !== 1) continue;
    const side = roles.footprint[world.typeIndex[i]];
    if (side === 0) continue;
    // A structure's centre is tileX * FP_ONE + side * FP_ONE / 2.
    const left = (world.x[i] >> FP_SHIFT) - (side >> 1);
    const top = (world.y[i] >> FP_SHIFT) - (side >> 1);
    for (let ty = top; ty < top + side; ty++) blocked.fill(1, ty * width + left, ty * width + left + side);
  }
}

/** The footprint and the ring of one tile around it are inside the map and not blocked. */
function hasFreeRing(world: World, blocked: Uint8Array, tileX: number, tileY: number, side: number): boolean {
  const { width, height } = world.config.map;
  if (tileX < 1 || tileY < 1 || tileX + side + 1 > width || tileY + side + 1 > height) return false;
  for (let ty = tileY - 1; ty <= tileY + side; ty++) {
    for (let tx = tileX - 1; tx <= tileX + side; tx++) {
      if (blocked[ty * width + tx] === 1) return false;
    }
  }
  return true;
}

/** A resource node lies within NODE_CLEARANCE_TILES (Chebyshev) of the footprint. */
function isNearNode(world: World, tileX: number, tileY: number, side: number): boolean {
  const low = -NODE_CLEARANCE_TILES;
  for (let n = 0; n < world.resourceCount; n++) {
    const dx = world.resourceTileX[n] - tileX;
    const dy = world.resourceTileY[n] - tileY;
    if (dx >= low && dx < side + NODE_CLEARANCE_TILES && dy >= low && dy < side + NODE_CLEARANCE_TILES) return true;
  }
  return false;
}

/** The footprint, grown by LANE_HALF_WIDTH_TILES, touches a harvest lane of the player. */
function isOnHarvestLane(world: World, player: number, roles: Roles, tileX: number, tileY: number, side: number): boolean {
  const left = tileX - LANE_HALF_WIDTH_TILES;
  const top = tileY - LANE_HALF_WIDTH_TILES;
  const right = tileX + side - 1 + LANE_HALF_WIDTH_TILES;
  const bottom = tileY + side - 1 + LANE_HALF_WIDTH_TILES;
  const { width, height } = world.config.map;
  for (let d = 0; d < world.highWater; d++) {
    if (world.alive[d] !== 1 || world.owner[d] !== player || roles.isDropOff[world.typeIndex[d]] !== 1) continue;
    const fromX = mirroredTileOf(world.x[d], width);
    const fromY = mirroredTileOf(world.y[d], height);
    for (let n = 0; n < world.resourceCount; n++) {
      const dx = world.resourceTileX[n] - fromX;
      const dy = world.resourceTileY[n] - fromY;
      const steps = Math.max(Math.abs(dx), Math.abs(dy));
      if (steps > LANE_REACH_TILES) continue;
      // One sample per tile along the longer axis covers every tile the line crosses.
      for (let k = 0; k <= steps; k++) {
        const x = fromX + Math.trunc((dx * k) / Math.max(1, steps));
        const y = fromY + Math.trunc((dy * k) / Math.max(1, steps));
        if (x >= left && x <= right && y >= top && y <= bottom) return true;
      }
    }
  }
  return false;
}

/**
 * The tile, on one axis, that holds the fixed-point `position`. A position on a tile boundary
 * (the centre of an even footprint) goes to the tile on the side of the nearer map edge, so
 * that point-symmetric positions give point-symmetric tiles.
 */
function mirroredTileOf(position: number, mapSide: number): number {
  const nearHalf = 2 * position < (mapSide << FP_SHIFT);
  return nearHalf ? position >> FP_SHIFT : (position - 1) >> FP_SHIFT;
}
