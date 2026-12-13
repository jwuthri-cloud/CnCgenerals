// The game shell around a match: the flow between the scenes (GameFlow), and in the match scene the pause menu on
// Esc, the settings, and the end screen with the match stats (GameShell). The shell only reads the match and pauses
// the runner: the ticks stop while paused, and the result of the match does not change.
// Flow: main menu (Menu.unity) > setup screen > match > end screen > main menu, or Play again with the same settings.
using System;
using System.Collections.Generic;
using System.Globalization;
using Rts.Matches;
using Rts.Play;
using Rts.Run;
using Rts.Sim;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;

namespace Rts.Game
{
    /// The moves between the scenes, and the objects of each scene (the editor's scene builder makes them too).
    public static class GameFlow
    {
        /// null: draw to the screen. A test sets a render target; every screen of the shell draws into it.
        public static RenderTexture target;
        /// The match to start in the next match scene without the setup screen (Restart, Play again); null: the setup screen.
        public static MatchConfig next;
        /// Loads a scene by its path. A test replaces it.
        public static Action<string> load = path => SceneManager.LoadScene(path);

        public static void ToMenu()
        {
            next = null;
            load(MatchResources.MENU_SCENE);
        }

        /// The match scene: the setup screen when config is null, else that match at once.
        public static void ToMatch(MatchConfig config)
        {
            next = config;
            load(MatchResources.MATCH_SCENE);
        }

        public static GameObject MakeMenu()
        {
            GameObject menu = new GameObject("Menu");
            menu.AddComponent<MainMenu>();
            return menu;
        }

        /// MatchBoot (off), the setup screen that turns it on, and the shell.
        public static GameObject MakeMatch()
        {
            GameObject match = new GameObject("Match");
            match.AddComponent<MatchBoot>().enabled = false;
            match.AddComponent<MatchSetupScreen>();
            match.AddComponent<GameShell>();
            return match;
        }
    }

    /// Counts per player what the snapshots show: units and structures that appear (built) and vanish (lost) after
    /// tick 0, and the credits that harvesters unload (cargo that drops while the harvester lives). The simulation
    /// keeps no such counters, so an entity that is made and gone between two snapshots (one frame) is not counted.
    public sealed class MatchStats
    {
        public readonly int[] unitsBuilt, unitsLost, structuresBuilt, structuresLost, gathered;
        private readonly UnitTypeDef[] types;
        private Dictionary<long, int> alive = new Dictionary<long, int>(), seen = new Dictionary<long, int>();
        private readonly Dictionary<long, int> cargo = new Dictionary<long, int>();
        private int lastTick = -1;

        public MatchStats(UnitTypeDef[] types, int players)
        {
            this.types = types;
            unitsBuilt = new int[players];
            unitsLost = new int[players];
            structuresBuilt = new int[players];
            structuresLost = new int[players];
            gathered = new int[players];
        }

        public void Observe(Snapshot snapshot)
        {
            if (snapshot == null || snapshot.tick == lastTick) return;
            bool first = lastTick < 0;
            lastTick = snapshot.tick;
            seen.Clear();
            for (int row = 0; row < snapshot.count; row++)
            {
                long key = ((long)snapshot.id[row] << 32) | snapshot.serial[row];
                int owner = snapshot.owner[row];
                bool structure = types[snapshot.typeIndex[row]].structure != null;
                int code = owner * 2 + (structure ? 1 : 0);
                seen[key] = code;
                if (owner >= unitsBuilt.Length) continue;
                if (!alive.ContainsKey(key) && !first)
                {
                    if (structure) structuresBuilt[owner]++;
                    else unitsBuilt[owner]++;
                }
                int load = snapshot.cargo[row], before;
                if (cargo.TryGetValue(key, out before) && load < before) gathered[owner] += before - load;
                cargo[key] = load;
            }
            foreach (KeyValuePair<long, int> entry in alive)
            {
                if (seen.ContainsKey(entry.Key)) continue;
                int owner = entry.Value / 2;
                cargo.Remove(entry.Key);
                if (owner >= unitsLost.Length) continue;
                if (entry.Value % 2 == 1) structuresLost[owner]++;
                else unitsLost[owner]++;
            }
            Dictionary<long, int> swap = alive;
            alive = seen;
            seen = swap;
        }
    }

    /// The shell of the match scene. It runs before MatchBoot, so that Esc opens the pause menu before the match sees
    /// the key, and a menu blocks the match input in the same frame.
    [DefaultExecutionOrder(-100)]
    public sealed class GameShell : MonoBehaviour
    {
        private MatchBoot boot;
        private MatchSetupScreen setup;
        private ShellUi ui;
        private MatchApp statsApp;

        public MatchStats stats { get; private set; }
        public bool paused { get; private set; }
        public bool endShown { get; private set; }
        /// The UI, for tests (Press); null until a menu was shown.
        public ShellUi shell => ui;

        private void Awake()
        {
            boot = GetComponent<MatchBoot>();
            setup = GetComponent<MatchSetupScreen>();
            if (setup != null) setup.target = GameFlow.target;
            if (GameFlow.next == null) return;
            if (setup != null)
            {
                setup.enabled = false;
                Destroy(setup);
                setup = null;
            }
            boot.options = new MatchBootOptions { config = GameFlow.next, target = GameFlow.target };
            boot.enabled = true;
            GameFlow.next = null;
        }

        private void Update()
        {
            Keyboard keys = Keyboard.current;
            bool escape = keys != null && keys.escapeKey.wasPressedThisFrame;
            // The setup screen is still up: Esc goes back to the main menu.
            if (setup != null)
            {
                if (escape) GameFlow.ToMenu();
                return;
            }
            MatchApp app = boot.app;
            if (app == null) return;
            if (app != statsApp)
            {
                statsApp = app;
                stats = new MatchStats(app.unitTypes, app.view.latest == null ? 2 : app.view.latest.credits.Length);
            }
            app.camera.panSpeedScale = GameSettings.scrollPercent / 100.0;
            stats.Observe(app.view.latest);
            FrameOutput last = boot.lastOutput;
            if (!endShown && last != null && last.result != null) ShowEnd(last.result);
            if (ui != null) ui.Update();
            if (!escape || endShown) return;
            if (paused) Resume();
            // Esc cancels a mode, then clears the selection (the match input does both); only then the menu.
            else if (app.controller == null || PlayFeel.EscOpensPause(app.controller.mode.kind, app.controller.selectionKind)) OpenPause();
        }

        private void OnDestroy()
        {
            if (ui != null) ui.Dispose();
        }

        /// Pauses the runner, blocks the match input and shows the pause menu.
        public void OpenPause()
        {
            if (boot.app == null || paused || endShown) return;
            paused = true;
            boot.app.SetPaused(true);
            boot.inputBlocked = true;
            MatchCursors.Hide(); // the menu takes the system cursor
            PauseMenu();
        }

        public void Resume()
        {
            if (!paused) return;
            paused = false;
            Ui().Clear();
            boot.inputBlocked = false;
            if (boot.app != null) boot.app.SetPaused(false);
        }

        private void PauseMenu()
        {
            ShellUi u = Ui();
            u.Clear();
            u.Quad(0, 0, 2 * u.halfWidth, ShellUi.CLIENT_HEIGHT, ShellUi.VEIL);
            u.Panel(0, 0, 460, 470);
            u.Label(0, 170, 400, 60, "PAUSED", 2, 52, HudStyle.INK);
            u.Button("resume", 0, 80, 340, 58, "RESUME", Resume, true, 30);
            u.Button("settings", 0, 8, 340, 58, "SETTINGS", PauseSettings);
            u.Button("restart", 0, -64, 340, 58, "RESTART", () => GameFlow.ToMatch(boot.app.config));
            u.Button("quit", 0, -136, 340, 58, "QUIT TO MENU", GameFlow.ToMenu);
            u.Label(0, -200, 400, 26, "ESC  RESUME", 0, 18, HudStyle.INK_FAINT);
        }

        private void PauseSettings()
        {
            ShellUi u = Ui();
            u.Clear();
            u.Quad(0, 0, 2 * u.halfWidth, ShellUi.CLIENT_HEIGHT, ShellUi.VEIL);
            u.SettingsPage(PauseMenu, () =>
            {
                u.Clear();
                u.Quad(0, 0, 2 * u.halfWidth, ShellUi.CLIENT_HEIGHT, ShellUi.VEIL);
                u.ControlsPage(PauseSettings);
            });
        }

        /// The end screen: the result from the person's side (in watch mode the winner), the game time and the stats
        /// of each player. The HUD goes, so its own end card does not show under this one.
        private void ShowEnd(MatchResult result)
        {
            if (paused) Resume();
            endShown = true;
            boot.hud = false;
            boot.inputBlocked = true;
            MatchCursors.Hide(); // the menu takes the system cursor
            MatchApp app = boot.app;
            string key = HudTextModule.EndResultKey(result, app.viewer);
            uint titleColor = key == "victory" ? HudStyle.GOLD : key == "defeat" ? HudStyle.RED : HudStyle.INK;

            ShellUi u = Ui();
            u.Clear();
            u.Quad(0, 0, 2 * u.halfWidth, ShellUi.CLIENT_HEIGHT, ShellUi.VEIL);
            u.Panel(0, 0, 940, 660);
            u.Label(0, 255, 900, 90, HudTextModule.EndTitle(key).ToUpperInvariant(), 2, 84, titleColor);
            u.Quad(0, 205, 90, 2, titleColor);
            string reason = result.reason == "elimination" ? "BY ELIMINATION" : result.reason.ToUpperInvariant();
            u.Label(0, 175, 900, 30, reason + "     GAME TIME " + HudModelModule.FormatClock(result.ticks), 1, 24, HudStyle.INK_DIM);

            int players = result.players.Length;
            float column = 170, labelX = -360;
            for (int p = 0; p < players; p++)
            {
                string name = app.viewer == p ? "YOU" : HudTextModule.PlayerName(p).ToUpperInvariant();
                u.Label(ColumnX(p, players, column), 120, column, 34, name, 2, 26, HudStyle.ColorOf(HudTextModule.TeamColor(p)));
            }
            u.Quad(0, 98, 760, 1, HudStyle.HAIR_STRONG);
            string[] names = { "UNITS BUILT", "UNITS LOST", "STRUCTURES BUILT", "STRUCTURES LOST", "RESOURCES GATHERED" };
            int[][] values = { stats.unitsBuilt, stats.unitsLost, stats.structuresBuilt, stats.structuresLost, stats.gathered };
            for (int row = 0; row < names.Length; row++)
            {
                float y = 66 - 46 * row;
                if (row % 2 == 0) u.Quad(0, y, 760, 44, HudStyle.SOCKET);
                u.Label(labelX + 140, y, 280, 44, names[row], 1, 22, HudStyle.INK_DIM, TextAnchor.MiddleLeft);
                for (int p = 0; p < players; p++)
                {
                    u.Label(ColumnX(p, players, column), y, column, 44, values[row][p].ToString("N0", CultureInfo.InvariantCulture), 2, 28, HudStyle.INK);
                }
            }
            u.Button("again", -150, -265, 270, 60, "PLAY AGAIN", () => GameFlow.ToMatch(app.config.NextMatch()), true, 30);
            u.Button("menu", 150, -265, 270, 60, "MAIN MENU", GameFlow.ToMenu);
        }

        private static float ColumnX(int player, int players, float column)
        {
            return 280 - (players - 1 - player) * column;
        }

        private ShellUi Ui()
        {
            if (ui == null) ui = new ShellUi(transform, boot.matchCamera);
            return ui;
        }
    }
}
