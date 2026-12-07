// Small 32-bit integer random generator for map generation (mulberry32 mixing).
// Integer-only and engine-independent, so the same seed gives the same map everywhere.

export type Random = {
  nextUint32(): number;
  nextInt(bound: number): number; // uniform-ish integer in [0, bound)
};

const MAX_UINT32 = 0xffffffff;

export function createRandom(seed: number): Random {
  if (!Number.isInteger(seed) || seed < 0 || seed > MAX_UINT32) {
    throw new Error(`random seed must be an unsigned 32-bit integer, got ${seed}`);
  }
  let state = seed | 0;

  function nextUint32(): number {
    state = (state + 0x6d2b79f5) | 0;
    let mixed = Math.imul(state ^ (state >>> 15), state | 1);
    mixed ^= mixed + Math.imul(mixed ^ (mixed >>> 7), mixed | 61);
    return (mixed ^ (mixed >>> 14)) >>> 0;
  }

  function nextInt(bound: number): number {
    if (!Number.isInteger(bound) || bound < 1 || bound > MAX_UINT32) {
      throw new Error(`random bound must be an integer in [1, ${MAX_UINT32}], got ${bound}`);
    }
    return nextUint32() % bound;
  }

  return { nextUint32, nextInt };
}
