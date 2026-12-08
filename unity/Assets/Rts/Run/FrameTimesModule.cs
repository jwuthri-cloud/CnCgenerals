// Port of src/web/play/frame-times.ts (docs/unity/port-conventions.md).
// The frame times of the last frames of the match, for the debug state and the frame-rate readout of the top bar.
// Pure: the caller passes the times and the visibility.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;
using static Rts.Run.TimingStatsModule;

namespace Rts.Run
{
    public static class FrameTimesModule
    {
        public static FrameTimes CreateFrameTimes(int capacity)
        {
            // JS: Number.isInteger is always true for an int; only the range check is left.
            if (capacity < 2) throw new SimException("frame times: capacity must be a positive integer, got " + capacity);
            return new FrameTimes(capacity);
        }
    }

    public sealed class FrameTimeStats
    {
        /// Frame intervals (ms).
        public double p50Ms;
        public double p95Ms;
        public double maxMs;
        /// CPU time of the frame (ms).
        public double cpuP95Ms;
        public int samples;
        /// A sample of the window was taken while the screen was hidden or just after: its times are not valid.
        public bool hidden;
    }

    /// TS: the object literal of createFrameTimes; closures become methods, captured state becomes private fields.
    public sealed class FrameTimes
    {
        private readonly int capacity;
        private readonly double[] intervals; // TS Float64Array
        private readonly double[] cpu;       // TS Float64Array
        private readonly byte[] hiddenFlags; // TS Uint8Array: 1 = hidden
        private int next;
        private int count;

        internal FrameTimes(int capacity)
        {
            this.capacity = capacity;
            intervals = new double[capacity];
            cpu = new double[capacity];
            hiddenFlags = new byte[capacity];
            next = 0;
            count = 0;
        }

        private static void Check(string name, double value)
        {
            if (!IsFinite(value) || value < 0) throw new SimException("frame times: " + name + " must be a finite number >= 0, got " + value);
        }

        /// One frame: its interval since the frame before, its CPU time (ms), and whether the screen was hidden around it.
        public void Add(double intervalMs, double cpuMs, bool hidden)
        {
            Check("interval", intervalMs);
            Check("CPU time", cpuMs);
            intervals[next] = intervalMs;
            cpu[next] = cpuMs;
            hiddenFlags[next] = hidden ? (byte)1 : (byte)0;
            next = (next + 1) % capacity;
            count = Min(capacity, count + 1);
        }

        /// Frames per second over the last `recent` frames; 0 before the first frame.
        public double FrameRate(int recent)
        {
            // JS: Number.isInteger is always true for an int; only the range check is left.
            if (recent < 1) throw new SimException("frame times: recent must be a positive integer, got " + recent);
            int frames = Min(recent, count);
            double total = 0;
            for (int k = 1; k <= frames; k++) total += intervals[(next - k + capacity) % capacity];
            return total > 0 ? (1000.0 * frames) / total : 0;
        }

        /// Null before the first frame.
        public FrameTimeStats Stats()
        {
            if (count == 0) return null;
            TimingSummary frame = SummarizeTimings(FirstValues(intervals, count));
            return new FrameTimeStats
            {
                p50Ms = frame.p50Ms,
                p95Ms = frame.p95Ms,
                maxMs = frame.maxMs,
                cpuP95Ms = SummarizeTimings(FirstValues(cpu, count)).p95Ms,
                samples = count,
                hidden = AnyHidden(count),
            };
        }

        /// TS: values.subarray(0, length). C# has no view: a copy of the first `length` values.
        private static double[] FirstValues(double[] values, int length)
        {
            double[] first = new double[length];
            for (int i = 0; i < length; i++) first[i] = values[i];
            return first;
        }

        /// TS: hiddenFlags.subarray(0, length).includes(1).
        private bool AnyHidden(int length)
        {
            for (int i = 0; i < length; i++)
            {
                if (hiddenFlags[i] == 1) return true;
            }
            return false;
        }
    }
}
