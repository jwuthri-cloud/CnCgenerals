// The match setup screen: the one match setting a person picks before the match, "Resources per deposit"
// (src/match/setup.ts, Rts.Matches.SetupModule). It sits next to a disabled MatchBoot in the match scene; Start
// match hands MatchBoot the config (the Inspector values plus the chosen percent), enables it and removes the
// screen. Glass-HUD look (Rts.Run.HudStyle): a dark panel, Barlow Condensed, one amber accent.
// Mouse and keys: < and > (or the arrow keys) step 10%, a preset picks its value, Start match (or Enter) starts.
using System;
using System.Globalization;
using Rts.Matches;
using Rts.Run;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UI;

namespace Rts.Game
{
    public sealed class MatchSetupScreen : MonoBehaviour
    {
        /// The presets a person sees, in percent. 100 is the map's own amounts.
        public static readonly int[] PRESETS = { 25, 50, 100, 200 };
        public static readonly string[] PRESET_NAMES = { "SCARCE", "LOW", "NORMAL", "HIGH" };
        public const int STEP = 10;
        /// The amounts of maps/spike-crossing at 100%: near a base and in the middle.
        private const int NEAR_AMOUNT = 12000, MIDDLE_AMOUNT = 20000;
        private const float CLIENT_HEIGHT = 1080f, PANEL_WIDTH = 720f, PANEL_HEIGHT = 460f;
        private const string FONT_PATH = "Rts/Fonts/BarlowCondensed-";

        /// null: the screen. A test sets a render target right after AddComponent; MatchBoot gets it too.
        [NonSerialized] public RenderTexture target;
        public int percent { get; private set; }
        public Camera screenCamera { get; private set; }

        private MatchBoot boot;
        private GameObject canvasObject;
        private Texture2D backdropTexture;
        private Text valueText, amountsText, hintText;
        private readonly Image[] presetFaces = new Image[4];
        /// Hit boxes in canvas units around the centre (y up): centre x, centre y, half width, half height.
        private float[] lessBox, moreBox, startBox;
        private readonly float[][] presetBoxes = new float[4][];
        private Font medium, semiBold, bold;

        private void Start()
        {
            boot = GetComponent<MatchBoot>();
            if (boot == null) throw new InvalidOperationException("MatchSetupScreen: no MatchBoot on " + name);
            boot.enabled = false;
            percent = boot.resourcePercent;
            medium = LoadFont("Medium");
            semiBold = LoadFont("SemiBold");
            bold = LoadFont("Bold");

            GameObject cameraObject = new GameObject("Setup Camera");
            cameraObject.transform.SetParent(transform, false);
            screenCamera = cameraObject.AddComponent<Camera>();
            screenCamera.clearFlags = CameraClearFlags.SolidColor;
            screenCamera.backgroundColor = Rgba(0x000000FF);
            screenCamera.targetTexture = target;

            canvasObject = new GameObject("Setup", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler));
            canvasObject.transform.SetParent(transform, false);
            Canvas canvas = canvasObject.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceCamera;
            canvas.worldCamera = screenCamera;
            canvas.planeDistance = 1f;
            canvas.vertexColorAlwaysGammaSpace = true;
            canvas.updateRectTransformForStandalone = StandaloneRenderResize.Enabled;
            CanvasScaler scaler = canvasObject.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920f, CLIENT_HEIGHT);
            scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.MatchWidthOrHeight;
            scaler.matchWidthOrHeight = 1f;

            RawImage backdrop = Add<RawImage>("backdrop", 0, 0, 0, 0);
            RectTransform full = backdrop.GetComponent<RectTransform>();
            full.anchorMin = new Vector2(0f, 0f);
            full.anchorMax = new Vector2(1f, 1f);
            backdropTexture = Backdrop();
            backdrop.texture = backdropTexture;

            Quad("panel", 0, 0, PANEL_WIDTH, PANEL_HEIGHT, HudStyle.FACE_OFF);
            Quad("accent", 0, PANEL_HEIGHT / 2 - 2, PANEL_WIDTH, 4, HudStyle.ACCENT);
            Label("title", 0, 175, 600, 60, "SKIRMISH", bold, 54, HudStyle.INK);
            Label("label", 0, 120, 600, 30, "RESOURCES PER DEPOSIT", semiBold, 24, HudStyle.INK_DIM);
            lessBox = Key("less", -190, 45, 70, 70, "<", out _);
            moreBox = Key("more", 190, 45, 70, 70, ">", out _);
            valueText = Label("value", 0, 45, 260, 90, "", bold, 84, HudStyle.ACCENT_TEXT);
            amountsText = Label("amounts", 0, -18, 600, 30, "", medium, 22, HudStyle.INK_DIM);
            for (int i = 0; i < PRESETS.Length; i++)
            {
                float x = -240 + 160 * i;
                presetBoxes[i] = Key("preset-" + PRESETS[i], x, -80, 148, 46, PRESET_NAMES[i] + "  " + PRESETS[i] + "%", out presetFaces[i]);
            }
            startBox = new[] { 0f, -157f, 130f, 28f };
            Quad("start", 0, -157, 260, 56, HudStyle.ACCENT);
            Label("start-text", 0, -157, 260, 56, "START MATCH", bold, 30, 0x0A0C0EFF);
            hintText = Label("hint", 0, -205, 680, 26, "", medium, 18, HudStyle.INK_FAINT);
            Show();
        }

        private void Update()
        {
            if (canvasObject == null) return;
            Keyboard keys = Keyboard.current;
            if (keys != null)
            {
                if (keys[UnityEngine.InputSystem.Key.LeftArrow].wasPressedThisFrame) SetPercent(percent - STEP);
                if (keys[UnityEngine.InputSystem.Key.RightArrow].wasPressedThisFrame) SetPercent(percent + STEP);
                if (keys[UnityEngine.InputSystem.Key.Enter].wasPressedThisFrame) StartMatch();
            }
            Mouse mouse = Mouse.current;
            if (mouse == null || !mouse.leftButton.wasPressedThisFrame || canvasObject == null) return;
            // Pixels (origin bottom left) to canvas units around the centre (y up), as the anchors below use.
            Vector2 at = mouse.position.ReadValue();
            float scale = CLIENT_HEIGHT / screenCamera.pixelHeight;
            float px = (at.x - screenCamera.pixelWidth / 2f) * scale, py = (at.y - screenCamera.pixelHeight / 2f) * scale;
            if (Inside(lessBox, px, py)) SetPercent(percent - STEP);
            else if (Inside(moreBox, px, py)) SetPercent(percent + STEP);
            else if (Inside(startBox, px, py)) StartMatch();
            else for (int i = 0; i < PRESETS.Length; i++) if (Inside(presetBoxes[i], px, py)) SetPercent(PRESETS[i]);
        }

        private static bool Inside(float[] box, float x, float y)
        {
            return Math.Abs(x - box[0]) <= box[2] && Math.Abs(y - box[1]) <= box[3];
        }

        /// Clamps to [RESOURCE_PERCENT_MIN, RESOURCE_PERCENT_MAX] and shows the value.
        public void SetPercent(int value)
        {
            percent = Math.Min(SetupModule.RESOURCE_PERCENT_MAX, Math.Max(SetupModule.RESOURCE_PERCENT_MIN, value));
            if (canvasObject != null) Show();
        }

        /// Gives MatchBoot the config of its Inspector values with the chosen percent, enables it and removes the screen.
        /// A value that MatchConfig refuses stays on the screen as the hint.
        public void StartMatch()
        {
            MatchConfig config;
            try
            {
                config = MatchConfig.Create(boot.seed, boot.map, boot.watch, boot.speed, null, percent);
            }
            catch (Exception error)
            {
                hintText.text = error.Message;
                return;
            }
            boot.options = new MatchBootOptions { config = config, target = target };
            boot.enabled = true;
            Destroy(canvasObject);
            Destroy(screenCamera.gameObject);
            Destroy(backdropTexture);
            canvasObject = null;
            Destroy(this);
        }

        private void Show()
        {
            valueText.text = percent + "%";
            Rts.Sim.ResourceNode[] scaled = SetupModule.ScaleResources(new[]
            {
                new Rts.Sim.ResourceNode { amount = NEAR_AMOUNT }, new Rts.Sim.ResourceNode { amount = MIDDLE_AMOUNT },
            }, percent);
            amountsText.text = "NEAR A BASE  " + scaled[0].amount.ToString("N0", CultureInfo.InvariantCulture) + "      MIDDLE  " + scaled[1].amount.ToString("N0", CultureInfo.InvariantCulture)
                + (percent == SetupModule.RESOURCE_PERCENT_DEFAULT ? "      (THE MAP'S AMOUNTS)" : "");
            for (int i = 0; i < PRESETS.Length; i++) presetFaces[i].color = Rgba(PRESETS[i] == percent ? HudStyle.FACE_HOVER : HudStyle.FACE);
            hintText.text = "< >  OR  ARROW KEYS  " + STEP + "%    ENTER  START";
        }

        /// A dark backdrop: a vertical fade with a warm glow under the panel, smooth enough to read as cinematic.
        private static Texture2D Backdrop()
        {
            const int size = 256;
            byte[] bytes = new byte[size * size * 4];
            for (int y = 0; y < size; y++)
            {
                for (int x = 0; x < size; x++)
                {
                    float dx = (x - size / 2f) / size, dy = (y - size * 0.45f) / size;
                    float glow = Math.Max(0f, 1f - (float)Math.Sqrt(dx * dx * 1.6f + dy * dy * 3f) * 1.7f);
                    float fade = 0.35f + 0.65f * y / size;
                    int i = (y * size + x) * 4;
                    bytes[i] = (byte)(10 + 18 * fade + 70 * glow * glow);
                    bytes[i + 1] = (byte)(12 + 16 * fade + 42 * glow * glow);
                    bytes[i + 2] = (byte)(16 + 20 * fade + 16 * glow * glow);
                    bytes[i + 3] = 255;
                }
            }
            Texture2D texture = new Texture2D(size, size, TextureFormat.RGBA32, false, false);
            texture.SetPixelData(bytes, 0);
            texture.filterMode = FilterMode.Bilinear;
            texture.wrapMode = TextureWrapMode.Clamp;
            texture.Apply(false, false);
            return texture;
        }

        private T Add<T>(string objectName, float x, float y, float width, float height) where T : Graphic
        {
            GameObject item = new GameObject(objectName, typeof(RectTransform), typeof(T));
            RectTransform rect = item.GetComponent<RectTransform>();
            rect.SetParent(canvasObject.transform, false);
            Vector2 centre = new Vector2(0.5f, 0.5f);
            rect.anchorMin = centre;
            rect.anchorMax = centre;
            rect.pivot = centre;
            rect.anchoredPosition = new Vector2(x, y);
            rect.sizeDelta = new Vector2(width, height);
            T graphic = item.GetComponent<T>();
            graphic.raycastTarget = false;
            return graphic;
        }

        private Image Quad(string objectName, float x, float y, float width, float height, uint rgba)
        {
            Image quad = Add<Image>(objectName, x, y, width, height);
            quad.color = Rgba(rgba);
            return quad;
        }

        private Text Label(string objectName, float x, float y, float width, float height, string text, Font font, int size, uint rgba)
        {
            Text label = Add<Text>(objectName, x, y, width, height);
            label.font = font;
            label.fontSize = size;
            label.text = text;
            label.alignment = TextAnchor.MiddleCenter;
            label.horizontalOverflow = HorizontalWrapMode.Overflow;
            label.verticalOverflow = VerticalWrapMode.Overflow;
            label.color = Rgba(rgba);
            return label;
        }

        /// A key face with its text; returns its hit box.
        private float[] Key(string objectName, float x, float y, float width, float height, string text, out Image face)
        {
            face = Quad(objectName, x, y, width, height, HudStyle.FACE);
            Label(objectName + "-text", x, y, width, height, text, semiBold, height >= 60 ? 44 : 22, HudStyle.INK);
            return new[] { x, y, width / 2, height / 2 };
        }

        private static Color Rgba(uint rgba)
        {
            return new Color((rgba >> 24) / 255f, ((rgba >> 16) & 0xFF) / 255f, ((rgba >> 8) & 0xFF) / 255f, (rgba & 0xFF) / 255f);
        }

        private static Font LoadFont(string weight)
        {
            Font loaded = Resources.Load<Font>(FONT_PATH + weight);
            if (loaded == null) throw new InvalidOperationException("MatchSetupScreen: the font Resources/" + FONT_PATH + weight + " is missing");
            return loaded;
        }
    }
}
