// Small rules of the play feel of the Unity build (new; the browser build has none of them): when Esc opens the pause
// menu, when the screen edge pans, why a placement is refused, the build range around the own structures, and the
// rate limit of the HUD alerts. Pure, so the edit-mode tests check them without a match.
using System.Collections.Generic;
using Rts.Play;
using Rts.Sim;

namespace Rts.Run
{
    public static class PlayFeel
    {
        /// The held zoom keys: = or numpad + zoom in (-1), - or numpad - zoom out (1), by key position. Not with
        /// Ctrl or Cmd (the system's and the editor's own zoom keys). No command-bar letter uses them.
        public static int ZoomKeys(InputFrame frame)
        {
            if (frame.ctrl || frame.meta) return 0;
            int direction = 0;
            if (frame.IsHeld("Equal") || frame.IsHeld("NumpadAdd")) direction -= 1;
            if (frame.IsHeld("Minus") || frame.IsHeld("NumpadSubtract")) direction += 1;
            return direction;
        }

        /// Esc cancels a mode first, then clears the selection; only with nothing to cancel does it open the pause menu.
        public static bool EscOpensPause(string modeKind, string selectionKind)
        {
            return modeKind == "idle" && selectionKind == "none";
        }

        /// The screen edge pans when the setting is on, the pointer is in the view, and no HUD panel is under it.
        public static PanInput EdgePan(bool enabled, bool pointerInside, bool overHud, double x, double y, double width, double height)
        {
            if (!enabled || !pointerInside || overHud) return new PanInput { across = 0, ahead = 0 };
            return InputRulesModule.EdgePan(x, y, width, height);
        }

        /// The words for a refused placement, or null when there is none. `refusal` is the controller's place-mode
        /// refusal (InspectModule.BuildRefusal, or "pending"). The sim answers "placement" for an occupied footprint,
        /// a missing oil seep and the build range alike; the view splits them with what it knows.
        public static string PlacementReason(string refusal, bool onSeep, bool inRange)
        {
            switch (refusal)
            {
                case null: case "pending": return null;
                case "credits": return "Not enough credits";
                case "requires": return "Needs another building first";
                case "limit": return "Only one superweapon at a time";
                case "defeated": return "Defeated";
                case "not-buildable": return "Cannot be built";
                case "placement":
                    if (!inRange) return "Out of build range";
                    return onSeep ? "Must sit on a free oil seep" : "Blocked";
                default: return "Cannot build here";
            }
        }

        /// The footprint centre is within BUILD_RANGE of an own complete structure (StructuresModule.IsInBuildRange,
        /// with the latest snapshot instead of the world).
        public static bool InBuildRange(Snapshot snapshot, int player, UnitTypeDef[] types, int tileX, int tileY, int footprint)
        {
            int half = (footprint << ConstantsModule.FP_SHIFT) >> 1;
            long cx = ((long)tileX << ConstantsModule.FP_SHIFT) + half, cy = ((long)tileY << ConstantsModule.FP_SHIFT) + half;
            long range = ConstantsModule.BUILD_RANGE;
            for (int row = 0; row < snapshot.count; row++)
            {
                if (!IsRangeSource(snapshot, row, player, types)) continue;
                long dx = snapshot.x[row] - cx, dy = snapshot.y[row] - cy;
                if (dx * dx + dy * dy <= range * range) return true;
            }
            return false;
        }

        /// An own complete structure: the build range is measured from its centre.
        public static bool IsRangeSource(Snapshot snapshot, int row, int player, UnitTypeDef[] types)
        {
            return snapshot.owner[row] == player && types[snapshot.typeIndex[row]].structure != null && snapshot.constructionLeft[row] == 0;
        }
    }

    /// At most one alert of a key per gap. The keys are the stable alert keys of Hud (ALERT_*).
    public sealed class AlertGate
    {
        private readonly Dictionary<string, double> last = new Dictionary<string, double>();

        /// True, and remembers the time, when no alert of the key passed within `gapMs` before `nowMs`.
        public bool Allow(string key, double nowMs, double gapMs)
        {
            double at;
            if (last.TryGetValue(key, out at) && nowMs - at < gapMs) return false;
            last[key] = nowMs;
            return true;
        }
    }
}
