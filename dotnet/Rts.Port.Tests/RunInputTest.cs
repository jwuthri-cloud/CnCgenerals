// The test of the part "input" (docs/unity/unity-layer.md, section 7.7).
// 1. The cases of dotnet/oracle/run/input.txt, written by tools/port/run-oracles/input.mjs from
//    src/web/play/input-rules.ts, against InputRulesModule and MatchInput.KeyOfCode. The line formats are listed at
//    the top of input.mjs; this file reads and writes the same formats.
// 2. Hand checks of InputFrame, MatchInput.EdgeSequence, MatchInput.KeyOfCode and MatchInput. MatchInput runs with a
//    real controller, view, sight and hit tester, and with fakes of the camera, the screen mapper and the heads-up
//    display. The expected values are worked out in the comments, not copied from a run.
using System;
using System.Collections.Generic;
using System.Globalization;
using Rts.Sim;
using Rts.Play;
using Rts.Data;
using Rts.Run;

namespace Rts.Port.Tests
{
    public static class RunInputTest
    {
        public static void Run(string root, Report report)
        {
            RunTestTools.CheckSections(root, "input", report, Produce);
            Guard(report, "input frame", () => FrameChecks(report));
            Guard(report, "edge sequence", () => EdgeSequenceChecks(report));
            Guard(report, "key of code", () => KeyOfCodeChecks(report));
            Guard(report, "match input: clicks", () => ClickChecks(report));
            Guard(report, "match input: drags", () => DragChecks(report));
            Guard(report, "match input: right button and chord", () => RightButtonChecks(report));
            Guard(report, "match input: hud gesture", () => HudGestureChecks(report));
            Guard(report, "match input: keys", () => KeyChecks(report));
            Guard(report, "match input: pan", () => PanChecks(report));
            Guard(report, "match input: wheel", () => WheelChecks(report));
            Guard(report, "match input: focus", () => FocusChecks(report));
            Guard(report, "match input: placement", () => PlacementChecks(report));
            Guard(report, "match input: watch mode", () => WatchChecks(report));
            Guard(report, "match input: deps and stop", () => DepsAndStopChecks(report));
        }

        /// One group of hand checks: an exception is one failed check, and the next group still runs.
        private static void Guard(Report report, string name, Action body)
        {
            try
            {
                body();
            }
            catch (Exception error)
            {
                report.Fail("input: " + name, "the checks threw: " + error);
            }
        }

        private static void Expect(Report report, string name, string got, string expected)
        {
            report.Check(got == expected, "input: " + name, "got \"" + got + "\", expected \"" + expected + "\"");
        }

        private static void ExpectThrows(Report report, string name, Action action)
        {
            string got;
            try
            {
                action();
                got = "no exception";
            }
            catch (SimException)
            {
                got = "SimException";
            }
            catch (Exception error)
            {
                got = error.GetType().Name;
            }
            Expect(report, name, got, "SimException");
        }

        /// A number for the hand checks: the shortest round-trip text; 0 and -0 both give "0".
        private static string Num(double value)
        {
            if (value == 0) return "0";
            return value.ToString("R", CultureInfo.InvariantCulture);
        }

        // ---------------------------------------------------------------- 1. oracle cases

        private static void Produce(OracleSection section, SectionOut t)
        {
            Dictionary<string, Snapshot> snapshots = new Dictionary<string, Snapshot>();
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line))
                {
                    if (section.header != "firstStructureCentre") throw new FormatException("input: a line that is no case in section " + section.header + ": " + line);
                    string snapshotName;
                    Snapshot snapshot = Lines.ParseSnapshot(line, out snapshotName);
                    snapshots[snapshotName] = snapshot;
                    t.Line(line);
                    continue;
                }
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "isClick": IsClickCase(t, input, w); break;
                    case "isDoubleClick": IsDoubleClickCase(t, input, w); break;
                    case "boxBetween": BoxCase(t, input, w); break;
                    case "keyOfCode": KeyOfCodeCase(t, input, w); break;
                    case "keyCommand": KeyCommandCase(t, input); break;
                    case "panDirection": PanDirectionCase(t, input, w); break;
                    case "edgePan": EdgePanCase(t, input, w); break;
                    case "combinePan": CombinePanCase(t, input, w); break;
                    case "wheelPixels": WheelCase(t, input, w); break;
                    case "firstStructureCentre": CentreCase(t, input, w, snapshots); break;
                    default: throw new FormatException("unknown input case: " + input);
                }
            }
        }

        private static void IsClickCase(SectionOut t, string input, string[] w)
        {
            double startX = Lines.Real(w[1]);
            double startY = Lines.Real(w[2]);
            double endX = Lines.Real(w[3]);
            double endY = Lines.Real(w[4]);
            t.Case(input, () => Lines.B(InputRulesModule.IsClick(startX, startY, endX, endY)));
        }

        private static void IsDoubleClickCase(SectionOut t, string input, string[] w)
        {
            PointerSample previous = Sample(w[1]);
            PointerSample current = Sample(w[2]);
            t.Case(input, () => Lines.B(InputRulesModule.IsDoubleClick(previous, current)));
        }

        /// "<timeMs>,<x>,<y>", or "~" for none.
        private static PointerSample Sample(string text)
        {
            if (text == "~") return null;
            string[] parts = text.Split(',');
            if (parts.Length != 3) throw new FormatException("not a pointer sample: " + text);
            return new PointerSample { timeMs = Lines.Real(parts[0]), x = Lines.Real(parts[1]), y = Lines.Real(parts[2]) };
        }

        private static void BoxCase(SectionOut t, string input, string[] w)
        {
            double startX = Lines.Real(w[1]);
            double startY = Lines.Real(w[2]);
            double endX = Lines.Real(w[3]);
            double endY = Lines.Real(w[4]);
            t.Case(input, () =>
            {
                Box box = InputRulesModule.BoxBetween(startX, startY, endX, endY);
                return Lines.R(box.left) + "," + Lines.R(box.top) + "," + Lines.R(box.right) + "," + Lines.R(box.bottom);
            });
        }

        private static void KeyOfCodeCase(SectionOut t, string input, string[] w)
        {
            string code = Code(w[1]);
            t.Case(input, () => KeyJson(MatchInput.KeyOfCode(code)));
        }

        /// A code of a case line: "-" is the empty code.
        private static string Code(string text)
        {
            return text == "-" ? "" : text;
        }

        /// JSON.stringify of a key that needs no escape (the part file checks that every key is such a key).
        private static string KeyJson(string key)
        {
            foreach (char c in key)
            {
                if (c == '"' || c == '\\' || c < ' ') throw new InvalidOperationException("the key needs a JSON escape: " + key);
            }
            return "\"" + key + "\"";
        }

        /// keyCommand key=<JSON string> code=<code> ctrl=<b> meta=<b> alt=<b> repeat=<b> commands=<b>
        private static void KeyCommandCase(SectionOut t, string input)
        {
            const string head = "keyCommand key=\"";
            if (!input.StartsWith(head, StringComparison.Ordinal)) throw new FormatException("not a keyCommand case: " + input);
            int close = input.IndexOf('"', head.Length);
            if (close < 0 || close + 2 >= input.Length || input[close + 1] != ' ') throw new FormatException("no closed key in: " + input);
            string key = input.Substring(head.Length, close - head.Length);
            if (key.IndexOf('\\') >= 0) throw new FormatException("a key with an escape is not read: " + input);
            Dictionary<string, string> keys = Lines.Keys(input.Substring(close + 2).Split(' '), 0);
            KeyInput keyInput = new KeyInput
            {
                key = key,
                code = Code(keys["code"]),
                ctrlKey = Lines.Bool(keys["ctrl"]),
                metaKey = Lines.Bool(keys["meta"]),
                altKey = Lines.Bool(keys["alt"]),
                repeat = Lines.Bool(keys["repeat"]),
            };
            bool commands = Lines.Bool(keys["commands"]);
            t.Case(input, () => CommandText(InputRulesModule.KeyCommand_(keyInput, commands)));
        }

        private static string CommandText(KeyCommand command)
        {
            if (command == null) return "null";
            if (command.kind == "hotkey") return "hotkey:" + command.letter;
            if (command.kind == "recall-group" || command.kind == "assign-group") return command.kind + ":" + Lines.N(command.group);
            return command.kind;
        }

        private static void PanDirectionCase(SectionOut t, string input, string[] w)
        {
            string code = Code(w[1]);
            t.Case(input, () => InputRulesModule.PanDirection(code) ?? "null");
        }

        private static void EdgePanCase(SectionOut t, string input, string[] w)
        {
            double x = Lines.Real(w[1]);
            double y = Lines.Real(w[2]);
            double width = Lines.Real(w[3]);
            double height = Lines.Real(w[4]);
            t.Case(input, () => PanText(InputRulesModule.EdgePan(x, y, width, height)));
        }

        /// combinePan held=<directions joined by + or -> edge=<across>,<ahead>
        private static void CombinePanCase(SectionOut t, string input, string[] w)
        {
            Dictionary<string, string> keys = Lines.Keys(w, 1);
            HashSet<string> held = new HashSet<string>();
            if (keys["held"] != "-")
            {
                foreach (string direction in keys["held"].Split('+')) held.Add(direction);
            }
            double[] edge = Lines.Reals(keys["edge"]);
            if (edge.Length != 2) throw new FormatException("an edge needs two values: " + input);
            PanInput edgePan = new PanInput { across = edge[0], ahead = edge[1] };
            t.Case(input, () => PanText(InputRulesModule.CombinePan(held, edgePan)));
        }

        private static string PanText(PanInput pan)
        {
            return Lines.R(pan.across) + "," + Lines.R(pan.ahead);
        }

        private static void WheelCase(SectionOut t, string input, string[] w)
        {
            double deltaY = Lines.Real(w[1]);
            int deltaMode = Lines.Int(w[2]);
            t.Case(input, () => Lines.R(InputRulesModule.WheelPixels(deltaY, deltaMode)));
        }

        /// firstStructureCentre <snapshot name> player=<p>, with the match types.
        private static void CentreCase(SectionOut t, string input, string[] w, Dictionary<string, Snapshot> snapshots)
        {
            Snapshot snapshot;
            if (!snapshots.TryGetValue(w[1], out snapshot)) throw new FormatException("no snapshot " + w[1] + " before: " + input);
            int player = Lines.Int(Lines.Keys(w, 2)["player"]);
            t.Case(input, () =>
            {
                GroundPoint centre = InputRulesModule.FirstStructureCentre(snapshot, player, MatchDataModule.MATCH_UNIT_TYPES);
                return centre == null ? "null" : Lines.R(centre.x) + "," + Lines.R(centre.z);
            });
        }

        // ---------------------------------------------------------------- 2. InputFrame

        private static string PointerText(InputFrame f)
        {
            return Num(f.pointerX) + " " + Num(f.pointerY) + " " + Lines.B(f.pointerInside) + " " + Num(f.clientWidth) + " " + Num(f.clientHeight);
        }

        private static void FrameChecks(Report report)
        {
            InputFrame f = new InputFrame();
            // 1920 x 1080: one pixel is one client unit; the bottom-left pixel is client (0, 1080).
            f.SetScreen(1920, 1080);
            f.SetPointerFromScreen(0, 0);
            Expect(report, "frame 1920x1080 at (0, 0)", PointerText(f), "0 1080 true 1920 1080");
            // 2560 x 1440: 1280 * 1080 / 1440 = 960; (1440 - 360) * 1080 / 1440 = 810; width 2560 * 1080 / 1440 = 1920.
            f.SetScreen(2560, 1440);
            f.SetPointerFromScreen(1280, 360);
            Expect(report, "frame 2560x1440 at (1280, 360)", PointerText(f), "960 810 true 1920 1080");
            // 1000 x 800: 500 * 1080 / 800 = 675; (800 - 400) * 1080 / 800 = 540; width 1000 * 1080 / 800 = 1350.
            f.SetScreen(1000, 800);
            f.SetPointerFromScreen(500, 400);
            Expect(report, "frame 1000x800 at (500, 400)", PointerText(f), "675 540 true 1350 1080");
            // Inside means px in [0, 1920] and py in [0, 1080]. Unity puts the top-right corner at (width, height).
            f.SetScreen(1920, 1080);
            f.SetPointerFromScreen(-1, 500);
            Expect(report, "frame pointer px -1 is outside", Lines.B(f.pointerInside), "false");
            f.SetPointerFromScreen(1920, 500);
            Expect(report, "frame pointer px 1920 is inside", PointerText(f), "1920 580 true 1920 1080");
            f.SetPointerFromScreen(500, 1080);
            Expect(report, "frame pointer py 1080 is inside", PointerText(f), "500 0 true 1920 1080");
            f.SetPointerFromScreen(1920.5, 500);
            Expect(report, "frame pointer px 1920.5 is outside", PointerText(f), "1920.5 580 false 1920 1080");
            f.SetPointerFromScreen(500, 1080.5);
            Expect(report, "frame pointer py 1080.5 is outside", PointerText(f), "500 -0.5 false 1920 1080");
            f.SetPointerFromScreen(1919.5, 1079.5);
            Expect(report, "frame pointer (1919.5, 1079.5) is inside", PointerText(f), "1919.5 0.5 true 1920 1080");
            // A minimised window: no size, no pointer.
            f.SetScreen(0, 0);
            f.SetPointerFromScreen(5, 5);
            Expect(report, "frame 0x0", PointerText(f), "0 0 false 0 0");
            f.SetScreen(1920, 0);
            Expect(report, "frame 1920x0 has no width", Num(f.clientWidth) + " " + Num(f.clientHeight), "0 0");
            // A width of 0 with a height above 0 is a minimised window too: no size, no pointer, no throw.
            f.SetScreen(0, 1080);
            f.SetPointerFromScreen(5, 5);
            Expect(report, "frame 0x1080", PointerText(f), "0 0 false 0 0");
            // Below the bottom edge: py -1 gives pointerY (1080 + 1) * 1080 / 1080 = 1081, outside.
            f.SetScreen(1920, 1080);
            f.SetPointerFromScreen(500, -1);
            Expect(report, "frame pointer py -1 is outside", PointerText(f), "500 1081 false 1920 1080");

            ExpectThrows(report, "frame pointer before SetScreen", () => new InputFrame().SetPointerFromScreen(1, 1));
            ExpectThrows(report, "frame SetScreen(NaN, 1)", () => new InputFrame().SetScreen(double.NaN, 1));
            ExpectThrows(report, "frame SetScreen(-1, 1)", () => new InputFrame().SetScreen(-1, 1));
            ExpectThrows(report, "frame SetScreen(1, Infinity)", () => new InputFrame().SetScreen(1, double.PositiveInfinity));
            ExpectThrows(report, "frame SetScreen(1, -1)", () => new InputFrame().SetScreen(1, -1));
            ExpectThrows(report, "frame pointer NaN", () =>
            {
                InputFrame g = new InputFrame();
                g.SetScreen(1920, 1080);
                g.SetPointerFromScreen(double.NaN, 0);
            });
            ExpectThrows(report, "frame pointer y NaN", () =>
            {
                InputFrame g = new InputFrame();
                g.SetScreen(1920, 1080);
                g.SetPointerFromScreen(0, double.NaN);
            });
            ExpectThrows(report, "frame pointer after Clear", () =>
            {
                InputFrame g = new InputFrame();
                g.SetScreen(1920, 1080);
                g.Clear();
                g.SetPointerFromScreen(1, 1);
            });

            // ClientWidthOf: pixelWidth * 1080 / pixelHeight.
            Expect(report, "ClientWidthOf(1920, 1080)", Num(InputFrame.ClientWidthOf(1920, 1080)), "1920");
            Expect(report, "ClientWidthOf(2560, 1440)", Num(InputFrame.ClientWidthOf(2560, 1440)), "1920");
            Expect(report, "ClientWidthOf(1080, 1080)", Num(InputFrame.ClientWidthOf(1080, 1080)), "1080");
            ExpectThrows(report, "ClientWidthOf(0, 1080)", () => InputFrame.ClientWidthOf(0, 1080));
            ExpectThrows(report, "ClientWidthOf(1920, 0)", () => InputFrame.ClientWidthOf(1920, 0));
            ExpectThrows(report, "ClientWidthOf(NaN, 1080)", () => InputFrame.ClientWidthOf(double.NaN, 1080));
            ExpectThrows(report, "ClientWidthOf(Infinity, 1080)", () => InputFrame.ClientWidthOf(double.PositiveInfinity, 1080));
            ExpectThrows(report, "ClientWidthOf(1920, Infinity)", () => InputFrame.ClientWidthOf(1920, double.PositiveInfinity));

            // Wheel: -scrollY * 100; 0 and -0 give +0 (1 / +0 is +Infinity).
            double[] scrolls = { 1, -1, 0.25, 0, -0.0 };
            string[] wheels = { "-100", "100", "-25", "0", "0" };
            for (int i = 0; i < scrolls.Length; i++)
            {
                f.SetWheelFromScroll(scrolls[i]);
                Expect(report, "wheel from scroll " + Num(scrolls[i]), Num(f.wheelPixels), wheels[i]);
            }
            f.SetWheelFromScroll(-0.0);
            Expect(report, "wheel from scroll -0 is +0", Lines.B(double.IsPositiveInfinity(1 / f.wheelPixels)), "true");
            ExpectThrows(report, "wheel from scroll NaN", () => new InputFrame().SetWheelFromScroll(double.NaN));
            ExpectThrows(report, "wheel from scroll Infinity", () => new InputFrame().SetWheelFromScroll(double.PositiveInfinity));

            // Keys: 128 codes fit; the 129th, null and "" throw.
            InputFrame k = new InputFrame();
            for (int i = 0; i < InputFrame.KEY_CAPACITY; i++)
            {
                k.AddKeyHeld("K" + i);
                k.AddKeyPressed("K" + i);
            }
            Expect(report, "frame key counts", k.keysHeldCount + " " + k.keysPressedCount, "128 128");
            ExpectThrows(report, "frame 129th held key", () => k.AddKeyHeld("Extra"));
            ExpectThrows(report, "frame 129th pressed key", () => k.AddKeyPressed("Extra"));
            ExpectThrows(report, "frame held key null", () => new InputFrame().AddKeyHeld(null));
            ExpectThrows(report, "frame held key empty", () => new InputFrame().AddKeyHeld(""));
            ExpectThrows(report, "frame pressed key empty", () => new InputFrame().AddKeyPressed(""));
            Expect(report, "frame IsHeld", Lines.B(k.IsHeld("K5")) + " " + Lines.B(k.IsHeld("k5")) + " " + Lines.B(k.IsHeld("K128")), "true false false");

            // Clear after a full frame: every field back to its default.
            InputFrame c = new InputFrame();
            c.focused = true;
            c.fullScreen = true;
            c.SetScreen(1920, 1080);
            c.SetPointerFromScreen(10, 10);
            c.left.held = true;
            c.left.pressed = true;
            c.right.released = true;
            c.middle.held = true;
            c.SetWheelFromScroll(1);
            c.shift = true;
            c.ctrl = true;
            c.alt = true;
            c.meta = true;
            c.AddKeyHeld("KeyA");
            c.AddKeyPressed("KeyB");
            c.Clear();
            bool cleared = !c.focused && !c.fullScreen && c.clientWidth == 0 && c.clientHeight == 0 && !c.pointerInside
                && c.pointerX == 0 && c.pointerY == 0
                && !c.left.held && !c.left.pressed && !c.left.released
                && !c.right.held && !c.right.pressed && !c.right.released
                && !c.middle.held && !c.middle.pressed && !c.middle.released
                && c.wheelPixels == 0 && !c.shift && !c.ctrl && !c.alt && !c.meta
                && c.keysHeldCount == 0 && c.keysPressedCount == 0 && c.keysHeld[0] == null && c.keysPressed[0] == null
                && !c.IsHeld("KeyA");
            Expect(report, "frame Clear", Lines.B(cleared), "true");
        }

        // ---------------------------------------------------------------- 2. EdgeSequence and KeyOfCode

        private static void EdgeSequenceChecks(Report report)
        {
            // The 16 rows of the table "press and release in one frame": down, pressed, released, held -> events.
            // Rule: (1) down and (released or not held): U; (2) not down and pressed: D; (3) down and not held: U.
            string[][] rows =
            {
                new[] { "FFFF", "" },
                new[] { "FFFT", "" },
                new[] { "FFTF", "" },
                new[] { "FFTT", "" },
                new[] { "FTFF", "DU" },
                new[] { "FTFT", "D" },
                new[] { "FTTF", "DU" },
                new[] { "FTTT", "D" },
                new[] { "TFFF", "U" },
                new[] { "TFFT", "" },
                new[] { "TFTF", "U" },
                new[] { "TFTT", "U" },
                new[] { "TTFF", "UDU" },
                new[] { "TTFT", "" },
                new[] { "TTTF", "UDU" },
                new[] { "TTTT", "UD" },
            };
            foreach (string[] row in rows)
            {
                string flags = row[0];
                InputButton button = new InputButton { pressed = flags[1] == 'T', released = flags[2] == 'T', held = flags[3] == 'T' };
                Expect(report, "EdgeSequence " + flags, MatchInput.EdgeSequence(flags[0] == 'T', button), row[1]);
            }
            ExpectThrows(report, "EdgeSequence null button", () => MatchInput.EdgeSequence(false, null));
        }

        private static void KeyOfCodeChecks(Report report)
        {
            string[][] cases =
            {
                new[] { "KeyA", "a" },
                new[] { "KeyZ", "z" },
                new[] { "Digit0", "0" },
                new[] { "Digit9", "9" },
                new[] { "Space", " " },
                new[] { "Escape", "Escape" },
                new[] { "ArrowUp", "ArrowUp" },
                new[] { "F1", "F1" },
                new[] { "Key", "Key" },
                new[] { "KeyAB", "KeyAB" },
                new[] { "Keya", "Keya" },
                new[] { "Digit", "Digit" },
            };
            foreach (string[] c in cases) Expect(report, "KeyOfCode " + c[0], MatchInput.KeyOfCode(c[0]), c[1]);
            ExpectThrows(report, "KeyOfCode null", () => MatchInput.KeyOfCode(null));
        }

        // ---------------------------------------------------------------- 2. MatchInput
        //
        // The world of every rig: a 200 x 200 map; the fake mapper draws world (x, z) at client (10 x, 10 z) and finds
        // the ground at (clientX / 10, clientY / 10). Player 0 sees the map (viewer 0).
        //   row 0: id 1, headquarters of player 0 at (12, 20): footprint 4, tiles x 10..13, z 18..21
        //   row 1: id 2, rifleman of player 0 at (10, 10): client (100, 100)
        //   row 2: id 3, rifleman of player 0 at (30, 30): client (300, 300)
        //   row 3: id 4, rifleman of player 1 at (50, 50): out of sight, so not drawn
        // The wide world (Rig(person, true)) adds two own riflemen:
        //   row 4: id 5, rifleman of player 0 at (150, 50): client (1500, 500), on the screen
        //   row 5: id 6, rifleman of player 0 at (50, 150): client (500, 1500), below the screen
        // The HUD fake takes the pointer for clientX >= 1800. The screen is 1920 x 1080.

        private static void ClickChecks(Report report)
        {
            // A press and a release in one frame is a click: the rifleman at (100, 100) is selected.
            Rig rig = new Rig(true);
            rig.Click(100, 100, 1000);
            Expect(report, "click selects", rig.Selection(), "2");
            Expect(report, "click: no hud gesture", rig.hud.Calls(), "-");
            Expect(report, "click: box hidden", rig.hud.LastBox(), "hidden");
            // 300 ms later at the same point: a double click selects every own rifleman on screen.
            rig.Click(100, 100, 1300);
            Expect(report, "double click at +300", rig.Selection(), "2,3");
            // A click after a double click is a single click again: the selection is the one rifleman.
            rig.Click(100, 100, 1350);
            Expect(report, "click after a double click", rig.Selection(), "2");

            // 301 ms after a single click: no double click, so the selection stays the one rifleman.
            Rig late = new Rig(true);
            late.Click(100, 100, 1000);
            late.Click(100, 100, 1301);
            Expect(report, "no double click at +301", late.Selection(), "2");

            // A right click between two clicks forgets the first click (input.ts:56): the second click at +200 at
            // the same point is a single click. The right click on the ground (400, 400) orders a move.
            Rig right = new Rig(true);
            right.Click(100, 100, 1000);
            right.At(400, 400);
            right.frame.right.pressed = true;
            right.frame.right.released = true;
            right.Step(1100);
            right.Click(100, 100, 1200);
            Expect(report, "a right click breaks a double click", right.Selection() + " " + right.Intents(), "2 move 40960 40960");

            // Shift adds and removes a unit (controller selectClick): (100, 100) gives 2; shift on (300, 300) adds 3;
            // shift on (300, 300) again removes 3. The clicks are 1000 ms apart, so none is a double click.
            Rig shift = new Rig(true);
            shift.Click(100, 100, 1000);
            shift.ShiftClick(300, 300, 2000);
            Expect(report, "shift click adds", shift.Selection(), "2,3");
            shift.ShiftClick(300, 300, 3000);
            Expect(report, "shift click removes", shift.Selection(), "2");

            // In attack-move mode the press itself orders (input.ts:62-66): world (40, 40) = 40960 fixed point, back
            // to idle, no drag. The release at (600, 600) does nothing. The press also forgets the click at 1000, so
            // the click at 1200 at the same point is a single click.
            Rig attack = new Rig(true);
            attack.Click(100, 100, 1000);
            attack.controller.StartAttackMove();
            attack.At(400, 400);
            attack.frame.left.pressed = true;
            attack.frame.left.held = true;
            attack.Step(1050);
            Expect(report, "attack-move acts on the press", attack.Intents() + " " + attack.controller.mode.kind + " " + Lines.B(attack.input.dragging), "attackMove 40960 40960 idle false");
            attack.At(600, 600);
            attack.frame.left.released = true;
            attack.Step(1100);
            attack.Click(100, 100, 1200);
            Expect(report, "attack-move press breaks a double click", attack.Selection() + " " + attack.Intents(), "2 attackMove 40960 40960");

            // The double click takes the own units of the same type in the box (0, 0)-(1920, 1080), the whole screen.
            // The wide world adds rifleman 5 at client (1500, 500), inside, and rifleman 6 at (500, 1500), below the
            // screen. A box of (0, 0)-(1080, 1920) would give 2,3,6 instead.
            Rig wide = new Rig(true, true);
            wide.Click(100, 100, 1000);
            wide.Click(100, 100, 1100);
            Expect(report, "double click takes the screen box", wide.Selection(), "2,3,5");
        }

        private static void DragChecks(Report report)
        {
            Rig rig = new Rig(true);
            // Press at (50, 50): a drag starts, the box stays hidden within the click slop.
            rig.At(50, 50);
            rig.frame.left.pressed = true;
            rig.frame.left.held = true;
            rig.Step(1000);
            Expect(report, "drag starts", Lines.B(rig.input.dragging) + " " + rig.hud.LastBox(), "true hidden");
            // (52, 52): 2 * 2 + 2 * 2 = 8 <= 16, still a click: hidden.
            rig.At(52, 52);
            rig.frame.left.held = true;
            rig.Step(1016);
            Expect(report, "drag within slop: box hidden", rig.hud.LastBox(), "hidden");
            // (200, 350): beyond the slop, the box spans both corners.
            rig.At(200, 350);
            rig.frame.left.held = true;
            rig.Step(1032);
            Expect(report, "drag box shown", rig.hud.LastBox(), "box 50 50 200 350");
            // Release at (150, 150): box select of (50, 50)-(150, 150) holds only the rifleman at (100, 100).
            rig.At(150, 150);
            rig.frame.left.released = true;
            rig.Step(1048);
            Expect(report, "drag box select", rig.Selection() + " " + Lines.B(rig.input.dragging) + " " + rig.hud.LastBox(), "2 false hidden");

            // A drag of 4 units (98, 100) -> (102, 100) is a click (16 <= 16): it sets the last click, so a click
            // 100 ms later at (102, 100) is a double click (both riflemen).
            Rig slop = new Rig(true);
            slop.At(98, 100);
            slop.frame.left.pressed = true;
            slop.frame.left.held = true;
            slop.Step(900);
            slop.At(102, 100);
            slop.frame.left.released = true;
            slop.Step(1000);
            Expect(report, "drag of 4 is a click", slop.Selection(), "2");
            slop.Click(102, 100, 1100);
            Expect(report, "drag of 4 then a click is a double click", slop.Selection(), "2,3");

            // A drag of 5 units (98, 100) -> (103, 100) is a box select (25 > 16): it clears the last click, so the
            // next click is a single click (the rifleman at (100, 100), 3 units away).
            Rig box = new Rig(true);
            box.At(98, 100);
            box.frame.left.pressed = true;
            box.frame.left.held = true;
            box.Step(900);
            box.At(103, 100);
            box.frame.left.released = true;
            box.Step(1000);
            Expect(report, "drag of 5 is a box select", box.Selection(), "2");
            box.Click(103, 100, 1100);
            Expect(report, "drag of 5 then a click is a single click", box.Selection(), "2");

            // A shift drag adds to the selection (controller boxSelect): a click selects 3, then a shift drag over
            // (50, 50)-(150, 150) appends 2. Shift counts at the release.
            Rig grow = new Rig(true);
            grow.Click(300, 300, 1000);
            grow.At(50, 50);
            grow.frame.left.pressed = true;
            grow.frame.left.held = true;
            grow.Step(2000);
            grow.At(150, 150);
            grow.frame.shift = true;
            grow.frame.left.released = true;
            grow.Step(2016);
            Expect(report, "shift drag adds", grow.Selection(), "3,2");

            // A box with a different left and top, in the wide world: (1400, 400)-(1600, 600) holds rifleman 5 at
            // (1500, 500). With x and y swapped it would hold rifleman 6 at (500, 1500).
            Rig wide = new Rig(true, true);
            wide.At(1400, 400);
            wide.frame.left.pressed = true;
            wide.frame.left.held = true;
            wide.Step(1000);
            wide.At(1600, 600);
            wide.frame.left.held = true;
            wide.Step(1016);
            Expect(report, "drag box left and top", wide.hud.LastBox(), "box 1400 400 1600 600");
            wide.At(1600, 600);
            wide.frame.left.released = true;
            wide.Step(1032);
            Expect(report, "box select takes x across and y down", wide.Selection(), "5");
        }

        private static void RightButtonChecks(Report report)
        {
            Rig rig = new Rig(true);
            rig.Click(100, 100, 1000);
            // Right press on bare ground at (400, 400) = world (40, 40): a move to fixed point 40 * 1024 = 40960.
            rig.At(400, 400);
            rig.frame.right.pressed = true;
            rig.frame.right.held = true;
            rig.Step(2000);
            Expect(report, "right press orders a move", rig.Intents(), "move 40960 40960");
            Expect(report, "right press shows a marker", string.Join("|", rig.markers), "move 40 40");
            // Left pressed while the right button is held: the right button owns the pointer, nothing happens.
            rig.At(300, 300);
            rig.frame.right.held = true;
            rig.frame.left.pressed = true;
            rig.frame.left.held = true;
            rig.Step(2016);
            Expect(report, "chord: left ignored", rig.Selection() + " " + Lines.B(rig.input.dragging), "2 false");
            rig.At(300, 300);
            rig.frame.right.released = true;
            rig.frame.left.released = true;
            rig.Step(2032);
            Expect(report, "chord: release does nothing", rig.Selection() + " " + rig.Intents(), "2 move 40960 40960");
            // The pointer is free again: a click on the rifleman at (300, 300) selects it.
            rig.Click(300, 300, 3000);
            Expect(report, "after the chord a click works", rig.Selection(), "3");

            // Left and right pressed in one frame: the left button goes first (MatchInput.Update order), so it owns
            // the pointer and starts a drag; the right press orders no move.
            Rig both = new Rig(true);
            both.Click(100, 100, 1000);
            both.At(400, 400);
            both.frame.left.pressed = true;
            both.frame.left.held = true;
            both.frame.right.pressed = true;
            both.frame.right.held = true;
            both.Step(2000);
            Expect(report, "left and right in one frame: left owns", Lines.B(both.input.dragging) + " " + both.Intents(), "true -");

            // The middle button acts on nothing in the world (input.ts:60) but owns the pointer until its release:
            // no drag and no box from (50, 50) to (150, 150), and a left click under it is ignored.
            Rig middle = new Rig(true);
            middle.At(50, 50);
            middle.frame.middle.pressed = true;
            middle.frame.middle.held = true;
            middle.Step(1000);
            middle.At(100, 100);
            middle.frame.middle.held = true;
            middle.frame.left.pressed = true;
            middle.frame.left.released = true;
            middle.Step(1016);
            Expect(report, "middle press: no drag, left ignored", Lines.B(middle.input.dragging) + " " + middle.hud.LastBox() + " " + middle.Selection(), "false hidden -");
            middle.At(150, 150);
            middle.frame.middle.released = true;
            middle.Step(1032);
            Expect(report, "middle release: no box select", middle.Selection() + " " + middle.Intents(), "- -");
        }

        private static void HudGestureChecks(Report report)
        {
            Rig rig = new Rig(true);
            rig.At(1850, 500);
            rig.frame.left.pressed = true;
            rig.frame.left.held = true;
            rig.Step(1000);
            rig.At(1860, 510);
            rig.frame.left.held = true;
            rig.Step(1016);
            // Same position again: no move is sent.
            rig.At(1860, 510);
            rig.frame.left.held = true;
            rig.Step(1032);
            // Released over the world: the HUD still owns the gesture; the move comes before the release.
            rig.At(900, 500);
            rig.frame.left.released = true;
            rig.Step(1048);
            Expect(report, "hud gesture calls", rig.hud.Calls(), "down 0 1850 500|move 1860 510|move 900 500|up 0 900 500");
            Expect(report, "hud gesture: no controller call", rig.Selection() + " " + rig.controller.revision + " " + rig.Intents(), "- 0 -");

            // A move along one axis only is a move: x alone, then y alone.
            Rig axis = new Rig(true);
            axis.At(1850, 500);
            axis.frame.left.pressed = true;
            axis.frame.left.held = true;
            axis.Step(1000);
            axis.At(1860, 500);
            axis.frame.left.held = true;
            axis.Step(1016);
            axis.At(1860, 510);
            axis.frame.left.held = true;
            axis.Step(1032);
            axis.At(1860, 510);
            axis.frame.left.released = true;
            axis.Step(1048);
            Expect(report, "hud gesture: a move on one axis", axis.hud.Calls(), "down 0 1850 500|move 1860 500|move 1860 510|up 0 1860 510");

            // The HUD gets the browser's button numbers (HudInput): 2 for the right button, 1 for the middle one.
            Rig buttons = new Rig(true);
            buttons.At(1850, 500);
            buttons.frame.right.pressed = true;
            buttons.frame.right.released = true;
            buttons.Step(1000);
            buttons.At(1850, 600);
            buttons.frame.middle.pressed = true;
            buttons.frame.middle.released = true;
            buttons.Step(1100);
            Expect(report, "hud gesture: right and middle button numbers", buttons.hud.Calls(), "down 2 1850 500|up 2 1850 500|down 1 1850 600|up 1 1850 600");
        }

        private static void KeyChecks(Report report)
        {
            Rig rig = new Rig(true);
            rig.PressKey("KeyA");
            Expect(report, "KeyA presses hotkey A", rig.hud.Calls(), "hotkey A");

            // Ctrl+3 stores the rifleman as group 3; Escape in idle mode clears the selection; 3 recalls the group.
            rig.Click(100, 100, 1000);
            rig.At(500, 500);
            rig.frame.ctrl = true;
            rig.frame.AddKeyPressed("Digit3");
            rig.Step(2000);
            rig.PressKey("Escape");
            Expect(report, "Escape clears the selection", rig.Selection(), "-");
            rig.PressKey("Digit3");
            Expect(report, "Digit3 recalls group 3", rig.Selection(), "2");

            // Alt+2 gives no command; Cmd+A selects the army (the Unity build's key, through the HUD).
            rig.At(500, 500);
            rig.frame.alt = true;
            rig.frame.AddKeyPressed("Digit2");
            rig.Step(3000);
            rig.At(500, 500);
            rig.frame.meta = true;
            rig.frame.AddKeyPressed("KeyA");
            rig.Step(3016);
            Expect(report, "Alt+2 does nothing, Cmd+A selects the army", rig.Selection() + " " + rig.hud.Calls(), "2 hotkey A|army");

            // P and F in one frame.
            rig.At(500, 500);
            rig.frame.AddKeyPressed("KeyP");
            rig.frame.AddKeyPressed("KeyF");
            rig.Step(4000);
            Expect(report, "P and F", rig.pauses + " " + rig.fullScreens, "1 1");

            // H and Space centre on the headquarters at (12, 20) and select it (id 1), so its structure buttons show.
            rig.PressKey("KeyH");
            rig.PressKey("Space");
            Expect(report, "H and Space centre on the base", string.Join("|", rig.camera.looks), "12 20|12 20");
            Expect(report, "H selects the headquarters", rig.Selection() + " " + rig.controller.selectionKind, "1 structure");
            rig.PressKey("Digit3");
            // A type index equal to the number of types is unknown: the rule throws its own error, not an index error.
            Snapshot unknown = Rig.World(false);
            unknown.typeIndex[0] = (byte)MatchDataModule.MATCH_UNIT_TYPES.Length;
            ExpectThrows(report, "FirstStructureCentre: type index = number of types", () => InputRulesModule.FirstStructureCentre(unknown, 0, MatchDataModule.MATCH_UNIT_TYPES));

            // Escape leaves attack-move mode and keeps the selection.
            rig.controller.StartAttackMove();
            Expect(report, "attack-move mode set", rig.controller.mode.kind, "attackMove");
            rig.PressKey("Escape");
            Expect(report, "Escape leaves attack-move", rig.controller.mode.kind + " " + rig.Selection(), "idle 2");
        }

        private static void PanChecks(Report report)
        {
            // ArrowLeft pressed and held, then held, then released.
            Rig rig = new Rig(true);
            rig.At(960, 540);
            rig.frame.AddKeyPressed("ArrowLeft");
            rig.frame.AddKeyHeld("ArrowLeft");
            rig.Step(1000);
            rig.At(960, 540);
            rig.frame.AddKeyHeld("ArrowLeft");
            rig.Step(1016);
            rig.At(960, 540);
            rig.Step(1032);
            Expect(report, "arrow pan while held", rig.camera.Pans(), "-1 0|-1 0|0 0");

            // ArrowLeft pressed with Ctrl, then held without: no pan.
            Rig ctrl = new Rig(true);
            ctrl.At(960, 540);
            ctrl.frame.ctrl = true;
            ctrl.frame.AddKeyPressed("ArrowLeft");
            ctrl.frame.AddKeyHeld("ArrowLeft");
            ctrl.Step(1000);
            ctrl.At(960, 540);
            ctrl.frame.AddKeyHeld("ArrowLeft");
            ctrl.Step(1016);
            Expect(report, "Ctrl+arrow does not pan", ctrl.camera.Pans(), "0 0|0 0");

            // Alt and Cmd turn an arrow off as Ctrl does (input.ts:137).
            Rig alt = new Rig(true);
            alt.At(960, 540);
            alt.frame.alt = true;
            alt.frame.AddKeyPressed("ArrowLeft");
            alt.frame.AddKeyHeld("ArrowLeft");
            alt.Step(1000);
            alt.At(960, 540);
            alt.frame.meta = true;
            alt.frame.AddKeyPressed("ArrowRight");
            alt.frame.AddKeyHeld("ArrowRight");
            alt.Step(1016);
            Expect(report, "Alt+arrow and Cmd+arrow do not pan", alt.camera.Pans(), "0 0|0 0");

            // ArrowUp and ArrowDown held over two frames each, then released: up is ahead +1, down is ahead -1.
            // Each arrow stays held only while its own code is held.
            Rig vertical = new Rig(true);
            vertical.At(960, 540);
            vertical.frame.AddKeyPressed("ArrowUp");
            vertical.frame.AddKeyHeld("ArrowUp");
            vertical.Step(1000);
            vertical.At(960, 540);
            vertical.frame.AddKeyHeld("ArrowUp");
            vertical.Step(1016);
            vertical.At(960, 540);
            vertical.frame.AddKeyPressed("ArrowDown");
            vertical.frame.AddKeyHeld("ArrowDown");
            vertical.Step(1032);
            vertical.At(960, 540);
            vertical.frame.AddKeyHeld("ArrowDown");
            vertical.Step(1048);
            vertical.At(960, 540);
            vertical.Step(1064);
            Expect(report, "arrow up and down while held", vertical.camera.Pans(), "0 1|0 1|0 -1|0 -1|0 0");

            // Pressed and released in one frame: no pan.
            Rig quick = new Rig(true);
            quick.At(960, 540);
            quick.frame.AddKeyPressed("ArrowUp");
            quick.Step(1000);
            Expect(report, "arrow pressed and released in one frame", quick.camera.Pans(), "0 0");

            // Edge pan (Unity build): with the setting on (edgeScroll, in a window too), the pointer inside and no HUD
            // panel under it. (5, 540): x < 12 pans left. (5, 1075): y >= 1068 pans back too. (1915, 540) is over the
            // test HUD (x >= 1800): no pan. ArrowRight with the left edge cancels out.
            Rig edge = new Rig(true);
            edge.At(5, 540);
            edge.frame.edgeScroll = true;
            edge.Step(1000);
            edge.At(5, 540);
            edge.Step(1016);
            edge.At(5, 1075);
            edge.frame.edgeScroll = true;
            edge.Step(1032);
            edge.At(1915, 540);
            edge.frame.edgeScroll = true;
            edge.Step(1040);
            edge.At(5, 540);
            edge.frame.edgeScroll = true;
            edge.frame.AddKeyPressed("ArrowRight");
            edge.frame.AddKeyHeld("ArrowRight");
            edge.Step(1048);
            edge.At(5, 540);
            edge.frame.edgeScroll = true;
            edge.frame.pointerInside = false;
            edge.frame.AddKeyHeld("ArrowRight");
            edge.Step(1064);
            Expect(report, "edge pan", edge.camera.Pans(), "-1 0|0 0|-1 -1|0 0|0 0|1 0");
        }

        private static void WheelChecks(Report report)
        {
            Rig rig = new Rig(true);
            rig.At(500, 500);
            rig.frame.wheelPixels = -100;
            rig.Step(1000);
            rig.At(500, 500);
            rig.frame.pointerInside = false;
            rig.frame.wheelPixels = -100;
            rig.Step(1016);
            rig.At(1850, 500);
            rig.frame.wheelPixels = 250;
            rig.Step(1032);
            Expect(report, "wheel zooms when inside, also over the hud", string.Join("|", rig.camera.zooms), "-100|250");
            // A frame with no wheel movement does not call Zoom.
            rig.At(500, 500);
            rig.Step(1048);
            Expect(report, "no wheel movement, no zoom", string.Join("|", rig.camera.zooms), "-100|250");
        }

        private static void FocusChecks(Report report)
        {
            Rig rig = new Rig(true);
            rig.At(50, 50);
            rig.frame.left.pressed = true;
            rig.frame.left.held = true;
            rig.frame.AddKeyPressed("ArrowLeft");
            rig.frame.AddKeyHeld("ArrowLeft");
            rig.Step(1000);
            rig.At(200, 350);
            rig.frame.left.held = true;
            rig.frame.AddKeyHeld("ArrowLeft");
            rig.Step(1016);
            Expect(report, "focus: drag box before", rig.hud.LastBox(), "box 50 50 200 350");
            // Focus lost: the drag ends with no selection, the box hides, the pan stops.
            rig.At(200, 350);
            rig.frame.focused = false;
            rig.frame.left.held = true;
            rig.frame.AddKeyHeld("ArrowLeft");
            rig.Step(1032);
            Expect(report, "focus lost", rig.Selection() + " " + Lines.B(rig.input.dragging) + " " + rig.hud.LastBox() + " " + rig.camera.LastPan(), "- false hidden 0 0");
            // Focus back with the button and the arrow still held but no press flag: nothing.
            rig.At(200, 350);
            rig.frame.left.held = true;
            rig.frame.AddKeyHeld("ArrowLeft");
            rig.Step(1048);
            rig.At(200, 350);
            rig.frame.left.released = true;
            rig.Step(1064);
            Expect(report, "focus back: held button and arrow ignored", rig.Selection() + " " + Lines.B(rig.input.dragging) + " " + rig.camera.Pans(), "- false -1 0|-1 0|0 0|0 0|0 0");

            // A HUD gesture under way, then focus lost: one PointerCancel, also over two frames.
            Rig hud = new Rig(true);
            hud.At(1850, 500);
            hud.frame.left.pressed = true;
            hud.frame.left.held = true;
            hud.Step(1000);
            hud.At(1850, 500);
            hud.frame.focused = false;
            hud.Step(1016);
            hud.At(1850, 500);
            hud.frame.focused = false;
            hud.Step(1032);
            Expect(report, "focus lost cancels the hud gesture once", hud.hud.Calls(), "down 0 1850 500|cancel");
        }

        private static void PlacementChecks(Report report)
        {
            Rig rig = new Rig(true);
            int barracks = MatchDataModule.MatchTypeIndex("usa_training_ground");
            rig.controller.StartPlacing(barracks);
            Expect(report, "placing starts", rig.controller.mode.kind + " " + Lines.B(rig.controller.mode.tile == null), "place true");
            // Pointer (200, 200) over the world: ground (20, 20); footprint 3 -> tile round(20 - 1.5) = 19.
            rig.At(200, 200);
            rig.Step(1000);
            Expect(report, "placement follows the pointer", rig.Tile() + " " + string.Join("|", rig.probes), "19,19 1 " + barracks + " 19 19");
            // (1850, 200) is over the HUD (ground (185, 20) would give tile 184): no pointer move.
            rig.At(1850, 200);
            rig.Step(1016);
            // The pointer outside the window: no pointer move either ((300, 200) would give tile 29).
            rig.At(300, 200);
            rig.frame.pointerInside = false;
            rig.Step(1032);
            Expect(report, "placement: no move over the hud or outside", rig.Tile() + " " + rig.probes.Count, "19,19 1");
            // (300, 200): ground (30, 20) -> tile (29, 19), a second probe.
            rig.At(300, 200);
            rig.Step(1048);
            Expect(report, "placement: next tile", rig.Tile() + " " + rig.probes.Count, "29,19 2");

            // A pointer inside the window over no ground (the mapper gives null at (-5, 200)): a "none" hit, so the
            // tile and the probes stay (input.ts:247-249); nothing throws.
            rig.At(-5, 200);
            rig.Step(1064);
            Expect(report, "placement: no ground keeps the tile", rig.Tile() + " " + rig.probes.Count, "29,19 2");

            // A HUD gesture holds the pointer on a panel: while it lasts, the pointer over the world at (200, 200)
            // moves no ghost. Its release ends the gesture, and the same frame moves the ghost to tile (19, 19).
            rig.At(1850, 200);
            rig.frame.left.pressed = true;
            rig.frame.left.held = true;
            rig.Step(1080);
            rig.At(200, 200);
            rig.frame.left.held = true;
            rig.Step(1096);
            Expect(report, "placement: no move during a hud gesture", rig.Tile() + " " + rig.probes.Count, "29,19 2");
            rig.At(200, 200);
            rig.frame.left.released = true;
            rig.Step(1112);
            Expect(report, "placement: move after the hud gesture", rig.Tile() + " " + rig.probes.Count + " " + rig.hud.Calls(), "19,19 3 down 0 1850 200|move 200 200|up 0 200 200");
        }

        private static void WatchChecks(Report report)
        {
            Rig rig = new Rig(false);
            rig.Click(100, 100, 1000);
            Expect(report, "watch: world click does nothing", rig.hud.Calls() + " " + Lines.B(rig.input.dragging), "- false");
            rig.PressKey("KeyA");
            Expect(report, "watch: hotkey does nothing", rig.hud.Calls(), "-");
            rig.PressKey("KeyP");
            Expect(report, "watch: pause works", rig.pauses.ToString(CultureInfo.InvariantCulture), "1");
            rig.At(1850, 10);
            rig.frame.left.pressed = true;
            rig.frame.left.held = true;
            rig.Step(2000);
            Expect(report, "watch: hud press works", rig.hud.Calls(), "down 0 1850 10");
        }

        private static void DepsAndStopChecks(Report report)
        {
            Rig rig = new Rig(true);
            string message = "no exception";
            try
            {
                new MatchInput(new MatchInputDeps
                {
                    controller = rig.controller,
                    hitTester = rig.hitTester,
                    camera = rig.camera,
                    mapper = rig.mapper,
                    view = rig.view,
                    unitTypes = MatchDataModule.MATCH_UNIT_TYPES,
                    hud = null,
                    togglePause = () => { },
                    toggleFullScreen = () => { },
                });
            }
            catch (SimException error)
            {
                message = error.Message;
            }
            Expect(report, "a null hud throws and names it", Lines.B(message.Contains("hud")), "true");

            rig.input.Stop();
            rig.input.Stop();
            Expect(report, "Stop twice", rig.camera.Pans() + " " + rig.hud.LastBox(), "0 0|0 0 hidden");
        }

        // ---------------------------------------------------------------- fakes and the rig

        /// The heads-up display: takes the pointer for clientX >= 1800 and records every call.
        private sealed class TestHud : HudInput
        {
            public readonly List<string> calls = new List<string>();
            public readonly List<string> boxes = new List<string>();

            public bool TakesPointer(double clientX, double clientY)
            {
                return clientX >= 1800;
            }

            public void PointerDown(int button, double clientX, double clientY)
            {
                calls.Add("down " + button + " " + Num(clientX) + " " + Num(clientY));
            }

            public void PointerMove(double clientX, double clientY)
            {
                calls.Add("move " + Num(clientX) + " " + Num(clientY));
            }

            public void PointerUp(int button, double clientX, double clientY)
            {
                calls.Add("up " + button + " " + Num(clientX) + " " + Num(clientY));
            }

            public void PointerCancel()
            {
                calls.Add("cancel");
            }

            public bool PressHotkey(string letter)
            {
                calls.Add("hotkey " + letter);
                return true;
            }

            /// The real Hud selects the army through the controller (Hud.RecallArmy); the double press that also moves
            /// the camera is the Hud's own and is not modelled here.
            public Action<int> recallArmy;

            public void RecallArmy(int group)
            {
                recallArmy(group);
            }

            public void SetModifiers(bool shift) { }
            public void SelectArmy() { calls.Add("army"); }
            public void CentreOnSelection() { calls.Add("centre"); }
            public bool JumpToLastAlert() { calls.Add("alert"); return true; }

            public void ShowDragBox(bool shown, double left, double top, double right, double bottom)
            {
                boxes.Add(shown ? "box " + Num(left) + " " + Num(top) + " " + Num(right) + " " + Num(bottom) : "hidden");
            }

            public string Calls()
            {
                return calls.Count == 0 ? "-" : string.Join("|", calls);
            }

            public string LastBox()
            {
                return boxes.Count == 0 ? "none" : boxes[boxes.Count - 1];
            }
        }

        /// The camera: records SetPan, Zoom and LookAt. MatchInput uses nothing else.
        private sealed class TestCamera : CameraControl
        {
            public readonly List<string> pans = new List<string>();
            public readonly List<string> zooms = new List<string>();
            public readonly List<string> looks = new List<string>();

            public void SetPan(double across, double ahead)
            {
                pans.Add(Num(across) + " " + Num(ahead));
            }

            public void Zoom(double pixels)
            {
                zooms.Add(Num(pixels));
            }

            public void LookAt(double x, double z)
            {
                looks.Add(Num(x) + " " + Num(z));
            }

            public GroundPoint target
            {
                get { throw new InvalidOperationException("MatchInput does not read the camera target"); }
            }

            public GroundPoint[] ViewCorners()
            {
                throw new InvalidOperationException("MatchInput does not read the view corners");
            }

            public void Update(double dtMs)
            {
                throw new InvalidOperationException("MatchInput does not update the camera");
            }

            public string Pans()
            {
                return pans.Count == 0 ? "-" : string.Join("|", pans);
            }

            public string LastPan()
            {
                return pans.Count == 0 ? "none" : pans[pans.Count - 1];
            }
        }

        /// World (x, z) is client (10 x, 10 z); the ground under client (cx, cy) is (cx / 10, cy / 10) on the map.
        private sealed class TestMapper : ScreenMapper
        {
            public GroundPoint GroundAt(double clientX, double clientY)
            {
                double x = clientX / 10;
                double z = clientY / 10;
                if (x < 0 || z < 0 || x >= Rig.MAP_SIDE || z >= Rig.MAP_SIDE) return null;
                return new GroundPoint { x = x, z = z };
            }

            public ScreenPoint Project(double x, double y, double z)
            {
                return new ScreenPoint { x = 10 * x, y = 10 * z };
            }

            public double HeightAt(double x, double z)
            {
                return 0;
            }
        }

        /// A MatchInput over the world of the comment above, with recording fakes.
        private sealed class Rig
        {
            public const int MAP_SIDE = 200;

            public readonly MatchView view;
            public readonly Sight sight;
            public readonly Controller controller; // null in watch mode
            public readonly HitTester hitTester;
            public readonly TestMapper mapper = new TestMapper();
            public readonly TestHud hud = new TestHud();
            public readonly TestCamera camera = new TestCamera();
            public readonly MatchInput input;
            public readonly InputFrame frame = new InputFrame();
            public readonly List<string> intents = new List<string>();
            public readonly List<string> markers = new List<string>();
            public readonly List<string> probes = new List<string>();
            public readonly List<string> notices = new List<string>();
            public int pauses;
            public int fullScreens;

            public Rig(bool person) : this(person, false)
            {
            }

            public Rig(bool person, bool wide)
            {
                UnitTypeDef[] types = MatchDataModule.MATCH_UNIT_TYPES;
                MapSize size = new MapSize { width = MAP_SIDE, height = MAP_SIDE };
                view = ViewModule.CreateMatchView(1);
                sight = SightModule.CreateSight(size, types, 0);
                Snapshot snapshot = Lines.SeeNow(World(wide), types, MAP_SIDE, MAP_SIDE);
                view.Push(snapshot, 0);
                sight.Update(snapshot);
                if (person)
                {
                    controller = ControllerModule.CreateController(new ControllerDeps
                    {
                        viewer = 0,
                        view = view,
                        sight = sight,
                        unitTypes = types,
                        maxUnitsPerPlayer = MatchDataModule.MATCH_START.maxUnitsPerPlayer,
                        map = size,
                        send = intent => intents.Add(intent.type + " " + intent.x + " " + intent.y),
                        probe = (request, typeIndex, tileX, tileY) => probes.Add(request + " " + typeIndex + " " + tileX + " " + tileY),
                        marker = (x, z, kind) => markers.Add(kind + " " + Num(x) + " " + Num(z)),
                        notify = notice => notices.Add(notice),
                    });
                    controller.OnSnapshot();
                }
                hud.recallArmy = group => controller.RecallGroup(group);
                hitTester = HitTestModule.CreateHitTester(new HitTesterDeps { view = view, sight = sight, mapper = mapper, unitTypes = types, viewer = 0 });
                input = new MatchInput(new MatchInputDeps
                {
                    controller = controller,
                    hitTester = hitTester,
                    camera = camera,
                    mapper = mapper,
                    view = view,
                    unitTypes = types,
                    hud = hud,
                    togglePause = () => pauses++,
                    toggleFullScreen = () => fullScreens++,
                });
            }

            /// The snapshot of the comment above MatchInput's checks: 2 players with 5000 credits each.
            /// `wide` adds rows 4 and 5.
            public static Snapshot World(bool wide)
            {
                int hq = MatchDataModule.MatchTypeIndex("usa_headquarters");
                int rifle = MatchDataModule.MatchTypeIndex("usa_rifleman");
                // Each row: type index, owner, world x, world z. The id of row r is r + 1.
                List<int[]> rows = new List<int[]>
                {
                    new[] { hq, 0, 12, 20 },
                    new[] { rifle, 0, 10, 10 },
                    new[] { rifle, 0, 30, 30 },
                    new[] { rifle, 1, 50, 50 },
                };
                if (wide)
                {
                    rows.Add(new[] { rifle, 0, 150, 50 });
                    rows.Add(new[] { rifle, 0, 50, 150 });
                }
                int count = rows.Count;
                int one = ConstantsModule.FP_ONE;
                byte idle = (byte)ConstantsModule.STATE_IDLE;
                ushort[] id = new ushort[count];
                uint[] serial = new uint[count];
                byte[] typeIndex = new byte[count];
                byte[] owner = new byte[count];
                byte[] state = new byte[count];
                int[] x = new int[count];
                int[] y = new int[count];
                int[] hp = new int[count];
                int[] targetRow = new int[count];
                for (int r = 0; r < count; r++)
                {
                    id[r] = (ushort)(r + 1);
                    serial[r] = 1;
                    typeIndex[r] = (byte)rows[r][0];
                    owner[r] = (byte)rows[r][1];
                    state[r] = idle;
                    x[r] = rows[r][2] * one;
                    y[r] = rows[r][3] * one;
                    hp[r] = 100;
                    targetRow[r] = -1;
                }
                return new Snapshot
                {
                    tick = 0,
                    over = false,
                    count = count,
                    id = id,
                    serial = serial,
                    typeIndex = typeIndex,
                    owner = owner,
                    state = state,
                    x = x,
                    y = y,
                    facing = new ushort[count],
                    hp = hp,
                    targetRow = targetRow,
                    constructionLeft = new int[count],
                    cargo = new int[count],
                    queueLength = new byte[count],
                    queueTypes = new byte[count * ConstantsModule.QUEUE_LIMIT],
                    queueTicksLeft = new int[count],
                    credits = new int[] { 5000, 5000 },
                    rejected = new int[] { 0, 0 },
                    defeated = new byte[] { 0, 0 },
                    resourceAmount = new int[0],
                    vision = new byte[0], // no sight of a viewer reads it here
                    memory = new int[0],
                    power = new int[2 * ProtocolModule.POWER_FIELDS],
                    points = new int[0],
                };
            }

            /// Starts the next frame: focused, 1920 x 1080, the pointer inside at (x, y), no button, wheel or key.
            public void At(double x, double y)
            {
                frame.Clear();
                frame.focused = true;
                frame.SetScreen(1920, 1080);
                frame.pointerX = x;
                frame.pointerY = y;
                frame.pointerInside = true;
            }

            public void Step(double nowMs)
            {
                input.Update(frame, nowMs);
            }

            /// One frame with a whole left click (press and release) at (x, y).
            public void Click(double x, double y, double nowMs)
            {
                At(x, y);
                frame.left.pressed = true;
                frame.left.released = true;
                Step(nowMs);
            }

            /// One frame with a whole left click (press and release) at (x, y) while Shift is held.
            public void ShiftClick(double x, double y, double nowMs)
            {
                At(x, y);
                frame.shift = true;
                frame.left.pressed = true;
                frame.left.released = true;
                Step(nowMs);
            }

            /// One frame with one key pressed and released again, the pointer in the middle of the world.
            public void PressKey(string code)
            {
                At(500, 500);
                frame.AddKeyPressed(code);
                Step(5000);
            }

            /// The entity ids of the selection, "-" when empty.
            public string Selection()
            {
                List<string> ids = new List<string>();
                foreach (EntityRef entry in controller.selection) ids.Add(entry.id.ToString(CultureInfo.InvariantCulture));
                return ids.Count == 0 ? "-" : string.Join(",", ids);
            }

            public string Intents()
            {
                return intents.Count == 0 ? "-" : string.Join("|", intents);
            }

            /// The tile of the placement mode, or "null".
            public string Tile()
            {
                TilePoint tile = controller.mode.tile;
                return tile == null ? "null" : tile.x + "," + tile.y;
            }
        }
    }
}
