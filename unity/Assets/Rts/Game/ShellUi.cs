// The UI kit of the game shell (main menu, pause menu, end screen, settings): a canvas on a camera, glass quads, Barlow
// Condensed labels and buttons with hit boxes, in the glass-HUD look of Rts.Run.HudStyle (dark faces, one amber
// accent). Coordinates are canvas units around the screen centre, y up, on a 1080-high canvas, as in MatchSetupScreen.
// The mouse is read from the Input System; Press runs a button by its id (keys and tests).
using System;
using System.Collections.Generic;
using Rts.Run;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UI;

namespace Rts.Game
{
    public sealed class ShellUi
    {
        public const float CLIENT_HEIGHT = 1080f;
        public const uint DARK_TEXT = 0x0A0C0EFF, VEIL = 0x05060AC0;

        private sealed class Hit
        {
            public string id;
            public float x, y, halfWidth, halfHeight;
            public Image face;
            public uint color, hover;
            public Action action;
        }

        public readonly GameObject root;
        private readonly Camera camera;
        private readonly List<Hit> buttons = new List<Hit>();
        private readonly Font medium, semiBold, bold;

        /// A canvas on `camera`, drawn over the match HUD: 1.5 is in front of the HUD's plane (2) and past the match
        /// camera's near plane (MatchCamera.CAMERA_NEAR, 1), where the canvas would be clipped.
        public ShellUi(Transform parent, Camera camera)
        {
            this.camera = camera;
            medium = LoadFont("Medium");
            semiBold = LoadFont("SemiBold");
            bold = LoadFont("Bold");
            root = new GameObject("Shell", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler));
            root.transform.SetParent(parent, false);
            Canvas canvas = root.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceCamera;
            canvas.worldCamera = camera;
            canvas.planeDistance = 1.5f;
            canvas.sortingOrder = 10;
            canvas.vertexColorAlwaysGammaSpace = true;
            canvas.updateRectTransformForStandalone = StandaloneRenderResize.Enabled;
            CanvasScaler scaler = root.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920f, CLIENT_HEIGHT);
            scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.MatchWidthOrHeight;
            scaler.matchWidthOrHeight = 1f;
        }

        /// Removes everything drawn and every button.
        public void Clear()
        {
            for (int i = root.transform.childCount - 1; i >= 0; i--) UnityEngine.Object.Destroy(root.transform.GetChild(i).gameObject);
            buttons.Clear();
        }

        public bool visible
        {
            get { return root.activeSelf; }
            set { root.SetActive(value); }
        }

        /// The canvas half width in canvas units (the height is always CLIENT_HEIGHT).
        public float halfWidth => CLIENT_HEIGHT * camera.pixelWidth / Math.Max(1, camera.pixelHeight) / 2f;

        public Image Quad(float x, float y, float width, float height, uint rgba)
        {
            Image quad = Add<Image>(x, y, width, height);
            quad.color = Rgba(rgba);
            return quad;
        }

        /// weight: 0 medium, 1 semi-bold, 2 bold.
        public Text Label(float x, float y, float width, float height, string text, int weight, int size, uint rgba, TextAnchor align = TextAnchor.MiddleCenter)
        {
            Text label = Add<Text>(x, y, width, height);
            label.font = weight == 2 ? bold : weight == 1 ? semiBold : medium;
            label.fontSize = size;
            label.text = text;
            label.alignment = align;
            label.horizontalOverflow = HorizontalWrapMode.Overflow;
            label.verticalOverflow = VerticalWrapMode.Overflow;
            label.color = Rgba(rgba);
            return label;
        }

        /// A glass panel: a dark face, a hairline frame and an amber bar on top.
        public void Panel(float x, float y, float width, float height)
        {
            Quad(x, y, width + 2, height + 2, HudStyle.HAIR);
            Quad(x, y, width, height, 0x0C0E11E8);
            Quad(x, y + height / 2 - 2, width, 4, HudStyle.ACCENT);
        }

        /// A button. primary: the amber face with dark text, else a glass face.
        public void Button(string id, float x, float y, float width, float height, string text, Action action, bool primary = false, int size = 26)
        {
            Hit button = new Hit
            {
                id = id, x = x, y = y, halfWidth = width / 2, halfHeight = height / 2, action = action,
                color = primary ? HudStyle.ACCENT : HudStyle.FACE, hover = primary ? HudStyle.ACCENT_TEXT : HudStyle.FACE_HOVER,
            };
            if (!primary) Quad(x, y, width + 2, height + 2, HudStyle.HAIR);
            button.face = Quad(x, y, width, height, button.color);
            Label(x, y, width, height, text, primary ? 2 : 1, size, primary ? DARK_TEXT : HudStyle.INK);
            buttons.Add(button);
        }

        /// A settings row: the name on the left, "<  value  >" on the right; the arrows step by -1 and +1.
        public void Stepper(string id, float y, string name, string value, Action<int> step)
        {
            Label(-260, y, 300, 44, name, 1, 24, HudStyle.INK_DIM, TextAnchor.MiddleLeft);
            Button(id + "-less", 60, y, 44, 44, "<", () => step(-1));
            Label(190, y, 200, 44, value, 2, 28, HudStyle.ACCENT_TEXT);
            Button(id + "-more", 320, y, 44, 44, ">", () => step(1));
        }

        /// Runs the button `id`; false when there is none.
        public bool Press(string id)
        {
            for (int i = 0; i < buttons.Count; i++)
            {
                if (buttons[i].id != id) continue;
                buttons[i].action();
                return true;
            }
            return false;
        }

        public bool Has(string id)
        {
            for (int i = 0; i < buttons.Count; i++) if (buttons[i].id == id) return true;
            return false;
        }

        /// Hover and click of the mouse. Call it once a frame while the UI is shown.
        public void Update()
        {
            Mouse mouse = Mouse.current;
            if (mouse == null || !visible || camera == null) return;
            Vector2 at = mouse.position.ReadValue();
            float scale = CLIENT_HEIGHT / Math.Max(1, camera.pixelHeight);
            float px = (at.x - camera.pixelWidth / 2f) * scale, py = (at.y - camera.pixelHeight / 2f) * scale;
            Hit hit = null;
            for (int i = 0; i < buttons.Count; i++)
            {
                Hit b = buttons[i];
                bool inside = Math.Abs(px - b.x) <= b.halfWidth && Math.Abs(py - b.y) <= b.halfHeight;
                if (b.face != null) b.face.color = Rgba(inside ? b.hover : b.color);
                if (inside) hit = b;
            }
            // The action may clear the buttons, so it runs after the loop.
            if (hit != null && mouse.leftButton.wasPressedThisFrame)
            {
                SoundPlayer.Shared.Play(Rts.Run.SoundCue.Click);
                hit.action();
            }
        }

        public void Dispose()
        {
            if (root != null) UnityEngine.Object.Destroy(root);
        }

        // ---- the pages shared by the main menu and the pause menu

        /// The settings page; `back` leaves it, `controls` opens the controls page.
        public void SettingsPage(Action back, Action controls)
        {
            Action again = () => { Clear(); SettingsPage(back, controls); };
            Panel(0, 0, 820, 620);
            Label(0, 250, 700, 60, "SETTINGS", 2, 50, HudStyle.INK);
            string[] qualities = QualitySettings.names;
            Stepper("quality", 175, "QUALITY", qualities.Length == 0 ? "-" : qualities[Math.Min(GameSettings.quality, qualities.Length - 1)].ToUpperInvariant(),
                by => { GameSettings.StepQuality(by); again(); });
            Stepper("resolution", 115, "RESOLUTION", GameSettings.width + " x " + GameSettings.height, by => { GameSettings.StepResolution(by); again(); });
            Stepper("display", 55, "DISPLAY", GameSettings.fullScreen ? "FULL SCREEN" : "WINDOWED", by => { GameSettings.ToggleFullScreen(); again(); });
            Stepper("scroll", -5, "CAMERA SCROLL SPEED", GameSettings.scrollPercent + "%", by => { GameSettings.StepScroll(by); again(); });
            Stepper("edge", -65, "SCREEN EDGE SCROLL", GameSettings.edgeScroll ? "ON" : "OFF", by => { GameSettings.ToggleEdgeScroll(); again(); });
            Stepper("volume", -125, "MASTER VOLUME", GameSettings.volumePercent + "%", by => { GameSettings.StepVolume(by); again(); });
            Button("sound", -260, -230, 240, 56, "SOUND", () => { Clear(); SoundPage(again); });
            Button("controls", 0, -230, 240, 56, "CONTROLS", controls);
            Button("back", 260, -230, 240, 56, "BACK", back, true, 28);
        }

        /// The sound page: a volume per bus of SoundPlayer.
        public void SoundPage(Action back)
        {
            Action again = () => { Clear(); SoundPage(back); };
            Panel(0, 0, 820, 620);
            Label(0, 250, 700, 60, "SOUND", 2, 50, HudStyle.INK);
            string[] names = { "MASTER", "MUSIC", "EFFECTS", "VOICES", "INTERFACE", "AMBIENCE" };
            for (int i = 0; i < names.Length; i++)
            {
                SoundBus bus = (SoundBus)i;
                Stepper("sound-" + bus.ToString().ToLowerInvariant(), 160 - 65 * i, names[i], GameSettings.SoundPercent(bus) + "%", by => { GameSettings.StepSound(bus, by); again(); });
            }
            Button("back", 0, -230, 240, 56, "BACK", back, true, 28);
        }

        /// The controls page: the keys of the match input (Rts.Run.InputRulesModule and MatchInput) and the shell.
        public void ControlsPage(Action back)
        {
            Panel(0, 0, 1240, 800);
            Label(0, 350, 1000, 60, "CONTROLS", 2, 50, HudStyle.INK);
            string[,] left =
            {
                { "LEFT CLICK", "Select; place a building" },
                { "LEFT DRAG", "Select units in a box" },
                { "DOUBLE OR CTRL CLICK", "Select all of that type on screen" },
                { "SHIFT + CLICK", "Add to the selection; place again" },
                { "RIGHT CLICK", "Move, attack or harvest" },
                { "A", "Attack move" },
                { "S", "Stop" },
                { "Z X C V B N M Q W E R T Y", "Build and train buttons" },
                { "CTRL/CMD + 1-9", "Store a group" },
                { "1-9", "Select a group" },
                { "F2, CTRL/CMD + A", "Select the whole army" },
                { "F5 F6 F7 F8", "Buy or use a rank power" },
                { "CLICK A UNIT PICTURE", "Select only it; Shift: drop it" },
            };
            string[,] right =
            {
                { "ARROW KEYS", "Scroll the camera" },
                { "SCREEN EDGE", "Scroll (on in Settings)" },
                { "MOUSE WHEEL", "Zoom" },
                { "MIDDLE DRAG", "Turn the camera" },
                { ", .  PAGE DOWN/UP", "Turn the camera" },
                { "ALT + ← / →", "Turn the camera" },
                { "HOME, DOUBLE MIDDLE", "Reset the turn" },
                { "H, SPACE", "Centre on your base" },
                { "F3", "Centre on the selection" },
                { "BACKSPACE", "Go to the last alert" },
                { "P", "Pause the match" },
                { "F", "Full screen" },
                { "ESC", "Cancel, deselect, then pause" },
            };
            Column(-590, left);
            Column(20, right);
            Button("back", 0, -350, 240, 56, "BACK", back, true, 28);
        }

        private void Column(float x, string[,] rows)
        {
            for (int i = 0; i < rows.GetLength(0); i++)
            {
                float y = 280 - 46 * i;
                Label(x + 135, y, 270, 44, rows[i, 0], 1, 22, HudStyle.ACCENT_TEXT, TextAnchor.MiddleLeft);
                Label(x + 420, y, 300, 44, rows[i, 1], 0, 22, HudStyle.INK, TextAnchor.MiddleLeft);
            }
        }

        // ---- helpers

        private T Add<T>(float x, float y, float width, float height) where T : Graphic
        {
            GameObject item = new GameObject(typeof(T).Name, typeof(RectTransform), typeof(T));
            RectTransform rect = item.GetComponent<RectTransform>();
            rect.SetParent(root.transform, false);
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

        public static Color Rgba(uint rgba)
        {
            return new Color((rgba >> 24) / 255f, ((rgba >> 16) & 0xFF) / 255f, ((rgba >> 8) & 0xFF) / 255f, (rgba & 0xFF) / 255f);
        }

        private static Font LoadFont(string weight)
        {
            Font loaded = Resources.Load<Font>("Rts/Fonts/BarlowCondensed-" + weight);
            if (loaded == null) throw new InvalidOperationException("ShellUi: the font Resources/Rts/Fonts/BarlowCondensed-" + weight + " is missing");
            return loaded;
        }
    }
}
