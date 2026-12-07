// The frame times of the last frames of the match page, for the debug state (play-spec section 13) and
// the frame-rate readout of the top bar. Pure: the page passes the times and the visibility.
import { summarizeTimings } from '../timing-stats.ts';

export type FrameTimeStats = {
  /** requestAnimationFrame intervals. */
  p50Ms: number;
  p95Ms: number;
  maxMs: number;
  /** CPU time of the frame callback (JavaScript and WebGL command encoding). */
  cpuP95Ms: number;
  samples: number;
  /** A sample of the window was taken while the page was hidden or just after: its times are not valid. */
  hidden: boolean;
};

export type FrameTimes = {
  /** One frame: its interval since the frame before, its CPU time, and whether the page was hidden around it. */
  add(intervalMs: number, cpuMs: number, hidden: boolean): void;
  /** Frames per second over the last `recent` frames; 0 before the first frame. */
  frameRate(recent: number): number;
  /** Null before the first frame. */
  stats(): FrameTimeStats | null;
};

export function createFrameTimes(capacity: number): FrameTimes {
  if (!Number.isInteger(capacity) || capacity < 1) throw new Error(`frame times: capacity must be a positive integer, got ${capacity}`);
  const intervals = new Float64Array(capacity);
  const cpu = new Float64Array(capacity);
  const hiddenFlags = new Uint8Array(capacity);
  let next = 0;
  let count = 0;

  function check(name: string, value: number): void {
    if (!Number.isFinite(value) || value < 0) throw new Error(`frame times: ${name} must be a finite number >= 0, got ${value}`);
  }

  return {
    add(intervalMs, cpuMs, hidden) {
      check('interval', intervalMs);
      check('CPU time', cpuMs);
      intervals[next] = intervalMs;
      cpu[next] = cpuMs;
      hiddenFlags[next] = hidden ? 1 : 0;
      next = (next + 1) % capacity;
      count = Math.min(capacity, count + 1);
    },
    frameRate(recent) {
      if (!Number.isInteger(recent) || recent < 1) throw new Error(`frame times: recent must be a positive integer, got ${recent}`);
      const frames = Math.min(recent, count);
      let total = 0;
      for (let k = 1; k <= frames; k++) total += intervals[(next - k + capacity) % capacity];
      return total > 0 ? (1000 * frames) / total : 0;
    },
    stats() {
      if (count === 0) return null;
      const frame = summarizeTimings(intervals.subarray(0, count));
      return {
        p50Ms: frame.p50Ms,
        p95Ms: frame.p95Ms,
        maxMs: frame.maxMs,
        cpuP95Ms: summarizeTimings(cpu.subarray(0, count)).p95Ms,
        samples: count,
        hidden: hiddenFlags.subarray(0, count).includes(1),
      };
    },
  };
}
