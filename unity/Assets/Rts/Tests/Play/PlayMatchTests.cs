// The play-mode tests of the match (docs/unity/unity-layer.md, section 7.7).
//
// Each test puts one MatchBoot into the scene with test options: a config, a 1920 x 1080 render target, a
// clock and an input source. MatchBoot reads the options in Start, so the test sets them right after
// AddComponent. Each test writes a states file and its pictures to unity/Report/play/, also when it fails,
// and the test round (tools/unity/run.mjs) reads them into its report.
//
// 1. A watched match of seed 4 at the highest speed, with the real clock, to its end. The result must be
//    the line of seed 4 in dotnet/oracle/engine-match-hashes.jsonl. The max-speed budget of the runner reads
//    the clock while it runs, so this test cannot use a clock that stands still within a frame.
// 2. The scripted match of a person (Rts.Run.ScriptedPerson, the same script as in CI) with the clock
//    frame * ScriptedPerson.FRAME_MS, so that it sees the same frames as the CI run. Pictures at the ticks
//    of ScriptedPerson.PICTURE_TICKS. When the script is done first, the match runs on with empty input.
// 3. The projection of Rts.Run.MatchCamera against Unity's camera: for a grid of client points, the ground
//    point under it, and points 1 and 3 units above it, must land within half a pixel. The test also checks
//    the ray of each point, the axes of the camera and its aspect.
// 4. A watched match on Paris (seed 4, highest speed) for PARIS_TICKS: the map loads and plays without an error, and a
//    computer player takes a capture point (a picture of it from the game camera).
//
// A logged error fails a test. The test counts the logged errors itself and fails at its end, so that a part
// error does not stop the match: the states file then shows every part that is off. MatchBoot logs every error
// of a part, so a part that throws fails the test. The tests cannot make missing assets: the steps "models" and
// "match" of the test round make them first.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using NUnit.Framework;
using Rts.Game;
using Rts.Matches;
using Rts.Play;
using Rts.Run;
using Rts.Sim;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.TestTools;

namespace Rts.Tests.Play
{
    [TestFixture]
    public sealed class PlayMatchTests
    {
        public const int WIDTH = 1920;              // the picture size of the test round (run.mjs)
        public const int HEIGHT = 1080;
        public const int LARGE_WIDTH = 2560;        // the size of the one larger picture (LargePicture)
        public const int LARGE_HEIGHT = 1440;
        public const int WATCH_SEED = 4;            // the seed of the watched match and of the projection check
        public const string MAP = "spike-crossing";
        public const int WATCH_TIMEOUT_MS = 900000;      // 15 minutes
        public const int SCRIPTED_TIMEOUT_MS = 1800000;  // 30 minutes
        public const int PROJECTION_TIMEOUT_MS = 300000; // 5 minutes
        public const string PARIS_MAP = "paris";
        public const int PARIS_TICKS = 3 * 60 * 30;       // 3 minutes of match: both base pumps are taken by about 1 minute 20
        public const int PARIS_TIMEOUT_MS = 600000;       // 10 minutes
        public const int WATCH_MAX_FRAMES = 100000;      // a guard; the match needs far fewer frames
        public const int START_MAX_FRAMES = 600;         // frames to wait for the first FrameOutput
        public const double PROJECTION_TOLERANCE_PX = 0.5;

        /// The render target: the descriptor of Rts.Editor.Shots.Capture.
        private const GraphicsFormat COLOR_FORMAT = GraphicsFormat.R8G8B8A8_SRGB;
        private const int DEPTH_BITS = 24;

        /// The projection check: a fixed clock step, the frames before the check, and a grid of
        /// GRID_COLUMNS x GRID_ROWS client points at the centres of equal cells (96 + 192 i, 108 + 216 j at 1920 x 1080).
        private const double PROJECTION_FRAME_MS = 1000.0 / 60.0;
        private const int PROJECTION_FRAMES = 3;
        private const int GRID_COLUMNS = 10;
        private const int GRID_ROWS = 5;
        /// World units above the ground point of each grid point.
        private static readonly double[] ABOVE_GROUND = { 0, 1, 3 };
        private const double RAY_TOLERANCE_RADIANS = 1e-4;
        private const double AXIS_TOLERANCE = 1e-5;
        private const double ASPECT_TOLERANCE = 1e-5;
        /// Faults named in the text of a failed projection check; the count names the rest.
        private const int LISTED_FAULTS = 10;

        private const string ORACLE_FILE = "engine-match-hashes.jsonl";

        private GameObject root;
        private MatchBoot boot;
        private RenderTexture target;
        /// The run whose states file is not written yet.
        private PlayRun current;
        /// The error, exception and assert messages logged since the set-up, from any thread.
        private int errorLogs;
#if UNITY_EDITOR
        private bool previousAsync;
#endif

        /// Starts the count of logged errors. Compiles every shader before it draws, so that no picture shows the
        /// placeholder shader.
        [SetUp]
        public void PrepareTest()
        {
            current = null;
            errorLogs = 0;
            Application.logMessageReceivedThreaded += CountError;
#if UNITY_EDITOR
            previousAsync = UnityEditor.ShaderUtil.allowAsyncCompilation;
            UnityEditor.ShaderUtil.allowAsyncCompilation = false;
#endif
        }

        /// Writes the states file when the test framework stopped the test before its end. Then destroys the match,
        /// and the render target once the camera that draws into it is gone.
        [UnityTearDown]
        public IEnumerator DestroyMatch()
        {
            Application.logMessageReceivedThreaded -= CountError;
            // The test framework never disposes a stopped test, so Drive cannot write the file in that case.
            if (current != null)
            {
                current.Fail("the test framework stopped the test before its end, for example at its time limit; see the result file");
                WriteStates();
            }
            // The camera lets go of the target first, so that no camera holds the target when it is released.
            if (boot != null && boot.matchCamera != null) boot.matchCamera.targetTexture = null;
            if (root != null) UnityEngine.Object.Destroy(root);
            root = null;
            boot = null;
            // Destroy acts at the end of the frame; MatchBoot.OnDestroy then destroys its camera.
            yield return null;
            if (target != null)
            {
                target.Release();
                UnityEngine.Object.Destroy(target);
                target = null;
            }
#if UNITY_EDITOR
            UnityEditor.ShaderUtil.allowAsyncCompilation = previousAsync;
#endif
            yield return null;
        }

        [UnityTest, Timeout(WATCH_TIMEOUT_MS)]
        public IEnumerator WatchedMatchEndsAsTheOracleSays()
        {
            return Drive(new PlayRun("watch"), WatchSteps);
        }

        [UnityTest, Timeout(SCRIPTED_TIMEOUT_MS)]
        public IEnumerator ScriptedMatchOfAPersonPlays()
        {
            return Drive(new PlayRun("scripted"), ScriptedSteps);
        }

        [UnityTest, Timeout(PROJECTION_TIMEOUT_MS)]
        public IEnumerator ProjectionMatchesUnity()
        {
            return Drive(new PlayRun("projection"), ProjectionSteps);
        }

        [UnityTest, Timeout(PARIS_TIMEOUT_MS)]
        public IEnumerator ParisMatchPlays()
        {
            return Drive(new PlayRun("paris"), ParisSteps);
        }

        // ---- test 1

        private IEnumerator WatchSteps(PlayRun run)
        {
            MatchConfig config = MatchConfig.Create(WATCH_SEED, MAP, true, ProtocolModule.SPEED_MAX, null);
            Begin(config, null, EmptyInput());
            for (int waited = 0; WaitingForStart(waited); waited++) yield return null;
            Picture(run, "watch-start.png");
            BasePicture(run);
            TreePictures();

            bool endPicture = false;
            // The close-up: in the first frame with a tank within CLOSEUP_REACH of a structure (or, when the match is over,
            // the nearest pair), the camera is put at the closest zoom over the pair and drawn in that same frame, then put
            // back. The camera is view only; nothing of the match changes.
            bool closeupDone = false;
            // The defence close-up (milestone-1 slice 4): the first defence that has turned its turret toward a target.
            bool defenceDone = false;
            // The capture points (milestone-1 slice 5): a point being captured with its ring, and an owned point.
            bool captureDone = false, ownedDone = false;
            // The research progress (milestone-1 slice 6): the first tech building at least a quarter into an upgrade.
            bool researchDone = false;
            // Aircraft (milestone-1 slice 8): a helicopter in flight, banked; two jets parked on the pads of one building; an
            // anti-air unit on the ground firing at an aircraft.
            bool flightDone = false, padsDone = false, antiAirDone = false;
            // Veterancy (milestone-1 slice 7): the first unit at level 2 or more, with its rank stripes.
            bool veteranDone = false;
            while (true)
            {
                FrameOutput output = boot.lastOutput;
                if (boot.app != null && output.units != null)
                {
                    double ax, az;
                    if (!flightDone && BankedHelicopterSpot(output, out ax, out az))
                    {
                        CloseupPicture(run, "air-flight.png", ax, az);
                        flightDone = true;
                    }
                    if (!padsDone && JetsOnPadsSpot(output, out ax, out az))
                    {
                        CloseupPicture(run, "air-pads.png", ax, az);
                        padsDone = true;
                    }
                    if (!antiAirDone && AntiAirSpot(boot.app, out ax, out az))
                    {
                        CloseupPicture(run, "air-antiair.png", ax, az);
                        antiAirDone = true;
                    }
                }
                if (!veteranDone && boot.app != null && VeteranSpot(boot.app.view.latest, boot.app.unitTypes, 2, out double vx, out double vz))
                {
                    CloseupPicture(run, "veteran.png", vx, vz);
                    veteranDone = true;
                }
                if (!captureDone && boot.app != null && output.points != null)
                {
                    for (int k = 0; k < output.points.count && !captureDone; k++)
                    {
                        if (!output.points.ringShown[k] || output.points.ringFraction[k] < 0.25) continue;
                        CloseupPicture(run, "capture.png", output.points.x[k], output.points.z[k]);
                        captureDone = true;
                    }
                }
                if (!researchDone && boot.app != null && ResearchSpot(boot.app, 0.25, out double rx, out double rz))
                {
                    CloseupPicture(run, "research.png", rx, rz);
                    researchDone = true;
                }
                if (!ownedDone && boot.app != null && output.points != null)
                {
                    for (int k = 0; k < output.points.count && !ownedDone; k++)
                    {
                        if (output.points.owner[k] < 0 || output.points.ringShown[k]) continue;
                        CloseupPicture(run, "point-owned.png", output.points.x[k], output.points.z[k]);
                        ownedDone = true;
                    }
                }
                if (!defenceDone && boot.app != null)
                {
                    double dx, dz;
                    if (DefenceSpot(output, out dx, out dz))
                    {
                        CloseupPicture(run, "defence.png", dx, dz);
                        defenceDone = true;
                    }
                }
                if (!closeupDone && boot.app != null)
                {
                    double tx, tz;
                    if (CloseupSpot(output, output.over ? double.MaxValue : CLOSEUP_REACH, out tx, out tz))
                    {
                        MatchCamera camera = boot.app.camera;
                        double watchX = camera.target.x, watchZ = camera.target.z, watchRadius = camera.radius;
                        CameraPose pose = new CameraPose();
                        camera.LookAt(tx, tz);
                        camera.SetRadius(MatchCamera.MIN_RADIUS);
                        camera.WritePose(pose);
                        boot.ApplyPose(pose);
                        Picture(run, "closeup.png");
                        camera.LookAt(watchX, watchZ);
                        camera.SetRadius(watchRadius);
                        camera.WritePose(pose);
                        boot.ApplyPose(pose);
                        closeupDone = true;
                    }
                    else if (output.over) closeupDone = true; // no tank or no structure left: no close-up
                }
                if (output.over && !endPicture && closeupDone)
                {
                    Picture(run, "watch-end.png");
                    endPicture = true;
                }
                if (output.result != null && endPicture) break;
                if (boot.frames >= WATCH_MAX_FRAMES)
                {
                    run.Fail("the match did not end within " + WATCH_MAX_FRAMES + " frames; last tick " + output.tick);
                    break;
                }
                yield return null;
                if (boot.app == null)
                {
                    run.Fail("MatchApp.Frame threw after frame " + output.frame + "; see the log");
                    break;
                }
            }
            FrameOutput end = boot.lastOutput;
            run.details.AddNumber("frames", boot.frames);
            run.details.AddNumber("tick", end.tick);
            run.details.AddBool("over", end.over);
            EndFacts expected = ReadOracleEnd(WATCH_SEED);
            if (end.result == null)
            {
                run.details.AddNull("result");
            }
            else
            {
                EndFacts actual = EndFacts.Of(end.result);
                run.details.AddObject("result", actual.Json());
                if (actual.Text() != expected.Text())
                {
                    run.Fail("the match ended with " + actual.Text() + "; the oracle says " + expected.Text());
                }
                if (!end.over) run.Fail("the runner reported the end, but the last snapshot is not over (tick " + end.tick + ")");
            }
            run.details.AddObject("expected", expected.Json());
        }

        // ---- test 4

        private IEnumerator ParisSteps(PlayRun run)
        {
            MatchConfig config = MatchConfig.Create(WATCH_SEED, PARIS_MAP, true, ProtocolModule.SPEED_MAX, null);
            Begin(config, null, EmptyInput());
            for (int waited = 0; WaitingForStart(waited); waited++) yield return null;
            Picture(run, "paris-start.png");
            bool ownedDone = false;
            int points = 0;
            while (true)
            {
                FrameOutput output = boot.lastOutput;
                if (output.points != null) points = output.points.count;
                if (!ownedDone && boot.app != null && output.points != null)
                {
                    for (int k = 0; k < output.points.count && !ownedDone; k++)
                    {
                        if (output.points.owner[k] < 0 || output.points.ringShown[k]) continue;
                        CloseupPicture(run, "paris-point.png", output.points.x[k], output.points.z[k]);
                        ownedDone = true;
                    }
                }
                if (output.tick >= PARIS_TICKS || output.over) break;
                if (boot.frames >= WATCH_MAX_FRAMES)
                {
                    run.Fail("Paris did not reach tick " + PARIS_TICKS + " within " + WATCH_MAX_FRAMES + " frames; last tick " + output.tick);
                    break;
                }
                yield return null;
                if (boot.app == null)
                {
                    run.Fail("MatchApp.Frame threw after frame " + output.frame + "; see the log");
                    break;
                }
            }
            FrameOutput end = boot.lastOutput;
            run.details.AddNumber("frames", boot.frames);
            run.details.AddNumber("tick", end.tick);
            run.details.AddNumber("points", points);
            run.details.AddBool("pointOwned", ownedDone);
            if (points != 6) run.Fail("Paris has " + points + " capture points, expected 6");
            if (!ownedDone) run.Fail("no computer player took a capture point on Paris by tick " + end.tick);
        }

        // ---- test 2

        private IEnumerator ScriptedSteps(PlayRun run)
        {
            ScriptedPerson script = new ScriptedPerson(InputFrame.ClientWidthOf(WIDTH, HEIGHT));
            // After the script is done, the match runs on with empty input until the last picture tick.
            MatchInputSource idle = EmptyInput();
            // MatchBoot counts its frames after each Update, so inside Update number k the clock reads k * FRAME_MS.
            Begin(ScriptedPerson.Config(), () => boot.frames * ScriptedPerson.FRAME_MS,
                (app, last) => script.done ? idle(app, last) : script.Next(app, last));
            // The research buttons picture (slice 6) moves the pointer after the script: it sets `idle` again.
            for (int waited = 0; WaitingForStart(waited); waited++) yield return null;

            int[] pictureTicks = ScriptedPerson.PICTURE_TICKS;
            List<ReportJson> shots = new List<ReportJson>();
            int nextPicture = 0;
            int seenFrames = boot.frames;
            // The mean wall time of a frame, without the frames that wrote a picture: the cost of the match and its display.
            double frameSeconds = 0;
            int timedFrames = 0;
            float frameStart = Time.realtimeSinceStartup;
            bool pictureFrame = false;
            if (seenFrames != 1)
            {
                run.Fail("MatchBoot ran " + seenFrames + " frames before the first step of the test; the script must see every frame");
            }
            else
            {
                script.Observe(boot.app, boot.lastOutput);
            }
            while (run.fault == null)
            {
                FrameOutput output = boot.lastOutput;
                while (nextPicture < pictureTicks.Length && output.tick >= pictureTicks[nextPicture])
                {
                    string name = "scripted-tick-" + pictureTicks[nextPicture].ToString("D6", CultureInfo.InvariantCulture) + ".png";
                    Picture(run, name);
                    ReportJson shot = new ReportJson();
                    shot.AddNumber("frame", output.frame);
                    shot.AddNumber("tick", output.tick);
                    shot.AddText("picture", "play/" + name);
                    shots.Add(shot);
                    nextPicture++;
                    pictureFrame = true;
                }
                if (script.failure != null)
                {
                    run.Fail("step " + script.step + ": " + script.failure + " (frame " + output.frame + ", tick " + output.tick + ")");
                    break;
                }
                // The script may finish before the last picture tick: the match then runs on with empty input.
                if (script.done && nextPicture == pictureTicks.Length) break;
                if (boot.frames >= ScriptedPerson.MAX_FRAMES)
                {
                    if (script.done)
                    {
                        run.Fail("the match reached tick " + output.tick + " in " + ScriptedPerson.MAX_FRAMES + " frames; no picture at tick " + pictureTicks[nextPicture]);
                    }
                    else
                    {
                        run.Fail("the script did not finish within " + ScriptedPerson.MAX_FRAMES + " frames; step " + script.step + ", tick " + output.tick);
                    }
                    break;
                }
                frameStart = Time.realtimeSinceStartup;
                yield return null;
                if (!pictureFrame)
                {
                    frameSeconds += Time.realtimeSinceStartup - frameStart;
                    timedFrames++;
                }
                pictureFrame = false;
                if (boot.app == null)
                {
                    run.Fail("MatchApp.Frame threw after frame " + output.frame + "; see the log");
                    break;
                }
                if (boot.frames != seenFrames + 1)
                {
                    run.Fail("MatchBoot ran " + (boot.frames - seenFrames) + " frames between two steps of the test; the script must see every frame");
                    break;
                }
                seenFrames = boot.frames;
                if (!script.done) script.Observe(boot.app, boot.lastOutput);
            }
            Picture(run, "scripted-end.png");
            if (boot.app != null) yield return LargePicture("scripted-end-1440.png");
            if (boot.app != null && run.fault == null)
            {
                // The army list: the HQ as army 1, the viewer's units as army 2, then nothing selected.
                Controller controller = boot.app.controller;
                Snapshot snapshot = boot.app.view.latest;
                List<int> units = new List<int>();
                for (int row = 0; row < snapshot.count; row++)
                {
                    if (snapshot.owner[row] == boot.app.viewer && boot.app.unitTypes[snapshot.typeIndex[row]].structure == null) units.Add(row);
                }
                controller.AssignGroup(1);
                controller.BoxSelect(units.ToArray(), false);
                controller.AssignGroup(2);
                controller.Cancel();
                for (int i = 0; i < 40 && boot.app != null; i++) yield return null;
                Picture(run, "scripted-armies.png");
            }
            if (boot.app != null && run.fault == null) yield return ZoomPictures();
            if (boot.app != null && run.fault == null)
            {
                // Milestone-1 slice 6: a Research Lab of the person (put in by the test: the script builds none), selected,
                // with the pointer on its first research button: the buttons and the tooltip with the exact effect text.
                // Then the research starts and the lab shows its progress. After the oracle checks: the match is free.
                int lab = PlaceResearchLab(boot.app);
                for (int i = 0; i < 20 && boot.app != null; i++) yield return null;
                int row = boot.app == null ? -1 : RowOfEntity(boot.app.view.latest, lab);
                if (row >= 0)
                {
                    boot.app.controller.LeftClick(new Hit { kind = "entity", row = row }, false);
                    for (int i = 0; i < 10 && boot.app != null; i++) yield return null;
                    HudRegion button = boot.app == null ? null : boot.app.hud.FindRegion("train:usa_smart_grid");
                    if (button == null) run.Fail("the selected Research Lab shows no research button train:usa_smart_grid");
                    else
                    {
                        idle = PointerInput(button.x + button.width / 2, button.y + button.height / 2);
                        for (int i = 0; i < 30 && boot.app != null; i++) yield return null;
                        Picture(run, "research-buttons.png");
                        boot.app.controller.Train(boot.app.unitTypes.Length + IndexOfUpgrade("usa_smart_grid"));
                        idle = EmptyInput();
                        for (int i = 0; i < 240 && boot.app != null; i++) yield return null;
                        Snapshot latest = boot.app.view.latest;
                        int labRow = RowOfEntity(latest, lab);
                        if (labRow >= 0) CloseupPicture(run, "research-progress.png", latest.x[labRow] / (double)ConstantsModule.FP_ONE, latest.y[labRow] / (double)ConstantsModule.FP_ONE);
                        // Cancel with a full refund: a second research joins the queue; a right click on its
                        // button takes it out of the queue, and the 1000 paid drops under the credits as "+1000".
                        boot.app.controller.Train(boot.app.unitTypes.Length + IndexOfUpgrade("usa_long_range_optics"));
                        for (int i = 0; i < 10 && boot.app != null; i++) yield return null;
                        latest = boot.app == null ? null : boot.app.view.latest;
                        labRow = latest == null ? -1 : RowOfEntity(latest, lab);
                        HudRegion optics = boot.app == null ? null : boot.app.hud.FindRegion("train:usa_long_range_optics");
                        if (labRow < 0 || optics == null || latest.queueLength[labRow] < 1) run.Fail("no research waits in the Research Lab to cancel");
                        else
                        {
                            int queued = latest.queueLength[labRow];
                            int credits = latest.credits[boot.app.viewer ?? 0];
                            double cx = optics.x + optics.width / 2, cy = optics.y + optics.height / 2;
                            boot.app.hud.PointerDown(MatchInput.RIGHT_BUTTON, cx, cy);
                            boot.app.hud.PointerUp(MatchInput.RIGHT_BUTTON, cx, cy);
                            for (int i = 0; i < 8 && boot.app != null; i++) yield return null;
                            Picture(run, "cancel-refund.png");
                            latest = boot.app == null ? null : boot.app.view.latest;
                            labRow = latest == null ? -1 : RowOfEntity(latest, lab);
                            if (labRow < 0 || latest.queueLength[labRow] != queued - 1) run.Fail("a right click on a queued research button did not cancel it");
                            else if (latest.credits[boot.app.viewer ?? 0] - credits < 1000) run.Fail("the cancelled research did not refund its 1000 credits");
                        }
                        if (boot.app != null && run.fault == null && boot.app.seeps != null && boot.app.seeps.Length >= 2)
                        {
                            // The oil seep look: the two seeps nearest the person's first structure, one bare and one under an
                            // Oil Well that the test puts there (after the oracle checks: the match is free). View only.
                            int[] near = NearestSeeps(boot.app);
                            Rts.Matches.MatchMapPlayer bare = boot.app.seeps[near[0]], under = boot.app.seeps[near[1]];
                            WorldState world = WorldOf(boot.app);
                            try { StructuresModule.SpawnStructure(world, Rts.Data.MatchDataModule.MatchTypeIndex("usa_oil_well"), boot.app.viewer ?? 0, under.tileX, under.tileY); }
                            catch (SimException e) { run.details.AddText("oilWell", e.Message); } // a structure stands there already
                            for (int i = 0; i < 20 && boot.app != null; i++) yield return null;
                            if (boot.app != null) CloseupPicture(run, "oil-seep.png", bare.tileX + 0.5, bare.tileY + 0.5);
                            if (boot.app != null) CloseupPicture(run, "oil-seep-well.png", under.tileX + 1, under.tileY + 1);
                        }
                    }
                }
            }
            if (boot.app != null && run.fault == null)
            {
                // Milestone-1 slice 7: three armed units of the person's faction put in by the test next to its first
                // structure and promoted (Proven, Seasoned, Ace; the script keeps no armed unit), the Proven one selected: its rank stripes, the promotion
                // glow and the "Veterancy" line of the selection panel. After the oracle checks: the match is free.
                int veteran = PromoteUnits(boot.app);
                for (int i = 0; i < 3 && boot.app != null; i++) yield return null;
                int row = boot.app == null ? -1 : RowOfEntity(boot.app.view.latest, veteran);
                if (row >= 0)
                {
                    boot.app.controller.LeftClick(new Hit { kind = "entity", row = row }, false);
                    for (int i = 0; i < 10 && boot.app != null; i++) yield return null;
                    Snapshot latest = boot.app.view.latest;
                    int now = RowOfEntity(latest, veteran);
                    EntityRef[] picked = boot.app.controller.selection;
                    if (picked.Length != 1 || picked[0].id != veteran) run.Fail("the click did not select the promoted unit");
                    if (now >= 0) CloseupPicture(run, "veteran-panel.png", latest.x[now] / (double)ConstantsModule.FP_ONE, latest.y[now] / (double)ConstantsModule.FP_ONE);
                }
                else run.Fail("the test could not put in the units to promote");
            }

            if (boot.app != null && run.fault == null) yield return CommandBarAndRally(run);
            if (boot.app != null && run.fault == null) yield return OrdersPictures(run);

            if (boot.app != null && run.fault == null)
            {
                // Milestone-1 slice 10: a Glide Strike Silo for each side (put in by the test). The enemy's is about to
                // pass 60 s left: the top bar shows both countdowns and the warning. Then the person's, charged by the
                // test, fires through the controller at an enemy tank in the person's view: the public 3 s marker, then
                // the impact.
                WorldState world = WorldOf(boot.app);
                int silo = PlaceStructureNear(boot.app, 0, "usa_glide_strike_silo", 5);
                int enemySilo = PlaceStructureNear(boot.app, 1, "usa_glide_strike_silo", 5);
                if (silo < 0 || enemySilo < 0) run.Fail("no free site for the two superweapons");
                else
                {
                    world.swCharge[enemySilo] = 60 * ConstantsModule.TICKS_PER_SECOND + 5;
                    for (int i = 0; i < 40 && boot.app != null; i++) yield return null;
                    Picture(run, "superweapon-countdowns.png");
                    world.swCharge[silo] = 0;
                    for (int i = 0; i < 5 && boot.app != null; i++) yield return null;
                    int siloRow = boot.app == null ? -1 : RowOfEntity(boot.app.view.latest, silo);
                    if (siloRow >= 0)
                    {
                        Controller controller = boot.app.controller;
                        controller.LeftClick(new Hit { kind = "entity", row = siloRow }, false);
                        controller.StartTargeting();
                        if (controller.mode.kind != "target") run.Fail("the charged Glide Strike Silo does not start the targeting mode: mode " + controller.mode.kind);
                        else
                        {
                            // The aim: 7 tiles from the person's first structure toward the map centre, in its own view (effects
                            // in the fog are hidden), and an enemy tank put there by the test as the victim.
                            int home = FirstStructureOf(world, 0);
                            double hx = world.x[home] / (double)ConstantsModule.FP_ONE, hz = world.y[home] / (double)ConstantsModule.FP_ONE;
                            double cx = world.map.width / 2.0 - hx, cz = world.map.height / 2.0 - hz, length = Math.Max(1, Math.Sqrt(cx * cx + cz * cz));
                            double tx = Math.Round(hx + 7 * cx / length) + 0.5, tz = Math.Round(hz + 7 * cz / length) + 0.5;
                            int victim = WorldModule.SpawnUnit(world, Rts.Data.MatchDataModule.MatchTypeIndex("usa_strike_tank"), 1, (int)(tx * ConstantsModule.FP_ONE), (int)(tz * ConstantsModule.FP_ONE));
                            int hpBefore = world.hp[victim];
                            // The game camera itself looks at the target for the whole strike: the effects are drawn for it.
                            MatchCamera camera = boot.app.camera;
                            double watchX = camera.target.x, watchZ = camera.target.z, watchRadius = camera.radius;
                            camera.LookAt(tx, tz);
                            camera.SetRadius(30);
                            controller.LeftClick(new Hit { kind = "ground", x = tx, z = tz }, false);
                            int fired = boot.app.view.latest.tick;
                            for (int i = 0; i < 400 && boot.app != null && boot.app.view.latest.tick < fired + 30; i++) yield return null;
                            if (boot.app != null) Picture(run, "superweapon-marker.png");
                            for (int i = 0; i < 600 && boot.app != null && boot.app.view.latest.tick < fired + 130; i++) yield return null;
                            if (boot.app != null) Picture(run, "superweapon-impact.png");
                            if (boot.app != null)
                            {
                                camera.LookAt(watchX, watchZ);
                                camera.SetRadius(watchRadius);
                            }
                            if (world.alive[victim] == 1 && world.hp[victim] >= hpBefore) run.Fail("the Glide Strike did not hit the enemy tank: hit points " + hpBefore + " -> " + world.hp[victim]);
                        }
                    }
                }
            }

            if (boot.app != null && run.fault == null) yield return PowerPictures(run);

            FrameOutput end = boot.lastOutput;
            run.details.AddNumber("frames", boot.frames);
            run.details.AddNumber("tick", end.tick);
            run.details.AddBool("over", end.over);
            run.details.AddBool("done", script.done);
            run.details.AddText("step", script.step);
            run.details.AddTexts("log", script.log);
            run.details.AddObjects("shots", shots);
            run.details.AddNumber("frameMs", timedFrames == 0 ? 0 : Math.Round(1000 * frameSeconds / timedFrames, 3));
        }

        // ---- test 3

        private IEnumerator ProjectionSteps(PlayRun run)
        {
            MatchConfig config = MatchConfig.Create(WATCH_SEED, MAP, false, MatchConfig.DEFAULT_SPEED, null);
            Begin(config, () => boot.frames * PROJECTION_FRAME_MS, EmptyInput());
            for (int waited = 0; WaitingForStart(waited); waited++) yield return null;
            while (boot.frames < PROJECTION_FRAMES)
            {
                yield return null;
                if (boot.app == null)
                {
                    run.Fail("MatchApp.Frame threw before frame " + PROJECTION_FRAMES + "; see the log");
                    break;
                }
            }
            if (boot.app != null) CheckProjection(run, "");
            Picture(run, "projection.png");
            if (boot.app != null && run.fault == null)
            {
                // The turned view: picking, rays and the copied pose must still agree with Unity.
                boot.app.camera.Rotate(2.1);
                yield return null;
                yield return null;
                if (boot.app != null) CheckProjection(run, "turned.");
                Picture(run, "projection-turned.png");
                if (boot.app != null) boot.app.camera.ResetHeading();
            }
        }

        /// Compares MatchCamera with the Unity camera after MatchBoot copied the pose of this frame.
        private void CheckProjection(PlayRun run, string prefix)
        {
            MatchCamera mapper = boot.app.camera;
            Camera camera = boot.matchCamera;
            CameraPose pose = boot.lastOutput.cameraPose;
            double pixelHeight = camera.pixelHeight;
            double scale = pixelHeight / InputFrame.CLIENT_HEIGHT;
            double clientWidth = mapper.clientWidth;
            List<string> faults = new List<string>();
            double[] origin = new double[3];
            double[] direction = new double[3];

            int points = 0;
            int met = 0;
            int comparisons = 0;
            double maxErrorX = 0;
            double maxErrorY = 0;
            double sumErrorX = 0;
            double sumErrorY = 0;
            double maxRayAngle = 0;
            for (int row = 0; row < GRID_ROWS; row++)
            {
                for (int column = 0; column < GRID_COLUMNS; column++)
                {
                    double cx = clientWidth * (column + 0.5) / GRID_COLUMNS;
                    double cy = InputFrame.CLIENT_HEIGHT * (row + 0.5) / GRID_ROWS;
                    points++;
                    GroundPoint ground = mapper.GroundAt(cx, cy);
                    if (ground == null) continue;
                    met++;
                    double groundHeight = mapper.HeightAt(ground.x, ground.z);
                    foreach (double above in ABOVE_GROUND)
                    {
                        double y = groundHeight + above;
                        string point = "(" + Text(ground.x) + ", " + Text(y) + ", " + Text(ground.z) + ")";
                        ScreenPoint projected = mapper.Project(ground.x, y, ground.z);
                        if (projected == null)
                        {
                            faults.Add(point + ": MatchCamera.Project puts it behind the eye");
                            continue;
                        }
                        Vector3 unity = camera.WorldToScreenPoint(new Vector3((float)ground.x, (float)y, (float)ground.z));
                        double expectedX = projected.x * scale;
                        double expectedY = pixelHeight - projected.y * scale;
                        double errorX = expectedX - unity.x;
                        double errorY = expectedY - unity.y;
                        comparisons++;
                        sumErrorX += errorX;
                        sumErrorY += errorY;
                        maxErrorX = Math.Max(maxErrorX, Math.Abs(errorX));
                        maxErrorY = Math.Max(maxErrorY, Math.Abs(errorY));
                        if (Math.Abs(errorX) > PROJECTION_TOLERANCE_PX || Math.Abs(errorY) > PROJECTION_TOLERANCE_PX)
                        {
                            faults.Add(point + ": MatchCamera gives the pixel (" + Text(expectedX) + ", " + Text(expectedY) + "), Unity ("
                                + Text(unity.x) + ", " + Text(unity.y) + "), difference (" + Text(errorX) + ", " + Text(errorY) + ")");
                        }
                    }

                    // The ray of the client point: compare directions only (Unity's ray starts on the near plane).
                    mapper.Cast(cx, cy, origin, direction);
                    Ray ray = camera.ScreenPointToRay(new Vector3((float)(cx * scale), (float)(pixelHeight - cy * scale), 0f));
                    double angle = AngleBetween(direction, ray.direction);
                    maxRayAngle = Math.Max(maxRayAngle, angle);
                    if (!(angle <= RAY_TOLERANCE_RADIANS))
                    {
                        faults.Add("client point (" + Text(cx) + ", " + Text(cy) + "): the rays of MatchCamera.Cast and Camera.ScreenPointToRay differ by " + Text(angle) + " rad");
                    }
                }
            }
            if (met * 2 < points) faults.Add("only " + met + " of " + points + " client points meet the ground; at least half must");

            Transform axes = camera.transform;
            double forwardError = AxisError(axes.forward, pose.forwardX, pose.forwardY, pose.forwardZ);
            double upError = AxisError(axes.up, pose.upX, pose.upY, pose.upZ);
            if (!(forwardError <= AXIS_TOLERANCE)) faults.Add("Transform.forward differs from the pose's forward by " + Text(forwardError));
            if (!(upError <= AXIS_TOLERANCE)) faults.Add("Transform.up differs from the pose's up by " + Text(upError));
            double aspectError = Math.Abs(camera.aspect - camera.pixelWidth / pixelHeight);
            if (!(aspectError <= ASPECT_TOLERANCE))
            {
                faults.Add("Camera.aspect " + Text(camera.aspect) + " is not pixelWidth / pixelHeight = " + camera.pixelWidth + " / " + camera.pixelHeight);
            }

            run.details.AddNumber(prefix + "points", points);
            run.details.AddNumber(prefix + "checked", met);
            run.details.AddNumber(prefix + "comparisons", comparisons);
            run.details.AddNumber(prefix + "maxErrorX", maxErrorX);
            run.details.AddNumber(prefix + "maxErrorY", maxErrorY);
            run.details.AddNumber(prefix + "meanErrorX", comparisons > 0 ? sumErrorX / comparisons : double.NaN);
            run.details.AddNumber(prefix + "meanErrorY", comparisons > 0 ? sumErrorY / comparisons : double.NaN);
            run.details.AddNumber(prefix + "maxRayAngle", maxRayAngle);
            run.details.AddNumber(prefix + "forwardError", forwardError);
            run.details.AddNumber(prefix + "upError", upError);
            run.details.AddNumber(prefix + "aspectError", aspectError);
            if (faults.Count > 0)
            {
                int listed = Math.Min(faults.Count, LISTED_FAULTS);
                run.Fail(prefix + faults.Count + " projection fault(s): " + string.Join("; ", faults.GetRange(0, listed).ToArray()));
            }
        }

        /// The angle between two directions in radians: atan2(|a x b|, a . b), exact for small angles.
        private static double AngleBetween(double[] a, Vector3 b)
        {
            double crossX = a[1] * b.z - a[2] * b.y;
            double crossY = a[2] * b.x - a[0] * b.z;
            double crossZ = a[0] * b.y - a[1] * b.x;
            double dot = a[0] * b.x + a[1] * b.y + a[2] * b.z;
            return Math.Atan2(Math.Sqrt(crossX * crossX + crossY * crossY + crossZ * crossZ), dot);
        }

        /// The largest difference of one component between a Unity axis and a pose axis.
        private static double AxisError(Vector3 axis, double x, double y, double z)
        {
            return Math.Max(Math.Abs(axis.x - x), Math.Max(Math.Abs(axis.y - y), Math.Abs(axis.z - z)));
        }

        // ---- the parts every test shares

        /// One test run: the prefix of its files, its fault (the first one wins), its pictures, its time and the
        /// members of its states file after "test", "ok", "fault" and "seconds".
        private sealed class PlayRun
        {
            public readonly string test;
            public readonly System.Diagnostics.Stopwatch watch = System.Diagnostics.Stopwatch.StartNew();
            public readonly ReportJson details = new ReportJson();
            public readonly List<string> pictures = new List<string>();
            public string fault;

            public PlayRun(string test)
            {
                this.test = test;
            }

            public void Fail(string text)
            {
                if (fault == null) fault = text;
            }
        }

        /// The end of a match in the form of the oracle line: winner, reason, ticks, final hash.
        private sealed class EndFacts
        {
            public int? winner;
            public string reason;
            public long ticks;
            public long finalHash;

            public static EndFacts Of(MatchResult result)
            {
                EndFacts facts = new EndFacts();
                facts.winner = result.winner;
                facts.reason = result.reason;
                facts.ticks = result.ticks;
                facts.finalHash = result.finalHash;
                return facts;
            }

            public ReportJson Json()
            {
                ReportJson json = new ReportJson();
                if (winner.HasValue) json.AddNumber("winner", winner.Value);
                else json.AddNull("winner");
                json.AddText("reason", reason);
                json.AddNumber("ticks", ticks);
                json.AddNumber("finalHash", finalHash);
                return json;
            }

            public string Text()
            {
                string winnerText = winner.HasValue ? winner.Value.ToString(CultureInfo.InvariantCulture) : "none";
                return "winner " + winnerText + ", reason " + reason + ", ticks " + ticks.ToString(CultureInfo.InvariantCulture)
                    + ", final hash " + finalHash.ToString(CultureInfo.InvariantCulture);
            }
        }

        /// Runs the steps of one test frame by frame. At the end, also after a fault or an exception, writes the
        /// states file and fails the test with the fault. When the test framework stops the test before its end,
        /// DestroyMatch writes the states file.
        private IEnumerator Drive(PlayRun run, Func<PlayRun, IEnumerator> body)
        {
            // The framework's log check would stop the test at the first logged error. WriteStates counts the
            // logged errors instead, so the match runs on and the states file shows every part that is off.
            // The setting holds for the log scope of this test only.
            LogAssert.ignoreFailingMessages = true;
            current = run;
            DeleteOldFiles(PlayFolder(), run.test);
            IEnumerator steps = body(run);
            while (true)
            {
                bool more;
                try
                {
                    more = steps.MoveNext();
                }
                catch (Exception error)
                {
                    run.Fail("the test threw " + error);
                    more = false;
                }
                if (!more) break;
                yield return steps.Current;
            }
            WriteStates();
            if (run.fault != null) Assert.Fail(run.test + ": " + run.fault);
        }

        /// Writes the states file of the current run, once. Adds the health of the match and the count of logged
        /// errors first: a logged error is a fault.
        private void WriteStates()
        {
            PlayRun run = current;
            current = null;
            if (boot != null) AddHealth(run);
            int logged = System.Threading.Volatile.Read(ref errorLogs);
            run.details.AddNumber("errorLogs", logged);
            if (logged > 0) run.Fail(logged + " error(s) were logged; see the log");
            ReportJson states = new ReportJson();
            states.AddText("test", run.test);
            states.AddBool("ok", run.fault == null);
            states.AddText("fault", run.fault);
            states.AddNumber("seconds", run.watch.Elapsed.TotalSeconds);
            states.AddAll(run.details);
            states.AddTexts("pictures", run.pictures);
            states.WriteTo(Path.Combine(PlayFolder(), run.test + ".json"));
        }

        /// Counts the error, exception and assert messages. Unity may call it on any thread.
        private void CountError(string condition, string stackTrace, LogType type)
        {
            if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert)
            {
                System.Threading.Interlocked.Increment(ref errorLogs);
            }
        }

        /// Makes the render target and the MatchBoot with the test options.
        private void Begin(MatchConfig config, Func<double> clockMs, MatchInputSource input)
        {
            RenderTextureDescriptor descriptor = new RenderTextureDescriptor(WIDTH, HEIGHT, RenderTextureFormat.ARGB32, DEPTH_BITS, 1, RenderTextureReadWrite.Default);
            descriptor.graphicsFormat = COLOR_FORMAT;
            descriptor.msaaSamples = 4; // as the pipeline (ProjectSetup.MsaaSamples)
            descriptor.useMipMap = false;
            target = new RenderTexture(descriptor);
            if (!target.Create())
            {
                throw new InvalidOperationException("PlayMatchTests: the render target of " + WIDTH + " x " + HEIGHT + " could not be made.");
            }
            root = new GameObject("PlayMatchTests");
            boot = root.AddComponent<MatchBoot>();
            boot.options = new MatchBootOptions { config = config, target = target, clockMs = clockMs, input = input };
        }

        /// True while MatchBoot has no output yet. Throws on a start error, on a logged error before the first
        /// output, and after START_MAX_FRAMES frames. At the first output, checks the size of the camera.
        private bool WaitingForStart(int waited)
        {
            if (boot.startError != null)
            {
                throw new InvalidOperationException("PlayMatchTests: MatchBoot could not start the match: " + boot.startError);
            }
            if (boot.loggedErrors > 0)
            {
                throw new InvalidOperationException("PlayMatchTests: MatchBoot logged " + boot.loggedErrors + " error(s) while the match started; see the log.");
            }
            if (boot.lastOutput != null)
            {
                CheckCameraSize();
                return false;
            }
            if (waited >= START_MAX_FRAMES)
            {
                throw new InvalidOperationException("PlayMatchTests: MatchBoot gave no frame output within " + START_MAX_FRAMES + " frames.");
            }
            return true;
        }

        /// The layout of Rts.Run assumes the client width of the target (1920 at 1080): the camera must draw its size.
        private void CheckCameraSize()
        {
            Camera camera = boot.matchCamera;
            if (camera == null) throw new InvalidOperationException("PlayMatchTests: MatchBoot has a frame output but no match camera.");
            if (camera.pixelWidth != WIDTH || camera.pixelHeight != HEIGHT)
            {
                throw new InvalidOperationException("PlayMatchTests: the match camera draws " + camera.pixelWidth + " x " + camera.pixelHeight
                    + " pixels into the " + WIDTH + " x " + HEIGHT + " target.");
            }
        }

        /// An input source that gives one reused frame with no pointer, no button and no key.
        private static MatchInputSource EmptyInput()
        {
            InputFrame frame = new InputFrame();
            return (app, last) =>
            {
                frame.Clear();
                frame.SetScreen(WIDTH, HEIGHT);
                return frame;
            };
        }

        /// An input of the frames to come: the screen, and the pointer still at client point (x, y).
        private static MatchInputSource PointerInput(double x, double y)
        {
            InputFrame frame = new InputFrame();
            return (app, last) =>
            {
                frame.Clear();
                frame.SetScreen(WIDTH, HEIGHT);
                frame.SetPointerFromScreen(x * HEIGHT / InputFrame.CLIENT_HEIGHT, HEIGHT - y * HEIGHT / InputFrame.CLIENT_HEIGHT);
                return frame;
            };
        }

        private static int IndexOfUpgrade(string id)
        {
            UpgradeDef[] upgrades = Rts.Data.MatchDataModule.MATCH_DATA.upgrades;
            for (int u = 0; u < upgrades.Length; u++) if (upgrades[u].id == id) return u;
            throw new InvalidOperationException("no upgrade " + id);
        }

        /// The simulation world of the app's runner. Test only: the runner keeps it private.
        private static WorldState WorldOf(MatchApp app)
        {
            const System.Reflection.BindingFlags PRIVATE = System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance;
            object runner = typeof(MatchApp).GetField("runner", PRIVATE).GetValue(app);
            Session session = (Session)typeof(MatchRunner).GetField("session", PRIVATE).GetValue(runner);
            return session.world;
        }

        /// A complete Research Lab of the person on the first free site near its first structure, and credits for every
        /// upgrade. Returns its entity index, or -1 when no site is free.
        private static int PlaceResearchLab(MatchApp app)
        {
            WorldState world = WorldOf(app);
            int player = app.viewer ?? 0;
            int lab = Rts.Data.MatchDataModule.MatchTypeIndex("usa_research_lab");
            for (int i = 0; i < world.highWater; i++)
            {
                if (world.alive[i] != 1 || world.owner[i] != player || world.config.unitTypes[world.typeIndex[i]].structure == null) continue;
                int cx = world.x[i] / ConstantsModule.FP_ONE, cy = world.y[i] / ConstantsModule.FP_ONE;
                for (int ring = 4; ring <= 12; ring++)
                {
                    for (int dy = -ring; dy <= ring; dy++)
                    {
                        for (int dx = -ring; dx <= ring; dx++)
                        {
                            if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != ring || !StructuresModule.CanPlaceStructure(world, player, lab, cx + dx, cy + dy)) continue;
                            world.credits[player] = Math.Max(world.credits[player], 6000);
                            return StructuresModule.SpawnStructure(world, lab, player, cx + dx, cy + dy);
                        }
                    }
                }
                return -1;
            }
            return -1;
        }

        /// A complete structure of `typeId` for `player` on the first free site from `ring` tiles around its first
        /// structure (slice 10: the superweapons). Returns its entity index, or -1 when no site is free.
        private static int PlaceStructureNear(MatchApp app, int player, string typeId, int ring0)
        {
            WorldState world = WorldOf(app);
            int type = Rts.Data.MatchDataModule.MatchTypeIndex(typeId);
            int first = FirstStructureOf(world, player);
            if (first < 0) return -1;
            int cx = world.x[first] / ConstantsModule.FP_ONE, cy = world.y[first] / ConstantsModule.FP_ONE;
            for (int ring = ring0; ring <= 14; ring++)
            {
                for (int dy = -ring; dy <= ring; dy++)
                {
                    for (int dx = -ring; dx <= ring; dx++)
                    {
                        if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != ring || !StructuresModule.CanPlaceStructure(world, player, type, cx + dx, cy + dy)) continue;
                        return StructuresModule.SpawnStructure(world, type, player, cx + dx, cy + dy);
                    }
                }
            }
            return -1;
        }

        /// The player's live structure with the lowest index, or -1.
        private static int FirstStructureOf(WorldState world, int player)
        {
            for (int i = 0; i < world.highWater; i++)
            {
                if (world.alive[i] == 1 && world.owner[i] == player && world.config.unitTypes[world.typeIndex[i]].structure != null) return i;
            }
            return -1;
        }

        /// Three armed unit types of the person's faction (the id prefix of its first structure), spawned in a row 4 tiles
        /// south of that structure with the XP of Proven, Seasoned and Ace (VeterancyModule.GainXp: with the promotion
        /// heal). Returns the entity index of the Proven one, or -1 when the person has no structure or no such type.
        private static int PromoteUnits(MatchApp app)
        {
            WorldState world = WorldOf(app);
            int player = app.viewer ?? 0;
            UnitTypeDef[] types = world.config.unitTypes;
            for (int s = 0; s < world.highWater; s++)
            {
                if (world.alive[s] != 1 || world.owner[s] != player || types[world.typeIndex[s]].structure == null) continue;
                string id = types[world.typeIndex[s]].id;
                string prefix = id.Substring(0, id.IndexOf('_') + 1);
                int[] multiples = { 3, 1, 6 };
                int first = -1, k = 0;
                for (int t = 0; t < types.Length && k < multiples.Length; t++)
                {
                    if (!types[t].id.StartsWith(prefix, StringComparison.Ordinal) || types[t].structure != null || types[t].weapon == null) continue;
                    if (!FreeTileNear(world, world.x[s] / ConstantsModule.FP_ONE + (k - 1) * 2, world.y[s] / ConstantsModule.FP_ONE + 4, out int x, out int y)) return -1;
                    int unit = WorldModule.SpawnUnit(world, t, player, x, y);
                    VeterancyModule.GainXp(world, unit, world.types.buildCost[t] * multiples[k]);
                    if (k == 0) first = unit;
                    k += 1;
                }
                return first;
            }
            return -1;
        }

        /// The centre (fixed point) of the passable tile nearest (by rings) to tile (tx, ty), within 8 tiles.
        private static bool FreeTileNear(WorldState world, int tx, int ty, out int x, out int y)
        {
            for (int ring = 0; ring <= 8; ring++)
            {
                for (int dy = -ring; dy <= ring; dy++)
                {
                    for (int dx = -ring; dx <= ring; dx++)
                    {
                        int cx = tx + dx, cy = ty + dy;
                        if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != ring || cx < 0 || cy < 0 || cx >= world.map.width || cy >= world.map.height) continue;
                        if (world.ground.passable[cy * world.map.width + cx] != 1) continue;
                        x = cx * ConstantsModule.FP_ONE + ConstantsModule.FP_ONE / 2;
                        y = cy * ConstantsModule.FP_ONE + ConstantsModule.FP_ONE / 2;
                        return true;
                    }
                }
            }
            x = y = 0;
            return false;
        }

        /// A unit at `least` veterancy level or more in the latest snapshot: its centre.
        private static bool VeteranSpot(Snapshot s, UnitTypeDef[] types, int least, out double x, out double z)
        {
            x = z = 0;
            if (s == null || s.level == null) return false;
            for (int row = 0; row < s.count; row++)
            {
                if (s.level[row] < least || types[s.typeIndex[row]].structure != null) continue;
                x = s.x[row] / (double)ConstantsModule.FP_ONE;
                z = s.y[row] / (double)ConstantsModule.FP_ONE;
                return true;
            }
            return false;
        }

        /// The indices of the oil seeps in order of distance from the person's first structure.
        private static int[] NearestSeeps(MatchApp app)
        {
            WorldState world = WorldOf(app);
            int player = app.viewer ?? 0;
            double hx = 0, hz = 0;
            for (int i = 0; i < world.highWater; i++)
            {
                if (world.alive[i] != 1 || world.owner[i] != player || world.config.unitTypes[world.typeIndex[i]].structure == null) continue;
                hx = world.x[i] / (double)ConstantsModule.FP_ONE;
                hz = world.y[i] / (double)ConstantsModule.FP_ONE;
                break;
            }
            int[] order = new int[app.seeps.Length];
            for (int k = 0; k < order.Length; k++) order[k] = k;
            Array.Sort(order, (a, b) =>
            {
                double da = Math.Pow(app.seeps[a].tileX - hx, 2) + Math.Pow(app.seeps[a].tileY - hz, 2);
                double db = Math.Pow(app.seeps[b].tileX - hx, 2) + Math.Pow(app.seeps[b].tileY - hz, 2);
                return da.CompareTo(db);
            });
            return order;
        }

        private static int RowOfEntity(Snapshot snapshot, int entity)
        {
            if (snapshot == null || entity < 0) return -1;
            for (int row = 0; row < snapshot.count; row++) if (snapshot.id[row] == entity) return row;
            return -1;
        }

        /// A helicopter in flight (at its full height) and banked by more than about 8 degrees: its ground point.
        private static bool BankedHelicopterSpot(FrameOutput output, out double x, out double z)
        {
            x = z = 0;
            FeedUnits units = output.units;
            for (int i = 0; i < units.count; i++)
            {
                UnitTypeDef type = Rts.Data.MatchDataModule.MATCH_UNIT_TYPES[units.typeIndex[i]];
                if (type.air == null || type.air.jet || units.altitude[i] < AirPose.HELICOPTER_HEIGHT * 0.9) continue;
                // q = yaw * bank: the length of the (x, z) part is |sin(bank / 2)|.
                double tilt = System.Math.Sqrt(units.rotX[i] * units.rotX[i] + units.rotZ[i] * units.rotZ[i]);
                if (tilt < 0.07) continue;
                x = units.x[i];
                z = units.z[i];
                return true;
            }
            return false;
        }

        /// Two jets docked on the pads of one air building and near the ground (they sink at a rate of frame time, which
        /// a watched match at the highest speed outruns): the building's centre.
        private static bool JetsOnPadsSpot(FrameOutput output, out double x, out double z)
        {
            x = z = 0;
            FeedUnits units = output.units;
            FeedStructures structures = output.structures;
            if (structures == null) return false;
            for (int j = 0; j < structures.count; j++)
            {
                if (!structures.current[j]) continue;
                int parked = 0;
                for (int i = 0; i < units.count; i++) if (units.padHost[i] == structures.key[j] && units.altitude[i] < 1.0) parked++;
                if (parked < 2) continue;
                x = structures.x[j];
                z = structures.z[j];
                return true;
            }
            return false;
        }

        /// A ground unit or defence firing at an aircraft (both in the latest snapshot): the middle of the pair.
        private static bool AntiAirSpot(MatchApp app, out double x, out double z)
        {
            x = z = 0;
            Snapshot s = app.view.latest;
            if (s == null) return false;
            for (int row = 0; row < s.count; row++)
            {
                int target = s.targetRow[row];
                if (target < 0 || s.state[row] != ConstantsModule.STATE_ATTACKING) continue;
                if (app.unitTypes[s.typeIndex[row]].air != null || app.unitTypes[s.typeIndex[target]].air == null) continue;
                x = (s.x[row] + s.x[target]) / 2.0 / ConstantsModule.FP_ONE;
                z = (s.y[row] + s.y[target]) / 2.0 / ConstantsModule.FP_ONE;
                return true;
            }
            return false;
        }

        /// A structure in view whose first queue entry is a research (types + u) at least `least` done: its centre.
        private static bool ResearchSpot(MatchApp app, double least, out double x, out double z)
        {
            x = z = 0;
            Snapshot s = app.view.latest;
            if (s == null) return false;
            int types = app.unitTypes.Length;
            for (int row = 0; row < s.count; row++)
            {
                if (s.queueLength[row] == 0) continue;
                int u = s.queueTypes[row * ConstantsModule.QUEUE_LIMIT] - types;
                if (u < 0) continue;
                double progress = 1 - s.queueTicksLeft[row] / (double)Rts.Data.MatchDataModule.MATCH_DATA.upgrades[u].ticks;
                if (progress < least) continue;
                x = s.x[row] / (double)ConstantsModule.FP_ONE;
                z = s.y[row] / (double)ConstantsModule.FP_ONE;
                return true;
            }
            return false;
        }

        /// World units between a tank and a structure for the close-up during the match.
        private const double CLOSEUP_REACH = 14;

        /// The point between the nearest pair of a tank and a current structure, when it is closer than `reach`.
        private static bool CloseupSpot(FrameOutput output, double reach, out double x, out double z)
        {
            x = z = 0;
            FeedUnits units = output.units;
            FeedStructures structures = output.structures;
            if (units == null || structures == null) return false;
            double best = reach == double.MaxValue ? double.MaxValue : reach * reach;
            bool found = false;
            for (int i = 0; i < units.count; i++)
            {
                if (units.kind[i] != MatchFeed.KIND_VEHICLE_TANK) continue;
                for (int j = 0; j < structures.count; j++)
                {
                    if (!structures.current[j]) continue;
                    double dx = structures.x[j] - units.x[i], dz = structures.z[j] - units.z[i];
                    double d = dx * dx + dz * dz;
                    if (d >= best) continue;
                    best = d;
                    x = (structures.x[j] + units.x[i]) / 2;
                    z = (structures.z[j] + units.z[i]) / 2;
                    found = true;
                }
            }
            return found;
        }

        /// A complete defence in view whose turret has turned (it has aimed at a target), as Rts.Run feeds it.
        private static bool DefenceSpot(FrameOutput output, out double x, out double z)
        {
            x = z = 0;
            FeedStructures structures = output.structures;
            if (structures == null) return false;
            for (int j = 0; j < structures.count; j++)
            {
                if (!structures.current[j] || structures.construction[j] != MatchFeed.COMPLETE || structures.turretYawDegrees[j] == 0) continue;
                x = structures.x[j];
                z = structures.z[j];
                return true;
            }
            return false;
        }

        /// The unit orders: up to three of the person's armed ground units get a move and two shift-queued moves, and an
        /// enemy rifleman put in by the test near them gets a shift-queued attack; the selection shows the queued path
        /// (orders-path.png). The pointer on the enemy shows the attack cursor, drawn into orders-attack-cursor.png, and
        /// the force-fire cursor with Ctrl held; a plain right click then orders the attack of that one.
        private IEnumerator OrdersPictures(PlayRun run)
        {
            MatchApp app = boot.app;
            WorldState world = WorldOf(app);
            Snapshot latest = app.view.latest;
            List<int> rows = new List<int>();
            for (int row = 0; row < latest.count && rows.Count < 3; row++)
            {
                if (latest.owner[row] != app.viewer) continue;
                int type = latest.typeIndex[row];
                if (world.types.isStructure[type] == 1 || world.types.hasWeapon[type] != 1 || world.types.isAir[type] == 1) continue;
                rows.Add(row);
            }
            if (rows.Count == 0)
            {
                run.Fail("the person has no armed ground unit for the order pictures");
                yield break;
            }
            int unit = latest.id[rows[0]];
            app.controller.BoxSelect(rows.ToArray(), false);
            double px = latest.x[rows[0]] / (double)ConstantsModule.FP_ONE, pz = latest.y[rows[0]] / (double)ConstantsModule.FP_ONE;
            MapData map = world.config.map;
            double dx = map.width / 2.0 - px, dz = map.height / 2.0 - pz;
            double length = Math.Max(1, Math.Sqrt(dx * dx + dz * dz));
            dx /= length;
            dz /= length;
            double ax = px + 6 * dx, az = pz + 6 * dz;
            double bx = ax - 5 * dz, bz = az + 5 * dx;
            double cx = bx + 6 * dx, cz = bz + 6 * dz;
            app.controller.RightClick(new Hit { kind = "ground", x = ax, z = az });
            app.controller.RightClick(new Hit { kind = "ground", x = bx, z = bz }, true);
            app.controller.RightClick(new Hit { kind = "ground", x = cx, z = cz }, true);
            // An enemy rifleman in sight of the units, in the open toward the map's centre: the first free tile 3 to 5
            // units from the first unit, straight ahead first.
            double ex = 0, ez = 0;
            int enemy = -1;
            int riflemanType = Rts.Data.MatchDataModule.MatchTypeIndex("usa_rifleman");
            for (int k = 0; k < 24 && enemy < 0; k++)
            {
                double angle = Math.Atan2(dz, dx) + ((k % 8 + 1) / 2) * (k % 2 == 0 ? 1 : -1) * Math.PI / 4;
                double reach = 3 + k / 8;
                ex = px + reach * Math.Cos(angle);
                ez = pz + reach * Math.Sin(angle);
                if (ex <= 0 || ez <= 0 || ex >= map.width || ez >= map.height) continue;
                try
                {
                    enemy = WorldModule.SpawnUnit(world, riflemanType, 1, (int)(ex * ConstantsModule.FP_ONE), (int)(ez * ConstantsModule.FP_ONE));
                }
                catch (SimException)
                {
                    enemy = -1;
                }
            }
            if (enemy < 0)
            {
                run.Fail("no free tile for the enemy rifleman of the order pictures");
                yield break;
            }
            for (int i = 0; i < 10 && boot.app != null; i++) yield return null;
            if (boot.app == null) yield break;
            latest = app.view.latest;
            int enemyRow = RowOfEntity(latest, enemy);
            if (enemyRow < 0)
            {
                run.Fail("the enemy rifleman of the order pictures is not in the snapshot");
                yield break;
            }
            app.controller.RightClick(new Hit { kind = "entity", row = enemyRow }, true);
            for (int i = 0; i < 6 && boot.app != null; i++) yield return null;
            if (boot.app == null) yield break;
            latest = app.view.latest;
            int unitRow = RowOfEntity(latest, unit);
            if (unitRow < 0 || latest.path == null || latest.path[unitRow * ProtocolModule.PATH_FIELDS] < 3)
            {
                run.Fail("the shift-queued orders are not in the unit's path");
            }
            CloseupPicture(run, "orders-path.png", (px + cx) / 2, (pz + cz) / 2, 30);

            // The cursor on the enemy: attack that one; with Ctrl: force-fire.
            MatchCamera camera = app.camera;
            double watchX = camera.target.x, watchZ = camera.target.z, watchRadius = camera.radius;
            CameraPose pose = new CameraPose();
            camera.LookAt(ex, ez);
            camera.SetRadius(18);
            camera.WritePose(pose);
            boot.ApplyPose(pose);
            for (int i = 0; i < 3 && boot.app != null; i++) yield return null;
            if (boot.app == null) yield break;
            latest = app.view.latest;
            enemyRow = RowOfEntity(latest, enemy);
            if (enemyRow >= 0 && app.picker.UnitScreen(latest, enemyRow, out double sx, out double sy, out double _))
            {
                string kind = app.CursorKind(sx, sy);
                if (kind != MatchApp.CURSOR_ATTACK) run.Fail("the cursor on an enemy is " + kind + ", not the attack cursor");
                if (app.CursorKind(sx, sy, true) != MatchApp.CURSOR_FORCE) run.Fail("the cursor on an enemy with Ctrl held is not the force-fire cursor");
                string path = Path.Combine(PlayFolder(), "orders-attack-cursor.png");
                FrameCapture.WritePng(boot.matchCamera, WIDTH, HEIGHT, path);
                float toPixels = HEIGHT / (float)InputFrame.CLIENT_HEIGHT;
                PickingTests.DrawCursor(path, kind, (float)sx * toPixels, (float)sy * toPixels, MatchCursors.SIZE * toPixels);
                run.pictures.Add("play/orders-attack-cursor.png");
                app.controller.RightClick(app.picker.HitAt(sx, sy));
            }
            else run.Fail("the enemy rifleman is not on the screen for the cursor picture");
            camera.LookAt(watchX, watchZ);
            camera.SetRadius(watchRadius);
            camera.WritePose(pose);
            boot.ApplyPose(pose);
            for (int i = 0; i < 4 && boot.app != null; i++) yield return null;
            if (boot.app == null) yield break;
            if (world.alive[enemy] == 1 && world.alive[unit] == 1 && world.order[unit] != ConstantsModule.ORDER_ATTACK)
            {
                run.Fail("a right click on the enemy did not order the attack of that one");
            }
        }

        /// Milestone-1 slice 9, the rank powers. The test gives the person the merit of rank 3 (two command points); through
        /// the controller it buys a power with no aim and an aimed one, and uses the first: the rank panel shows rank 3,
        /// the first power cooling down and the second ready (powers-rank-panel.png). Then the aimed power is started at a
        /// point in the person's view, 7 tiles from its first structure toward the map centre, next to an enemy tank put
        /// there by the test: the power mode with its circle and cursor (powers-targeting.png). A left click casts it; the
        /// picture of the effect is taken just after a strike lands (its marker goes), else 2 s after the cast
        /// (powers-effect.png).
        private IEnumerator PowerPictures(PlayRun run)
        {
            MatchApp app = boot.app;
            WorldState world = WorldOf(app);
            Controller controller = app.controller;
            int player = app.viewer ?? 0;
            world.merit[player] = world.rankMerit[Math.Min(2, world.rankMerit.Length - 1)];
            for (int i = 0; i < 10 && boot.app != null; i++) yield return null;
            if (boot.app == null) yield break;
            PowerButton now = null, aimed = null;
            foreach (PowerButton b in HudModelModule.PowerButtons(app.view.latest, player))
            {
                if (b.state != "buy") continue;
                if (now == null && b.aim == "none") now = b;
                // An aimed power that leaves a public marker (a strike, jam, smoke or heal area); the Survey Kite leaves none.
                int kind = Rts.Data.MatchDataModule.MATCH_POWERS[b.power].kind;
                bool marks = kind == ConstantsModule.POWER_STRIKE || kind == ConstantsModule.POWER_JAM || kind == ConstantsModule.POWER_SMOKE || kind == ConstantsModule.POWER_HEAL;
                if (aimed == null && (b.aim == "known" || b.aim == "any") && marks) aimed = b;
            }
            if (now == null || aimed == null)
            {
                run.Fail("rank 3 gives no power with no aim and no aimed power to buy");
                yield break;
            }
            controller.BuyPower(now.power);
            controller.BuyPower(aimed.power);
            for (int i = 0; i < 200 && boot.app != null && StateOf(app, player, now.power) != "ready"; i++) yield return null;
            if (boot.app == null) yield break;
            controller.UsePower(now.power);
            for (int i = 0; i < 200 && boot.app != null && StateOf(app, player, now.power) != "cooldown"; i++) yield return null;
            if (boot.app == null) yield break;
            if (StateOf(app, player, now.power) != "cooldown" || StateOf(app, player, aimed.power) != "ready")
            {
                run.Fail("after the buys and the cast: " + now.label + " is " + StateOf(app, player, now.power) + ", " + aimed.label + " is " + StateOf(app, player, aimed.power));
            }
            for (int i = 0; i < 10 && boot.app != null; i++) yield return null;
            if (boot.app == null) yield break;
            Picture(run, "powers-rank-panel.png");

            int home = FirstStructureOf(world, player);
            double hx = world.x[home] / (double)ConstantsModule.FP_ONE, hz = world.y[home] / (double)ConstantsModule.FP_ONE;
            double cx = world.map.width / 2.0 - hx, cz = world.map.height / 2.0 - hz, length = Math.Max(1, Math.Sqrt(cx * cx + cz * cz));
            double tx = Math.Round(hx + 7 * cx / length) + 0.5, tz = Math.Round(hz + 7 * cz / length) + 0.5;
            WorldModule.SpawnUnit(world, Rts.Data.MatchDataModule.MatchTypeIndex("usa_strike_tank"), 1 - player, (int)(tx * ConstantsModule.FP_ONE), (int)(tz * ConstantsModule.FP_ONE));
            MatchCamera camera = app.camera;
            double watchX = camera.target.x, watchZ = camera.target.z, watchRadius = camera.radius;
            CameraPose pose = new CameraPose();
            camera.LookAt(tx, tz);
            camera.SetRadius(30);
            camera.WritePose(pose);
            boot.ApplyPose(pose);
            for (int i = 0; i < 5 && boot.app != null; i++) yield return null;
            if (boot.app == null) yield break;
            controller.UsePower(aimed.power);
            if (controller.mode.kind != "power") run.Fail("the ready " + aimed.label + " does not start the power mode: mode " + controller.mode.kind);
            app.aimAt = new GroundPoint { x = tx, z = tz };
            for (int i = 0; i < 5 && boot.app != null; i++) yield return null;
            if (boot.app == null) yield break;
            string path = Path.Combine(PlayFolder(), "powers-targeting.png");
            FrameCapture.WritePng(boot.matchCamera, WIDTH, HEIGHT, path);
            ScreenPoint at = camera.Project(tx, app.ground.HeightAt(tx, tz), tz);
            float toPixels = HEIGHT / (float)InputFrame.CLIENT_HEIGHT;
            if (at != null) PickingTests.DrawCursor(path, MatchApp.CURSOR_TARGET, (float)at.x * toPixels, (float)at.y * toPixels, MatchCursors.SIZE * toPixels);
            run.pictures.Add("play/powers-targeting.png");
            app.aimAt = null;

            controller.LeftClick(new Hit { kind = "ground", x = tx, z = tz }, false);
            if (controller.mode.kind != "idle") run.Fail("the left click did not cast " + aimed.label + ": mode " + controller.mode.kind);
            int cast = app.view.latest.tick;
            bool strike = Rts.Data.MatchDataModule.MATCH_POWERS[aimed.power].kind == ConstantsModule.POWER_STRIKE;
            bool marked = false;
            for (int i = 0; i < 900 && boot.app != null && app.view.latest.tick < cast + 10 * ConstantsModule.TICKS_PER_SECOND; i++)
            {
                bool shows = HudModelModule.PowerMarkers(app.view.latest).Count > 0;
                marked |= shows;
                if (strike ? marked && !shows : app.view.latest.tick >= cast + 2 * ConstantsModule.TICKS_PER_SECOND) break;
                yield return null;
            }
            if (boot.app == null) yield break;
            if (!marked) run.Fail(aimed.label + " showed no marker");
            for (int i = 0; i < 6 && boot.app != null; i++) yield return null;
            if (boot.app == null) yield break;
            Picture(run, "powers-effect.png");
            camera.LookAt(watchX, watchZ);
            camera.SetRadius(watchRadius);
            camera.WritePose(pose);
            boot.ApplyPose(pose);
        }

        /// The state of the player's button of `power` in the latest snapshot, or null.
        private static string StateOf(MatchApp app, int player, int power)
        {
            foreach (PowerButton b in HudModelModule.PowerButtons(app.view.latest, player)) if (b.power == power) return b.state;
            return null;
        }

        /// The command bar follows the selection: the person's Training Ground shows only what it trains, the
        /// Headquarters the structures. A right-click on the ground with the Training Ground selected sets its rally
        /// point (a flag and a dotted line); a rifleman trained there walks to it. Pictures commandbar-production.png,
        /// rally.png and commandbar-hq.png.
        private IEnumerator CommandBarAndRally(PlayRun run)
        {
            MatchApp app = boot.app;
            Snapshot latest = app.view.latest;
            int barracks = -1, headquarters = -1;
            for (int row = 0; row < latest.count; row++)
            {
                if (latest.owner[row] != app.viewer) continue;
                string id = app.unitTypes[latest.typeIndex[row]].id;
                if (id == "usa_training_ground" && barracks < 0) barracks = latest.id[row];
                if (id == "usa_headquarters" && headquarters < 0) headquarters = latest.id[row];
            }
            if (barracks < 0 || headquarters < 0)
            {
                run.Fail("the person has no Training Ground or no Headquarters for the command bar pictures");
                yield break;
            }
            app.controller.LeftClick(new Hit { kind = "entity", row = RowOfEntity(latest, barracks) }, false);
            for (int i = 0; i < 20 && boot.app != null; i++) yield return null;
            if (boot.app == null) yield break;
            if (app.hud.FindRegion("build:usa_training_ground") != null) run.Fail("the selected Training Ground shows structure buttons");
            if (app.hud.FindRegion("train:usa_rifleman") == null) run.Fail("the selected Training Ground shows no rifleman button");
            Picture(run, "commandbar-production.png");

            // The rally point 8 units from the Training Ground, towards the map's centre; then a rifleman walks there.
            latest = app.view.latest;
            int barracksRow = RowOfEntity(latest, barracks);
            if (barracksRow < 0) yield break;
            double bx = latest.x[barracksRow] / (double)ConstantsModule.FP_ONE, bz = latest.y[barracksRow] / (double)ConstantsModule.FP_ONE;
            MapData map = WorldOf(app).config.map;
            double towardX = map.width / 2.0 - bx, towardZ = map.height / 2.0 - bz;
            double length = Math.Max(1, Math.Sqrt(towardX * towardX + towardZ * towardZ));
            double rx = bx + 8 * towardX / length, rz = bz + 8 * towardZ / length;
            app.controller.RightClick(new Hit { kind = "ground", x = rx, z = rz });
            app.controller.Train(Rts.Data.MatchDataModule.MatchTypeIndex("usa_rifleman"));
            for (int i = 0; i < 120 && boot.app != null; i++) yield return null;
            if (boot.app == null) yield break;
            latest = app.view.latest;
            barracksRow = RowOfEntity(latest, barracks);
            if (barracksRow < 0 || latest.rally == null || latest.rally[barracksRow * 2] == ConstantsModule.NO_RALLY)
            {
                run.Fail("the Training Ground has no rally point after the right-click");
            }
            MatchCamera camera = app.camera;
            double watchX = camera.target.x, watchZ = camera.target.z, watchRadius = camera.radius;
            CameraPose pose = new CameraPose();
            camera.LookAt((bx + rx) / 2, (bz + rz) / 2);
            camera.SetRadius(22);
            camera.WritePose(pose);
            boot.ApplyPose(pose);
            Picture(run, "rally.png");
            camera.LookAt(watchX, watchZ);
            camera.SetRadius(watchRadius);
            camera.WritePose(pose);
            boot.ApplyPose(pose);

            app.controller.LeftClick(new Hit { kind = "entity", row = RowOfEntity(app.view.latest, headquarters) }, false);
            for (int i = 0; i < 20 && boot.app != null; i++) yield return null;
            if (boot.app == null) yield break;
            if (app.hud.FindRegion("build:usa_training_ground") == null) run.Fail("the selected Headquarters shows no structure buttons");
            Picture(run, "commandbar-hq.png");
        }

        /// The camera at its closest zoom over (x, z), one picture, and the camera back where it was. View only.
        private void CloseupPicture(PlayRun run, string name, double x, double z, double radius = MatchCamera.MIN_RADIUS)
        {
            if (boot.app == null) return;
            MatchCamera camera = boot.app.camera;
            double watchX = camera.target.x, watchZ = camera.target.z, watchRadius = camera.radius;
            CameraPose pose = new CameraPose();
            camera.LookAt(x, z);
            camera.SetRadius(radius);
            camera.WritePose(pose);
            boot.ApplyPose(pose);
            Picture(run, name);
            camera.LookAt(watchX, watchZ);
            camera.SetRadius(watchRadius);
            camera.WritePose(pose);
            boot.ApplyPose(pose);
        }

        /// The trees (view only, not listed, so the round does not check them): from the first structure toward the
        /// nearest map edge, the wood line past the base ring at a middle zoom (trees-base.png) and the edge wood at
        /// the closest zoom (trees-close.png). The camera is put back.
        private void TreePictures()
        {
            Snapshot start = boot.app.view.latest;
            if (start == null || start.count == 0) return;
            double bx = start.x[0] / (double)ConstantsModule.FP_ONE, bz = start.y[0] / (double)ConstantsModule.FP_ONE;
            double w = boot.app.map.width, h = boot.app.map.height;
            double[] edge = { bx, w - bx, bz, h - bz };
            int side = 0;
            for (int i = 1; i < 4; i++) if (edge[i] < edge[side]) side = i;
            double dx = side == 0 ? -1 : side == 1 ? 1 : 0, dz = side == 2 ? -1 : side == 3 ? 1 : 0;
            double toEdge = edge[side];
            double mid = Math.Min(26, Math.Max(0, toEdge - 6)), wood = Math.Max(0, toEdge - 4);
            MatchCamera camera = boot.app.camera;
            double watchX = camera.target.x, watchZ = camera.target.z, watchRadius = camera.radius;
            CameraPose pose = new CameraPose();
            camera.LookAt(bx + dx * mid, bz + dz * mid);
            camera.SetRadius(34);
            camera.WritePose(pose);
            boot.ApplyPose(pose);
            FrameCapture.WritePng(boot.matchCamera, WIDTH, HEIGHT, Path.Combine(PlayFolder(), "trees-base.png"));
            camera.LookAt(bx + dx * wood + dz * 6, bz + dz * wood + dx * 6);
            camera.SetRadius(MatchCamera.MIN_RADIUS);
            camera.WritePose(pose);
            boot.ApplyPose(pose);
            FrameCapture.WritePng(boot.matchCamera, WIDTH, HEIGHT, Path.Combine(PlayFolder(), "trees-close.png"));
            camera.LookAt(watchX, watchZ);
            camera.SetRadius(watchRadius);
            camera.WritePose(pose);
            boot.ApplyPose(pose);
        }

        /// The person's base at the start zoom with the one-time controls hint (zoom-default.png), at the closest zoom
        /// (zoom-closest.png) and at the farthest (zoom-farthest.png). Not listed: view only. The camera is put back.
        private IEnumerator ZoomPictures()
        {
            Snapshot snapshot = boot.app.view.latest;
            int hq = -1;
            for (int row = 0; row < snapshot.count && hq < 0; row++)
            {
                if (snapshot.owner[row] == boot.app.viewer && boot.app.unitTypes[snapshot.typeIndex[row]].structure != null) hq = row;
            }
            if (hq < 0) yield break;
            double x = snapshot.x[hq] / (double)ConstantsModule.FP_ONE, z = snapshot.y[hq] / (double)ConstantsModule.FP_ONE;
            MatchCamera camera = boot.app.camera;
            double watchX = camera.target.x, watchZ = camera.target.z, watchRadius = camera.radius;
            boot.app.hud.ShowHint(MatchBoot.CONTROLS_HINT);
            string[] names = { "zoom-default.png", "zoom-closest.png", "zoom-farthest.png" };
            double[] radii = { MatchBoot.LOOK_START_RADIUS, MatchCamera.MIN_RADIUS, MatchCamera.MAX_RADIUS };
            for (int i = 0; i < names.Length && boot.app != null; i++)
            {
                camera.LookAt(x, z);
                camera.SetRadius(radii[i]);
                // Two frames: the hint fades in and the HUD lays out for the new view.
                for (int f = 0; f < (i == 0 ? 40 : 2) && boot.app != null; f++) yield return null;
                if (boot.app == null) yield break;
                FrameCapture.WritePng(boot.matchCamera, WIDTH, HEIGHT, Path.Combine(PlayFolder(), names[i]));
            }
            if (boot.app == null) yield break;
            boot.app.hud.ShowHint(null);
            camera.LookAt(watchX, watchZ);
            camera.SetRadius(watchRadius);
        }

        /// A start base and its nearest capture point, at a middle zoom (the barrier ring opens at the point), into
        /// base.png. View only: the camera is put back.
        private void BasePicture(PlayRun run)
        {
            Snapshot start = boot.app.view.latest;
            FrameOutput output = boot.lastOutput;
            if (start == null || output.points == null) return;
            double best = double.MaxValue, bx = 0, bz = 0, px = 0, pz = 0;
            for (int row = 0; row < start.count; row++)
            {
                int type = start.typeIndex[row];
                if (type < 0 || type >= boot.app.unitTypes.Length || boot.app.unitTypes[type].structure == null) continue;
                double sx = start.x[row] / (double)ConstantsModule.FP_ONE, sz = start.y[row] / (double)ConstantsModule.FP_ONE;
                for (int k = 0; k < output.points.count; k++)
                {
                    double dx = output.points.x[k] - sx, dz = output.points.z[k] - sz, d = dx * dx + dz * dz;
                    if (d < best) { best = d; bx = sx; bz = sz; px = output.points.x[k]; pz = output.points.z[k]; }
                }
            }
            if (best == double.MaxValue) return;
            MatchCamera camera = boot.app.camera;
            double watchX = camera.target.x, watchZ = camera.target.z, watchRadius = camera.radius;
            CameraPose pose = new CameraPose();
            camera.LookAt((bx + px) / 2, (bz + pz) / 2);
            camera.SetRadius(34);
            camera.WritePose(pose);
            boot.ApplyPose(pose);
            Picture(run, "base.png");
            camera.LookAt(watchX, watchZ);
            camera.SetRadius(watchRadius);
            camera.WritePose(pose);
            boot.ApplyPose(pose);
        }

        /// Draws the match camera into unity/Report/play/<name> and lists the picture for the states file.
        private void Picture(PlayRun run, string name)
        {
            FrameCapture.WritePng(boot.matchCamera, WIDTH, HEIGHT, Path.Combine(PlayFolder(), name));
            run.pictures.Add("play/" + name);
        }

        /// A picture at LARGE_WIDTH x LARGE_HEIGHT into unity/Report/play/<name>, to check the HUD at a larger size. It is
        /// not listed: the round checks the listed pictures at 1920 x 1080. The camera draws into a target of that size
        /// for two frames first, so the canvas scaler lays the HUD out and draws its text for it.
        private IEnumerator LargePicture(string name)
        {
            Camera camera = boot.matchCamera;
            RenderTexture previous = camera.targetTexture;
            RenderTextureDescriptor descriptor = new RenderTextureDescriptor(LARGE_WIDTH, LARGE_HEIGHT, RenderTextureFormat.ARGB32, DEPTH_BITS, 1, RenderTextureReadWrite.Default);
            descriptor.graphicsFormat = COLOR_FORMAT;
            descriptor.msaaSamples = 4;
            RenderTexture large = new RenderTexture(descriptor);
            large.Create();
            camera.targetTexture = large;
            yield return null;
            yield return null;
            try
            {
                if (boot.app != null) FrameCapture.WritePng(camera, LARGE_WIDTH, LARGE_HEIGHT, Path.Combine(PlayFolder(), name));
            }
            finally
            {
                camera.targetTexture = previous;
                large.Release();
                UnityEngine.Object.Destroy(large);
            }
        }

        /// The errors that MatchBoot logged, and the parts of the match that are switched off. A logged error is a fault.
        private void AddHealth(PlayRun run)
        {
            run.details.AddNumber("loggedErrors", boot.loggedErrors);
            if (boot.app == null) run.details.AddNull("partsOff");
            else run.details.AddTexts("partsOff", boot.app.State().partsOff);
            if (boot.loggedErrors > 0) run.Fail("MatchBoot logged " + boot.loggedErrors + " error(s); see the log");
        }

        /// The line of `seed` in dotnet/oracle/engine-match-hashes.jsonl. Application.dataPath is <repository>/unity/Assets.
        private static EndFacts ReadOracleEnd(int seed)
        {
            string repository = Path.GetFullPath(Path.Combine(Application.dataPath, "..", ".."));
            string path = Path.Combine(repository, "dotnet", "oracle", ORACLE_FILE);
            if (!File.Exists(path)) throw new InvalidOperationException("PlayMatchTests: the oracle file dotnet/oracle/" + ORACLE_FILE + " is missing.");
            foreach (string text in File.ReadAllLines(path))
            {
                string line = text.Trim();
                if (line.Length == 0) continue;
                JsonValue json = JsonValue.Parse(line);
                JsonValue lineSeed = json.Get("seed");
                if (lineSeed == null || !lineSeed.isInteger || lineSeed.intValue != seed) continue;
                EndFacts facts = new EndFacts();
                JsonValue winner = Member(json, "winner");
                facts.winner = winner.kind == JsonKind.Null ? (int?)null : (int)IntegerOf(winner, "winner");
                JsonValue reason = Member(json, "reason");
                if (reason.kind != JsonKind.String) throw new InvalidOperationException("PlayMatchTests: the oracle line of seed " + seed + " has a reason that is not a text.");
                facts.reason = reason.stringValue;
                facts.ticks = IntegerOf(Member(json, "ticks"), "ticks");
                facts.finalHash = IntegerOf(Member(json, "finalHash"), "finalHash");
                return facts;
            }
            throw new InvalidOperationException("PlayMatchTests: the oracle file dotnet/oracle/" + ORACLE_FILE + " has no line for seed " + seed + ".");
        }

        private static JsonValue Member(JsonValue json, string key)
        {
            JsonValue value = json.Get(key);
            if (value == null) throw new InvalidOperationException("PlayMatchTests: the oracle line has no member " + key + ".");
            return value;
        }

        private static long IntegerOf(JsonValue value, string key)
        {
            if (value.kind != JsonKind.Number || !value.isInteger) throw new InvalidOperationException("PlayMatchTests: the oracle member " + key + " is not an integer.");
            return value.intValue;
        }

        /// <project>/Report/play, where <project> is the folder above Application.dataPath (unity/).
        private static string PlayFolder()
        {
            return Path.Combine(Path.GetDirectoryName(Application.dataPath), "Report", "play");
        }

        /// Deletes the files of an earlier run of the same test (its prefix: watch, scripted, projection).
        private static void DeleteOldFiles(string folder, string prefix)
        {
            if (!Directory.Exists(folder)) return;
            foreach (string file in Directory.GetFiles(folder, prefix + "*")) File.Delete(file);
        }

        private static string Text(double value)
        {
            return value.ToString("0.######", CultureInfo.InvariantCulture);
        }
    }
}
