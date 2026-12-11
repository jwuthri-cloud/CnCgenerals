// Fine detail for the ground: a tiling grain (albedo x2) and a matching bump map, put on the ground material through
// URP Lit's detail slots (_DETAIL_MULX2). The textures are made in code from tileable value noise: no file.
using System;
using UnityEngine;

namespace Rts.Game
{
    public static class GroundDetail
    {
        public const int SIZE = 256;
        /// World units per repeat of the detail texture.
        public const float TILE_UNITS = 9f;

        /// Makes the two textures, puts them on `material`, and returns them; the caller destroys them.
        public static Texture2D[] Apply(Material material, float mapWidth, float mapHeight)
        {
            float[] height = Noise(SIZE, 11);
            float[] grain = Noise(SIZE, 23);
            Texture2D albedo = new Texture2D(SIZE, SIZE, TextureFormat.RGBA32, true, false);
            Texture2D normal = new Texture2D(SIZE, SIZE, TextureFormat.RGBA32, true, true);
            Color32[] a = new Color32[SIZE * SIZE];
            Color32[] n = new Color32[SIZE * SIZE];
            for (int y = 0; y < SIZE; y++)
            {
                for (int x = 0; x < SIZE; x++)
                {
                    int i = y * SIZE + x;
                    // 128 is neutral for albedo x2. Cracks: where the height noise is near its middle, darker.
                    float crack = Math.Max(0f, 1f - Math.Abs(height[i] - 0.5f) * 28f);
                    float v = 0.5f + 0.16f * (grain[i] - 0.5f) + 0.08f * (height[i] - 0.5f) - 0.035f * crack;
                    byte g = (byte)Math.Max(0, Math.Min(255, (int)(v * 255)));
                    a[i] = new Color32(g, g, g, 255);
                    float dx = height[y * SIZE + (x + 1) % SIZE] - height[y * SIZE + (x + SIZE - 1) % SIZE];
                    float dy = height[((y + 1) % SIZE) * SIZE + x] - height[((y + SIZE - 1) % SIZE) * SIZE + x];
                    Vector3 nv = new Vector3(-dx * 3.5f, -dy * 3.5f, 1f).normalized;
                    n[i] = new Color32((byte)((nv.x * 0.5f + 0.5f) * 255), (byte)((nv.y * 0.5f + 0.5f) * 255), (byte)((nv.z * 0.5f + 0.5f) * 255), 255);
                }
            }
            albedo.SetPixelData(a, 0, 0);
            albedo.wrapMode = TextureWrapMode.Repeat;
            albedo.filterMode = FilterMode.Trilinear;
            albedo.anisoLevel = 8;
            albedo.Apply(true, true);
            normal.SetPixelData(n, 0, 0);
            normal.wrapMode = TextureWrapMode.Repeat;
            normal.filterMode = FilterMode.Trilinear;
            normal.anisoLevel = 8;
            normal.Apply(true, true);

            material.EnableKeyword("_DETAIL_MULX2");
            material.SetTexture("_DetailAlbedoMap", albedo);
            material.SetTexture("_DetailNormalMap", normal);
            material.SetFloat("_DetailAlbedoMapScale", 1f);
            material.SetFloat("_DetailNormalMapScale", 1f);
            // The ground's uv runs 0..1 over the map, so the repeat count is the map size over the repeat length.
            material.SetTextureScale("_DetailAlbedoMap", new Vector2(mapWidth / TILE_UNITS, mapHeight / TILE_UNITS));
            return new[] { albedo, normal };
        }

        /// A tiling bump map of fractal noise (linear texture); `strength` scales the slopes. The caller destroys it.
        public static Texture2D NormalTexture(int seed, float strength)
        {
            float[] height = Noise(SIZE, seed);
            Texture2D normal = new Texture2D(SIZE, SIZE, TextureFormat.RGBA32, true, true);
            Color32[] n = new Color32[SIZE * SIZE];
            for (int y = 0; y < SIZE; y++)
            {
                for (int x = 0; x < SIZE; x++)
                {
                    float dx = height[y * SIZE + (x + 1) % SIZE] - height[y * SIZE + (x + SIZE - 1) % SIZE];
                    float dy = height[((y + 1) % SIZE) * SIZE + x] - height[((y + SIZE - 1) % SIZE) * SIZE + x];
                    Vector3 nv = new Vector3(-dx * strength, -dy * strength, 1f).normalized;
                    n[y * SIZE + x] = new Color32((byte)((nv.x * 0.5f + 0.5f) * 255), (byte)((nv.y * 0.5f + 0.5f) * 255), (byte)((nv.z * 0.5f + 0.5f) * 255), 255);
                }
            }
            normal.SetPixelData(n, 0, 0);
            normal.wrapMode = TextureWrapMode.Repeat;
            normal.filterMode = FilterMode.Trilinear;
            normal.Apply(true, true);
            return normal;
        }

        /// The grime map of Rts/ModelGrime (linear): r fine grain around 0.5 (albedo x2), g blotches in [0, 1]. The caller destroys it.
        public static Texture2D GrimeTexture(int seed)
        {
            float[] fine = Noise(SIZE, seed);
            float[] blotch = Noise(SIZE, seed + 7);
            Color32[] c = new Color32[SIZE * SIZE];
            for (int i = 0; i < c.Length; i++)
            {
                float r = Mathf.Clamp01(0.5f + 0.9f * (fine[i] - 0.5f));
                float g = Mathf.Clamp01(0.5f + 2.4f * (blotch[i] - 0.5f));
                c[i] = new Color32((byte)(r * 255), (byte)(g * 255), 0, 255);
            }
            Texture2D texture = new Texture2D(SIZE, SIZE, TextureFormat.RGBA32, true, true);
            texture.SetPixelData(c, 0, 0);
            texture.wrapMode = TextureWrapMode.Repeat;
            texture.filterMode = FilterMode.Trilinear;
            texture.anisoLevel = 4;
            texture.Apply(true, true);
            return texture;
        }

        /// Tileable fractal value noise in [0, 1].
        public static float[] Noise(int size, int seed)
        {
            float[] result = new float[size * size];
            float amplitude = 0.5f, total = 0f;
            for (int cells = 4; cells <= 64; cells *= 2)
            {
                float[] lattice = new float[cells * cells];
                System.Random random = new System.Random(seed * 101 + cells);
                for (int i = 0; i < lattice.Length; i++) lattice[i] = (float)random.NextDouble();
                for (int y = 0; y < size; y++)
                {
                    float fy = (float)y * cells / size;
                    int y0 = (int)fy, y1 = (y0 + 1) % cells;
                    float ty = Smooth(fy - y0);
                    for (int x = 0; x < size; x++)
                    {
                        float fx = (float)x * cells / size;
                        int x0 = (int)fx, x1 = (x0 + 1) % cells;
                        float tx = Smooth(fx - x0);
                        float top = Lerp(lattice[y0 * cells + x0], lattice[y0 * cells + x1], tx);
                        float bottom = Lerp(lattice[y1 * cells + x0], lattice[y1 * cells + x1], tx);
                        result[y * size + x] += amplitude * Lerp(top, bottom, ty);
                    }
                }
                total += amplitude;
                amplitude *= 0.55f;
            }
            for (int i = 0; i < result.Length; i++) result[i] /= total;
            return result;
        }

        private static float Smooth(float t) { return t * t * (3f - 2f * t); }
        private static float Lerp(float a, float b, float t) { return a + (b - a) * t; }
    }
}
