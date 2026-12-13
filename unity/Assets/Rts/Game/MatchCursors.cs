// The pointer cursors of a match, drawn in code (original art, nothing loaded): select, move, attack, capture,
// build, blocked and target (a superweapon's aim). MatchBoot shows the kind that MatchApp.CursorKind gives for the pointer each frame.
using System.Collections.Generic;
using UnityEngine;

namespace Rts.Game
{
    public static class MatchCursors
    {
        private const int SIDE = 32;
        private static readonly Color Ink = new Color(0.97f, 0.95f, 0.90f), Rim = new Color(0.06f, 0.06f, 0.07f);
        private static readonly Color Amber = new Color(0.94f, 0.65f, 0.23f), Green = new Color(0.45f, 0.86f, 0.45f), Red = new Color(0.94f, 0.33f, 0.27f);
        private static readonly Color Teal = new Color(0.36f, 0.84f, 0.88f);
        private static readonly Dictionary<string, Texture2D> textures = new Dictionary<string, Texture2D>();
        private static string shown;

        /// Sets the cursor when the kind changes. Unknown kinds show the select arrow.
        public static void Show(string kind)
        {
            if (kind == shown) return;
            shown = kind;
            Texture2D texture;
            if (!textures.TryGetValue(kind, out texture))
            {
                texture = Draw(kind);
                textures[kind] = texture;
            }
            Vector2 hotspot = kind == "select" ? new Vector2(2, 2) : new Vector2(SIDE / 2, SIDE / 2);
            Cursor.SetCursor(texture, hotspot, CursorMode.Auto);
        }

        /// Each pixel takes the shape's coverage at its centre, from a signed distance (negative inside): a one-pixel
        /// soft edge, a dark rim behind a light core.
        private static Texture2D Draw(string kind)
        {
            Texture2D texture = new Texture2D(SIDE, SIDE, TextureFormat.RGBA32, false);
            texture.filterMode = FilterMode.Bilinear;
            Color32[] pixels = new Color32[SIDE * SIDE];
            for (int py = 0; py < SIDE; py++)
            {
                for (int px = 0; px < SIDE; px++)
                {
                    // x right, y down from the top left: the texture's row 0 is the bottom, so flip.
                    float x = px + 0.5f, y = SIDE - 1 - py + 0.5f;
                    Color core;
                    float d = Shape(kind, x, y, out core);
                    float rim = Mathf.Clamp01(1.5f - (d - 1.6f));
                    float fill = Mathf.Clamp01(0.5f - d);
                    Color c = Color.Lerp(Rim, core, fill / Mathf.Max(rim, 0.001f));
                    c.a = Mathf.Max(rim * 0.85f, fill);
                    pixels[py * SIDE + px] = c;
                }
            }
            texture.SetPixels32(pixels);
            texture.Apply(false, true);
            return texture;
        }

        /// The distance from (x, y) to the shape's core stroke or fill, in pixels; core: its colour.
        private static float Shape(string kind, float x, float y, out Color core)
        {
            float cx = SIDE / 2f, cy = SIDE / 2f;
            float r = Mathf.Sqrt((x - cx) * (x - cx) + (y - cy) * (y - cy));
            switch (kind)
            {
                case "move":
                {
                    core = Green;
                    // Four chevrons pointing in at the centre.
                    float ax = Mathf.Abs(x - cx), ay = Mathf.Abs(y - cy);
                    float u = Mathf.Max(ax, ay), v = Mathf.Min(ax, ay);
                    float chevron = Mathf.Abs(u - 6f - v) - 1.3f;
                    return Mathf.Max(chevron, v - 4.5f);
                }
                case "attack":
                {
                    core = Red;
                    float ring = Mathf.Abs(r - 9f) - 1.2f;
                    float ax = Mathf.Abs(x - cx), ay = Mathf.Abs(y - cy);
                    float tickH = Mathf.Max(ay - 1.1f, Mathf.Abs(ax - 10.5f) - 4.5f);
                    float tickV = Mathf.Max(ax - 1.1f, Mathf.Abs(ay - 10.5f) - 4.5f);
                    float dot = r - 1.8f;
                    return Mathf.Min(Mathf.Min(ring, dot), Mathf.Min(tickH, tickV));
                }
                case "capture":
                {
                    core = Teal;
                    // A progress ring three quarters full (open at the top right) around a small square: the point.
                    float ring = Mathf.Abs(r - 10f) - 1.4f;
                    bool gap = x > cx && y < cy;
                    float arc = gap ? 99f : ring;
                    float ax = Mathf.Abs(x - cx), ay = Mathf.Abs(y - cy);
                    float square = Mathf.Max(ax, ay) - 3.5f;
                    return Mathf.Min(arc, square);
                }
                case "build":
                {
                    core = Amber;
                    float ax = Mathf.Abs(x - cx), ay = Mathf.Abs(y - cy);
                    // Corner brackets of a square and a plus in the middle.
                    float box = Mathf.Abs(Mathf.Max(ax, ay) - 11f) - 1.2f;
                    float corners = Mathf.Max(box, 5f - Mathf.Min(ax, ay));
                    float plus = Mathf.Min(Mathf.Max(ax - 1.1f, ay - 5f), Mathf.Max(ay - 1.1f, ax - 5f));
                    return Mathf.Min(corners, plus);
                }
                case "target":
                {
                    core = Red;
                    // Two rings and four long ticks that reach past them: a superweapon's aim.
                    float outer = Mathf.Abs(r - 12.5f) - 1.1f;
                    float inner = Mathf.Abs(r - 5f) - 1.0f;
                    float ax = Mathf.Abs(x - cx), ay = Mathf.Abs(y - cy);
                    float tickH = Mathf.Max(ay - 0.9f, Mathf.Abs(ax - 10f) - 5.5f);
                    float tickV = Mathf.Max(ax - 0.9f, Mathf.Abs(ay - 10f) - 5.5f);
                    return Mathf.Min(Mathf.Min(outer, inner), Mathf.Min(tickH, tickV));
                }
                case "blocked":
                {
                    core = Red;
                    float ring = Mathf.Abs(r - 10f) - 1.6f;
                    // The slash from top right to bottom left, inside the ring.
                    float slash = Mathf.Abs((x - cx) + (y - cy)) / 1.4142f - 1.6f;
                    return Mathf.Min(ring, Mathf.Max(slash, r - 10f));
                }
                default:
                {
                    core = Ink;
                    // An arrow: the tip at (2, 2), the edges down and to the right, a short tail.
                    float a = Mathf.Max(-(x - 2f), -(y - 2f));
                    float edge = (y - 2f) * 0.45f - (x - 2f);
                    float edge2 = (x - 2f) * 0.45f - (y - 2f);
                    float diag = ((x - 2f) + (y - 2f)) / 1.4142f - 17f;
                    float head = Mathf.Max(Mathf.Max(edge, edge2), diag) * 0.9f;
                    float tail = Mathf.Max(Mathf.Abs(((x - 2f) - (y - 2f)) / 1.4142f) - 2f, Mathf.Abs(((x - 2f) + (y - 2f)) / 1.4142f - 19f) - 6f);
                    return Mathf.Max(Mathf.Min(head, tail), a);
                }
            }
        }
    }
}
