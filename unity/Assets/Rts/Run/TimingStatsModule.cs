// Port of src/web/timing-stats.ts (docs/unity/port-conventions.md).
// Summary statistics for per-tick timings, in milliseconds.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;

namespace Rts.Run
{
    public static class TimingStatsModule
    {
        /// Nearest-rank percentile of an ascending array: the smallest value with at least p% of samples at or below it.
        private static double Percentile(double[] sorted, double p)
        {
            double rank = Max(1, Ceil((p / 100) * sorted.Length));
            // rank is an integer in [1, sorted.Length]: the cast is exact.
            return sorted[(int)rank - 1];
        }

        /// TS: Float64Array.prototype.sort() with no comparator: ascending, -0 before +0, NaN last.
        /// C#: the comparator of Js.StableSort. A NaN is the one value that is not equal to itself.
        private static int CompareSamples(double a, double b)
        {
            bool aNaN = a != a;
            bool bNaN = b != b;
            if (aNaN || bNaN)
            {
                if (aNaN && bNaN) return 0;
                return aNaN ? 1 : -1;
            }
            if (a < b) return -1;
            if (a > b) return 1;
            if (a == 0 && b == 0)
            {
                // 1 / -0 is -Infinity: this tells -0 from +0.
                bool aNegative = 1 / a < 0;
                bool bNegative = 1 / b < 0;
                if (aNegative != bNegative) return aNegative ? -1 : 1;
            }
            return 0;
        }

        /// Does not change its argument.
        public static TimingSummary SummarizeTimings(double[] samplesMs)
        {
            if (samplesMs.Length == 0) throw new SimException("summarizeTimings: no samples");
            // TS: Float64Array.from(samplesMs).sort(): a copy, sorted.
            double[] sorted = new double[samplesMs.Length];
            for (int i = 0; i < samplesMs.Length; i++) sorted[i] = samplesMs[i];
            StableSort(sorted, CompareSamples);
            double total = 0;
            foreach (double sample in sorted) total += sample;
            return new TimingSummary
            {
                p50Ms = Percentile(sorted, 50),
                p95Ms = Percentile(sorted, 95),
                p99Ms = Percentile(sorted, 99),
                maxMs = sorted[sorted.Length - 1],
                meanMs = total / sorted.Length,
            };
        }
    }

    public sealed class TimingSummary
    {
        public double p50Ms;
        public double p95Ms;
        public double p99Ms;
        public double maxMs;
        public double meanMs;
    }
}
