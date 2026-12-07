// Conversions between the fixed point of the simulation and the world units of the page
// (play-spec section 4: 1 world unit = 1 tile = 1024 fixed-point units).

import { FP_ONE } from '../sim/index.ts';

/** Steps of a full turn of the simulation's `facing`. */
const FACING_STEPS = 1024;

export function toWorld(fixed: number): number {
  return fixed / FP_ONE;
}

/** floor(world * 1024), clamped to [0, tiles * 1024 - 1], so the result is a point inside the map. */
export function toFixedPoint(world: number, tiles: number): number {
  if (!Number.isFinite(world)) throw new Error(`toFixedPoint: world position must be finite, got ${world}`);
  if (!Number.isInteger(tiles) || tiles < 1) throw new Error(`toFixedPoint: tiles must be a positive integer, got ${tiles}`);
  const fixed = Math.floor(world * FP_ONE);
  return Math.min(Math.max(fixed, 0), tiles * FP_ONE - 1);
}

/** 0 points to +x and a quarter turn (256) to +z. */
export function facingToRadians(facing: number): number {
  return (facing * 2 * Math.PI) / FACING_STEPS;
}
