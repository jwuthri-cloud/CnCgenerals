// Port of src/play/minimap-model.ts (docs/unity/port-conventions.md).
// The minimap's geometry and base picture (play-spec section 10). +x is to the right and +z is up,
// as seen from the default camera.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;

namespace Rts.Play
{
    public static class MinimapModelModule
    {
        // TS: type Rgb = readonly [number, number, number] -> double[] of 3. double, not int: Channel divides the
        // weighted sum by an int total, and that division must be real. Callers must not write these arrays.
        private static readonly double[] WATER = { 38, 78, 138 };
        private static readonly double[] IMPASSABLE = { 58, 58, 62 };
        private static readonly double[] GRASS = { 84, 124, 66 };
        private static readonly double[] DIRT = { 132, 106, 74 };
        private static readonly double[] ROCK = { 120, 118, 112 };
        /// The highest ground is this much lighter than the lowest.
        private const double HEIGHT_LIGHTEN = 0.25;
        private const int MAX_TILE_HEIGHT = 255;

        private static void CheckLayout(MinimapLayout layout)
        {
            foreach (double value in new double[] { layout.size, layout.mapWidth, layout.mapHeight })
            {
                if (!IsFinite(value) || value <= 0)
                {
                    throw new SimException("minimap: size and map sides must be positive, got " + layout.size + ", " + layout.mapWidth + " x " + layout.mapHeight);
                }
            }
        }

        /// Returns { px, py } (TS: [number, number]).
        public static double[] WorldToMinimap(MinimapLayout layout, double x, double z)
        {
            CheckLayout(layout);
            return new double[] { (x / layout.mapWidth) * layout.size, (1 - z / layout.mapHeight) * layout.size };
        }

        /// The world point under a minimap pixel, clamped to the map.
        public static GroundPoint MinimapToWorld(MinimapLayout layout, double px, double py)
        {
            CheckLayout(layout);
            if (!IsFinite(px) || !IsFinite(py)) throw new SimException("minimap: pixel must be finite, got (" + px + ", " + py + ")");
            double x = (px / layout.size) * layout.mapWidth;
            double z = (1 - py / layout.size) * layout.mapHeight;
            return new GroundPoint
            {
                x = Min(Max(x, 0.0), layout.mapWidth),
                z = Min(Max(z, 0.0), layout.mapHeight),
            };
        }

        private static double[] GroundColour(MapRender map, int tile)
        {
            int grass = map.blend[tile * 4];
            int dirt = map.blend[tile * 4 + 1];
            int rock = map.blend[tile * 4 + 2];
            int total = grass + dirt + rock;
            if (total == 0) throw new SimException("minimap: the blend weights of tile " + tile + " are all 0");
            double lighten = 1 + (HEIGHT_LIGHTEN * map.heights[tile]) / MAX_TILE_HEIGHT;
            // TS: the closure channel. The numerator is a double, so the division by the int total is real.
            double Channel(int c)
            {
                return ((GRASS[c] * grass + DIRT[c] * dirt + ROCK[c] * rock) / total) * lighten;
            }
            return new double[] { Channel(0), Channel(1), Channel(2) };
        }

        /// Returns the shared WATER or IMPASSABLE array, or a new array; callers only read it.
        private static double[] TileColour(MapRender map, int tile)
        {
            if (map.heights[tile] < map.waterLevel) return WATER;
            if (map.passable[tile] != 1) return IMPASSABLE;
            return GroundColour(map, tile);
        }

        /// RGBA, one pixel per tile; row 0 of the picture is the top row of the map (the largest tileY).
        /// TS: Uint8ClampedArray; C#: byte[] whose stores go through ToUint8Clamped.
        public static byte[] MinimapBase(MapRender map)
        {
            // long: JS keeps width * height exact, so a huge size gives this error, not an OverflowException of the
            // checked build. After the check, tiles * 4 equals blend.Length and fits an int.
            long tiles = (long)map.width * map.height;
            if (map.heights.Length != tiles || map.passable.Length != tiles || map.blend.Length != tiles * 4)
            {
                throw new SimException("minimap: the map arrays do not match its size " + map.width + " x " + map.height);
            }
            byte[] pixels = new byte[(int)(tiles * 4)];
            for (int tileY = 0; tileY < map.height; tileY++)
            {
                int pictureRow = map.height - 1 - tileY;
                for (int tileX = 0; tileX < map.width; tileX++)
                {
                    double[] colour = TileColour(map, tileY * map.width + tileX);
                    int pixel = (pictureRow * map.width + tileX) * 4;
                    pixels[pixel] = ToUint8Clamped(colour[0]);
                    pixels[pixel + 1] = ToUint8Clamped(colour[1]);
                    pixels[pixel + 2] = ToUint8Clamped(colour[2]);
                    pixels[pixel + 3] = 255;
                }
            }
            return pixels;
        }

        /// C# only: a store into a Uint8ClampedArray (ECMAScript ToUint8Clamp): NaN and values <= 0 give 0,
        /// values >= 255 give 255, else the nearest integer with a half rounded to even (2.5 -> 2, 3.5 -> 4).
        /// Not JsNumber.Round (a half goes up there) and not a (byte) cast (it cuts).
        private static byte ToUint8Clamped(double value)
        {
            if (double.IsNaN(value) || value <= 0) return 0;
            if (value >= 255) return 255;
            double floor = Floor(value);
            double fraction = value - floor;
            if (fraction > 0.5) return (byte)(floor + 1);
            if (fraction < 0.5) return (byte)floor;
            return (byte)(floor % 2 == 0 ? floor : floor + 1);
        }
    }

    /// size: side of the square in pixels. TS: export type MinimapLayout = { size; mapWidth; mapHeight }.
    public sealed class MinimapLayout
    {
        public double size;      // pixels, may be fractional
        public double mapWidth;  // tiles; double because the TS checks only finite and > 0 and uses it only in real arithmetic
        public double mapHeight; // tiles
    }
    // TS: type Rgb has no class: a double[] of 3 entries.
}
