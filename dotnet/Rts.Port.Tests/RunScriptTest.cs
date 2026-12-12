// The test of the group "script" (docs/unity/unity-layer.md, section 7.7): ScriptedPerson plays a person's match
// through MatchApp with a test clock, twice. Each run must pass every step within ScriptedPerson.MAX_FRAMES frames,
// and the two runs must give the same replay: MatchApp is deterministic with a test clock.
// Changed runs then give the app a wrong input, a still clock or an error in one step: the script must fail in that
// step with its own text, so a script that accepts a wrong state cannot pass.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using Rts.Data;
using Rts.Play;
using Rts.Run;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class RunScriptTest
    {
        private const double CLIENT_WIDTH = 1920;
        private static readonly string[] STEP_NAMES = { "start", "box", "move", "build-button", "build-ground", "build-click", "select-hq", "train", "end" };

        // The step table of the scripted person (the class comment and the constants of ScriptedPerson): the move
        // order goes to the ground point (24, 18); the barracks goes to tile (22, 10), whose centre for a footprint
        // of 3 is (23.5, 11.5); the train button is "train:usa_cargo_hauler".
        private const double MOVE_X = 24;
        private const double MOVE_Z = 18;
        private const int BUILD_TILE_X = 22;
        private const int BUILD_TILE_Y = 10;
        private const double BARRACKS_CENTRE_X = 23.5;
        private const double BARRACKS_CENTRE_Z = 11.5;
        /// The centre of tile (22, 13) for a footprint of 3. The TypeScript buildRefusal of a barracks there is null
        /// from tick 0 to tick 600 of seed 4.
        private const double OTHER_CENTRE_Z = 14.5;
        private const string TRAIN_KEY = "train:usa_cargo_hauler";
        /// The move target of the replay may differ from (24, 18) by the error of the ground pick (0.25 / 256 world
        /// units, picking.ts) and the fixed point (1 / 1024).
        private const double MOVE_TOLERANCE = 0.01;
        /// HitTestModule.PICK_HEIGHT (hit-test.ts:5, internal to Rts.Core): a unit is picked at this height.
        private const double PICK_HEIGHT = 0.6;
        /// The changed run that adds a second train order presses the button this many frames after the first
        /// order: later than one HUD refresh (100 ms = 4 frames) and long before the harvester of 300 ticks is out.
        private const int SECOND_TRAIN_FRAMES = 8;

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
            CheckChangedRuns(files, report);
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
            CheckStepFrames(script.log, report, name);
            // At the end player 0 has its 2 start harvesters and the trained one, and the headquarters and the barracks.
            PlayerState player = app.State().players[MatchConfig.HUMAN_PLAYER];
            report.Check(player.units == 3 && player.structures == 2, name + ": player 0 at the end has 3 units and 2 structures",
                "units " + player.units + ", structures " + player.structures);
            run.replay = app.Replay();
            CheckReplayCommands(app, run.replay, report, name);
            return run;
        }

        /// The frames at which the steps pass, worked out from the step rules of ScriptedPerson:
        /// - start: frames 0 and 1 stay at tick 0, frame 2 has ticks, so start passes in frame 2;
        /// - box: press, drag, release in the next three frames, so box passes in frame 5;
        /// - move: press, release with the intent check, then the distance from the third frame on: >= box + 3;
        /// - build-button: press at the earliest in the next frame, then release and check: >= move + 2;
        /// - build-ground: the pointer moves in the next frame and the ghost is checked there: >= build-button + 1;
        /// - build-click: press, release with the intent check, then the structures: >= build-ground + 3;
        /// - select-hq: press, release and check, no wait: exactly build-click + 2;
        /// - train: press, release with the intent check, then the units: >= select-hq + 3;
        /// - end: the replay is checked in the next frame: exactly train + 1.
        /// The ticks of the log lines never go down.
        private static void CheckStepFrames(List<string> log, Report report, string name)
        {
            int[] frames = new int[STEP_NAMES.Length];
            int[] ticks = new int[STEP_NAMES.Length];
            bool parsed = log.Count == STEP_NAMES.Length;
            for (int k = 0; parsed && k < STEP_NAMES.Length; k++) parsed = ParseLogLine(log[k], STEP_NAMES[k], out frames[k], out ticks[k]);
            string detail = string.Join("; ", log);
            if (!parsed)
            {
                report.Fail(name + ": log lines \"<step> frame <f> tick <t>\"", detail);
                return;
            }
            bool ok = frames[0] == 2 && frames[1] == 5 && frames[2] >= frames[1] + 3 && frames[3] >= frames[2] + 2
                && frames[4] >= frames[3] + 1 && frames[5] >= frames[4] + 3 && frames[6] == frames[5] + 2
                && frames[7] >= frames[6] + 3 && frames[8] == frames[7] + 1;
            for (int k = 1; k < STEP_NAMES.Length; k++) ok = ok && ticks[k] >= ticks[k - 1];
            report.Check(ok, name + ": step frames follow the step rules", detail);
        }

        /// "<step> frame <f> tick <t>" with this step name and two integers.
        private static bool ParseLogLine(string line, string step, out int frame, out int tick)
        {
            frame = -1;
            tick = -1;
            string[] words = line.Split(' ');
            return words.Length == 5 && words[0] == step && words[1] == "frame" && words[3] == "tick"
                && int.TryParse(words[2], NumberStyles.None, CultureInfo.InvariantCulture, out frame)
                && int.TryParse(words[4], NumberStyles.None, CultureInfo.InvariantCulture, out tick);
        }

        /// The three commands of the replay carry what the steps asked for: a move of the two harvesters of player 0 to
        /// (24, 18), a barracks at tile (22, 10), a harvester from the headquarters of player 0. The script checks only
        /// the command types, and its move check (the mean distance goes down) also passes when the harvesters drive
        /// to the crystals at (27, 16) on their own.
        private static void CheckReplayCommands(MatchApp app, ReplayFile replay, Report report, string name)
        {
            Snapshot latest = app.view.latest;
            List<int> harvesters = OwnIds(latest, MatchDataModule.MATCH_FACTIONS[0].startHarvester);
            List<int> headquarters = OwnIds(latest, MatchDataModule.MatchTypeIndex("usa_headquarters"));
            List<string> texts = new List<string>();
            foreach (Command command in replay.commands) texts.Add(Lines.CommandText(command));
            string detail = string.Join("; ", texts);
            Command[] commands = replay.commands;
            if (commands.Length != 3)
            {
                report.Fail(name + ": replay commands", detail);
                return;
            }
            Command move = commands[0];
            bool moveOk = move.type == "move" && move.player == MatchConfig.HUMAN_PLAYER && move.units.Length == 2
                && move.units[0] != move.units[1] && harvesters.Contains(move.units[0]) && harvesters.Contains(move.units[1])
                && Math.Abs(ConvertModule.ToWorld(move.x) - MOVE_X) <= MOVE_TOLERANCE
                && Math.Abs(ConvertModule.ToWorld(move.y) - MOVE_Z) <= MOVE_TOLERANCE;
            report.Check(moveOk, name + ": replay move of both harvesters to (24, 18)", detail + "; own harvesters " + string.Join(",", harvesters));
            Command build = commands[1];
            bool buildOk = build.type == "build" && build.player == MatchConfig.HUMAN_PLAYER
                && build.typeIndex == MatchDataModule.MatchTypeIndex("usa_training_ground") && build.tileX == BUILD_TILE_X && build.tileY == BUILD_TILE_Y;
            report.Check(buildOk, name + ": replay build of a barracks at tile (22, 10)", detail);
            Command train = commands[2];
            bool trainOk = train.type == "train" && train.player == MatchConfig.HUMAN_PLAYER && headquarters.Count == 1
                && train.structure == headquarters[0] && train.typeIndex == MatchDataModule.MATCH_FACTIONS[0].startHarvester;
            report.Check(trainOk, name + ": replay train of a harvester at the headquarters", detail + "; own headquarters " + string.Join(",", headquarters));
        }

        /// The entity indices of the live entities of player 0 with this type, in row order.
        private static List<int> OwnIds(Snapshot snapshot, int typeIndex)
        {
            List<int> ids = new List<int>();
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] == MatchConfig.HUMAN_PLAYER && snapshot.typeIndex[row] == typeIndex) ids.Add(snapshot.id[row]);
            }
            return ids;
        }

        // ---- changed runs: the script must see a wrong state

        /// Each changed run plays the script and changes one thing that the app sees. The expected failure texts follow
        /// from the failure rule of ScriptedPerson ("<step>: <what was expected> / <what was seen>") and its steps;
        /// the frames follow from the step frames of CheckStepFrames.
        private static void CheckChangedRuns(MapFileBytes files, Report report)
        {
            int barracks = MatchDataModule.MatchTypeIndex("usa_training_ground");

            // A pause key in frame 1: after frame 1 the start step wants no pause. C# writes the bool true as "True".
            ChangedRun run = PlayChanged(files, false, p =>
            {
                if (p.frame == 1) p.input.AddKeyPressed("KeyP");
            });
            ExpectFailureAt(report, "script changed: a pause in frame 1", run, "start: tick 0 and no pause after frame 1 / tick 0, paused True", "", 1);

            // A clock that stands still: frame 2 runs no tick, so the start hold seems not to end.
            run = PlayChanged(files, true, p => { });
            ExpectFailureAt(report, "script changed: a still clock", run, "start: ticks after the start hold ended in frame 1 / tick 0 after frame 2", "", 2);

            // An error of the display before the first frame of the box step: its status is "ERROR: view.hud: x".
            run = PlayChanged(files, false, p =>
            {
                if (p.step == "box" && p.stepFrame == 0) p.app.ReportDisplayError("view.hud", "x");
            });
            ExpectFailureAt(report, "script changed: a display error", run, "box: no error / ERROR: view.hud: x", "", 3);

            // The app sees no left button in the box step: nothing is selected.
            run = PlayChanged(files, false, p =>
            {
                if (p.step == "box") NoButton(p.input.left);
            });
            ExpectFailureAt(report, "script changed: no box", run, "box: selection units ", " / selection none -", 5);

            // The box step becomes a click on one harvester: the selection is one unit, not both harvesters. The app sees
            // no button in the first two frames, then a press and a release in the last frame, at the pick pixel of the
            // latest snapshot. The harvesters drive about 2 pixels per tick, 3 ticks per frame: a pixel taken in the
            // first frame lies about 17 pixels off at the release, beyond the pick radius of 16 pixels.
            run = PlayChanged(files, false, p =>
            {
                if (p.step != "box") return;
                NoButton(p.input.left);
                if (p.stepFrame != 2) return;
                MovePointer(p.input, HarvesterPixel(p.app));
                p.input.left.pressed = true;
                p.input.left.released = true;
            });
            string seen = SeenPart(run.failure);
            bool oneUnit = run.failure != null && run.failure.StartsWith("box: selection units ", StringComparison.Ordinal)
                && seen != null && seen.StartsWith("selection units ", StringComparison.Ordinal) && seen.IndexOf(',') < 0
                && seen != "selection units -" && run.failureFrame == 5;
            report.Check(oneUnit, "script changed: a click on one harvester", (run.failure ?? "null") + " at frame " + run.failureFrame
                + " / expected box: selection units <both> / selection units <one> at frame 5");

            // The app sees no right button in the move step: no intent is sent.
            run = PlayChanged(files, false, p =>
            {
                if (p.step == "move") NoButton(p.input.right);
            });
            ExpectFailureAt(report, "script changed: no move order", run, "move: 1 intent sent / 0 intents sent", "", 7);

            // The app sees no left button in the build-button step: the mode stays idle.
            run = PlayChanged(files, false, p =>
            {
                if (p.step == "build-button") NoButton(p.input.left);
            });
            ExpectFailure(report, "script changed: no build button", run, "build-button: mode place of type " + barracks + " / mode idle ", "");

            // The pointer goes 3 tiles below the build point in the build-ground step: the ghost is at tile (22, 13), where a
            // barracks fits, so only the tile check of the step can refuse it. The step waits 60 frames from the frame
            // after build-button passed, so it fails 60 frames after that pass.
            run = PlayChanged(files, false, p =>
            {
                if (p.step == "build-ground") MovePointer(p.input, GroundPixel(p.app, BARRACKS_CENTRE_X, OTHER_CENTRE_Z));
            });
            ExpectFailureAfter(report, "script changed: the ghost elsewhere", run,
                "build-ground: mode place at tile (22, 10) with no refusal within 60 frames / mode place type " + barracks + " tile ", "", "build-button", 60);

            // The build click becomes Escape: the mode is idle, but no build intent was sent.
            run = PlayChanged(files, false, p =>
            {
                if (p.step != "build-click") return;
                NoButton(p.input.left);
                if (p.stepFrame == 0) p.input.AddKeyPressed("Escape");
            });
            ExpectFailureAfter(report, "script changed: Escape for the build click", run,
                "build-click: 2 intents sent and mode idle / 1 intents sent, mode idle ", "", "build-ground", 2);

            // The build click is made with Shift: the build intent is sent, but the mode stays place (controller.ts:178).
            run = PlayChanged(files, false, p =>
            {
                if (p.step == "build-click" && p.stepFrame == 0) p.input.shift = true;
            });
            ExpectFailureAfter(report, "script changed: a build click with Shift", run,
                "build-click: 2 intents sent and mode idle / 2 intents sent, mode place type " + barracks + " ", "", "build-ground", 2);

            // The select-hq click lands on the new barracks: a structure is selected, but not the headquarters.
            run = PlayChanged(files, false, p =>
            {
                if (p.step == "select-hq") MovePointer(p.input, GroundPixel(p.app, BARRACKS_CENTRE_X, BARRACKS_CENTRE_Z));
            });
            ExpectFailureAfter(report, "script changed: the barracks selected", run,
                "select-hq: selection structure usa_headquarters / selection structure ", ":usa_training_ground", "build-click", 2);

            // The app sees no left button in the train step: no train intent.
            run = PlayChanged(files, false, p =>
            {
                if (p.step == "train") NoButton(p.input.left);
            });
            ExpectFailure(report, "script changed: no train click", run, "train: 3 intents sent / 2 intents sent", "");

            // A pause key in the first frame after the train intent: no tick runs, so the 450-tick wait never ends and
            // the script fails in the last frame, 2399.
            bool pauseSent = false;
            run = PlayChanged(files, false, p =>
            {
                if (pauseSent || p.step != "train" || p.app.State().intentsSent != 3) return;
                p.input.AddKeyPressed("KeyP");
                pauseSent = true;
            });
            ExpectFailureAt(report, "script changed: a pause while the harvester trains", run,
                "train: every step within 2400 frames / not done after frame 2399", "", 2399);

            // A second click on the train button while the first harvester trains: the replay has four commands.
            int sinceTrain = -1;
            ScreenPoint trainButton = null;
            run = PlayChanged(files, false, p =>
            {
                if (p.step != "train") return;
                if (sinceTrain < 0)
                {
                    if (p.app.State().intentsSent != 3) return;
                    sinceTrain = 0;
                }
                else
                {
                    sinceTrain++;
                }
                if (sinceTrain == SECOND_TRAIN_FRAMES)
                {
                    HudRegion region = p.app.hud.FindRegion(TRAIN_KEY);
                    if (region == null || !region.enabled) return;
                    trainButton = new ScreenPoint { x = region.x + region.width / 2, y = region.y + region.height / 2 };
                    MovePointer(p.input, trainButton);
                    p.input.left.pressed = true;
                    p.input.left.held = true;
                }
                else if (sinceTrain == SECOND_TRAIN_FRAMES + 1 && trainButton != null)
                {
                    MovePointer(p.input, trainButton);
                    p.input.left.released = true;
                    p.input.left.held = false;
                }
            });
            report.Check(trainButton != null && run.app.State().intentsSent == 4, "script changed: a second train click was sent",
                "button " + (trainButton == null ? "not found" : "found") + ", intents " + run.app.State().intentsSent);
            ExpectFailureAfter(report, "script changed: a second train order", run,
                "end: replay commands move,build,train / replay commands move,build,train,train", "", "train", 1);
        }

        /// The part after " / " of a failure text, or null.
        private static string SeenPart(string failure)
        {
            if (failure == null) return null;
            int slash = failure.IndexOf(" / ", StringComparison.Ordinal);
            return slash < 0 ? null : failure.Substring(slash + 3);
        }

        /// The failure starts with `prefix` and ends with `suffix`, in any frame.
        private static void ExpectFailure(Report report, string name, ChangedRun run, string prefix, string suffix)
        {
            report.Check(FailureMatches(run, prefix, suffix), name, (run.failure ?? "null") + " / expected " + prefix + "..." + suffix);
        }

        /// The failure starts with `prefix`, ends with `suffix` and appears in this frame.
        private static void ExpectFailureAt(Report report, string name, ChangedRun run, string prefix, string suffix, int frame)
        {
            report.Check(FailureMatches(run, prefix, suffix) && run.failureFrame == frame, name,
                (run.failure ?? "null") + " at frame " + run.failureFrame + " / expected " + prefix + "..." + suffix + " at frame " + frame);
        }

        /// The failure starts with `prefix`, ends with `suffix` and appears `frames` frames after the log line of `step`.
        private static void ExpectFailureAfter(Report report, string name, ChangedRun run, string prefix, string suffix, string step, int frames)
        {
            int passFrame = -1;
            foreach (string line in run.log)
            {
                if (ParseLogLine(line, step, out int frame, out int _)) passFrame = frame;
            }
            if (passFrame < 0)
            {
                report.Fail(name, "no log line of step " + step + ": " + string.Join("; ", run.log) + "; failure " + (run.failure ?? "null"));
                return;
            }
            ExpectFailureAt(report, name, run, prefix, suffix, passFrame + frames);
        }

        private static bool FailureMatches(ChangedRun run, string prefix, string suffix)
        {
            return run.failure != null && run.failure.StartsWith(prefix, StringComparison.Ordinal) && run.failure.EndsWith(suffix, StringComparison.Ordinal);
        }

        /// The app sees neither a press, a hold nor a release of this button in the frame.
        private static void NoButton(InputButton button)
        {
            button.held = false;
            button.pressed = false;
            button.released = false;
        }

        private static void MovePointer(InputFrame input, ScreenPoint point)
        {
            if (point == null) throw new InvalidOperationException("script changed run: the pointer target is behind the camera");
            input.pointerX = point.x;
            input.pointerY = point.y;
            input.pointerInside = true;
        }

        /// The pixel of a ground point, as the script computes it.
        private static ScreenPoint GroundPixel(MatchApp app, double x, double z)
        {
            return app.camera.Project(x, app.camera.HeightAt(x, z), z);
        }

        /// The pick pixel of the first harvester of player 0 in the latest snapshot.
        private static ScreenPoint HarvesterPixel(MatchApp app)
        {
            Snapshot latest = app.view.latest;
            for (int row = 0; row < latest.count; row++)
            {
                if (latest.owner[row] != MatchConfig.HUMAN_PLAYER || latest.typeIndex[row] != MatchDataModule.MATCH_FACTIONS[0].startHarvester) continue;
                double x = ConvertModule.ToWorld(latest.x[row]);
                double z = ConvertModule.ToWorld(latest.y[row]);
                return app.camera.Project(x, app.camera.HeightAt(x, z) + PICK_HEIGHT, z);
            }
            throw new InvalidOperationException("script changed run: player 0 has no harvester");
        }

        /// One changed run: frame f at f * FRAME_MS (or at 0 with a still clock); `change` may change the script's input
        /// after Next and before MatchApp.Frame. The script itself never sees the change.
        private static ChangedRun PlayChanged(MapFileBytes files, bool stillClock, Action<FrameProbe> change)
        {
            TestClock clock = new TestClock();
            MatchApp app = new MatchApp(ScriptedPerson.Config(), files, CLIENT_WIDTH, clock.Read);
            ScriptedPerson script = new ScriptedPerson(CLIENT_WIDTH);
            ChangedRun run = new ChangedRun { app = app, log = script.log };
            FrameProbe probe = new FrameProbe { app = app };
            FrameOutput previous = null;
            for (int f = 0; f < ScriptedPerson.MAX_FRAMES; f++)
            {
                clock.now = stillClock ? 0 : f * ScriptedPerson.FRAME_MS;
                InputFrame input = script.Next(app, previous);
                probe.stepFrame = script.step == probe.step ? probe.stepFrame + 1 : 0;
                probe.step = script.step;
                probe.frame = f;
                probe.input = input;
                change(probe);
                FrameOutput output = app.Frame(input, clock.now);
                script.Observe(app, output);
                previous = output;
                if (script.failure != null)
                {
                    run.failure = script.failure;
                    run.failureFrame = f;
                    break;
                }
                if (script.done) break;
            }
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

        /// What a change of a changed run sees of one frame, after the script's Next.
        private sealed class FrameProbe
        {
            public int frame;      // the frame index
            public string step;    // the script's step at Next
            public int stepFrame;  // frames since the step began: 0 in its first frame
            public MatchApp app;
            public InputFrame input; // the script's input; a change goes to the app only
        }

        private sealed class ChangedRun
        {
            public MatchApp app;
            public List<string> log;
            public string failure;        // the script's failure, or null
            public int failureFrame = -1; // the frame whose Observe set the failure
        }
    }
}
