// The game clock of the match worker (play-spec section 7), as a pure object: given the time,
// the speed and the pause state, it says how many ticks a wake of the worker runs. The worker
// owns the timer; this file reads no clock, so the rules can be tested in Node.

import { TICKS_PER_SECOND } from '../sim/index.ts';
import type { Speed } from './protocol.ts';

/** The timer wakes the worker this often at a numeric speed. */
export const WAKE_INTERVAL_MS = 4;
/** At speed 'max' one wake runs ticks for this long, then yields so that messages are handled. */
export const MAX_SPEED_BUDGET_MS = 12;
/** A wake runs at most this many ticks per unit of speed; a larger backlog is dropped. */
const TICKS_PER_WAKE_PER_SPEED = 4;

export type WakePlan =
  /** Run exactly this many ticks (0 while paused or when no tick is due). */
  | { kind: 'ticks'; ticks: number }
  /** Speed 'max': run ticks while the time is below `untilMs`. */
  | { kind: 'budget'; untilMs: number };

export type Pacer = {
  /** The speed in effect; a new speed takes effect at the next wake. */
  readonly speed: Speed;
  readonly paused: boolean;
  /** The new speed applies from the next wake, where the clock starts again. */
  setSpeed(speed: Speed): void;
  setPaused(paused: boolean, nowMs: number): void;
  /** What this wake runs. Counts the planned ticks as done. */
  wake(nowMs: number): WakePlan;
  /** Delay of the timer before the next wake. */
  nextDelayMs(): number;
};

/**
 * Ticks due = floor(unpaused time since the last speed change * 30 * speed / 1000), minus the
 * ticks already planned. The clock starts at `nowMs`.
 */
export function createPacer(speed: Speed, nowMs: number): Pacer {
  requireSpeed(speed);
  let current: Speed = speed;
  let pending: Speed | null = null;
  let paused = false;
  /** Start of the running stretch of unpaused time. */
  let stretchStartMs = nowMs;
  /** Unpaused time before the running stretch, since the clock started. */
  let earlierMs = 0;
  let ticksPlanned = 0;

  function restartClock(atMs: number): void {
    stretchStartMs = atMs;
    earlierMs = 0;
    ticksPlanned = 0;
  }

  function unpausedMs(nowMs: number): number {
    return earlierMs + (paused ? 0 : nowMs - stretchStartMs);
  }

  return {
    get speed() {
      return current;
    },
    get paused() {
      return paused;
    },
    setSpeed(next) {
      requireSpeed(next);
      pending = next;
    },
    setPaused(next, nowMs) {
      if (typeof next !== 'boolean') throw new Error(`pause must be a boolean, got ${String(next)}`);
      if (next === paused) return;
      if (next) earlierMs = unpausedMs(nowMs);
      else stretchStartMs = nowMs;
      paused = next;
    },
    wake(nowMs) {
      if (pending !== null) {
        if (pending !== current) restartClock(nowMs);
        current = pending;
        pending = null;
      }
      if (paused) return { kind: 'ticks', ticks: 0 };
      if (current === 'max') return { kind: 'budget', untilMs: nowMs + MAX_SPEED_BUDGET_MS };
      const due = Math.floor((unpausedMs(nowMs) * TICKS_PER_SECOND * current) / 1000) - ticksPlanned;
      const cap = TICKS_PER_WAKE_PER_SPEED * current;
      if (due > cap) {
        restartClock(nowMs);
        return { kind: 'ticks', ticks: cap };
      }
      ticksPlanned += due;
      return { kind: 'ticks', ticks: due };
    },
    nextDelayMs() {
      return current === 'max' && pending === null && !paused ? 0 : WAKE_INTERVAL_MS;
    },
  };
}

function requireSpeed(speed: Speed): void {
  if (speed !== 1 && speed !== 2 && speed !== 4 && speed !== 8 && speed !== 'max') {
    throw new Error(`speed must be 1, 2, 4, 8 or 'max', got ${String(speed)}`);
  }
}
