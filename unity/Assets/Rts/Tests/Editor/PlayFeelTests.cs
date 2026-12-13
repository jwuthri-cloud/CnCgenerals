// The small rules of the play feel (Rts.Run.PlayFeel, AlertGate, Hud.AlertGapMs): the order of Esc, the screen-edge
// pan in a window, the reasons of a refused placement and the rate limit of the alerts.
using NUnit.Framework;
using Rts.Run;

namespace Rts.Tests
{
    public sealed class PlayFeelTests
    {
        [Test]
        public void EscCancelsThenDeselectsThenPauses()
        {
            Assert.IsFalse(PlayFeel.EscOpensPause("place", "structure"), "placing: Esc cancels the placing first");
            Assert.IsFalse(PlayFeel.EscOpensPause("target", "structure"), "targeting: Esc cancels the targeting first");
            Assert.IsFalse(PlayFeel.EscOpensPause("attackMove", "units"), "attack move: Esc cancels it first");
            Assert.IsFalse(PlayFeel.EscOpensPause("idle", "units"), "units selected: Esc clears the selection first");
            Assert.IsFalse(PlayFeel.EscOpensPause("idle", "structure"), "a structure selected: Esc clears the selection first");
            Assert.IsTrue(PlayFeel.EscOpensPause("idle", "none"), "nothing to cancel: Esc opens the pause menu");
        }

        [Test]
        public void EdgePansInAWindowWhenOnAndNotOverTheHud()
        {
            // A 1280 x 720 window: the edge band is the same 12 client units as in full screen.
            PanInput left = PlayFeel.EdgePan(true, true, false, 3, 360, 1280, 720);
            Assert.AreEqual(-1, left.across, "left edge");
            PanInput corner = PlayFeel.EdgePan(true, true, false, 1279, 719, 1280, 720);
            Assert.AreEqual(1, corner.across, "bottom right corner, across");
            Assert.AreEqual(-1, corner.ahead, "bottom right corner, ahead");
            Assert.AreEqual(0, PlayFeel.EdgePan(false, true, false, 3, 360, 1280, 720).across, "setting off");
            Assert.AreEqual(0, PlayFeel.EdgePan(true, false, false, 3, 360, 1280, 720).across, "pointer outside the view");
            Assert.AreEqual(0, PlayFeel.EdgePan(true, true, true, 3, 360, 1280, 720).across, "over a HUD panel");
            Assert.AreEqual(0, PlayFeel.EdgePan(true, true, false, 640, 360, 1280, 720).across, "middle of the view");
        }

        [Test]
        public void PlacementRefusalsHaveReasons()
        {
            Assert.IsNull(PlayFeel.PlacementReason(null, false, true), "allowed");
            Assert.IsNull(PlayFeel.PlacementReason("pending", false, true), "not answered yet");
            Assert.AreEqual("Out of build range", PlayFeel.PlacementReason("placement", false, false));
            Assert.AreEqual("Out of build range", PlayFeel.PlacementReason("placement", true, false), "range first, also for a seep building");
            Assert.AreEqual("Blocked", PlayFeel.PlacementReason("placement", false, true));
            Assert.AreEqual("Must sit on a free oil seep", PlayFeel.PlacementReason("placement", true, true));
            Assert.AreEqual("Not enough credits", PlayFeel.PlacementReason("credits", false, true));
            Assert.AreEqual("Needs another building first", PlayFeel.PlacementReason("requires", false, true));
            Assert.AreEqual("Only one superweapon at a time", PlayFeel.PlacementReason("limit", false, true));
        }

        [Test]
        public void AlertsOfAKeyAreRateLimited()
        {
            AlertGate gate = new AlertGate();
            double gap = Hud.AlertGapMs(Hud.ALERT_UNIT_LOST);
            Assert.Greater(gap, 0, "unit lost has a gap");
            int shown = 0;
            // A big fight: a unit lost every 100 ms for 10 s.
            for (int t = 0; t < 10000; t += 100) if (gate.Allow(Hud.ALERT_UNIT_LOST, t, gap)) shown++;
            Assert.AreEqual((int)System.Math.Ceiling(10000 / gap), shown, "one unit-lost alert per gap");
            Assert.IsTrue(gate.Allow(Hud.ALERT_RESEARCH_COMPLETE, 9900, Hud.AlertGapMs(Hud.ALERT_RESEARCH_COMPLETE)), "another key is not held back");
            Assert.IsTrue(gate.Allow(Hud.ALERT_UNIT_LOST, 9900 + gap, gap), "the key shows again after the gap");
        }
    }
}
