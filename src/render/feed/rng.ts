// Small deterministic integer generator for the mock feed: a Weyl sequence mixed by an integer hash.
// It allocates nothing per call, so it is safe inside per-tick loops.

export type Rng = {
  /** Uniform float in [0, 1). */
  next(): number;
  /** Uniform integer in [0, n). n must be a positive integer. */
  int(n: number): number;
};

const WEYL_STEP = 0x9e3779b9;
const U32_RANGE = 4294967296;

export function createRng(seed: number): Rng {
  if (!Number.isInteger(seed)) throw new Error(`rng seed must be an integer, got ${seed}`);
  let state = seed | 0;

  /** Uniform unsigned 32-bit integer. */
  function nextU32(): number {
    state = (state + WEYL_STEP) | 0;
    let z = state;
    z = Math.imul(z ^ (z >>> 16), 0x85ebca6b);
    z = Math.imul(z ^ (z >>> 13), 0xc2b2ae35);
    return (z ^ (z >>> 16)) >>> 0;
  }

  function next(): number {
    return nextU32() / U32_RANGE;
  }

  function int(n: number): number {
    return Math.floor(next() * n);
  }

  return { next, int };
}
