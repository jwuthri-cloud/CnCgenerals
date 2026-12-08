// JavaScript's Math for real numbers, for the play layer (docs/unity/port-conventions.md, section 12).
// Written by hand, not ported from a TypeScript file. This is the only file of Rts.Core that may call System.Math.
//
// A C# double has the arithmetic of a JavaScript number: +, -, *, / and Sqrt give the same bits.
// Sin, Cos, Tan, Atan2, Pow, Exp, Log and Hypot may differ from JavaScript in the last bits: compare them with a tolerance.
using System;

namespace Rts.Play
{
    public static class JsNumber
    {
        public const double PI = Math.PI;

        public static double Floor(double x)
        {
            return Math.Floor(x);
        }

        public static double Ceil(double x)
        {
            return Math.Ceiling(x);
        }

        public static double Trunc(double x)
        {
            return Math.Truncate(x);
        }

        /// Math.round: the nearest integer; a half goes up (2.5 gives 3, -2.5 gives -2). .NET rounds a half to even.
        public static double Round(double x)
        {
            if (double.IsNaN(x) || double.IsInfinity(x)) return x;
            double floor = Math.Floor(x);
            // x - floor is exact, so this has no double-rounding fault (0.49999999999999994 gives 0, as in JavaScript).
            return x - floor >= 0.5 ? floor + 1.0 : floor;
        }

        public static double Abs(double x)
        {
            return Math.Abs(x);
        }

        /// Math.min for two values: NaN when a side is NaN.
        public static double Min(double a, double b)
        {
            return Math.Min(a, b);
        }

        public static double Max(double a, double b)
        {
            return Math.Max(a, b);
        }

        public static double Sqrt(double x)
        {
            return Math.Sqrt(x);
        }

        /// Math.hypot for two values. JavaScript may give another last bit.
        public static double Hypot(double x, double y)
        {
            return Math.Sqrt(x * x + y * y);
        }

        /// Math.sign: 1, -1, or the value itself for a zero and for NaN.
        public static double Sign(double x)
        {
            if (x > 0) return 1.0;
            if (x < 0) return -1.0;
            return x;
        }

        public static double Sin(double x)
        {
            return Math.Sin(x);
        }

        public static double Cos(double x)
        {
            return Math.Cos(x);
        }

        public static double Atan2(double y, double x)
        {
            return Math.Atan2(y, x);
        }

        public static double Pow(double x, double y)
        {
            return Math.Pow(x, y);
        }

        /// Math.tan. JavaScript may give another last bit.
        public static double Tan(double x)
        {
            return Math.Tan(x);
        }

        /// Math.exp. JavaScript may give another last bit.
        public static double Exp(double x)
        {
            return Math.Exp(x);
        }

        /// Math.log (the natural logarithm). JavaScript may give another last bit.
        public static double Log(double x)
        {
            return Math.Log(x);
        }

        /// Number.isInteger
        public static bool IsInteger(double x)
        {
            return !double.IsNaN(x) && !double.IsInfinity(x) && Math.Floor(x) == x;
        }

        /// Number.isFinite
        public static bool IsFinite(double x)
        {
            return !double.IsNaN(x) && !double.IsInfinity(x);
        }

        /// x | 0 for a real number: cut toward zero, then wrap to 32 bits; NaN and the infinities give 0.
        public static int ToInt32(double x)
        {
            return unchecked((int)ToUint32(x));
        }

        /// x >>> 0 for a real number.
        public static uint ToUint32(double x)
        {
            if (double.IsNaN(x) || double.IsInfinity(x)) return 0;
            double wrapped = Math.Truncate(x) % 4294967296.0;
            if (wrapped < 0) wrapped += 4294967296.0;
            return (uint)wrapped;
        }
    }
}
