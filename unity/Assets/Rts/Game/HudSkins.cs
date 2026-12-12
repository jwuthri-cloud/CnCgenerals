// The pictures of the HUD skins (HudSkin), made in code: grey shapes whose alpha draws the form, tinted by the
// item colour. Nothing is downloaded: the armour, the bolts, the scratches and the glyphs are all drawn here.
// The first five (Panel, Frame, Button, Bar, Glow) are the light skins of the first HUD. The console skins (Plate,
// Bezel, Recess, Key, KeyDown) are drawn at two texels per client unit, so they stay sharp at 1440 lines; the light
// comes from the top left.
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
        private const float FINE_PIXELS_PER_UNIT = 200f; // two texels per client unit
        private static readonly int SKIN_COUNT = Enum.GetValues(typeof(HudSkin)).Length;
        /// The facet light: from the top left (x right, y down).
        private const float LIGHT_X = -0.51f, LIGHT_Y = -0.86f;

        private readonly Sprite[] sprites = new Sprite[SKIN_COUNT];
        private readonly Texture2D[] textures = new Texture2D[SKIN_COUNT];

        public HudSkins()
        {
            Make(HudSkin.Panel, SIZE, SIZE, 14, PIXELS_PER_UNIT, (x, y) => Face(x, y, 10f, 0.72f, false));
            Make(HudSkin.Frame, SIZE, SIZE, 14, PIXELS_PER_UNIT, (x, y) => Edge(x, y, 10f));
            Make(HudSkin.Button, SIZE, SIZE, 12, PIXELS_PER_UNIT, (x, y) => Face(x, y, 7f, 0.55f, true));
            Make(HudSkin.Glow, SIZE, SIZE, 24, PIXELS_PER_UNIT, (x, y) => GlowAt(x, y));
            MakeBar();

            Make(HudSkin.Plate, 256, 256, 36, FINE_PIXELS_PER_UNIT, (x, y) => Plate(x, y, 256));
            Make(HudSkin.Bezel, 128, 128, 30, FINE_PIXELS_PER_UNIT, (x, y) => Bezel(x, y, 128));
            Make(HudSkin.Recess, 96, 96, 22, FINE_PIXELS_PER_UNIT, (x, y) => Recess(x, y, 96));
            Make(HudSkin.Key, 96, 96, 22, FINE_PIXELS_PER_UNIT, (x, y) => Key(x, y, 96, false));
            Make(HudSkin.KeyDown, 96, 96, 22, FINE_PIXELS_PER_UNIT, (x, y) => Key(x, y, 96, true));
            Make(HudSkin.Sweep, 8, 8, 0, PIXELS_PER_UNIT, (x, y) => Color.white);
            Make(HudSkin.Ring, 128, 128, 0, PIXELS_PER_UNIT, (x, y) => RingAt(x, y, 128));
            Make(HudSkin.Shade, 4, 64, 0, PIXELS_PER_UNIT, (x, y) => { float t = y / 63f; return new Color(1, 1, 1, t * t); });
            Make(HudSkin.Credits, 96, 96, 0, PIXELS_PER_UNIT, (x, y) => OreGlyph(x, y, 96));
            Make(HudSkin.Units, 96, 96, 0, PIXELS_PER_UNIT, (x, y) => TrooperGlyph(x, y, 96));
            Make(HudSkin.Clock, 96, 96, 0, PIXELS_PER_UNIT, (x, y) => ClockGlyph(x, y, 96));
            Make(HudSkin.Chevron, 96, 96, 0, PIXELS_PER_UNIT, (x, y) => ChevronGlyph(x, y, 96));

            // The glass HUD, at two texels per client unit: a 48-unit box with 16-unit borders and 8-unit cut corners.
            Make(HudSkin.Glass, 96, 96, 32, FINE_PIXELS_PER_UNIT, (x, y) => GlassAt(x, y, 96));
            Make(HudSkin.Edge, 96, 96, 32, FINE_PIXELS_PER_UNIT, (x, y) => HairAt(x, y, 96));
            Make(HudSkin.Facet, 96, 96, 32, FINE_PIXELS_PER_UNIT, (x, y) => Grey(1f, Mathf01(Chamfer(x + 0.5f, y + 0.5f, 96, 96, CHAMFER))));
            Make(HudSkin.Chip, 32, 32, 10, FINE_PIXELS_PER_UNIT, (x, y) => Grey(1f, Mathf01(Rounded(x + 0.5f, y + 0.5f, 32, 32, 6f))));
            Make(HudSkin.ShadeUp, 4, 64, 0, PIXELS_PER_UNIT, (x, y) => { float t = 1f - y / 63f; return new Color(1, 1, 1, t * t); });
            Make(HudSkin.Light, SIZE, SIZE, 24, PIXELS_PER_UNIT, (x, y) => GlowAt(x, y));
        }

        /// The cut of the two chamfered corners of Glass, Edge and Facet, in texels.
        private const float CHAMFER = 16f;

        /// The mask of the frosted glass: alpha is the shape; red is the sheen, strongest along the top edge and a
        /// little along the other edges.
        private static Color GlassAt(int x, int y, int size)
        {
            float d = Chamfer(x + 0.5f, y + 0.5f, size, size, CHAMFER);
            float sheen = 0.8f * Mathf01(1f - (y - 1f) / 22f) + 0.35f * Mathf01(1f - (d - 1f) / 4f);
            return new Color(Mathf01(sheen), 0, 0, Mathf01(d));
        }

        /// A hairline one client unit wide along the outline of the glass shape.
        private static Color HairAt(int x, int y, int size)
        {
            float d = Chamfer(x + 0.5f, y + 0.5f, size, size, CHAMFER);
            return Grey(1f, Mathf01(Math.Min(d - 0.5f, 2.5f - d) + 0.5f));
        }

        /// Distance in texels into a box whose top-left and bottom-right corners are cut at 45 degrees; negative outside.
        private static float Chamfer(float px, float py, float width, float height, float cut)
        {
            float d = Math.Min(Math.Min(px, py), Math.Min(width - px, height - py));
            d = Math.Min(d, (px + py - cut) * 0.70710678f);
            return Math.Min(d, (width - px + height - py - cut) * 0.70710678f);
        }

        /// Distance in texels into a box with round corners of `radius`; negative outside.
        private static float Rounded(float px, float py, float width, float height, float radius)
        {
            float dx = Math.Abs(px - width / 2f) - (width / 2f - radius);
            float dy = Math.Abs(py - height / 2f) - (height / 2f - radius);
            float ox = Math.Max(dx, 0f), oy = Math.Max(dy, 0f);
            return radius - (float)Math.Sqrt(ox * ox + oy * oy) - Math.Min(Math.Max(dx, dy), 0f);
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
                case HudSkin.Plate: return Image.Type.Tiled;
                case HudSkin.Sweep: return Image.Type.Filled;
                case HudSkin.Ring:
                case HudSkin.Shade:
                case HudSkin.Credits:
                case HudSkin.Units:
                case HudSkin.Clock:
                case HudSkin.Chevron:
                case HudSkin.ShadeUp:
                    return Image.Type.Simple;
                default: return Image.Type.Sliced;
            }
        }

        /// The Sweep is a clock wipe from the top, counter-clockwise, so the uncovered part grows clockwise.
        public static void Configure(Image image, HudSkin skin)
        {
            if (skin != HudSkin.Sweep) return;
            image.fillMethod = Image.FillMethod.Radial360;
            image.fillOrigin = (int)Image.Origin360.Top;
            image.fillClockwise = false;
        }

        public void Dispose()
        {
            for (int i = 0; i < sprites.Length; i++)
            {
                if (sprites[i] != null) UnityEngine.Object.Destroy(sprites[i]);
                if (textures[i] != null) UnityEngine.Object.Destroy(textures[i]);
            }
        }

        private void Make(HudSkin skin, int width, int height, float border, float pixelsPerUnit, Func<int, int, Color> texel)
        {
            // A mip chain: the skins and glyphs are drawn smaller than their texels (two texels per client unit,
            // glyphs of 96 texels in boxes of 11 to 20 units), and without mips the shrink aliases.
            Texture2D texture = new Texture2D(width, height, TextureFormat.RGBA32, true, false);
            Color32[] pixels = new Color32[width * height];
            // Row 0 of the data is the bottom row of the texture; the functions take y from the top.
            for (int y = 0; y < height; y++)
            {
                for (int x = 0; x < width; x++) pixels[(height - 1 - y) * width + x] = texel(x, y);
            }
            texture.SetPixelData(pixels, 0, 0);
            texture.wrapMode = TextureWrapMode.Clamp;
            texture.filterMode = FilterMode.Trilinear;
            texture.Apply(true, true);
            textures[(int)skin] = texture;
            sprites[(int)skin] = Sprite.Create(texture, new Rect(0, 0, width, height), new Vector2(0.5f, 0.5f), pixelsPerUnit, 0,
                SpriteMeshType.FullRect, new Vector4(border, border, border, border));
        }

        private void MakeBar()
        {
            // One segment of 7 texels and a dark gap of 1; the bar tiles it along its length.
            Make(HudSkin.Bar, 8, 8, 0, PIXELS_PER_UNIT, (x, y) =>
            {
                float shade = 1.15f - 0.35f * y / 7f;
                float a = x == 7 ? 0.25f : 1f;
                return new Color(Math.Min(1f, shade), Math.Min(1f, shade), Math.Min(1f, shade), a);
            });
        }

        // --- The armoured console --------------------------------------------------------------------

        /// Armour plate: brushed steel with mottling, scratches and worn specks, a dark outline, a lit chamfer on the
        /// top and left, a dark one on the bottom and right, a groove inside it, and a bolt in each corner.
        /// The middle tiles (Image.Type.Tiled), so its noise repeats with the period of the texture.
        private static Color Plate(int x, int y, int size)
        {
            float px = x + 0.5f, py = y + 0.5f;
            const float cut = 14f;
            float nx, ny;
            float d = CutBoxDistance(px, py, size, size, cut, out nx, out ny);
            if (d < 0) return Clear();

            float face = 0.60f
                + 0.07f * (Fbm(px, py, size, 32) - 0.5f)
                + 0.035f * (Hash((int)py, 7) - 0.5f)                 // brushed rows
                + 0.03f * (Noise(px / 24f, py / 1.5f, size / 24, size, 3) - 0.5f);
            face += Scratches(px, py);
            float wear = Hash(x * 3 + 1, y * 5 + 2);
            float a = Smooth01(d / 1.2f);
            float l;
            if (d < 1.6f) l = 0.10f;                                   // outline
            else if (d < 8f)                                           // chamfer
            {
                l = 0.50f + 0.40f * Facet(nx, ny);
                if (wear > 0.86f) l += 0.18f;                          // bright chipped paint on the edge
            }
            else if (d < 9.5f) l = 0.30f;                              // groove
            else if (d < 11f) l = 0.72f;                               // lit groove lip
            else l = face;

            // Bolts in the corners, which the tiling never repeats.
            l = Bolt(px, py, 20f, 20f, l);
            l = Bolt(px, py, size - 20f, 20f, l);
            l = Bolt(px, py, 20f, size - 20f, l);
            l = Bolt(px, py, size - 20f, size - 20f, l);
            return Grey(l, a);
        }

        /// A raised steel frame with bolts at the corners and an inner lip; clear inside.
        private static Color Bezel(int x, int y, int size)
        {
            float px = x + 0.5f, py = y + 0.5f;
            float nx, ny;
            float d = CutBoxDistance(px, py, size, size, 12f, out nx, out ny);
            if (d < 0) return Clear();
            const float width = 24f;
            if (d > width) return Clear();
            float a = Smooth01(d / 1.2f) * Smooth01((width - d) / 1.2f);
            float face = 0.66f + 0.05f * (Fbm(px, py, size, 16) - 0.5f) + 0.025f * (Hash((int)py, 11) - 0.5f) + Scratches(px * 1.7f, py * 1.7f) * 0.6f;
            float l;
            if (d < 1.6f) l = 0.08f;
            else if (d < 6f) l = 0.50f + 0.42f * Facet(nx, ny);       // outer chamfer
            else if (d < 16f) l = face;                                // flat top
            else if (d < 21f) l = 0.42f - 0.30f * Facet(nx, ny);      // inner chamfer: it faces inwards
            else l = 0.06f;                                            // inner lip
            l = Bolt(px, py, 12f, 12f, l);
            l = Bolt(px, py, size - 12f, 12f, l);
            l = Bolt(px, py, 12f, size - 12f, l);
            l = Bolt(px, py, size - 12f, size - 12f, l);
            return Grey(l, a);
        }

        /// A sunken screen: the frame casts a shadow on the top and left, a thin light lip on the bottom and right.
        /// The middle is plain, because a sliced middle stretches.
        private static Color Recess(int x, int y, int size)
        {
            float px = x + 0.5f, py = y + 0.5f;
            float top = py, left = px, bottom = size - py, right = size - px;
            float l = 0.55f;
            l *= 1f - 0.55f * (float)Math.Exp(-top / 7f) - 0.35f * (float)Math.Exp(-left / 7f);
            if (bottom < 1.5f || right < 1.5f) l = 0.95f;
            else if (top < 1.5f || left < 1.5f) l = 0.05f;
            return Grey(Math.Max(0f, l), 1f);
        }

        /// A machined button with cut corners at the top left and the bottom right. Down: the light on the chamfer
        /// turns over and the face is darker.
        private static Color Key(int x, int y, int size, bool down)
        {
            float px = x + 0.5f, py = y + 0.5f;
            float nx, ny;
            float d = CutBoxDistance(px, py, size, size, 12f, out nx, out ny);
            if (d < 0) return Clear();
            float a = Smooth01(d / 1.2f);
            float facet = Facet(nx, ny) * (down ? -1f : 1f);
            float l;
            if (d < 1.6f) l = 0.06f;
            else if (d < 6f) l = 0.48f + 0.42f * facet;
            else if (d < 7.2f) l = down ? 0.25f : 0.85f;               // a thin light at the edge of the face
            else l = down ? 0.40f : 0.55f;
            return Grey(l, a);
        }

        private static Color RingAt(int x, int y, int size)
        {
            float c = size / 2f;
            float r = (float)Math.Sqrt((x + 0.5f - c) * (x + 0.5f - c) + (y + 0.5f - c) * (y + 0.5f - c));
            float line = 1f - Smooth01((Math.Abs(r - (c - 6f)) - 2.5f) / 1.5f);
            return new Color(1, 1, 1, line);
        }

        // --- Glyphs (white; the item colour tints them) ------------------------------------------------

        /// An ore nugget: a lumpy, flat-bottomed rock with a lit upper-left face, a darker lower-right face and a few
        /// fracture lines.
        private static Color OreGlyph(int x, int y, int size)
        {
            float u = (x + 0.5f) / size - 0.5f, v = (y + 0.5f) / size - 0.5f;
            float a = (float)Math.Atan2(v, u);
            float r = 0.36f + 0.035f * (float)Math.Sin(3f * a + 0.6f) + 0.025f * (float)Math.Sin(5f * a + 2.1f) + 0.015f * (float)Math.Sin(8f * a);
            float d = (float)Math.Sqrt(u * u + (v * 1.25f + 0.03f) * (v * 1.25f + 0.03f)) - r;
            float shape = Math.Max(d, v - 0.27f);                       // flat underside
            float alpha = 1f - Smooth01(shape * size / 1.5f + 0.5f);
            float l = u + v < -0.04f ? 1f : (u - v > 0.18f ? 0.62f : 0.8f); // three faces, lit from the top left
            if (Segment(u, v, -0.05f, -0.02f, 0.2f, -0.2f) < 0.012f || Segment(u, v, -0.05f, -0.02f, -0.12f, 0.22f) < 0.012f
                || Segment(u, v, -0.05f, -0.02f, -0.3f, -0.08f) < 0.012f) l = 0.45f;
            return new Color(l, l, l, alpha);
        }

        /// A helmet and shoulders.
        private static Color TrooperGlyph(int x, int y, int size)
        {
            float u = (x + 0.5f) / size - 0.5f, v = (y + 0.5f) / size - 0.5f;
            float head = (float)Math.Sqrt(u * u + (v + 0.16f) * (v + 0.16f)) - 0.17f;
            float brim = Math.Max(Math.Abs(u) - 0.24f, Math.Abs(v + 0.08f) - 0.03f);
            float body = Math.Max(Math.Abs(u) - (0.30f - 0.1f * Math.Max(0f, 0.48f - v)), Math.Max(0.12f - v, v - 0.46f));
            float shape = Math.Min(head, Math.Min(brim, body));
            float a = 1f - Smooth01(shape * size / 1.5f + 0.5f);
            float gap = Math.Abs(v - 0.075f) < 0.02f && Math.Abs(u) < 0.24f ? 0f : 1f; // a neck line between helmet and body
            return new Color(1, 1, 1, a * gap);
        }

        private static Color ClockGlyph(int x, int y, int size)
        {
            float u = (x + 0.5f) / size - 0.5f, v = (y + 0.5f) / size - 0.5f;
            float r = (float)Math.Sqrt(u * u + v * v);
            float ring = Math.Abs(r - 0.38f) - 0.05f;
            float hand1 = Segment(u, v, 0f, 0f, 0f, -0.27f) - 0.04f;
            float hand2 = Segment(u, v, 0f, 0f, 0.19f, 0.08f) - 0.04f;
            float shape = Math.Min(ring, Math.Min(hand1, hand2));
            float a = 1f - Smooth01(shape * size / 1.5f + 0.5f);
            return new Color(1, 1, 1, a);
        }

        /// A rank chevron: a thick V that points up.
        private static Color ChevronGlyph(int x, int y, int size)
        {
            float u = (x + 0.5f) / size - 0.5f, v = (y + 0.5f) / size - 0.5f;
            float left = Segment(u, v, -0.36f, 0.16f, 0f, -0.16f) - 0.09f;
            float right = Segment(u, v, 0.36f, 0.16f, 0f, -0.16f) - 0.09f;
            float shape = Math.Min(left, right);
            float a = 1f - Smooth01(shape * size / 1.5f + 0.5f);
            return new Color(1, 1, 1, a);
        }

        // --- The light skins of the first HUD ----------------------------------------------------------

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

        // --- Helpers ---------------------------------------------------------------------------------

        /// Distance inside a width x height box whose four corners are cut by `cut` texels at 45 degrees; negative
        /// outside. (nx, ny) is the outward normal of the nearest edge.
        private static float CutBoxDistance(float px, float py, float width, float height, float cut, out float nx, out float ny)
        {
            float d = px; nx = -1; ny = 0;
            if (py < d) { d = py; nx = 0; ny = -1; }
            if (width - px < d) { d = width - px; nx = 1; ny = 0; }
            if (height - py < d) { d = height - py; nx = 0; ny = 1; }
            const float s = 0.70710678f;
            float tl = (px + py - cut) * s;
            if (tl < d) { d = tl; nx = -s; ny = -s; }
            float tr = ((width - px) + py - cut) * s;
            if (tr < d) { d = tr; nx = s; ny = -s; }
            float bl = (px + (height - py) - cut) * s;
            if (bl < d) { d = bl; nx = -s; ny = s; }
            float br = ((width - px) + (height - py) - cut) * s;
            if (br < d) { d = br; nx = s; ny = s; }
            return d;
        }

        /// How much a facet with outward normal (nx, ny) faces the light: -1 to 1.
        private static float Facet(float nx, float ny)
        {
            return nx * LIGHT_X + ny * LIGHT_Y;
        }

        /// A domed hex-head bolt of radius 5 at (cx, cy), lit from the top left, with a dark ring around it.
        private static float Bolt(float px, float py, float cx, float cy, float under)
        {
            float dx = px - cx, dy = py - cy;
            float r = (float)Math.Sqrt(dx * dx + dy * dy);
            const float radius = 5f;
            if (r > radius + 1.6f) return under;
            if (r > radius) return 0.12f;
            float nz = (float)Math.Sqrt(Math.Max(0f, 1f - (r / radius) * (r / radius)));
            float lit = (dx / radius) * LIGHT_X + (dy / radius) * LIGHT_Y;
            float l = 0.38f + 0.38f * lit + 0.22f * nz;
            // A slot across the head.
            if (Math.Abs(dx + dy) < 1.0f && r < radius - 1.2f) l *= 0.45f;
            return l;
        }

        /// A few thin scratches, bright and dark, inside 16..240 so they never cross a tile edge.
        private static float Scratches(float px, float py)
        {
            float s = 0f;
            for (int i = 0; i < 18; i++)
            {
                float ax = 16f + 224f * Hash(i, 101), ay = 16f + 224f * Hash(i, 103);
                float angle = 6.2831853f * Hash(i, 107);
                float length = 10f + 46f * Hash(i, 109);
                float bx = Math.Min(240f, Math.Max(16f, ax + length * (float)Math.Cos(angle)));
                float by = Math.Min(240f, Math.Max(16f, ay + length * (float)Math.Sin(angle)));
                float d = Segment(px, py, ax, ay, bx, by);
                if (d < 0.9f) s += (i % 3 == 0 ? -0.10f : 0.09f) * (1f - d / 0.9f);
            }
            return s;
        }

        /// Distance from (px, py) to the segment a-b.
        private static float Segment(float px, float py, float ax, float ay, float bx, float by)
        {
            float vx = bx - ax, vy = by - ay, wx = px - ax, wy = py - ay;
            float t = Math.Max(0f, Math.Min(1f, (wx * vx + wy * vy) / Math.Max(1e-6f, vx * vx + vy * vy)));
            float dx = wx - t * vx, dy = wy - t * vy;
            return (float)Math.Sqrt(dx * dx + dy * dy);
        }

        /// Four octaves of value noise that repeat every `period` texels; `cell` is the size of the coarsest cell.
        private static float Fbm(float px, float py, int period, int cell)
        {
            float sum = 0f, weight = 0.5f, total = 0f;
            for (int octave = 0; octave < 4 && cell >= 2; octave++)
            {
                sum += weight * Noise(px / cell, py / cell, period / cell, period / cell, octave + 1);
                total += weight;
                weight *= 0.5f;
                cell /= 2;
            }
            return total > 0f ? sum / total : 0.5f;
        }

        /// Value noise on a grid of periodX x periodY cells, smooth between cells.
        private static float Noise(float x, float y, int periodX, int periodY, int seed)
        {
            int x0 = (int)Math.Floor(x), y0 = (int)Math.Floor(y);
            float fx = x - x0, fy = y - y0;
            fx = fx * fx * (3f - 2f * fx);
            fy = fy * fy * (3f - 2f * fy);
            float a = Lattice(x0, y0, periodX, periodY, seed), b = Lattice(x0 + 1, y0, periodX, periodY, seed);
            float c = Lattice(x0, y0 + 1, periodX, periodY, seed), d = Lattice(x0 + 1, y0 + 1, periodX, periodY, seed);
            return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy;
        }

        private static float Lattice(int x, int y, int periodX, int periodY, int seed)
        {
            periodX = Math.Max(1, periodX);
            periodY = Math.Max(1, periodY);
            return Hash(((x % periodX) + periodX) % periodX + 977 * seed, ((y % periodY) + periodY) % periodY);
        }

        /// A hash of two integers to 0..1.
        private static float Hash(int a, int b)
        {
            unchecked
            {
                uint h = (uint)a * 374761393u + (uint)b * 668265263u;
                h = (h ^ (h >> 13)) * 1274126177u;
                h ^= h >> 16;
                return (h & 0xFFFFFF) / 16777216f;
            }
        }

        private static Color Grey(float l, float a)
        {
            l = Mathf01(l);
            return new Color(l, l, l, a);
        }

        private static Color Clear()
        {
            return new Color(1, 1, 1, 0);
        }

        private static float Smooth01(float v)
        {
            v = Mathf01(v);
            return v * v * (3f - 2f * v);
        }

        private static float Mathf01(float v)
        {
            return v < 0 ? 0 : v > 1 ? 1 : v;
        }
    }
}
