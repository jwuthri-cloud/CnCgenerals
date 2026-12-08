// Port of src/render/match/footprint.ts (docs/unity/port-conventions.md).
// Heights of a square footprint on the ground, shared by the structures, their selection squares and the ghost,
// so that all three sit at the same level.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    public static class FootprintModule
    {
        /// A structure's base slab rises this far above the highest ground corner of its footprint (world units).
        public const double SLAB_RISE = 0.12;

        /// TS footprintGround. Renamed with "_": the method name may not be the name of the type FootprintGround
        /// (conventions section 3).
        /// Lowest and highest ground height over the corners of a footprint whose corner (x0, z0) and side are whole
        /// tiles; writes and returns out_. The ground is bilinear inside a tile, so its extremes lie on the corners.
        /// x0, z0: world units; side: tiles. The loops run dz outer, dx inner, over 0..side inclusive.
        public static FootprintGround FootprintGround_(Func<double, double, double> heightAt, double x0, double z0, int side, FootprintGround out_)
        {
            out_.min = double.PositiveInfinity;
            out_.max = double.NegativeInfinity;
            for (int dz = 0; dz <= side; dz++)
            {
                for (int dx = 0; dx <= side; dx++)
                {
                    double height = heightAt(x0 + dx, z0 + dz);
                    if (height < out_.min) out_.min = height;
                    if (height > out_.max) out_.max = height;
                }
            }
            return out_;
        }
    }

    /// TS FootprintGround.
    public sealed class FootprintGround
    {
        public double min; // world units
        public double max; // world units
    }
}
