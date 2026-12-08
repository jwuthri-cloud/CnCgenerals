// Port of src/render/match/map-terrain.ts, the parts without Babylon.js (docs/unity/port-conventions.md).
// Ground of the match map: colours baked once from the blend weights (contract: docs/spike/play-spec.md, section 11
// "Terrain"). Not ported: createMapTerrain, buildGroundMesh and buildWaterMesh (TerrainData.cs builds the arrays of
// the meshes), and the RawTexture call of bakeColorTexture (the display driver makes the texture).
//
// Orientation: tile (tileX, tileY) covers world x in [tileX, tileX + 1) and z in [tileY, tileY + 1); row 0 of every
// map array is tileY 0 = z 0. The baked colours have pixel row 0 at v = 0, and the mesh uses u = x / width,
// v = z / height: pixel row r of the colour texture covers z in [r, r + 1) / TEXELS_PER_TILE.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using static Rts.Play.TypesModule;
using Rts.Sim;
using Rts.Play;

namespace Rts.Run
{
    public static class MapTerrainModule
    {
        internal const int TEXELS_PER_TILE = 4;
        internal const int COLOR_ANISOTROPY = 8;

        // Painted colours, sRGB 0..1. TS `as const` tuples.
        internal static readonly double[] GRASS = { 0.4, 0.55, 0.25 };
        internal static readonly double[] DIRT = { 0.54, 0.42, 0.29 };
        internal static readonly double[] ROCK = { 0.6, 0.56, 0.52 };
        /// Wet sand under and at the edge of the water.
        internal static readonly double[] SHORE = { 0.62, 0.57, 0.42 };
        // TS Color3 values of the water material. The Unity materials take their values from MatchMaterials.
        internal static readonly double[] WATER = { 0.16, 0.36, 0.52 };
        internal static readonly double[] WATER_SPECULAR = { 0.45, 0.45, 0.42 };

        /// Height difference between neighbouring corners where the slope turns fully to rock, in world units.
        internal const double ROCK_SLOPE_START = 0.35;
        internal const double ROCK_SLOPE_FULL = 0.7;
        /// The highest ground is this much lighter than the lowest.
        internal const double HEIGHT_LIGHTEN = 0.14;
        /// Per-texel brightness jitter, so the flat colours look painted.
        internal const double TEXEL_JITTER = 0.05;

        // TS createMapTerrain: not ported. TerrainData.Build makes the same checks and arrays in this order: CheckGround,
        // the ground mesh, BakeColorTexture, the water quad.

        /// TS: checkGround. Throws SimException when the sizes of map and ground differ.
        internal static void CheckGround(MapRender map, Heightfield ground)
        {
            if (ground.width != map.width || ground.height != map.height)
            {
                throw new SimException("createMapTerrain: the heightfield is " + ground.width + " x " + ground.height
                                       + ", the map " + map.width + " x " + map.height);
            }
            // long: the product of two map sides may pass 2^31 before the check.
            long corners = ((long)map.width + 1) * ((long)map.height + 1);
            if (ground.corners.Length != corners)
            {
                throw new SimException("createMapTerrain: expected " + corners + " corner heights, got " + ground.corners.Length);
            }
        }

        // ---------------------------------------------------------------------------------------------
        // Meshes
        //
        // TS buildGroundMesh and buildWaterMesh: not ported. TerrainData.Build takes the ground arrays of
        // GroundGeometryModule.GroundGeometry_ and makes the water quad.

        // ---------------------------------------------------------------------------------------------
        // Colours

        /// TS: rockShares. Per tile, 0..1: how much rock shows. Full on impassable dry ground (too steep), else by
        /// the corner slope. TS Float32Array: each share is stored as a float.
        internal static float[] RockShares(MapRender map, Heightfield ground)
        {
            int width = ground.width;
            int height = ground.height;
            float[] corners = ground.corners;
            int columns = width + 1;
            float[] shares = new float[width * height];
            for (int tileY = 0; tileY < height; tileY++)
            {
                for (int tileX = 0; tileX < width; tileX++)
                {
                    int tile = tileY * width + tileX;
                    bool dry = map.heights[tile] >= map.waterLevel;
                    if (dry && map.passable[tile] == 0)
                    {
                        shares[tile] = 1;
                        continue;
                    }
                    int c = tileY * columns + tileX;
                    // JS reads a Float32Array element as a double.
                    double h00 = corners[c];
                    double h10 = corners[c + 1];
                    double h01 = corners[c + columns];
                    double h11 = corners[c + columns + 1];
                    // TS: Math.max of four values.
                    double drop = Max(Max(Max(Abs(h10 - h00), Abs(h11 - h01)), Abs(h01 - h00)), Abs(h11 - h10));
                    shares[tile] = (float)Smoothstep(ROCK_SLOPE_START, ROCK_SLOPE_FULL, drop);
                }
            }
            return shares;
        }

        /// TS: sampleTiles over map.blend (a Uint8Array). Bilinear sample of a per-tile value between tile centres,
        /// clamped at the map edge. The index arithmetic is in double as in the TS; the cast to int only indexes.
        internal static double SampleTiles(byte[] values, int stride, int offset, int width, int height, double x, double z)
        {
            double gx = Min(width - 1, Max(0, x - 0.5));
            double gz = Min(height - 1, Max(0, z - 0.5));
            double ix = Min(width - 2, Floor(gx));
            double iz = Min(height - 2, Floor(gz));
            if (ix < 0 || iz < 0) return values[(int)((Round(gz) * width + Round(gx)) * stride + offset)];
            double tx = gx - ix;
            double tz = gz - iz;
            double bottom = At(values, stride, offset, width, ix, iz) + (At(values, stride, offset, width, ix + 1, iz) - At(values, stride, offset, width, ix, iz)) * tx;
            double top = At(values, stride, offset, width, ix, iz + 1) + (At(values, stride, offset, width, ix + 1, iz + 1) - At(values, stride, offset, width, ix, iz + 1)) * tx;
            return bottom + (top - bottom) * tz;
        }

        /// TS: sampleTiles over the rock and wet shares (a Float32Array). The same body as the overload for bytes:
        /// C# has no array type that covers both without a copy.
        internal static double SampleTiles(float[] values, int stride, int offset, int width, int height, double x, double z)
        {
            double gx = Min(width - 1, Max(0, x - 0.5));
            double gz = Min(height - 1, Max(0, z - 0.5));
            double ix = Min(width - 2, Floor(gx));
            double iz = Min(height - 2, Floor(gz));
            if (ix < 0 || iz < 0) return values[(int)((Round(gz) * width + Round(gx)) * stride + offset)];
            double tx = gx - ix;
            double tz = gz - iz;
            double bottom = At(values, stride, offset, width, ix, iz) + (At(values, stride, offset, width, ix + 1, iz) - At(values, stride, offset, width, ix, iz)) * tx;
            double top = At(values, stride, offset, width, ix, iz + 1) + (At(values, stride, offset, width, ix + 1, iz + 1) - At(values, stride, offset, width, ix, iz + 1)) * tx;
            return bottom + (top - bottom) * tz;
        }

        /// TS: the closure `at` of sampleTiles, for bytes: values[(cz * width + cx) * stride + offset] as a double.
        private static double At(byte[] values, int stride, int offset, int width, double cx, double cz)
        {
            return values[(int)((cz * width + cx) * stride + offset)];
        }

        /// TS: the closure `at` of sampleTiles, for floats: the float read as a double.
        private static double At(float[] values, int stride, int offset, int width, double cx, double cz)
        {
            return values[(int)((cz * width + cx) * stride + offset)];
        }

        /// TS: bakeColorTexture without the RawTexture call: returns the RGBA bytes, (width * 4) x (height * 4) texels,
        /// row r = texel row r from z = 0 (no flip), alpha 255, sRGB. The texture settings of the TS (mipmaps,
        /// trilinear filtering, clamp on u and v, anisotropy COLOR_ANISOTROPY) are the display driver's.
        internal static byte[] BakeColorTexture(MapRender map, Heightfield ground)
        {
            int width = map.width;
            int height = map.height;
            int textureWidth = width * TEXELS_PER_TILE;
            int textureHeight = height * TEXELS_PER_TILE;
            float[] rock = RockShares(map, ground);
            // TS: Float32Array.from(map.heights, (step) => (step < map.waterLevel ? 1 : 0)).
            float[] wet = new float[map.heights.Length];
            for (int i = 0; i < map.heights.Length; i++) wet[i] = map.heights[i] < map.waterLevel ? 1 : 0;
            double lightness = 1 / Max(ground.maxHeight, HEIGHT_SCALE);
            byte[] pixels = new byte[textureWidth * textureHeight * 4];
            double[] color = { 0, 0, 0 };
            for (int row = 0; row < textureHeight; row++)
            {
                double z = (row + 0.5) / TEXELS_PER_TILE;
                for (int column = 0; column < textureWidth; column++)
                {
                    double x = (column + 0.5) / TEXELS_PER_TILE;
                    BlendColor(color, map, x, z);
                    double rockShare = SampleTiles(rock, 1, 0, width, height, x, z);
                    double wetShare = SampleTiles(wet, 1, 0, width, height, x, z);
                    double shade = 1 - HEIGHT_LIGHTEN / 2 + HEIGHT_LIGHTEN * ground.HeightAt(x, z) * lightness + TEXEL_JITTER * (TexelNoise(column, row) - 0.5);
                    int p = (row * textureWidth + column) * 4;
                    for (int c = 0; c < 3; c++)
                    {
                        double value = color[c] + (ROCK[c] - color[c]) * rockShare;
                        value += (SHORE[c] - value) * wetShare;
                        // A whole number in [0, 255]: the cast is exact.
                        pixels[p + c] = (byte)Round(Min(1, Max(0, value * shade)) * 255);
                    }
                    pixels[p + 3] = 255;
                }
            }
            // TS: RawTexture.CreateRGBATexture(pixels, ...) with invertY = false: not ported (see the top of the file).
            return pixels;
        }

        /// TS: blendColor. Grass, dirt and rock mixed by the blend weights of blend.png (red, green, blue), smoothed
        /// between tile centres. buildMapRender rejects a pixel without weight, so the total is never 0.
        /// out_: TS `out` (C# keyword). Writes 3 values.
        internal static void BlendColor(double[] out_, MapRender map, double x, double z)
        {
            double grass = SampleTiles(map.blend, 4, 0, map.width, map.height, x, z);
            double dirt = SampleTiles(map.blend, 4, 1, map.width, map.height, x, z);
            double rock = SampleTiles(map.blend, 4, 2, map.width, map.height, x, z);
            double total = grass + dirt + rock;
            for (int c = 0; c < 3; c++)
            {
                out_[c] = (GRASS[c] * grass + DIRT[c] * dirt + ROCK[c] * rock) / total;
            }
        }

        /// TS: texelNoise. Hash of a texel to [0, 1). Public (the TS does not export it) so that the test of the part
        /// can check it.
        public static double TexelNoise(int column, int row)
        {
            // JS: Math.imul and >>> wrap on purpose; the casts between int and uint are unchecked for that reason.
            int h = Imul(column + 1, 0x27d4eb2d) ^ Imul(row + 1, 0x165667b1);
            h = Imul(h ^ unchecked((int)((uint)h >> 15)), unchecked((int)0x85ebca6b));
            h ^= unchecked((int)((uint)h >> 13));
            // JS: (h >>> 0) / 4294967296.
            return unchecked((uint)h) / 4294967296.0;
        }

        /// TS: smoothstep.
        internal static double Smoothstep(double edge0, double edge1, double x)
        {
            double t = Min(1, Max(0, (x - edge0) / (edge1 - edge0)));
            return t * t * (3 - 2 * t);
        }
    }
}
