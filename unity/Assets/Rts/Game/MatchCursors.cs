// The pointer cursors of a match, drawn in code (original art, nothing loaded): select, move, attack (an enemy under
// the pointer: attack that one; also attack-move), capture, build, blocked, target (a superweapon's aim), patrol,
// guard and force (force-fire). MatchBoot shows the kind that MatchApp.CursorKind gives for the pointer each frame.
//
// The game draws the cursor itself, on a canvas over everything, at the very client point that the frame picks at;
// the system cursor is hidden while the pointer is over the match. A hardware cursor (Cursor.SetCursor) is drawn
// by the system from its own pointer position, and on a Retina Mac its size and hotspot go through the backing
// scale and the Game view's zoom, which Unity's own pointer does not: the tip could sit away from the click.
// Drawn here, the hotspot is the pick point by construction, and the cursor scales with the screen like the HUD.
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Rts.Run;

namespace Rts.Game
{
    public static class MatchCursors
    {
        /// The side of the drawing, in shape units: a reticle's centre is at (16, 16).
        private const int SIDE = 32;
        /// Texels per shape unit: the texture is drawn at twice the side, so that it stays sharp on large screens.
        private const int TEXELS = 2;
        /// The side of the cursor on the screen, client units (a screen InputFrame.CLIENT_HEIGHT units high).
        public const float SIZE = 32;
        private const int SORTING_ORDER = 32000;
        private static readonly Color Ink = new Color(0.97f, 0.95f, 0.90f), Rim = new Color(0.06f, 0.06f, 0.07f);
        private static readonly Color Amber = new Color(0.94f, 0.65f, 0.23f), Green = new Color(0.45f, 0.86f, 0.45f), Red = new Color(0.94f, 0.33f, 0.27f);
        private static readonly Color Teal = new Color(0.36f, 0.84f, 0.88f);
        private static readonly Color Blue = new Color(0.40f, 0.70f, 1.00f), Orange = new Color(1.00f, 0.52f, 0.16f);
        private static readonly Dictionary<string, Texture2D> textures = new Dictionary<string, Texture2D>();
        private static GameObject canvasObject;
        private static RawImage image;
        private static string shown;

        /// The core tip of the arrow, shape units. Its dark rim reaches about 2 units further up and left, so the
        /// visible tip, and the hotspot, is at (ARROW_HOTSPOT, ARROW_HOTSPOT).
        private const float TIP = 3f, ARROW_HOTSPOT = 1f;

        /// The point of a kind that the click acts at, in shape units from the top left of the drawing: the visible
        /// tip of the arrow, the centre of a reticle.
        public static Vector2 Hotspot(string kind)
        {
            return kind == "select" || !IsKnown(kind) ? new Vector2(ARROW_HOTSPOT, ARROW_HOTSPOT) : new Vector2(SIDE / 2f, SIDE / 2f);
        }

        /// The texture of a kind (made once). Unknown kinds give the select arrow.
        public static Texture2D TextureOf(string kind)
        {
            if (!IsKnown(kind)) kind = "select";
            Texture2D texture;
            if (!textures.TryGetValue(kind, out texture) || texture == null)
            {
                texture = Draw(kind);
                textures[kind] = texture;
            }
            return texture;
        }

        /// While the cursor shows: its hotspot in screen pixels (origin at the bottom left) and its side in pixels.
        public static bool ShownAt(out Vector2 hotspotPixels, out float sidePixels)
        {
            hotspotPixels = Vector2.zero;
            sidePixels = 0;
            if (image == null || !image.enabled) return false;
            hotspotPixels = image.rectTransform.position;
            sidePixels = image.rectTransform.rect.width * image.canvas.scaleFactor;
            return true;
        }

        /// Shows the cursor of `kind` with its hotspot at client point (clientX, clientY) and hides the system cursor.
        public static void Show(string kind, double clientX, double clientY)
        {
            if (image == null) Make();
            if (!IsKnown(kind)) kind = "select";
            if (kind != shown)
            {
                shown = kind;
                image.texture = TextureOf(kind);
                Vector2 hotspot = Hotspot(kind);
                image.rectTransform.pivot = new Vector2(hotspot.x / SIDE, 1f - hotspot.y / SIDE);
            }
            image.rectTransform.anchoredPosition = new Vector2((float)clientX, -(float)clientY);
            image.enabled = true;
            Cursor.visible = false;
        }

        /// Hides the drawn cursor and gives the pointer back to the system cursor (the pointer left the match).
        public static void Hide()
        {
            if (image != null) image.enabled = false;
            Cursor.visible = true;
        }

        /// Destroys the canvas and gives the pointer back to the system cursor. MatchBoot calls it when it ends.
        public static void Dispose()
        {
            if (canvasObject != null) Object.Destroy(canvasObject);
            canvasObject = null;
            image = null;
            shown = null;
            Cursor.visible = true;
        }

        private static bool IsKnown(string kind)
        {
            return kind == "select" || kind == "move" || kind == "attack" || kind == "capture" || kind == "build" || kind == "blocked"
                || kind == "target" || kind == "patrol" || kind == "guard" || kind == "force";
        }

        /// A screen-space canvas over everything, laid out in client units like the HUD (CanvasScaler on the height).
        private static void Make()
        {
            // A hardware cursor of an earlier build of the game may still be set.
            Cursor.SetCursor(null, Vector2.zero, CursorMode.Auto);
            canvasObject = new GameObject("MatchCursor", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler));
            Canvas canvas = canvasObject.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = SORTING_ORDER;
            canvas.pixelPerfect = false;
            CanvasScaler scaler = canvasObject.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920f, (float)InputFrame.CLIENT_HEIGHT);
            scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.MatchWidthOrHeight;
            scaler.matchWidthOrHeight = 1f;
            GameObject imageObject = new GameObject("Cursor", typeof(RectTransform), typeof(RawImage));
            imageObject.transform.SetParent(canvasObject.transform, false);
            image = imageObject.GetComponent<RawImage>();
            image.raycastTarget = false;
            RectTransform rect = image.rectTransform;
            rect.anchorMin = rect.anchorMax = new Vector2(0f, 1f);
            rect.sizeDelta = new Vector2(SIZE, SIZE);
            image.enabled = false;
            shown = null;
        }

        /// Each pixel takes the shape's coverage at its centre, from a signed distance (negative inside): a one-pixel
        /// soft edge, a dark rim behind a light core.
        private static Texture2D Draw(string kind)
        {
            const int texels = SIDE * TEXELS;
            Texture2D texture = new Texture2D(texels, texels, TextureFormat.RGBA32, false);
            texture.filterMode = FilterMode.Bilinear;
            texture.wrapMode = TextureWrapMode.Clamp;
            Color32[] pixels = new Color32[texels * texels];
            for (int py = 0; py < texels; py++)
            {
                for (int px = 0; px < texels; px++)
                {
                    // x right, y down from the top left, in shape units: the texture's row 0 is the bottom, so flip.
                    float x = (px + 0.5f) / TEXELS, y = (texels - 1 - py + 0.5f) / TEXELS;
                    Color core;
                    float d = Shape(kind, x, y, out core);
                    float rim = Mathf.Clamp01(1.5f - (d - 1.6f));
                    float fill = Mathf.Clamp01(0.5f - d);
                    Color c = Color.Lerp(Rim, core, fill / Mathf.Max(rim, 0.001f));
                    c.a = Mathf.Max(rim * 0.85f, fill);
                    pixels[py * texels + px] = c;
                }
            }
            texture.SetPixels32(pixels);
            texture.Apply(false, false);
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
                case "patrol":
                {
                    core = Blue;
                    // Two arrows on a line, one each way: back and forth.
                    float ax = Mathf.Abs(x - cx);
                    float shaft = Mathf.Max(Mathf.Abs(y - cy) - 1.1f, ax - 11f);
                    float left = Mathf.Abs((x - (cx - 13f)) - Mathf.Abs(y - cy)) - 1.2f;
                    float headL = Mathf.Max(left, Mathf.Max(x - (cx - 6f), (cx - 13.5f) - x));
                    float right = Mathf.Abs(((cx + 13f) - x) - Mathf.Abs(y - cy)) - 1.2f;
                    float headR = Mathf.Max(right, Mathf.Max((cx + 6f) - x, x - (cx + 13.5f)));
                    return Mathf.Min(shaft, Mathf.Min(headL, headR));
                }
                case "guard":
                {
                    core = Teal;
                    // A shield: a rounded top and a point at the bottom, outlined, with a dot.
                    float ax = Mathf.Abs(x - cx);
                    float top = y < cy ? Mathf.Max(ax - 10f, (cy - 11f) - y) : 99f;
                    float bottom = y >= cy ? (ax + (y - cy) * 0.8f) - 10f : 99f;
                    float shield = Mathf.Abs(Mathf.Min(top, bottom)) - 1.3f;
                    return Mathf.Min(shield, r - 2.2f);
                }
                case "force":
                {
                    core = Orange;
                    // A reticle with a cross through the centre and a square frame: fire at anything.
                    float ax = Mathf.Abs(x - cx), ay = Mathf.Abs(y - cy);
                    float frame = Mathf.Abs(Mathf.Max(ax, ay) - 10f) - 1.2f;
                    float crossA = Mathf.Max(Mathf.Abs((x - cx) - (y - cy)) / 1.4142f - 1.1f, Mathf.Max(ax, ay) - 7f);
                    float crossB = Mathf.Max(Mathf.Abs((x - cx) + (y - cy)) / 1.4142f - 1.1f, Mathf.Max(ax, ay) - 7f);
                    return Mathf.Min(frame, Mathf.Min(crossA, crossB));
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
                    // An arrow: the core tip at (TIP, TIP), the edges down and to the right, a short tail.
                    float a = Mathf.Max(-(x - TIP), -(y - TIP));
                    float edge = (y - TIP) * 0.45f - (x - TIP);
                    float edge2 = (x - TIP) * 0.45f - (y - TIP);
                    float diag = ((x - TIP) + (y - TIP)) / 1.4142f - 17f;
                    float head = Mathf.Max(Mathf.Max(edge, edge2), diag) * 0.9f;
                    float tail = Mathf.Max(Mathf.Abs(((x - TIP) - (y - TIP)) / 1.4142f) - 2f, Mathf.Abs(((x - TIP) + (y - TIP)) / 1.4142f - 19f) - 6f);
                    return Mathf.Max(Mathf.Min(head, tail), a);
                }
            }
        }
    }
}
