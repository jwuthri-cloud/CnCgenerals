import { hashWorld, step, type World } from '../sim/index.ts';

/** Golden hashes are sampled every 30 ticks (one simulated second). */
export const HASH_INTERVAL_TICKS = 30;

/**
 * Steps `world` forward `ticks` times. Returns `hashWorld` taken before the first step and
 * after every `HASH_INTERVAL_TICKS` steps: element k is the hash at tick start + 30 * k,
 * so 1,500 ticks give 51 hashes.
 */
export function collectHashes(world: World, ticks: number): number[] {
  if (!Number.isInteger(ticks) || ticks < 0 || ticks % HASH_INTERVAL_TICKS !== 0) {
    throw new Error(`ticks must be a non-negative multiple of ${HASH_INTERVAL_TICKS}, got ${ticks}`);
  }
  const hashes = [hashWorld(world)];
  for (let i = 1; i <= ticks; i++) {
    step(world);
    if (i % HASH_INTERVAL_TICKS === 0) hashes.push(hashWorld(world));
  }
  return hashes;
}
