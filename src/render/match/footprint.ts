// Heights of a square footprint on the ground, shared by the structures, their selection squares and the ghost,
// so that all three sit at the same level.

/** A structure's base slab rises this far above the highest ground corner of its footprint. */
export const SLAB_RISE = 0.12;

export type FootprintGround = { min: number; max: number };

/**
 * Lowest and highest ground height over the corners of a footprint whose corner (x0, z0) and side are whole
 * tiles; writes and returns `out`. The ground is bilinear inside a tile, so its extremes lie on the corners.
 */
export function footprintGround(
  heightAt: (x: number, z: number) => number,
  x0: number,
  z0: number,
  side: number,
  out: FootprintGround,
): FootprintGround {
  out.min = Infinity;
  out.max = -Infinity;
  for (let dz = 0; dz <= side; dz++) {
    for (let dx = 0; dx <= side; dx++) {
      const height = heightAt(x0 + dx, z0 + dz);
      if (height < out.min) out.min = height;
      if (height > out.max) out.max = height;
    }
  }
  return out;
}
