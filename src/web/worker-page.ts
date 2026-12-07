// Tick timing test in a Web Worker: start sim-worker, show its timing summary,
// then upload it to the dev server.

import { errorMessage, formatHash, setStatus, setText } from './page-ui.ts';
import { readRunOptions } from './run-options.ts';
import { postTimingReport, runTimingWorker } from './timing-client.ts';
import type { WorkerTimingResult } from './worker-protocol.ts';

function formatMs(ms: number): string {
  return `${ms.toFixed(3)} ms`;
}

function showResult(result: WorkerTimingResult): void {
  setText('ticks', String(result.ticks));
  setText('first-tick', formatMs(result.firstTickMs));
  setText('p50', formatMs(result.p50Ms));
  setText('p95', formatMs(result.p95Ms));
  setText('p99', formatMs(result.p99Ms));
  setText('max', formatMs(result.maxMs));
  setText('mean', formatMs(result.meanMs));
  setText('final-hash', formatHash(result.finalHash));
}

async function main(): Promise<void> {
  setStatus('RUNNING');
  setText('user-agent', navigator.userAgent);
  setText('isolated', String(crossOriginIsolated));
  const options = readRunOptions(location.search);
  setText('options', `seed ${options.seed}, ${options.unitsPerSide} units per side, ${options.ticks} ticks`);

  const result = await runTimingWorker(options);
  showResult(result);
  setText('report-file', await postTimingReport(options, result));
  setStatus('DONE');
}

main().catch((error: unknown) => {
  console.error(error);
  setStatus('ERROR', errorMessage(error));
});
