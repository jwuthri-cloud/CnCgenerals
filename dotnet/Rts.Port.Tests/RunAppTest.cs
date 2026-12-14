// The test of the part "app" (docs/unity/unity-layer.md, section 7.7). It plays matches through MatchApp with a
// test clock and checks:
//   W  a watched match of seed 4 at the highest speed to its end, then "Play again";
//   P  the start hold, the pause key and a speed button of a person's match;
//   R  a change of the client width;
//   E  the error rule: a runner failure, and display errors of the driver with the status they give;
//   S  the step of each frame and the frame times, with uneven gaps between frames;
//   C  the controller's delegates: a selection, one intent and one placement probe in the start hold;
//   U  the small rules: EndText, PartError.Text, the constants of MatchLook and MatchMaterials, the argument checks;
//   F  the form of every FrameOutput of these runs.
// The states after frame 0, at the end of the watched match and of the controller run are compared with
// dotnet/oracle/run/app.txt (tools/port/run-oracles/app.mjs). The expected values of the hand checks come from the
// TypeScript rules or the decisions named at each check, not from this C# code.
using System;
using System.Collections.Generic;
using System.IO;
using Rts.Matches;
using Rts.Play;
using Rts.Run;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class RunAppTest
    {
        private const string KEY = "app";
        private const string MAP = "spike-crossing";
        private const double WIDTH = 1920;
        private const int SEED = 4;
        // Watched match: a frame every 16 ms; the clock moves 0.05 ms per read, so the 12 ms budget of the highest
        // speed runs a few hundred ticks per frame and ends.
        private const double WATCH_FRAME_MS = 16;
        private const double WATCH_MS_PER_READ = 0.05;
        private const int MAX_WATCH_FRAMES = 2000;
        // A person's match: frames of 100 ms from 10 s on, with a clock that stays still between frames.
        private const double PERSON_START_MS = 10000;
        private const double PERSON_FRAME_MS = 100;
        // The watched match of seed 4 (the play layer's match oracle): its end tick, winner and final hash;
        // milestone-1 slice 2 changed it on purpose (the 5 x 5 damage table and target flags; it was winner 0, 7183, 1764136411),
        // and slice 3 again (a watched match plays the oracle pairing, USA against China; it was 12006, 1, 1639972452),
        // and slice 4 again (power grid and defences; it was 7501, 1, 2388238927), and slice 5 again (capture points;
        // it was 16130, 0, 2079118892), and slice 6 again (tech buildings, upgrades and income buildings; it was
        // 12830, 0, 318444209), slice 7 again (veterancy; it was 10168, 1, 1454028605), and slice 10 again
        // (superweapons and the Iraq Forward Post; it was 8987, 1, 1934906261), and slice 8 again
        // (aircraft and anti-air; it was 10900, 1, 1107208871), and slice 11 again (the balance pass; it was
        // 29718, 0, 1625167083), and the AI habits again (it was 48959, 0, 4218450281), and slice 9 (player rank and rank
        // powers; it was 39395, 0, 1746421247): docs/unity/round-log.md.
        private const int WATCH_END_TICK = 18467;
        private const int WATCH_WINNER = 1;
        private const uint WATCH_FINAL_HASH = 1939320688u;
        // The placement probe of the controller run (app.mjs: PLACE_X, PLACE_Z, PLACE_TYPE): a barracks there has its
        // top-left tile at (17, 20), which passes at tick 0; the swapped tile (20, 17) holds a harvester.
        private const double PLACE_X = 18.5;
        private const double PLACE_Z = 21.5;
        private const string PLACE_TYPE = "usa_training_ground";

        public static void Run(string root, Report report)
        {
            MapFileBytes files = ReadMap(root);
            Attempt(report, "app U small rules", () => CheckSmallRules(files, report));

            OracleText oracle = RunTestTools.ReadOracle(root, KEY, report);
            ProducedText produced = new ProducedText();
            SectionOut startWatch = produced.Section("start watch seed=4 speed=max");
            SectionOut startFog = produced.Section("start person seed=4 speed=1 fog=on");
            SectionOut startNoFog = produced.Section("start person seed=4 speed=1 fog=off");
            SectionOut endWatch = produced.Section("end watch seed=4 speed=max");
            SectionOut controllerLines = produced.Section("controller person seed=4 speed=1 fog=on");
            Attempt(report, "app W watched match", () => CheckWatchedMatch(files, report, startWatch, endWatch));
            Attempt(report, "app P start hold, pause key and speed button", () => CheckPauseAndSpeed(files, report, startFog));
            Attempt(report, "app E display error (fog off)", () => CheckDisplayError(files, report, startNoFog));
            Attempt(report, "app R client width", () => CheckResize(files, report));
            Attempt(report, "app E runner failure", () => CheckRunnerFailure(files, report));
            Attempt(report, "app S frame step and frame times", () => CheckFrameStep(files, report));
            Attempt(report, "app C controller delegates", () => CheckController(files, report, controllerLines));
            if (oracle != null) RunTestTools.Compare(report, KEY, oracle, produced);
        }

        // ---------------------------------------------------------------- W

        private static void CheckWatchedMatch(MapFileBytes files, Report report, SectionOut start, SectionOut end)
        {
            MatchConfig config = MatchConfig.Create(SEED, MAP, true, ProtocolModule.SPEED_MAX, null);
            Driver match = new Driver(config, files, "watch", false, WATCH_FRAME_MS, WATCH_FRAME_MS, WATCH_MS_PER_READ);
            try
            {
                FrameOutput output = match.Idle();
                MatchState state = match.app.State();
                StartLines(start, state);
                // play-page.ts:480-484: a spectator looks at the map centre from the radius 95.
                report.Check(output.tick == 0 && state.camera.x == match.app.map.width / 2.0 && state.camera.z == match.app.map.height / 2.0
                    && state.camera.radius == MatchCamera.WATCH_RADIUS,
                    "app W start", "tick " + output.tick + ", camera " + state.camera.x + " " + state.camera.z + " " + state.camera.radius);
                report.Check(state.viewer == null && state.sightViewer == null && state.selectionKind == null && state.mode == null
                    && state.selection.Length == 0 && match.app.controller == null,
                    "app W spectator state", "viewer " + state.viewer + ", selectionKind " + state.selectionKind);
                // play-page.ts:372: a spectator gets every speed.
                string missing = MissingRegions(match.app.hud, "speed:1", "speed:2", "speed:4", "speed:8", "speed:max");
                report.Check(missing.Length == 0, "app W speed buttons of a spectator", "missing: " + missing);

                while (output.result == null && match.frames < MAX_WATCH_FRAMES) output = match.Idle();
                report.Check(output.result != null, "app W the match ends", "no result after " + match.frames + " frames, tick " + output.tick);
                if (output.result == null) return;
                state = match.app.State();
                EndLines(end, state);
                MatchResult result = output.result;
                report.Check(result.ticks == WATCH_END_TICK && result.winner == WATCH_WINNER && result.reason == "elimination" && result.finalHash == WATCH_FINAL_HASH,
                    "app W result", Lines.Result(result));
                report.Check(output.tick == WATCH_END_TICK && output.over && output.status == "DONE: elimination, winner " + WATCH_WINNER && state.status == output.status
                    && match.app.hud.endShown,
                    "app W end", "tick " + output.tick + ", over " + output.over + ", status " + output.status);

                // "Play again" (a press and a release on the button, then two frames without input): exactly one output
                // carries the next match (seed + 1).
                HudRegion again = match.app.hud.FindRegion("play-again");
                report.Check(again != null, "app W play-again button", "the HUD has no region \"play-again\"");
                if (again == null) return;
                double x = again.x + again.width / 2;
                double y = again.y + again.height / 2;
                InputFrame[] inputs = { PointerFrame(WIDTH, x, y, true, false), PointerFrame(WIDTH, x, y, false, true), IdleFrame(WIDTH), IdleFrame(WIDTH) };
                int withNext = 0;
                MatchConfig next = null;
                foreach (InputFrame input in inputs)
                {
                    FrameOutput later = match.Next(input, 0, true);
                    if (later.nextMatch == null) continue;
                    withNext++;
                    next = later.nextMatch;
                }
                report.Check(withNext == 1, "app W one frame with the next match", "frames with nextMatch: " + withNext);
                if (next == null) return;
                report.Check(next.seed == SEED + 1 && next.watch && next.speed == ProtocolModule.SPEED_MAX && !next.fog && next.mapName == MAP,
                    "app W next match", "seed " + next.seed + ", watch " + next.watch + ", speed " + next.speed + ", fog " + next.fog + ", map " + next.mapName);
                report.Check(match.app.State().partsOff.Length == 0, "app W no part is off", string.Join(",", match.app.State().partsOff));
                // play-page.ts:280, :496-502: an error after the end replaces "DONE" in the status.
                match.app.ReportDisplayError("view.units", "late");
                report.Check(match.app.State().status == "ERROR: view.units: late", "app W an error after the end", match.app.State().status);

                Driver nextDriver = new Driver(next, files, "watch next match", false, WATCH_FRAME_MS, WATCH_FRAME_MS, WATCH_MS_PER_READ);
                FrameOutput first = nextDriver.Idle();
                report.Check(first.tick == 0 && first.frame == 0 && first.status == "RUNNING", "app W new match", "tick " + first.tick + ", status " + first.status);
                nextDriver.form.ReportTo(report);
            }
            finally
            {
                match.form.ReportTo(report);
            }
        }

        // ---------------------------------------------------------------- P

        private static void CheckPauseAndSpeed(MapFileBytes files, Report report, SectionOut start)
        {
            Driver match = new Driver(PersonConfig(null), files, "person", true, PERSON_START_MS, PERSON_FRAME_MS, 0);
            try
            {
                MatchApp app = match.app;
                int[] ticks = new int[4];
                ticks[0] = match.Idle().tick;
                StartLines(start, app.State());
                for (int k = 1; k < 4; k++) ticks[k] = match.Idle().tick;
                // Frame 1 ends the hold at 10.1 s; at speed 1 each 100 ms after it is due floor(100 * 30 / 1000) = 3 ticks.
                report.Check(ticks[0] == 0 && ticks[1] == 0 && ticks[2] == 3 && ticks[3] == 6, "app P start hold", Lines.NumberList(ticks));

                // The P key pauses after this frame's ticks; ten frames later the tick has not moved.
                FrameOutput output = match.Next(KeyFrame(WIDTH, "KeyP"));
                bool pausedAfterKey = app.State().paused;
                int pausedTick = output.tick;
                for (int k = 0; k < 10; k++) output = match.Idle();
                report.Check(pausedAfterKey && pausedTick == 9 && output.tick == 9, "app P pause key",
                    "paused " + pausedAfterKey + ", tick " + pausedTick + " then " + output.tick);
                output = match.Next(KeyFrame(WIDTH, "KeyP"));
                bool pausedAfterSecondKey = app.State().paused;
                int resumedTick = output.tick;
                output = match.Idle();
                report.Check(!pausedAfterSecondKey && resumedTick == 9 && output.tick == 12, "app P second pause key",
                    "paused " + pausedAfterSecondKey + ", tick " + resumedTick + " then " + output.tick);

                // play-page.ts:372: a person gets the speeds 1, 2 and 4 only.
                string missing = MissingRegions(app.hud, "speed:1", "speed:2", "speed:4");
                bool extra = app.hud.FindRegion("speed:8") != null || app.hud.FindRegion("speed:max") != null;
                report.Check(missing.Length == 0 && !extra, "app P speed buttons of a person", "missing: " + missing + ", 8 or max shown: " + extra);

                // A speed change restarts the pacer's clock at the next wake; then each 100 ms gives floor(100 * 60 / 1000) = 6 ticks.
                match.Click("speed:2");
                int speed = app.State().speed;
                match.Idle();
                int before = match.last.tick;
                int middle = match.Idle().tick;
                int after = match.Idle().tick;
                report.Check(speed == 2 && middle - before == 6 && after - middle == 6, "app P speed button",
                    "speed " + speed + ", ticks " + before + " " + middle + " " + after);

                // The HUD's pause button calls setPaused(!paused()) (play-page.ts:343-346, :378). A click acts on the
                // release frame, after its ticks; the resumed match runs 6 ticks per 100 ms at speed 2, as after the P key.
                match.Click("pause");
                bool pausedByButton = app.State().paused;
                int heldTick = match.last.tick;
                int stillTick = match.Idle().tick;
                match.Click("pause");
                bool resumedByButton = !app.State().paused;
                int resumeTick = match.last.tick;
                int movedTick = match.Idle().tick;
                report.Check(pausedByButton && stillTick == heldTick && resumedByButton && resumeTick == heldTick && movedTick == heldTick + 6,
                    "app P pause button", "paused " + pausedByButton + ", resumed " + resumedByButton + ", ticks " + heldTick + " " + stillTick + " "
                    + resumeTick + " " + movedTick);

                // play-page.ts:429: one sample per frame after the first, the interval nowMs - previousMs (100 ms
                // here), the CPU time of the frame (0: the test clock stands still in a frame) and hidden false.
                MatchState state = app.State();
                report.Check(state.frameTime != null && state.frameTime.samples == match.frames - 1 && state.frameTime.p50Ms == PERSON_FRAME_MS
                    && state.frameTime.maxMs == PERSON_FRAME_MS && state.frameTime.cpuP95Ms == 0 && !state.frameTime.hidden,
                    "app P frame times",
                    state.frameTime == null ? "no stats" : "samples " + state.frameTime.samples + " after " + match.frames + " frames, p50 "
                    + state.frameTime.p50Ms + ", max " + state.frameTime.maxMs + ", cpu p95 " + state.frameTime.cpuP95Ms + ", hidden " + state.frameTime.hidden);
                // MatchState.frame is the number of Frame calls done.
                report.Check(state.frame == match.frames, "app P frame count", "state.frame " + state.frame + " after " + match.frames + " frames");
                report.Check(state.partsOff.Length == 0 && state.errors.Count == 0 && state.status == "RUNNING", "app P no error",
                    state.status);
            }
            finally
            {
                match.form.ReportTo(report);
            }
        }

        // ---------------------------------------------------------------- E (display error) and fog off

        private static void CheckDisplayError(MapFileBytes files, Report report, SectionOut start)
        {
            Driver match = new Driver(PersonConfig(false), files, "person fog off", false, PERSON_START_MS, PERSON_FRAME_MS, 0);
            try
            {
                MatchApp app = match.app;
                match.Idle();
                MatchState state = app.State();
                StartLines(start, state);
                // play-page.ts:251-252: with fog off the person plays player 0 and sees everything.
                report.Check(state.viewer == 0 && state.sightViewer == null && app.controller != null && state.selectionKind == "none",
                    "app fog off viewers", "viewer " + state.viewer + ", sightViewer " + state.sightViewer + ", selectionKind " + state.selectionKind);
                match.Idle();
                int tickBefore = match.Idle().tick;

                app.ReportDisplayError(MatchViewKey(), "x");
                FrameOutput output = match.Idle();
                state = app.State();
                bool recorded = state.errors.Count == 1 && state.errors[0].part == MatchViewKey() && state.errors[0].message == "x"
                    && state.errors[0].detail == "x" && state.errors[0].frame == 2;
                report.Check(output.newErrors.Count == 0 && output.status == "ERROR: view.hud: x" && state.status == output.status && recorded
                    && state.partsOff.Length == 1 && state.partsOff[0] == MatchViewKey() && output.tick > tickBefore && output.hud != null,
                    "app E display error", "status " + output.status + ", errors " + state.errors.Count + ", tick " + tickBefore + " -> " + output.tick);
                report.Check(Throws(() => app.ReportDisplayError("hud", "x")) && Throws(() => app.ReportDisplayError(MatchViewKey(), null)),
                    "app E display error arguments", "a key without \"view.\" or a null detail must throw");
                // PartError.tick: the tick of the latest snapshot when the error happened.
                report.Check(state.errors.Count == 1 && state.errors[0].tick == tickBefore, "app E display error tick",
                    "tick " + (state.errors.Count == 0 ? "none" : state.errors[0].tick.ToString()) + ", expected " + tickBefore);

                // The first error stays in the status (play-page.ts:496-502), and each later error adds one line to the
                // HUD's status text (match-decisions.md, decision 36). A message is the first line of the detail,
                // without its carriage return. A key is in partsOff once.
                int tickNow = output.tick;
                app.ReportDisplayError("view.terrain", "first line\r\nsecond line");
                app.ReportDisplayError(MatchViewKey(), "\nlater");
                output = match.Idle();
                state = app.State();
                const string STATUS_TEXT = "ERROR: view.hud: x\nERROR: view.terrain: first line\nERROR: view.hud: ";
                bool later = state.errors.Count == 3 && state.errors[1].message == "first line" && state.errors[1].detail == "first line\r\nsecond line"
                    && state.errors[1].frame == 3 && state.errors[1].tick == tickNow && state.errors[2].message == "" && state.errors[2].detail == "\nlater";
                report.Check(later && output.status == "ERROR: view.hud: x" && state.status == output.status && state.partsOff.Length == 2
                    && state.partsOff[0] == MatchViewKey() && state.partsOff[1] == "view.terrain" && HasText(output.hud, STATUS_TEXT),
                    "app E later errors", "status " + output.status + ", errors " + state.errors.Count + ", parts off " + string.Join(",", state.partsOff));
            }
            finally
            {
                match.form.ReportTo(report);
            }
        }

        private static string MatchViewKey()
        {
            return "view.hud";
        }

        // ---------------------------------------------------------------- R

        private static void CheckResize(MapFileBytes files, Report report)
        {
            Driver match = new Driver(PersonConfig(null), files, "person resize", true, PERSON_START_MS, PERSON_FRAME_MS, 0);
            try
            {
                MatchApp app = match.app;
                for (int k = 0; k < 3; k++) match.Idle();
                // The camera looks at its target: the target is at the centre of the client area (contract 7.2).
                ScreenPoint before = ProjectTarget(app.camera);
                FrameOutput output = match.Next(IdleFrame(1440));
                ScreenPoint after = ProjectTarget(app.camera);
                report.Check(Near(before, 960, 540) && Near(after, 720, 540) && output.clientWidth == 1440 && app.camera.clientWidth == 1440,
                    "app R width 1440", "before " + Text(before) + ", after " + Text(after) + ", width " + output.clientWidth);
                // A width of 0 (a minimised window) keeps the last width.
                output = match.Next(MinimisedFrame());
                report.Check(output.clientWidth == 1440 && app.camera.clientWidth == 1440, "app R width 0 keeps the width", "width " + output.clientWidth);

                // Wrong arguments throw before they change anything: the next frame is the next index.
                int lastFrame = output.frame;
                InputFrame notFinite = IdleFrame(WIDTH);
                notFinite.clientWidth = double.NaN;
                InputFrame negative = IdleFrame(WIDTH);
                negative.clientWidth = -1;
                bool rejected = Throws(() => app.Frame(null, match.NextTime()))
                    && Throws(() => app.Frame(IdleFrame(WIDTH), match.NextTime() - 2 * PERSON_FRAME_MS))
                    && Throws(() => app.Frame(IdleFrame(WIDTH), double.NaN))
                    && Throws(() => app.Frame(notFinite, match.NextTime()))
                    && Throws(() => app.Frame(negative, match.NextTime()));
                output = match.Idle();
                report.Check(rejected && output.frame == lastFrame + 1 && output.newErrors.Count == 0, "app R wrong frame arguments",
                    "rejected " + rejected + ", frame " + lastFrame + " -> " + output.frame);
                // The F key (input.ts:162-175): the output of that frame asks for the full-screen switch, the next one does not.
                bool fullScreenPressed = match.Next(KeyFrame(WIDTH, "KeyF")).toggleFullScreen;
                bool fullScreenCleared = !match.Idle().toggleFullScreen;
                report.Check(fullScreenPressed && fullScreenCleared, "app R full-screen key",
                    "pressed " + fullScreenPressed + ", cleared " + fullScreenCleared);
                report.Check(app.State().partsOff.Length == 0, "app R no part is off", string.Join(",", app.State().partsOff));
            }
            finally
            {
                match.form.ReportTo(report);
            }
        }

        private static ScreenPoint ProjectTarget(MatchCamera camera)
        {
            GroundPoint target = camera.target;
            return camera.Project(target.x, camera.targetHeight, target.z);
        }

        private static bool Near(ScreenPoint point, double x, double y)
        {
            return point != null && Math.Abs(point.x - x) <= 1e-6 && Math.Abs(point.y - y) <= 1e-6;
        }

        private static string Text(ScreenPoint point)
        {
            return point == null ? "null" : point.x + " " + point.y;
        }

        // ---------------------------------------------------------------- E (runner failure)

        private static void CheckRunnerFailure(MapFileBytes files, Report report)
        {
            Driver match = new Driver(PersonConfig(null), files, "person runner failure", true, PERSON_START_MS, PERSON_FRAME_MS, 0);
            try
            {
                MatchApp app = match.app;
                for (int k = 0; k < 3; k++) match.Idle();
                // A snapshot far ahead makes the runner's next snapshot fail MatchView.Push ("does not grow") inside the
                // runner guard: the runner part is switched off and the match freezes on this snapshot.
                Snapshot ahead = CopyWithTick(app.view.latest, app.view.latest.tick + 1000);
                app.view.Push(ahead, match.last.frame * PERSON_FRAME_MS + PERSON_START_MS);
                FrameOutput output = match.Next(IdleFrame(WIDTH), 1, false);
                PartError error = output.newErrors.Count == 1 ? output.newErrors[0] : null;
                report.Check(error != null && error.part == PartKeys.RUNNER && error.frame == 3 && output.status.StartsWith("ERROR: runner: ", StringComparison.Ordinal)
                    && output.tick == ahead.tick,
                    "app E runner failure", "errors " + output.newErrors.Count + ", status " + output.status);
                // The error has the tick of the latest snapshot (the one far ahead), and the status is "ERROR: <part>:
                // <message>" with the one-line message (play-page.ts:496-502).
                report.Check(error != null && error.tick == ahead.tick && error.message.IndexOf('\n') < 0 && output.status == "ERROR: runner: " + error.message,
                    "app E runner failure tick and status", error == null ? "no error" : "tick " + error.tick + ", message " + error.message);
                int frozen = output.tick;
                bool quiet = true;
                for (int k = 0; k < 3; k++)
                {
                    output = match.Idle();
                    quiet = quiet && output.newErrors.Count == 0 && output.tick == frozen && output.hud != null && output.units != null && output.overlay != null;
                }
                MatchState state = app.State();
                report.Check(quiet && state.partsOff.Length == 1 && state.partsOff[0] == PartKeys.RUNNER && state.status == output.status
                    && output.status.StartsWith("ERROR: runner: ", StringComparison.Ordinal),
                    "app E other parts go on", "parts off " + string.Join(",", state.partsOff) + ", status " + output.status);
                report.Check(Throws(() => app.Replay()), "app E no replay without the runner", "Replay() did not throw");

                // The controller's send does nothing while the runner part is off: a stop of the person's units counts
                // no intent.
                int[] rows = new int[app.view.latest.count];
                for (int row = 0; row < rows.Length; row++) rows[row] = row;
                app.controller.BoxSelect(rows, false);
                app.controller.Stop();
                MatchState stopped = app.State();
                report.Check(stopped.selectionKind == "units" && stopped.intentsSent == 0, "app E no intent without the runner",
                    "selectionKind " + stopped.selectionKind + ", intentsSent " + stopped.intentsSent);
            }
            finally
            {
                match.form.ReportTo(report);
            }
        }

        // ---------------------------------------------------------------- S

        private static void CheckFrameStep(MapFileBytes files, Report report)
        {
            Driver match = new Driver(PersonConfig(null), files, "person frame step", true, PERSON_START_MS, PERSON_FRAME_MS, 0);
            try
            {
                MatchApp app = match.app;
                // play-page.ts:427: the step is 0 in the first frame, then min(MAX_STEP_MS, nowMs - previousMs). The
                // feed's clock adds step / 1000 each frame (baked-clips.ts:54-61). The gaps 40, 250, 0 and 100 ms give
                // the steps 40, 100, 0 and 100 ms. A gap of 0 is allowed: the time must only not go back.
                double[] gaps = { 40, 250, 0, 100 };
                double[] expected = { 0, 0.04, 0.14, 0.14, 0.24 };
                double[] seconds = new double[expected.Length];
                seconds[0] = match.Idle().animationSeconds;
                for (int k = 0; k < gaps.Length; k++) seconds[k + 1] = match.After(gaps[k]).animationSeconds;
                bool stepsOk = true;
                for (int k = 0; k < expected.Length; k++) stepsOk = stepsOk && Math.Abs(seconds[k] - expected[k]) <= 1e-12;
                report.Check(stepsOk, "app S frame step", "animation seconds " + string.Join(" ", seconds));

                // play-page.ts:429: the sample is the whole gap, not the step: the 250 ms gap is the largest sample.
                MatchState state = app.State();
                FrameTimeStats times = state.frameTime;
                report.Check(times != null && times.samples == gaps.Length && times.maxMs == 250 && times.cpuP95Ms == 0 && !times.hidden
                    && state.frame == expected.Length,
                    "app S frame times", times == null ? "no stats" : "samples " + times.samples + ", max " + times.maxMs + ", cpu p95 "
                    + times.cpuP95Ms + ", hidden " + times.hidden + ", frame " + state.frame);

                // play-page.ts:379 and top-bar.ts: the FPS value is round(frameRate(FRAME_RATE_FRAMES)). The HUD of the last
                // frame refreshed before that frame's sample, over the gaps 40, 250 and 0: round(1000 * 3 / 290) = 10.
                string fps = StatValue(match.last.hud, "FPS");
                report.Check(fps == "10", "app S frames per second", "FPS " + (fps ?? "not shown"));
            }
            finally
            {
                match.form.ReportTo(report);
            }
        }

        // ---------------------------------------------------------------- C

        /// The controller's delegates in the start hold (tick 0): a box over every row selects the person's units, the
        /// stop command sends one intent, a barracks at (PLACE_X, PLACE_Z) asks one probe, which the runner answers in
        /// frame 1, and a click before the answer gives a notice. The lines are compared with the section "controller"
        /// of app.mjs.
        private static void CheckController(MapFileBytes files, Report report, SectionOut t)
        {
            Driver match = new Driver(PersonConfig(null), files, "person controller", true, PERSON_START_MS, PERSON_FRAME_MS, 0);
            try
            {
                MatchApp app = match.app;
                match.Idle();
                int count = app.view.latest.count;
                int[] rows = new int[count];
                for (int row = 0; row < count; row++) rows[row] = row;
                app.controller.BoxSelect(rows, false);
                MatchState selected = app.State();
                t.Case("selection", () => SelectionText(selected.selection));
                t.Case("selectionKind", () => selected.selectionKind ?? "null");
                app.controller.Stop();
                t.Case("intentsSent", () => Lines.N(app.State().intentsSent));
                app.controller.PointerMove(new Hit { kind = "ground", x = PLACE_X, z = PLACE_Z });
                app.controller.StartPlacing(TypeIndexOf(app.unitTypes, PLACE_TYPE));
                t.Case("mode asked", () => ModeText(app.State().mode));
                // A click while the answer is pending notifies "cannot-place" (controller.ts:172-176); the HUD of the
                // next frame shows its text (hud-text.ts:37).
                app.controller.LeftClick(new Hit { kind = "ground", x = PLACE_X, z = PLACE_Z }, false);
                FrameOutput answered = match.Idle();
                t.Case("mode answered", () => ModeText(app.State().mode));
                report.Check(HasText(answered.hud, "Cannot build here"), "app C notice", "the HUD shows no \"Cannot build here\"");

                // A move order to a ground point (Controller.OrderTo, the minimap's order) sends a second intent and adds a
                // move marker (markers.ts:58-65), which the overlay of the next frame draws: the overlay batch grows.
                // Cancel first leaves the place mode, so that the ghost is gone from both frames.
                app.controller.Cancel();
                int quietVertices = match.Idle().overlay.vertexCount;
                app.controller.OrderTo(30, 30);
                int orderVertices = match.Idle().overlay.vertexCount;
                int intents = app.State().intentsSent;
                report.Check(intents == 2 && orderVertices > quietVertices, "app C move order",
                    "intents " + intents + ", overlay vertices " + quietVertices + " -> " + orderVertices);
                report.Check(app.State().partsOff.Length == 0, "app C no part is off", string.Join(",", app.State().partsOff));
            }
            finally
            {
                match.form.ReportTo(report);
            }
        }

        private static int TypeIndexOf(UnitTypeDef[] unitTypes, string id)
        {
            for (int i = 0; i < unitTypes.Length; i++)
            {
                if (unitTypes[i].id == id) return i;
            }
            throw new InvalidOperationException("no unit type \"" + id + "\"");
        }

        /// <id>/<serial>/<type id>/<R(x)>/<R(z)> per selected entity, joined by ";"; "-" when empty (app.mjs).
        private static string SelectionText(SelectedEntity[] selection)
        {
            if (selection.Length == 0) return "-";
            List<string> items = new List<string>();
            foreach (SelectedEntity entity in selection)
            {
                items.Add(Lines.N(entity.id) + "/" + Lines.N(entity.serial) + "/" + entity.type + "/" + Lines.R(entity.x) + "/" + Lines.R(entity.z));
            }
            return string.Join(";", items);
        }

        /// The kind, or for a place mode "place type=<index> tile=<x>,<y or null> refusal=<refusal or null>" (app.mjs).
        private static string ModeText(Mode mode)
        {
            if (mode.kind != "place") return mode.kind;
            string tile = mode.tile == null ? "null" : Lines.N(mode.tile.x) + "," + Lines.N(mode.tile.y);
            return "place type=" + Lines.N(mode.typeIndex) + " tile=" + tile + " refusal=" + (mode.refusal ?? "null");
        }

        private static Snapshot CopyWithTick(Snapshot s, int tick)
        {
            return new Snapshot
            {
                tick = tick,
                over = s.over,
                count = s.count,
                id = s.id,
                serial = s.serial,
                typeIndex = s.typeIndex,
                owner = s.owner,
                state = s.state,
                x = s.x,
                y = s.y,
                facing = s.facing,
                hp = s.hp,
                targetRow = s.targetRow,
                constructionLeft = s.constructionLeft,
                cargo = s.cargo,
                queueLength = s.queueLength,
                queueTypes = s.queueTypes,
                queueTicksLeft = s.queueTicksLeft,
                credits = s.credits,
                rejected = s.rejected,
                defeated = s.defeated,
                resourceAmount = s.resourceAmount,
                unitCosts = s.unitCosts,
                upgrades = s.upgrades,
                maxHp = s.maxHp,
                vision = s.vision,
                memory = s.memory,
                power = s.power,
                points = s.points,
            };
        }

        // ---------------------------------------------------------------- U

        private static void CheckSmallRules(MapFileBytes files, Report report)
        {
            // play-page.ts:282.
            report.Check(MatchApp.EndText(new MatchResult { reason = "elimination", winner = 1 }) == "elimination, winner 1"
                && MatchApp.EndText(new MatchResult { reason = "time-limit", winner = null }) == "time-limit, winner none"
                && Throws(() => MatchApp.EndText(null)),
                "app U EndText", MatchApp.EndText(new MatchResult { reason = "elimination", winner = 1 }));
            PartError partError = new PartError { part = "hud", message = "m", detail = "d", frame = 3, tick = 7 };
            report.Check(partError.Text() == "[hud] frame 3 tick 7: d", "app U PartError.Text", partError.Text());
            report.Check(PartKeys.RUNNER == "runner" && PartKeys.INPUT == "input" && PartKeys.CAMERA == "camera" && PartKeys.FEED == "feed"
                && PartKeys.TERRAIN == "terrain" && PartKeys.FOG == "fog" && PartKeys.OVERLAY == "overlay" && PartKeys.HUD == "hud"
                && PartKeys.FRAMES == "frames",
                "app U PartKeys", "a key differs");
            // play-page.ts:54, :56, :62.
            report.Check(MatchApp.MAX_STEP_MS == 100 && MatchApp.FRAME_SAMPLES == 600 && MatchApp.FRAME_RATE_FRAMES == 60,
                "app U MatchApp constants", "a constant differs");

            // play-page.ts:63-67 (#0b0f14 on screen); scene.ts:32, :119-127, :154.
            uint sky = Rgba(0.6 * 0.62, 0.6 * 0.72, 0.6 * 0.9);
            uint groundColour = Rgba(0.6 * 0.3, 0.6 * 0.28, 0.6 * 0.26);
            uint equator = Rgba(0.6 * ((0.62 + 0.3) / 2), 0.6 * ((0.72 + 0.28) / 2), 0.6 * ((0.9 + 0.26) / 2));
            report.Check(MatchLook.SURROUND_COLOR == 0x0B0F14FFu && MatchLook.SUN_COLOR == Rgba(1, 0.9, 0.74)
                && MatchLook.AMBIENT_SKY == sky && MatchLook.AMBIENT_GROUND == groundColour && MatchLook.AMBIENT_EQUATOR == equator
                && MatchLook.SUN_DIRECTION_X == 0.5 && MatchLook.SUN_DIRECTION_Y == -0.65 && MatchLook.SUN_DIRECTION_Z == 0.55
                && MatchLook.SUN_INTENSITY == 1.3 && MatchLook.SHADOW_STRENGTH == 1 - 0.3,
                "app U MatchLook", "sky " + sky.ToString("X8") + ", ground " + groundColour.ToString("X8") + ", equator " + equator.ToString("X8"));

            CheckMaterials(report);

            TestClock clock = new TestClock(0, 0);
            MatchConfig config = PersonConfig(null);
            bool rejected = Throws(() => new MatchApp(null, files, WIDTH, clock.Read))
                && Throws(() => new MatchApp(config, null, WIDTH, clock.Read))
                && Throws(() => new MatchApp(config, files, 0, clock.Read))
                && Throws(() => new MatchApp(config, files, double.NaN, clock.Read))
                && Throws(() => new MatchApp(config, files, WIDTH, null));
            report.Check(rejected, "app U constructor arguments", "a null or a width that is not finite and above 0 must throw");
        }

        private static void CheckMaterials(Report report)
        {
            string[] names = { "Ground", "Water", "Fog", "Overlay", "Slab", "SlabRemembered", "CrystalLight", "CrystalMid", "CrystalDeep" };
            int[] indices =
            {
                MatchMaterials.GROUND, MatchMaterials.WATER, MatchMaterials.FOG, MatchMaterials.OVERLAY, MatchMaterials.SLAB,
                MatchMaterials.SLAB_REMEMBERED, MatchMaterials.CRYSTAL_LIGHT, MatchMaterials.CRYSTAL_MID, MatchMaterials.CRYSTAL_DEEP,
            };
            List<string> faults = new List<string>();
            if (MatchMaterials.COUNT != names.Length) faults.Add("COUNT " + MatchMaterials.COUNT);
            if (MatchMaterials.NAMES.Length != MatchMaterials.COUNT || MatchMaterials.SHADERS.Length != MatchMaterials.COUNT
                || MatchMaterials.BASE_COLOURS.Length != MatchMaterials.COUNT || MatchMaterials.SMOOTHNESS.Length != MatchMaterials.COUNT
                || MatchMaterials.RENDER_QUEUES.Length != MatchMaterials.COUNT)
            {
                faults.Add("a table length is not COUNT");
            }
            else
            {
                for (int k = 0; k < names.Length; k++)
                {
                    int m = indices[k];
                    if (m != k) faults.Add(names[k] + " has index " + m);
                    if (MatchMaterials.NAMES[k] != names[k]) faults.Add("NAMES[" + k + "] " + MatchMaterials.NAMES[k]);
                    if (MatchMaterials.ResourcePath(k) != "Rts/Materials/" + names[k]) faults.Add("ResourcePath(" + k + ") " + MatchMaterials.ResourcePath(k));
                    bool sprites = MatchMaterials.SHADERS[k] == MatchMaterials.SPRITES;
                    if (!sprites && MatchMaterials.SHADERS[k] != MatchMaterials.LIT) faults.Add("shader of " + names[k]);
                    double smoothness = MatchMaterials.SMOOTHNESS[k];
                    bool smoothnessOk = sprites ? smoothness == -1 : (smoothness >= 0 && smoothness <= 1);
                    if (!smoothnessOk) faults.Add("smoothness of " + names[k]);
                    if ((MatchMaterials.BASE_COLOURS[k] & 0xFFu) != 0xFFu) faults.Add("alpha of " + names[k]);
                    int queue = MatchMaterials.RENDER_QUEUES[k];
                    int expectedQueue = k == MatchMaterials.FOG ? 2900 : k == MatchMaterials.OVERLAY ? 2950 : -1;
                    if (queue != expectedQueue) faults.Add("queue of " + names[k] + " " + queue);
                }
                // map-terrain.ts:31 (WATER); structures.ts:45, :49 (SLAB_GREY, REMEMBERED_SHADE); resources.ts:21-23.
                if (MatchMaterials.BASE_COLOURS[MatchMaterials.WATER] != Rgba(0.16, 0.36, 0.52)) faults.Add("water colour");
                if (MatchMaterials.BASE_COLOURS[MatchMaterials.SLAB] != Rgba(0.22, 0.22, 0.22)) faults.Add("slab colour");
                if (MatchMaterials.BASE_COLOURS[MatchMaterials.SLAB_REMEMBERED] != Rgba(0.22 * 0.55, 0.22 * 0.55, 0.22 * 0.55)) faults.Add("remembered slab colour");
                if (MatchMaterials.BASE_COLOURS[MatchMaterials.CRYSTAL_LIGHT] != Rgba(0.55, 0.95, 0.85)) faults.Add("light crystal colour");
                if (MatchMaterials.BASE_COLOURS[MatchMaterials.CRYSTAL_MID] != Rgba(0.3, 0.78, 0.72)) faults.Add("mid crystal colour");
                if (MatchMaterials.BASE_COLOURS[MatchMaterials.CRYSTAL_DEEP] != Rgba(0.2, 0.6, 0.62)) faults.Add("deep crystal colour");
            }
            if (!Throws(() => MatchMaterials.ResourcePath(-1)) || !Throws(() => MatchMaterials.ResourcePath(MatchMaterials.COUNT)))
            {
                faults.Add("ResourcePath outside [0, COUNT) does not throw");
            }
            report.Check(faults.Count == 0, "app U MatchMaterials", string.Join("; ", faults));

            // match-decisions.md, decisions 54 and 55: the shader and the smoothness of each material, the white base of
            // Ground, Fog and Overlay, and the names of the shaders and of the colour properties.
            List<string> table = new List<string>();
            bool[] spritesExpected = { false, false, true, true, false, false, false, false, false };
            double[] smoothnessExpected = { 0, 0.58, -1, -1, 0, 0, 0.6, 0.6, 0.6 };
            for (int k = 0; k < MatchMaterials.COUNT && k < MatchMaterials.SHADERS.Length && k < MatchMaterials.SMOOTHNESS.Length; k++)
            {
                if ((MatchMaterials.SHADERS[k] == MatchMaterials.SPRITES) != spritesExpected[k]) table.Add("shader " + k + " " + MatchMaterials.SHADERS[k]);
                if (MatchMaterials.SMOOTHNESS[k] != smoothnessExpected[k]) table.Add("smoothness " + k + " " + MatchMaterials.SMOOTHNESS[k]);
            }
            foreach (int white in new[] { MatchMaterials.GROUND, MatchMaterials.FOG, MatchMaterials.OVERLAY })
            {
                if (MatchMaterials.BASE_COLOURS[white] != 0xFFFFFFFFu) table.Add("base colour " + white + " " + MatchMaterials.BASE_COLOURS[white].ToString("X8"));
            }
            report.Check(table.Count == 0 && MatchMaterials.LIT == "Universal Render Pipeline/Lit" && MatchMaterials.SPRITES == "Sprites/Default"
                && MatchMaterials.LIT_BASE_COLOR == "_BaseColor" && MatchMaterials.LIT_SMOOTHNESS == "_Smoothness" && MatchMaterials.SPRITES_COLOR == "_Color",
                "app U MatchMaterials values", string.Join("; ", table) + " | " + MatchMaterials.LIT + ", " + MatchMaterials.SPRITES + ", "
                + MatchMaterials.LIT_BASE_COLOR + ", " + MatchMaterials.LIT_SMOOTHNESS + ", " + MatchMaterials.SPRITES_COLOR);
        }

        /// 0xRRGGBBAA of a colour in [0, 1], each channel round(255 * value) with halves up, alpha 255.
        private static uint Rgba(double r, double g, double b)
        {
            return (Channel(r) << 24) | (Channel(g) << 16) | (Channel(b) << 8) | 0xFFu;
        }

        private static uint Channel(double value)
        {
            return (uint)Math.Floor(255 * value + 0.5);
        }

        // ---------------------------------------------------------------- oracle lines (formats of app.mjs)

        private static void StartLines(SectionOut t, MatchState state)
        {
            t.Case("viewer", () => Lines.Player(state.viewer));
            t.Case("sightViewer", () => Lines.Player(state.sightViewer));
            t.Case("tick", () => Lines.N(state.tick));
            t.Case("over", () => Lines.B(state.over));
            t.Case("players", () => PlayersText(state.players));
            t.Case("cameraTarget", () => Lines.R(state.camera.x) + "," + Lines.R(state.camera.z));
        }

        private static void EndLines(SectionOut t, MatchState state)
        {
            t.Case("result", () => Lines.Result(state.result));
            t.Case("tick", () => Lines.N(state.tick));
            t.Case("over", () => Lines.B(state.over));
            t.Case("players", () => PlayersText(state.players));
        }

        /// <credits>/<units>/<structures>/<defeated>/<rejected> per player, joined by ";".
        private static string PlayersText(PlayerState[] players)
        {
            List<string> items = new List<string>();
            foreach (PlayerState p in players)
            {
                items.Add(Lines.N(p.credits) + "/" + Lines.N(p.units) + "/" + Lines.N(p.structures) + "/" + Lines.B(p.defeated) + "/" + Lines.N(p.rejected));
            }
            return string.Join(";", items);
        }

        // ---------------------------------------------------------------- helpers

        private static MapFileBytes ReadMap(string root)
        {
            string folder = Path.Combine(root, "maps", MAP);
            return new MapFileBytes
            {
                mapJson = File.ReadAllBytes(Path.Combine(folder, "map.json")),
                heightPng = File.ReadAllBytes(Path.Combine(folder, "height.png")),
                blendPng = File.ReadAllBytes(Path.Combine(folder, "blend.png")),
                entitiesJson = File.ReadAllBytes(Path.Combine(folder, "entities.json")),
            };
        }

        /// A person's match of seed 4 at speed 1; fog null = the default (on).
        private static MatchConfig PersonConfig(bool? fog)
        {
            return MatchConfig.Create(SEED, MAP, false, 1, fog);
        }

        private static void Attempt(Report report, string name, Action work)
        {
            try
            {
                work();
            }
            catch (Exception error)
            {
                report.Fail(name, error.ToString());
            }
        }

        private static bool Throws(Action work)
        {
            try
            {
                work();
            }
            catch (SimException)
            {
                return true;
            }
            return false;
        }

        /// True when the HUD frame has a text item with exactly this text.
        private static bool HasText(HudFrame hud, string text)
        {
            if (hud == null) return false;
            for (int i = 0; i < hud.count; i++)
            {
                if (hud.items[i].kind == HudItemKind.Text && hud.items[i].text == text) return true;
            }
            return false;
        }

        /// The value text of a top-bar stat: the text item after the label item, or null when the label is not shown.
        private static string StatValue(HudFrame hud, string label)
        {
            if (hud == null) return null;
            for (int i = 0; i + 1 < hud.count; i++)
            {
                if (hud.items[i].kind == HudItemKind.Text && hud.items[i].text == label) return hud.items[i + 1].text;
            }
            return null;
        }

        private static string MissingRegions(Hud hud, params string[] keys)
        {
            List<string> missing = new List<string>();
            foreach (string key in keys)
            {
                if (hud.FindRegion(key) == null) missing.Add(key);
            }
            return string.Join(",", missing);
        }

        /// A focused frame of a screen `width` x 1080 pixels (so client units are pixels), no pointer, no key.
        private static InputFrame IdleFrame(double width)
        {
            InputFrame frame = new InputFrame();
            frame.SetScreen(width, InputFrame.CLIENT_HEIGHT);
            frame.focused = true;
            return frame;
        }

        /// A focused frame of a minimised window: a screen of 0 x 0 pixels gives the client width 0.
        private static InputFrame MinimisedFrame()
        {
            InputFrame frame = new InputFrame();
            frame.SetScreen(0, 0);
            frame.focused = true;
            return frame;
        }

        private static InputFrame KeyFrame(double width, string code)
        {
            InputFrame frame = IdleFrame(width);
            frame.AddKeyHeld(code);
            frame.AddKeyPressed(code);
            return frame;
        }

        private static InputFrame PointerFrame(double width, double x, double y, bool press, bool release)
        {
            InputFrame frame = IdleFrame(width);
            frame.pointerInside = true;
            frame.pointerX = x;
            frame.pointerY = y;
            frame.left.held = press;
            frame.left.pressed = press;
            frame.left.released = release;
            return frame;
        }

        /// A clock that moves `msPerRead` on every read and that the driver moves to each frame time.
        private sealed class TestClock
        {
            private readonly double msPerRead;
            private double now;

            public TestClock(double startMs, double msPerRead)
            {
                now = startMs;
                this.msPerRead = msPerRead;
            }

            public double Read()
            {
                now += msPerRead;
                return now;
            }

            public void MoveTo(double ms)
            {
                if (ms < now) throw new InvalidOperationException("test clock: frame time " + ms + " is before the clock " + now);
                now = ms;
            }
        }

        /// One match: makes the app, runs its frames at fixed times and checks the form of every output.
        private sealed class Driver
        {
            public readonly MatchApp app;
            public readonly FormCheck form;
            public FrameOutput last;
            public int frames;
            private readonly TestClock clock;
            private readonly double firstMs;
            private readonly double frameMs;
            private double lastMs;

            public Driver(MatchConfig config, MapFileBytes files, string run, bool fogExpected, double firstMs, double frameMs, double msPerRead)
            {
                clock = new TestClock(0, msPerRead);
                this.firstMs = firstMs;
                this.frameMs = frameMs;
                app = new MatchApp(config, files, WIDTH, clock.Read);
                form = new FormCheck(run, fogExpected);
            }

            /// The time of the next frame: firstMs for the first, then the last frame's time + frameMs.
            public double NextTime()
            {
                return frames == 0 ? firstMs : lastMs + frameMs;
            }

            public FrameOutput Next(InputFrame input, int expectedErrors, bool nextMatchAllowed)
            {
                return At(NextTime(), input, expectedErrors, nextMatchAllowed);
            }

            /// An idle frame gapMs after the last frame.
            public FrameOutput After(double gapMs)
            {
                if (frames == 0) throw new InvalidOperationException("the first frame has no gap");
                return At(lastMs + gapMs, IdleFrame(WIDTH), 0, false);
            }

            private FrameOutput At(double nowMs, InputFrame input, int expectedErrors, bool nextMatchAllowed)
            {
                clock.MoveTo(nowMs);
                last = app.Frame(input, nowMs);
                lastMs = nowMs;
                frames++;
                form.Check(last, app, expectedErrors, nextMatchAllowed);
                return last;
            }

            public FrameOutput Next(InputFrame input)
            {
                return Next(input, 0, false);
            }

            public FrameOutput Idle()
            {
                return Next(IdleFrame(WIDTH));
            }

            /// A left press and a release at the centre of the HUD region `key` of the last frame.
            public void Click(string key)
            {
                HudRegion region = app.hud.FindRegion(key);
                if (region == null) throw new InvalidOperationException("the HUD has no region \"" + key + "\"");
                double x = region.x + region.width / 2;
                double y = region.y + region.height / 2;
                Next(PointerFrame(WIDTH, x, y, true, false));
                Next(PointerFrame(WIDTH, x, y, false, true));
            }
        }

        /// F: the form of every FrameOutput of one run. One check per run, with the first faults.
        private sealed class FormCheck
        {
            private const int MAX_FAULTS = 12;
            private readonly string run;
            private readonly bool fogExpected;
            private readonly List<string> faults = new List<string>();
            private int faultCount;
            private int lastFrame = -1;
            private int lastTick = -1;
            private int resourceCount = -1;
            private TerrainData terrain;
            private FogTexture fog;
            private int frame;

            public FormCheck(string run, bool fogExpected)
            {
                this.run = run;
                this.fogExpected = fogExpected;
            }

            public void ReportTo(Report report)
            {
                report.Check(faultCount == 0, "app F form of every frame (" + run + ")",
                    faultCount + " faults: " + string.Join("; ", faults));
            }

            private void Fault(string text)
            {
                faultCount++;
                if (faults.Count < MAX_FAULTS) faults.Add("frame " + frame + ": " + text);
            }

            public void Check(FrameOutput output, MatchApp app, int expectedErrors, bool nextMatchAllowed)
            {
                frame = output.frame;
                if (output.frame != lastFrame + 1) Fault("frame index " + output.frame + " after " + lastFrame);
                lastFrame = output.frame;
                if (!Finite(output.clientWidth) || output.clientWidth <= 0) Fault("client width " + output.clientWidth);
                if (string.IsNullOrEmpty(output.status)) Fault("no status");
                if (output.newErrors.Count != expectedErrors)
                {
                    List<string> texts = new List<string>();
                    foreach (PartError error in output.newErrors) texts.Add(error.Text());
                    Fault(output.newErrors.Count + " new errors, expected " + expectedErrors + ": " + string.Join(" | ", texts));
                }
                if (output.nextMatch != null && !nextMatchAllowed) Fault("nextMatch without Play again");
                if (output.tick < lastTick) Fault("tick " + output.tick + " after " + lastTick);
                lastTick = output.tick;
                if (output.tick != app.view.latest.tick || output.over != app.view.latest.over) Fault("tick or over differ from the view");
                if (output.animationSeconds < 0 || !Finite(output.animationSeconds)) Fault("animation seconds " + output.animationSeconds);
                CheckPose(output.cameraPose, output.clientWidth);
                CheckTerrain(output.terrain);
                CheckFog(output.fog, app.map);
                CheckUnits(output.units, app.feed);
                CheckStructures(output.structures, app.feed);
                CheckResources(output.resources);
                CheckBatch(output.overlay);
                CheckHud(output.hud);
            }

            private void CheckPose(CameraPose p, double clientWidth)
            {
                double[] values =
                {
                    p.eyeX, p.eyeY, p.eyeZ, p.forwardX, p.forwardY, p.forwardZ, p.upX, p.upY, p.upZ, p.rightX, p.rightY, p.rightZ,
                    p.fieldOfViewDegrees, p.aspect, p.near, p.far,
                };
                foreach (double value in values)
                {
                    if (!Finite(value))
                    {
                        Fault("camera pose value " + value);
                        return;
                    }
                }
                if (!(p.near > 0) || !(p.far > p.near)) Fault("near " + p.near + ", far " + p.far);
                if (!(p.fieldOfViewDegrees > 0 && p.fieldOfViewDegrees < 180)) Fault("field of view " + p.fieldOfViewDegrees);
                if (Math.Abs(p.aspect - clientWidth / InputFrame.CLIENT_HEIGHT) > 1e-9) Fault("aspect " + p.aspect + " for width " + clientWidth);
                const double EPSILON = 1e-9;
                if (Math.Abs(Length(p.forwardX, p.forwardY, p.forwardZ) - 1) > EPSILON || Math.Abs(Length(p.upX, p.upY, p.upZ) - 1) > EPSILON
                    || Math.Abs(Length(p.rightX, p.rightY, p.rightZ) - 1) > EPSILON)
                {
                    Fault("a pose axis is not unit length");
                }
                double forwardUp = p.forwardX * p.upX + p.forwardY * p.upY + p.forwardZ * p.upZ;
                double forwardRight = p.forwardX * p.rightX + p.forwardY * p.rightY + p.forwardZ * p.rightZ;
                double upRight = p.upX * p.rightX + p.upY * p.rightY + p.upZ * p.rightZ;
                if (Math.Abs(forwardUp) > EPSILON || Math.Abs(forwardRight) > EPSILON || Math.Abs(upRight) > EPSILON) Fault("pose axes are not orthogonal");
                // right = cross(up, forward).
                double crossX = p.upY * p.forwardZ - p.upZ * p.forwardY;
                double crossY = p.upZ * p.forwardX - p.upX * p.forwardZ;
                double crossZ = p.upX * p.forwardY - p.upY * p.forwardX;
                if (Math.Abs(crossX - p.rightX) > EPSILON || Math.Abs(crossY - p.rightY) > EPSILON || Math.Abs(crossZ - p.rightZ) > EPSILON)
                {
                    Fault("right is not cross(up, forward)");
                }
            }

            /// The terrain never changes: its arrays are checked once, then only that it is the same object.
            private void CheckTerrain(TerrainData t)
            {
                if (t == null)
                {
                    Fault("no terrain");
                    return;
                }
                if (terrain != null)
                {
                    if (t != terrain) Fault("the terrain object changed");
                    return;
                }
                terrain = t;
                if (t.vertexCount <= 0 || t.positions.Length != t.vertexCount * 3 || t.normals.Length != t.vertexCount * 3 || t.uvs.Length != t.vertexCount * 2)
                {
                    Fault("terrain vertex arrays for " + t.vertexCount + " vertices");
                }
                CheckIndices("terrain", t.indices, t.indices.Length, t.vertexCount);
                CheckFloats("terrain positions", t.positions, t.positions.Length);
                CheckFloats("terrain normals", t.normals, t.normals.Length);
                CheckFloats("terrain uvs", t.uvs, t.uvs.Length);
                if (t.colorWidth <= 0 || t.colorHeight <= 0 || t.colorPixels.Length != (long)t.colorWidth * t.colorHeight * 4) Fault("terrain colour texture");
                int waterVertices = t.waterPositions.Length / 3;
                if (t.waterPositions.Length % 3 != 0 || t.waterNormals.Length != t.waterPositions.Length || t.waterUvs.Length != waterVertices * 2)
                {
                    Fault("water vertex arrays");
                }
                CheckIndices("water", t.waterIndices, t.waterIndices.Length, waterVertices);
                CheckFloats("water positions", t.waterPositions, t.waterPositions.Length);
                if (t.fogPositions.Length % 3 != 0 || t.fogColors.Length != t.fogPositions.Length / 3 * 4) Fault("fog mesh arrays");
                CheckFloats("fog positions", t.fogPositions, t.fogPositions.Length);
            }

            private void CheckFog(FogTexture f, MapRender map)
            {
                if (!fogExpected)
                {
                    if (f != null) Fault("a fog texture without a sight viewer");
                    return;
                }
                if (f == null)
                {
                    Fault("no fog texture");
                    return;
                }
                if (fog != null && f != fog) Fault("the fog object changed");
                fog = f;
                if (f.width != map.width || f.height != map.height || f.pixels.Length != f.width * f.height * 4 || f.revision < 1)
                {
                    Fault("fog " + f.width + " x " + f.height + ", " + f.pixels.Length + " bytes, revision " + f.revision);
                }
            }

            private void CheckUnits(FeedUnits u, MatchFeed feed)
            {
                if (u == null || feed == null)
                {
                    Fault("no units");
                    return;
                }
                int n = u.count;
                Array[] arrays =
                {
                    u.id, u.serial, u.key, u.row, u.typeIndex, u.kind, u.owner, u.state, u.colour, u.x, u.y, u.z, u.yawDegrees,
                    u.rotX, u.rotY, u.rotZ, u.rotW, u.turretYawDegrees, u.aimRadians, u.clip, u.clipPhase, u.health,
                };
                if (n < 0 || !Fit(arrays, n))
                {
                    Fault("unit count " + n + " outside its arrays");
                    return;
                }
                for (int i = 0; i < n; i++)
                {
                    if (!Finite(u.x[i]) || !Finite(u.y[i]) || !Finite(u.z[i]) || !Finite(u.yawDegrees[i]) || !Finite(u.turretYawDegrees[i])
                        || !Finite(u.aimRadians[i]) || !Finite(u.clipPhase[i]) || !Finite(u.health[i]))
                    {
                        Fault("unit " + i + " has a value that is not finite");
                        return;
                    }
                    double length = Math.Sqrt(u.rotX[i] * u.rotX[i] + u.rotY[i] * u.rotY[i] + u.rotZ[i] * u.rotZ[i] + u.rotW[i] * u.rotW[i]);
                    if (!(Math.Abs(length - 1) <= 1e-6)) Fault("unit " + i + " rotation length " + length);
                    if (u.typeIndex[i] < 0 || u.typeIndex[i] >= feed.typeIds.Length) Fault("unit " + i + " type index " + u.typeIndex[i]);
                    if (u.clip[i] < 0 || u.clip[i] >= MatchFeed.CLIP_NAMES.Length) Fault("unit " + i + " clip " + u.clip[i]);
                    if (u.clipPhase[i] < 0 || u.clipPhase[i] > 1) Fault("unit " + i + " clip phase " + u.clipPhase[i]);
                    if (u.health[i] != MatchFeed.NO_BAR && (u.health[i] < 0 || u.health[i] > 1)) Fault("unit " + i + " health " + u.health[i]);
                }
            }

            private void CheckStructures(FeedStructures s, MatchFeed feed)
            {
                if (s == null || feed == null)
                {
                    Fault("no structures");
                    return;
                }
                int n = s.count;
                Array[] arrays =
                {
                    s.id, s.serial, s.key, s.row, s.typeIndex, s.owner, s.current, s.colour, s.x, s.y, s.z, s.grow, s.slabCentreY,
                    s.slabHeight, s.slabSide, s.slabMaterial, s.health, s.construction,
                };
                if (n < 0 || !Fit(arrays, n))
                {
                    Fault("structure count " + n + " outside its arrays");
                    return;
                }
                for (int i = 0; i < n; i++)
                {
                    if (!Finite(s.x[i]) || !Finite(s.y[i]) || !Finite(s.z[i]) || !Finite(s.grow[i]) || !Finite(s.slabCentreY[i])
                        || !Finite(s.slabHeight[i]) || !Finite(s.slabSide[i]) || !Finite(s.health[i]) || !Finite(s.construction[i]))
                    {
                        Fault("structure " + i + " has a value that is not finite");
                        return;
                    }
                    if (s.typeIndex[i] < 0 || s.typeIndex[i] >= feed.typeIds.Length) Fault("structure " + i + " type index " + s.typeIndex[i]);
                    if (s.slabMaterial[i] != MatchMaterials.SLAB && s.slabMaterial[i] != MatchMaterials.SLAB_REMEMBERED) Fault("structure " + i + " slab material " + s.slabMaterial[i]);
                    if (s.health[i] != MatchFeed.NO_BAR && (s.health[i] < 0 || s.health[i] > 1)) Fault("structure " + i + " health " + s.health[i]);
                    if (s.construction[i] != MatchFeed.COMPLETE && (s.construction[i] < 0 || s.construction[i] > 1)) Fault("structure " + i + " construction " + s.construction[i]);
                }
            }

            private void CheckResources(FeedResources r)
            {
                if (r == null)
                {
                    Fault("no resources");
                    return;
                }
                Array[] arrays = { r.shown, r.x, r.y, r.z, r.scale, r.yawDegrees, r.amount };
                if (r.count < 0 || !Fit(arrays, r.count))
                {
                    Fault("resource count " + r.count + " outside its arrays");
                    return;
                }
                if (resourceCount >= 0 && r.count != resourceCount) Fault("resource count changed from " + resourceCount + " to " + r.count);
                resourceCount = r.count;
                for (int i = 0; i < r.count; i++)
                {
                    if (!r.shown[i]) continue;
                    if (!Finite(r.x[i]) || !Finite(r.y[i]) || !Finite(r.z[i]) || !Finite(r.scale[i]) || !Finite(r.yawDegrees[i]) || !(r.amount[i] >= 0 && r.amount[i] <= 1))
                    {
                        Fault("resource " + i + " has a value that is not finite or an amount outside [0, 1]");
                        return;
                    }
                }
            }

            private void CheckBatch(QuadBatch b)
            {
                if (b == null)
                {
                    Fault("no overlay batch");
                    return;
                }
                if (b.vertexCount < 0 || b.vertexCount > QuadBatch.MAX_VERTICES || b.positionCount != b.vertexCount * 3 || b.colorCount != b.vertexCount * 4
                    || b.positionCount > b.positions.Length || b.colorCount > b.colors.Length || b.indexCount < 0 || b.indexCount % 3 != 0
                    || b.indexCount > b.indices.Length)
                {
                    Fault("overlay counts: " + b.vertexCount + " vertices, " + b.positionCount + " positions, " + b.colorCount + " colours, " + b.indexCount + " indices");
                    return;
                }
                CheckIndices("overlay", b.indices, b.indexCount, b.vertexCount);
                CheckFloats("overlay positions", b.positions, b.positionCount);
                if (b.boundsCenter.Length != 3 || b.boundsSize.Length != 3) Fault("overlay bounds arrays");
                for (int k = 0; k < 3 && k < b.boundsCenter.Length && k < b.boundsSize.Length; k++)
                {
                    if (!Finite(b.boundsCenter[k]) || !Finite(b.boundsSize[k]) || b.boundsSize[k] < 0) Fault("overlay bounds");
                }
            }

            private void CheckHud(HudFrame h)
            {
                if (h == null)
                {
                    Fault("no HUD frame");
                    return;
                }
                if (h.items == null || h.count < 0 || h.count > h.items.Length)
                {
                    Fault("HUD item count " + h.count);
                    return;
                }
                for (int i = 0; i < h.count; i++)
                {
                    HudItem item = h.items[i];
                    if (item == null)
                    {
                        Fault("HUD item " + i + " is null");
                        return;
                    }
                    if (!Finite(item.x) || !Finite(item.y) || !Finite(item.width) || !Finite(item.height) || item.width < 0 || item.height < 0)
                    {
                        Fault("HUD item " + i + " rectangle " + item.x + " " + item.y + " " + item.width + " " + item.height);
                        return;
                    }
                    if (item.kind == HudItemKind.Text && (item.text == null || item.fontSize <= 0)) Fault("HUD text " + i + " without text or size");
                    if (item.kind == HudItemKind.Image && item.image != "minimap") Fault("HUD image " + i + " is " + item.image);
                }
                MinimapRaster minimap = h.minimap;
                if (minimap == null || minimap.size <= 0 || minimap.pixels == null || minimap.pixels.Length != minimap.size * minimap.size * 4 || minimap.version < 1)
                {
                    Fault("minimap picture");
                }
            }

            private void CheckIndices(string name, int[] indices, int count, int vertexCount)
            {
                if (count % 3 != 0)
                {
                    Fault(name + " index count " + count);
                    return;
                }
                for (int i = 0; i < count; i++)
                {
                    if (indices[i] < 0 || indices[i] >= vertexCount)
                    {
                        Fault(name + " index " + i + " is " + indices[i] + " for " + vertexCount + " vertices");
                        return;
                    }
                }
            }

            private void CheckFloats(string name, float[] values, int count)
            {
                for (int i = 0; i < count; i++)
                {
                    if (!float.IsFinite(values[i]))
                    {
                        Fault(name + " value " + i + " is " + values[i]);
                        return;
                    }
                }
            }

            private static bool Fit(Array[] arrays, int count)
            {
                foreach (Array array in arrays)
                {
                    if (array == null || array.Length < count) return false;
                }
                return true;
            }

            private static double Length(double x, double y, double z)
            {
                return Math.Sqrt(x * x + y * y + z * z);
            }

            private static bool Finite(double value)
            {
                return double.IsFinite(value);
            }
        }
    }
}
