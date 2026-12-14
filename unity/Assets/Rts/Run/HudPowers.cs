// The rank power parts of the match HUD (hand-written; milestone-1 section 3.4): under the top bar on the left, the
// rank panel (rank, merit towards the next rank, unspent command points), the active boosts, and the four power
// buttons of the viewer's faction with their state, cooldown sweep, hotkey F5-F8 and a tooltip. A click or the hotkey
// buys a power that says "buy" and uses one that says "ready". A cast of the viewer shows in the event feed. The
// rules come from Rts.Play.HudModelModule and the Controller; this file only lays out.
using System.Collections.Generic;
using System.Globalization;
using Rts.Play;
using Rts.Sim;
using static Rts.Play.JsNumber;
using static Rts.Run.HudStyle;

namespace Rts.Run
{
    public sealed partial class Hud
    {
        public const string ALERT_POWER_USED = "power-used";
        private const string ACTION_POWER = "power";
        private const string KEY_POWER = "power:";
        private const string KEY_PANEL_POWERS = "panel-powers";
        private const double POWER_WIDTH_ = 236, RANK_HEIGHT = 58, POWER_ROW = 42, POWER_GAP = 6, BOOST_HEIGHT = 24, POWER_TIP_WIDTH = 280;
        /// The names of the BOOST_* stats, by index.
        public static readonly string[] BOOST_NAMES = { "Speed", "Reach", "Production", "Harvest", "Raid", "Survey" };

        private RankPanel rankPanel;
        private List<PowerButton> powerButtons = new List<PowerButton>();
        private string boostText = "";
        private int[] lastPowerStates;
        private int powerSeenTick = -1;

        /// The rank panel, the buttons and the boosts of the viewer; a cast of the viewer as an event.
        private void RefreshPowers(Snapshot snapshot)
        {
            if (deps.viewer == null) return;
            int viewer = deps.viewer.Value;
            rankPanel = HudModelModule.RankPanel_(snapshot, viewer);
            powerButtons = HudModelModule.PowerButtons(snapshot, viewer);
            boostText = BoostText(snapshot.boosts, viewer);
            if (snapshot.tick == powerSeenTick || snapshot.powers == null) return;
            powerSeenTick = snapshot.tick;
            PowerDef[] defs = Rts.Data.MatchDataModule.MATCH_POWERS;
            foreach (PowerButton button in powerButtons)
            {
                int at = (viewer * defs.Length + button.power) * ProtocolModule.POWER_STATE_FIELDS;
                int cooldown = snapshot.powers[at + 1];
                // A cooldown that went up is a cast.
                if (lastPowerStates != null && lastPowerStates.Length == snapshot.powers.Length && cooldown > lastPowerStates[at + 1])
                {
                    PowerDef def = defs[button.power];
                    string text = def.kind == ConstantsModule.POWER_CREDITS
                        ? button.label + ": +" + def.amount.ToString("N0", CultureInfo.InvariantCulture) + " credits"
                        : button.label + " used";
                    AddEvent(ALERT_POWER_USED, text, GOLD, double.NaN, double.NaN, nowMs);
                }
            }
            lastPowerStates = (int[])snapshot.powers.Clone();
        }

        /// "Speed 12 s · Reach 4 s", or "" when no boost of the player runs.
        public static string BoostText(int[] boosts, int player)
        {
            if (boosts == null) return "";
            string text = "";
            for (int stat = 0; stat < ConstantsModule.BOOST_STATS; stat++)
            {
                int at = player * ConstantsModule.BOOST_STATS + stat;
                if (at >= boosts.Length || boosts[at] <= 0) continue;
                int seconds = (boosts[at] + ConstantsModule.TICKS_PER_SECOND - 1) / ConstantsModule.TICKS_PER_SECOND;
                text += (text.Length > 0 ? " · " : "") + BOOST_NAMES[stat] + " " + seconds.ToString(CultureInfo.InvariantCulture) + " s";
            }
            return text;
        }

        /// The right word for a button's state.
        public static string PowerStateText(PowerButton button)
        {
            switch (button.state)
            {
                case "ready": return "Ready";
                case "cooldown": return (button.seconds / 60).ToString(CultureInfo.InvariantCulture) + ":" + (button.seconds % 60).ToString(CultureInfo.InvariantCulture).PadLeft(2, '0');
                case "buy": return "Buy: 1 point";
                case "rank": return "Rank " + button.rank.ToString(CultureInfo.InvariantCulture);
                case "points": return "No point";
                default: throw new SimException("match HUD: unknown power state " + button.state);
            }
        }

        private void LayOutPowers()
        {
            if (deps.viewer == null || rankPanel == null || powerButtons.Count == 0) return;
            Still();
            double x = EDGE, y = TOP_Y + TOP_HEIGHT + 14;
            // The rank panel.
            GlassPanel(x, y, POWER_WIDTH_, RANK_HEIGHT, null, true);
            AddText(x + 12, y + 6, 120, 20, INK_DIM, "RANK", FONT_LABEL, true, HudAlign.MiddleLeft, false);
            AddText(x + 52, y + 4, 100, 24, INK, rankPanel.rank.ToString(CultureInfo.InvariantCulture) + " / " + rankPanel.topRank.ToString(CultureInfo.InvariantCulture), FONT_VALUE, true, HudAlign.MiddleLeft, false);
            string points = rankPanel.points == 1 ? "1 point" : rankPanel.points.ToString(CultureInfo.InvariantCulture) + " points";
            AddText(x + POWER_WIDTH_ - 112, y + 4, 100, 24, rankPanel.points > 0 ? ACCENT_TEXT : INK_FAINT, points, FONT_VALUE, true, HudAlign.MiddleRight, false);
            int[] merits = Rts.Data.MatchDataModule.MATCH_DATA.rankMerit;
            int from = merits[Js.Max(0, Js.Min(merits.Length - 1, rankPanel.rank - 1))];
            double share = rankPanel.nextMerit == null ? 1 : Max(0, Min(1, (rankPanel.merit - from) / (double)Js.Max(1, rankPanel.nextMerit.Value - from)));
            AddRect(x + 12, y + 34, POWER_WIDTH_ - 24, 4, TRACK);
            AddRect(x + 12, y + 34, (POWER_WIDTH_ - 24) * share, 4, ACCENT);
            string merit = rankPanel.nextMerit == null
                ? "Merit " + rankPanel.merit.ToString(CultureInfo.InvariantCulture) + " · top rank"
                : "Merit " + rankPanel.merit.ToString(CultureInfo.InvariantCulture) + " / " + rankPanel.nextMerit.Value.ToString(CultureInfo.InvariantCulture);
            AddText(x + 12, y + 39, POWER_WIDTH_ - 24, 16, INK_FAINT, merit, FONT_TINY, false, HudAlign.MiddleLeft, false);
            AddRegion(KEY_PANEL_POWERS, null, x, y, POWER_WIDTH_, RANK_HEIGHT);
            y += RANK_HEIGHT + POWER_GAP;
            // The boosts that run.
            if (boostText.Length > 0)
            {
                GlassPanel(x, y, POWER_WIDTH_, BOOST_HEIGHT, null, false);
                AddRect(x + 1, y + 5, 3, BOOST_HEIGHT - 10, MINT);
                AddText(x + 12, y, POWER_WIDTH_ - 20, BOOST_HEIGHT, MINT, boostText, FONT_LABEL, true, HudAlign.MiddleLeft, false);
                y += BOOST_HEIGHT + POWER_GAP;
            }
            // The four buttons.
            int hovered = -1;
            double hoveredY = 0;
            for (int i = 0; i < powerButtons.Count; i++)
            {
                PowerButton b = powerButtons[i];
                bool live = b.state == "ready" || b.state == "buy";
                bool hover = Hovered(x, y, POWER_WIDTH_, POWER_ROW);
                if (hover) { hovered = i; hoveredY = y; }
                double light = HoverOf(KEY_POWER + b.id, hover && live);
                GlassPanel(x, y, POWER_WIDTH_, POWER_ROW, null, false);
                if (light > 0) AddSkin(x, y, POWER_WIDTH_, POWER_ROW, FadeBy(0xFFFFFF14, light), HudSkin.Chip);
                uint stripe = b.state == "ready" ? ACCENT : b.state == "buy" ? MINT : b.state == "cooldown" ? INK_DIM : INK_FAINT;
                AddRect(x + 1, y + 6, 3, POWER_ROW - 12, stripe);
                bool owned = b.state == "ready" || b.state == "cooldown";
                AddText(x + 12, y + 3, POWER_WIDTH_ - 60, 20, owned || b.state == "buy" ? INK : INK_FAINT, b.label, FONT_HUD, true, HudAlign.MiddleLeft, false);
                uint stateColour = b.state == "ready" ? ACCENT_TEXT : b.state == "buy" ? MINT : b.state == "cooldown" ? INK_DIM : INK_FAINT;
                AddText(x + 12, y + 21, POWER_WIDTH_ - 60, 16, stateColour, PowerStateText(b), FONT_SMALL, true, HudAlign.MiddleLeft, false);
                AddText(x + POWER_WIDTH_ - 40, y, 30, POWER_ROW, live ? ACCENT_TEXT : INK_FAINT, b.hotkey, FONT_LABEL, true, HudAlign.MiddleRight, false);
                if (b.state == "cooldown" && b.cooldownSeconds > 0) AddSweep(x, y, POWER_WIDTH_, POWER_ROW, Max(0, Min(1, b.seconds / (double)b.cooldownSeconds)));
                HudRegion region = AddRegion(KEY_POWER + b.id, ACTION_POWER, x, y, POWER_WIDTH_, POWER_ROW);
                region.group = b.power;
                region.enabled = live;
                y += POWER_ROW + POWER_GAP;
            }
            if (hovered >= 0) PowerTip(powerButtons[hovered], x + POWER_WIDTH_ + 10, hoveredY);
            Still();
        }

        /// The tooltip of a power button, right of the buttons: name and hotkey, the effect, the rank, the cooldown, the aim.
        private void PowerTip(PowerButton b, double x, double y)
        {
            int lines = 1 + b.text.Length / 40;
            double height = 44 + lines * 16 + 36;
            GlassPanel(x, y, POWER_TIP_WIDTH, height, null, true);
            AddText(x + 12, y + 8, POWER_TIP_WIDTH - 60, 20, INK, b.label, FONT_VALUE, true, HudAlign.MiddleLeft, false);
            AddText(x + POWER_TIP_WIDTH - 48, y + 8, 36, 20, ACCENT_TEXT, b.hotkey, FONT_VALUE, true, HudAlign.MiddleRight, false);
            AddText(x + 12, y + 34, POWER_TIP_WIDTH - 24, lines * 16 + 4, INK_DIM, b.text, FONT_SMALL, false, HudAlign.UpperLeft, true);
            double ty = y + 40 + lines * 16;
            string aim = b.aim == "none" ? "Acts at once" : b.aim == "units" ? "On the selected units" : b.aim == "known" ? "Left click a point you see or remember" : "Left click any point";
            AddText(x + 12, ty, POWER_TIP_WIDTH - 24, 16, INK_FAINT, "Rank " + b.rank.ToString(CultureInfo.InvariantCulture) + " · cooldown " + b.cooldownSeconds.ToString(CultureInfo.InvariantCulture) + " s · " + aim, FONT_TINY, false, HudAlign.MiddleLeft, false);
            string why = b.state == "buy" ? "Click to buy it with a command point" : b.state == "ready" ? "Click to use it" : b.state == "rank" ? "Needs rank " + b.rank.ToString(CultureInfo.InvariantCulture) : b.state == "points" ? "Needs a command point: earn merit to rank up" : "Cooling down";
            AddText(x + 12, ty + 16, POWER_TIP_WIDTH - 24, 16, b.state == "buy" ? MINT : b.state == "ready" ? ACCENT_TEXT : REASON, why, FONT_TINY, true, HudAlign.MiddleLeft, false);
        }

        /// Buys the power when its button says "buy", uses it when it says "ready".
        private void PressPower(int power)
        {
            Controller controller = RequireController();
            foreach (PowerButton b in powerButtons)
            {
                if (b.power != power) continue;
                if (b.state == "buy") controller.BuyPower(power);
                else if (b.state == "ready") controller.UsePower(power);
            }
        }

        /// F5 to F8: the power button with that hotkey. True when one was pressed.
        private bool PressPowerHotkey(string key)
        {
            if (deps.viewer == null) return false;
            powerButtons = HudModelModule.PowerButtons(LatestSnapshot(), deps.viewer.Value);
            foreach (PowerButton b in powerButtons)
            {
                if (b.hotkey != key) continue;
                PressPower(b.power);
                return true;
            }
            return false;
        }

        private string PowerHint(Mode mode)
        {
            string label = Rts.Data.MatchDataModule.MATCH_DATA.powerNames[mode.power];
            return label + ": left click " + (mode.known ? "a point you see or a remembered enemy structure" : "a point") + ". Right click or Esc cancels.";
        }
    }
}
