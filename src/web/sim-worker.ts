// Module worker: runs the two-army scenario as fast as it can and times every step.
// Answers one WorkerRequest with one WorkerResponse.

import { buildScenario, startScenario } from '../scenario/index.ts';
import { hashWorld, step } from '../sim/index.ts';
import { summarizeTimings } from './timing-stats.ts';
import type { WorkerRequest, WorkerResponse, WorkerTimingResult } from './worker-protocol.ts';

function runTimed(request: WorkerRequest): WorkerTimingResult {
  const world = startScenario(buildScenario({ seed: request.seed, unitsPerSide: request.unitsPerSide }));
  const samplesMs = new Float64Array(request.ticks);
  for (let i = 0; i < request.ticks; i += 1) {
    const started = performance.now();
    step(world);
    samplesMs[i] = performance.now() - started;
  }
  return {
    ticks: request.ticks,
    // The scenario issues its commands for tick 0, so the first step builds the flow fields.
    firstTickMs: samplesMs[0],
    ...summarizeTimings(samplesMs),
    finalHash: hashWorld(world),
  };
}

self.addEventListener('message', (event: MessageEvent<WorkerRequest>) => {
  let response: WorkerResponse;
  try {
    response = { kind: 'result', result: runTimed(event.data) };
  } catch (error) {
    response = { kind: 'error', message: error instanceof Error ? error.message : String(error) };
  }
  self.postMessage(response);
});
