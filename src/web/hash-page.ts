// Determinism test on the main thread: run the two-army scenario and record hashWorld
// every HASH_INTERVAL_TICKS ticks, then upload the hash sequence to the dev server.

import { buildScenario, startScenario } from '../scenario/index.ts';
import { HASH_INTERVAL_TICKS } from '../scenario/hash-sequence.ts';
import { hashWorld, step } from '../sim/index.ts';
import type { World } from '../sim/index.ts';
import { errorMessage, formatHash, yieldToBrowser, postReport, setStatus, setText } from './page-ui.ts';
import { readRunOptions } from './run-options.ts';
import type { RunOptions } from './run-options.ts';

// Ticks per chunk between screen updates; the result does not depend on it.
const TICKS_PER_CHUNK = 150;
const SHOWN_HASHES = 5;

/** Returns hashes[k] = hashWorld at tick k * HASH_INTERVAL_TICKS, from tick 0 up to options.ticks. */
async function runAndHash(world: World, options: RunOptions): Promise<number[]> {
  const hashes = [hashWorld(world)];
  for (let done = 0; done < options.ticks; ) {
    const chunkEnd = Math.min(done + TICKS_PER_CHUNK, options.ticks);
    for (; done < chunkEnd; done += 1) {
      step(world);
      if (world.tick % HASH_INTERVAL_TICKS === 0) hashes.push(hashWorld(world));
    }
    setText('progress', `${done} / ${options.ticks} ticks`);
    await yieldToBrowser();
  }
  return hashes;
}

function formatHashList(hashes: readonly number[]): string {
  return hashes.map(formatHash).join(' ');
}

async function main(): Promise<void> {
  setStatus('RUNNING');
  setText('user-agent', navigator.userAgent);
  const options = readRunOptions(location.search);
  setText('options', `seed ${options.seed}, ${options.unitsPerSide} units per side`);
  await yieldToBrowser();

  const world = startScenario(buildScenario({ seed: options.seed, unitsPerSide: options.unitsPerSide }));
  const hashes = await runAndHash(world, options);
  const finalHash = hashWorld(world);

  setText('ticks', String(world.tick));
  setText('final-hash', formatHash(finalHash));
  setText('first-hashes', formatHashList(hashes.slice(0, SHOWN_HASHES)));
  setText('last-hashes', formatHashList(hashes.slice(-SHOWN_HASHES)));

  const file = await postReport('hash', {
    name: 'hash',
    userAgent: navigator.userAgent,
    seed: options.seed,
    unitsPerSide: options.unitsPerSide,
    ticks: options.ticks,
    hashIntervalTicks: HASH_INTERVAL_TICKS,
    hashes,
    finalHash,
  });
  setText('report-file', file);
  setStatus('DONE');
}

main().catch((error: unknown) => {
  console.error(error);
  setStatus('ERROR', errorMessage(error));
});
