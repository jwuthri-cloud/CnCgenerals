// The test of the part "hud" (docs/unity/unity-layer.md, section 7.7): hand checks of Hud, HudFrame and HudStyle.
// The part has no oracle file: the layout has no TypeScript twin, and the cases of hud-text.ts belong to RunHudTextTest.
// Every expected value below was worked out by hand from the layout rules of the part; the comment next to a check
// shows the sum. The match is the start of spike-crossing with seed 4 (2500 credits, two harvesters, one headquarters).
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using Rts.Sim;
using Rts.Play;
using Rts.Matches;
using Rts.Run;

namespace Rts.Port.Tests
{
    public static class RunHudTest
    {
        private const double EPSILON = 1e-9;
        private const double WIDTH = 1920;
        private const string RUNNING = "RUNNING";
        private const int BARRACKS = 1;   // type index of "barracks" in the match data (headquarters 0, factory 2)

        public static void Run(string root, Report report)
        {
            CheckStyle(report);
            CheckRegionEdges(report);
            Start start = new Start(root);
            CheckPerson(report, start);
            CheckWatch(report, start);
            CheckConstructor(report, start);
        }

        // --- HudStyle ------------------------------------------------------------------------------

        private static void CheckStyle(Report report)
        {
            // clamp(120, min(W - 350, 302.4), 200): 1920 -> 200; 600 -> 250 -> 200; 470 -> 120; 400 -> 50 -> 120.
            CheckNear(report, "style: minimap size at 1920", HudStyle.MinimapSize(1920), 200);
            CheckNear(report, "style: minimap size at 600", HudStyle.MinimapSize(600), 200);
            CheckNear(report, "style: minimap size at 470", HudStyle.MinimapSize(470), 120);
            CheckNear(report, "style: minimap size at 400", HudStyle.MinimapSize(400), 120);
            CheckThrows(report, "style: minimap size of NaN", () => HudStyle.MinimapSize(double.NaN));

            CheckColor(report, "style: colour #2f6fe4", HudStyle.ColorOf("#2f6fe4"), 0x2F6FE4FF);
            CheckColor(report, "style: colour #D8433A", HudStyle.ColorOf("#D8433A"), 0xD8433AFF);
            CheckThrows(report, "style: colour without #", () => HudStyle.ColorOf("2f6fe4"));
            CheckThrows(report, "style: colour too short", () => HudStyle.ColorOf("#2f6fe"));
            CheckThrows(report, "style: colour with a bad digit", () => HudStyle.ColorOf("#2f6fgz"));
            CheckThrows(report, "style: colour null", () => HudStyle.ColorOf(null));

            // Alpha 0xFF: (255 * 55 + 50) / 100 = 14075 / 100 = 140 = 0x8C.
            CheckColor(report, "style: fade 55 of an opaque colour", HudStyle.Fade(0x1F2631FF, 55), 0x1F26318C);
            // Alpha 0x17 = 23: (23 * 55 + 50) / 100 = 1315 / 100 = 13 = 0x0D.
            CheckColor(report, "style: fade 55 of the panel line", HudStyle.Fade(0xFFFFFF17, 55), 0xFFFFFF0D);
            CheckColor(report, "style: fade 100 keeps the colour", HudStyle.Fade(0xFFFFFF17, 100), 0xFFFFFF17);
            CheckThrows(report, "style: fade above 100", () => HudStyle.Fade(0xFFFFFFFF, 101));

            string[] picked = HudStyle.PickFonts(new string[] { "Noto Sans", "Comic", "Arial" });
            report.Check(string.Join("|", picked) == "Arial|Noto Sans", "style: fonts in the order of FONT_NAMES", "got " + string.Join("|", picked));
            CheckThrows(report, "style: no font installed", () => HudStyle.PickFonts(new string[] { "Comic" }));
            CheckThrows(report, "style: font list null", () => HudStyle.PickFonts(null));
            report.Check(HudStyle.CANVAS_PLANE_DISTANCE == 2 && HudStyle.FONT_SIZE == 12 && HudStyle.FONT_NAMES[0] == "Arial",
                "style: canvas distance, font size, first font", "got " + HudStyle.CANVAS_PLANE_DISTANCE + ", " + HudStyle.FONT_SIZE + ", " + HudStyle.FONT_NAMES[0]);
        }

        private static void CheckRegionEdges(Report report)
        {
            HudRegion region = new HudRegion { key = "test", x = 10, y = 20, width = 30, height = 40 };
            report.Check(region.Contains(10, 20), "region: top left corner is inside", "");
            report.Check(!region.Contains(40, 20), "region: right edge is outside", "");
            report.Check(!region.Contains(10, 60), "region: bottom edge is outside", "");
            report.Check(region.Contains(39.9, 59.9), "region: a point near the bottom right is inside", "");
        }

        // --- A person (viewer 0) ---------------------------------------------------------------------

        private static void CheckPerson(Report report, Start start)
        {
            Person person = new Person(start);
            Hud hud = person.hud;
            HudFrame frame = hud.Build(0, WIDTH, RUNNING);

            // Top bar: panel (8, 8, 1920 - 16, 38); stat centre line 8 + 19 = 27.
            CheckRegion(report, "person: top bar", hud.FindRegion("panel:top"), 8, 8, 1904, 38);
            // Credits at x 21 (8 + 1 + 12): value at 21 + 52 + 6 = 79, top 27 - 10 = 17.
            CheckText(report, "person: credits value", frame, "2500", 79, 17, 48, 20, HudStyle.GOLD);
            // Units at 21 + 52 + 6 + 48 + 18 = 145: value at 145 + 38 + 6 = 189.
            CheckText(report, "person: units value", frame, "2 / 80", 189, 17, 64, 20, HudStyle.TEXT_BRIGHT);
            // FPS stat at 1920 - 21 - 62 = 1837; pause at 1837 - 18 - 62 = 1757; speeds 4, 2, 1 at 1757 - 37 k.
            CheckText(report, "person: fps label", frame, "FPS", 1837, 19, 24, 16, HudStyle.DIM);
            CheckText(report, "person: fps value", frame, "60", 1867, 17, 32, 20, HudStyle.TEXT_BRIGHT);
            CheckRegion(report, "person: pause button", hud.FindRegion("pause"), 1757, 16, 62, 22);
            CheckRegion(report, "person: speed 4 button", hud.FindRegion("speed:4"), 1720, 16, 33, 22);
            CheckRegion(report, "person: speed 2 button", hud.FindRegion("speed:2"), 1683, 16, 33, 22);
            CheckRegion(report, "person: speed 1 button", hud.FindRegion("speed:1"), 1646, 16, 33, 22);
            // The view runs at speed 1: its button is pressed (white text), the others are not.
            CheckText(report, "person: speed 1 pressed", frame, "1\u00D7", 1646, 16, 33, 22, HudStyle.WHITE);
            CheckText(report, "person: speed 2 not pressed", frame, "2\u00D7", 1683, 16, 33, 22, HudStyle.TEXT);
            CheckText(report, "person: pause text", frame, "Pause", 1757, 16, 62, 22, HudStyle.TEXT);
            // Clock: 253 + (1646 - 253 - 88) / 2 = 905.5; value at 905.5 + 30 + 6 = 941.5.
            CheckText(report, "person: clock label", frame, "TIME", 905.5, 19, 30, 16, HudStyle.DIM);
            CheckText(report, "person: clock value", frame, "0:00", 941.5, 17, 52, 20, HudStyle.TEXT_BRIGHT);

            // Minimap: S = 200; panel side 214 at 1080 - 8 - 214 = 858; picture at 15, 1080 - 15 - 200 = 865.
            CheckRegion(report, "person: minimap panel", hud.FindRegion("panel:minimap"), 8, 858, 214, 214);
            CheckRegion(report, "person: minimap picture", hud.FindRegion("minimap"), 15, 865, 200, 200);
            HudItem picture = FindImage(frame, "minimap");
            CheckItem(report, "person: minimap image item", picture, 15, 865, 200, 200, HudStyle.WHITE);
            report.Check(frame.minimap != null && frame.minimap.size == 400, "person: minimap raster of 200 * 2 pixels",
                frame.minimap == null ? "no raster" : "size " + frame.minimap.size);

            // Command bar: nothing selected, three build buttons in one row: lineH = max(120, 38, 60) = 120.
            // Width 488, height 138: x0 = 1920 - 8 - 488 = 1424, y0 = 1080 - 8 - 138 = 934.
            CheckRegion(report, "person: command bar", hud.FindRegion("panel:command"), 1424, 934, 488, 138);
            // Grid at 1424 + 193 = 1617, 934 + 9 = 943; columns 97 apart.
            CheckButton(report, "person: headquarters button", hud.FindRegion("build:headquarters"), 1617, 943, false);
            CheckButton(report, "person: barracks button", hud.FindRegion("build:barracks"), 1714, 943, true);
            CheckButton(report, "person: factory button", hud.FindRegion("build:factory"), 1811, 943, false);
            // Title at (1424 + 9 + 9, 943 + 8).
            CheckText(report, "person: selection title", frame, "Nothing selected", 1442, 951, 158, 17, HudStyle.TEXT_BRIGHT);
            // A disabled button fades: the label "Headquarters" has alpha (255 * 55 + 50) / 100 = 140.
            CheckText(report, "person: disabled label fades", frame, "Headquarters", 1624, 948, 64, 26, HudStyle.Fade(HudStyle.TEXT_BRIGHT, 55));

            // Status: 7 characters; text width 7 * 6.6 = 46.2, box 66.2 x (17.6 + 4) at 960 - 33.1 = 926.9, top 46 + 8.
            CheckItem(report, "person: status box", FindRect(frame, HudStyle.STATUS_BG), 926.9, 54, 66.2, 21.6, HudStyle.STATUS_BG);
            CheckText(report, "person: status text", frame, RUNNING, 936.9, 56, 46.2, 17.6, HudStyle.TEXT);

            // What takes the pointer: open ground, the status line (no region), the top bar, the minimap, the command bar.
            CheckPointer(report, hud, 500, 500, false);
            CheckPointer(report, hud, 960, 60, false);
            CheckPointer(report, hud, 960, 27, true);
            CheckPointer(report, hud, 100, 1000, true);
            CheckPointer(report, hud, 1500, 1000, true);

            CheckTopBarClicks(report, person);
            CheckGridClicks(report, person);
            CheckMinimap(report, person);
            CheckHotkeys(report, person);
            CheckGridWait(report, person);
            CheckNotices(report, person);
            CheckDragAndStatus(report, person);
            CheckRefresh(report, person);
            CheckEnd(report, person);
        }

        private static void CheckTopBarClicks(Report report, Person person)
        {
            Hud hud = person.hud;
            // (1730, 27) is inside speed:4 (1720 to 1753, 16 to 38).
            Click(hud, 1730, 27);
            report.Check(person.speedCalls.Count == 1 && person.speedCalls[0] == 4, "person: speed 4 click", "calls " + IntsText(person.speedCalls));
            // Press on speed:4, release on speed:2 (1683 to 1716): no DOM click.
            hud.PointerDown(MatchInput.LEFT_BUTTON, 1730, 27);
            hud.PointerUp(MatchInput.LEFT_BUTTON, 1690, 27);
            report.Check(person.speedCalls.Count == 1, "person: press and release on two buttons", "calls " + IntsText(person.speedCalls));
            // A right click on a button does nothing.
            hud.PointerDown(MatchInput.RIGHT_BUTTON, 1730, 27);
            hud.PointerUp(MatchInput.RIGHT_BUTTON, 1730, 27);
            report.Check(person.speedCalls.Count == 1, "person: right click on a button", "calls " + IntsText(person.speedCalls));

            // Pause at (1788, 27): setPaused(!paused()), then the next frame shows "Resume" pressed (white).
            Click(hud, 1788, 27);
            report.Check(person.pauseCalls.Count == 1 && person.pauseCalls[0], "person: pause click", "calls " + person.pauseCalls.Count);
            HudFrame frame = hud.Build(10, WIDTH, RUNNING);
            CheckText(report, "person: resume text", frame, "Resume", 1757, 16, 62, 22, HudStyle.WHITE);
            Click(hud, 1788, 27);
            report.Check(person.pauseCalls.Count == 2 && !person.pauseCalls[1] && !person.isPaused, "person: resume click", "calls " + person.pauseCalls.Count);
        }

        private static void CheckGridClicks(Report report, Person person)
        {
            Hud hud = person.hud;
            Controller controller = person.controller;
            // Barracks centre (1714 + 46, 943 + 30): StartPlacing(1).
            Click(hud, 1760, 973);
            report.Check(controller.mode.kind == "place" && controller.mode.typeIndex == BARRACKS, "person: barracks click places a barracks",
                "mode " + controller.mode.kind + " " + controller.mode.typeIndex);
            controller.Cancel();
            // Headquarters centre (1617 + 46, 973): disabled (3000 credits needed), so nothing.
            int revision = controller.revision;
            Click(hud, 1663, 973);
            report.Check(controller.mode.kind == "idle" && controller.revision == revision, "person: disabled button does nothing",
                "mode " + controller.mode.kind);
        }

        private static void CheckMinimap(Report report, Person person)
        {
            Hud hud = person.hud;
            FakeCamera camera = person.camera;
            // The picture centre (15 + 100, 865 + 100) is the map centre: 100 / 200 * 128 = 64.
            hud.PointerDown(MatchInput.LEFT_BUTTON, 115, 965);
            CheckLook(report, "person: minimap press", camera, 1, 64, 64);
            // A drag outside the minimap keeps moving the camera, clamped to the map: (-65, 1135) gives (0, 0).
            hud.PointerMove(-50, 2000);
            CheckLook(report, "person: minimap drag clamps", camera, 2, 0, 0);
            hud.PointerUp(MatchInput.LEFT_BUTTON, -50, 2000);
            hud.PointerMove(115, 965);
            report.Check(camera.looks.Count == 2, "person: no drag after the release", "looks " + camera.looks.Count);

            // A right press on the minimap orders the two harvesters to the map centre: 64 * 1024 = 65536.
            person.SelectHarvesters();
            hud.PointerDown(MatchInput.RIGHT_BUTTON, 115, 965);
            hud.PointerUp(MatchInput.RIGHT_BUTTON, 115, 965);
            PlayerIntent intent = person.intents.Count == 1 ? person.intents[0] : null;
            report.Check(intent != null && intent.type == "move" && intent.x == 65536 && intent.y == 65536 && intent.units.Length == 2,
                "person: minimap right press orders a move",
                intent == null ? "intents " + person.intents.Count : intent.type + " " + intent.x + " " + intent.y + " units " + intent.units.Length);
            report.Check(camera.looks.Count == 2, "person: a right press does not move the camera", "looks " + camera.looks.Count);
            person.Deselect();
        }

        private static void CheckHotkeys(Report report, Person person)
        {
            Hud hud = person.hud;
            Controller controller = person.controller;
            // Nothing selected: Z headquarters (disabled), X barracks, C factory (disabled).
            bool pressed = hud.PressHotkey("X");
            report.Check(pressed && controller.mode.kind == "place" && controller.mode.typeIndex == BARRACKS, "person: hotkey X places a barracks",
                pressed + " " + controller.mode.kind);
            report.Check(!hud.PressHotkey("Q"), "person: hotkey with no button", "");
            report.Check(!hud.PressHotkey("Z"), "person: hotkey of a disabled button", "");
            controller.Cancel();

            person.SelectHarvesters();
            pressed = hud.PressHotkey("A");
            report.Check(pressed && controller.mode.kind == "attackMove", "person: hotkey A starts an attack move", pressed + " " + controller.mode.kind);
            person.Deselect();
        }

        private static void CheckGridWait(Report report, Person person)
        {
            Hud hud = person.hud;
            Controller controller = person.controller;
            // A refresh shows the three build buttons again.
            hud.Build(200, WIDTH, RUNNING);
            hud.PointerDown(MatchInput.LEFT_BUTTON, 1760, 973);
            person.SelectHarvesters();
            bool pressed = hud.PressHotkey("A");
            report.Check(!pressed && controller.mode.kind == "idle", "person: hotkey waits while the grid is pressed", pressed + " " + controller.mode.kind);
            // The release is off the HUD: no click.
            hud.PointerUp(MatchInput.LEFT_BUTTON, 500, 500);
            report.Check(controller.mode.kind == "idle", "person: release off the grid runs nothing", controller.mode.kind);
            pressed = hud.PressHotkey("A");
            report.Check(pressed && controller.mode.kind == "attackMove", "person: hotkey after the release", pressed + " " + controller.mode.kind);
            // Two harvesters and the attack-move hint: one line with a bar (16 + 6) and the hint (5 + 72), so
            // natural = 8 + 17 + 5 + 22 + 77 + 8 = 137 > 125 (two grid rows). y0 = 1080 - 8 - 155 = 917, grid top 926.
            HudFrame frame = hud.Build(400, WIDTH, RUNNING);
            CheckRegion(report, "person: attack move button first", hud.FindRegion("attack-move"), 1617, 926, 92, 60);
            CheckRegion(report, "person: command bar grows with the hint", hud.FindRegion("panel:command"), 1424, 917, 488, 155);
            // The active button keeps full colour.
            CheckText(report, "person: attack move label", frame, "Attack move", 1624, 931, 64, 26, HudStyle.TEXT_BRIGHT);
            person.Deselect();
            report.Check(controller.selectionKind == "none" && controller.mode.kind == "idle", "person: back to nothing selected", controller.selectionKind);
        }

        private static void CheckNotices(Report report, Person person)
        {
            Hud hud = person.hud;
            hud.Notify("rejected", 300);
            HudFrame frame = hud.Build(300, WIDTH, RUNNING);
            // Centred box of 160 at 960 - 80 = 880, top 46 + 38 = 84.
            CheckText(report, "person: notice shows", frame, "Order rejected", 880, 84, 160, 26, HudStyle.TEXT_BRIGHT);
            hud.Notify("cannot-place", 400);
            frame = hud.Build(400, WIDTH, RUNNING);
            CheckText(report, "person: second notice below", frame, "Cannot build here", 880, 114, 160, 26, HudStyle.TEXT_BRIGHT);
            // The first notice ends at 300 + 2000 = 2300; the second one moves up.
            frame = hud.Build(2300, WIDTH, RUNNING);
            report.Check(FindText(frame, "Order rejected") == null, "person: notice ends after 2000 ms", "");
            CheckText(report, "person: remaining notice moves up", frame, "Cannot build here", 880, 84, 160, 26, HudStyle.TEXT_BRIGHT);
            CheckPointer(report, hud, 960, 97, false);
            frame = hud.Build(2400, WIDTH, RUNNING);
            report.Check(FindText(frame, "Cannot build here") == null, "person: last notice ends", "");
        }

        private static void CheckDragAndStatus(Report report, Person person)
        {
            Hud hud = person.hud;
            hud.ShowDragBox(true, 100, 200, 300, 260);
            HudFrame frame = hud.Build(2500, WIDTH, RUNNING);
            CheckItem(report, "person: drag box fill", FindRect(frame, HudStyle.DRAG_FILL), 100, 200, 200, 60, HudStyle.DRAG_FILL);
            CheckPointer(report, hud, 150, 230, false);
            hud.ShowDragBox(false, 0, 0, 0, 0);
            frame = hud.Build(2550, WIDTH, RUNNING);
            report.Check(FindRect(frame, HudStyle.DRAG_FILL) == null, "person: drag box hidden", "");
            CheckThrows(report, "person: drag box with left > right", () => hud.ShowDragBox(true, 300, 200, 100, 260));

            // Two paragraphs of 7 and 17 characters: text width 17 * 6.6 = 112.2, box 132.2 at 960 - 66.1 = 893.9;
            // two lines: 2 * 17.6 + 4 = 39.2.
            string statusLine = RUNNING + "\nERROR: feed: boom";
            frame = hud.Build(2600, WIDTH, statusLine);
            CheckItem(report, "person: status box with an error", FindRect(frame, HudStyle.STATUS_BG), 893.9, 54, 132.2, 39.2, HudStyle.STATUS_BG);
            CheckText(report, "person: status text with an error", frame, statusLine, 903.9, 56, 112.2, 35.2, HudStyle.TEXT);
            CheckThrows(report, "person: status line null", () => hud.Build(2650, WIDTH, null));
            CheckThrows(report, "person: client width 0", () => hud.Build(2650, 0, RUNNING));
        }

        private static void CheckRefresh(Report report, Person person)
        {
            Hud hud = person.hud;
            HudFrame first = hud.Build(5000, WIDTH, RUNNING);
            int version = first.minimap.version;
            HudFrame second = hud.Build(5050, WIDTH, RUNNING);
            report.Check(second.minimap.version == version, "person: no refresh 50 ms later", "version " + version + " then " + second.minimap.version);
            HudFrame third = hud.Build(5100, WIDTH, RUNNING);
            report.Check(third.minimap.version == version + 1, "person: refresh 100 ms later", "version " + version + " then " + third.minimap.version);
            report.Check(ReferenceEquals(first, second) && ReferenceEquals(first, third), "person: Build returns the same frame", "");
        }

        private static void CheckEnd(Report report, Person person)
        {
            Hud hud = person.hud;
            report.Check(!hud.endShown, "person: no end screen before ShowEnd", "");
            MatchResult result = new MatchResult
            {
                seed = 4,
                ticks = 3000,
                winner = 0,
                reason = "elimination",
                finalHash = 0,
                players = new MatchPlayerSummary[]
                {
                    new MatchPlayerSummary { credits = 900, units = 5, structures = 2, defeated = false },
                    new MatchPlayerSummary { credits = 0, units = 0, structures = 0, defeated = true },
                },
            };
            hud.ShowEnd(result);
            HudFrame frame = hud.Build(6000, WIDTH, RUNNING);
            report.Check(hud.endShown, "person: end screen shown", "");
            CheckPointer(report, hud, 500, 500, true);
            // Card height 184 + 2 * 24 = 232 at 540 - 116 = 424; card left 960 - 180 = 780; title at (810, 446).
            CheckText(report, "person: end title", frame, "Victory", 810, 446, 300, 36, HudStyle.GOLD);
            // 3000 ticks = 100 s = 1:40; at 424 + 68.
            CheckText(report, "person: end time", frame, "Game time 1:40", 810, 492, 300, 16, HudStyle.DIM);
            // Table at 960 - 160 = 800; rows at 424 + 115 + 24 p; the name 10 in from the column edge.
            CheckText(report, "person: end viewer name", frame, "Blue (you)", 810, 539, 80, 24, HudStyle.ColorOf("#2f6fe4"));
            CheckText(report, "person: end other name", frame, "Red", 810, 563, 80, 24, HudStyle.ColorOf("#d8433a"));
            CheckText(report, "person: end units of the winner", frame, "5", 900, 539, 100, 24, HudStyle.TEXT);
            // Button 110 x 31 at 960 - 55 = 905, 424 + 232 - 53 = 603.
            CheckRegion(report, "person: play again button", hud.FindRegion("play-again"), 905, 603, 110, 31);
            // The backdrop covers the top bar: the speed button does not click.
            Click(hud, 1730, 27);
            report.Check(person.speedCalls.Count == 1, "person: the end screen blocks the top bar", "calls " + IntsText(person.speedCalls));
            Click(hud, 960, 618);
            report.Check(person.newMatches == 1, "person: play again calls newMatch once", "calls " + person.newMatches);
        }

        // --- Watch mode ----------------------------------------------------------------------------

        private static void CheckWatch(Report report, Start start)
        {
            MatchView view = ViewModule.CreateMatchView(1);
            view.Push(start.snapshot, 0);
            Sight sight = SightModule.CreateSight(start.mapSize, start.types, null);
            sight.Update(start.snapshot);
            List<int> speedCalls = new List<int>();
            FakeCamera camera = new FakeCamera();
            Hud hud = new Hud(new HudDeps
            {
                viewer = null,
                view = view,
                sight = sight,
                controller = null,
                camera = camera,
                map = start.render,
                nodes = start.nodes,
                unitTypes = start.types,
                maxUnitsPerPlayer = start.cap,
                speeds = ProtocolModule.SPEEDS,
                setSpeed = s => speedCalls.Add(s),
                setPaused = p => { },
                paused = () => false,
                frameRate = () => 59.5,
                newMatch = () => { },
            });
            HudFrame frame = hud.Build(0, WIDTH, RUNNING);
            // Player 0 from 21 to 393; player 1 from 393 + 18 = 411.
            CheckText(report, "watch: blue name", frame, "Blue", 21, 17, 40, 20, HudStyle.ColorOf("#2f6fe4"));
            CheckText(report, "watch: red name", frame, "Red", 411, 17, 40, 20, HudStyle.ColorOf("#d8433a"));
            // Player 0 structures value (the first text "1"): 21 + 52 + 118 + 88 + 76 + 6 = 361.
            CheckText(report, "watch: blue structures", frame, "1", 361, 17, 32, 20, HudStyle.TEXT_BRIGHT);
            // Speeds 1, 2, 4, 8, max left of the pause at 1757: max at 1757 - 4 - 41 = 1712, then 33 + 4 each.
            CheckRegion(report, "watch: max button", hud.FindRegion("speed:max"), 1712, 16, 41, 22);
            CheckRegion(report, "watch: speed 1 button", hud.FindRegion("speed:1"), 1564, 16, 33, 22);
            HudRegion max = hud.FindRegion("speed:max");
            report.Check(max != null && max.speed == ProtocolModule.SPEED_MAX && max.action == "speed", "watch: max button speed", max == null ? "none" : max.speed.ToString(CultureInfo.InvariantCulture));
            // Math.round(59.5) = 60.
            CheckText(report, "watch: fps value", frame, "60", 1867, 17, 32, 20, HudStyle.TEXT_BRIGHT);
            report.Check(hud.FindRegion("panel:command") == null, "watch: no command bar", "");
            CheckPointer(report, hud, 1500, 1000, false);
            report.Check(!hud.PressHotkey("A"), "watch: hotkeys do nothing", "");
            // Clicks on max: setSpeed(SPEED_MAX).
            Click(hud, 1730, 27);
            report.Check(speedCalls.Count == 1 && speedCalls[0] == ProtocolModule.SPEED_MAX, "watch: max click", "calls " + IntsText(speedCalls));
            // A right press on the minimap with no controller orders nothing; the camera does not move either.
            hud.PointerDown(MatchInput.RIGHT_BUTTON, 115, 965);
            hud.PointerUp(MatchInput.RIGHT_BUTTON, 115, 965);
            report.Check(camera.looks.Count == 0, "watch: right press on the minimap", "looks " + camera.looks.Count);
            // A left press on the minimap still moves the camera.
            hud.PointerDown(MatchInput.LEFT_BUTTON, 115, 965);
            hud.PointerUp(MatchInput.LEFT_BUTTON, 115, 965);
            CheckLook(report, "watch: left press on the minimap", camera, 1, 64, 64);
        }

        private static void CheckConstructor(Report report, Start start)
        {
            Person person = new Person(start);
            HudDeps noViewer = person.Deps();
            noViewer.viewer = null;
            CheckThrows(report, "constructor: a controller needs a viewer", () => new Hud(noViewer));
            HudDeps noSnapshot = person.Deps();
            noSnapshot.view = ViewModule.CreateMatchView(1);
            CheckThrows(report, "constructor: the view needs a snapshot", () => new Hud(noSnapshot));
            HudDeps badSpeed = person.Deps();
            badSpeed.speeds = new int[] { 1, 3 };
            CheckThrows(report, "constructor: unknown speed", () => new Hud(badSpeed));
            HudDeps noNewMatch = person.Deps();
            noNewMatch.newMatch = null;
            CheckThrows(report, "constructor: deps without newMatch", () => new Hud(noNewMatch));
        }

        // --- Set-up --------------------------------------------------------------------------------

        /// The start snapshot of spike-crossing with seed 4 and a flat map picture of the same size.
        private sealed class Start
        {
            public readonly UnitTypeDef[] types = Rts.Data.MatchDataModule.MATCH_UNIT_TYPES;
            public readonly int cap = Rts.Data.MatchDataModule.MATCH_START.maxUnitsPerPlayer;
            public readonly Snapshot snapshot;
            public readonly ResourceNode[] nodes;
            public readonly MapSize mapSize;
            public readonly MapRender render;

            public Start(string root)
            {
                string text = File.ReadAllText(Path.Combine(root, "maps", "spike-crossing", "map.json"), Encoding.UTF8);
                JsonValue json = JsonValue.Parse(text);
                MatchMap map = MapFileModule.ParseMapFile(json);
                SessionOptions options = new SessionOptions
                {
                    seed = 4,
                    map = map,
                    mapSources = MapFileModule.ReadMapSources(json),
                    humanPlayer = 0,
                    maxTicks = ProtocolModule.PLAY_MAX_TICKS,
                };
                Session session = SessionModule.CreateSession(options, CreateAi);
                snapshot = SnapshotModule.TakeSnapshot(session);
                nodes = map.resources;
                int width = map.map.width;
                int height = map.map.height;
                mapSize = new MapSize { width = width, height = height };
                // All grass at height 0, passable, no water: the minimap picture is not checked here.
                int tiles = width * height;
                byte[] blend = new byte[tiles * 4];
                byte[] passable = new byte[tiles];
                for (int t = 0; t < tiles; t++)
                {
                    blend[t * 4] = 255;
                    blend[t * 4 + 3] = 255;
                    passable[t] = 1;
                }
                render = new MapRender { width = width, height = height, heights = new byte[tiles], blend = blend, passable = passable, waterLevel = 0 };
            }

            private static AiPlayer CreateAi(AiOptions options)
            {
                return Rts.Ai.IndexModule.CreateAiPlayer(options);
            }
        }

        /// A person (viewer 0) with a real controller and recording delegates.
        private sealed class Person
        {
            public readonly Start start;
            public readonly MatchView view;
            public readonly Sight sight;
            public readonly Controller controller;
            public readonly FakeCamera camera = new FakeCamera();
            public readonly List<PlayerIntent> intents = new List<PlayerIntent>();
            public readonly List<int> speedCalls = new List<int>();
            public readonly List<bool> pauseCalls = new List<bool>();
            public bool isPaused;
            public int newMatches;
            public readonly Hud hud;

            public Person(Start start)
            {
                this.start = start;
                view = ViewModule.CreateMatchView(1);
                view.Push(start.snapshot, 0);
                sight = SightModule.CreateSight(start.mapSize, start.types, 0);
                sight.Update(start.snapshot);
                controller = ControllerModule.CreateController(new ControllerDeps
                {
                    viewer = 0,
                    view = view,
                    sight = sight,
                    unitTypes = start.types,
                    maxUnitsPerPlayer = start.cap,
                    map = start.mapSize,
                    send = intent => intents.Add(intent),
                    probe = (request, typeIndex, tileX, tileY) => { },
                    marker = (x, z, kind) => { },
                    notify = notice => { },
                });
                hud = new Hud(Deps());
            }

            public HudDeps Deps()
            {
                return new HudDeps
                {
                    viewer = 0,
                    view = view,
                    sight = sight,
                    controller = controller,
                    camera = camera,
                    map = start.render,
                    nodes = start.nodes,
                    unitTypes = start.types,
                    maxUnitsPerPlayer = start.cap,
                    speeds = new int[] { 1, 2, 4 },
                    setSpeed = s => speedCalls.Add(s),
                    setPaused = p =>
                    {
                        pauseCalls.Add(p);
                        isPaused = p;
                    },
                    paused = () => isPaused,
                    frameRate = () => 60,
                    newMatch = () => newMatches++,
                };
            }

            /// Box-selects the viewer's two harvesters.
            public void SelectHarvesters()
            {
                Snapshot snapshot = start.snapshot;
                List<int> rows = new List<int>();
                for (int row = 0; row < snapshot.count; row++)
                {
                    if (snapshot.owner[row] == 0 && start.types[snapshot.typeIndex[row]].id == "harvester") rows.Add(row);
                }
                if (rows.Count != 2) throw new InvalidOperationException("the start snapshot should hold two harvesters of player 0, got " + rows.Count);
                controller.BoxSelect(rows.ToArray(), false);
            }

            /// Leaves any mode, then drops the selection.
            public void Deselect()
            {
                if (controller.mode.kind != "idle") controller.Cancel();
                controller.Cancel();
            }
        }

        /// Records LookAt; fixed view corners inside the map.
        private sealed class FakeCamera : CameraControl
        {
            public readonly List<GroundPoint> looks = new List<GroundPoint>();
            private readonly GroundPoint centre = new GroundPoint { x = 64, z = 55 };
            private readonly GroundPoint[] corners =
            {
                new GroundPoint { x = 40, z = 70 },
                new GroundPoint { x = 90, z = 70 },
                new GroundPoint { x = 95, z = 40 },
                new GroundPoint { x = 35, z = 40 },
            };

            public void SetPan(double across, double ahead) { }
            public void Zoom(double pixels) { }
            public void LookAt(double x, double z) { looks.Add(new GroundPoint { x = x, z = z }); }
            public GroundPoint target { get { return centre; } }
            public GroundPoint[] ViewCorners() { return corners; }
            public void Update(double dtMs) { }
        }

        // --- Helpers -------------------------------------------------------------------------------

        private static void Click(Hud hud, double x, double y)
        {
            hud.PointerDown(MatchInput.LEFT_BUTTON, x, y);
            hud.PointerUp(MatchInput.LEFT_BUTTON, x, y);
        }

        private static bool Near(double a, double b)
        {
            return a >= b - EPSILON && a <= b + EPSILON;
        }

        private static string Real(double x)
        {
            return x.ToString("R", CultureInfo.InvariantCulture);
        }

        private static string BoxText(double x, double y, double width, double height)
        {
            return "(" + Real(x) + ", " + Real(y) + ", " + Real(width) + ", " + Real(height) + ")";
        }

        private static string IntsText(List<int> values)
        {
            StringBuilder text = new StringBuilder();
            for (int i = 0; i < values.Count; i++)
            {
                if (i > 0) text.Append(',');
                text.Append(values[i].ToString(CultureInfo.InvariantCulture));
            }
            return text.ToString();
        }

        private static void CheckNear(Report report, string name, double got, double expected)
        {
            report.Check(Near(got, expected), name, "got " + Real(got) + ", expected " + Real(expected));
        }

        private static void CheckColor(Report report, string name, uint got, uint expected)
        {
            report.Check(got == expected, name, "got 0x" + got.ToString("X8", CultureInfo.InvariantCulture) + ", expected 0x" + expected.ToString("X8", CultureInfo.InvariantCulture));
        }

        private static void CheckThrows(Report report, string name, Action action)
        {
            try
            {
                action();
                report.Fail(name, "no exception");
            }
            catch (SimException)
            {
                report.Pass();
            }
            catch (Exception e)
            {
                report.Fail(name, "not a SimException: " + e.GetType().Name + ": " + e.Message);
            }
        }

        private static void CheckPointer(Report report, Hud hud, double x, double y, bool expected)
        {
            bool got = hud.TakesPointer(x, y);
            report.Check(got == expected, "pointer at (" + Real(x) + ", " + Real(y) + ")", "got " + got + ", expected " + expected);
        }

        private static void CheckRegion(Report report, string name, HudRegion region, double x, double y, double width, double height)
        {
            if (region == null)
            {
                report.Fail(name, "no region");
                return;
            }
            bool ok = Near(region.x, x) && Near(region.y, y) && Near(region.width, width) && Near(region.height, height);
            report.Check(ok, name, "got " + BoxText(region.x, region.y, region.width, region.height) + ", expected " + BoxText(x, y, width, height));
        }

        private static void CheckButton(Report report, string name, HudRegion region, double x, double y, bool enabled)
        {
            CheckRegion(report, name, region, x, y, 92, 60);
            report.Check(region != null && region.enabled == enabled && region.action == "build", name + " state",
                region == null ? "no region" : "enabled " + region.enabled + ", action " + region.action);
        }

        private static void CheckItem(Report report, string name, HudItem item, double x, double y, double width, double height, uint color)
        {
            if (item == null)
            {
                report.Fail(name, "no item");
                return;
            }
            bool ok = Near(item.x, x) && Near(item.y, y) && Near(item.width, width) && Near(item.height, height) && item.color == color;
            report.Check(ok, name, "got " + BoxText(item.x, item.y, item.width, item.height) + " 0x" + item.color.ToString("X8", CultureInfo.InvariantCulture)
                + ", expected " + BoxText(x, y, width, height) + " 0x" + color.ToString("X8", CultureInfo.InvariantCulture));
        }

        private static void CheckText(Report report, string name, HudFrame frame, string text, double x, double y, double width, double height, uint color)
        {
            HudItem item = FindText(frame, text);
            if (item == null)
            {
                report.Fail(name, "no text item \"" + text + "\"");
                return;
            }
            CheckItem(report, name, item, x, y, width, height, color);
        }

        private static void CheckLook(Report report, string name, FakeCamera camera, int count, double x, double z)
        {
            GroundPoint last = camera.looks.Count == count ? camera.looks[count - 1] : null;
            report.Check(last != null && Near(last.x, x) && Near(last.z, z), name,
                last == null ? "looks " + camera.looks.Count : "LookAt(" + Real(last.x) + ", " + Real(last.z) + ")");
        }

        /// The first text item with this text.
        private static HudItem FindText(HudFrame frame, string text)
        {
            for (int i = 0; i < frame.count; i++)
            {
                HudItem item = frame.items[i];
                if (item.kind == HudItemKind.Text && item.text == text) return item;
            }
            return null;
        }

        /// The first rectangle with this colour.
        private static HudItem FindRect(HudFrame frame, uint color)
        {
            for (int i = 0; i < frame.count; i++)
            {
                HudItem item = frame.items[i];
                if (item.kind == HudItemKind.Rect && item.color == color) return item;
            }
            return null;
        }

        private static HudItem FindImage(HudFrame frame, string image)
        {
            for (int i = 0; i < frame.count; i++)
            {
                HudItem item = frame.items[i];
                if (item.kind == HudItemKind.Image && item.image == image) return item;
            }
            return null;
        }
    }
}
