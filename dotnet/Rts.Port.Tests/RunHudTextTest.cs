// The test of the part "hud-text" (docs/unity/unity-layer.md, section 7.7). HudTextModule and FogPixelsModule are
// compared with dotnet/oracle/run/hud-text.txt. HudMessages, MinimapRaster and the throws that only the C# has are
// checked by hand. The comment of each hand check shows how its expected values follow from the rules.
// The line formats are those of tools/port/run-oracles/hud-text.mjs; change both sides together.
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using Rts.Matches;
using Rts.Run;

namespace Rts.Port.Tests
{
    public static class RunHudTextTest
    {
        public static void Run(string root, Report report)
        {
            RunTestTools.CheckSections(root, "hud-text", report, Produce);
            Guard(report, "hud-text messages", () => CheckMessages(report));
            Guard(report, "hud-text throws", () => CheckThrows(report));
            Guard(report, "hud-text minimap base", () => CheckMinimapBase(report));
            Guard(report, "hud-text minimap fog", () => CheckMinimapFog(report));
            Guard(report, "hud-text minimap nodes and units", () => CheckMinimapNodesAndUnits(report));
            Guard(report, "hud-text minimap structure", () => CheckMinimapStructure(report));
            Guard(report, "hud-text minimap remembered", () => CheckMinimapRemembered(report));
            Guard(report, "hud-text minimap throws", () => CheckMinimapThrows(report));
        }

        // ---------------------------------------------------------------- oracle sections

        private static void Produce(OracleSection section, SectionOut t)
        {
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line)) throw new FormatException("hud-text: a line without a case: " + line);
                string input = Lines.InputOf(line);
                int space = input.IndexOf(' ');
                if (space < 0) throw new FormatException("hud-text: no input after the case word: " + input);
                string word = input.Substring(0, space);
                string rest = input.Substring(space + 1);
                switch (word)
                {
                    case "player": CasePlayer(t, input, rest); break;
                    case "notice": t.Case(input, () => HudTextModule.NoticeText(rest)); break;
                    case "percent": CasePercent(t, input, rest); break;
                    case "reason": CaseReason(t, input, rest); break;
                    case "entries": CaseEntries(t, input, rest); break;
                    case "panel": CasePanel(t, input, rest); break;
                    case "end": CaseEnd(t, input, rest); break;
                    case "title": t.Case(input, () => HudTextModule.EndTitle(rest)); break;
                    case "fog": CaseFog(t, input, rest); break;
                    default: throw new FormatException("hud-text: unknown case: " + input);
                }
            }
        }

        private static void CasePlayer(SectionOut t, string input, string rest)
        {
            int player = Lines.Int(rest);
            t.Case(input, () => HudTextModule.PlayerName(player) + "|" + HudTextModule.TeamColor(player) + "|" + HudTextModule.RememberedColor(player));
        }

        private static void CasePercent(SectionOut t, string input, string rest)
        {
            double fraction = Lines.Real(rest);
            t.Case(input, () => HudTextModule.PercentText(fraction));
        }

        private static void CaseReason(SectionOut t, string input, string rest)
        {
            ButtonState button = ParseButton(rest);
            t.Case(input, () => NullText(HudTextModule.ReasonText(button)));
        }

        /// "<kind>|<mode>|<train buttons>|<build buttons>".
        private static void CaseEntries(SectionOut t, string input, string rest)
        {
            string[] fields = Fields(rest, '|', 4);
            string kind = fields[0];
            Mode mode = ParseMode(fields[1]);
            List<ButtonState> train = ParseButtons(fields[2]);
            List<ButtonState> build = ParseButtons(fields[3]);
            t.Case(input, () => EntriesText(HudTextModule.CommandEntries(kind, mode, train, build)));
        }

        /// "<title>|<groups>|<single>|<queue>".
        private static void CasePanel(SectionOut t, string input, string rest)
        {
            string[] fields = Fields(rest, '|', 4);
            SelectionSummary summary = new SelectionSummary { title = fields[0], groups = ParseGroups(fields[1]), single = ParseSingle(fields[2]) };
            QueueView queue = ParseQueue(fields[3]);
            t.Case(input, () => PanelText(HudTextModule.PanelContent_(summary, queue)));
        }

        /// "<winner|null> <reason> <viewer|null>".
        private static void CaseEnd(SectionOut t, string input, string rest)
        {
            string[] words = Fields(rest, ' ', 3);
            MatchResult result = new MatchResult { winner = Lines.Viewer(words[0]), reason = words[1] };
            int? viewer = Lines.Viewer(words[2]);
            t.Case(input, () =>
            {
                string key = HudTextModule.EndResultKey(result, viewer);
                return key + "|" + HudTextModule.EndTitle(key);
            });
        }

        /// "width=<w> height=<h> tiles=<list> out=<bytes>".
        private static void CaseFog(SectionOut t, string input, string rest)
        {
            Dictionary<string, string> keys = Lines.Keys(rest.Split(' '), 0);
            int width = Lines.Int(keys["width"]);
            int height = Lines.Int(keys["height"]);
            byte[] tiles = Lines.Bytes(keys["tiles"]);
            int outLength = Lines.Int(keys["out"]);
            t.Case(input, () =>
            {
                byte[] out_ = new byte[outLength];
                FogPixelsModule.WriteFogPixels(tiles, width, height, out_);
                return Lines.NumberList(out_);
            });
        }

        // ---- parsers of the input parts

        private static string[] Fields(string text, char separator, int count)
        {
            string[] fields = text.Split(separator);
            if (fields.Length != count) throw new FormatException("hud-text: expected " + count + " fields separated by '" + separator + "' in: " + text);
            return fields;
        }

        /// typeIndex/id/label/cost/seconds/hotkey/enabled/reason/missing; reason "null"; missing "a+b" or "-".
        private static ButtonState ParseButton(string text)
        {
            string[] f = Fields(text, '/', 9);
            return new ButtonState
            {
                typeIndex = Lines.Int(f[0]),
                id = f[1],
                label = f[2],
                cost = Lines.Int(f[3]),
                seconds = Lines.Int(f[4]),
                hotkey = f[5],
                enabled = Lines.Bool(f[6]),
                reason = f[7] == "null" ? null : f[7],
                missing = f[8] == "-" ? new string[0] : f[8].Split('+'),
            };
        }

        private static List<ButtonState> ParseButtons(string text)
        {
            List<ButtonState> buttons = new List<ButtonState>();
            if (text == "-") return buttons;
            foreach (string part in text.Split(';')) buttons.Add(ParseButton(part));
            return buttons;
        }

        /// "idle", "attackMove" or "place:<typeIndex>" (the oracle's place mode has footprint 2, no tile, no refusal).
        private static Mode ParseMode(string text)
        {
            if (text == "idle" || text == "attackMove") return new Mode { kind = text };
            const string place = "place:";
            if (text.StartsWith(place, StringComparison.Ordinal))
            {
                return new Mode { kind = "place", typeIndex = Lines.Int(text.Substring(place.Length)), footprint = 2, tile = null, refusal = null };
            }
            throw new FormatException("hud-text: unknown mode: " + text);
        }

        /// typeIndex:label:count:hp:maxHp joined by ";", "-" when empty.
        private static List<SelectionGroup> ParseGroups(string text)
        {
            List<SelectionGroup> groups = new List<SelectionGroup>();
            if (text == "-") return groups;
            foreach (string part in text.Split(';'))
            {
                string[] f = Fields(part, ':', 5);
                groups.Add(new SelectionGroup { typeIndex = Lines.Int(f[0]), label = f[1], count = Lines.Int(f[2]), hp = Lines.Int(f[3]), maxHp = Lines.Int(f[4]) });
            }
            return groups;
        }

        /// "null" or hp:maxHp:cargo:construction; cargo "null" or carried+capacity; construction "null" or a real.
        private static SelectionSingle ParseSingle(string text)
        {
            if (text == "null") return null;
            string[] f = Fields(text, ':', 4);
            SelectionCargo cargo = null;
            if (f[2] != "null")
            {
                string[] c = Fields(f[2], '+', 2);
                cargo = new SelectionCargo { carried = Lines.Int(c[0]), capacity = Lines.Int(c[1]) };
            }
            double? construction = f[3] == "null" ? (double?)null : Lines.Real(f[3]);
            return new SelectionSingle { hp = Lines.Int(f[0]), maxHp = Lines.Int(f[1]), cargo = cargo, construction = construction };
        }

        /// "null" or entries/progress/waiting; entries typeIndex:label joined by ";", "-" when empty.
        private static QueueView ParseQueue(string text)
        {
            if (text == "null") return null;
            string[] f = Fields(text, '/', 3);
            List<QueueEntry> entries = new List<QueueEntry>();
            if (f[0] != "-")
            {
                foreach (string part in f[0].Split(';'))
                {
                    string[] e = Fields(part, ':', 2);
                    entries.Add(new QueueEntry { typeIndex = Lines.Int(e[0]), label = e[1] });
                }
            }
            return new QueueView { entries = entries, progress = Lines.Real(f[1]), waiting = Lines.Bool(f[2]) };
        }

        // ---- writers of the outputs

        private static string NullText(string text)
        {
            return text ?? "null";
        }

        /// key|action|typeId|label|detail|hotkey|enabled|reason|title|active joined by ";", "-" when empty.
        private static string EntriesText(List<GridEntry> entries)
        {
            List<string> items = new List<string>();
            foreach (GridEntry e in entries)
            {
                items.Add(string.Join("|", new string[]
                {
                    e.key, e.action, NullText(e.typeId), e.label, NullText(e.detail), NullText(e.hotkey), Lines.B(e.enabled),
                    NullText(e.reason), e.title, Lines.B(e.active),
                }));
            }
            return items.Count == 0 ? "-" : string.Join(";", items);
        }

        /// "title=<title> lines=<lines>"; a line is key|label|value|bar|barKind, lines joined by ";", "-" when empty.
        private static string PanelText(PanelContent content)
        {
            List<string> items = new List<string>();
            foreach (PanelLine l in content.lines)
            {
                string bar = l.bar.HasValue ? Lines.R(l.bar.Value) : "null";
                items.Add(l.key + "|" + l.label + "|" + l.value + "|" + bar + "|" + NullText(l.barKind));
            }
            return "title=" + content.title + " lines=" + (items.Count == 0 ? "-" : string.Join(";", items));
        }

        // ---------------------------------------------------------------- hand checks

        private static void Guard(Report report, string name, Action check)
        {
            try
            {
                check();
            }
            catch (Exception error)
            {
                report.Fail(name, "threw " + error.GetType().Name + ": " + error.Message);
            }
        }

        private static bool ThrowsSim(Action action)
        {
            try
            {
                action();
            }
            catch (SimException)
            {
                return true;
            }
            return false;
        }

        /// The rules of messages.ts: 2000 ms per notice; a repeat restarts the time and keeps the place.
        private static void CheckMessages(Report report)
        {
            HudMessages messages = new HudMessages();
            messages.Show("rejected", 0);
            messages.Expire(1999);
            report.Check(messages.count == 1 && messages.NoticeAt(0) == "rejected" && messages.TextAt(0) == "Order rejected",
                "hud-text messages: shown until 2000", "count " + messages.count);
            messages.Expire(2000);
            report.Check(messages.count == 0, "hud-text messages: gone at 2000", "count " + messages.count);

            messages = new HudMessages();
            messages.Show("rejected", 0);
            messages.Show("cannot-place", 500);
            messages.Show("rejected", 1500);
            messages.Expire(2100);
            report.Check(messages.count == 2 && messages.NoticeAt(0) == "rejected" && messages.NoticeAt(1) == "cannot-place"
                && messages.TextAt(1) == "Cannot build here",
                "hud-text messages: a repeat keeps its place", "count " + messages.count);
            messages.Expire(2500);
            report.Check(messages.count == 1 && messages.NoticeAt(0) == "rejected", "hud-text messages: the repeat ends at 3500", "count " + messages.count);
            messages.Expire(3500);
            report.Check(messages.count == 0, "hud-text messages: all gone at 3500", "count " + messages.count);

            report.Check(ThrowsSim(() => messages.Show("other", 0)) && messages.count == 0, "hud-text messages: an unknown notice throws", "count " + messages.count);
            report.Check(ThrowsSim(() => messages.Show("rejected", double.NaN)), "hud-text messages: a NaN time throws", "no throw");
            report.Check(ThrowsSim(() => messages.NoticeAt(0)), "hud-text messages: no entry 0", "no throw");
        }

        /// Inputs where the TS returns undefined or reads NaN; the C# throws. No real input reaches them.
        private static void CheckThrows(Report report)
        {
            report.Check(ThrowsSim(() => HudTextModule.NoticeText("other")), "hud-text: NoticeText of an unknown notice throws", "no throw");
            ButtonState odd = new ButtonState { typeIndex = 1, id = "barracks", label = "Barracks", cost = 500, seconds = 15, hotkey = "X", enabled = false, reason = "other", missing = new string[0] };
            report.Check(ThrowsSim(() => HudTextModule.ReasonText(odd)), "hud-text: ReasonText of an unknown reason throws", "no throw");
            foreach (string key in new string[] { "winner-x", "winner-", "winner--1", "other" })
            {
                report.Check(ThrowsSim(() => HudTextModule.EndTitle(key)), "hud-text: EndTitle(\"" + key + "\") throws", "no throw");
            }
            report.Check(HudTextModule.PercentText(-0.0) == "0%", "hud-text: PercentText(-0)", HudTextModule.PercentText(-0.0));
        }

        // ---- MinimapRaster on a 4 x 4 grass map, 8 pixels per side (2 pixels per tile)

        private const int SIDE = 8;
        // MinimapBase of a grass tile at height 0: GRASS of minimap-model.ts, (84, 124, 66).
        private static readonly int[] BASE = { 84, 124, 66 };
        // The outline over the base: (255 * 230 + v * 25 + 127) / 255 per channel.
        private static readonly int[] OUTLINE_ON_BASE = { 238, 242, 236 };
        // Explored fog (alpha 128) over the base: (v * 127 + 127) / 255 per channel.
        private static readonly int[] EXPLORED_ON_BASE = { 42, 62, 33 };
        private static readonly int[] BLACK = { 0, 0, 0 };
        private static readonly int[] BLUE = { 47, 111, 228 };      // #2f6fe4
        private static readonly int[] RED = { 216, 67, 58 };        // #d8433a
        private static readonly int[] DARK_RED = { 131, 41, 31 };   // #83291f
        private static readonly int[] GOLD = { 242, 193, 78 };      // #f2c14e

        private static MapRender GrassMap()
        {
            byte[] blend = new byte[16 * 4];
            for (int tile = 0; tile < 16; tile++)
            {
                blend[tile * 4] = 255;
                blend[tile * 4 + 3] = 255;
            }
            byte[] passable = new byte[16];
            for (int tile = 0; tile < 16; tile++) passable[tile] = 1;
            return new MapRender { width = 4, height = 4, heights = new byte[16], blend = blend, passable = passable, waterLevel = 0 };
        }

        /// Type 0: a unit with a sight of one tile. Type 1: a structure with a footprint of 2.
        private static UnitTypeDef[] Types()
        {
            return new UnitTypeDef[]
            {
                new UnitTypeDef { id = "unit", maxHp = 100, radius = 256, sight = 1024 },
                new UnitTypeDef { id = "depot", maxHp = 1000, radius = 1024, sight = 0, structure = new StructureDef { footprint = 2, dropOff = false, produces = new int[0] } },
            };
        }

        /// entities: { typeIndex, owner, x, y } in fixed point; two players.
        private static Snapshot MakeSnapshot(int[][] entities, int[] resourceAmount)
        {
            int count = entities.Length;
            Snapshot s = new Snapshot
            {
                tick = 0,
                over = false,
                count = count,
                id = new ushort[count],
                serial = new uint[count],
                typeIndex = new byte[count],
                owner = new byte[count],
                state = new byte[count],
                x = new int[count],
                y = new int[count],
                facing = new ushort[count],
                hp = new int[count],
                targetRow = new int[count],
                constructionLeft = new int[count],
                cargo = new int[count],
                queueLength = new byte[count],
                queueTypes = new byte[count * ConstantsModule.QUEUE_LIMIT],
                queueTicksLeft = new int[count],
                credits = new int[2],
                rejected = new int[2],
                defeated = new byte[2],
                resourceAmount = resourceAmount,
            };
            for (int row = 0; row < count; row++)
            {
                s.id[row] = (ushort)row;
                s.serial[row] = 1;
                s.typeIndex[row] = (byte)entities[row][0];
                s.owner[row] = (byte)entities[row][1];
                s.state[row] = (byte)ConstantsModule.STATE_IDLE;
                s.x[row] = entities[row][2];
                s.y[row] = entities[row][3];
                s.hp[row] = 100;
                s.targetRow[row] = -1;
            }
            return s;
        }

        private static Sight SightOf(int? viewer, Snapshot snapshot)
        {
            Sight sight = SightModule.CreateSight(new MapSize { width = 4, height = 4 }, Types(), viewer);
            sight.Update(snapshot);
            return sight;
        }

        /// Four equal view corners: the outline is one square of the line width (2.5 pixels) around that point.
        private static GroundPoint[] Corners(double x, double z)
        {
            GroundPoint[] corners = new GroundPoint[4];
            for (int i = 0; i < 4; i++) corners[i] = new GroundPoint { x = x, z = z };
            return corners;
        }

        private static ResourceNode[] TwoNodes()
        {
            return new ResourceNode[]
            {
                new ResourceNode { tileX = 3, tileY = 0, amount = 0 },
                new ResourceNode { tileX = 0, tileY = 3, amount = 50 },
            };
        }

        private static void CheckPixel(Report report, string name, MinimapRaster raster, int column, int row, int[] rgb)
        {
            int p = (row * raster.size + column) * 4;
            byte[] px = raster.pixels;
            bool ok = px[p] == rgb[0] && px[p + 1] == rgb[1] && px[p + 2] == rgb[2] && px[p + 3] == 255;
            report.Check(ok, "hud-text minimap " + name + ": pixel (" + column + ", " + row + ")",
                "expected " + rgb[0] + "," + rgb[1] + "," + rgb[2] + ",255, got " + px[p] + "," + px[p + 1] + "," + px[p + 2] + "," + px[p + 3]);
        }

        /// Spectator, no entity. Corners at world (2, 2) = pixel (4, 4): the outline covers columns and rows 3 and 4.
        private static void CheckMinimapBase(Report report)
        {
            MinimapRaster raster = new MinimapRaster(GrassMap(), new ResourceNode[0], Types());
            report.Check(raster.size == 0 && raster.pixels.Length == 0 && raster.version == 0, "hud-text minimap: empty before the first draw",
                "size " + raster.size + ", version " + raster.version);
            Snapshot empty = MakeSnapshot(new int[0][], new int[0]);
            Sight sight = SightOf(null, empty);
            raster.Draw(SIDE, empty, sight, Corners(2, 2));
            report.Check(raster.size == SIDE && raster.pixels.Length == SIDE * SIDE * 4 && raster.version == 1, "hud-text minimap base: size and version",
                "size " + raster.size + ", bytes " + raster.pixels.Length + ", version " + raster.version);
            CheckPixel(report, "base", raster, 0, 0, BASE);
            CheckPixel(report, "base", raster, 2, 2, BASE);
            CheckPixel(report, "base", raster, 5, 4, BASE);
            CheckPixel(report, "base", raster, 7, 7, BASE);
            CheckPixel(report, "base", raster, 3, 3, OUTLINE_ON_BASE);
            CheckPixel(report, "base", raster, 4, 4, OUTLINE_ON_BASE);
            CheckPixel(report, "base", raster, 3, 4, OUTLINE_ON_BASE);

            byte[] first = raster.pixels;
            raster.Draw(SIDE, empty, sight, Corners(2, 2));
            report.Check(raster.version == 2 && ReferenceEquals(first, raster.pixels), "hud-text minimap base: same size keeps the array",
                "version " + raster.version);
            CheckPixel(report, "base redraw", raster, 0, 0, BASE);
            raster.Draw(16, empty, sight, Corners(2, 2));
            report.Check(raster.version == 3 && raster.size == 16 && raster.pixels.Length == 16 * 16 * 4 && !ReferenceEquals(first, raster.pixels),
                "hud-text minimap base: a new size makes a new array", "size " + raster.size + ", version " + raster.version);
            CheckPixel(report, "base 16", raster, 0, 0, BASE);
            CheckPixel(report, "base 16", raster, 15, 15, BASE);
        }

        /// Viewer 0. Tiles of tileY 3 unseen (raster rows 0-1), tileY 2 explored (rows 2-3), the rest visible.
        /// Node (0, 3) lies under the fog and node (3, 0) has no credits: neither is drawn.
        /// Corners at world (4, 0) = pixel (8, 8): the outline covers pixel (7, 7) only.
        private static void CheckMinimapFog(Report report)
        {
            MinimapRaster raster = new MinimapRaster(GrassMap(), TwoNodes(), Types());
            Snapshot snapshot = MakeSnapshot(new int[0][], new int[] { 0, 50 });
            Sight sight = SightOf(0, snapshot);
            for (int tileY = 0; tileY < 4; tileY++)
            {
                for (int tileX = 0; tileX < 4; tileX++)
                {
                    int vision = tileY == 3 ? TypesModule.VISION_UNSEEN : tileY == 2 ? TypesModule.VISION_EXPLORED : TypesModule.VISION_VISIBLE;
                    sight.tiles[tileY * 4 + tileX] = (byte)vision;
                }
            }
            raster.Draw(SIDE, snapshot, sight, Corners(4, 0));
            CheckPixel(report, "fog", raster, 0, 0, BLACK);
            CheckPixel(report, "fog", raster, 1, 1, BLACK);
            CheckPixel(report, "fog", raster, 7, 1, BLACK);
            CheckPixel(report, "fog", raster, 0, 2, EXPLORED_ON_BASE);
            CheckPixel(report, "fog", raster, 5, 3, EXPLORED_ON_BASE);
            CheckPixel(report, "fog", raster, 0, 4, BASE);
            CheckPixel(report, "fog", raster, 0, 7, BASE);
            CheckPixel(report, "fog", raster, 6, 6, BASE);
            CheckPixel(report, "fog", raster, 7, 7, OUTLINE_ON_BASE);
        }

        /// Spectator. Node (0, 3) with 50 credits: centre pixel (1, 1), side Max(4, 2.4) = 4: columns and rows 0-2.
        /// Node (3, 0) has no credits. A unit of player 0 at world (1, 1): centre pixel (2, 6), side Max(4, 3.2) = 4:
        /// columns 0-3, rows 4-7. Corners at world (4, 4) = pixel (8, 0): the outline covers pixel (7, 0) only.
        private static void CheckMinimapNodesAndUnits(Report report)
        {
            MinimapRaster raster = new MinimapRaster(GrassMap(), TwoNodes(), Types());
            Snapshot snapshot = MakeSnapshot(new int[][] { new int[] { 0, 0, 1024, 1024 } }, new int[] { 0, 50 });
            Sight sight = SightOf(null, snapshot);
            raster.Draw(SIDE, snapshot, sight, Corners(4, 4));
            CheckPixel(report, "nodes", raster, 0, 0, GOLD);
            CheckPixel(report, "nodes", raster, 2, 2, GOLD);
            CheckPixel(report, "nodes", raster, 3, 3, BASE);
            CheckPixel(report, "nodes", raster, 0, 3, BASE);
            CheckPixel(report, "nodes", raster, 6, 6, BASE);
            CheckPixel(report, "units", raster, 0, 4, BLUE);
            CheckPixel(report, "units", raster, 3, 7, BLUE);
            CheckPixel(report, "units", raster, 4, 7, BASE);
            CheckPixel(report, "units", raster, 7, 0, OUTLINE_ON_BASE);
        }

        /// Spectator. A structure of player 1 with footprint 2 at tile (2, 2) (centre at fixed point 3072, 3072):
        /// columns 4-7, rows 0-3 in the team colour. Corners at world (0, 0) = pixel (0, 8): the outline covers pixel (0, 7).
        private static void CheckMinimapStructure(Report report)
        {
            MinimapRaster raster = new MinimapRaster(GrassMap(), new ResourceNode[0], Types());
            Snapshot snapshot = MakeSnapshot(new int[][] { new int[] { 1, 1, 3072, 3072 } }, new int[0]);
            Sight sight = SightOf(null, snapshot);
            raster.Draw(SIDE, snapshot, sight, Corners(0, 0));
            CheckPixel(report, "structure", raster, 4, 0, RED);
            CheckPixel(report, "structure", raster, 5, 2, RED);
            CheckPixel(report, "structure", raster, 7, 3, RED);
            CheckPixel(report, "structure", raster, 3, 0, BASE);
            CheckPixel(report, "structure", raster, 4, 4, BASE);
            CheckPixel(report, "structure", raster, 0, 7, OUTLINE_ON_BASE);
        }

        /// Viewer 0. Snapshot 1: the unit of player 0 stands on the structure of player 1 at tile (2, 2), so player 0
        /// sees it. Snapshot 2: the unit moved to world (0.5, 0.5) and sees tiles (0, 0), (1, 0), (0, 1); the structure
        /// is remembered (current false) in the darker colour, over explored tiles. Unit: centre pixel (1, 7), side 4:
        /// columns 0-2, rows 5-7. Corners at world (0, 4) = pixel (0, 0): the outline covers pixel (0, 0), which is
        /// unseen (black): (255 * 230 + 127) / 255 = 230.
        private static void CheckMinimapRemembered(Report report)
        {
            MinimapRaster raster = new MinimapRaster(GrassMap(), new ResourceNode[0], Types());
            Snapshot first = MakeSnapshot(new int[][] { new int[] { 0, 0, 3072, 3072 }, new int[] { 1, 1, 3072, 3072 } }, new int[0]);
            Snapshot second = MakeSnapshot(new int[][] { new int[] { 0, 0, 512, 512 }, new int[] { 1, 1, 3072, 3072 } }, new int[0]);
            Sight sight = SightOf(0, first);
            sight.Update(second);
            report.Check(sight.structures.Count == 1 && !sight.structures[0].current, "hud-text minimap remembered: the sight remembers the structure",
                sight.structures.Count + " structures");
            raster.Draw(SIDE, second, sight, Corners(0, 4));
            CheckPixel(report, "remembered", raster, 4, 0, DARK_RED);
            CheckPixel(report, "remembered", raster, 7, 3, DARK_RED);
            CheckPixel(report, "remembered", raster, 0, 7, BLUE);
            CheckPixel(report, "remembered", raster, 2, 5, BLUE);
            CheckPixel(report, "remembered", raster, 0, 4, BASE);
            CheckPixel(report, "remembered", raster, 2, 4, BLACK);
            CheckPixel(report, "remembered", raster, 5, 5, BLACK);
            CheckPixel(report, "remembered", raster, 0, 0, new int[] { 230, 230, 230 });
        }

        private static void CheckMinimapThrows(Report report)
        {
            MinimapRaster raster = new MinimapRaster(GrassMap(), new ResourceNode[0], Types());
            Snapshot empty = MakeSnapshot(new int[0][], new int[0]);
            Sight sight = SightOf(null, empty);
            Snapshot withAmount = MakeSnapshot(new int[0][], new int[] { 5 });
            report.Check(ThrowsSim(() => raster.Draw(SIDE, withAmount, sight, Corners(2, 2))), "hud-text minimap: resource amounts differ from the nodes", "no throw");
            GroundPoint[] three = new GroundPoint[] { new GroundPoint(), new GroundPoint(), new GroundPoint() };
            report.Check(ThrowsSim(() => raster.Draw(SIDE, empty, sight, three)), "hud-text minimap: 3 corners", "no throw");
            report.Check(ThrowsSim(() => raster.Draw(0, empty, sight, Corners(2, 2))), "hud-text minimap: size 0", "no throw");
            Snapshot oneUnit = MakeSnapshot(new int[][] { new int[] { 0, 0, 1024, 1024 } }, new int[0]);
            report.Check(ThrowsSim(() => raster.Draw(SIDE, oneUnit, sight, Corners(2, 2))), "hud-text minimap: a sight not updated with the snapshot", "no throw");
            report.Check(ThrowsSim(() => raster.Draw(SIDE, empty, sight, Corners(double.NaN, 2))), "hud-text minimap: a corner that is not finite", "no throw");
            report.Check(ThrowsSim(() => new MinimapRaster(new MapRender { width = 2, height = 2, heights = new byte[3], blend = new byte[16], passable = new byte[4] }, new ResourceNode[0], Types())),
                "hud-text minimap: a map whose arrays do not match its size", "no throw");
        }
    }
}
