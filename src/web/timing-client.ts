// Page side of sim-worker.ts: runs one timed scenario in a module worker and uploads the timing report.

import { postReport } from './page-ui.ts';
import type { RunOptions } from './run-options.ts';
import type { WorkerResponse, WorkerTimingResult } from './worker-protocol.ts';

export function runTimingWorker(options: RunOptions): Promise<WorkerTimingResult> {
  // The URL names the built file: the build turns src/web/sim-worker.ts into sim-worker.js.
  const worker = new Worker(new URL('./sim-worker.js', import.meta.url), { type: 'module' });
  return new Promise<WorkerTimingResult>((resolve, reject) => {
    worker.addEventListener('message', (event: MessageEvent<WorkerResponse>) => {
      const response = event.data;
      if (response.kind === 'result') resolve(response.result);
      else reject(new Error(`worker: ${response.message}`));
    });
    worker.addEventListener('error', (event: ErrorEvent) => {
      reject(new Error(`worker failed: ${event.message || 'could not load the worker script'}`));
    });
    worker.addEventListener('messageerror', () => reject(new Error('worker sent a message that cannot be read')));
    worker.postMessage(options);
  }).finally(() => worker.terminate());
}

/** Uploads one timing result as a "worker-timing" report and returns the saved file name. */
export function postTimingReport(options: RunOptions, result: WorkerTimingResult): Promise<string> {
  return postReport('worker-timing', {
    name: 'worker-timing',
    userAgent: navigator.userAgent,
    // Without cross-origin isolation, browsers coarsen performance.now() (about 0.1 ms instead of 5 us).
    crossOriginIsolated,
    seed: options.seed,
    unitsPerSide: options.unitsPerSide,
    ...result,
  });
}
