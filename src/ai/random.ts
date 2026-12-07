// Seeded 32-bit random generator of the computer player, built on Math.imul.
// It is separate from the world's stream, so the player never changes the simulation's state.

const STATE_INCREMENT = 0x9e3779b9;
const UINT32_RANGE = 4294967296;
// Bounds above this would make value * bound exceed 2^53 and lose precision.
const MAX_BOUND = 0x200000;

export type AiRandom = { state: number };

export function createAiRandom(seed: number): AiRandom {
  if (!Number.isInteger(seed) || seed < 0 || seed >= UINT32_RANGE) {
    throw new Error(`ai seed must be an unsigned 32-bit integer, got ${String(seed)}`);
  }
  return { state: seed };
}

/** Advances the stream and returns the next unsigned 32-bit value (an additive counter, then a mix). */
export function nextUint32(random: AiRandom): number {
  random.state = (random.state + STATE_INCREMENT) >>> 0;
  let z = random.state;
  z = Math.imul(z ^ (z >>> 16), 0x21f0aaad);
  z = Math.imul(z ^ (z >>> 15), 0x735a2d97);
  return (z ^ (z >>> 15)) >>> 0;
}

/** A uniform integer in [0, bound - 1]. */
export function randomBelow(random: AiRandom, bound: number): number {
  if (!Number.isInteger(bound) || bound < 1 || bound > MAX_BOUND) {
    throw new Error(`randomBelow: bound must be an integer in [1, ${MAX_BOUND}], got ${String(bound)}`);
  }
  // value * bound < 2^53, and dividing by a power of two is exact.
  return Math.floor((nextUint32(random) * bound) / UINT32_RANGE);
}
