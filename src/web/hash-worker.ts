// Module worker: runs the two-army scenario for one seed and answers with hashWorld every
// HASH_INTERVAL_TICKS ticks (collectHashes). One request, one response; the worker can be reused.

import { collectHashes } from '../scenario/hash-sequence.ts';
import { buildScenario, startScenario } from '../scenario/index.ts';
import type { RunOptions } from './run-options.ts';

export type HashWorkerRequest = RunOptions;

export type HashWorkerResponse =
  | { kind: 'result'; seed: number; hashes: number[] }
  | { kind: 'error'; seed: number; message: string };

self.addEventListener('message', (event: MessageEvent<HashWorkerRequest>) => {
  const { seed, unitsPerSide, ticks } = event.data;
  let response: HashWorkerResponse;
  try {
    const world = startScenario(buildScenario({ seed, unitsPerSide }));
    response = { kind: 'result', seed, hashes: collectHashes(world, ticks) };
  } catch (error) {
    response = { kind: 'error', seed, message: error instanceof Error ? error.message : String(error) };
  }
  self.postMessage(response);
});
