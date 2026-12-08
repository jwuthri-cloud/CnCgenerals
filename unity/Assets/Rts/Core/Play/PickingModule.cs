// Port of src/play/picking.ts (docs/unity/port-conventions.md).
// The ground point under a ray (play-spec section 8, "Ground"): march through the box of the map
// in short steps, then refine the step that crossed the ground by halving it.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;

namespace Rts.Play
{
    public static class PickingModule
    {
        /// Longest march step in world units.
        private const double MAX_STEP = 0.25;
        private const int REFINE_HALVINGS = 8;
        /// A point this close above the ground counts as on it, so that rounding cannot skip a flat top face.
        private const double ON_GROUND_TOLERANCE = 1e-9;

        // TS: type Vector = readonly [number, number, number] has no class: a double[] of 3 (CheckVector checks the length).

        private static void CheckVector(double[] vector, string name)
        {
            bool finite = true;
            if (vector.Length == 3)
            {
                // TS: vector.every(Number.isFinite)
                for (int i = 0; i < vector.Length; i++)
                {
                    if (!IsFinite(vector[i]))
                    {
                        finite = false;
                        break;
                    }
                }
            }
            if (vector.Length != 3 || !finite)
            {
                string text = "";
                for (int i = 0; i < vector.Length; i++) text += (i == 0 ? "" : ", ") + vector[i];
                throw new SimException("pickGround: " + name + " must be three finite numbers, got [" + text + "]");
            }
        }

        /// The part [enter, exit] of the ray (t >= 0) inside the box, or null when it misses the box.
        private static BoxSpan ClipToBox(double[] origin, double[] direction, double[] boxMax)
        {
            double enter = 0.0;
            double exit = double.PositiveInfinity;
            for (int axis = 0; axis < 3; axis++)
            {
                double start = origin[axis];
                double step = direction[axis];
                // JS: step === 0 is also true for -0; so is == in C#.
                if (step == 0.0)
                {
                    if (start < 0 || start > boxMax[axis]) return null;
                    continue;
                }
                double first = (0 - start) / step;
                double second = (boxMax[axis] - start) / step;
                enter = Max(enter, Min(first, second));
                exit = Min(exit, Max(first, second));
            }
            return enter <= exit ? new BoxSpan { enter = enter, exit = exit } : null;
        }

        public static GroundPoint PickGround(double[] origin, double[] direction, Heightfield ground)
        {
            CheckVector(origin, "origin");
            CheckVector(direction, "direction");
            // JS: Math.hypot with three values; Hypot3 copies V8 (JsNumber.Hypot is not V8's).
            double length = Hypot3(direction[0], direction[1], direction[2]);
            if (length == 0) throw new SimException("pickGround: direction must not be zero");
            BoxSpan span = ClipToBox(origin, direction, new double[] { ground.width, ground.maxHeight, ground.height });
            if (span == null) return null;

            Func<double, bool> isBelow = t =>
                origin[1] + direction[1] * t <= ground.HeightAt(origin[0] + direction[0] * t, origin[2] + direction[2] * t) + ON_GROUND_TOLERANCE;
            // Rounding can put a point on the box face a hair outside the map.
            GroundPoint PointAt(double t)
            {
                return new GroundPoint
                {
                    x = Min(Max(origin[0] + direction[0] * t, 0.0), ground.width),
                    z = Min(Max(origin[2] + direction[2] * t, 0.0), ground.height),
                };
            }

            if (isBelow(span.enter)) return PointAt(span.enter);
            double stepT = MAX_STEP / length;
            double above = span.enter;
            while (above < span.exit)
            {
                double next = Min(above + stepT, span.exit);
                if (isBelow(next)) return PointAt(Refine(isBelow, above, next));
                above = next;
            }
            return null;
        }

        /// Halves the bracket [above, below] a fixed number of times; returns the end that is on or below the ground.
        private static double Refine(Func<double, bool> isBelow, double above, double below)
        {
            double low = above;
            double high = below;
            for (int i = 0; i < REFINE_HALVINGS; i++)
            {
                double middle = (low + high) / 2.0;
                if (isBelow(middle)) high = middle;
                else low = middle;
            }
            return high;
        }

        /// C# only: V8's Math.hypot for three values (builtins math.tq): the absolute values are scaled by the
        /// largest and summed with Kahan compensation in argument order. A NaN entry counts as 0 in the scan;
        /// an infinite entry gives +Infinity before NaN is considered. Checked in node: the same bits as
        /// Math.hypot for random vectors, where a plain square root of the sum of squares differs often.
        private static double Hypot3(double a, double b, double c)
        {
            double[] values = { a, b, c };
            double[] absValues = new double[3];
            bool oneArgIsNaN = false;
            double max = 0.0;
            for (int i = 0; i < 3; i++)
            {
                double value = values[i];
                if (double.IsNaN(value))
                {
                    oneArgIsNaN = true;
                }
                else
                {
                    double absValue = Abs(value);
                    absValues[i] = absValue;
                    if (absValue > max) max = absValue;
                }
            }
            if (max == double.PositiveInfinity) return double.PositiveInfinity;
            if (oneArgIsNaN) return double.NaN;
            if (max == 0) return 0.0;
            double sum = 0.0;
            double compensation = 0.0;
            for (int i = 0; i < 3; i++)
            {
                double n = absValues[i] / max;
                double summand = n * n - compensation;
                double preliminary = sum + summand;
                compensation = (preliminary - sum) - summand;
                sum = preliminary;
            }
            return Sqrt(sum) * max;
        }
    }

    /// TS: { enter: number; exit: number } | null, the result of clipToBox (not exported).
    internal sealed class BoxSpan
    {
        public double enter; // ray parameter, >= 0
        public double exit;  // ray parameter
    }
}
