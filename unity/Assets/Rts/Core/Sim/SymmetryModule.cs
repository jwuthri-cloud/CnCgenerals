// Port of src/sim/symmetry.ts (docs/unity/port-conventions.md).
// Half-turn symmetry of tie rules (match-spec section 10). A half turn maps the fixed-point
// point (x, y) to (width * FP_ONE - x, height * FP_ONE - y), tile index t to
// width * height - 1 - t and direction d to d + 4. A tie rule that always prefers the lowest
// index, or always puts a point on a tile boundary on the same side, gives a point-symmetric
// map a favoured start corner. With these helpers a rule flips with the half of the map, so
// the half turn of a situation gives the half turn of the result.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;

namespace Rts.Sim
{
    public static class SymmetryModule
    {
        private const int FP_MASK = FP_ONE - 1; // 1023

        /// Tile `tile` of a map of `tileCount` tiles is on the far half: its half turn has a lower index.
        /// tile < tileCount <= 2^24, so 2 * tile fits an int.
        public static bool IsFarTile(int tile, int tileCount)
        {
            return 2 * tile >= tileCount;
        }

        /// The fixed-point point (x, y) of a map of width x height tiles is on the far half: its half
        /// turn comes first in reading order (y, then x). The exact centre of the map counts as near.
        /// x, y are fixed-point positions below 2^22; height << FP_SHIFT <= 2^22.
        public static bool IsFarPoint(int x, int y, int width, int height)
        {
            int twiceY = 2 * y;
            int lengthY = height << FP_SHIFT;
            if (twiceY != lengthY) return twiceY > lengthY;
            return 2 * x > width << FP_SHIFT;
        }

        /// The tile, on an axis of `tiles` tiles, that holds the fixed-point coordinate `p`; `other` is
        /// the point's coordinate on the other axis, of `otherTiles` tiles. Inside a tile this is
        /// p >> FP_SHIFT. A point exactly on a tile boundary goes to the tile on the side of the nearer
        /// map edge; on the centre line of the axis, the half of the other coordinate decides. Only the
        /// exact centre point of the map has no point-symmetric answer.
        /// p may be a little outside the map (slide test), but |p| stays far below 2^30, so 2 * p fits.
        /// >> and & on a negative int give the same bits as in JavaScript.
        public static int AxisTile(int p, int tiles, int other, int otherTiles)
        {
            int tile = p >> FP_SHIFT;
            if ((p & FP_MASK) != 0) return tile;
            int twice = 2 * p;
            int length = tiles << FP_SHIFT;
            if (twice < length) return tile;
            if (twice > length) return tile - 1;
            return 2 * other > otherTiles << FP_SHIFT ? tile - 1 : tile;
        }
    }
}
