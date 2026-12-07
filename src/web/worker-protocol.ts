// Messages between worker-page.ts and sim-worker.ts.

import type { RunOptions } from './run-options.ts';
import type { TimingSummary } from './timing-stats.ts';

export type WorkerRequest = RunOptions;

export type WorkerTimingResult = TimingSummary & {
  ticks: number;
  firstTickMs: number;
  finalHash: number;
};

export type WorkerResponse =
  | { kind: 'result'; result: WorkerTimingResult }
  | { kind: 'error'; message: string };
