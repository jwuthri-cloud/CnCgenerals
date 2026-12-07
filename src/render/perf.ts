// Frame-time measurement for the render benchmark. Contract: docs/spike/render-spec.md, section 6.
//
// cpuMs is JavaScript plus WebGL command encoding only: WebGL calls are asynchronous, so GPU execution shows up
// in frameMs (rAF pacing), not in cpuMs. When the timer-query extension is available, the GPU time of each
// frame is sampled as well (gpuMs). Treat gpuMs as a relative number for comparing configurations: the gate
// is decided by frameMs.
import { SceneInstrumentation } from '@babylonjs/core/Instrumentation/sceneInstrumentation.js';
import { EngineInstrumentation } from '@babylonjs/core/Instrumentation/engineInstrumentation.js';
// The GPU frame timer: the counter comes from the abstract-engine extension, the WebGL queries from engine.query.
import '@babylonjs/core/Engines/AbstractEngine/abstractEngine.timeQuery.js';
import '@babylonjs/core/Engines/Extensions/engine.query.js';
import type { Scene } from '@babylonjs/core/scene.js';
import type { PerfResult, PerfStats, RenderContext } from './types.ts';

export type PerfMeter = {
  /**
   * Records one frame. Call it at the end of every requestAnimationFrame callback, after scene.render(),
   * with the callback's timestamp and the CPU time of the whole callback. Calls after the end are ignored.
   */
  frame(frameStartMs: number, cpuMs: number): void;
  readonly done: boolean;
  /** The measurement; throws until `done`. */
  result(): PerfResult;
  /** Why the measured timing is not a valid benchmark, or null when it is valid. Throws until `done`. */
  invalidReason(): InvalidTiming | null;
};

/**
 * 'hidden': the page was not visible for a part of the run; the same run is valid once the page stays on screen.
 * 'throttled': the browser slowed requestAnimationFrame although the page reported itself visible.
 */
export type InvalidTiming = { kind: 'hidden' | 'throttled'; message: string };

const WARMUP_MS = 5000;
const OVER_16_MS = 16.7;
const OVER_33_MS = 33.4;
/** Initial sample capacity per measured second; the buffers double if the frame rate is higher. */
const EXPECTED_FRAMES_PER_SECOND = 240;
/**
 * A browser throttles requestAnimationFrame for a page that is not on screen, sometimes without setting
 * document.hidden. A run below half of 60 fps, or with a median frame above 50 ms, is treated as throttled.
 */
const MIN_VALID_FRAME_RATE = 30;
const MAX_VALID_MEDIAN_FRAME_MS = 50;
const NANOSECONDS_PER_MS = 1e6;

/** Growable sample buffer: allocates only when it doubles, never per frame. */
type Samples = { values: Float64Array; length: number };

function pushSample(samples: Samples, value: number): void {
  if (samples.length === samples.values.length) {
    const grown = new Float64Array(samples.values.length * 2);
    grown.set(samples.values);
    samples.values = grown;
  }
  samples.values[samples.length++] = value;
}

/** Nearest-rank percentile of an ascending array. */
function percentile(sorted: Float64Array, p: number): number {
  return sorted[Math.max(1, Math.ceil((p / 100) * sorted.length)) - 1];
}

function summarize(samples: Samples): PerfStats {
  const sorted = samples.values.slice(0, samples.length).sort();
  let total = 0;
  for (const value of sorted) total += value;
  return {
    p50: percentile(sorted, 50),
    p95: percentile(sorted, 95),
    p99: percentile(sorted, 99),
    max: sorted[sorted.length - 1],
    mean: total / sorted.length,
  };
}

/**
 * Allocated GPU particle slots over all systems: the particle instances the GPU draws every frame. Scene.
 * getActiveParticles() stays 0 in Babylon 9.35 (nothing feeds its counter), so the systems are asked directly.
 * For a GPU system, getActiveCount() grows to the emit-rate steady state and never shrinks, so this is a
 * constant of the configuration, not the number of live particles on screen.
 */
function countActiveParticles(scene: Scene): number {
  let total = 0;
  for (const system of scene.particleSystems) total += system.getActiveCount();
  return total;
}

/** Values read when the measurement ends, so they describe the measured run. */
type FinalState = Pick<
  PerfResult,
  'gpuMs' | 'drawCalls' | 'activeParticles' | 'canvas' | 'devicePixelRatio' | 'effectiveDpr' | 'hidden'
>;

export function createPerfMeter(ctx: RenderContext): PerfMeter {
  const { engine, scene, options } = ctx;
  // The instrumentation resets the engine's draw-call counter before every scene.render().
  const instrumentation = new SceneInstrumentation(scene);
  const gpu = createGpuTimer(ctx);
  const capacity = Math.ceil(options.seconds * EXPECTED_FRAMES_PER_SECOND);
  const frameMs: Samples = { values: new Float64Array(capacity), length: 0 };
  const cpuMs: Samples = { values: new Float64Array(capacity), length: 0 };
  let previousFrameMs = Number.NaN;
  let measureStartMs = Number.NaN;
  let measureEndMs = Number.NaN;
  let over16 = 0;
  let over33 = 0;
  let final: FinalState | null = null;

  // document.hidden at the end is part of the result; a hidden period at any time also invalidates the run.
  let wasHidden = document.hidden;
  const onVisibilityChange = (): void => {
    if (document.hidden) wasHidden = true;
  };
  document.addEventListener('visibilitychange', onVisibilityChange);

  const finish = (): void => {
    final = {
      gpuMs: gpu === null ? null : gpu.finish(),
      drawCalls: instrumentation.drawCallsCounter.current,
      activeParticles: countActiveParticles(scene),
      canvas: [engine.getRenderWidth(true), engine.getRenderHeight(true)],
      devicePixelRatio: window.devicePixelRatio,
      effectiveDpr: 1 / engine.getHardwareScalingLevel(),
      hidden: document.hidden,
    };
    instrumentation.dispose();
    document.removeEventListener('visibilitychange', onVisibilityChange);
  };

  const result = (): PerfResult => {
    if (final === null) throw new Error('perf meter: the measurement has not finished');
    if (frameMs.length === 0) throw new Error('perf meter: no frame was measured');
    return {
      options,
      frames: frameMs.length,
      frameMs: summarize(frameMs),
      cpuMs: summarize(cpuMs),
      over16,
      over33,
      renderer: engine.getGlInfo().renderer,
      userAgent: navigator.userAgent,
      ...final,
    };
  };

  return {
    frame(frameStartMs: number, frameCpuMs: number): void {
      if (final !== null) return;
      if (Number.isNaN(previousFrameMs)) {
        // The first frame has no delta; the warm-up starts here.
        previousFrameMs = frameStartMs;
        measureStartMs = frameStartMs + WARMUP_MS;
        measureEndMs = measureStartMs + options.seconds * 1000;
        return;
      }
      const deltaMs = frameStartMs - previousFrameMs;
      previousFrameMs = frameStartMs;
      if (frameStartMs < measureStartMs) return;
      if (frameStartMs >= measureEndMs) {
        finish();
        return;
      }
      pushSample(frameMs, deltaMs);
      pushSample(cpuMs, frameCpuMs);
      gpu?.sample();
      if (deltaMs > OVER_16_MS) over16++;
      if (deltaMs > OVER_33_MS) over33++;
    },
    get done(): boolean {
      return final !== null;
    },
    result,
    invalidReason(): InvalidTiming | null {
      const measured = result();
      if (wasHidden || measured.hidden) return { kind: 'hidden', message: 'the page was hidden during the measurement' };
      const minFrames = MIN_VALID_FRAME_RATE * options.seconds;
      if (measured.frames < minFrames || measured.frameMs.p50 > MAX_VALID_MEDIAN_FRAME_MS) {
        return {
          kind: 'throttled',
          message:
            `rAF throttled: ${measured.frames} frames in ${options.seconds} s, median frame ` +
            `${measured.frameMs.p50.toFixed(1)} ms (valid: at least ${minFrames} frames, median at most ` +
            `${MAX_VALID_MEDIAN_FRAME_MS} ms); keep the page on screen`,
        };
      }
      return null;
    },
  };
}

/**
 * GPU time between engine.beginFrame() and endFrame(), from the timer-query extension. Query results arrive a
 * few frames late, so not every frame gets a sample. Null when the extension is missing. `finish` returns the
 * statistics, or null when the timer returned no sample.
 */
function createGpuTimer(ctx: RenderContext): { sample(): void; finish(): PerfStats | null } | null {
  if (!ctx.engine.getCaps().timerQuery) return null;
  const instrumentation = new EngineInstrumentation(ctx.engine);
  instrumentation.captureGPUFrameTime = true;
  const counter = instrumentation.gpuFrameTimeCounter;
  const samples: Samples = { values: new Float64Array(Math.ceil(ctx.options.seconds * EXPECTED_FRAMES_PER_SECOND)), length: 0 };
  let seenCount = counter.count;
  return {
    sample(): void {
      if (counter.count === seenCount) return;
      seenCount = counter.count;
      pushSample(samples, counter.current / NANOSECONDS_PER_MS);
    },
    finish(): PerfStats | null {
      // Disposing the instrumentation does not stop the engine's own frame-time queries.
      instrumentation.captureGPUFrameTime = false;
      instrumentation.dispose();
      return samples.length === 0 ? null : summarize(samples);
    },
  };
}
