// The test of the part "hud" (docs/unity/unity-layer.md, section 7.7): hand checks of Hud, HudFrame and HudStyle.
// The part has no oracle file: the layout has no TypeScript twin, and the cases of hud-text.ts belong to RunHudTextTest.
// Every expected value below was worked out by hand from the layout rules of the part; the comment next to a check
// shows the sum. The match is the start of spike-crossing with seed 4 (2500 credits, two harvesters, one headquarters).
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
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
        private const int BARRACKS = 1;   // type index of "usa_training_ground" in the match data (headquarters 0, factory 2)
        private const int HARVESTER = 3;  // type index of "usa_cargo_hauler" in the match data

        public static void Run(string root, Report report)
        {
            CheckStyle(report);
            CheckRegionEdges(report);
            Start start = new Start(root);
            CheckPerson(report, start);
            CheckWatch(report, start);
            CheckConstructor(report, start);
            CheckStructureSelection(report, start);
            CheckOneHarvester(report, start);
            CheckPlaceMode(report, start);
            CheckGridPressRules(report, start);
            CheckMinimapOffCentre(report, start);
            CheckStatusWrap(report, start);
            CheckEndResults(report, start);
            CheckWatchStats(report, start);
            CheckPower(report, start);
        }

        /// The power bar of milestone-1 slice 4: the USA grace timer, the tooltip list of what is switched off, and the
        /// minimap that goes off while the power is short or out. Snapshot.power: supply, demand, level, effective, grace
        /// ticks, speed, switched off, per player.
        private static void CheckPower(Report report, Start start)
        {
            int[] saved = start.snapshot.power;
            try
            {
                start.snapshot.power = new int[] { 30, 45, 1, 0, 451, 100, 0, 0, 0, 0, 0, 0, 100, 0 };
                Person grace = new Person(start);
                HudFrame frame = grace.hud.Build(0, WIDTH, RUNNING);
                report.Check(FindText(frame, "GRACE 16s") != null, "power: the grace timer shows its whole seconds", "no text GRACE 16s");
                report.Check(FindImage(frame, "minimap") != null && grace.hud.FindRegion("minimap") != null, "power: in grace the minimap stays on", "-");
                HudRegion panel = grace.hud.FindRegion("panel:power");
                report.Check(panel != null, "power: the bar takes the pointer", "no region panel:power");
                if (panel != null)
                {
                    grace.hud.TakesPointer(panel.x + panel.width / 2, panel.y + panel.height / 2);
                    grace.hud.Build(100, WIDTH, RUNNING);
                    frame = grace.hud.Build(400, WIDTH, RUNNING);
                    report.Check(FindText(frame, "Supply 30, demand 45") != null && FindText(frame, "Nothing is switched off") != null
                        && FindText(frame, "Grace: no penalty for 16 s more") != null, "power: the tooltip of a short grid in grace", "-");
                }

                start.snapshot.power = new int[] { 20, 50, 2, 2, 0, 60, 1, 0, 0, 0, 0, 0, 100, 0 };
                Person dark = new Person(start);
                frame = dark.hud.Build(0, WIDTH, RUNNING);
                report.Check(FindImage(frame, "minimap") == null && FindText(frame, "MINIMAP OFFLINE\nLOW POWER") != null && dark.hud.FindRegion("minimap") == null,
                    "power: in a blackout the minimap is off and takes no pointer", "-");
                panel = dark.hud.FindRegion("panel:power");
                if (panel != null)
                {
                    dark.hud.TakesPointer(panel.x + panel.width / 2, panel.y + panel.height / 2);
                    dark.hud.Build(100, WIDTH, RUNNING);
                    frame = dark.hud.Build(400, WIDTH, RUNNING);
                }
                report.Check(panel != null && FindText(frame, "POWER BLACKOUT") != null && FindText(frame, "Production speed 60%") != null
                    && FindText(frame, "Switched off:") != null && FindText(frame, "Powered defences") != null && FindText(frame, "Minimap") != null
                    && FindText(frame, "Superweapon countdown") != null, "power: the tooltip lists what a blackout switches off", "-");

                start.snapshot.power = new int[14];
                Person none = new Person(start);
                none.hud.Build(0, WIDTH, RUNNING);
                report.Check(none.hud.FindRegion("panel:power") == null && none.hud.FindRegion("minimap") != null, "power: 0 and 0 shows no bar", "-");
            }
            finally
            {
                start.snapshot.power = saved;
            }
        }

        // --- HudStyle ------------------------------------------------------------------------------

        private static void CheckStyle(Report report)
        {
            // clamp(120, min(W - 350, 302.4), 200): 1920 -> 200; 600 -> 250 -> 200; 470 -> 120; 400 -> 50 -> 120.
            CheckNear(report, "style: minimap size at 1920", HudStyle.MinimapSize(1920), 200);
            CheckNear(report, "style: minimap size at 600", HudStyle.MinimapSize(600), 200);
            CheckNear(report, "style: minimap size at 470", HudStyle.MinimapSize(470), 120);
            CheckNear(report, "style: minimap size at 400", HudStyle.MinimapSize(400), 120);
            // Between the bounds: 500 - 350 = 150.
            CheckNear(report, "style: minimap size at 500", HudStyle.MinimapSize(500), 150);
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
            // A half rounds up: alpha 10, (10 * 55 + 50) / 100 = 600 / 100 = 6.
            CheckColor(report, "style: fade rounds a half up", HudStyle.Fade(0x0000000A, 55), 0x00000006);
            // Just under a half rounds down: alpha 7, (7 * 7 + 50) / 100 = 99 / 100 = 0.
            CheckColor(report, "style: fade rounds under a half down", HudStyle.Fade(0x12345607, 7), 0x12345600);
            CheckColor(report, "style: fade 0 clears the alpha", HudStyle.Fade(0xFFFFFFFF, 0), 0xFFFFFF00);
            CheckThrows(report, "style: fade below 0", () => HudStyle.Fade(0xFFFFFFFF, -1));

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
            CheckButton(report, "person: headquarters button", hud.FindRegion("build:usa_headquarters"), 1617, 943, false);
            CheckButton(report, "person: barracks button", hud.FindRegion("build:usa_training_ground"), 1714, 943, true);
            CheckButton(report, "person: factory button", hud.FindRegion("build:usa_vehicle_plant"), 1811, 943, false);
            // Title at (1424 + 9 + 9, 943 + 8).
            CheckText(report, "person: selection title", frame, "Nothing selected", 1442, 951, 158, 17, HudStyle.TEXT_BRIGHT);
            // A disabled button fades: the label "Headquarters" has alpha (255 * 55 + 50) / 100 = 140.
            CheckText(report, "person: disabled label fades", frame, "Headquarters", 1624, 948, 64, 26, HudStyle.Fade(HudStyle.TEXT_BRIGHT, 55));

            // Status: 7 characters; text width 7 * 6.6 = 46.2, box 66.2 x (17.6 + 4) at 960 - 33.1 = 926.9, top 46 + 8.
            CheckItem(report, "person: status box", FindRect(frame, HudStyle.STATUS_BG), 926.9, 54, 66.2, 21.6, HudStyle.STATUS_BG);
            CheckText(report, "person: status text", frame, RUNNING, 936.9, 56, 46.2, 17.6, HudStyle.TEXT);

            // The top bar is the first panel: the fill, then the top, bottom, left and right borders of 1.
            CheckItem(report, "person: top bar fill", ItemAt(frame, 0), 8, 8, 1904, 38, HudStyle.PANEL_BG);
            CheckItem(report, "person: top bar top border", ItemAt(frame, 1), 8, 8, 1904, 1, HudStyle.PANEL_LINE);
            CheckItem(report, "person: top bar bottom border", ItemAt(frame, 2), 8, 45, 1904, 1, HudStyle.PANEL_LINE);
            CheckItem(report, "person: top bar left border", ItemAt(frame, 3), 8, 9, 1, 36, HudStyle.PANEL_LINE);
            CheckItem(report, "person: top bar right border", ItemAt(frame, 4), 1911, 9, 1, 36, HudStyle.PANEL_LINE);
            // The pressed speed 1 button: five panel items before its text, a blue border of 2 (sides 22 - 4 = 18 high).
            int speedOne = IndexOfText(frame, "1\u00D7");
            CheckItem(report, "person: pressed button fill", ItemAt(frame, speedOne - 5), 1646, 16, 33, 22, HudStyle.BUTTON_BG);
            CheckItem(report, "person: pressed button top border", ItemAt(frame, speedOne - 4), 1646, 16, 33, 2, HudStyle.BLUE);
            CheckItem(report, "person: pressed button bottom border", ItemAt(frame, speedOne - 3), 1646, 36, 33, 2, HudStyle.BLUE);
            CheckItem(report, "person: pressed button left border", ItemAt(frame, speedOne - 2), 1646, 18, 2, 18, HudStyle.BLUE);
            CheckItem(report, "person: pressed button right border", ItemAt(frame, speedOne - 1), 1677, 18, 2, 18, HudStyle.BLUE);
            int speedTwo = IndexOfText(frame, "2\u00D7");
            CheckItem(report, "person: button top border", ItemAt(frame, speedTwo - 4), 1683, 16, 33, 1, HudStyle.PANEL_LINE);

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
            CheckPointer(report, hud, 280, 230, false); // inside the drag box, right of the power panel (HudPowers.cs)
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
            // The limit is exactly 100 ms: 99 ms after the refresh at 5100 nothing, at 100 ms a refresh.
            hud.Build(5199, WIDTH, RUNNING);
            report.Check(third.minimap.version == version + 1, "person: no refresh 99 ms later", "version " + third.minimap.version);
            hud.Build(5200, WIDTH, RUNNING);
            report.Check(third.minimap.version == version + 2, "person: refresh again 100 ms later", "version " + third.minimap.version);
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

        // --- Layouts and actions past the start screen -------------------------------------------------

        /// The own headquarters selected: a train button, two panel lines, and two grid rows that set the height.
        private static void CheckStructureSelection(Report report, Start start)
        {
            Person person = new Person(start);
            Hud hud = person.hud;
            int[] headquarters = person.OwnRows("usa_headquarters");
            if (headquarters.Length != 1) throw new InvalidOperationException("the start snapshot should hold one headquarters of player 0, got " + headquarters.Length);
            person.controller.LeftClick(new Hit { kind = "entity", row = headquarters[0] }, false);
            HudFrame frame = hud.Build(0, WIDTH, RUNNING);

            // Entries: train harvester, then build headquarters, barracks, factory: 4 entries in 2 rows, 2 * 60 + 5 = 125.
            // Lines: health with a bar (16 + 6), the gap 4, the empty queue (16); idle, so no hint:
            // natural = 8 + 17 + 5 + 42 + 8 = 80. lineH = max(120, 80, 125) = 125, so the grid rows set the height.
            // Bar height 125 + 18 = 143: y0 = 1080 - 8 - 143 = 929; selection and grid top 929 + 9 = 938.
            CheckRegion(report, "structure: command bar height from two grid rows", hud.FindRegion("panel:command"), 1424, 929, 488, 143);
            HudRegion train = hud.FindRegion("train:usa_cargo_hauler");
            CheckRegion(report, "structure: train button first", train, 1617, 938, 92, 60);
            report.Check(train != null && train.action == "train" && train.typeId == "usa_cargo_hauler" && train.enabled, "structure: train button state",
                train == null ? "no region" : "action " + train.action + ", type " + train.typeId + ", enabled " + train.enabled);
            // The fourth entry starts the second row: 938 + 60 + 5 = 1003.
            CheckButton(report, "structure: factory button on the second row", hud.FindRegion("build:usa_vehicle_plant"), 1617, 1003, false);

            // Title at (1442, 938 + 8); lines from 938 + 8 + 17 + 5 = 968; the bar 16 + 2 below the line top.
            CheckText(report, "structure: title", frame, "Headquarters", 1442, 946, 158, 17, HudStyle.TEXT_BRIGHT);
            CheckText(report, "structure: health label", frame, "Health", 1442, 968, 158, 16, HudStyle.TEXT);
            CheckText(report, "structure: health value", frame, "3000 / 3000", 1442, 968, 158, 16, HudStyle.DIM);
            CheckItem(report, "structure: full health bar", FindRect(frame, HudStyle.GREEN), 1442, 986, 158, 4, HudStyle.GREEN);
            // The queue line follows after 16 + 6 + 4: 968 + 26 = 994.
            CheckText(report, "structure: queue label", frame, "Queue", 1442, 994, 158, 16, HudStyle.TEXT);
            CheckText(report, "structure: queue value", frame, "empty", 1442, 994, 158, 16, HudStyle.DIM);

            // A click on the train button (centre 1617 + 46, 938 + 30) queues a harvester at the headquarters.
            Click(hud, 1663, 968);
            PlayerIntent intent = person.intents.Count == 1 ? person.intents[0] : null;
            report.Check(intent != null && intent.type == "train" && intent.typeIndex == HARVESTER && intent.structure != null,
                "structure: train click sends a train intent",
                intent == null ? "intents " + person.intents.Count : intent.type + " type " + intent.typeIndex);
        }

        /// One harvester in attack-move mode: two lines with bars and the hint, so the selection panel sets the height.
        private static void CheckOneHarvester(Report report, Start start)
        {
            Person person = new Person(start);
            Hud hud = person.hud;
            person.controller.BoxSelect(new int[] { person.OwnRows("usa_cargo_hauler")[0] }, false);
            person.controller.StartAttackMove();
            HudFrame frame = hud.Build(0, WIDTH, RUNNING);

            // Lines: health (16 + 6), the gap 4, cargo (16 + 6) = 48; hint 5 + 72.
            // natural = 8 + 17 + 5 + 48 + 77 + 8 = 163 > 125 (two grid rows). Bar height 181: y0 = 1080 - 8 - 181 = 891, top 900.
            CheckRegion(report, "harvester: command bar height from the lines", hud.FindRegion("panel:command"), 1424, 891, 488, 181);
            CheckText(report, "harvester: title", frame, "Harvester", 1442, 908, 158, 17, HudStyle.TEXT_BRIGHT);
            CheckText(report, "harvester: health value", frame, "300 / 300", 1442, 930, 158, 16, HudStyle.DIM);
            CheckItem(report, "harvester: health bar", FindRect(frame, HudStyle.GREEN), 1442, 948, 158, 4, HudStyle.GREEN);
            // Cargo at 930 + 22 + 4 = 956; its bar at 956 + 18 = 974 is empty (0 of 250) and gold (progress).
            CheckText(report, "harvester: cargo label", frame, "Cargo", 1442, 956, 158, 16, HudStyle.TEXT);
            CheckText(report, "harvester: cargo value", frame, "0 / 250", 1442, 956, 158, 16, HudStyle.DIM);
            CheckItem(report, "harvester: empty cargo bar", FindRect(frame, HudStyle.GOLD), 1442, 974, 0, 4, HudStyle.GOLD);
            // The hint sits at the bottom: 900 + 163 - 8 - 72 = 983.
            CheckText(report, "harvester: attack move hint", frame, "Attack move: left click a target point. Right click or Esc cancels.",
                1442, 983, 158, 72, HudStyle.DIM);
        }

        /// Place mode for a barracks: the hint, the active button, and the items of a disabled button.
        private static void CheckPlaceMode(Report report, Start start)
        {
            Person person = new Person(start);
            Hud hud = person.hud;
            person.controller.StartPlacing(BARRACKS);
            HudFrame frame = hud.Build(0, WIDTH, RUNNING);

            // No lines; natural = 8 + 17 + 5 + 77 + 8 = 115 < 120: the bar keeps 138, grid top 943, hint at 943 + 120 - 80 = 983.
            CheckRegion(report, "place: command bar", hud.FindRegion("panel:command"), 1424, 934, 488, 138);
            CheckText(report, "place: hint", frame, "Place the Training Ground: left click to build, hold Shift to build more. Right click or Esc cancels.",
                1442, 983, 158, 72, HudStyle.DIM);

            // The active barracks button at (1714, 943): full colours and a blue border of 2.
            int barracks = IndexOfText(frame, "Training Ground");
            CheckItem(report, "place: active label", ItemAt(frame, barracks), 1721, 948, 64, 26, HudStyle.TEXT_BRIGHT);
            CheckItem(report, "place: active button fill", ItemAt(frame, barracks - 5), 1714, 943, 92, 60, HudStyle.BUTTON_BG);
            CheckItem(report, "place: active button top border", ItemAt(frame, barracks - 4), 1714, 943, 92, 2, HudStyle.BLUE);
            CheckItem(report, "place: active button right border", ItemAt(frame, barracks - 1), 1804, 945, 2, 56, HudStyle.BLUE);
            CheckText(report, "place: enabled detail", frame, "500 \u00B7 15 s", 1721, 974, 78, 13, HudStyle.GOLD);
            CheckText(report, "place: enabled hotkey", frame, "X", 1788, 947, 12, 11, HudStyle.DIM);

            // The disabled headquarters button at (1617, 943): every colour at alpha (255 * 55 + 50) / 100 = 140 = 0x8C,
            // the panel line at (23 * 55 + 50) / 100 = 13 = 0x0D.
            int headquarters = IndexOfText(frame, "Headquarters");
            CheckItem(report, "place: disabled button fill", ItemAt(frame, headquarters - 5), 1617, 943, 92, 60, 0x1F26318C);
            CheckItem(report, "place: disabled button top border", ItemAt(frame, headquarters - 4), 1617, 943, 92, 1, 0xFFFFFF0D);
            CheckText(report, "place: disabled detail", frame, "3000 \u00B7 60 s", 1624, 974, 78, 13, 0xF2C14E8C);
            CheckText(report, "place: disabled reason", frame, "Not enough credits", 1623, 987, 82, 12, 0xE08A7E8C);
            CheckText(report, "place: disabled hotkey", frame, "Z", 1691, 947, 12, 11, 0x8793A38C);
            CheckText(report, "place: reason of the third button", frame, "Needs Training Ground", 1817, 987, 82, 12, 0xE08A7E8C);
        }

        /// Only a left press inside the grid holds the grid; a press on the selection panel or a right press does not.
        private static void CheckGridPressRules(Report report, Start start)
        {
            Person person = new Person(start);
            Hud hud = person.hud;
            Controller controller = person.controller;
            hud.Build(0, WIDTH, RUNNING);
            // (1500, 1000) is on the selection panel (1433 to 1609), left of the grid at 1617.
            hud.PointerDown(MatchInput.LEFT_BUTTON, 1500, 1000);
            person.SelectHarvesters();
            bool pressed = hud.PressHotkey("A");
            report.Check(pressed && controller.mode.kind == "attackMove", "grid: a press on the selection panel does not hold the grid",
                pressed + " " + controller.mode.kind);
            hud.PointerUp(MatchInput.LEFT_BUTTON, 1500, 1000);
            person.Deselect();

            // A refresh shows the three build buttons again; a right press on the barracks button (1714 to 1806).
            hud.Build(100, WIDTH, RUNNING);
            hud.PointerDown(MatchInput.RIGHT_BUTTON, 1760, 973);
            person.SelectHarvesters();
            pressed = hud.PressHotkey("A");
            report.Check(pressed && controller.mode.kind == "attackMove", "grid: a right press does not hold the grid",
                pressed + " " + controller.mode.kind);
            hud.PointerUp(MatchInput.RIGHT_BUTTON, 1760, 973);
            controller.Cancel();

            // Idle with the two harvesters: 5 entries in 2 rows (125); one line with a bar and no hint:
            // natural = 8 + 17 + 5 + 22 + 8 = 60, so lineH = 125, y0 = 1080 - 8 - 143 = 929, grid top 938.
            // The stop button is the second entry: (1714, 938).
            hud.Build(200, WIDTH, RUNNING);
            CheckRegion(report, "grid: stop button second", hud.FindRegion("stop"), 1714, 938, 92, 60);
            Click(hud, 1760, 968);
            PlayerIntent intent = person.intents.Count == 1 ? person.intents[0] : null;
            report.Check(intent != null && intent.type == "stop" && intent.units.Length == 2, "grid: stop click sends a stop intent",
                intent == null ? "intents " + person.intents.Count : intent.type);
        }

        /// A point off the centre of the minimap tells x from z and the left edge from the top edge.
        private static void CheckMinimapOffCentre(Report report, Start start)
        {
            Person person = new Person(start);
            Hud hud = person.hud;
            hud.Build(0, WIDTH, RUNNING);
            // (65, 890) is 50 right of and 25 below the picture corner (15, 865), on a side of 200 for 128 tiles:
            // x = 50 / 200 * 128 = 32; z = (1 - 25 / 200) * 128 = 112 (the top of the picture is the largest z).
            hud.PointerDown(MatchInput.LEFT_BUTTON, 65, 890);
            hud.PointerUp(MatchInput.LEFT_BUTTON, 65, 890);
            CheckLook(report, "minimap: left press off the centre", person.camera, 1, 32, 112);
            // A right press orders a move there: floor(32 * 1024) = 32768, floor(112 * 1024) = 114688.
            person.SelectHarvesters();
            hud.PointerDown(MatchInput.RIGHT_BUTTON, 65, 890);
            hud.PointerUp(MatchInput.RIGHT_BUTTON, 65, 890);
            PlayerIntent intent = person.intents.Count == 1 ? person.intents[0] : null;
            report.Check(intent != null && intent.type == "move" && intent.x == 32768 && intent.y == 114688,
                "minimap: right press off the centre",
                intent == null ? "intents " + person.intents.Count : intent.type + " " + intent.x + " " + intent.y);
        }

        /// A paragraph longer than 90 % of the screen wraps; the longest paragraph may come first.
        private static void CheckStatusWrap(Report report, Start start)
        {
            Person person = new Person(start);
            string statusLine = new string('E', 300) + "\n" + RUNNING;
            HudFrame frame = person.hud.Build(0, WIDTH, statusLine);
            // 300 * 6.6 = 1980 > 0.9 * 1920 - 20 = 1708: text width 1708, box 1728 at 960 - 864 = 96.
            // Lines: ceil(1980 / 1708) = 2 for the long paragraph, 1 for RUNNING; height 3 * 17.6 + 4 = 56.8.
            CheckItem(report, "status: wrapped box", FindRect(frame, HudStyle.STATUS_BG), 96, 54, 1728, 56.8, HudStyle.STATUS_BG);
            CheckText(report, "status: wrapped text", frame, statusLine, 106, 56, 1708, 52.8, HudStyle.TEXT);
        }

        /// A defeat is red, a match with no winner keeps the bright text; the table shows each player's numbers.
        private static void CheckEndResults(Report report, Start start)
        {
            Person person = new Person(start);
            Hud hud = person.hud;
            hud.ShowEnd(new MatchResult
            {
                seed = 4,
                ticks = 5400,
                winner = 1,
                reason = "elimination",
                finalHash = 0,
                players = new MatchPlayerSummary[]
                {
                    new MatchPlayerSummary { credits = 0, units = 7, structures = 3, defeated = true },
                    new MatchPlayerSummary { credits = 900, units = 11, structures = 13, defeated = false },
                },
            });
            HudFrame frame = hud.Build(0, WIDTH, RUNNING);
            // The card of CheckEnd: top 424, title at (810, 446); head at 424 + 94 = 518; rows at 539 and 563.
            CheckText(report, "end: defeat title", frame, "Defeat", 810, 446, 300, 36, HudStyle.RED);
            // Columns: player 800 (100 wide), units 900 (100 wide), structures 1000 (120 wide).
            CheckText(report, "end: structures head", frame, "STRUCTURES LEFT", 1000, 518, 120, 21, HudStyle.DIM);
            CheckText(report, "end: units of the second player", frame, "11", 900, 563, 100, 24, HudStyle.TEXT);
            CheckText(report, "end: structures of the second player", frame, "13", 1000, 563, 120, 24, HudStyle.TEXT);

            hud.ShowEnd(new MatchResult
            {
                seed = 4,
                ticks = 5400,
                winner = null,
                reason = "time-limit",
                finalHash = 0,
                players = new MatchPlayerSummary[]
                {
                    new MatchPlayerSummary { credits = 0, units = 7, structures = 3, defeated = false },
                    new MatchPlayerSummary { credits = 900, units = 11, structures = 13, defeated = false },
                },
            });
            frame = hud.Build(100, WIDTH, RUNNING);
            CheckText(report, "end: time limit title", frame, "Time is up: no winner", 810, 446, 300, 36, HudStyle.TEXT_BRIGHT);
        }

        /// Watch mode with different credits per player: each player's stat shows that player's number.
        private static void CheckWatchStats(Report report, Start start)
        {
            Snapshot snapshot = CopyOf(start.snapshot);
            snapshot.credits = new int[] { start.snapshot.credits[0], 1234 };
            MatchView view = ViewModule.CreateMatchView(1);
            view.Push(snapshot, 0);
            Sight sight = SightModule.CreateSight(start.mapSize, start.types, null);
            sight.Update(snapshot);
            Hud hud = new Hud(new HudDeps
            {
                viewer = null,
                view = view,
                sight = sight,
                controller = null,
                camera = new FakeCamera(),
                map = start.render,
                nodes = start.nodes,
                unitTypes = start.types,
                maxUnitsPerPlayer = start.cap,
                speeds = ProtocolModule.SPEEDS,
                setSpeed = s => { },
                setPaused = p => { },
                paused = () => false,
                frameRate = () => 60,
                newMatch = () => { },
            });
            HudFrame frame = hud.Build(0, WIDTH, RUNNING);
            // Credits value of player 0: 21 + 40 + 12 + 52 + 6 = 131; of player 1: 411 + 40 + 12 + 52 + 6 = 521.
            CheckText(report, "watch: blue credits", frame, "2500", 131, 17, 48, 20, HudStyle.GOLD);
            CheckText(report, "watch: red credits", frame, "1234", 521, 17, 48, 20, HudStyle.GOLD);
        }

        /// A new Snapshot with the same field values (the arrays are shared).
        private static Snapshot CopyOf(Snapshot source)
        {
            Snapshot copy = new Snapshot();
            foreach (FieldInfo field in typeof(Snapshot).GetFields(BindingFlags.Public | BindingFlags.Instance))
            {
                field.SetValue(copy, field.GetValue(source));
            }
            return copy;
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
                    if (snapshot.owner[row] == 0 && start.types[snapshot.typeIndex[row]].id == "usa_cargo_hauler") rows.Add(row);
                }
                if (rows.Count != 2) throw new InvalidOperationException("the start snapshot should hold two harvesters of player 0, got " + rows.Count);
                controller.BoxSelect(rows.ToArray(), false);
            }

            /// The rows of the start snapshot that hold player 0's entities of this type.
            public int[] OwnRows(string typeId)
            {
                Snapshot snapshot = start.snapshot;
                List<int> rows = new List<int>();
                for (int row = 0; row < snapshot.count; row++)
                {
                    if (snapshot.owner[row] == 0 && start.types[snapshot.typeIndex[row]].id == typeId) rows.Add(row);
                }
                return rows.ToArray();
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

        /// The index of the first text item with this text, or -1.
        private static int IndexOfText(HudFrame frame, string text)
        {
            for (int i = 0; i < frame.count; i++)
            {
                HudItem item = frame.items[i];
                if (item.kind == HudItemKind.Text && item.text == text) return i;
            }
            return -1;
        }

        /// The item at this index of the frame, or null outside the items in use.
        private static HudItem ItemAt(HudFrame frame, int index)
        {
            return index >= 0 && index < frame.count ? frame.items[index] : null;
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
