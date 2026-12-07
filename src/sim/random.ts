// The world's random stream: a 32-bit generator (mulberry32 style) built on Math.imul.
// Its state is any unsigned 32-bit value, so every seed is valid.

const STATE_INCREMENT = 0x6d2b79f5;

/** Initial random state for a seed: the seed itself, mixed so that nearby seeds diverge. */
export function seedRandom(seed: number): number {
  let z = (seed ^ 0x9e3779b9) >>> 0;
  z = Math.imul(z ^ (z >>> 16), 0x85ebca6b);
  z = Math.imul(z ^ (z >>> 13), 0xc2b2ae35);
  return (z ^ (z >>> 16)) >>> 0;
}

/** Advances the stream held in `owner.random` and returns the next unsigned 32-bit value. */
export function nextRandom(owner: { random: number }): number {
  const state = (owner.random + STATE_INCREMENT) >>> 0;
  owner.random = state;
  let t = Math.imul(state ^ (state >>> 15), state | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return (t ^ (t >>> 14)) >>> 0;
}
