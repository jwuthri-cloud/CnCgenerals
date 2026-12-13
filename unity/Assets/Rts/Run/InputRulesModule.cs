// Port of src/web/play/input-rules.ts (docs/unity/port-conventions.md).
// Pure rules of the match input (docs/spike/play-spec.md, section 12 "Input"): which key means what, click against
// drag, the double-click rule and screen-edge pan. Pixels are client units (docs/unity/unity-layer.md, 7.2).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;
using Rts.Play;

namespace Rts.Run
{
    public static class InputRulesModule
    {
        /// A press and release at most this far apart (client units) is a click, not a drag.
        public const double CLICK_SLOP_PX = 4;
        /// Two clicks at most this far apart in time and space are a double click.
        public const double DOUBLE_CLICK_MS = 300;
        public const double DOUBLE_CLICK_SLOP_PX = 6;
        /// In full screen the camera pans while the pointer is this close to a screen edge.
        public const double EDGE_PAN_PX = 12;

        /// WheelEvent.deltaMode values and the pixels one unit of each stands for.
        private const int WHEEL_MODE_PIXEL = 0;
        private const int WHEEL_MODE_LINE = 1;
        private const int WHEEL_MODE_PAGE = 2;
        private const double WHEEL_LINE_PIXELS = 16;
        private const double WHEEL_PAGE_PIXELS = 800;

        /// Letters of the command buttons: A, S, D, G, L and K for unit orders, then the build and train buttons by position.
        public static readonly string[] COMMAND_HOTKEYS = { "A", "S", "D", "G", "L", "K", "Z", "X", "C", "V", "B", "N", "M", "Q", "W", "E", "R", "T", "Y" };

        public static bool IsClick(double startX, double startY, double endX, double endY)
        {
            return WithinDistance(endX - startX, endY - startY, CLICK_SLOP_PX);
        }

        /// `previous` is the last click that was not part of a double click, or null.
        public static bool IsDoubleClick(PointerSample previous, PointerSample current)
        {
            if (previous == null) return false;
            double elapsed = current.timeMs - previous.timeMs;
            return elapsed >= 0 && elapsed <= DOUBLE_CLICK_MS && WithinDistance(current.x - previous.x, current.y - previous.y, DOUBLE_CLICK_SLOP_PX);
        }

        private static bool WithinDistance(double dx, double dy, double limit)
        {
            return dx * dx + dy * dy <= limit * limit;
        }

        public static Box BoxBetween(double startX, double startY, double endX, double endY)
        {
            return new Box { left = Min(startX, endX), top = Min(startY, endY), right = Max(startX, endX), bottom = Max(startY, endY) };
        }

        /// The one-shot command of a key press, or null. `commands` is false in watch mode: then only pause
        /// and full screen remain. Auto-repeat never repeats a one-shot command. Ctrl, Cmd or Alt turn every
        /// key off except Ctrl or Cmd with a digit, which stores a group.
        /// TS: keyCommand. The "_" keeps the type KeyCommand from hiding the function in other files.
        public static KeyCommand KeyCommand_(KeyInput input, bool commands)
        {
            if (input.repeat) return null;
            int? group = GroupDigit(input.code);
            if (group != null)
            {
                if (!commands || input.altKey) return null;
                return input.ctrlKey || input.metaKey
                    ? new KeyCommand { kind = "assign-group", group = group.Value }
                    : new KeyCommand { kind = "recall-group", group = group.Value };
            }
            if (input.ctrlKey || input.metaKey || input.altKey) return null;
            // JS: toUpperCase. ToUpperInvariant gives the same letter for every key of the reader's table (ASCII).
            string letter = input.key.Length == 1 ? input.key.ToUpperInvariant() : "";
            if (letter == "P") return new KeyCommand { kind = "pause" };
            if (letter == "F") return new KeyCommand { kind = "full-screen" };
            if (!commands) return null;
            if (input.key == "Escape") return new KeyCommand { kind = "cancel" };
            if (letter == "H" || input.code == "Space") return new KeyCommand { kind = "centre-base" };
            if (Includes(COMMAND_HOTKEYS, letter)) return new KeyCommand { kind = "hotkey", letter = letter };
            return null;
        }

        /// Group number of the digit keys 1 to 9 of the main row, by position (independent of the layout), or null.
        private static int? GroupDigit(string code)
        {
            // TS: /^Digit([1-9])$/. Checked by hand (conventions 10.10: no regular expressions).
            if (code.Length != 6 || !code.StartsWith("Digit", StringComparison.Ordinal)) return null;
            char digit = code[5];
            if (digit < '1' || digit > '9') return null;
            return digit - '0';
        }

        /// "left", "right", "up", "down" or null (TS PanDirection is a string union).
        public static string PanDirection(string code)
        {
            switch (code)
            {
                case "ArrowLeft": return "left";
                case "ArrowRight": return "right";
                case "ArrowUp": return "up";
                case "ArrowDown": return "down";
                default: return null;
            }
        }

        public static PanInput EdgePan(double x, double y, double width, double height)
        {
            double across = x < EDGE_PAN_PX ? -1 : x >= width - EDGE_PAN_PX ? 1 : 0;
            double ahead = y < EDGE_PAN_PX ? 1 : y >= height - EDGE_PAN_PX ? -1 : 0;
            return new PanInput { across = across, ahead = ahead };
        }

        /// Held arrow keys plus the edge pan, each axis clamped to [-1, 1].
        /// `held` holds PanDirection texts and is used for lookups only (conventions 5: never iterated).
        public static PanInput CombinePan(HashSet<string> held, PanInput edge)
        {
            // TS: Number(held.has(...)) is 1 or 0.
            double across = (held.Contains("right") ? 1 : 0) - (held.Contains("left") ? 1 : 0) + edge.across;
            double ahead = (held.Contains("up") ? 1 : 0) - (held.Contains("down") ? 1 : 0) + edge.ahead;
            return new PanInput { across = ClampUnit(across), ahead = ClampUnit(ahead) };
        }

        private static double ClampUnit(double value)
        {
            return Min(1, Max(-1, value));
        }

        public static double WheelPixels(double deltaY, int deltaMode)
        {
            switch (deltaMode)
            {
                case WHEEL_MODE_PIXEL: return deltaY;
                case WHEEL_MODE_LINE: return deltaY * WHEEL_LINE_PIXELS;
                case WHEEL_MODE_PAGE: return deltaY * WHEEL_PAGE_PIXELS;
                default: throw new SimException("input: unknown wheel delta mode " + deltaMode);
            }
        }

        /// World centre of the player's structure with the lowest entity index, or null when it has none.
        public static GroundPoint FirstStructureCentre(Snapshot snapshot, int player, UnitTypeDef[] unitTypes)
        {
            // Rows are in ascending entity index, so the first match is the lowest index.
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] != player) continue;
                // TS: unitTypes[...] === undefined: out of range, or a hole (null in C#). A byte is never negative.
                int typeIndex = snapshot.typeIndex[row];
                if (typeIndex >= unitTypes.Length || unitTypes[typeIndex] == null)
                {
                    throw new SimException("input: snapshot row " + row + " has unknown type index " + typeIndex);
                }
                UnitTypeDef unitType = unitTypes[typeIndex];
                if (unitType.structure == null) continue;
                // Real division: the int positions widen to double (docs/unity/play-layer-decisions.md, 18).
                return new GroundPoint { x = (double)snapshot.x[row] / ConstantsModule.FP_ONE, z = (double)snapshot.y[row] / ConstantsModule.FP_ONE };
            }
            return null;
        }
    }

    /// TS PointerSample.
    public sealed class PointerSample
    {
        public double timeMs; // milliseconds, the clock of MatchApp.Frame
        public double x;      // client units
        public double y;      // client units
    }

    /// TS Box: client units, left <= right, top <= bottom.
    public sealed class Box
    {
        public double left;
        public double top;
        public double right;
        public double bottom;
    }

    /// TS KeyInput: the fields of a KeyboardEvent that the rules read.
    public sealed class KeyInput
    {
        public string key;   // KeyboardEvent.key; MatchInput derives it from the code (MatchInput.KeyOfCode)
        public string code;  // KeyboardEvent.code
        public bool ctrlKey;
        public bool metaKey;
        public bool altKey;
        public bool repeat;  // always false from MatchInput: a polled press never repeats
    }

    /// TS KeyCommand, union on `kind`. Fields per variant:
    ///   "hotkey": letter (COMMAND_HOTKEYS)
    ///   "recall-group", "assign-group": group (1 to 9)
    ///   "cancel", "centre-base", "pause", "full-screen": no field
    public sealed class KeyCommand
    {
        public string kind;
        public string letter; // hotkey; null otherwise
        public int group;     // recall-group, assign-group; 0 otherwise
    }

    /// TS PanInput: each in [-1, 1]; `across` to the right, `ahead` away from the viewer (up on the screen).
    public sealed class PanInput
    {
        public double across;
        public double ahead;
    }
}
