// The play feel in a real match: the placement ghost with the build range and the reason of a refusal at the pointer,
// the alert feed of a fight, and the smoke of a damaged structure. A person who does nothing plays seed 1 until the
// computer player's attack has hurt a structure.
// Writes placement-ghost.png, alert-feed.png and damaged-structure.png to unity/Report/play/ (pictures for a person,
// not checked by the round).
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using Rts.Game;
using Rts.Play;
using Rts.Run;
using Rts.Sim;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.TestTools;

namespace Rts.Tests.Play
{
    [TestFixture]
    public sealed class PlayFeelTests
    {
        private const int WIDTH = 1920, HEIGHT = 1080;
        private const string MAP = "spike-crossing";
        private const int MAX_FRAMES = 20000;

        private RenderTexture target;
        private GameObject current;

        [SetUp]
        public void Prepare()
        {
            RenderTextureDescriptor descriptor = new RenderTextureDescriptor(WIDTH, HEIGHT, RenderTextureFormat.ARGB32, 24, 1, RenderTextureReadWrite.Default);
            descriptor.graphicsFormat = GraphicsFormat.R8G8B8A8_SRGB;
            descriptor.msaaSamples = 4;
            target = new RenderTexture(descriptor);
            if (!target.Create()) throw new InvalidOperationException("PlayFeelTests: no render target of " + WIDTH + " x " + HEIGHT);
            GameFlow.target = target;
            GameFlow.load = path => { };
        }

        [UnityTearDown]
        public IEnumerator Clean()
        {
            if (current != null) UnityEngine.Object.Destroy(current);
            current = null;
            GameFlow.target = null;
            GameFlow.next = null;
            GameFlow.load = path => UnityEngine.SceneManagement.SceneManager.LoadScene(path);
            yield return null;
            yield return null;
            target.Release();
            UnityEngine.Object.Destroy(target);
        }

        [UnityTest, Timeout(900000)]
        public IEnumerator PlacementAlertsAndSmoke()
        {
            double clock = 0, step = 33;
            InputFrame frame = new InputFrame();
            double pointerX = -1, pointerY = -1;
            GameFlow.next = MatchConfig.Create(1, MAP, false, 4, null);
            current = GameFlow.MakeMatch();
            MatchBoot boot = current.GetComponent<MatchBoot>();
            boot.options.clockMs = () => clock;
            boot.options.input = (app, last) =>
            {
                clock += step;
                frame.Clear();
                frame.focused = true;
                frame.SetScreen(WIDTH, HEIGHT);
                if (pointerX >= 0)
                {
                    frame.pointerX = pointerX;
                    frame.pointerY = pointerY;
                    frame.pointerInside = true;
                }
                return frame;
            };
            for (int i = 0; i < 600 && (boot.lastOutput == null || boot.lastOutput.tick < 30); i++) yield return null;
            if (boot.lastOutput == null) Assert.Fail("the match did not start: " + boot.startError);
            MatchApp match = boot.app;
            Hud hud = match.hud;
            List<string> alerts = new List<string>();
            List<double> alertTimes = new List<double>();
            hud.alerted = key => { alerts.Add(key); alertTimes.Add(clock); };

            // 1. Placing out of range: a structure 20 tiles from the headquarters, towards the middle of the map.
            Snapshot snapshot = match.view.latest;
            int hq = -1;
            for (int row = 0; row < snapshot.count && hq < 0; row++)
            {
                if (snapshot.owner[row] == MatchConfig.HUMAN_PLAYER && match.unitTypes[snapshot.typeIndex[row]].structure != null) hq = row;
            }
            Assert.GreaterOrEqual(hq, 0, "no own structure");
            double hx = ConvertModule.ToWorld(snapshot.x[hq]), hz = ConvertModule.ToWorld(snapshot.y[hq]);
            double dx = match.map.width / 2.0 - hx, dz = match.map.height / 2.0 - hz, length = Math.Sqrt(dx * dx + dz * dz);
            double tx = hx + 20 * dx / length, tz = hz + 20 * dz / length;
            int build = -1;
            foreach (ButtonState button in HudModelModule.ShownBuildButtons(snapshot, MatchConfig.HUMAN_PLAYER, match.unitTypes, "none", -1))
            {
                if (button.enabled) { build = button.typeIndex; break; }
            }
            Assert.GreaterOrEqual(build, 0, "no build button is enabled at the start");
            match.camera.LookAt((hx + tx) / 2, (hz + tz) / 2);
            match.controller.StartPlacing(build);
            for (int i = 0; i < 40; i++)
            {
                ScreenPoint at = match.camera.Project(tx, match.ground.HeightAt(tx, tz), tz);
                pointerX = at.x;
                pointerY = at.y;
                yield return null;
            }
            Assert.AreEqual("place", match.controller.mode.kind, "not placing");
            Assert.AreEqual("Out of build range", hud.PlacementTipText(), "the reason at the pointer; refusal " + match.controller.mode.refusal);
            Picture(boot.matchCamera, "placement-ghost.png");
            pointerX = -1;
            match.controller.Cancel();
            Assert.AreEqual("idle", match.controller.mode.kind, "cancel leaves the placing");
            // A few units from the headquarters, so the fight brings "ready" and "lost" alerts too.
            match.controller.LeftClick(new Hit { kind = "entity", row = hq }, false);
            foreach (ButtonState button in HudModelModule.TrainButtons(snapshot, MatchConfig.HUMAN_PLAYER, match.unitTypes, 80, hq))
            {
                if (!button.enabled) continue;
                for (int k = 0; k < 3; k++) match.controller.Train(button.typeIndex);
                break;
            }

            // 2. Fast forward until the attack has made alerts and hurt an own structure below half its health.
            step = 1000;
            int hurt = -1;
            bool feedTaken = false;
            for (int i = 0; i < MAX_FRAMES && hurt < 0; i++)
            {
                yield return null;
                if (boot.lastOutput.result != null) Assert.Fail("the match ended before a structure was hurt below half");
                hurt = HurtStructure(match);
                int recent = 0;
                foreach (double t in alertTimes) if (clock - t < 5500) recent++;
                if (feedTaken || recent < 3) continue;
                // Three alerts show (each shows for 6 s of the clock): slow down and take the feed.
                step = 33;
                for (int k = 0; k < 10; k++) yield return null;
                Picture(boot.matchCamera, "alert-feed.png");
                feedTaken = true;
                step = 1000;
            }
            Assert.GreaterOrEqual(hurt, 0, "no own structure under half health");

            // 3. Slow down and take a close look at the smoke (and the feed, if three alerts never showed at once).
            step = 33;
            for (int i = 0; i < 10; i++) yield return null;
            if (!feedTaken) Picture(boot.matchCamera, "alert-feed.png");
            snapshot = match.view.latest;
            hurt = HurtStructure(match);
            if (hurt >= 0)
            {
                match.camera.LookAt(ConvertModule.ToWorld(snapshot.x[hurt]), ConvertModule.ToWorld(snapshot.y[hurt]));
                for (int z = 0; z < 4; z++) match.camera.Zoom(-120);
            }
            for (int i = 0; i < 60; i++) yield return null;
            Picture(boot.matchCamera, "damaged-structure.png");

            System.Text.StringBuilder log = new System.Text.StringBuilder("[playfeel] feed picture " + (feedTaken ? "in the fight" : "at the end") + "; alerts:");
            for (int i = 0; i < alerts.Count; i++) log.Append(' ').Append(alerts[i]).Append('@').Append(alertTimes[i]);
            Debug.Log(log.ToString());
            Assert.IsTrue(alerts.Contains(Hud.ALERT_BASE_UNDER_ATTACK) || alerts.Contains(Hud.ALERT_UNITS_UNDER_ATTACK), "no under-attack alert: " + string.Join(",", alerts));
            // The rate limit: never two unit-lost alerts within its gap.
            double gap = Hud.AlertGapMs(Hud.ALERT_UNIT_LOST), lastLost = double.NegativeInfinity;
            for (int i = 0; i < alerts.Count; i++)
            {
                if (alerts[i] != Hud.ALERT_UNIT_LOST) continue;
                Assert.GreaterOrEqual(alertTimes[i] - lastLost, gap, "two unit-lost alerts within the gap");
                lastLost = alertTimes[i];
            }
        }

        /// An own complete structure under half its health, or -1.
        private static int HurtStructure(MatchApp match)
        {
            Snapshot s = match.view.latest;
            for (int row = 0; row < s.count; row++)
            {
                UnitTypeDef type = match.unitTypes[s.typeIndex[row]];
                if (s.owner[row] != MatchConfig.HUMAN_PLAYER || type.structure == null || s.constructionLeft[row] > 0) continue;
                if (s.hp[row] * 2 < HudModelModule.MaxHpOf(s, row, type)) return row;
            }
            return -1;
        }

        private static void Picture(Camera camera, string file)
        {
            string folder = Path.Combine(Path.GetDirectoryName(Application.dataPath), "Report", "play");
            FrameCapture.WritePng(camera, WIDTH, HEIGHT, Path.Combine(folder, file));
        }
    }
}
