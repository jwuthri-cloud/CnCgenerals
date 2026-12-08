// The test of the group "script" (docs/unity/unity-layer.md, section 7.7): ScriptedPerson plays a person's match
// through MatchApp with a test clock, twice. Each run must pass every step within ScriptedPerson.MAX_FRAMES frames,
// and the two runs must give the same replay: MatchApp is deterministic with a test clock.
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using Rts.Play;
using Rts.Run;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class RunScriptTest
    {
        private const double CLIENT_WIDTH = 1920;
        private static readonly string[] STEP_NAMES = { "start", "box", "move", "build-button", "build-ground", "build-click", "select-hq", "train", "end" };

        public static void Run(string root, Report report)
        {
            CheckConstants(report);
            CheckConfig(report);
            CheckClientWidth(report);

            MatchConfig config = ScriptedPerson.Config();
            MapFileBytes files = ReadMapFiles(root, config.mapName);
            CheckDriverOrder(files, report);
            ScriptRun first = Play(files, report, "script run 1");
            ScriptRun second = Play(files, report, "script run 2");
            if (first.replay == null || second.replay == null) return;

            report.Check(first.replay.finalHash == second.replay.finalHash, "script: same final hash",
                Lines.N(first.replay.finalHash) + " / " + Lines.N(second.replay.finalHash));
            report.Check(first.replay.endTick == second.replay.endTick, "script: same end tick",
                Lines.N(first.replay.endTick) + " / " + Lines.N(second.replay.endTick));
            string firstCommands = CommandsText(first.replay);
            string secondCommands = CommandsText(second.replay);
            report.Check(firstCommands == secondCommands, "script: same commands", firstCommands + " / " + secondCommands);
            string firstLog = string.Join("; ", first.log);
            string secondLog = string.Join("; ", second.log);
            report.Check(firstLog == secondLog, "script: same step frames and ticks", firstLog + " / " + secondLog);
        }

        /// The values of the public constants, as the contract and the play-mode test use them.
        private static void CheckConstants(Report report)
        {
            report.Check(ScriptedPerson.FRAME_MS == 25, "script: FRAME_MS", Lines.R(ScriptedPerson.FRAME_MS));
            report.Check(ScriptedPerson.MAX_FRAMES == 2400, "script: MAX_FRAMES", Lines.N(ScriptedPerson.MAX_FRAMES));
            string ticks = string.Join(",", ScriptedPerson.PICTURE_TICKS);
            report.Check(ticks == "0,300,900", "script: PICTURE_TICKS", ticks);
        }

        /// Config(): seed 4 on spike-crossing, a person at speed 4, fog on by the default rule.
        private static void CheckConfig(Report report)
        {
            MatchConfig config = ScriptedPerson.Config();
            string text = "seed=" + Lines.N(config.seed) + " map=" + config.mapName + " watch=" + Lines.B(config.watch)
                + " speed=" + Lines.N(config.speed) + " fog=" + Lines.B(config.fog)
                + " viewer=" + PlayerText(config.viewer) + " sightViewer=" + PlayerText(config.sightViewer);
            report.Check(text == "seed=4 map=spike-crossing watch=false speed=4 fog=true viewer=0 sightViewer=0", "script: Config()", text);
        }

        /// The constructor takes a finite width above 0 only.
        private static void CheckClientWidth(Report report)
        {
            double[] bad = { 0, -1, double.NaN, double.PositiveInfinity };
            foreach (double width in bad)
            {
                bool threw = false;
                try
                {
                    new ScriptedPerson(width);
                }
                catch (SimException)
                {
                    threw = true;
                }
                report.Check(threw, "script: new ScriptedPerson(" + width.ToString(CultureInfo.InvariantCulture) + ") throws", "no exception");
            }
        }

        /// The script fails at once when the driver skips Observe, or observes another frame than the one of the last
        /// Next. The expected texts follow from the rules of ScriptedPerson: both faults happen in the step "start".
        private static void CheckDriverOrder(MapFileBytes files, Report report)
        {
            TestClock clock = new TestClock();
            MatchApp app = new MatchApp(ScriptedPerson.Config(), files, CLIENT_WIDTH, clock.Read);
            ScriptedPerson script = new ScriptedPerson(CLIENT_WIDTH);
            report.Check(script.step == "start" && !script.done && script.failure == null && script.log.Count == 0,
                "script: a new script", "step=" + script.step + " done=" + Lines.B(script.done) + " failure=" + (script.failure ?? "null")
                + " log=" + script.log.Count);
            FrameOutput output = app.Frame(script.Next(app, null), clock.now);
            script.Next(app, output);
            Expect(report, "script: Next without Observe of the frame before", script.failure,
                "start: Observe after every frame / frame 0 was not observed");

            clock = new TestClock();
            app = new MatchApp(ScriptedPerson.Config(), files, CLIENT_WIDTH, clock.Read);
            script = new ScriptedPerson(CLIENT_WIDTH);
            InputFrame input = script.Next(app, null);
            output = app.Frame(input, clock.now);
            script.Observe(app, output);
            clock.now = ScriptedPerson.FRAME_MS;
            output = app.Frame(input, clock.now);
            script.Observe(app, output);
            Expect(report, "script: Observe of a frame without Next", script.failure,
                "start: the output of frame 0 (the frame of the last input) / frame 1");
        }

        private static void Expect(Report report, string name, string seen, string expected)
        {
            report.Check(seen == expected, name, (seen ?? "null") + " / expected " + expected);
        }

        /// One run: frame f at f * FRAME_MS on a clock that changes only between frames.
        private static ScriptRun Play(MapFileBytes files, Report report, string name)
        {
            TestClock clock = new TestClock();
            MatchApp app = new MatchApp(ScriptedPerson.Config(), files, CLIENT_WIDTH, clock.Read);
            ScriptedPerson script = new ScriptedPerson(CLIENT_WIDTH);
            FrameOutput previous = null;
            for (int f = 0; f < ScriptedPerson.MAX_FRAMES; f++)
            {
                clock.now = f * ScriptedPerson.FRAME_MS;
                InputFrame input = script.Next(app, previous);
                if (f == 0) CheckFirstInput(report, name, input);
                FrameOutput output = app.Frame(input, clock.now);
                script.Observe(app, output);
                previous = output;
                if (script.done || script.failure != null) break;
            }

            ScriptRun run = new ScriptRun { log = script.log };
            string detail = (script.failure ?? "not done") + "; steps: " + string.Join("; ", script.log);
            report.Check(script.done && script.failure == null, name + ": every step", detail);
            if (!script.done)
            {
                report.WriteArtifact(name.Replace(' ', '-') + ".txt", name + "\n" + detail + "\n");
                return run;
            }
            report.Note(name + ": " + string.Join("; ", script.log));
            report.Check(StepsText(script.log) == string.Join(",", STEP_NAMES), name + ": one log line per step, in order", string.Join("; ", script.log));
            run.replay = app.Replay();
            return run;
        }

        /// The first input: focused, the script's screen, the pointer not yet in the window, no button, no key.
        private static void CheckFirstInput(Report report, string name, InputFrame input)
        {
            bool ok = input.focused && !input.fullScreen && input.clientWidth == CLIENT_WIDTH && input.clientHeight == InputFrame.CLIENT_HEIGHT
                && !input.pointerInside && !input.left.held && !input.left.pressed && !input.left.released
                && !input.right.held && !input.right.pressed && !input.right.released && input.wheelPixels == 0
                && input.keysHeldCount == 0 && input.keysPressedCount == 0;
            report.Check(ok, name + ": first input", "focused=" + Lines.B(input.focused) + " clientWidth=" + Lines.R(input.clientWidth)
                + " clientHeight=" + Lines.R(input.clientHeight) + " pointerInside=" + Lines.B(input.pointerInside));
        }

        /// The step names of the log lines "<step> frame <f> tick <t>", comma-separated.
        private static string StepsText(List<string> log)
        {
            List<string> names = new List<string>();
            foreach (string line in log)
            {
                int space = line.IndexOf(' ');
                names.Add(space < 0 ? line : line.Substring(0, space));
            }
            return string.Join(",", names);
        }

        private static string CommandsText(ReplayFile replay)
        {
            List<string> lines = new List<string>();
            foreach (Command command in replay.commands) lines.Add(Lines.CommandText(command));
            return string.Join("; ", lines);
        }

        private static string PlayerText(int? player)
        {
            return player == null ? "null" : Lines.N(player.Value);
        }

        private static MapFileBytes ReadMapFiles(string root, string mapName)
        {
            string folder = Path.Combine(root, "maps", mapName);
            return new MapFileBytes
            {
                mapJson = File.ReadAllBytes(Path.Combine(folder, "map.json")),
                heightPng = File.ReadAllBytes(Path.Combine(folder, "height.png")),
                blendPng = File.ReadAllBytes(Path.Combine(folder, "blend.png")),
                entitiesJson = File.ReadAllBytes(Path.Combine(folder, "entities.json")),
            };
        }

        /// The clock of MatchApp: the test sets `now` before each frame; reading it does not advance it.
        private sealed class TestClock
        {
            public double now;

            public double Read()
            {
                return now;
            }
        }

        private sealed class ScriptRun
        {
            public List<string> log;
            public ReplayFile replay; // null when the run did not pass every step
        }
    }
}
