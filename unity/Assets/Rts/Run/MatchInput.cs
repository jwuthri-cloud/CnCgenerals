// The mouse and keys of the match for a polled frame: the rules of src/web/play/input.ts, written by hand because
// input.ts is event-driven (docs/unity/unity-layer.md, 7.3 step 3). Each rule names its line of input.ts.
// The pure rules are ported in InputRulesModule (src/web/play/input-rules.ts).
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using static Rts.Run.InputRulesModule;

namespace Rts.Run
{
    /// What MatchInput needs of the heads-up display; Hud implements it. Pixels are client units.
    /// `button` is the browser's PointerEvent.button: 0 left, 1 middle, 2 right (MatchInput.LEFT_BUTTON ...).
    public interface HudInput
    {
        /// True when a HUD panel takes the pointer at this point (the browser: the event target is a panel,
        /// not the overlay). False before the HUD has a layout.
        bool TakesPointer(double clientX, double clientY);
        /// A press that landed on a panel (TakesPointer was true). The HUD owns the gesture until PointerUp or PointerCancel.
        void PointerDown(int button, double clientX, double clientY);
        /// The pointer moved while the HUD owns a gesture. Sent only when the position changed since the last call.
        void PointerMove(double clientX, double clientY);
        /// The end of a gesture that the HUD owns. A click of a HUD button is a PointerDown and a PointerUp on the same button.
        void PointerUp(int button, double clientX, double clientY);
        /// The gesture that the HUD owns ends with no action (focus lost, input switched off).
        void PointerCancel();
        /// Brings the command grid up to date, then presses the button that shows this letter, as a click does
        /// (input.ts:182-187: nothing when the grid is behind the controller's revision). True when a button was pressed.
        bool PressHotkey(string letter);
        /// Selects army `group` (1 to 9); the same army twice in quick succession also centres the camera on it.
        void RecallArmy(int group);
        /// The selection box of a drag on the world, once per MatchInput.Update. Client units,
        /// left <= right, top <= bottom; all 0 when hidden.
        void ShowDragBox(bool shown, double left, double top, double right, double bottom);
        /// new: Shift is held this frame (a Shift-click on a cell of the selection grid removes that unit).
        void SetModifiers(bool shift);
        /// new: selects every own fighting unit.
        void SelectArmy();
        /// new: moves the camera to the middle of the selection.
        void CentreOnSelection();
        /// new: moves the camera to the last alert with a place; false when there is none.
        bool JumpToLastAlert();
    }

    /// TS InputDeps: fields and delegate fields with the TS names where they exist.
    /// TS deps.refreshCommands is inside HudInput.PressHotkey; TS deps.overlay has no twin.
    public sealed class MatchInputDeps
    {
        public Controller controller;    // null in watch mode
        public HitTester hitTester;
        /// new: the Unity build's forgiving picker; when set it picks instead of hitTester (clicks and drag boxes).
        public Picker picker;
        public CameraControl camera;     // the MatchCamera
        /// new: the same MatchCamera, for the turn of the view (middle drag, turn keys, Home); null = no turning.
        public MatchCamera turner;
        /// TS deps.groundAt: the placement ghost follows the ground, not the units on it. The MatchCamera.
        public ScreenMapper mapper;
        public MatchView view;
        public UnitTypeDef[] unitTypes;  // MATCH_UNIT_TYPES (input.ts imports it; a dep here for tests)
        public HudInput hud;             // the Hud
        public Action togglePause;       // TS deps.togglePause
        /// TS toggleFullScreen (a document call in input.ts); MatchApp turns it into FrameOutput.toggleFullScreen.
        public Action toggleFullScreen;
    }

    public sealed class MatchInput
    {
        public const int LEFT_BUTTON = 0;   // input.ts:36
        public const int MIDDLE_BUTTON = 1; // the browser's PointerEvent.button of the middle button
        public const int RIGHT_BUTTON = 2;  // input.ts:37

        /// No button owns the pointer.
        private const int NO_BUTTON = -1;
        /// The pan directions and their arrow codes, in a fixed order for the key releases.
        private static readonly string[] PAN_DIRECTIONS = { "left", "right", "up", "down" };
        private static readonly string[] PAN_CODES = { "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown" };

        private readonly Controller controller;
        private readonly HitTester hitTester;
        private readonly Picker picker;
        private readonly CameraControl camera;
        private readonly MatchCamera turner;
        private double turnX;                                   // the pointer x of the last middle-drag frame
        private double lastMiddlePressMs = double.NegativeInfinity;
        private const double DOUBLE_MIDDLE_MS = 350;
        private static readonly string[] TURN_LEFT_CODES = { "Comma", "PageDown" }, TURN_RIGHT_CODES = { "Period", "PageUp" };
        private readonly ScreenMapper mapper;
        private readonly MatchView view;
        private readonly UnitTypeDef[] unitTypes;
        private readonly HudInput hud;
        private readonly Action togglePause;
        private readonly Action toggleFullScreen;

        /// Per button (index = the button number): the button was down after the last frame.
        private readonly bool[] down = new bool[3];
        /// The button whose press owns the pointer until its own release, or NO_BUTTON.
        private int owner = NO_BUTTON;
        /// The owner's press landed on a HUD panel: the whole gesture goes to the HUD.
        private bool ownerOnHud;
        /// The last position sent to the HUD in the gesture it owns.
        private double hudX;
        private double hudY;
        private bool isDragging;
        private double dragStartX;
        private double dragStartY;
        private PointerSample lastClick;
        /// PanDirection texts of the arrow keys held; lookups only (conventions 5: never iterated).
        private readonly HashSet<string> heldPan = new HashSet<string>();
        /// TS { across: 0, ahead: 0 }: the edge pan when there is none. CombinePan only reads it.

        /// Every dep but `controller` must be non-null. Throws SimException naming the missing dep.
        public MatchInput(MatchInputDeps deps)
        {
            if (deps == null) throw new SimException("input: the deps are null");
            controller = deps.controller;
            hitTester = Required(deps.hitTester, "hitTester");
            picker = deps.picker;
            camera = Required(deps.camera, "camera");
            turner = deps.turner;
            mapper = Required(deps.mapper, "mapper");
            view = Required(deps.view, "view");
            unitTypes = Required(deps.unitTypes, "unitTypes");
            hud = Required(deps.hud, "hud");
            togglePause = Required(deps.togglePause, "togglePause");
            toggleFullScreen = Required(deps.toggleFullScreen, "toggleFullScreen");
        }

        private static T Required<T>(T dep, string name) where T : class
        {
            if (dep == null) throw new SimException("input: the dep " + name + " is null");
            return dep;
        }

        /// True while a left drag on the world is under way.
        public bool dragging
        {
            get { return isDragging; }
        }

        /// One frame. `nowMs`: the clock of MatchApp.Frame (used for the double click). Every press and release of
        /// the frame happens at the frame's one pointer position and at nowMs.
        /// Order: focus, HUD move, buttons (left, right, middle), wheel, key presses, key releases, drag box, pan, placement.
        public void Update(InputFrame frame, double nowMs)
        {
            if (frame == null) throw new SimException("input: the frame is null");
            // Focus. The browser clears the held arrows on blur (input.ts:153-156). Unity resets the devices on focus
            // loss, and its pages do not say whether that reports a release, so everything under way ends.
            if (!frame.focused)
            {
                Stop();
                return;
            }
            double x = frame.pointerX;
            double y = frame.pointerY;

            // HUD move: before the button events, as a browser pointermove comes before its pointerup.
            if (ownerOnHud && (x != hudX || y != hudY))
            {
                hud.PointerMove(x, y);
                hudX = x;
                hudY = y;
            }

            hud.SetModifiers(frame.shift);
            Buttons(LEFT_BUTTON, frame.left, frame, nowMs);
            Buttons(RIGHT_BUTTON, frame.right, frame, nowMs);
            Buttons(MIDDLE_BUTTON, frame.middle, frame, nowMs);

            // The wheel zooms anywhere over the overlay, HUD panels included, also in watch mode (input.ts:128-131).
            // One call per frame: the camera clamps one call to one notch. new: with the match camera, the zoom is
            // smooth, takes a trackpad's fractions in proportion, and goes towards the pointer (over a HUD panel:
            // about the middle of the view).
            if (frame.pointerInside && frame.wheelPixels != 0)
            {
                if (turner != null) turner.ZoomSmooth(frame.wheelPixels, !hud.TakesPointer(x, y), x, y);
                else camera.Zoom(frame.wheelPixels);
            }

            for (int i = 0; i < frame.keysPressedCount; i++) KeyDown(frame.keysPressed[i], frame);

            // Key releases (input.ts:148-151). A press and a release in one frame so give no pan, as in the browser.
            for (int i = 0; i < PAN_DIRECTIONS.Length; i++)
            {
                if (heldPan.Contains(PAN_DIRECTIONS[i]) && !frame.IsHeld(PAN_CODES[i])) heldPan.Remove(PAN_DIRECTIONS[i]);
            }

            // The drag box shows only while the pointer is beyond the click slop (input.ts:106-117).
            if (isDragging && !IsClick(dragStartX, dragStartY, x, y))
            {
                Box area = BoxBetween(dragStartX, dragStartY, x, y);
                hud.ShowDragBox(true, area.left, area.top, area.right, area.bottom);
            }
            else
            {
                hud.ShowDragBox(false, 0, 0, 0, 0);
            }

            if (turner != null) Turn(frame, nowMs);

            // Pan (input.ts:196-203). new: the edge pans in a window too, when the setting is on (InputFrame.edgeScroll),
            // the pointer is in the view and no HUD panel is under it (the panels float clear of the edge band).
            bool known = frame.pointerInside;
            PanInput edge = PlayFeel.EdgePan(frame.edgeScroll, known, known && hud.TakesPointer(x, y), x, y, frame.clientWidth, frame.clientHeight);
            PanInput pan = CombinePan(heldPan, edge);
            camera.SetPan(pan.across, pan.ahead);

            UpdatePlacement(known, x, y);
        }

        /// new: the turn of the view. A middle drag turns with the pointer; a double middle click or Home resets it.
        /// Comma and PageDown turn left, Period and PageUp right, as do Alt+Left and Alt+Right (by key position, so
        /// AZERTY works the same).
        private void Turn(InputFrame frame, double nowMs)
        {
            if (frame.middle.pressed)
            {
                if (nowMs - lastMiddlePressMs <= DOUBLE_MIDDLE_MS) { turner.ResetHeading(); lastMiddlePressMs = double.NegativeInfinity; }
                else lastMiddlePressMs = nowMs;
                turnX = frame.pointerX;
            }
            else if (frame.middle.held)
            {
                if (frame.pointerX != turnX) turner.Rotate((frame.pointerX - turnX) * MatchCamera.TURN_PER_CLIENT_UNIT);
                turnX = frame.pointerX;
            }
            for (int i = 0; i < frame.keysPressedCount; i++)
            {
                if (frame.keysPressed[i] == "Home") turner.ResetHeading();
            }
            double spin = 0;
            if (frame.IsHeld(TURN_RIGHT_CODES[0]) || frame.IsHeld(TURN_RIGHT_CODES[1]) || (frame.alt && frame.IsHeld("ArrowRight"))) spin += 1;
            if (frame.IsHeld(TURN_LEFT_CODES[0]) || frame.IsHeld(TURN_LEFT_CODES[1]) || (frame.alt && frame.IsHeld("ArrowLeft"))) spin -= 1;
            turner.SetSpin(spin);
            turner.SetZoomHold(PlayFeel.ZoomKeys(frame));
        }

        /// Ends everything that is under way, with no action: the drag (no selection), the HUD gesture
        /// (PointerCancel) and the held arrow keys; then hides the drag box and stops the pan (TS dispose).
        /// A button still held afterwards is ignored until it is released. It can be called more than once.
        public void Stop()
        {
            isDragging = false;
            for (int b = 0; b < down.Length; b++) down[b] = false;
            owner = NO_BUTTON;
            heldPan.Clear();
            if (ownerOnHud)
            {
                ownerOnHud = false;
                hud.PointerCancel();
            }
            hud.ShowDragBox(false, 0, 0, 0, 0);
            camera.SetPan(0, 0);
            if (turner != null) { turner.SetSpin(0); turner.SetZoomHold(0); }
        }

        /// The pointer events of one button in one frame, in time order, from the state `down` (the button was down
        /// after the last frame) and the frame's flags. One of "", "D", "U", "DU", "UD", "UDU" (D = press, U = release).
        public static string EdgeSequence(bool down, InputButton button)
        {
            if (button == null) throw new SimException("input: the button is null");
            // 1. Down, and released or no longer held: a release first.
            bool firstUp = down && (button.released || !button.held);
            bool isDown = down && !firstUp;
            // 2. Up and pressed: a press.
            bool press = !isDown && button.pressed;
            if (press) isDown = true;
            // 3. Down and not held: a release last.
            bool lastUp = isDown && !button.held;
            if (firstUp) return press ? (lastUp ? "UDU" : "UD") : "U";
            if (press) return lastUp ? "DU" : "D";
            return lastUp ? "U" : "";
        }

        /// KeyboardEvent.key on a US layout, from the code: "KeyA".."KeyZ" give "a".."z", "Digit0".."Digit9" give
        /// "0".."9", "Space" gives " ", every other code gives the code itself (for example "Escape", "ArrowUp").
        public static string KeyOfCode(string code)
        {
            if (code == null) throw new SimException("input: a key code is null");
            if (code.Length == 4 && code.StartsWith("Key", StringComparison.Ordinal) && code[3] >= 'A' && code[3] <= 'Z')
            {
                return code.Substring(3).ToLowerInvariant();
            }
            if (code.Length == 6 && code.StartsWith("Digit", StringComparison.Ordinal) && code[5] >= '0' && code[5] <= '9')
            {
                return code.Substring(5);
            }
            if (code == "Space") return " ";
            return code;
        }

        private void Buttons(int button, InputButton state, InputFrame frame, double nowMs)
        {
            string sequence = EdgeSequence(down[button], state);
            for (int i = 0; i < sequence.Length; i++)
            {
                if (sequence[i] == 'D')
                {
                    down[button] = true;
                    Press(button, frame);
                }
                else
                {
                    down[button] = false;
                    Release(button, frame, nowMs);
                }
            }
        }

        /// A press (input.ts:53-69). The browser sends no pointerdown for a second button while one is held.
        private void Press(int button, InputFrame frame)
        {
            if (owner != NO_BUTTON) return;
            owner = button;
            double x = frame.pointerX;
            double y = frame.pointerY;
            // The press acts on the world only when it lands on the overlay, not on a HUD panel (input.ts:54).
            if (hud.TakesPointer(x, y))
            {
                ownerOnHud = true;
                hudX = x;
                hudY = y;
                hud.PointerDown(button, x, y);
                return;
            }
            if (controller == null) return;
            if (button == RIGHT_BUTTON)
            {
                lastClick = null;
                // Shift queues the order; Ctrl (Cmd on a Mac) force-fires (input.ts onPointerDown).
                controller.RightClick(HitAt(x, y), frame.shift, frame.ctrl || frame.meta);
                return;
            }
            if (button != LEFT_BUTTON) return;
            string modeKind = controller.mode.kind;
            if (modeKind == "place" || ControllerModule.IsUnitMode(controller.mode))
            {
                lastClick = null;
                controller.LeftClick(HitAt(x, y), frame.shift);
                return;
            }
            // A drag starts; the browser captures the pointer on the overlay, so it stays a world drag (input.ts:67-68).
            isDragging = true;
            dragStartX = x;
            dragStartY = y;
        }

        private Hit HitAt(double x, double y)
        {
            return picker != null ? picker.HitAt(x, y) : hitTester.HitAt(x, y);
        }

        private int[] UnitsInBox(double left, double top, double right, double bottom)
        {
            return picker != null ? picker.UnitsInBox(left, top, right, bottom) : hitTester.UnitsInBox(left, top, right, bottom);
        }

        /// A release (input.ts:79-100). Only the owner's release ends the gesture.
        private void Release(int button, InputFrame frame, double nowMs)
        {
            if (button != owner) return;
            owner = NO_BUTTON;
            double x = frame.pointerX;
            double y = frame.pointerY;
            if (ownerOnHud)
            {
                ownerOnHud = false;
                hud.PointerUp(button, x, y);
                return;
            }
            if (controller == null || !isDragging) return;
            isDragging = false;
            if (!IsClick(dragStartX, dragStartY, x, y))
            {
                lastClick = null;
                Box area = BoxBetween(dragStartX, dragStartY, x, y);
                controller.BoxSelect(UnitsInBox(area.left, area.top, area.right, area.bottom), frame.shift);
                return;
            }
            PointerSample click = new PointerSample { timeMs = nowMs, x = x, y = y };
            Hit hit = HitAt(x, y);
            // new: Ctrl or Cmd with a click selects all of that type on screen, as a double click does.
            if (IsDoubleClick(lastClick, click) || frame.ctrl || frame.meta)
            {
                lastClick = null;
                controller.DoubleClick(hit, UnitsInBox(0, 0, frame.clientWidth, frame.clientHeight));
            }
            else
            {
                lastClick = click;
                controller.LeftClick(hit, frame.shift);
            }
        }

        /// A key press (input.ts:133-146). An arrow pressed with Ctrl, Cmd or Alt does not pan.
        private void KeyDown(string code, InputFrame frame)
        {
            string direction = PanDirection(code);
            if (direction != null)
            {
                if (!(frame.ctrl || frame.meta || frame.alt)) heldPan.Add(direction);
                return;
            }
            if (controller != null && UnityKey(code, frame)) return;
            // A polled press never repeats.
            KeyInput input = new KeyInput { key = KeyOfCode(code), code = code, ctrlKey = frame.ctrl, metaKey = frame.meta, altKey = frame.alt, repeat = false };
            KeyCommand command = KeyCommand_(input, controller != null);
            if (command == null) return;
            Run(command);
        }

        /// new, the Unity build's own keys: F2 or Ctrl/Cmd+A select the army, F3 centres on the selection, F5 to F8 buy or use the rank powers, Backspace
        /// jumps to the last alert. None of them is a command-bar letter. True when the key was one of them.
        private bool UnityKey(string code, InputFrame frame)
        {
            bool modifier = frame.ctrl || frame.meta;
            if (code == "F2" || (modifier && !frame.alt && code == "KeyA")) hud.SelectArmy();
            else if (code == "F3" && !modifier) hud.CentreOnSelection();
            else if (code == "Backspace" && !modifier) hud.JumpToLastAlert();
            else if ((code == "F5" || code == "F6" || code == "F7" || code == "F8") && !modifier && !frame.alt) hud.PressHotkey(code); // the rank powers
            else return false;
            return true;
        }

        /// input.ts:162-175.
        private void Run(KeyCommand command)
        {
            switch (command.kind)
            {
                case "pause": togglePause(); return;
                case "full-screen": toggleFullScreen(); return;
            }
            if (controller == null) throw new SimException("input: key command " + command.kind + " needs a controller");
            switch (command.kind)
            {
                case "hotkey": hud.PressHotkey(command.letter); return;
                case "cancel": controller.Cancel(); return;
                case "recall-group": hud.RecallArmy(command.group); return;
                case "assign-group": controller.AssignGroup(command.group); return;
                case "centre-base": CentreOnBase(); return;
            }
            throw new SimException("input: unknown key command " + command.kind);
        }

        /// input.ts:189-194: nothing when there is no snapshot or no structure.
        private void CentreOnBase()
        {
            Snapshot snapshot = view.latest;
            if (snapshot == null) return;
            GroundPoint centre = FirstStructureCentre(snapshot, MatchConfig.HUMAN_PLAYER, unitTypes);
            if (centre != null) camera.LookAt(centre.x, centre.z);
            if (turner != null) turner.ZoomHome(); // new: H and Space also bring back the start zoom
            SelectHeadquarters(snapshot);
        }

        /// input.ts selectHeadquarters: H also selects the headquarters, so its structure buttons are one key away.
        private void SelectHeadquarters(Snapshot snapshot)
        {
            if (controller == null || controller.mode.kind != "idle") return;
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] == MatchConfig.HUMAN_PLAYER && HudModelModule.IsHeadquarters(unitTypes[snapshot.typeIndex[row]], unitTypes))
                {
                    controller.LeftClick(new Hit { kind = "entity", row = row }, false);
                    return;
                }
            }
        }

        /// The placement ghost follows the ground under the pointer every frame: the camera can move the ground
        /// under a still pointer (input.ts:205-214). Only over the overlay: a world drag has the pointer captured on
        /// the overlay; a HUD gesture is on a panel; else the HUD's hit test decides.
        private void UpdatePlacement(bool known, double x, double y)
        {
            if (controller == null || controller.mode.kind != "place") return;
            if (!known) return;
            bool onOverlay = isDragging || (!ownerOnHud && !hud.TakesPointer(x, y));
            if (!onOverlay) return;
            GroundPoint ground = mapper.GroundAt(x, y);
            // input.ts:247-249 groundHit.
            controller.PointerMove(ground == null ? new Hit { kind = "none" } : new Hit { kind = "ground", x = ground.x, z = ground.z });
        }
    }
}
