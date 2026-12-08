// Port of src/play/heightfield.ts (docs/unity/port-conventions.md).
// The drawn ground as a function (play-spec section 8, "Ground"): heights at the tile corners
// and bilinear interpolation between them.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;
using static Rts.Play.TypesModule;

namespace Rts.Play
{
    public static class HeightfieldModule
    {
        private static void CheckMap(MapRender map)
        {
            // JS: Number.isInteger(map.width) and Number.isInteger(map.height) are always true for an int; the range check stays.
            if (map.width < 1 || map.height < 1)
            {
                throw new SimException("heightfield: map sides must be positive integers, got " + map.width + " x " + map.height);
            }
            // long product: an overflow of width * height must give this error, as in JS, not an OverflowException.
            if (map.heights.Length != (long)map.width * map.height)
            {
                throw new SimException("heightfield: expected " + ((long)map.width * map.height) + " tile heights, got " + map.heights.Length);
            }
            if (!IsFinite(map.waterLevel)) throw new SimException("heightfield: waterLevel must be finite, got " + map.waterLevel);
        }

        /// Corner (cornerX, cornerY): the mean height of the 1, 2 or 4 tiles that touch it.
        private static double CornerHeight(MapRender map, int cornerX, int cornerY)
        {
            int sum = 0; // at most 4 * 255
            int count = 0; // 1 to 4
            for (int tileY = cornerY - 1; tileY <= cornerY; tileY++)
            {
                if (tileY < 0 || tileY >= map.height) continue;
                for (int tileX = cornerX - 1; tileX <= cornerX; tileX++)
                {
                    if (tileX < 0 || tileX >= map.width) continue;
                    sum += map.heights[tileY * map.width + tileX];
                    count++;
                }
            }
            // Real division, then the scale: the same order and bits as the TS (sum * 0.1 / count would differ).
            return ((double)sum / count) * HEIGHT_SCALE;
        }

        public static Heightfield CreateHeightfield(MapRender map)
        {
            CheckMap(map);
            int width = map.width;
            int height = map.height;
            int stride = width + 1;
            float[] corners = new float[stride * (height + 1)]; // TS Float32Array
            double maxHeight = 0;
            for (int cornerY = 0; cornerY <= height; cornerY++)
            {
                for (int cornerX = 0; cornerX <= width; cornerX++)
                {
                    int corner = cornerY * stride + cornerX;
                    // Float32Array store: round to the nearest float (Math.fround).
                    corners[corner] = (float)CornerHeight(map, cornerX, cornerY);
                    // Read back the Float32 value, so that a flat map's box top equals its ground exactly.
                    maxHeight = Max(maxHeight, corners[corner]);
                }
            }

            return new Heightfield(width, height, corners, maxHeight, (map.waterLevel - 0.5) * HEIGHT_SCALE);
        }
    }

    /// TS: Heightfield of src/play/types.ts: the drawn ground as a function, built once per map.
    /// Declared here, not in TypesModule.cs, because its method is the closure of createHeightfield.
    /// Built only by HeightfieldModule.CreateHeightfield.
    public sealed class Heightfield
    {
        public readonly int width; // tiles
        public readonly int height; // tiles
        /// (width + 1) * (height + 1) heights of the tile corners in world units, row-major. TS Float32Array.
        public readonly float[] corners;
        /// Largest corner height: the float value of `corners` read back as a double.
        public readonly double maxHeight;
        /// Height of the water surface in world units.
        public readonly double waterHeight;
        private readonly int stride; // width + 1; captured by the TS closure heightAt

        internal Heightfield(int width, int height, float[] corners, double maxHeight, double waterHeight)
        {
            this.width = width;
            this.height = height;
            this.corners = corners;
            this.maxHeight = maxHeight;
            this.waterHeight = waterHeight;
            this.stride = width + 1;
        }

        /// Height of the ground at a world position; positions outside the map are clamped to its edge.
        /// TS: the closure heightAt of createHeightfield. Throws SimException on a non-finite x or z.
        public double HeightAt(double x, double z)
        {
            if (!IsFinite(x) || !IsFinite(z)) throw new SimException("heightfield: heightAt needs a finite point, got (" + x + ", " + z + ")");
            // Clamp in double (JsNumber.Min/Max): never cast x or z to int first.
            double px = Min(Max(x, 0), width);
            double pz = Min(Max(z, 0), height);
            // >= 0 after the clamp, and an integer: the cast is exact.
            int tileX = (int)Min(Floor(px), width - 1);
            int tileZ = (int)Min(Floor(pz), height - 1);
            double fx = px - tileX;
            double fz = pz - tileZ;
            int base_ = tileZ * stride + tileX; // TS: base (C# keyword)
            // JS reads a Float32Array element as a double and computes in double. C# float - float would round
            // to float, so every corner is read into a double first.
            double c00 = corners[base_];
            double c10 = corners[base_ + 1];
            double c01 = corners[base_ + stride];
            double c11 = corners[base_ + stride + 1];
            double near = c00 + (c10 - c00) * fx;
            double far = c01 + (c11 - c01) * fx;
            return near + (far - near) * fz;
        }
    }
}
