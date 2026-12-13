// Copies the HudFrame of Rts.Run into UI objects on one canvas (docs/unity/unity-layer.md, section 7.4).
// It decides nothing: every position, size, colour and text comes from the frame, the fonts are Barlow Condensed, and the
// canvas distance comes from Rts.Run.HudStyle. Rts.Run does the hit test, so the canvas has no raycaster.
// Cost: the items are split, in draw order, into nested canvases of CHUNK items each, so a moving item (the scan line,
// an ease, a ping) rebuilds only its own chunk and the still parts of the HUD stay batched. An item whose kind changes
// takes a pooled object of its kind from its chunk; nothing is destroyed until Dispose.
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Rendering.Universal;
using Rts.Run;

namespace Rts.Game
{
    public sealed class HudView
    {
        private const string CANVAS_NAME = "Hud";
        private const string SLOT_PREFIX = "hud-";
        /// The one image name of a HudItem; its picture is HudFrame.minimap.
        private const string MINIMAP_IMAGE = "minimap";
        /// The reference width of the canvas scaler. With matchWidthOrHeight = 1 only the height sets the scale,
        /// so this width has no effect; 1920 x 1080 is the reference of the contract.
        private const float REFERENCE_WIDTH = 1920f;
        /// CanvasScaler.matchWidthOrHeight: 1 matches the height only, so one canvas unit is one client unit.
        private const float MATCH_HEIGHT = 1f;

        /// Anchors and pivot at the top-left corner of the canvas: client x stays x, client y becomes -y.
        private static readonly Vector2 TOP_LEFT = new Vector2(0f, 1f);
        /// The minimap bytes are top row first, and row 0 of a Unity texture is the bottom row: the rectangle flips v.
        private static readonly Rect FLIPPED_UV = new Rect(0f, 1f, 1f, -1f);
        private static readonly Rect PLAIN_UV = new Rect(0f, 0f, 1f, 1f);

        private readonly GameObject root;
        private readonly Transform canvasTransform;
        /// Barlow Condensed (OFL-1.1, unity/Assets/Rts/Fonts/Resources): Medium for plain text, SemiBold for bold
        /// text, Bold for bold text of LARGE_FONT client units or more.
        private readonly Font font;
        private readonly Font fontSemiBold;
        private readonly Font fontBold;
        private const string FONT_PATH = "Rts/Fonts/BarlowCondensed-";
        private const int LARGE_FONT = 18;
        private readonly List<Slot> slots = new List<Slot>();
        /// Items per nested canvas. Draw order across chunks is the hierarchy order of the chunk canvases.
        private const int CHUNK = 32;
        private readonly List<Chunk> chunks = new List<Chunk>();
        private readonly HudSkins skins = new HudSkins();
        private readonly UnitIcons icons;
        /// The materials of the glass HUD: frosted glass (Rts/HudGlass), added light (Rts/HudLight) and the camera feed
        /// of the live portrait (Rts/HudFeed). Every other item draws with the default UI material.
        private readonly Material glass;
        private readonly Material light;
        private readonly Material feed;
        private Texture2D minimapTexture;
        private int minimapSize;
        private bool minimapUploaded;
        private int minimapVersion;
        private bool disposed;

        /// Makes the canvas under `parent`, drawn by `camera` in the mode "screen space, camera".
        /// Throws when a font of Resources/Rts/Fonts is missing.
        public HudView(Transform parent, Camera camera)
        {
            if (parent == null) throw new System.InvalidOperationException("HudView: the parent transform is null; pass the match root");
            if (camera == null) throw new System.InvalidOperationException("HudView: the camera is null; pass the match camera");

            font = LoadFont("Medium");
            fontSemiBold = LoadFont("SemiBold");
            fontBold = LoadFont("Bold");

            glass = MakeMaterial("Rts/HudGlass");
            light = MakeMaterial("Rts/HudLight");
            feed = MakeMaterial("Rts/HudFeed");
            // The glass blurs the opaque picture of the scene: the camera must make it.
            camera.GetUniversalAdditionalCameraData().requiresColorTexture = true;

            icons = new UnitIcons(parent);
            root = new GameObject(CANVAS_NAME, typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler));
            canvasTransform = root.GetComponent<RectTransform>();
            canvasTransform.SetParent(parent, false);

            Canvas canvas = root.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceCamera;
            canvas.worldCamera = camera;
            canvas.planeDistance = (float)HudStyle.CANVAS_PLANE_DISTANCE;
            // The colours of the frame are sRGB; the UI shader converts them in a linear colour space.
            canvas.vertexColorAlwaysGammaSpace = true;
            // A manual Camera.Render into a render target sizes the canvas to that target.
            canvas.updateRectTransformForStandalone = StandaloneRenderResize.Enabled;

            CanvasScaler scaler = root.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(REFERENCE_WIDTH, (float)InputFrame.CLIENT_HEIGHT);
            scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.MatchWidthOrHeight;
            scaler.matchWidthOrHeight = MATCH_HEIGHT;
        }

        /// Shows the items of `frame` in draw order. Null hides everything that the view drew.
        /// Call it every frame, after the camera pose is applied.
        public void Apply(HudFrame frame)
        {
            if (disposed) throw new System.InvalidOperationException("HudView.Apply: the view was disposed; MatchBoot makes a new one");

            if (frame == null)
            {
                for (int i = 0; i < slots.Count; i++) Hide(slots[i]);
                return;
            }

            int capacity = frame.items == null ? 0 : frame.items.Length;
            if (frame.count < 0 || frame.count > capacity)
            {
                throw new System.InvalidOperationException("HudView.Apply: the frame has count " + frame.count + " but " + capacity + " items");
            }

            for (int i = 0; i < frame.count; i++)
            {
                HudItem item = frame.items[i];
                if (item == null) throw new System.InvalidOperationException("HudView.Apply: item " + i + " of the frame is null");
                Slot slot = SlotFor(i, item.kind);
                Show(slot);
                Write(slot, item, frame.minimap);
            }
            for (int i = frame.count; i < slots.Count; i++) Hide(slots[i]);

            for (int c = 0; c < chunks.Count; c++)
            {
                Chunk chunk = chunks[c];
                if (!chunk.orderDirty) continue;
                chunk.orderDirty = false;
                // Ascending: slot i goes to sibling i - first, ahead of the pooled objects; a slot in place is not moved.
                int first = c * CHUNK;
                int end = System.Math.Min(slots.Count, first + CHUNK);
                for (int i = first; i < end; i++)
                {
                    if (slots[i].rect.GetSiblingIndex() != i - first) slots[i].rect.SetSiblingIndex(i - first);
                }
            }
        }

        /// Destroys the canvas with every slot, the minimap texture and the font. A second call does nothing.
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            slots.Clear();
            chunks.Clear();
            Object.Destroy(root);
            if (minimapTexture != null) Object.Destroy(minimapTexture);
            minimapTexture = null;
            skins.Dispose();
            icons.Dispose();
            Object.Destroy(glass);
            Object.Destroy(light);
            Object.Destroy(feed);
        }

        /// The slot of item `index`, made on first use. A slot whose kind differs goes back to its chunk's pool, and
        /// a pooled object of the new kind (or a new one) takes its place.
        private Slot SlotFor(int index, HudItemKind kind)
        {
            Chunk chunk = ChunkOf(index);
            if (index < slots.Count)
            {
                Slot slot = slots[index];
                if (slot.kind == kind) return slot;
                Hide(slot);
                chunk.pool[(int)slot.kind].Push(slot);
                Slot replacement = TakeSlot(chunk, index, kind);
                slots[index] = replacement;
                return replacement;
            }
            Slot added = TakeSlot(chunk, index, kind);
            slots.Add(added);
            return added;
        }

        /// The nested canvas of item `index`, made on first use: a full-size child of the root canvas.
        private Chunk ChunkOf(int index)
        {
            int c = index / CHUNK;
            while (chunks.Count <= c)
            {
                GameObject obj = new GameObject("hud-chunk-" + chunks.Count, typeof(RectTransform), typeof(Canvas));
                RectTransform rect = obj.GetComponent<RectTransform>();
                rect.SetParent(canvasTransform, false);
                rect.anchorMin = Vector2.zero;
                rect.anchorMax = Vector2.one;
                rect.offsetMin = Vector2.zero;
                rect.offsetMax = Vector2.zero;
                obj.GetComponent<Canvas>().vertexColorAlwaysGammaSpace = true;
                chunks.Add(new Chunk { transform = rect });
            }
            return chunks[c];
        }

        private Slot TakeSlot(Chunk chunk, int index, HudItemKind kind)
        {
            chunk.orderDirty = true;
            Stack<Slot> pool = chunk.pool[(int)kind];
            if (pool.Count == 0) return MakeSlot(chunk, index, kind);
            Slot slot = pool.Pop();
            slot.fresh = true;
            slot.texture = null;
            slot.obj.name = SLOT_PREFIX + index;
            return slot;
        }

        /// GraphicTypeOf throws for an unknown kind, so the switch below covers every kind that reaches it.
        private Slot MakeSlot(Chunk chunk, int index, HudItemKind kind)
        {
            GameObject obj = new GameObject(SLOT_PREFIX + index, typeof(RectTransform), GraphicTypeOf(kind));
            RectTransform rect = obj.GetComponent<RectTransform>();
            rect.SetParent(chunk.transform, false);
            rect.anchorMin = TOP_LEFT;
            rect.anchorMax = TOP_LEFT;
            rect.pivot = TOP_LEFT;

            Slot slot = new Slot { obj = obj, rect = rect, kind = kind, active = true, fresh = true };
            switch (kind)
            {
                case HudItemKind.Rect:
                    // A plain rectangle of its colour: the Image keeps a null sprite.
                    slot.image = obj.GetComponent<Image>();
                    slot.graphic = slot.image;
                    break;
                case HudItemKind.Text:
                    Text text = obj.GetComponent<Text>();
                    text.font = font;
                    text.fontStyle = FontStyle.Normal; // the weight is the font file, never a made-up bold
                    text.supportRichText = false;
                    text.verticalOverflow = VerticalWrapMode.Overflow;
                    // A soft shadow one unit down keeps the bold values and titles readable where the glass is light.
                    // Plain labels are dim ink on dark glass and need none: the shadow doubles a text's vertices.
                    Shadow shadow = obj.AddComponent<Shadow>();
                    shadow.effectColor = new Color(0f, 0f, 0f, 0.55f);
                    shadow.effectDistance = new Vector2(0f, -1f);
                    slot.shadow = shadow;
                    slot.text = text;
                    slot.graphic = text;
                    break;
                case HudItemKind.Image:
                    RawImage raw = obj.GetComponent<RawImage>();
                    raw.uvRect = FLIPPED_UV;
                    slot.raw = raw;
                    slot.graphic = raw;
                    break;
            }
            slot.graphic.raycastTarget = false;
            return slot;
        }

        private static System.Type GraphicTypeOf(HudItemKind kind)
        {
            switch (kind)
            {
                case HudItemKind.Rect: return typeof(Image);
                case HudItemKind.Text: return typeof(Text);
                case HudItemKind.Image: return typeof(RawImage);
                default: throw new System.InvalidOperationException("HudView: unknown item kind " + kind);
            }
        }

        /// Writes only the values that changed since the slot last showed an item, so that an unchanged item
        /// does not rebuild the canvas.
        private void Write(Slot slot, HudItem item, MinimapRaster minimap)
        {
            if (slot.fresh || item.x != slot.x || item.y != slot.y)
            {
                slot.rect.anchoredPosition = new Vector2((float)item.x, (float)-item.y);
                slot.x = item.x;
                slot.y = item.y;
            }
            if (slot.fresh || item.width != slot.width || item.height != slot.height)
            {
                slot.rect.sizeDelta = new Vector2((float)item.width, (float)item.height);
                slot.width = item.width;
                slot.height = item.height;
            }
            if (slot.fresh || item.color != slot.color)
            {
                slot.graphic.color = ColorOf(item.color);
                slot.color = item.color;
            }

            if (item.kind == HudItemKind.Rect)
            {
                if (slot.fresh || item.skin != slot.skin)
                {
                    slot.image.sprite = skins.SpriteOf(item.skin);
                    slot.image.type = HudSkins.TypeOf(item.skin);
                    slot.image.material = item.skin == HudSkin.Glass ? glass : item.skin == HudSkin.Light ? light : null;
                    HudSkins.Configure(slot.image, item.skin);
                    slot.skin = item.skin;
                }
                if (item.skin == HudSkin.Sweep && (slot.fresh || item.fill != slot.fill))
                {
                    slot.image.fillAmount = (float)item.fill;
                    slot.fill = item.fill;
                }
            }
            else if (item.kind == HudItemKind.Text)
            {
                if (slot.fresh || item.text != slot.shownText)
                {
                    slot.text.text = item.text;
                    slot.shownText = item.text;
                }
                if (slot.fresh || item.fontSize != slot.fontSize || item.bold != slot.bold)
                {
                    slot.text.fontSize = item.fontSize;
                    slot.text.font = !item.bold ? font : item.fontSize >= LARGE_FONT ? fontBold : fontSemiBold;
                    slot.shadow.enabled = item.bold;
                    slot.fontSize = item.fontSize;
                    slot.bold = item.bold;
                }
                if (slot.fresh || item.align != slot.align)
                {
                    slot.text.alignment = AnchorOf(item.align);
                    slot.align = item.align;
                }
                if (slot.fresh || item.wrap != slot.wrap)
                {
                    slot.text.horizontalOverflow = item.wrap ? HorizontalWrapMode.Wrap : HorizontalWrapMode.Overflow;
                    slot.wrap = item.wrap;
                }
            }
            else if (item.kind == HudItemKind.Image)
            {
                Texture texture;
                Rect uv;
                Material material = null;
                if (item.image == MINIMAP_IMAGE)
                {
                    texture = MinimapTexture(minimap);
                    uv = FLIPPED_UV;
                }
                else if (item.image != null && item.image.StartsWith(Hud.ICON_PREFIX, System.StringComparison.Ordinal))
                {
                    texture = icons.Get(item.image.Substring(Hud.ICON_PREFIX.Length));
                    uv = PLAIN_UV;
                }
                else if (item.image != null && item.image.StartsWith(Hud.LIVE_PREFIX, System.StringComparison.Ordinal))
                {
                    // Drawn again every few frames in place, so the texture object stays the same.
                    texture = icons.Live(item.image.Substring(Hud.LIVE_PREFIX.Length));
                    uv = PLAIN_UV;
                    material = feed;
                }
                else
                {
                    throw new System.InvalidOperationException("HudView: unknown image \"" + item.image + "\"; the HUD frame knows \"" + MINIMAP_IMAGE + "\", \"" + Hud.ICON_PREFIX + "<typeId>\" and \"" + Hud.LIVE_PREFIX + "<typeId>\"");
                }
                if (!ReferenceEquals(slot.texture, texture))
                {
                    slot.raw.texture = texture;
                    slot.raw.uvRect = uv;
                    slot.raw.material = material;
                    slot.texture = texture;
                }
            }
            slot.fresh = false;
        }

        /// The minimap texture, made again when the raster size changes and uploaded when its version changes.
        private Texture2D MinimapTexture(MinimapRaster raster)
        {
            if (raster == null) throw new System.InvalidOperationException("HudView: the frame shows the minimap image but HudFrame.minimap is null");
            if (raster.size <= 0) throw new System.InvalidOperationException("HudView: the minimap raster has no picture yet (size " + raster.size + ")");
            // The terrain stays readable under the fog: unseen ground at about 40 % of its colour, explored at 70 %.
            raster.fogLimit = 110;

            if (minimapTexture == null || minimapSize != raster.size)
            {
                if (minimapTexture != null) Object.Destroy(minimapTexture);
                // RGBA32 with a mip chain (the raster has two texels per client unit), sRGB (linear = false).
                minimapTexture = new Texture2D(raster.size, raster.size, TextureFormat.RGBA32, true, false);
                minimapTexture.filterMode = FilterMode.Trilinear;
                minimapTexture.wrapMode = TextureWrapMode.Clamp;
                minimapSize = raster.size;
                minimapUploaded = false;
            }
            if (!minimapUploaded || minimapVersion != raster.version)
            {
                minimapTexture.SetPixelData(raster.pixels, 0, 0);
                minimapTexture.Apply(true, false);
                minimapVersion = raster.version;
                minimapUploaded = true;
            }
            return minimapTexture;
        }

        /// A material of a HUD shader of Assets/Rts/Shaders; throws when the shader is missing.
        private static Material MakeMaterial(string shaderName)
        {
            Shader shader = Shader.Find(shaderName);
            if (shader == null) throw new System.InvalidOperationException("HudView: the shader " + shaderName + " is missing; it is in unity/Assets/Rts/Shaders/");
            return new Material(shader) { name = shaderName };
        }

        /// A font of the HUD from Resources; throws when it is missing.
        private static Font LoadFont(string weight)
        {
            Font loaded = Resources.Load<Font>(FONT_PATH + weight);
            if (loaded == null)
            {
                throw new System.InvalidOperationException("HudView: the font Resources/" + FONT_PATH + weight + ".ttf is missing; it is in unity/Assets/Rts/Fonts/Resources/Rts/Fonts/");
            }
            return loaded;
        }

        /// 0xRRGGBBAA (sRGB) to a Unity colour.
        private static Color32 ColorOf(uint color)
        {
            return new Color32((byte)(color >> 24), (byte)(color >> 16), (byte)(color >> 8), (byte)color);
        }

        private static TextAnchor AnchorOf(HudAlign align)
        {
            switch (align)
            {
                case HudAlign.UpperLeft: return TextAnchor.UpperLeft;
                case HudAlign.UpperCenter: return TextAnchor.UpperCenter;
                case HudAlign.UpperRight: return TextAnchor.UpperRight;
                case HudAlign.MiddleLeft: return TextAnchor.MiddleLeft;
                case HudAlign.MiddleCenter: return TextAnchor.MiddleCenter;
                case HudAlign.MiddleRight: return TextAnchor.MiddleRight;
                case HudAlign.LowerLeft: return TextAnchor.LowerLeft;
                case HudAlign.LowerCenter: return TextAnchor.LowerCenter;
                case HudAlign.LowerRight: return TextAnchor.LowerRight;
                default: throw new System.InvalidOperationException("HudView: unknown text alignment " + align);
            }
        }

        private static void Show(Slot slot)
        {
            if (slot.active) return;
            slot.obj.SetActive(true);
            slot.active = true;
        }

        private static void Hide(Slot slot)
        {
            if (!slot.active) return;
            slot.obj.SetActive(false);
            slot.active = false;
        }

        /// A nested canvas of CHUNK items, with the hidden objects of each kind that its items gave back.
        private sealed class Chunk
        {
            public RectTransform transform;
            public bool orderDirty;
            public readonly Stack<Slot>[] pool = { new Stack<Slot>(), new Stack<Slot>(), new Stack<Slot>() };
        }

        /// One UI object of the canvas and the values it last showed.
        private sealed class Slot
        {
            public GameObject obj;
            public RectTransform rect;
            public HudItemKind kind;
            public Graphic graphic;
            public Text text;
            public Shadow shadow;
            public RawImage raw;
            public Image image;
            public HudSkin skin;
            public double fill;
            public bool active;
            public bool fresh;
            public double x;
            public double y;
            public double width;
            public double height;
            public uint color;
            public string shownText;
            public int fontSize;
            public bool bold;
            public HudAlign align;
            public bool wrap;
            public Texture texture;
        }
    }
}
