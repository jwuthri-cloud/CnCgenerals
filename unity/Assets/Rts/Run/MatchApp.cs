// The match without an engine (hand-written; docs/unity/unity-layer.md, section 7.3). MatchApp makes and owns every
// part and runs one frame per call. It is the twin of main() and draw() of src/web/play-page.ts, with MatchRunner in
// the place of the worker link. Rules kept from play-page.ts: the viewer and the sight viewer (:240, :252), the
// controller only for a person (:347-360), the hit tester with the viewer (:361), the HUD speeds and setters
// (:372-387), the start hold (:308-311, :473-475), the camera start (:480-489), the step of a frame (:427), the frame
// times (:418-431), the state of window.__play (:447-471) and the status texts (:278-284, :496-502).
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using Rts.Matches;
using Rts.Data;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    /// One MatchApp is one match; a new match is a new MatchApp. The work of each part in a frame runs in its own
    /// guard (PartKeys). A part that throws is switched off for the rest of the match: its error goes into
    /// FrameOutput.newErrors once and into the status line, and the other parts go on.
    public sealed class MatchApp : IDisposable
    {
        public const double MAX_STEP_MS = 100;   // play-page.ts:62: upper bound of the step of animation and camera
        public const int FRAME_SAMPLES = 600;    // play-page.ts:54: capacity of the frame-time ring
        public const int FRAME_RATE_FRAMES = 60; // play-page.ts:56: the top bar's frames per second average this many frames

        public MatchConfig config { get; }
        public int? viewer { get; }             // MatchConfig.HUMAN_PLAYER, or null in watch mode
        public MatchView view { get; }
        public Sight sight { get; }
        public MapRender map { get; }
        public Heightfield ground { get; }
        public MatchCamera camera { get; }
        public Controller controller { get; }   // null in watch mode
        public Hud hud { get; }
        public MatchFeed feed { get; }          // null when the feed failed at start
        public PointFeed points { get; }        // the capture points as the viewer sees them; null when the feed failed at start
        public Rts.Matches.MatchMapPlayer[] seeps { get; } // the map's oil seeps (section 3.10): public map data, drawn as stains

        /// The pointer's cursor at client point (x, y): "select", "move", "attack", "capture", "build" or "blocked". Over the HUD,
        /// in watch mode or with nothing to order: "select".
        public string CursorKind(double x, double y, bool ctrl = false)
        {
            if (controller == null || hud == null || hud.TakesPointer(x, y)) return CURSOR_SELECT;
            Mode mode = controller.mode;
            if (mode.kind == "attackMove") return CURSOR_ATTACK;
            if (mode.kind == "patrol") return CURSOR_PATROL;
            if (mode.kind == "guard") return CURSOR_GUARD;
            if (mode.kind == "forceFire") return CURSOR_FORCE;
            if (mode.kind == "target" || mode.kind == "power") return CURSOR_TARGET;
            if (mode.kind == "place") return mode.refusal == null || mode.refusal == "pending" ? CURSOR_BUILD : CURSOR_BLOCKED;
            if (controller.selectionKind != "units" || picker == null || view.latest == null) return CURSOR_SELECT;
            Hit hit = picker.HitAt(x, y);
            // Ctrl + right click force-fires at whatever is under the pointer.
            if (ctrl && (hit.kind == "ground" || hit.kind == "entity")) return CURSOR_FORCE;
            if (controller.CapturePointAt(hit) >= 0) return CURSOR_CAPTURE;
            if (hit.kind == "ground") return CURSOR_MOVE;
            if (hit.kind == "entity" && hit.row < view.latest.count && view.latest.owner[hit.row] != viewer) return CURSOR_ATTACK;
            return CURSOR_SELECT;
        }

        /// The row of the entity that a left click at the pointer would pick, or -1: none in watch mode, while
        /// placing, during a drag, over the HUD or outside the view. hostile: the entity is not the viewer's.
        public int HoverRow(InputFrame input, out bool hostile)
        {
            hostile = false;
            if (controller == null || hud == null || view.latest == null || !IsOn(PartKeys.INPUT)) return -1;
            if (!input.pointerInside || matchInput.dragging || controller.mode.kind == "place" || hud.TakesPointer(input.pointerX, input.pointerY)) return -1;
            Hit hit = picker.HitAt(input.pointerX, input.pointerY);
            if (hit.kind != "entity" || hit.row >= view.latest.count) return -1;
            hostile = view.latest.owner[hit.row] != viewer;
            return hit.row;
        }

        /// A fixed point for the aim circle instead of the pointer (the playtest pictures have no pointer); null = the pointer.
        public GroundPoint aimAt;

        /// In power mode, the ground point under the pointer for the aim circle; else null (also over the HUD).
        public GroundPoint AimPoint(InputFrame input)
        {
            if (controller == null || controller.mode.kind != "power" || hud == null) return null;
            if (aimAt != null) return aimAt;
            if (!input.pointerInside || hud.TakesPointer(input.pointerX, input.pointerY)) return null;
            return camera.GroundAt(input.pointerX, input.pointerY);
        }

        public const string CURSOR_SELECT = "select", CURSOR_MOVE = "move", CURSOR_ATTACK = "attack", CURSOR_BUILD = "build", CURSOR_BLOCKED = "blocked", CURSOR_CAPTURE = "capture", CURSOR_TARGET = "target";
        /// The unit order modes (patrol, guard) and force-fire (its mode, or Ctrl held with units selected).
        public const string CURSOR_PATROL = "patrol", CURSOR_GUARD = "guard", CURSOR_FORCE = "force";

        /// The drawn top of each structure type's model (0 = not known yet): the bars sit above it, not above the
        /// height table of the old built-in models.
        public void SetStructureTops(float[] tops)
        {
            if (overlay != null) overlay.SetStructureTops(tops);
            if (picker != null) picker.SetStructureTops(tops);
        }

        /// The drawn size of each unit type's model (EntityViews.unitRadius and unitHeight, world units; 0 = not
        /// known yet): the picker picks the drawn body and the hover ring goes around it.
        public void SetUnitSizes(float[] radii, float[] heights)
        {
            if (picker != null) picker.SetUnitSizes(radii, heights);
            if (overlay != null) overlay.SetUnitRadii(radii);
        }

        /// Whether the overlay draws its own shot and death billboards (true by default). A display driver with its
        /// own effects turns them off.
        public void ShowOverlayEffects(bool shown)
        {
            if (overlay != null) overlay.drawEffects = shown;
        }
        public UnitTypeDef[] unitTypes { get; } // MatchDataModule.MATCH_UNIT_TYPES

        private readonly Func<double> clock;
        private readonly FrameTimes frames;
        private readonly MatchRunner runner;
        /// The runner itself, or the worker thread around it (the host of the constructor). Every call after the start
        /// goes through it.
        private readonly IRunnerLink link;
        /// The snapshots that left the view, and the frame in which they left: two frames later nothing reads them,
        /// and they go back to the link (IRunnerLink.Recycle).
        private readonly List<Snapshot> retired = new List<Snapshot>();
        private readonly List<int> retiredFrame = new List<int>();
        /// A snapshot is handed back this many frames after it left the view.
        private const int RECYCLE_AFTER_FRAMES = 2;
        private readonly TerrainData terrain;   // null when the terrain failed at start
        private readonly FogTexture fog;        // null without a sight viewer, or when the fog failed at start
        private readonly Overlay overlay;       // null when the overlay failed at start
        private readonly SoundCues sounds;
        private readonly HitTester hitTester;
        /// What a click, the cursor and the hover ring pick (the forgiving picker of the Unity build).
        public Picker picker { get; }
        private readonly MatchInput matchInput;
        private readonly OverlayInput overlayInput;
        private readonly FrameOutput output = new FrameOutput();
        private readonly List<PartError> errors = new List<PartError>();      // every error, in order
        private readonly List<PartError> startErrors = new List<PartError>(); // errors of the constructor, for frame 0
        private readonly List<string> partsOff = new List<string>();          // in the order they failed
        private int frameIndex = -1;    // index of the running or the last Frame call; -1 before the first
        private double clientWidth;     // client units: the last width that a frame gave
        private double previousMs;      // nowMs of the last Frame call; the start time before the first
        private double frameNowMs;      // nowMs of the running Frame call; the start time before the first
        private int intentsSent;
        private MatchResult result;     // null until the runner reported the end
        private MatchConfig pendingNext;
        private HudFrame hudFrame;
        private string status;          // FrameOutput.status
        private string statusLine;      // status, then one line per later error (the text of the HUD)

        /// Makes the match in this order: map, heightfield, terrain, view, sight, frame times, runner and its tick-0
        /// snapshot, feed, overlay, fog, camera, controller, hit tester, HUD, input, camera start. The terrain, feed,
        /// overlay and fog are guarded: a failure switches the part off and its error goes into frame 0. Every other
        /// failure throws out of the constructor. The match is held until the second Frame call.
        public MatchApp(MatchConfig config, MapFileBytes files, double clientWidth, Func<double> clock)
            : this(config, files, clientWidth, clock, null)
        {
        }

        /// host: null runs the runner in this thread, one wake per Frame. Else it gets the runner after its tick-0
        /// snapshot and gives the link that MatchApp uses from then on (Rts.Game.SimThread: the runner on a worker
        /// thread; the clock must then be safe to read from that thread). Dispose ends the link.
        public MatchApp(MatchConfig config, MapFileBytes files, double clientWidth, Func<double> clock, Func<MatchRunner, IRunnerLink> host)
        {
            if (config == null) throw new SimException("match app: the config is null");
            if (files == null) throw new SimException("match app: the map files are null");
            if (clock == null) throw new SimException("match app: the clock is null");
            if (!IsFinite(clientWidth) || clientWidth <= 0)
            {
                throw new SimException("match app: the client width must be finite and above 0, got " + clientWidth);
            }
            this.config = config;
            this.clock = clock;
            this.clientWidth = clientWidth;
            viewer = config.viewer;
            unitTypes = MatchDataModule.MATCH_UNIT_TYPES;
            sounds = new SoundCues(unitTypes, viewer);
            RefreshStatus();

            double nowMs = ReadClock();
            previousMs = nowMs;
            frameNowMs = nowMs;
            LoadedMap loaded = MapFiles.Load(files);
            map = loaded.render;
            ground = HeightfieldModule.CreateHeightfield(map);
            try
            {
                terrain = TerrainData.Build(map, ground);
            }
            catch (Exception error)
            {
                Fail(PartKeys.TERRAIN, error);
            }

            view = ViewModule.CreateMatchView(config.speed);
            MapSize mapSize = new MapSize { width = map.width, height = map.height };
            // With fog off the person still plays player 0, but sees everything (play-page.ts:251-252).
            sight = SightModule.CreateSight(mapSize, unitTypes, config.sightViewer);
            frames = FrameTimesModule.CreateFrameTimes(FRAME_SAMPLES);

            // The runner starts held; its first Pump gives the tick-0 snapshot, which the controller does not get
            // (the controller is made after it, play-page.ts:269-273 and :347).
            runner = new MatchRunner(config, loaded.mapJson, clock, nowMs);
            TakeFirstSnapshot(runner.Pump(nowMs), nowMs);
            link = host == null ? runner : host(runner);
            if (link == null) throw new SimException("match app: the host gave no runner link");

            try
            {
                // The amounts of the setting "Resources per deposit", as the simulation has them, so a fresh deposit
                // shows full at any percent.
                feed = new MatchFeed(view, sight, ground, unitTypes, Rts.Matches.SetupModule.ScaleResources(loaded.matchMap.resources, config.resourcePercent));
                points = new PointFeed(ground);
                seeps = loaded.matchMap.seeps;
            }
            catch (Exception error)
            {
                Fail(PartKeys.FEED, error);
            }
            try
            {
                overlay = new Overlay(unitTypes, ground);
            }
            catch (Exception error)
            {
                Fail(PartKeys.OVERLAY, error);
            }
            // The fog texture exists only when the sight has a viewer (play-page.ts:330).
            if (sight.viewer.HasValue)
            {
                try
                {
                    fog = new FogTexture(sight, map.width, map.height);
                }
                catch (Exception error)
                {
                    Fail(PartKeys.FOG, error);
                }
            }

            camera = new MatchCamera(ground, this.clientWidth);
            if (viewer.HasValue)
            {
                controller = ControllerModule.CreateController(new ControllerDeps
                {
                    viewer = MatchConfig.HUMAN_PLAYER,
                    view = view,
                    sight = sight,
                    unitTypes = unitTypes,
                    maxUnitsPerPlayer = MatchDataModule.MATCH_START.maxUnitsPerPlayer,
                    map = mapSize,
                    send = Send,
                    probe = Probe,
                    marker = Marker,
                    notify = Notify,
                });
            }
            // The hit tester gets the viewer, not the sight's viewer (play-page.ts:361).
            hitTester = HitTestModule.CreateHitTester(new HitTesterDeps
            {
                view = view,
                sight = sight,
                mapper = camera,
                unitTypes = unitTypes,
                viewer = viewer,
            });
            picker = new Picker(view, sight, camera, ground, unitTypes, viewer);
            hud = new Hud(new HudDeps
            {
                viewer = viewer,
                view = view,
                sight = sight,
                controller = controller,
                camera = camera,
                projector = camera,
                map = map,
                nodes = loaded.matchMap.resources,
                unitTypes = unitTypes,
                maxUnitsPerPlayer = MatchDataModule.MATCH_START.maxUnitsPerPlayer,
                speeds = config.speedChoices,
                setSpeed = SetSpeed,
                setPaused = SetPaused,
                paused = RunnerPaused,
                frameRate = FrameRate,
                newMatch = NewMatch,
                press = enabled => Cue(() => sounds.OnHudPress(enabled)),
            });
            matchInput = new MatchInput(new MatchInputDeps
            {
                controller = controller,
                hitTester = hitTester,
                picker = picker,
                camera = camera,
                turner = camera,
                mapper = camera,
                view = view,
                unitTypes = unitTypes,
                hud = hud,
                togglePause = TogglePause,
                toggleFullScreen = ToggleFullScreen,
            });
            overlayInput = new OverlayInput
            {
                view = view,
                sight = sight,
                controller = controller,
                camera = output.cameraPose,
            };
            PlaceCamera();
            // The pose is valid from the start, so that it keeps sensible values if the camera fails in frame 0.
            camera.WritePose(output.cameraPose);
        }

        /// One frame. nowMs: the display clock in ms, on the timeline of the constructor's clock; it must not go back.
        /// Order: begin (step, width, start hold), runner and its events, blend factor and feed, input, camera, fog and
        /// overlay, HUD, frame times, then the output. Never throws for an error of a part; throws for a wrong argument
        /// (before it changes anything) and for a fault of MatchApp itself, after which the app must not be called again.
        public FrameOutput Frame(InputFrame input, double nowMs)
        {
            if (input == null) throw new SimException("match app: the input frame is null");
            if (!IsFinite(nowMs) || nowMs < previousMs)
            {
                throw new SimException("match app: nowMs " + nowMs + " is not finite or is before the last time " + previousMs);
            }
            if (!IsFinite(input.clientWidth) || input.clientWidth < 0)
            {
                throw new SimException("match app: the client width of the input frame must be finite and >= 0, got " + input.clientWidth);
            }

            // 0. Begin.
            frameIndex++;
            output.newErrors.Clear();
            sounds.BeginFrame(nowMs);
            if (frameIndex == 0) output.newErrors.AddRange(startErrors);
            double cpuStartMs = ReadClock();
            frameNowMs = nowMs;
            output.toggleFullScreen = false;
            output.nextMatch = null;
            // play-page.ts:427: 0 in the first frame.
            double stepMs = frameIndex == 0 ? 0 : Min(MAX_STEP_MS, nowMs - previousMs);
            // A width of 0 (a minimised window) keeps the last width.
            if (input.clientWidth > 0) clientWidth = input.clientWidth;
            if (IsOn(PartKeys.CAMERA))
            {
                try
                {
                    camera.SetViewport(clientWidth);
                }
                catch (Exception error)
                {
                    Fail(PartKeys.CAMERA, error);
                }
            }
            // The first frame has been drawn: the start hold ends now (play-page.ts:473-475).
            if (frameIndex == 1 && IsOn(PartKeys.RUNNER))
            {
                try
                {
                    link.ReleaseHold(nowMs);
                }
                catch (Exception error)
                {
                    Fail(PartKeys.RUNNER, error);
                }
            }

            // 1. Runner: one wake, then its events in order. The events after a runner failure are dropped.
            if (IsOn(PartKeys.RUNNER))
            {
                List<RunnerEvent> events = null;
                try
                {
                    RecycleOld();
                    events = link.Pump(nowMs);
                }
                catch (Exception error)
                {
                    Fail(PartKeys.RUNNER, error);
                }
                if (events != null)
                {
                    int count = events.Count;
                    for (int i = 0; i < count && IsOn(PartKeys.RUNNER); i++) TakeEvent(events[i], nowMs);
                }
            }

            // 2. The blend factor of this frame, then the feed (play-page.ts:398).
            double alpha = view.Alpha(nowMs);
            if (IsOn(PartKeys.FEED))
            {
                try
                {
                    feed.Update(alpha, stepMs);
                    points.Update(view.latest, sight);
                }
                catch (Exception error)
                {
                    Fail(PartKeys.FEED, error);
                }
            }

            // 3. Input. A failed update also ends the gesture under way.
            if (IsOn(PartKeys.INPUT))
            {
                try
                {
                    matchInput.Update(input, nowMs);
                }
                catch (Exception error)
                {
                    Fail(PartKeys.INPUT, error);
                    StopInput();
                }
                if (controller != null) Cue(() => sounds.OnSelection(controller.selection));
            }

            // 4. Camera.
            if (IsOn(PartKeys.CAMERA))
            {
                try
                {
                    camera.Update(stepMs);
                    camera.WritePose(output.cameraPose);
                }
                catch (Exception error)
                {
                    Fail(PartKeys.CAMERA, error);
                }
            }

            // 5. What to draw: fog, then the overlays (play-page.ts:403-407).
            if (fog != null && IsOn(PartKeys.FOG))
            {
                try
                {
                    fog.Update(stepMs);
                }
                catch (Exception error)
                {
                    Fail(PartKeys.FOG, error);
                }
            }
            if (IsOn(PartKeys.OVERLAY))
            {
                try
                {
                    overlayInput.alpha = alpha;
                    overlayInput.stepMs = stepMs;
                    overlayInput.hoverRow = HoverRow(input, out overlayInput.hoverHostile);
                    overlayInput.aim = AimPoint(input);
                    overlay.Build(overlayInput);
                }
                catch (Exception error)
                {
                    Fail(PartKeys.OVERLAY, error);
                }
            }

            // 6. The heads-up display, with the status line of the errors so far.
            if (IsOn(PartKeys.HUD))
            {
                try
                {
                    hudFrame = hud.Build(nowMs, clientWidth, statusLine);
                }
                catch (Exception error)
                {
                    Fail(PartKeys.HUD, error);
                }
            }

            // 7. Frame times after each frame but the first (play-page.ts:429). The CPU time is the time of Frame.
            // Unity has no hidden page, so `hidden` is false.
            if (frameIndex > 0 && IsOn(PartKeys.FRAMES))
            {
                try
                {
                    frames.Add(nowMs - previousMs, ReadClock() - cpuStartMs, false);
                }
                catch (Exception error)
                {
                    Fail(PartKeys.FRAMES, error);
                }
            }

            previousMs = nowMs;
            Snapshot latest = view.latest;
            output.frame = frameIndex;
            output.clientWidth = clientWidth;
            output.tick = latest.tick;
            output.over = latest.over;
            output.result = result;
            output.status = status;
            output.terrain = IsOn(PartKeys.TERRAIN) ? terrain : null;
            output.fog = IsOn(PartKeys.FOG) ? fog : null;
            bool feedOn = IsOn(PartKeys.FEED);
            output.units = feedOn ? feed.units : null;
            output.structures = feedOn ? feed.structures : null;
            output.resources = feedOn ? feed.resources : null;
            output.points = feedOn ? points : null;
            output.animationSeconds = feedOn ? feed.animationSeconds : 0;
            output.overlay = IsOn(PartKeys.OVERLAY) ? overlay.batch : null;
            output.deaths = IsOn(PartKeys.OVERLAY) ? overlay.deaths : null;
            output.hud = IsOn(PartKeys.HUD) ? hudFrame : null;
            output.sounds = IsOn(PartKeys.SOUND) ? sounds.cues : null;
            output.nextMatch = pendingNext;
            pendingNext = null;
            return output;
        }

        /// The display driver calls this when one of its views threw (it has logged the error). The error joins
        /// State().errors, State().partsOff and the status line; it is not put into FrameOutput.newErrors.
        /// view: a key that starts with "view.".
        public void ReportDisplayError(string view, string detail)
        {
            if (view == null || !view.StartsWith("view.", StringComparison.Ordinal))
            {
                throw new SimException("match app: a display error needs a key that starts with \"view.\", got \"" + view + "\"");
            }
            if (detail == null) throw new SimException("match app: the display error of " + view + " has no detail");
            AddError(new PartError { part = view, message = FirstLine(detail), detail = detail, frame = frameIndex, tick = TickNow() });
        }

        /// The twin of window.__play.state() (play-page.ts:447-471), for tests. A new object on every call.
        public MatchState State()
        {
            Snapshot snapshot = view.latest;
            int maxUnitsPerPlayer = MatchDataModule.MATCH_START.maxUnitsPerPlayer;
            PlayerState[] players = new PlayerState[snapshot.credits.Length];
            for (int player = 0; player < players.Length; player++)
            {
                PlayerStats stats = HudModelModule.PlayerStats_(snapshot, player, unitTypes, maxUnitsPerPlayer);
                players[player] = new PlayerState
                {
                    credits = stats.credits,
                    units = stats.units,
                    structures = stats.structures,
                    defeated = stats.defeated,
                    rejected = snapshot.rejected[player],
                };
            }
            SelectedEntity[] selection;
            if (controller == null)
            {
                selection = new SelectedEntity[0];
            }
            else
            {
                EntityRef[] refs = controller.selection;
                selection = new SelectedEntity[refs.Length];
                for (int i = 0; i < refs.Length; i++)
                {
                    EntityRef ref_ = refs[i];
                    int row = view.RowOf(ref_);
                    if (row < 0)
                    {
                        throw new SimException("match app: selected entity " + ref_.id + "/" + ref_.serial + " is not in the latest snapshot");
                    }
                    selection[i] = new SelectedEntity
                    {
                        id = ref_.id,
                        serial = ref_.serial,
                        type = unitTypes[snapshot.typeIndex[row]].id,
                        x = ConvertModule.ToWorld(snapshot.x[row]),
                        z = ConvertModule.ToWorld(snapshot.y[row]),
                    };
                }
            }
            GroundPoint target = camera.target;
            CameraState cameraState = new CameraState { x = target.x, z = target.z, radius = camera.radius };
            return new MatchState
            {
                status = status,
                frame = frameIndex + 1,
                tick = snapshot.tick,
                over = snapshot.over,
                result = result,
                viewer = viewer,
                sightViewer = sight.viewer,
                speed = view.speed,
                paused = link.paused,
                players = players,
                selection = selection,
                selectionKind = controller == null ? null : controller.selectionKind,
                mode = controller == null ? null : controller.mode,
                camera = cameraState,
                frameTime = frames.Stats(),
                intentsSent = intentsSent,
                partsOff = partsOff.ToArray(),
                errors = new List<PartError>(errors),
            };
        }

        /// The runner's replay up to now (Session.Replay through the runner). Throws when the runner part is off.
        public ReplayFile Replay()
        {
            if (!IsOn(PartKeys.RUNNER)) throw new SimException("match app: the runner part is off");
            return link.Replay();
        }

        /// Ends the link: the worker thread stops and is joined. MatchBoot calls it when the match goes (Play again, a
        /// stop, the end of the component). A second call does nothing.
        public void Dispose()
        {
            if (!ReferenceEquals(link, runner) && link is IDisposable disposable) disposable.Dispose();
        }

        /// "<reason>, winner <winner or none>" (play-page.ts:282, without "DONE: ").
        public static string EndText(MatchResult result)
        {
            if (result == null) throw new SimException("match app: there is no match result");
            return result.reason + ", winner " + (result.winner.HasValue ? result.winner.Value.ToString() : "none");
        }

        // ---- start

        private void TakeFirstSnapshot(List<RunnerEvent> events, double nowMs)
        {
            foreach (RunnerEvent runnerEvent in events)
            {
                if (runnerEvent.kind == "snapshot")
                {
                    view.Push(runnerEvent.snapshot, nowMs);
                    sight.Update(runnerEvent.snapshot);
                }
                else if (runnerEvent.kind == "error")
                {
                    throw new SimException("match app: the runner failed at start: " + runnerEvent.message);
                }
                else
                {
                    throw new SimException("match app: the runner gave the event \"" + runnerEvent.kind + "\" at start");
                }
            }
            if (view.latest == null) throw new SimException("match app: the runner gave no snapshot at start");
        }

        /// play-page.ts:480-489: a spectator looks at the map centre from the watch radius; a person looks at the
        /// centre of its first structure.
        private void PlaceCamera()
        {
            if (!viewer.HasValue)
            {
                camera.LookAt(ground.width / 2.0, ground.height / 2.0);
                camera.SetRadius(MatchCamera.WATCH_RADIUS);
                return;
            }
            Snapshot latest = view.latest;
            GroundPoint base_ = InputRulesModule.FirstStructureCentre(latest, MatchConfig.HUMAN_PLAYER, unitTypes);
            if (base_ == null)
            {
                throw new SimException("match app: player " + MatchConfig.HUMAN_PLAYER + " has no structure at tick " + latest.tick);
            }
            camera.LookAt(base_.x, base_.z);
        }

        // ---- runner events (play-page.ts:268-295)

        private void TakeEvent(RunnerEvent runnerEvent, double nowMs)
        {
            switch (runnerEvent.kind)
            {
                case "snapshot":
                    // The view and the sight change together, or the runner part is switched off.
                    try
                    {
                        Snapshot leaving = view.previous;
                        view.Push(runnerEvent.snapshot, nowMs);
                        sight.Update(runnerEvent.snapshot);
                        if (leaving != null)
                        {
                            retired.Add(leaving);
                            retiredFrame.Add(frameIndex);
                        }
                    }
                    catch (Exception error)
                    {
                        Fail(PartKeys.RUNNER, error);
                        return;
                    }
                    if (controller != null && IsOn(PartKeys.INPUT))
                    {
                        try
                        {
                            controller.OnSnapshot();
                        }
                        catch (Exception error)
                        {
                            Fail(PartKeys.INPUT, error);
                        }
                    }
                    Cue(() => sounds.OnSnapshot(view));
                    if (IsOn(PartKeys.OVERLAY))
                    {
                        try
                        {
                            overlay.OnSnapshot(view, sight);
                        }
                        catch (Exception error)
                        {
                            Fail(PartKeys.OVERLAY, error);
                        }
                    }
                    return;
                case "probe":
                    // Probes come only from the controller, so a watched match has none.
                    if (controller != null && IsOn(PartKeys.INPUT))
                    {
                        try
                        {
                            controller.OnProbe(runnerEvent.request, runnerEvent.refusal);
                        }
                        catch (Exception error)
                        {
                            Fail(PartKeys.INPUT, error);
                        }
                    }
                    return;
                case "ended":
                    if (runnerEvent.result == null)
                    {
                        FailWith(PartKeys.RUNNER, "the runner ended the match without a result", "runner event \"ended\" without a result");
                        return;
                    }
                    // The end screen shows also after an error; the status keeps the first error.
                    result = runnerEvent.result;
                    RefreshStatus();
                    Cue(() => sounds.OnEnd(result));
                    if (IsOn(PartKeys.HUD))
                    {
                        try
                        {
                            hud.ShowEnd(result);
                        }
                        catch (Exception error)
                        {
                            Fail(PartKeys.HUD, error);
                        }
                    }
                    return;
                case "replay":
                    // No replay file in the first version; MatchRunner.finalReplay keeps the replay for tests.
                    return;
                case "error":
                    FailWith(PartKeys.RUNNER, runnerEvent.message, "runner event \"error\": " + runnerEvent.message);
                    return;
                default:
                    FailWith(PartKeys.RUNNER, "unknown runner event \"" + runnerEvent.kind + "\"", "unknown runner event \"" + runnerEvent.kind + "\"");
                    return;
            }
        }

        // ---- delegates of the parts; each runs in the guard of the part it calls and does nothing when that part is off

        private void Send(PlayerIntent intent)
        {
            if (!IsOn(PartKeys.RUNNER)) return;
            try
            {
                link.Submit(intent);
                intentsSent++;
                Cue(() => sounds.OnIntent(intent));
            }
            catch (Exception error)
            {
                Fail(PartKeys.RUNNER, error);
            }
        }

        private void Probe(int request, int typeIndex, int tileX, int tileY)
        {
            if (!IsOn(PartKeys.RUNNER)) return;
            try
            {
                link.Probe(request, typeIndex, tileX, tileY);
            }
            catch (Exception error)
            {
                Fail(PartKeys.RUNNER, error);
            }
        }

        private void Marker(double x, double z, string kind)
        {
            if (!IsOn(PartKeys.OVERLAY)) return;
            try
            {
                overlay.AddMarker(x, z, kind);
            }
            catch (Exception error)
            {
                Fail(PartKeys.OVERLAY, error);
            }
        }

        private void Notify(string notice)
        {
            if (!IsOn(PartKeys.HUD)) return;
            try
            {
                hud.Notify(notice, frameNowMs);
                Cue(() => sounds.OnNotice(notice));
            }
            catch (Exception error)
            {
                Fail(PartKeys.HUD, error);
            }
        }

        /// play-page.ts:373-376: the view's speed, then the runner's.
        private void SetSpeed(int speed)
        {
            if (!IsOn(PartKeys.RUNNER)) return;
            try
            {
                view.speed = speed;
                link.SetSpeed(speed);
            }
            catch (Exception error)
            {
                Fail(PartKeys.RUNNER, error);
            }
        }

        /// The runner keeps the person's pause, also while it holds the start (play-page.ts:343-346). Public for the
        /// pause menu of Rts.Game.GameShell; the runner's pause stops the ticks and changes nothing of the match.
        public void SetPaused(bool paused)
        {
            if (!IsOn(PartKeys.RUNNER)) return;
            try
            {
                link.SetPaused(paused, frameNowMs);
            }
            catch (Exception error)
            {
                Fail(PartKeys.RUNNER, error);
            }
        }

        /// The P key (play-page.ts:387).
        private void TogglePause()
        {
            if (!IsOn(PartKeys.RUNNER)) return;
            try
            {
                link.SetPaused(!link.paused, frameNowMs);
            }
            catch (Exception error)
            {
                Fail(PartKeys.RUNNER, error);
            }
        }

        private bool RunnerPaused()
        {
            return link.paused;
        }

        /// Hands back the snapshots that left the view RECYCLE_AFTER_FRAMES frames ago or more (the HUD and the views
        /// read the last frame's snapshots in this frame).
        private void RecycleOld()
        {
            int done = 0;
            while (done < retired.Count && retiredFrame[done] <= frameIndex - RECYCLE_AFTER_FRAMES)
            {
                link.Recycle(retired[done]);
                done++;
            }
            if (done == 0) return;
            retired.RemoveRange(0, done);
            retiredFrame.RemoveRange(0, done);
        }

        /// The top bar's frames per second (play-page.ts:379). When the frame times are off this is 0 (the HUD then shows
        /// "-", as before the first sample); the status line shows their error.
        private double FrameRate()
        {
            if (!IsOn(PartKeys.FRAMES)) return 0;
            try
            {
                return frames.FrameRate(FRAME_RATE_FRAMES);
            }
            catch (Exception error)
            {
                Fail(PartKeys.FRAMES, error);
                return 0;
            }
        }

        /// The F key: the display driver switches the full screen.
        private void ToggleFullScreen()
        {
            output.toggleFullScreen = true;
        }

        /// "Play again": the next FrameOutput carries the config of the next match.
        private void NewMatch()
        {
            pendingNext = config.NextMatch();
        }

        // ---- errors and status

        /// A call into the sound cues, in the guard of the sound part.
        private void Cue(Action call)
        {
            if (!IsOn(PartKeys.SOUND)) return;
            try
            {
                call();
            }
            catch (Exception error)
            {
                Fail(PartKeys.SOUND, error);
            }
        }

        private bool IsOn(string part)
        {
            return !partsOff.Contains(part);
        }

        private void StopInput()
        {
            try
            {
                matchInput.Stop();
            }
            catch (Exception error)
            {
                Fail(PartKeys.INPUT, error);
            }
        }

        private void Fail(string part, Exception error)
        {
            FailWith(part, FirstLine(error.Message), error.ToString());
        }

        /// Switches the part off and records its error: for frame 0 when it happens in the constructor, else for
        /// this frame's FrameOutput.newErrors.
        private void FailWith(string part, string message, string detail)
        {
            PartError partError = new PartError { part = part, message = message, detail = detail, frame = frameIndex, tick = TickNow() };
            if (frameIndex < 0) startErrors.Add(partError);
            else output.newErrors.Add(partError);
            AddError(partError);
        }

        private void AddError(PartError partError)
        {
            errors.Add(partError);
            if (!partsOff.Contains(partError.part)) partsOff.Add(partError.part);
            RefreshStatus();
        }

        /// The tick of the latest snapshot, or 0 before the first snapshot.
        private int TickNow()
        {
            return view == null || view.latest == null ? 0 : view.latest.tick;
        }

        /// The first error stays in the status; the end does not replace it (play-page.ts:280, :496-502).
        private void RefreshStatus()
        {
            if (errors.Count > 0) status = ErrorText(errors[0]);
            else if (result != null) status = "DONE: " + EndText(result);
            else status = "RUNNING";
            string line = status;
            for (int i = 1; i < errors.Count; i++) line += "\n" + ErrorText(errors[i]);
            statusLine = line;
        }

        private static string ErrorText(PartError partError)
        {
            return "ERROR: " + partError.part + ": " + partError.message;
        }

        private static string FirstLine(string text)
        {
            int end = text.IndexOf('\n');
            if (end < 0) return text;
            if (end > 0 && text[end - 1] == '\r') end--;
            return text.Substring(0, end);
        }

        private double ReadClock()
        {
            double ms = clock();
            if (!IsFinite(ms)) throw new SimException("match app: the clock gave " + ms + " ms");
            return ms;
        }
    }
}
