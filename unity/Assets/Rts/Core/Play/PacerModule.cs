// Port of src/play/pacer.ts (docs/unity/port-conventions.md).
// The game clock of the match worker (play-spec section 7), as a pure object: given the time,
// the speed and the pause state, it says how many ticks a wake of the worker runs. The worker
// owns the timer; this file reads no clock, so the rules can be tested without one.
// C#: times are real milliseconds (double, conventions 12.1); a speed is an int, and
// ProtocolModule.SPEED_MAX stands for 'max' (never used in arithmetic).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;
using static Rts.Sim.ConstantsModule;
using static Rts.Play.ProtocolModule;

namespace Rts.Play
{
    public static class PacerModule
    {
        /// The timer wakes the worker this often at a numeric speed.
        public const int WAKE_INTERVAL_MS = 4; // integer milliseconds
        /// At speed 'max' one wake runs ticks for this long, then yields so that messages are handled.
        public const int MAX_SPEED_BUDGET_MS = 12; // integer milliseconds
        /// A wake runs at most this many ticks per unit of speed; a larger backlog is dropped.
        /// TS: not exported; internal because class Pacer reads it (as PacerModule.TICKS_PER_WAKE_PER_SPEED).
        internal const int TICKS_PER_WAKE_PER_SPEED = 5;

        /// Ticks due = floor(unpaused time since the last speed change * 30 * speed / 1000), minus the
        /// ticks already planned. The clock starts at `nowMs`.
        public static Pacer CreatePacer(int speed, double nowMs)
        {
            RequireSpeed(speed);
            return new Pacer(speed, nowMs);
        }

        /// TS: compares the Speed union with ===; 'max' is SPEED_MAX.
        internal static void RequireSpeed(int speed)
        {
            if (speed != 1 && speed != 2 && speed != 4 && speed != 8 && speed != SPEED_MAX)
            {
                throw new SimException("speed must be 1, 2, 4, 8 or 'max', got " + speed);
            }
        }
    }

    /// TS: WakePlan = { kind: 'ticks'; ticks } | { kind: 'budget'; untilMs }. One class (conventions 12.5).
    public sealed class WakePlan
    {
        public string kind;    // "ticks" or "budget"
        public int ticks;      // "ticks": run exactly this many ticks (0 while paused or when no tick is due); 0 for "budget"
        public double untilMs; // "budget" (speed SPEED_MAX): run ticks while the time is below it; 0 for "ticks"
    }

    /// TS: the object literal of createPacer; closures become methods, captured lets become private fields.
    public sealed class Pacer
    {
        private int current;          // 1, 2, 4, 8 or ProtocolModule.SPEED_MAX
        private int? pending;         // TS Speed | null: applied at the next wake
        public bool paused { get; private set; } // TS: getter over the captured `let paused`
        /// Start of the running stretch of unpaused time (ms, may have a fraction).
        private double stretchStartMs;
        /// Unpaused time before the running stretch, since the clock started (ms).
        private double earlierMs;
        /// Ticks planned since the clock (re)started.
        private int ticksPlanned;

        internal Pacer(int speed, double nowMs)
        {
            current = speed;
            pending = null;
            paused = false;
            stretchStartMs = nowMs;
            earlierMs = 0.0;
            ticksPlanned = 0;
        }

        /// The speed in effect; a new speed takes effect at the next wake. TS: getter over `current`.
        public int speed { get { return current; } }

        private void RestartClock(double atMs)
        {
            stretchStartMs = atMs;
            earlierMs = 0.0;
            ticksPlanned = 0;
        }

        private double UnpausedMs(double nowMs)
        {
            return earlierMs + (paused ? 0.0 : nowMs - stretchStartMs);
        }

        /// The new speed applies from the next wake, where the clock starts again.
        public void SetSpeed(int next)
        {
            PacerModule.RequireSpeed(next);
            pending = next;
        }

        public void SetPaused(bool next, double nowMs)
        {
            // TS: `typeof next !== 'boolean'` throws "pause must be a boolean"; a C# bool always is one.
            if (next == paused) return;
            if (next) earlierMs = UnpausedMs(nowMs);
            else stretchStartMs = nowMs;
            paused = next;
        }

        /// What this wake runs. Counts the planned ticks as done.
        public WakePlan Wake(double nowMs)
        {
            if (pending != null)
            {
                if (pending.Value != current) RestartClock(nowMs);
                current = pending.Value;
                pending = null;
            }
            if (paused) return new WakePlan { kind = "ticks", ticks = 0 };
            if (current == SPEED_MAX) return new WakePlan { kind = "budget", untilMs = nowMs + PacerModule.MAX_SPEED_BUDGET_MS };
            // Real arithmetic in the TS order: ((unpaused * 30) * current) / 1000; never fold 30 * current / 1000.
            double due = Floor(UnpausedMs(nowMs) * TICKS_PER_SECOND * current / 1000) - ticksPlanned;
            int cap = PacerModule.TICKS_PER_WAKE_PER_SPEED * current;
            if (due > cap)
            {
                RestartClock(nowMs);
                return new WakePlan { kind = "ticks", ticks = cap };
            }
            // due is integer-valued and at most cap here: the cast is exact. It may be negative when the
            // time goes back, as in the TS (node: wake(900) after createPacer(1, 1000) gives -3).
            // C# differs only for a nowMs that is NaN or infinite (TS keeps NaN ticks; the checked cast
            // throws) and when ticksPlanned passes 2^31 without a restart (over 100 days at speed 8).
            int ticks = (int)due;
            ticksPlanned += ticks;
            return new WakePlan { kind = "ticks", ticks = ticks };
        }

        /// Delay of the timer before the next wake: 0 or WAKE_INTERVAL_MS.
        public int NextDelayMs()
        {
            return current == SPEED_MAX && pending == null && !paused ? 0 : PacerModule.WAKE_INTERVAL_MS;
        }
    }
}
