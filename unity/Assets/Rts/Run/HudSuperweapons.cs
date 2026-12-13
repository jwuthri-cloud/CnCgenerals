// The superweapon parts of the match HUD (hand-written; milestone-1 section 3.6): a countdown chip under the clock for
// every superweapon of every player, the 60 s and 10 s warnings and the "fired" warning in a strip under the chips, and
// the fire button of a selected own superweapon. The rules come from Rts.Play.HudModelModule; this file only lays out.
using System;
using System.Collections.Generic;
using System.Globalization;
using Rts.Sim;
using Rts.Play;
using static Rts.Play.JsNumber;
using static Rts.Run.HudStyle;

namespace Rts.Run
{
    public sealed partial class Hud
    {
        /// How long a warning shows.
        public const double WARNING_MS = 4500;
        private const string ACTION_FIRE = "fire";
        private const string KEY_FIRE = "fire";
        /// The hotkey of the fire button (F is full screen).
        public const string FIRE_HOTKEY = "G";
        private const double CHIP_WIDTH = 196, CHIP_HEIGHT = 26, CHIP_GAP = 8, WARNING_HEIGHT = 28, WARNING_WIDTH = 380;

        private List<SuperweaponCountdown> countdowns = new List<SuperweaponCountdown>();
        private readonly List<string> countdownTexts = new List<string>();
        private Snapshot superweaponSeen;
        private readonly List<string> warningTexts = new List<string>();
        private readonly List<double> warningEnds = new List<double>();

        /// The countdown chips and the warnings that a new snapshot brings.
        private void RefreshSuperweapons(Snapshot snapshot, double now)
        {
            countdowns = HudModelModule.SuperweaponCountdowns(snapshot);
            countdownTexts.Clear();
            foreach (SuperweaponCountdown c in countdowns) countdownTexts.Add(CountdownText(c));
            if (superweaponSeen != null && snapshot.tick != superweaponSeen.tick)
            {
                foreach (string text in HudModelModule.SuperweaponWarnings(superweaponSeen, snapshot, deps.viewer ?? -1))
                {
                    warningTexts.Add(deps.viewer == null ? WatchText(text) : text);
                    warningEnds.Add(now + WARNING_MS);
                }
            }
            superweaponSeen = snapshot;
        }

        /// A watched match has no "our": every superweapon is named without a side.
        private static string WatchText(string text)
        {
            return text.StartsWith("Enemy ", StringComparison.Ordinal) ? text.Substring(6) : text;
        }

        /// "Building", "Ready", "4:12", or "Paused 4:12".
        public static string CountdownText(SuperweaponCountdown c)
        {
            if (c.state == "building") return "Building";
            if (c.state == "ready") return "Ready";
            string clock = (c.seconds / 60).ToString(CultureInfo.InvariantCulture) + ":" + (c.seconds % 60).ToString(CultureInfo.InvariantCulture).PadLeft(2, '0');
            return c.state == "paused" ? "Paused " + clock : clock;
        }

        /// The chips in a row centred under the clock, then the warnings that still show.
        private void LayOutSuperweapons(double clientWidth)
        {
            for (int i = warningEnds.Count - 1; i >= 0; i--)
            {
                if (warningEnds[i] > nowMs) continue;
                warningEnds.RemoveAt(i);
                warningTexts.RemoveAt(i);
            }
            if (countdowns.Count == 0 && warningTexts.Count == 0) return;
            Still();
            double y = TOP_Y + TOP_HEIGHT + 14;
            double row = countdowns.Count * CHIP_WIDTH + Max(0, countdowns.Count - 1) * CHIP_GAP;
            double x = clientWidth / 2 - row / 2;
            for (int i = 0; i < countdowns.Count; i++)
            {
                SuperweaponCountdown c = countdowns[i];
                GlassPanel(x, y, CHIP_WIDTH, CHIP_HEIGHT, null, false);
                AddRect(x + 1, y + 5, 3, CHIP_HEIGHT - 10, ColorOf(HudTextModule.TeamColor(c.owner)));
                AddText(x + 12, y, CHIP_WIDTH - 90, CHIP_HEIGHT, INK_DIM, c.label, FONT_LABEL, true, HudAlign.MiddleLeft, false);
                uint colour = c.state == "ready" ? RED : c.state == "paused" ? INK_FAINT : c.state == "building" ? INK_DIM : ACCENT_TEXT;
                AddText(x + CHIP_WIDTH - 86, y, 78, CHIP_HEIGHT, colour, countdownTexts[i], FONT_LABEL, true, HudAlign.MiddleRight, false);
                x += CHIP_WIDTH + CHIP_GAP;
            }
            double wy = y + (countdowns.Count > 0 ? CHIP_HEIGHT + 8 : 0);
            for (int i = 0; i < warningTexts.Count; i++)
            {
                double wx = clientWidth / 2 - WARNING_WIDTH / 2;
                bool own = warningTexts[i].StartsWith("Our ", StringComparison.Ordinal);
                GlassPanel(wx, wy, WARNING_WIDTH, WARNING_HEIGHT, null, false);
                AddRect(wx + 1, wy + 6, 3, WARNING_HEIGHT - 12, own ? MINT : RED);
                AddText(wx + 14, wy, WARNING_WIDTH - 24, WARNING_HEIGHT, own ? INK : ACCENT_TEXT, warningTexts[i], FONT_VALUE, true, HudAlign.MiddleCenter, false);
                wy += WARNING_HEIGHT + 6;
            }
            Still();
        }

        /// The fire button of a selected own superweapon, or null: its label, and while it cannot fire, why and the time left.
        private GridEntry FireEntry(Snapshot snapshot, Controller controller, int structureRow)
        {
            if (structureRow < 0 || deps.viewer == null) return null;
            FireButton button = HudModelModule.FireButton_(snapshot, deps.viewer.Value, structureRow);
            if (button == null) return null;
            string wait = (button.seconds / 60).ToString(CultureInfo.InvariantCulture) + ":" + (button.seconds % 60).ToString(CultureInfo.InvariantCulture).PadLeft(2, '0');
            string reason = button.enabled ? null : button.reason == "building" ? "Under construction" : button.reason == "paused" ? "Paused: the power is off" : "Charging: " + wait;
            string target = button.reinforce ? "an own Headquarters or Forward Post" : "a point";
            return new GridEntry
            {
                key = KEY_FIRE,
                action = ACTION_FIRE,
                typeId = null,
                label = button.enabled ? button.label : button.label + " " + (button.reason == "building" ? "..." : wait),
                detail = null,
                hotkey = FIRE_HOTKEY,
                enabled = button.enabled,
                reason = reason,
                title = button.label + " [" + FIRE_HOTKEY + "]: left click " + target + "; every player sees the marker for 3 s",
                active = controller.mode.kind == "target",
            };
        }
    }
}
