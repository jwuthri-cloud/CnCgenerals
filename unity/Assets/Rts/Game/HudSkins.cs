// The pictures of the HUD skins (HudSkin), made in code: white shapes whose alpha draws the form, tinted by the
// item colour. Panel: a face with cut corners and a soft vertical gradient. Frame: a bright edge with an inner glow,
// clear inside. Button: a glassy face. Bar: segments that tile. Glow: a soft light.
using System;
using Rts.Run;
using UnityEngine;
using UnityEngine.UI;

namespace Rts.Game
{
    public sealed class HudSkins
    {
        private const int SIZE = 64;
        private const float PIXELS_PER_UNIT = 100f; // the canvas reference: one texel is one client unit

        private readonly Sprite[] sprites = new Sprite[6];
        private readonly Texture2D[] textures = new Texture2D[6];

        public HudSkins()
        {
            Make(HudSkin.Panel, SIZE, SIZE, 14, (x, y) => Face(x, y, 10f, 0.72f, false));
            Make(HudSkin.Frame, SIZE, SIZE, 14, (x, y) => Edge(x, y, 10f));
            Make(HudSkin.Button, SIZE, SIZE, 12, (x, y) => Face(x, y, 7f, 0.55f, true));
            Make(HudSkin.Glow, SIZE, SIZE, 24, (x, y) => GlowAt(x, y));
            MakeBar();
        }

        /// The sprite of a skin, and how the Image draws it. Flat gives null: a plain rectangle.
        public Sprite SpriteOf(HudSkin skin)
        {
            return skin == HudSkin.Flat ? null : sprites[(int)skin];
        }

        public static Image.Type TypeOf(HudSkin skin)
        {
            switch (skin)
            {
                case HudSkin.Flat: return Image.Type.Simple;
                case HudSkin.Bar: return Image.Type.Tiled;
                default: return Image.Type.Sliced;
            }
        }

        public void Dispose()
        {
            for (int i = 0; i < sprites.Length; i++)
            {
                if (sprites[i] != null) UnityEngine.Object.Destroy(sprites[i]);
                if (textures[i] != null) UnityEngine.Object.Destroy(textures[i]);
            }
        }

        private void Make(HudSkin skin, int width, int height, float border, Func<int, int, Color> texel)
        {
            Texture2D texture = new Texture2D(width, height, TextureFormat.RGBA32, false, false);
            Color32[] pixels = new Color32[width * height];
            // Row 0 of the data is the bottom row of the texture; the functions take y from the top.
            for (int y = 0; y < height; y++)
            {
                for (int x = 0; x < width; x++) pixels[(height - 1 - y) * width + x] = texel(x, y);
            }
            texture.SetPixelData(pixels, 0, 0);
            texture.wrapMode = TextureWrapMode.Clamp;
            texture.filterMode = FilterMode.Bilinear;
            texture.Apply(false, true);
            textures[(int)skin] = texture;
            sprites[(int)skin] = Sprite.Create(texture, new Rect(0, 0, width, height), new Vector2(0.5f, 0.5f), PIXELS_PER_UNIT, 0,
                SpriteMeshType.FullRect, new Vector4(border, border, border, border));
        }

        private void MakeBar()
        {
            // One segment of 7 texels and a dark gap of 1; the bar tiles it along its length.
            Make(HudSkin.Bar, 8, 8, 0, (x, y) =>
            {
                float shade = 1.15f - 0.35f * y / 7f;
                float a = x == 7 ? 0.25f : 1f;
                return new Color(Math.Min(1f, shade), Math.Min(1f, shade), Math.Min(1f, shade), a);
            });
        }

        /// Inside the shape with corners cut by `cut` texels at the top left and the bottom right.
        private static float Inside(float x, float y, float cut)
        {
            float px = x + 0.5f, py = y + 0.5f;
            float d1 = (px + py) - cut;                       // top left corner
            float d2 = (SIZE - px) + (SIZE - py) - cut;       // bottom right corner
            return Mathf01(Math.Min(d1, d2) * 0.7f + 0.5f);
        }

        /// The distance (texels) from the point to the edge of the shape, inside.
        private static float EdgeDistance(float x, float y, float cut)
        {
            float px = x + 0.5f, py = y + 0.5f;
            float d = Math.Min(Math.Min(px, py), Math.Min(SIZE - px, SIZE - py));
            float diag1 = ((px + py) - cut) * 0.7071f;
            float diag2 = ((SIZE - px) + (SIZE - py) - cut) * 0.7071f;
            return Math.Min(d, Math.Min(diag1, diag2));
        }

        private static Color Face(int x, int y, float cut, float bottomShade, bool glassy)
        {
            float a = Inside(x, y, cut);
            float t = y / (float)(SIZE - 1);
            float shade = 1f - (1f - bottomShade) * t;
            if (glassy && t < 0.45f) shade += 0.22f * (1f - t / 0.45f);
            // Faint scan lines.
            if (y % 3 == 0) shade *= 0.94f;
            shade = Math.Min(1f, shade);
            return new Color(shade, shade, shade, a);
        }

        private static Color Edge(int x, int y, float cut)
        {
            float d = EdgeDistance(x, y, cut);
            if (d < 0) return new Color(1, 1, 1, 0);
            float line = d < 1.6f ? 1f : 0f;
            float glow = (float)Math.Exp(-(d - 1.6f) / 3f) * 0.45f;
            return new Color(1, 1, 1, Math.Min(1f, Math.Max(line, glow)));
        }

        private static Color GlowAt(int x, int y)
        {
            float px = x + 0.5f, py = y + 0.5f;
            float d = Math.Min(Math.Min(px, py), Math.Min(SIZE - px, SIZE - py));
            float a = Mathf01(d / 22f);
            a = a * a * (3f - 2f * a);
            return new Color(1, 1, 1, a);
        }

        private static float Mathf01(float v)
        {
            return v < 0 ? 0 : v > 1 ? 1 : v;
        }
    }
}
