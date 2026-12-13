// The play-feel parts of the match HUD (new; the browser build has none): the alerts of the event feed with their
// stable keys and rate limit, the keys that select the army, centre on the selection and jump to the last alert, the
// clickable cells of the selection grid, the reason of a refused placement next to the pointer, and the power badge of
// a unit that supplies power only while parked (the Iraq Generator Truck, milestone-1 section 3.1).
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using static Rts.Play.JsNumber;
using static Rts.Run.HudStyle;

namespace Rts.Run
{
    public sealed partial class Hud
    {
        // The stable alert keys. The sound pass hooks its audio to them through `alerted`.
        public const string ALERT_BASE_UNDER_ATTACK = "base-under-attack";
        public const string ALERT_UNITS_UNDER_ATTACK = "units-under-attack";
        public const string ALERT_CONSTRUCTION_COMPLETE = "construction-complete";
        public const string ALERT_UNIT_READY = "unit-ready";
        public const string ALERT_UNIT_LOST = "unit-lost";
        public const string ALERT_STRUCTURE_LOST = "structure-lost";
        public const string ALERT_RESEARCH_COMPLETE = "research-complete";
        public const string ALERT_LOW_POWER = "low-power";
        public const string ALERT_NO_CREDITS = "no-credits";
        public const string ALERT_SUPERWEAPON_READY = "superweapon-ready";

        /// Called with the key of each alert that shows, after the rate limit: the hook for the sound.
        public Action<string> alerted;
        /// The key of the last alert that showed, or null.
        public string lastAlertKey { get; private set; }

        private const string ACTION_SELECT_UNIT = "select-unit";
        private readonly List<string> unitCellKeys = new List<string>();
        private readonly AlertGate alertGate = new AlertGate();
        private double lastAlertX = double.NaN, lastAlertZ = double.NaN;
        private bool shiftHeld;

        /// The least time between two alerts of a key. A big fight gives one "Unit lost" per LOST gap, not one a unit.
        public static double AlertGapMs(string key)
        {
            switch (key)
            {
                case ALERT_UNIT_LOST: return 4000;
                case ALERT_STRUCTURE_LOST: return 2000;
                case ALERT_NO_CREDITS: return 2000;
                case ALERT_LOW_POWER: return 10000;
                case ALERT_UNIT_READY: return 1000;
                default: return 0;
            }
        }

        /// A line of the event feed, if the rate limit lets it through; with a place (x, z finite), also a minimap
        /// ping there, and the place that the jump key goes to.
        private void AddEvent(string key, string text, uint colour, double x, double z, double now)
        {
            if (!alertGate.Allow(key, now, AlertGapMs(key))) return;
            if (events.Count == EVENT_LIMIT) events.RemoveAt(0);
            events.Add(new HudEvent { text = text, colour = colour, x = x, z = z, startMs = now });
            lastAlertKey = key;
            if (!double.IsNaN(x))
            {
                lastAlertX = x;
                lastAlertZ = z;
                double[] at = MinimapModelModule.WorldToMinimap(minimapLayout, x, z);
                if (!NearPing(at[0], at[1], now)) pings.Add(new Ping { x = at[0], y = at[1], startMs = now });
            }
            if (alerted != null) alerted(key);
        }

        // --- the alerts that a refresh finds ---------------------------------------------------------

        private struct Seen
        {
            public double x, z;
            public int type;
        }

        private Dictionary<long, Seen> lastOwn = new Dictionary<long, Seen>(), nextOwn = new Dictionary<long, Seen>();
        private byte[] lastUpgrades;
        private string lastPowerLevel;
        private readonly List<string> lastSuperweaponStates = new List<string>();

        /// Unit and structure lost, research complete, low power and superweapon ready, from the latest snapshot.
        private void RefreshAlerts(Snapshot snapshot, double now)
        {
            int viewer = deps.viewer.Value;
            nextOwn.Clear();
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] != viewer) continue;
                long key = ((long)snapshot.id[row] << 32) | snapshot.serial[row];
                nextOwn[key] = new Seen { x = ConvertModule.ToWorld(snapshot.x[row]), z = ConvertModule.ToWorld(snapshot.y[row]), type = snapshot.typeIndex[row] };
            }
            foreach (KeyValuePair<long, Seen> entry in lastOwn)
            {
                if (nextOwn.ContainsKey(entry.Key)) continue;
                bool structure = deps.unitTypes[entry.Value.type].structure != null;
                AddEvent(structure ? ALERT_STRUCTURE_LOST : ALERT_UNIT_LOST, TypeLabel(entry.Value.type) + " lost", RED, entry.Value.x, entry.Value.z, now);
            }
            Dictionary<long, Seen> swap = lastOwn;
            lastOwn = nextOwn;
            nextOwn = swap;

            UpgradeDef[] upgrades = Rts.Data.MatchDataModule.MATCH_UPGRADES;
            if (snapshot.upgrades != null)
            {
                int at = viewer * upgrades.Length;
                for (int u = 0; lastUpgrades != null && u < upgrades.Length; u++)
                {
                    if (snapshot.upgrades[at + u] == UpgradesModule.RESEARCH_DONE && lastUpgrades[at + u] != UpgradesModule.RESEARCH_DONE)
                    {
                        AddEvent(ALERT_RESEARCH_COMPLETE, Rts.Data.MatchDataModule.MATCH_DATA.upgradeNames[u] + " researched", MINT, double.NaN, double.NaN, now);
                    }
                }
                lastUpgrades = snapshot.upgrades;
            }

            if (power != null && power.shown)
            {
                if (lastPowerLevel == "normal" && power.level != "normal")
                {
                    AddEvent(ALERT_LOW_POWER, power.level == "blackout" ? "Power out" : "Low power", ACCENT, double.NaN, double.NaN, now);
                }
                lastPowerLevel = power.level;
            }

            // The countdowns come in the order of the snapshot's superweapon list (HudModelModule.SuperweaponCountdowns).
            for (int i = 0; i < countdowns.Count; i++)
            {
                SuperweaponCountdown c = countdowns[i];
                bool was = i < lastSuperweaponStates.Count && lastSuperweaponStates[i] != "ready";
                if (c.owner == viewer && c.state == "ready" && was)
                {
                    int row = RowOfEntity(snapshot, snapshot.superweapons[i * ProtocolModule.SUPERWEAPON_FIELDS]);
                    double x = row < 0 ? double.NaN : ConvertModule.ToWorld(snapshot.x[row]), z = row < 0 ? double.NaN : ConvertModule.ToWorld(snapshot.y[row]);
                    AddEvent(ALERT_SUPERWEAPON_READY, c.label + " ready", GOLD, x, z, now);
                }
            }
            lastSuperweaponStates.Clear();
            foreach (SuperweaponCountdown c in countdowns) lastSuperweaponStates.Add(c.state);
        }

        private static int RowOfEntity(Snapshot snapshot, int id)
        {
            for (int row = 0; row < snapshot.count; row++) if (snapshot.id[row] == id) return row;
            return -1;
        }

        /// A click on a disabled button: short of credits says so (it did nothing before).
        private void RefusedButton(string key)
        {
            for (int i = 0; i < shownEntries.Count; i++)
            {
                GridEntry entry = shownEntries[i];
                if (entry.key == key && entry.reason == HudTextModule.REASON_CREDITS)
                {
                    AddEvent(ALERT_NO_CREDITS, "Not enough credits", ACCENT, double.NaN, double.NaN, nowMs);
                    return;
                }
            }
        }

        // --- keys -----------------------------------------------------------------------------------

        /// Shift is held: a click on a cell of the selection grid removes that unit.
        public void SetModifiers(bool shift)
        {
            shiftHeld = shift;
        }

        /// Selects every own unit that fights: no harvester, and no unit without a weapon.
        public void SelectArmy()
        {
            Controller controller = RequireController();
            Snapshot snapshot = LatestSnapshot();
            List<int> rows = new List<int>();
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] != deps.viewer.Value) continue;
                UnitTypeDef type = deps.unitTypes[snapshot.typeIndex[row]];
                if (type.structure == null && type.harvester == null && type.weapon != null) rows.Add(row);
            }
            controller.BoxSelect(rows.ToArray(), false);
        }

        /// Moves the camera to the middle of the selection; nothing without one.
        public void CentreOnSelection()
        {
            Snapshot snapshot = LatestSnapshot();
            int[] rows = SelectedRows(RequireController());
            if (rows.Length == 0) return;
            double sx = 0, sz = 0;
            foreach (int row in rows)
            {
                sx += ConvertModule.ToWorld(snapshot.x[row]);
                sz += ConvertModule.ToWorld(snapshot.y[row]);
            }
            deps.camera.LookAt(sx / rows.Length, sz / rows.Length);
        }

        /// Moves the camera to the place of the last alert that had one. False when there was none.
        public bool JumpToLastAlert()
        {
            if (double.IsNaN(lastAlertX)) return false;
            deps.camera.LookAt(lastAlertX, lastAlertZ);
            return true;
        }

        // --- the selection grid ---------------------------------------------------------------------

        /// The cell `index` of the selection grid takes the pointer: a click selects only that unit.
        private void UnitCellRegion(int index, double x, double y)
        {
            while (unitCellKeys.Count <= index) unitCellKeys.Add("unit:" + unitCellKeys.Count);
            AddRegion(unitCellKeys[index], ACTION_SELECT_UNIT, x, y, UNIT_CELL, UNIT_CELL).group = index;
        }

        /// A click on cell `index`: only that unit, or with Shift, every unit but that one.
        private void SelectCell(int index)
        {
            Controller controller = RequireController();
            int[] rows = SelectedRows(controller);
            if (index < 0 || index >= rows.Length) return;
            if (!shiftHeld)
            {
                controller.BoxSelect(new[] { rows[index] }, false);
                return;
            }
            int[] rest = new int[rows.Length - 1];
            for (int i = 0, j = 0; i < rows.Length; i++) if (i != index) rest[j++] = rows[i];
            controller.BoxSelect(rest, false);
        }

        // --- in the world ---------------------------------------------------------------------------

        /// Next to the pointer while placing: why the building cannot go there.
        private void PlacementTip()
        {
            Mode mode = deps.controller.mode;
            if (mode.kind != "place" || mode.tile == null || hoverX < 0) return;
            UnitTypeDef type = deps.unitTypes[mode.typeIndex];
            bool inRange = mode.refusal != "placement" || PlayFeel.InBuildRange(LatestSnapshot(), deps.viewer.Value, deps.unitTypes, mode.tile.x, mode.tile.y, mode.footprint);
            string reason = PlayFeel.PlacementReason(mode.refusal, IsOnSeep(type), inRange);
            if (reason == null) return;
            Still();
            double width = 18 + 7.5 * reason.Length, x = hoverX + 20, y = hoverY + 24;
            GlassPanel(x, y, width, 24, null, false);
            AddRect(x + 1, y + 5, 2, 14, RED);
            AddText(x + 9, y, width - 12, 24, INK, reason, FONT_HUD, true, HudAlign.MiddleLeft, false);
        }

        /// The refusal the tip shows now, or null: for the tests.
        public string PlacementTipText()
        {
            Mode mode = deps.controller == null ? null : deps.controller.mode;
            if (mode == null || mode.kind != "place" || mode.tile == null) return null;
            bool inRange = mode.refusal != "placement" || PlayFeel.InBuildRange(LatestSnapshot(), deps.viewer.Value, deps.unitTypes, mode.tile.x, mode.tile.y, mode.footprint);
            return PlayFeel.PlacementReason(mode.refusal, IsOnSeep(deps.unitTypes[mode.typeIndex]), inRange);
        }

        private static bool IsOnSeep(UnitTypeDef type)
        {
            return type.structure != null && type.structure.income != null && type.structure.income.onSeep;
        }

        private readonly Dictionary<long, int> stillSince = new Dictionary<long, int>();
        private int parkTicks = -1;

        /// Over each own unit that gives power only while parked: "PWR" in mint while it supplies, "..." in amber while
        /// it settles, "OFF" in grey while it moves. The park time is the longest of the factions (only one has it).
        private void PowerBadges(double screenWidth)
        {
            if (parkTicks < 0)
            {
                parkTicks = 0;
                foreach (Rts.Data.FactionData f in Rts.Data.MatchDataModule.MATCH_FACTIONS) parkTicks = Js.Max(parkTicks, f.mechanisms.powerParkTicks);
            }
            Snapshot snapshot = LatestSnapshot();
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] != deps.viewer.Value) continue;
                UnitTypeDef type = deps.unitTypes[snapshot.typeIndex[row]];
                if (type.structure != null || (type.power ?? 0) <= 0) continue;
                long key = ((long)snapshot.id[row] << 32) | snapshot.serial[row];
                int since;
                if (snapshot.state[row] == ConstantsModule.STATE_MOVING || !stillSince.TryGetValue(key, out since)) stillSince[key] = since = snapshot.tick;
                bool moving = snapshot.state[row] == ConstantsModule.STATE_MOVING;
                bool supplying = !moving && snapshot.tick - since >= parkTicks;
                double wx = ConvertModule.ToWorld(snapshot.x[row]), wz = ConvertModule.ToWorld(snapshot.y[row]);
                ScreenPoint p = deps.projector.Project(wx, deps.projector.HeightAt(wx, wz) + 2.8, wz);
                if (p == null || p.x < -30 || p.x > screenWidth + 30 || p.y < -30 || p.y > InputFrame.CLIENT_HEIGHT + 30) continue;
                uint colour = supplying ? MINT : moving ? INK_FAINT : ACCENT;
                AddSkin(p.x - 15, p.y - 8, 30, 16, 0x0E0F10C8, HudSkin.Chip);
                AddText(p.x - 15, p.y - 8, 30, 16, colour, supplying ? "PWR" : moving ? "OFF" : "...", FONT_TINY, true, HudAlign.MiddleCenter, false);
            }
        }
    }
}
