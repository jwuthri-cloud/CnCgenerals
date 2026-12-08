// Port of src/sim/intmath.ts (docs/unity/port-conventions.md).
// Integer helpers. Every result is an exact integer; no floating-point value is stored.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;

namespace Rts.Sim
{
    public static class IntmathModule
    {
        // isqrt corrects the Newton estimate with exact products, which needs (r + 1)^2 < 2^53.
        private const long ISQRT_MAX_INPUT = 4503599627370496; // 2^52
        private const long TWO_POW_32 = 4294967296;

        /// Floor of the square root of an integer in [0, 2^52].
        /// n is long: callers pass squared distances up to about 2^45. The result is at most 2^26.
        public static int Isqrt(long n)
        {
            // TS also checks Number.isInteger(n): always true for a long.
            if (n < 0 || n > ISQRT_MAX_INPUT)
            {
                throw new SimException("isqrt: input must be an integer in [0, 2^52], got " + n);
            }
            if (n < 2) return (int)n;
            long x = InitialRootGuess(n);
            for (;;)
            {
                // JS: Math.floor((x + Math.floor(n / x)) / 2). n >= 2 and x >= 1 are never negative,
                // so / (which cuts toward zero) is the floor.
                long next = (x + n / x) / 2;
                if (next >= x) break;
                x = next;
            }
            // Float division can be off by one near 2^52; fix with exact integer products.
            // x is long: the products reach about 2^54 before the loop ends.
            while (x * x > n) x -= 1;
            while ((x + 1) * (x + 1) <= n) x += 1;
            return (int)x; // <= 2^26
        }

        /// Floor of the square root of an integer in [0, 2^31), without input checks, for hot paths
        /// whose input is bounded by construction. Integer Newton steps from a power of two that is
        /// at least the root decrease to the floor of the root.
        public static int IsqrtSmall(int n)
        {
            if (n < 2) return n;
            // Clz32 of n in [2, 2^31) is at least 1, so the shift is at most 16.
            int x = 1 << ((33 - Clz32(n)) >> 1);
            for (;;)
            {
                // JS: Math.trunc(n / x); C# int / cuts toward zero.
                int next = (x + n / x) >> 1;
                if (next >= x) return x;
                x = next;
            }
        }

        /// A power of two that is at least the square root of n, for n >= 2.
        private static long InitialRootGuess(long n)
        {
            // JS: Math.clz32 applies ToUint32; n < 2^32 in the first branch, so the cast to uint is exact.
            // In the second branch n >= 0, so / is Math.floor, and the quotient is below 2^21.
            int bits = n < TWO_POW_32 ? 32 - Clz32((uint)n) : 64 - Clz32((int)(n / TWO_POW_32));
            int halfBits = (bits + 1) >> 1;
            // The second branch needs halfBits >= 31, which no input in [0, 2^52] gives; kept as in the TS,
            // in long because its value would reach 2^31.
            return halfBits <= 30 ? (long)(1 << halfBits) : (long)(1 << (halfBits - 16)) * 65536;
        }

        /// Integer division rounded toward zero. Exact for |a| <= 2^52.
        public static long DivTrunc(long a, long b)
        {
            if (b == 0) throw new SimException("divTrunc: division by zero");
            // JS: Math.trunc(a / b); C# long / cuts toward zero.
            return a / b;
        }

        /// Squared distance between two fixed-point points.
        /// The result is long: up to 2 * (2^22)^2 = 2^45 for positions on the map.
        public static long DistSq(int ax, int ay, int bx, int by)
        {
            long dx = (long)ax - bx;
            long dy = (long)ay - by;
            return dx * dx + dy * dy;
        }

        // ATAN_TABLE[k] is the arctangent of the ratio k:256, in angle units (1024 per full circle),
        // rounded. Generated offline, because the simulation may use only integer math.
        private static readonly int[] ATAN_TABLE =
        {
            0, 1, 1, 2, 3, 3, 4, 4, 5, 6, 6, 7, 8, 8, 9, 10,
            10, 11, 11, 12, 13, 13, 14, 15, 15, 16, 16, 17, 18, 18, 19, 20,
            20, 21, 22, 22, 23, 23, 24, 25, 25, 26, 27, 27, 28, 28, 29, 30,
            30, 31, 31, 32, 33, 33, 34, 34, 35, 36, 36, 37, 38, 38, 39, 39,
            40, 41, 41, 42, 42, 43, 44, 44, 45, 45, 46, 46, 47, 48, 48, 49,
            49, 50, 51, 51, 52, 52, 53, 53, 54, 55, 55, 56, 56, 57, 57, 58,
            58, 59, 60, 60, 61, 61, 62, 62, 63, 63, 64, 65, 65, 66, 66, 67,
            67, 68, 68, 69, 69, 70, 70, 71, 71, 72, 72, 73, 74, 74, 75, 75,
            76, 76, 77, 77, 78, 78, 79, 79, 80, 80, 81, 81, 82, 82, 83, 83,
            84, 84, 84, 85, 85, 86, 86, 87, 87, 88, 88, 89, 89, 90, 90, 91,
            91, 91, 92, 92, 93, 93, 94, 94, 95, 95, 96, 96, 96, 97, 97, 98,
            98, 99, 99, 99, 100, 100, 101, 101, 102, 102, 102, 103, 103, 104, 104, 104,
            105, 105, 106, 106, 106, 107, 107, 108, 108, 108, 109, 109, 110, 110, 110, 111,
            111, 112, 112, 112, 113, 113, 113, 114, 114, 115, 115, 115, 116, 116, 116, 117,
            117, 118, 118, 118, 119, 119, 119, 120, 120, 120, 121, 121, 121, 122, 122, 122,
            123, 123, 123, 124, 124, 124, 125, 125, 125, 126, 126, 126, 127, 127, 127, 128,
            128,
        };

        /// Angle of the vector (dx, dy) in [0, 1023]: 0 points to +x, 256 to +y.
        /// Accuracy is about one angle unit. Components must be at most 2^43 in magnitude.
        /// dx, dy are long to honour that limit; int callers convert without a cast.
        public static int AngleOf(long dx, long dy)
        {
            if (dx == 0 && dy == 0) throw new SimException("angleOf: zero vector has no angle");
            long ax = Abs(dx);
            long ay = Abs(dy);
            // Angle in the first quadrant, from the octant ratio min/max in [0, 1] mapped to 0..256.
            int quadrantAngle = ax >= ay ? ATAN_TABLE[RatioIndex(ay, ax)] : 256 - ATAN_TABLE[RatioIndex(ax, ay)];
            if (dx >= 0) return dy >= 0 ? quadrantAngle : (1024 - quadrantAngle) & 1023;
            return dy >= 0 ? 512 - quadrantAngle : 512 + quadrantAngle;
        }

        /// small * 256 divided by large, rounded to nearest; requires 0 <= small <= large and large > 0.
        private static int RatioIndex(long small, long large)
        {
            // JS: Math.floor(...). Both sides are never negative, so / is the floor. small * 512 passes
            // 2^31 already for small >= 2^22: long. The result is in [0, 256].
            return (int)((small * 512 + large) / (large * 2));
        }
    }
}
