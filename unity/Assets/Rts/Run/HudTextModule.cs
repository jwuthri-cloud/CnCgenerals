// Port of src/web/play/hud-text.ts (docs/unity/port-conventions.md).
// Pure parts of the match HUD (docs/spike/play-spec.md, section 12): what the command grid holds,
// the lines of the selection panel, the end screen result and the short texts. No display access here,
// so these rules can be tested without an engine.
using System;
using System.Collections.Generic;
using System.Globalization;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;
using Rts.Play;
using Rts.Matches;

namespace Rts.Run
{
    public static class HudTextModule
    {
        // TS: readonly string[]. Callers must not write these arrays.
        public static readonly string[] TEAM_COLORS = { "#2f6fe4", "#d8433a" };
        /// The team colours, darker: structures remembered under the fog.
        public static readonly string[] REMEMBERED_COLORS = { "#1d438a", "#83291f" };
        private static readonly string[] PLAYER_NAMES = { "Blue", "Red" };

        /// Hotkeys of the build and train buttons by their position in the grid.
        // new: past N the top row, so every product slot of the 5 x 3 card has a key (A, S, P, F and H are taken).
        public static readonly string[] POSITION_HOTKEYS = { "Z", "X", "C", "V", "B", "N", "M", "Q", "W", "E", "R", "T", "Y" };

        public static string PlayerName(int player)
        {
            return LookUpPlayer(PLAYER_NAMES, player);
        }

        public static string TeamColor(int player)
        {
            return LookUpPlayer(TEAM_COLORS, player);
        }

        public static string RememberedColor(int player)
        {
            return LookUpPlayer(REMEMBERED_COLORS, player);
        }

        private static string LookUpPlayer(string[] table, int player)
        {
            // TS: table[player] === undefined. C#: the range test, as an index out of range throws.
            if (player < 0 || player >= table.Length)
            {
                throw new SimException("the match page knows players 0 to " + (table.Length - 1) + ", got " + player);
            }
            return table[player];
        }

        /// notice: "rejected", "cannot-place", "cannot-target" or "not-known". C#: any other text throws (the TS returns undefined).
        public static string NoticeText(string notice)
        {
            switch (notice)
            {
                case "rejected": return "Order rejected";
                case "cannot-place": return "Cannot build here";
                case "cannot-target": return "Target an own Headquarters or Forward Post";
                case "not-known": return "Target a point you see or a remembered enemy structure";
                default: throw new SimException("hud: unknown notice \"" + notice + "\"");
            }
        }

        /// 0 to 1 as a whole percentage, rounded down so that 100% means done.
        public static string PercentText(double fraction)
        {
            double value = Floor(Min(1.0, Max(0.0, fraction)) * 100);
            // JS: `${value}` of an integer in [0, 100], or "NaN" for a NaN fraction.
            return (double.IsNaN(value) ? "NaN" : ((int)value).ToString(CultureInfo.InvariantCulture)) + "%";
        }

        /// The grid, in this order: the unit orders when units are selected (Attack move A, Stop S, Hold
        /// position D, Guard G, Patrol L, Force fire K: letters no product button uses); the train
        /// buttons of the selected structure (empty unless it is a complete production structure); then
        /// always the build buttons, so that a player can build without dropping the selection. Train and
        /// build buttons take their hotkeys from their position among those buttons, so that no letter
        /// means two buttons. selectionKind: "none", "units" or "structure". Returns a new list.
        public static List<GridEntry> CommandEntries(string selectionKind, Mode mode, List<ButtonState> train, List<ButtonState> build)
        {
            if (train.Count > 0 && selectionKind != "structure")
            {
                throw new SimException("train buttons need a selected structure, the selection is \"" + selectionKind + "\"");
            }
            List<GridEntry> orders = selectionKind == "units"
                ? new List<GridEntry>
                {
                    OrderEntry("attack-move", "Attack move", "A", "Move and fight every enemy on the way; Shift + click queues more", mode.kind == "attackMove"),
                    OrderEntry("stop", "Stop", "S", "Drop every order; the units still fight enemies that come in sight", false),
                    OrderEntry("hold", "Hold position", "D", "Stay put: fire at enemies in range, never move to chase", false),
                    OrderEntry("guard", "Guard", "G", "Guard a point: fight enemies that come near it, then return", mode.kind == "guard"),
                    OrderEntry("patrol", "Patrol", "L", "Patrol between here and a point, fighting on the way", mode.kind == "patrol"),
                    OrderEntry("force-fire", "Force fire", "K", "Fire at the ground or at any unit, own ones too (also Ctrl + right click)", mode.kind == "forceFire"),
                }
                : new List<GridEntry>();
            // TS: shown = [...train as 'train', ...build as 'build']: two parallel lists in C#.
            List<ButtonState> shown = new List<ButtonState>();
            List<string> shownActions = new List<string>();
            foreach (ButtonState button in train)
            {
                shown.Add(button);
                shownActions.Add("train");
            }
            foreach (ButtonState button in build)
            {
                shown.Add(button);
                shownActions.Add("build");
            }
            List<GridEntry> products = new List<GridEntry>();
            for (int position = 0; position < shown.Count; position++)
            {
                ButtonState button = shown[position];
                string action = shownActions[position];
                bool active = action == "build" && mode.kind == "place" && mode.typeIndex == button.typeIndex;
                // TS: POSITION_HOTKEYS[position] ?? null.
                string hotkey = position < POSITION_HOTKEYS.Length ? POSITION_HOTKEYS[position] : null;
                products.Add(ProductEntry(action, button, hotkey, active));
            }
            // TS: [...orders, ...products].
            List<GridEntry> entries = new List<GridEntry>(orders);
            entries.AddRange(products);
            return entries;
        }

        /// action: "attack-move", "stop", "hold", "guard", "patrol" or "force-fire".
        private static GridEntry OrderEntry(string action, string label, string hotkey, string description, bool active)
        {
            return new GridEntry
            {
                key = action,
                action = action,
                typeId = null,
                label = label,
                detail = null,
                hotkey = hotkey,
                enabled = true,
                reason = null,
                title = label + " [" + hotkey + "]: " + description,
                active = active,
            };
        }

        /// action: "build" or "train". hotkey may be null.
        private static GridEntry ProductEntry(string action, ButtonState button, string hotkey, bool active)
        {
            string cost = button.cost.ToString(CultureInfo.InvariantCulture);
            string seconds = button.seconds.ToString(CultureInfo.InvariantCulture);
            // The middle dot (U+00B7) of the TS text, written as an escape so that the file encoding cannot change it.
            string detail = cost + " \u00B7 " + seconds + " s";
            string reason = ReasonText(button);
            List<string> titleParts = new List<string>
            {
                (action == "build" ? "Build" : "Train") + " " + button.label + (hotkey == null ? "" : " [" + hotkey + "]"),
                cost + " credits, " + seconds + " s",
            };
            if (button.effect != null) titleParts.Add(button.effect);
            if (reason != null) titleParts.Add(reason);
            return new GridEntry
            {
                key = action + ":" + button.id,
                action = action,
                typeId = button.id,
                label = button.label,
                detail = detail,
                hotkey = hotkey,
                enabled = button.enabled,
                reason = reason,
                title = string.Join(" \u00B7 ", titleParts),
                active = active,
            };
        }

        /// Why a button is disabled, in words; null when it is enabled. C#: an unknown reason throws (the TS returns undefined).
        public const string REASON_CREDITS = "Not enough credits";

        public static string ReasonText(ButtonState button)
        {
            if (button.enabled) return null;
            switch (button.reason)
            {
                case "credits": return REASON_CREDITS;
                case "requires":
                    if (button.missing.Length == 0) throw new SimException("button " + button.id + ": reason \"requires\" with no missing structure");
                    return "Needs " + string.Join(", ", button.missing);
                case "pads-full": return "No free pad";
                case "queue-full": return "Queue is full";
                case "unit-cap": return "Unit limit reached";
                case "researched": return "Researched";
                case "researching": return "Researching";
                case "limit": return "One superweapon per player";
                case null: throw new SimException("button " + button.id + " is disabled without a reason");
                default: throw new SimException("button " + button.id + " has an unknown reason \"" + button.reason + "\"");
            }
        }

        /// Callers must not write it or its list.
        public static readonly PanelContent EMPTY_PANEL = new PanelContent { title = "Nothing selected", lines = new List<PanelLine>() };

        /// TS: panelContent (the type PanelContent takes the name). Lines of the selection panel: one per type for
        /// several entities; hit points, veterancy level (from Seasoned up), cargo and construction for one entity; then the production queue when
        /// `queue` is given (null otherwise).
        public static PanelContent PanelContent_(SelectionSummary summary, QueueView queue)
        {
            List<PanelLine> lines = new List<PanelLine>();
            SelectionSingle single = summary.single;
            if (single == null)
            {
                foreach (SelectionGroup group in summary.groups)
                {
                    lines.Add(new PanelLine
                    {
                        key = "group:" + group.typeIndex.ToString(CultureInfo.InvariantCulture),
                        // The multiplication sign (U+00D7) of the TS text, written as an escape.
                        label = group.count.ToString(CultureInfo.InvariantCulture) + " \u00D7 " + group.label,
                        value = group.hp.ToString(CultureInfo.InvariantCulture) + " / " + group.maxHp.ToString(CultureInfo.InvariantCulture),
                        bar = Fraction(group.hp, group.maxHp),
                        barKind = "health",
                    });
                }
            }
            else
            {
                lines.Add(new PanelLine
                {
                    key = "hp",
                    label = "Health",
                    value = single.hp.ToString(CultureInfo.InvariantCulture) + " / " + single.maxHp.ToString(CultureInfo.InvariantCulture),
                    bar = Fraction(single.hp, single.maxHp),
                    barKind = "health",
                });
                if (single.level > 0) lines.Add(new PanelLine { key = "level", label = "Veterancy", value = single.levelName, bar = null, barKind = null });
                if (single.cargo != null)
                {
                    lines.Add(new PanelLine
                    {
                        key = "cargo",
                        label = "Cargo",
                        value = single.cargo.carried.ToString(CultureInfo.InvariantCulture) + " / " + single.cargo.capacity.ToString(CultureInfo.InvariantCulture),
                        bar = Fraction(single.cargo.carried, single.cargo.capacity),
                        barKind = "progress",
                    });
                }
                if (single.construction != null)
                {
                    lines.Add(new PanelLine
                    {
                        key = "construction",
                        label = "Construction",
                        value = PercentText(single.construction.Value),
                        bar = single.construction.Value,
                        barKind = "progress",
                    });
                }
            }
            if (queue != null) lines.AddRange(QueueLines(queue));
            int typeIndex = summary.groups != null && summary.groups.Count > 0 ? summary.groups[0].typeIndex : -1;
            return new PanelContent { title = summary.title, lines = lines, typeIndex = typeIndex };
        }

        private static List<PanelLine> QueueLines(QueueView queue)
        {
            if (queue.entries.Count == 0)
            {
                return new List<PanelLine> { new PanelLine { key = "queue-empty", label = "Queue", value = "empty", bar = null, barKind = null } };
            }
            List<PanelLine> lines = new List<PanelLine>();
            for (int position = 0; position < queue.entries.Count; position++)
            {
                QueueEntry entry = queue.entries[position];
                if (position > 0)
                {
                    lines.Add(new PanelLine
                    {
                        key = "queue:" + position.ToString(CultureInfo.InvariantCulture),
                        label = (position + 1).ToString(CultureInfo.InvariantCulture) + ". " + entry.label,
                        value = "queued",
                        bar = null,
                        barKind = null,
                    });
                    continue;
                }
                string value = queue.waiting ? "waiting for space" : PercentText(queue.progress);
                lines.Add(new PanelLine { key = "queue:0", label = "1. " + entry.label, value = value, bar = queue.progress, barKind = "progress" });
            }
            return lines;
        }

        private static double Fraction(int part, int whole)
        {
            if (whole <= 0) throw new SimException("a bar needs a positive whole, got " + whole);
            // JS: part / whole is a real division.
            return Min(1.0, Max(0.0, (double)part / whole));
        }

        /// The result key of the end screen: from the viewer's side when there is one, else the winner's colour.
        /// Returns "victory", "defeat", "draw", "time-limit" or "winner-<n>". TS takes Pick<MatchResult, 'winner' | 'reason'>.
        public static string EndResultKey(MatchResult result, int? viewer)
        {
            if (result.winner == null)
            {
                if (result.reason == "elimination") throw new SimException("a match that ended by elimination needs a winner");
                return result.reason;
            }
            if (viewer == null) return "winner-" + result.winner.Value.ToString(CultureInfo.InvariantCulture);
            return result.winner.Value == viewer.Value ? "victory" : "defeat";
        }

        public static string EndTitle(string key)
        {
            switch (key)
            {
                case "victory": return "Victory";
                case "defeat": return "Defeat";
                case "draw": return "Draw";
                case "time-limit": return "Time is up: no winner";
                default:
                    // TS: Number(key.slice('winner-'.length)). C#: a key without the prefix or with anything but
                    // digits after it throws (the TS would look up a player from NaN or from a loose number text).
                    const string prefix = "winner-";
                    int player;
                    if (!key.StartsWith(prefix, StringComparison.Ordinal)
                        || !int.TryParse(key.Substring(prefix.Length), NumberStyles.None, CultureInfo.InvariantCulture, out player))
                    {
                        throw new SimException("hud: unknown end result key \"" + key + "\"");
                    }
                    return PlayerName(player) + " wins";
            }
        }
    }

    /// TS: GridEntry. One button of the command grid, ready to show.
    public sealed class GridEntry
    {
        /// Stable identity of the button across rebuilds: "attack-move", "stop", "hold", "guard", "patrol", "force-fire", "build:<typeId>", "train:<typeId>".
        public string key;
        public string action; // TS GridAction: "build", "train", "attack-move", "stop", "hold", "guard", "patrol" or "force-fire"
        public string typeId; // type id for build and train buttons; null otherwise
        public string label;
        public string detail; // "<cost> <U+00B7> <seconds> s" for build and train buttons; null otherwise
        public string hotkey; // one letter, or null past the last of POSITION_HOTKEYS
        public bool enabled;
        public string reason; // why the button is disabled, in words; null when enabled
        public string title;
        /// The order or the structure that the current mode is about to give.
        public bool active;
    }

    /// TS: PanelLine. One line of the selection panel.
    public sealed class PanelLine
    {
        public string key;
        public string label;
        public string value;
        public double? bar; // fill fraction from 0 to 1; null = no bar
        public string barKind; // "health", "progress" or null
    }

    /// TS: PanelContent.
    public sealed class PanelContent
    {
        public string title;
        public List<PanelLine> lines;
        /// The unit type whose picture the panel shows: the first type of the selection; -1 when nothing is selected.
        public int typeIndex = -1;
    }
}
