// Gate run: every browser check of the spike from one link (docs/spike/spike-log.md).
//
//   /gate.html          simulation checks in workers, then the render chain:
//                       1. determinism: hash sequences of SEEDS seeds (report "gate-hash"; compare them with
//                          Node: node bench/gate-report.ts)
//                       2. tick timing at 500 and 1,000 units (reports "worker-timing")
//   /gate.html?step=N   opens render run N of RENDER_RUNS; each run comes back here with step=N+1. After the
//                       last run the page shows DONE.
//
// quick=1 shortens every part to a smoke test of the chain; its numbers are not gate results.

import { HASH_INTERVAL_TICKS } from '../scenario/hash-sequence.ts';
import type { HashWorkerRequest, HashWorkerResponse } from './hash-worker.ts';
import { errorMessage, postReport, setStatus, setText } from './page-ui.ts';
import type { RunOptions } from './run-options.ts';
import { postTimingReport, runTimingWorker } from './timing-client.ts';

type GateSize = {
  seeds: number;
  hashTicks: number;
  timingTicks: number;
  /** Measured seconds of the two gate render runs, and of each comparison run. */
  gateSeconds: number;
  comparisonSeconds: number;
};

/** hashTicks: the gate asks for 10,000 ticks; hashes are taken every 30 ticks, so the run is 10,020 ticks long. */
const FULL_SIZE: GateSize = { seeds: 20, hashTicks: 10_020, timingTicks: 3_000, gateSeconds: 30, comparisonSeconds: 10 };
const QUICK_SIZE: GateSize = { seeds: 2, hashTicks: 300, timingTicks: 300, gateSeconds: 2, comparisonSeconds: 2 };

/** The determinism and timing scenarios: 250 units per side = 500 units, the gate's unit count. */
const UNITS_PER_SIDE = 250;
const TIMING_UNITS_PER_SIDE = [250, 500];
const TIMING_SEED = 1;
const HASH_WORKERS = 4;

/**
 * Render runs in order. The first two are the gate scene at 500 and 1,000 units. The others switch one part
 * off, or lower the resolution, at 500 units: they show what each part costs.
 */
function renderRuns(size: GateSize): string[] {
  const gate = `bench=1&seconds=${size.gateSeconds}`;
  const comparison = `bench=1&units=500&seconds=${size.comparisonSeconds}`;
  return [
    `${gate}&units=500`,
    `${gate}&units=1000`,
    `${comparison}&shadows=0`,
    `${comparison}&bloom=0`,
    `${comparison}&particles=0`,
    `${comparison}&maxDpr=1`,
  ];
}

type GateRequest = { quick: boolean; step: number | null };

function readGateRequest(search: string): GateRequest {
  const request: GateRequest = { quick: false, step: null };
  for (const [key, raw] of new URLSearchParams(search)) {
    if (key === 'quick' && (raw === '1' || raw === '0')) {
      request.quick = raw === '1';
    } else if (key === 'step' && /^\d+$/.test(raw)) {
      request.step = Number(raw);
    } else {
      throw new Error(`bad query parameter "${key}=${raw}"; known: quick=1|0, step=<number>`);
    }
  }
  return request;
}

function gatePath(step: number, quick: boolean): string {
  return `/gate.html?step=${step}${quick ? '&quick=1' : ''}`;
}

type HashRun = { seed: number; hashes: number[] };

/** Runs every seed on a small pool of workers and returns the hash sequences in seed order. */
function collectHashRuns(size: GateSize): Promise<HashRun[]> {
  const seeds = Array.from({ length: size.seeds }, (_, i) => i + 1);
  const runs: HashRun[] = [];
  let nextIndex = 0;

  return new Promise((resolve, reject) => {
    const workers: Worker[] = [];
    const stop = (): void => {
      for (const worker of workers) worker.terminate();
    };
    const fail = (error: Error): void => {
      stop();
      reject(error);
    };
    const giveWork = (worker: Worker): void => {
      if (nextIndex === seeds.length) return;
      const request: HashWorkerRequest = { seed: seeds[nextIndex++], unitsPerSide: UNITS_PER_SIDE, ticks: size.hashTicks };
      worker.postMessage(request);
    };

    for (let i = 0; i < Math.min(HASH_WORKERS, seeds.length); i++) {
      // The URL names the built file: the build turns src/web/hash-worker.ts into hash-worker.js.
      const worker = new Worker(new URL('./hash-worker.js', import.meta.url), { type: 'module' });
      workers.push(worker);
      worker.addEventListener('message', (event: MessageEvent<HashWorkerResponse>) => {
        const response = event.data;
        if (response.kind === 'error') {
          fail(new Error(`seed ${response.seed}: ${response.message}`));
          return;
        }
        runs.push({ seed: response.seed, hashes: response.hashes });
        setText('determinism', `${runs.length} / ${seeds.length} seeds`);
        if (runs.length === seeds.length) {
          stop();
          resolve(runs.sort((a, b) => a.seed - b.seed));
        } else {
          giveWork(worker);
        }
      });
      worker.addEventListener('error', (event: ErrorEvent) => {
        fail(new Error(`hash worker failed: ${event.message || 'could not load the worker script'}`));
      });
      giveWork(worker);
    }
  });
}

async function runDeterminism(size: GateSize): Promise<void> {
  setText('determinism', `0 / ${size.seeds} seeds`);
  const runs = await collectHashRuns(size);
  const file = await postReport('gate-hash', {
    name: 'gate-hash',
    userAgent: navigator.userAgent,
    unitsPerSide: UNITS_PER_SIDE,
    ticks: size.hashTicks,
    hashIntervalTicks: HASH_INTERVAL_TICKS,
    runs,
  });
  setText('determinism', `${size.seeds} seeds x ${size.hashTicks} ticks, saved as ${file}`);
}

async function runTiming(size: GateSize): Promise<void> {
  const lines: string[] = [];
  // One after the other, and after the hash workers have stopped: nothing else may load the CPU.
  for (const unitsPerSide of TIMING_UNITS_PER_SIDE) {
    setText('timing', [...lines, `${2 * unitsPerSide} units: running`].join('; '));
    const options: RunOptions = { seed: TIMING_SEED, unitsPerSide, ticks: size.timingTicks };
    const result = await runTimingWorker(options);
    await postTimingReport(options, result);
    lines.push(`${2 * unitsPerSide} units: p95 ${result.p95Ms.toFixed(3)} ms, first tick ${result.firstTickMs.toFixed(1)} ms`);
  }
  setText('timing', lines.join('; '));
}

async function main(): Promise<void> {
  setText('user-agent', navigator.userAgent);
  const request = readGateRequest(location.search);
  const size = request.quick ? QUICK_SIZE : FULL_SIZE;
  const runs = renderRuns(size);

  if (request.step === null) {
    setStatus('RUNNING');
    setText('render', `not started (${runs.length} runs)`);
    await runDeterminism(size);
    await runTiming(size);
    location.assign(gatePath(0, request.quick));
    return;
  }
  if (request.step < runs.length) {
    const next = encodeURIComponent(gatePath(request.step + 1, request.quick));
    location.replace(`/render.html?${runs[request.step]}&next=${next}`);
    return;
  }
  setText('determinism', 'done');
  setText('timing', 'done');
  setText('render', `${runs.length} runs done`);
  setStatus('DONE');
}

main().catch((error: unknown) => {
  console.error(error);
  setStatus('ERROR', errorMessage(error));
});
