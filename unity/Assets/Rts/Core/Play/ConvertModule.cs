// Port of src/play/convert.ts (docs/unity/port-conventions.md).
// Conversions between the fixed point of the simulation and the world units of the page
// (play-spec section 4: 1 world unit = 1 tile = 1024 fixed-point units).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;
using static Rts.Sim.ConstantsModule;

namespace Rts.Play
{
    public static class ConvertModule
    {
        /// Steps of a full turn of the simulation's `facing`.
        private const int FACING_STEPS = 1000;

        /// TS: toWorld(fixed). `fixed_`: TS `fixed` (C# keyword). A real number: MatchView.PositionOf passes an
        /// interpolated value; int snapshot positions widen without a cast. Real division by 1024 (exact).
        public static double ToWorld(double fixed_)
        {
            return fixed_ / FP_ONE;
        }

        /// floor(world * 1024), clamped to [0, tiles * 1024 - 1], so the result is a point inside the map.
        public static int ToFixedPoint(double world, int tiles)
        {
            if (!IsFinite(world)) throw new SimException("toFixedPoint: world position must be finite, got " + world);
            // JS: Number.isInteger(tiles) is always true for an int (conventions section 5); only the range check stays.
            if (tiles < 1) throw new SimException("toFixedPoint: tiles must be a positive integer, got " + tiles);
            // `fixed_`: TS `fixed` (C# keyword). Kept a double: it can be far outside the int range.
            double fixed_ = Floor(world * FP_ONE);
            // Clamp in double (JsNumber.Min/Max), then cast: the clamped value is an integer in [0, tiles * 1024 - 1].
            // Known limit: for tiles above 2^21 a clamped value can pass 2^31 - 1; JS returns it, the checked cast throws
            // OverflowException. Callers pass map sides <= MAP_MAX_SIDE (1024).
            return (int)Min(Max(fixed_, 0), (long)tiles * FP_ONE - 1);
        }

        /// 0 points to +x and a quarter turn (256) to +z.
        public static double FacingToRadians(int facing)
        {
            // JS: `facing * 2` is a double product (exact for every int). The cast keeps that for the whole int range;
            // an int product would throw in the checked build above 2^30. Same order as the TS; the division is real.
            return ((double)facing * 2 * PI) / FACING_STEPS;
        }
    }
}
