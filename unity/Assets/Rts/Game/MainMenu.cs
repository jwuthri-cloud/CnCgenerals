// The main menu, the first scene of the game: Skirmish, Settings, Quit, over a live background, a match of two
// computer players on the Paris map, watched without its HUD and without input. The menu draws on the background's
// camera, as the HUD does. Esc goes back from a sub-page.
using Rts.Run;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Rts.Game
{
    public sealed class MainMenu : MonoBehaviour
    {
        /// The map of the live background.
        public string backgroundMap = "paris";

        private MatchBoot background;
        private ShellUi ui;
        private bool home;

        /// The UI, for tests (Press); null until the background's camera exists.
        public ShellUi shell => ui;
        public Camera menuCamera => background != null ? background.matchCamera : null;

        private void Start()
        {
            GameSettings.Apply();
            GameObject backgroundObject = new GameObject("Background");
            backgroundObject.transform.SetParent(transform, false);
            background = backgroundObject.AddComponent<MatchBoot>();
            background.hud = false;
            background.sound = false;
            background.inputBlocked = true;
            background.options = new MatchBootOptions
            {
                config = MatchConfig.Create(MatchConfig.DEFAULT_SEED, backgroundMap, true, MatchConfig.DEFAULT_SPEED, null),
                target = GameFlow.target,
            };
        }

        private void Update()
        {
            if (ui == null)
            {
                if (background.matchCamera == null) return;
                ui = new ShellUi(transform, background.matchCamera);
                Home();
            }
            ui.Update();
            Keyboard keys = Keyboard.current;
            if (keys == null) return;
            if (!home && keys.escapeKey.wasPressedThisFrame) Home();
            else if (home && keys.enterKey.wasPressedThisFrame) GameFlow.ToMatch(null);
        }

        private void OnDestroy()
        {
            if (ui != null) ui.Dispose();
        }

        public void Home()
        {
            home = true;
            ui.Clear();
            float left = -ui.halfWidth;
            // A dark band on the left that fades into the battlefield.
            for (int i = 0; i < 12; i++) ui.Quad(left + 40 * i + 20, 0, 40, ShellUi.CLIENT_HEIGHT, (uint)(0x07090C00 | (uint)(225 - 18 * i)));
            float x = left + 140;
            ui.Label(x + 300, 210, 600, 130, Application.productName.ToUpperInvariant(), 2, 132, HudStyle.INK, TextAnchor.MiddleLeft);
            ui.Quad(x + 45, 140, 90, 4, HudStyle.ACCENT);
            ui.Label(x + 300, 105, 600, 34, "ONE COMMANDER AGAINST THE MACHINE", 1, 26, HudStyle.INK_DIM, TextAnchor.MiddleLeft);
            ui.Button("skirmish", x + 180, 10, 360, 64, "SKIRMISH", () => GameFlow.ToMatch(null), true, 32);
            ui.Button("settings", x + 180, -70, 360, 64, "SETTINGS", Settings, false, 30);
            ui.Button("quit", x + 180, -150, 360, 64, "QUIT", Application.Quit, false, 30);
            ui.Label(x + 300, -480, 600, 26, "ENTER  SKIRMISH", 0, 18, HudStyle.INK_FAINT, TextAnchor.MiddleLeft);
        }

        public void Settings()
        {
            home = false;
            ui.Clear();
            ui.Quad(0, 0, 2 * ui.halfWidth, ShellUi.CLIENT_HEIGHT, ShellUi.VEIL);
            ui.SettingsPage(Home, Controls);
        }

        private void Controls()
        {
            home = false;
            ui.Clear();
            ui.Quad(0, 0, 2 * ui.halfWidth, ShellUi.CLIENT_HEIGHT, ShellUi.VEIL);
            ui.ControlsPage(Settings);
        }
    }
}
