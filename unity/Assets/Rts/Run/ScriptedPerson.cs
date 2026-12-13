// The scripted person of the tests (docs/unity/unity-layer.md, section 7.7): a person who plays one match through
// InputFrames only. RunScriptTest (CI) and the play-mode test run this one script, so both play the same match.
// It holds no rule of the TypeScript code. It drives the rules that MatchApp keeps: the routing of src/web/play/input.ts
// (a press on a panel belongs to the heads-up display, a right press orders, a left drag selects, a left press while
// placing builds) and the button keys of src/web/play/hud-text.ts ("build:<typeId>", "train:<typeId>").
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using Rts.Data;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    /// The person of docs/unity/unity-layer.md, section 7.7, shared by RunScriptTest (CI) and PlayMatchTests (play mode).
    /// Steps, in order: start, box, move, build-button, build-ground, build-click, select-hq, train, end.
    /// The driver calls Next before each MatchApp.Frame and Observe after it, for every frame.
    public sealed class ScriptedPerson
    {
        public const double FRAME_MS = 25;
        public const int MAX_FRAMES = 2400;
        /// The ticks at which the play-mode test writes a picture.
        public static readonly int[] PICTURE_TICKS = { 0, 300, 900 };

        private const long SEED = 4;
        private const string MAP_NAME = "spike-crossing";
        private const int SPEED = 4;

        private static readonly string[] STEPS = { "start", "box", "move", "build-button", "build-ground", "build-click", "select-hq", "train", "end" };
        private const int STEP_START = 0;
        private const int STEP_BOX = 1;
        private const int STEP_MOVE = 2;
        private const int STEP_BUILD_BUTTON = 3;
        private const int STEP_BUILD_GROUND = 4;
        private const int STEP_BUILD_CLICK = 5;
        private const int STEP_SELECT_HQ = 6;
        private const int STEP_TRAIN = 7;
        private const int STEP_END = 8;

        /// The selection box reaches this far past the harvesters on each side (client units).
        private const double BOX_MARGIN = 24;
        /// HitTester picks a unit at this height above the ground (HitTestModule.PICK_HEIGHT, internal to Rts.Core).
        private const double PICK_HEIGHT = 0.6;
        /// The move order goes to this ground point (world units).
        private const double MOVE_X = 24;
        private const double MOVE_Z = 18;
        /// The centre of tile (22, 10) for a footprint of 3: the barracks goes there (world units).
        private const double BUILD_X = 23.5;
        private const double BUILD_Z = 11.5;
        private const int BUILD_TILE_X = 22;
        private const int BUILD_TILE_Y = 10;
        private const string BUILD_KEY = "build:usa_training_ground";
        private const string TRAIN_KEY = "train:usa_cargo_hauler";
        private const string BARRACKS = "usa_training_ground";
        private const string HEADQUARTERS = "usa_headquarters";
        /// The player's structures after the barracks is placed: the headquarters and the barracks.
        private const int STRUCTURES_AFTER_BUILD = 2;
        private const int INTENTS_AFTER_MOVE = 1;
        private const int INTENTS_AFTER_BUILD = 2;
        private const int INTENTS_AFTER_TRAIN = 3;
        private static readonly string[] COMMAND_TYPES = { "move", "build", "train" };

        // The limits of the waits. The HUD lays out its command grid at most every 100 ms (Hud.REFRESH_INTERVAL_MS),
        // so a button may appear a few frames after the selection changed.
        private const int HUD_WAIT_FRAMES = 20;
        private const int MOVE_WAIT_FRAMES = 120;
        private const int GROUND_WAIT_FRAMES = 60;
        private const int STRUCTURE_WAIT_FRAMES = 30;
        private const int TRAIN_WAIT_TICKS = 450;

        private readonly double clientWidth;
        private readonly int harvesterType;
        private readonly int harvesterCount;
        private readonly int barracksType;
        private readonly InputFrame frame = new InputFrame();

        private int stepIndex;
        private int phase;          // the place inside the current step
        private int waited;         // frames waited in the current phase
        private bool acted;         // Next did the action of the current phase in this frame
        private int inputFrame = -1;    // the frame index of the last Next
        private int observedFrame = -1; // the frame index of the last Observe

        // The person's mouse: it stays where it was until the script moves it.
        private double pointerX;
        private double pointerY;
        private bool pointerInside;
        private bool leftDown;
        private bool rightDown;

        private GroundPoint baseCentre;     // centre of the headquarters at tick 0
        private EntityRef[] harvesters;     // the player's harvesters when the box step starts
        private double boxLeft;             // the box of the box step, client units
        private double boxTop;
        private double boxRight;
        private double boxBottom;
        private double moveDistance;       // mean distance of the harvesters to the move point at the order
        private int trainTick;

        /// MatchConfig.Create(4, "spike-crossing", false, 4, null): a person, fog by the default rule.
        public static MatchConfig Config()
        {
            return MatchConfig.Create(SEED, MAP_NAME, false, SPEED, null);
        }

        /// clientWidth: client units of every frame of the script; finite and > 0.
        public ScriptedPerson(double clientWidth)
        {
            if (!IsFinite(clientWidth) || clientWidth <= 0)
            {
                throw new SimException("scripted person: the client width must be finite and > 0, got " + clientWidth);
            }
            this.clientWidth = clientWidth;
            harvesterType = MatchDataModule.MATCH_FACTIONS[MatchDataModule.FactionIndex(MatchDataModule.DEFAULT_FACTION)].startHarvester;
            harvesterCount = MatchDataModule.MATCH_START.harvesterCount;
            barracksType = MatchDataModule.MatchTypeIndex(BARRACKS);
            log = new List<string>();
        }

        /// Every step passed.
        public bool done { get; private set; }
        /// null, or "<step>: <what was expected> / <what was seen>". The script stops at the first failure.
        public string failure { get; private set; }
        /// The name of the current step (the last step once done).
        public string step
        {
            get { return STEPS[stepIndex]; }
        }
        /// One line per finished step: "<step> frame <f> tick <t>".
        public List<string> log { get; }

        /// The input of the next frame: one reused InputFrame, focused, SetScreen at clientWidth x 1080. Never null.
        /// previous: the output of the last frame, or null before the first frame. After a failure or the end the
        /// mouse does nothing more.
        public InputFrame Next(MatchApp app, FrameOutput previous)
        {
            if (app == null) throw new SimException("scripted person: Next needs the app");
            int next = previous == null ? 0 : previous.frame + 1;
            frame.Clear();
            frame.focused = true;
            frame.SetScreen(clientWidth, InputFrame.CLIENT_HEIGHT);
            frame.left.held = leftDown;
            frame.right.held = rightDown;
            acted = false;
            if (failure == null && !done)
            {
                bool observed = previous == null ? observedFrame == -1 : previous.frame == observedFrame;
                if (!observed) Fail("Observe after every frame", "frame " + (next - 1) + " was not observed");
                else Act(app);
            }
            inputFrame = next;
            frame.pointerX = pointerX;
            frame.pointerY = pointerY;
            frame.pointerInside = pointerInside;
            return frame;
        }

        /// Reads the output of the frame just run (the frame of the last Next): checks the current step, advances the
        /// steps, records a failure. Does nothing after a failure or the end.
        public void Observe(MatchApp app, FrameOutput output)
        {
            if (app == null || output == null) throw new SimException("scripted person: Observe needs the app and the frame output");
            if (failure != null || done) return;
            if (output.frame != inputFrame)
            {
                Fail("the output of frame " + inputFrame + " (the frame of the last input)", "frame " + output.frame);
                return;
            }
            observedFrame = output.frame;
            if (output.status.StartsWith("ERROR: ", StringComparison.Ordinal))
            {
                Fail("no error", output.status);
                return;
            }
            Check(app, output);
            if (!done && failure == null && output.frame + 1 >= MAX_FRAMES)
            {
                Fail("every step within " + MAX_FRAMES + " frames", "not done after frame " + output.frame);
            }
        }

        // ---- what the person does (Next)

        private void Act(MatchApp app)
        {
            switch (stepIndex)
            {
                case STEP_START:
                case STEP_END:
                    return;
                case STEP_BOX:
                    ActBox(app);
                    return;
                case STEP_MOVE:
                    ActMove(app);
                    return;
                case STEP_BUILD_BUTTON:
                    // The build buttons show with nothing or the headquarters selected: Escape drops the harvesters first.
                    if (phase == 0 && app.hud.FindRegion(BUILD_KEY) == null) frame.AddKeyPressed("Escape");
                    else if (phase == 0) PressRegion(app, BUILD_KEY);
                    else if (phase == 1) ReleaseLeft();
                    return;
                case STEP_BUILD_GROUND:
                    // The pointer moves once and stays: the input part moves the ghost under it in every frame.
                    if (phase == 0) MoveToGround(app, BUILD_X, BUILD_Z, "the build point");
                    return;
                case STEP_BUILD_CLICK:
                    if (phase == 0) PressLeft();
                    else if (phase == 1) ReleaseLeft();
                    return;
                case STEP_SELECT_HQ:
                    if (phase == 0 && MoveToGround(app, baseCentre.x, baseCentre.z, "the headquarters centre")) PressLeft();
                    else if (phase == 1) ReleaseLeft();
                    return;
                case STEP_TRAIN:
                    if (phase == 0) PressRegion(app, TRAIN_KEY);
                    else if (phase == 1) ReleaseLeft();
                    return;
                default:
                    throw new SimException("scripted person: unknown step index " + stepIndex);
            }
        }

        /// Press at the top left corner of the box around the harvesters, drag to the bottom right corner, release
        /// there. The far corner follows the harvesters, which may move while the button is held.
        private void ActBox(MatchApp app)
        {
            if (phase == 0)
            {
                harvesters = OwnHarvesters(app.view.latest);
                if (harvesters.Length != harvesterCount)
                {
                    Fail(harvesterCount + " harvesters of player " + MatchConfig.HUMAN_PLAYER, harvesters.Length + " harvesters");
                    return;
                }
                if (!MeasureBox(app)) return;
                if (!IsWorldPoint(app, boxLeft, boxTop, "the first box corner")) return;
                MoveTo(boxLeft, boxTop);
                PressLeft();
                return;
            }
            if (!MeasureBox(app)) return;
            MoveTo(boxRight, boxBottom);
            if (phase == 2) ReleaseLeft();
        }

        /// Writes the box around the screen points of the harvesters, grown by BOX_MARGIN, into boxLeft, boxTop,
        /// boxRight, boxBottom. The points are those the hit tester uses: the latest positions at PICK_HEIGHT.
        private bool MeasureBox(MatchApp app)
        {
            Snapshot latest = app.view.latest;
            double left = double.PositiveInfinity;
            double top = double.PositiveInfinity;
            double right = double.NegativeInfinity;
            double bottom = double.NegativeInfinity;
            for (int i = 0; i < harvesters.Length; i++)
            {
                int row = app.view.RowOf(harvesters[i]);
                if (row < 0)
                {
                    Fail("harvester " + RefText(harvesters[i]) + " alive", "gone");
                    return false;
                }
                double x = ConvertModule.ToWorld(latest.x[row]);
                double z = ConvertModule.ToWorld(latest.y[row]);
                ScreenPoint pixel = app.camera.Project(x, app.camera.HeightAt(x, z) + PICK_HEIGHT, z);
                if (pixel == null)
                {
                    Fail("harvester " + RefText(harvesters[i]) + " in front of the camera", "behind it");
                    return false;
                }
                left = Min(left, pixel.x);
                top = Min(top, pixel.y);
                right = Max(right, pixel.x);
                bottom = Max(bottom, pixel.y);
            }
            if (phase == 0)
            {
                boxLeft = left - BOX_MARGIN;
                boxTop = top - BOX_MARGIN;
            }
            boxRight = right + BOX_MARGIN;
            boxBottom = bottom + BOX_MARGIN;
            return true;
        }

        /// A right press and release at the pixel of the move point; then the person waits.
        private void ActMove(MatchApp app)
        {
            if (phase == 0)
            {
                moveDistance = MeanDistance(app);
                if (failure != null) return;
                if (MoveToGround(app, MOVE_X, MOVE_Z, "the move point")) PressRight();
            }
            else if (phase == 1)
            {
                ReleaseRight();
            }
        }

        /// A left press at the centre of the HUD region with this key, once the HUD shows it enabled.
        private void PressRegion(MatchApp app, string key)
        {
            HudRegion region = app.hud.FindRegion(key);
            if (region == null || !region.enabled) return;
            MoveTo(region.x + region.width / 2, region.y + region.height / 2);
            PressLeft();
            acted = true;
        }

        /// Moves the pointer to the pixel of a ground point. Fails when the pixel is off the screen or on the HUD.
        private bool MoveToGround(MatchApp app, double x, double z, string what)
        {
            ScreenPoint pixel = app.camera.Project(x, app.camera.HeightAt(x, z), z);
            if (pixel == null)
            {
                Fail(what + " (" + x + ", " + z + ") in front of the camera", "behind it");
                return false;
            }
            if (!IsWorldPoint(app, pixel.x, pixel.y, what)) return false;
            MoveTo(pixel.x, pixel.y);
            return true;
        }

        /// The point is on the screen and no HUD panel takes it, so a press there acts on the world.
        private bool IsWorldPoint(MatchApp app, double x, double y, string what)
        {
            if (!(x >= 0 && x < clientWidth && y >= 0 && y < InputFrame.CLIENT_HEIGHT))
            {
                Fail(what + " on the screen", PointText(x, y));
                return false;
            }
            if (app.hud.TakesPointer(x, y))
            {
                Fail(what + " off the heads-up display", PointText(x, y) + " is on a panel");
                return false;
            }
            return true;
        }

        private void MoveTo(double x, double y)
        {
            pointerX = x;
            pointerY = y;
            pointerInside = x >= 0 && x < clientWidth && y >= 0 && y < InputFrame.CLIENT_HEIGHT;
        }

        private void PressLeft()
        {
            frame.left.pressed = true;
            frame.left.held = true;
            leftDown = true;
        }

        private void ReleaseLeft()
        {
            frame.left.released = true;
            frame.left.held = false;
            leftDown = false;
        }

        private void PressRight()
        {
            frame.right.pressed = true;
            frame.right.held = true;
            rightDown = true;
        }

        private void ReleaseRight()
        {
            frame.right.released = true;
            frame.right.held = false;
            rightDown = false;
        }

        // ---- what the person sees (Observe)

        private void Check(MatchApp app, FrameOutput output)
        {
            switch (stepIndex)
            {
                case STEP_START:
                    CheckStart(app, output);
                    return;
                case STEP_BOX:
                    if (phase < 2)
                    {
                        phase++;
                        return;
                    }
                    CheckBox(app.State(), output);
                    return;
                case STEP_MOVE:
                    CheckMove(app, output);
                    return;
                case STEP_BUILD_BUTTON:
                    if (phase == 0)
                    {
                        WaitForRegion(app, BUILD_KEY);
                        return;
                    }
                    CheckPlacing(app.State().mode, output);
                    return;
                case STEP_BUILD_GROUND:
                    CheckGhost(app.State().mode, output);
                    return;
                case STEP_BUILD_CLICK:
                    CheckBuildClick(app.State(), output);
                    return;
                case STEP_SELECT_HQ:
                    if (phase == 0)
                    {
                        phase = 1;
                        return;
                    }
                    CheckHeadquarters(app.State(), output);
                    return;
                case STEP_TRAIN:
                    CheckTrain(app, output);
                    return;
                case STEP_END:
                    CheckCommands(app.Replay(), output);
                    return;
                default:
                    throw new SimException("scripted person: unknown step index " + stepIndex);
            }
        }

        /// Frame 0 and frame 1 stay at tick 0 (the start hold ends in frame 1); ticks run from frame 2 on.
        private void CheckStart(MatchApp app, FrameOutput output)
        {
            if (phase == 0)
            {
                if (output.tick != 0)
                {
                    Fail("tick 0 after frame 0", "tick " + output.tick);
                    return;
                }
                baseCentre = InputRulesModule.FirstStructureCentre(app.view.latest, MatchConfig.HUMAN_PLAYER, app.unitTypes);
                if (baseCentre == null)
                {
                    Fail("a structure of player " + MatchConfig.HUMAN_PLAYER + " at tick 0", "none");
                    return;
                }
                phase = 1;
                return;
            }
            if (phase == 1)
            {
                bool paused = app.State().paused;
                if (output.tick != 0 || paused)
                {
                    Fail("tick 0 and no pause after frame 1", "tick " + output.tick + ", paused " + paused);
                    return;
                }
                phase = 2;
                return;
            }
            if (output.tick <= 0)
            {
                Fail("ticks after the start hold ended in frame 1", "tick " + output.tick + " after frame " + output.frame);
                return;
            }
            Pass(output);
        }

        private void CheckBox(MatchState state, FrameOutput output)
        {
            if (state.selectionKind == "units" && SameUnits(state.selection, harvesters))
            {
                Pass(output);
                return;
            }
            Fail("selection units " + RefsText(harvesters), "selection " + state.selectionKind + " " + SelectionText(state.selection));
        }

        private void CheckMove(MatchApp app, FrameOutput output)
        {
            if (phase == 0)
            {
                phase = 1;
                return;
            }
            if (phase == 1)
            {
                int sent = app.State().intentsSent;
                if (sent != INTENTS_AFTER_MOVE)
                {
                    Fail(INTENTS_AFTER_MOVE + " intent sent", sent + " intents sent");
                    return;
                }
                phase = 2;
                waited = 0;
                return;
            }
            double distance = MeanDistance(app);
            if (failure != null) return;
            if (distance < moveDistance)
            {
                Pass(output);
                return;
            }
            waited++;
            if (waited >= MOVE_WAIT_FRAMES)
            {
                Fail("mean distance to (" + MOVE_X + ", " + MOVE_Z + ") below " + moveDistance + " within " + MOVE_WAIT_FRAMES + " frames",
                    "distance " + distance);
            }
        }

        /// Phase 0 of a HUD click: Next pressed once the region was there; else wait for the HUD to show it.
        private void WaitForRegion(MatchApp app, string key)
        {
            if (acted)
            {
                phase = 1;
                waited = 0;
                return;
            }
            waited++;
            if (waited >= HUD_WAIT_FRAMES)
            {
                Fail("an enabled HUD region " + key + " within " + HUD_WAIT_FRAMES + " frames", RegionText(app.hud.FindRegion(key)));
            }
        }

        private void CheckPlacing(Mode mode, FrameOutput output)
        {
            if (mode != null && mode.kind == "place" && mode.typeIndex == barracksType)
            {
                Pass(output);
                return;
            }
            Fail("mode place of type " + barracksType, ModeText(mode));
        }

        private void CheckGhost(Mode mode, FrameOutput output)
        {
            phase = 1;
            bool ready = mode != null && mode.kind == "place" && mode.tile != null && mode.tile.x == BUILD_TILE_X
                && mode.tile.y == BUILD_TILE_Y && mode.refusal == null;
            if (ready)
            {
                Pass(output);
                return;
            }
            waited++;
            if (waited >= GROUND_WAIT_FRAMES)
            {
                Fail("mode place at tile (" + BUILD_TILE_X + ", " + BUILD_TILE_Y + ") with no refusal within " + GROUND_WAIT_FRAMES + " frames",
                    ModeText(mode));
            }
        }

        private void CheckBuildClick(MatchState state, FrameOutput output)
        {
            if (phase == 0)
            {
                phase = 1;
                return;
            }
            if (phase == 1)
            {
                if (state.intentsSent != INTENTS_AFTER_BUILD || state.mode == null || state.mode.kind != "idle")
                {
                    Fail(INTENTS_AFTER_BUILD + " intents sent and mode idle", state.intentsSent + " intents sent, " + ModeText(state.mode));
                    return;
                }
                phase = 2;
                waited = 0;
                return;
            }
            int structures = state.players[MatchConfig.HUMAN_PLAYER].structures;
            if (structures == STRUCTURES_AFTER_BUILD)
            {
                Pass(output);
                return;
            }
            waited++;
            if (waited >= STRUCTURE_WAIT_FRAMES)
            {
                Fail(STRUCTURES_AFTER_BUILD + " structures within " + STRUCTURE_WAIT_FRAMES + " frames", structures + " structures");
            }
        }

        private void CheckHeadquarters(MatchState state, FrameOutput output)
        {
            if (state.selectionKind == "structure" && state.selection.Length == 1 && state.selection[0].type == HEADQUARTERS)
            {
                Pass(output);
                return;
            }
            Fail("selection structure " + HEADQUARTERS, "selection " + state.selectionKind + " " + SelectionText(state.selection));
        }

        private void CheckTrain(MatchApp app, FrameOutput output)
        {
            if (phase == 0)
            {
                WaitForRegion(app, TRAIN_KEY);
                return;
            }
            MatchState state = app.State();
            if (phase == 1)
            {
                if (state.intentsSent != INTENTS_AFTER_TRAIN)
                {
                    Fail(INTENTS_AFTER_TRAIN + " intents sent", state.intentsSent + " intents sent");
                    return;
                }
                trainTick = output.tick;
                phase = 2;
                return;
            }
            int units = state.players[MatchConfig.HUMAN_PLAYER].units;
            if (units == harvesterCount + 1)
            {
                Pass(output);
                return;
            }
            if (output.tick - trainTick >= TRAIN_WAIT_TICKS)
            {
                Fail((harvesterCount + 1) + " units within " + TRAIN_WAIT_TICKS + " ticks of tick " + trainTick, units + " units at tick " + output.tick);
            }
        }

        private void CheckCommands(ReplayFile replay, FrameOutput output)
        {
            bool same = replay.commands.Length == COMMAND_TYPES.Length;
            for (int i = 0; same && i < COMMAND_TYPES.Length; i++) same = replay.commands[i].type == COMMAND_TYPES[i];
            if (same)
            {
                Pass(output);
                return;
            }
            List<string> seen = new List<string>();
            for (int i = 0; i < replay.commands.Length; i++) seen.Add(replay.commands[i].type);
            Fail("replay commands " + string.Join(",", COMMAND_TYPES), "replay commands " + ListText(seen));
        }

        // ---- helpers

        private void Pass(FrameOutput output)
        {
            log.Add(STEPS[stepIndex] + " frame " + output.frame + " tick " + output.tick);
            if (stepIndex == STEP_END)
            {
                done = true;
                return;
            }
            stepIndex++;
            phase = 0;
            waited = 0;
        }

        private void Fail(string expected, string seen)
        {
            failure = STEPS[stepIndex] + ": " + expected + " / " + seen;
        }

        /// The player's harvesters in the snapshot, in row order.
        private EntityRef[] OwnHarvesters(Snapshot snapshot)
        {
            List<EntityRef> found = new List<EntityRef>();
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] == MatchConfig.HUMAN_PLAYER && snapshot.typeIndex[row] == harvesterType)
                {
                    found.Add(new EntityRef { id = snapshot.id[row], serial = snapshot.serial[row] });
                }
            }
            return found.ToArray();
        }

        /// The mean distance of the harvesters to the move point, world units, from the latest snapshot.
        /// Records a failure and returns NaN when a harvester is gone.
        private double MeanDistance(MatchApp app)
        {
            Snapshot latest = app.view.latest;
            double sum = 0;
            for (int i = 0; i < harvesters.Length; i++)
            {
                int row = app.view.RowOf(harvesters[i]);
                if (row < 0)
                {
                    Fail("harvester " + RefText(harvesters[i]) + " alive", "gone");
                    return double.NaN;
                }
                sum += Hypot(ConvertModule.ToWorld(latest.x[row]) - MOVE_X, ConvertModule.ToWorld(latest.y[row]) - MOVE_Z);
            }
            return sum / harvesters.Length;
        }

        /// The selection holds exactly these units.
        private static bool SameUnits(SelectedEntity[] selection, EntityRef[] units)
        {
            if (selection.Length != units.Length) return false;
            for (int i = 0; i < units.Length; i++)
            {
                bool found = false;
                for (int k = 0; k < selection.Length; k++)
                {
                    if (selection[k].id == units[i].id && selection[k].serial == units[i].serial) found = true;
                }
                if (!found) return false;
            }
            return true;
        }

        private static string RefText(EntityRef unit)
        {
            return unit.id + ":" + unit.serial;
        }

        private static string RefsText(EntityRef[] units)
        {
            List<string> texts = new List<string>();
            for (int i = 0; i < units.Length; i++) texts.Add(RefText(units[i]));
            return ListText(texts);
        }

        private static string SelectionText(SelectedEntity[] selection)
        {
            List<string> texts = new List<string>();
            for (int i = 0; i < selection.Length; i++) texts.Add(selection[i].id + ":" + selection[i].serial + ":" + selection[i].type);
            return ListText(texts);
        }

        private static string ModeText(Mode mode)
        {
            if (mode == null) return "mode null";
            string tile = mode.tile == null ? "null" : mode.tile.x + "," + mode.tile.y;
            return "mode " + mode.kind + " type " + mode.typeIndex + " tile " + tile + " refusal " + (mode.refusal ?? "null");
        }

        private static string RegionText(HudRegion region)
        {
            if (region == null) return "no region";
            return "region " + region.key + (region.enabled ? " enabled" : " disabled");
        }

        private static string PointText(double x, double y)
        {
            return "(" + x + ", " + y + ")";
        }

        /// Comma-separated, "-" when empty.
        private static string ListText(List<string> texts)
        {
            return texts.Count == 0 ? "-" : string.Join(",", texts);
        }
    }
}
