// The frame-time harness of the match (explicit: the test round does not run it).
//
// A watched match of seed 4 on Spike Crossing, drawn to a 1920 x 1080 target with the real clock, as the watched
// test of PlayMatchTests. It runs at speed 8 to WARM_TICKS (a mid-game state), then measures MEASURE_SECONDS
// at speed 1, at speed 4 and at the highest speed. Per phase: median and 95th-percentile frame time, frames per second,
// the bytes the GC allocated per frame ("GC Allocated In Frame"), and the ticks run.
// It writes unity/Report/play/perf.txt. Run it alone:
//   Unity -batchmode -projectPath unity -runTests -testPlatform PlayMode -testFilter Rts.Tests.Play.PerfTests
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using NUnit.Framework;
using Rts.Game;
using Rts.Play;
using Rts.Run;
using Unity.Profiling;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.TestTools;

namespace Rts.Tests.Play
{
    [TestFixture, Explicit("frame-time harness; run it alone")]
    public sealed class PerfTests
    {
        private const int WARM_TICKS = 1500;
        private const double MEASURE_SECONDS = 12;
        private const int WARM_MAX_FRAMES = 20000;

        private GameObject root;
        private RenderTexture target;

        [UnityTearDown]
        public IEnumerator Clean()
        {
            if (root != null) UnityEngine.Object.Destroy(root);
            yield return null;
            if (target != null) { target.Release(); UnityEngine.Object.Destroy(target); }
        }

        [UnityTest, Timeout(900000)]
        public IEnumerator WatchedMatchFrameTimes()
        {
            RenderTextureDescriptor descriptor = new RenderTextureDescriptor(PlayMatchTests.WIDTH, PlayMatchTests.HEIGHT, RenderTextureFormat.ARGB32, 24, 1, RenderTextureReadWrite.Default);
            descriptor.graphicsFormat = GraphicsFormat.R8G8B8A8_SRGB;
            descriptor.msaaSamples = 4;
            target = new RenderTexture(descriptor);
            target.Create();
            root = new GameObject("PerfTests");
            MatchBoot boot = root.AddComponent<MatchBoot>();
            InputFrame frame = new InputFrame();
            boot.options = new MatchBootOptions
            {
                config = MatchConfig.Create(PlayMatchTests.WATCH_SEED, PlayMatchTests.MAP, true, ProtocolModule.SPEED_MAX, null),
                target = target,
                input = (app, last) => { frame.Clear(); frame.SetScreen(PlayMatchTests.WIDTH, PlayMatchTests.HEIGHT); return frame; },
            };
            for (int i = 0; i < 600 && boot.lastOutput == null; i++) yield return null;
            Assert.IsNotNull(boot.app, "the match did not start: " + boot.startError);
            // Warm up at 8x, not at the highest speed: a sim on its own thread would run far past WARM_TICKS between
            // two frames, and the phases would start in different states.
            SetSpeed(boot.app, 8);

            for (int i = 0; i < WARM_MAX_FRAMES && boot.app != null && boot.app.view.latest.tick < WARM_TICKS; i++) yield return null;
            Assert.IsNotNull(boot.app, "the match stopped while warming up");

            StringBuilder report = new StringBuilder();
            report.Append("phase | frames | median ms | p95 ms | fps (median) | GC KB/frame | ticks | ticks/s | end tick\n");
            foreach (int speed in new[] { 1, 4, ProtocolModule.SPEED_MAX })
            {
                SetSpeed(boot.app, speed);
                for (int i = 0; i < (speed == ProtocolModule.SPEED_MAX ? 3 : 30); i++) yield return null; // settle
                List<double> ms = new List<double>();
                double gcBytes = 0;
                int startTick = boot.app.view.latest.tick;
                ProfilerRecorder gcRecorder = ProfilerRecorder.StartNew(ProfilerCategory.Memory, "GC Allocated In Frame");
                double startS = Time.realtimeSinceStartupAsDouble;
                double lastS = startS;
                while (Time.realtimeSinceStartupAsDouble - startS < MEASURE_SECONDS && boot.app != null && !boot.app.view.latest.over)
                {
                    yield return null;
                    double nowS = Time.realtimeSinceStartupAsDouble;
                    ms.Add((nowS - lastS) * 1000);
                    lastS = nowS;
                    if (gcRecorder.Valid) gcBytes += gcRecorder.LastValue;
                }
                gcRecorder.Dispose();
                Assert.IsNotNull(boot.app, "the match stopped while measuring");
                ms.Sort();
                int n = Math.Max(1, ms.Count);
                double median = ms.Count == 0 ? 0 : ms[ms.Count / 2];
                double p95 = ms.Count == 0 ? 0 : ms[Math.Min(ms.Count - 1, (int)Math.Ceiling(ms.Count * 0.95) - 1)];
                int ticks = boot.app.view.latest.tick - startTick;
                double seconds = Time.realtimeSinceStartupAsDouble - startS;
                report.Append(string.Format(CultureInfo.InvariantCulture, "{0} | {1} | {2:F1} | {3:F1} | {4:F1} | {5:F1} | {6} | {7:F0} | {8}{9}\n",
                    speed == ProtocolModule.SPEED_MAX ? "max" : speed + "x", ms.Count, median, p95, median > 0 ? 1000 / median : 0,
                    gcBytes / n / 1024, ticks, ticks / seconds, boot.app.view.latest.tick, boot.app.view.latest.over ? " (over)" : ""));
            }
            string folder = Path.Combine(Path.GetDirectoryName(Application.dataPath), "Report", "play");
            Directory.CreateDirectory(folder);
            File.WriteAllText(Path.Combine(folder, "perf.txt"), report.ToString());
            Debug.Log("PerfTests:\n" + report);
        }

        /// MatchApp.SetSpeed is the HUD's setter (private): the view's speed, then the runner's.
        private static void SetSpeed(MatchApp app, int speed)
        {
            typeof(MatchApp).GetMethod("SetSpeed", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)
                .Invoke(app, new object[] { speed });
        }
    }
}
