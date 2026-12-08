// Port of src/sim/directions.ts (docs/unity/port-conventions.md).
// The eight flow directions. Direction d points at angle d * 128 (section 3: 0 is +x, 256 is +y).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;

namespace Rts.Sim
{
    public static class DirectionsModule
    {
        public const int DIRECTION_COUNT = 8;
        public const int NO_PATH = 255;
        public const int ANGLE_PER_DIRECTION = 128;

        public static readonly int[] DIR_DX = { 1, 1, 0, -1, -1, -1, 0, 1 };
        public static readonly int[] DIR_DY = { 0, 1, 1, 1, 0, -1, -1, -1 };

        public static readonly int[] DIR_COST = { 10, 14, 10, 14, 10, 14, 10, 14 };

        // 1024 times the cosine of 45 degrees, rounded: the length of each axis component of a diagonal unit vector.
        private const int DIAGONAL_COMPONENT = 724;

        public static bool IsDiagonal(int direction)
        {
            return (direction & 1) == 1;
        }

        /// Length of each non-zero axis component when moving `distance` along `direction`.
        /// distance is a speed (<= MAX_SPEED) or a separation push (<= 8192): the product stays far below 2^31.
        public static int AxisStep(int direction, int distance)
        {
            return IsDiagonal(direction) ? (distance * DIAGONAL_COMPONENT) >> 10 : distance;
        }
    }
}
