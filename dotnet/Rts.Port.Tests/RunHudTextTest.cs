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
            Guard(report, "hud-text messages expire", () => CheckMessagesExpire(report));
            Guard(report, "hud-text minimap real map", () => CheckMinimapRealMap(report));
            Guard(report, "hud-text minimap tiles", () => CheckMinimapTiles(report));
            Guard(report, "hud-text minimap wide map", () => CheckMinimapWideMap(report));
            Guard(report, "hud-text minimap shapes", () => CheckMinimapShapes(report));
            Guard(report, "hud-text minimap node floor", () => CheckMinimapNodeFloor(report));
            Guard(report, "hud-text minimap hidden", () => CheckMinimapHidden(report));
            Guard(report, "hud-text minimap outline", () => CheckMinimapOutline(report));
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

        /// "idle", "attackMove", "patrol", "guard", "forceFire" or "place:<typeIndex>" (the oracle's place mode has footprint 2, no tile, no refusal).
        private static Mode ParseMode(string text)
        {
            if (text == "idle" || text == "attackMove" || text == "patrol" || text == "guard" || text == "forceFire") return new Mode { kind = text };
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
            // hp:maxHp:level:levelName:cargo:construction (level and its name new in slice 7).
            string[] f = Fields(text, ':', 6);
            SelectionCargo cargo = null;
            if (f[4] != "null")
            {
                string[] c = Fields(f[4], '+', 2);
                cargo = new SelectionCargo { carried = Lines.Int(c[0]), capacity = Lines.Int(c[1]) };
            }
            double? construction = f[5] == "null" ? (double?)null : Lines.Real(f[5]);
            return new SelectionSingle { hp = Lines.Int(f[0]), maxHp = Lines.Int(f[1]), level = Lines.Int(f[2]), levelName = f[3], cargo = cargo, construction = construction };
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
            return FlatMap(4, 4);
        }

        /// Grass at height 0 on every tile, every tile passable.
        private static MapRender FlatMap(int width, int height)
        {
            int tiles = width * height;
            byte[] blend = new byte[tiles * 4];
            for (int tile = 0; tile < tiles; tile++)
            {
                blend[tile * 4] = 255;
                blend[tile * 4 + 3] = 255;
            }
            byte[] passable = new byte[tiles];
            for (int tile = 0; tile < tiles; tile++) passable[tile] = 1;
            return new MapRender { width = width, height = height, heights = new byte[tiles], blend = blend, passable = passable, waterLevel = 0 };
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
                vision = new byte[0], // no sight of a viewer reads it here
                memory = new int[0],
                power = new int[2 * ProtocolModule.POWER_FIELDS],
                points = new int[0],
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
            sight.Update(Lines.SeeNow(snapshot, Types(), 4, 4));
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
            // Each draw starts again from the base picture: the outline blends once, not twice.
            CheckPixel(report, "base redraw", raster, 3, 3, OUTLINE_ON_BASE);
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
            // The vision of the simulation after the move: the tiles seen in snapshot 1 are remembered, and player 0
            // remembers the structure as it saw it.
            Lines.SeeNow(second, Types(), 4, 4);
            for (int t = 0; t < second.vision.Length; t++)
            {
                if (second.vision[t] == ConstantsModule.VISION_UNSEEN && first.vision[t] != ConstantsModule.VISION_UNSEEN) second.vision[t] = (byte)ConstantsModule.VISION_REMEMBERED;
            }
            second.memory = new int[] { 0, second.id[1], (int)second.serial[1], second.typeIndex[1], second.owner[1], second.x[1], second.y[1], second.hp[1], second.constructionLeft[1] };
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

        // ---- checks of the values that the first checks did not reach

        /// Several notices at once (messages.ts: one timer per notice). Two entries that end before the same time go in
        /// one Expire. When the first entry goes, the second moves to index 0 with its own text and its own end time.
        private static void CheckMessagesExpire(Report report)
        {
            HudMessages messages = new HudMessages();
            messages.Show("rejected", 0);
            messages.Show("cannot-place", 100);
            messages.Expire(5000);
            report.Check(messages.count == 0, "hud-text messages: one expire removes two entries", "count " + messages.count);

            messages.Show("rejected", 0);
            messages.Show("cannot-place", 1000);
            messages.Expire(2000);
            report.Check(messages.count == 1 && messages.NoticeAt(0) == "cannot-place" && messages.TextAt(0) == "Cannot build here",
                "hud-text messages: the second entry moves to index 0", "count " + messages.count);
            messages.Expire(2999);
            report.Check(messages.count == 1, "hud-text messages: the second entry shows until 1000 + 2000", "count " + messages.count);
            messages.Expire(3000);
            report.Check(messages.count == 0, "hud-text messages: the second entry is gone at 3000", "count " + messages.count);

            report.Check(ThrowsSim(() => messages.Show("rejected", double.PositiveInfinity)), "hud-text messages: an infinite time throws", "no throw");
            report.Check(ThrowsSim(() => messages.Expire(double.NegativeInfinity)), "hud-text messages: an expire at minus infinity throws", "no throw");
            report.Check(ThrowsSim(() => messages.Expire(double.NaN)), "hud-text messages: an expire at NaN throws", "no throw");
            report.Check(ThrowsSim(() => messages.TextAt(-1)), "hud-text messages: no entry -1", "no throw");
        }

        // MinimapBase colours of minimap-model.ts: a tile of pure dirt, of pure rock, and an impassable tile.
        private static readonly int[] DIRT_BASE = { 132, 106, 74 };
        private static readonly int[] ROCK_BASE = { 120, 118, 112 };
        private static readonly int[] IMPASSABLE_BASE = { 58, 58, 62 };

        /// Makes one tile of a FlatMap pure dirt (channel 1) or pure rock (channel 2).
        private static void SetBlend(MapRender map, int tileX, int tileY, int channel)
        {
            int tile = tileY * map.width + tileX;
            map.blend[tile * 4] = 0;
            map.blend[tile * 4 + channel] = 255;
        }

        /// Types() and type 2: a structure with a footprint of 1.
        private static UnitTypeDef[] TypesWithPost()
        {
            UnitTypeDef[] types = Types();
            return new UnitTypeDef[]
            {
                types[0],
                types[1],
                new UnitTypeDef { id = "post", maxHp = 500, radius = 512, sight = 0, structure = new StructureDef { footprint = 1, dropOff = false, produces = new int[0] } },
            };
        }

        private static Sight SightFor(MapRender map, UnitTypeDef[] types, int? viewer, Snapshot snapshot)
        {
            Sight sight = SightModule.CreateSight(new MapSize { width = map.width, height = map.height }, types, viewer);
            sight.Update(Lines.SeeNow(snapshot, types, map.width, map.height));
            return sight;
        }

        /// The map of maps/spike-crossing has 128 x 128 tiles. Hud draws the raster at round(S * 2) pixels, with S from
        /// 120 to 200 (HudStyle.MinimapSize; a client width of 550 or more gives 200), so 240 and 400 pixels are the two ends.
        /// Spectator. Units of player 0 at world (4, 12) and (8, 16), a unit of player 1 at (64, 64), a node at tile (40, 23).
        /// At 240: 1.875 pixels per tile; unit side Max(2 * 2, 1.6 * 1.875 = 3) = 4, the floor in client units.
        /// Unit (4, 12): centre (4 / 128 * 240, (1 - 12 / 128) * 240) = (7.5, 217.5); [5.5, 9.5) x [215.5, 219.5):
        /// columns 5-8, rows 215-218.
        /// At 400: 3.125 pixels per tile; unit side Max(4, 1.6 * 3.125 = 5) = 5, the size in tiles. Unit (8, 16): centre
        /// (25, 350); [22.5, 27.5) x [347.5, 352.5): columns 22-26, rows 347-351. Unit (64, 64): centre (200, 200), red.
        /// Node side Max(4, 1.2 * 3.125 = 3.75) = 4; centre (40.5 * 3.125, 400 - 23.5 * 3.125) = (126.5625, 326.5625);
        /// [124.5625, 128.5625) x [324.5625, 328.5625): columns 125-128, rows 325-328.
        /// The unit edges lie on pixel centres and the node edges 1/16 pixel past them, so a dot size that differs a
        /// little adds or drops a pixel. Corners at world (120, 120): far from the checked pixels.
        private static void CheckMinimapRealMap(Report report)
        {
            MapRender map = FlatMap(128, 128);
            ResourceNode[] nodes = { new ResourceNode { tileX = 40, tileY = 23, amount = 100 } };
            MinimapRaster raster = new MinimapRaster(map, nodes, Types());
            Snapshot snapshot = MakeSnapshot(new int[][]
            {
                new int[] { 0, 0, 4 * 1024, 12 * 1024 },
                new int[] { 0, 0, 8 * 1024, 16 * 1024 },
                new int[] { 0, 1, 64 * 1024, 64 * 1024 },
            }, new int[] { 100 });
            Sight sight = SightFor(map, Types(), null, snapshot);

            raster.Draw(240, snapshot, sight, Corners(120, 120));
            CheckPixel(report, "real 240 unit", raster, 5, 215, BLUE);
            CheckPixel(report, "real 240 unit", raster, 8, 218, BLUE);
            CheckPixel(report, "real 240 unit", raster, 4, 216, BASE);
            CheckPixel(report, "real 240 unit", raster, 9, 216, BASE);
            CheckPixel(report, "real 240 unit", raster, 6, 214, BASE);
            CheckPixel(report, "real 240 unit", raster, 6, 219, BASE);

            raster.Draw(400, snapshot, sight, Corners(120, 120));
            CheckPixel(report, "real 400 unit", raster, 22, 347, BLUE);
            CheckPixel(report, "real 400 unit", raster, 26, 351, BLUE);
            CheckPixel(report, "real 400 unit", raster, 21, 349, BASE);
            CheckPixel(report, "real 400 unit", raster, 27, 349, BASE);
            CheckPixel(report, "real 400 unit", raster, 24, 346, BASE);
            CheckPixel(report, "real 400 unit", raster, 24, 352, BASE);
            CheckPixel(report, "real 400 unit of player 1", raster, 199, 199, RED);
            CheckPixel(report, "real 400 node", raster, 125, 325, GOLD);
            CheckPixel(report, "real 400 node", raster, 128, 328, GOLD);
            CheckPixel(report, "real 400 node", raster, 124, 326, BASE);
            CheckPixel(report, "real 400 node", raster, 129, 326, BASE);
            CheckPixel(report, "real 400 node", raster, 126, 324, BASE);
            CheckPixel(report, "real 400 node", raster, 126, 329, BASE);
            CheckPixel(report, "real 400 base", raster, 0, 0, BASE);
            CheckPixel(report, "real 400 base", raster, 399, 399, BASE);
        }

        /// The 4 x 4 map at 6 pixels: 1.5 pixels per tile. Column c takes tile column Floor((c + 0.5) / 1.5): columns 0-5
        /// give tiles 0, 1, 1, 2, 3, 3. The centres 1.5 and 4.5 lie exactly on a tile edge and take the tile that starts
        /// there; the quotients are exact in binary. Without the + 0.5, columns 1 and 4 change. Rows give picture rows
        /// the same way, and picture row p is tileY 3 - p (+z up). Rock at tile (0, 3), dirt at tile (2, 2), impassable ground at
        /// tile (1, 0). Corners at world (4, 4) = pixel (6, 0): the outline covers pixel (5, 0) only, which is not checked.
        private static void CheckMinimapTiles(Report report)
        {
            MapRender map = FlatMap(4, 4);
            SetBlend(map, 0, 3, 2);
            SetBlend(map, 2, 2, 1);
            map.passable[1] = 0; // tile (1, 0)
            MinimapRaster raster = new MinimapRaster(map, new ResourceNode[0], Types());
            Snapshot empty = MakeSnapshot(new int[0][], new int[0]);
            raster.Draw(6, empty, SightFor(map, Types(), null, empty), Corners(4, 4));
            CheckPixel(report, "tiles", raster, 0, 0, ROCK_BASE);       // tile (0, 3)
            CheckPixel(report, "tiles", raster, 1, 0, BASE);            // tile (1, 3)
            CheckPixel(report, "tiles", raster, 0, 1, BASE);            // tile (0, 2)
            CheckPixel(report, "tiles", raster, 2, 1, BASE);            // tile (1, 2)
            CheckPixel(report, "tiles", raster, 3, 1, DIRT_BASE);       // tile (2, 2)
            CheckPixel(report, "tiles", raster, 3, 2, DIRT_BASE);       // tile (2, 2)
            CheckPixel(report, "tiles", raster, 4, 1, BASE);            // tile (3, 2)
            CheckPixel(report, "tiles", raster, 3, 3, BASE);            // tile (2, 1)
            CheckPixel(report, "tiles", raster, 1, 4, IMPASSABLE_BASE); // tile (1, 0)
            CheckPixel(report, "tiles", raster, 2, 5, IMPASSABLE_BASE); // tile (1, 0)
            CheckPixel(report, "tiles", raster, 0, 4, BASE);            // tile (0, 0)
            CheckPixel(report, "tiles", raster, 3, 4, BASE);            // tile (2, 0)
        }

        /// A map of 4 x 2 tiles at 8 pixels (MapLoaderModule accepts maps that are not square). minimap.ts draws the tile
        /// picture over the whole map rectangle (drawImage, line 220), so each axis has its own scale: 2 pixels per tile
        /// across, 4 pixels per tile down. Rock at tile (0, 1), the top-left tile: columns 0-1, rows 0-3.
        /// Pixel (1, 3) has its centre at world (0.75, (1 - 3.5 / 8) * 2 = 1.125): tile (0, 1), rock.
        /// Pixel (0, 4) has its centre at world z = (1 - 4.5 / 8) * 2 = 0.875: tile (0, 0), grass.
        /// Corners at world (4, 0) = pixel (8, 8): the outline covers pixel (7, 7) only.
        private static void CheckMinimapWideMap(Report report)
        {
            MapRender map = FlatMap(4, 2);
            SetBlend(map, 0, 1, 2);
            MinimapRaster raster = new MinimapRaster(map, new ResourceNode[0], Types());
            Snapshot empty = MakeSnapshot(new int[0][], new int[0]);
            raster.Draw(SIDE, empty, SightFor(map, Types(), null, empty), Corners(4, 0));
            CheckPixel(report, "wide", raster, 0, 0, ROCK_BASE);
            CheckPixel(report, "wide", raster, 1, 3, ROCK_BASE);
            CheckPixel(report, "wide", raster, 0, 4, BASE);
            CheckPixel(report, "wide", raster, 2, 1, BASE);
        }

        /// Spectator, an 8 x 8 map at 40 pixels: 5 pixels per tile.
        /// Node at tile (1, 1): side Max(4, 1.2 * 5 = 6) = 6, the size in tiles; centre (7.5, 32.5);
        /// [4.5, 10.5) x [29.5, 35.5): columns 4-9, rows 29-34. Both edges lie on pixel centres.
        /// Structure of player 0 with footprint 2 at tile (4, 5) (centre at fixed point 5120, 6144): from world (4, 7) =
        /// pixel (20, 5) to world (6, 5) = pixel (30, 15): columns 20-29, rows 5-14, blue. It does not touch the map edge.
        /// Structure of player 1 with footprint 1 at tile (1, 5) (centre at fixed point 1536, 5632): from pixel (5, 10)
        /// to (10, 15): columns 5-9, rows 10-14, red. It gets no unit dot: a dot of side 1.6 * 5 = 8 at its centre
        /// (7.5, 12.5) would cover columns 3-10 and rows 8-15.
        /// Corners at world (8, 0) = pixel (40, 40): the outline covers pixel (39, 39) only.
        private static void CheckMinimapShapes(Report report)
        {
            MapRender map = FlatMap(8, 8);
            ResourceNode[] nodes = { new ResourceNode { tileX = 1, tileY = 1, amount = 50 } };
            MinimapRaster raster = new MinimapRaster(map, nodes, TypesWithPost());
            Snapshot snapshot = MakeSnapshot(new int[][] { new int[] { 1, 0, 5120, 6144 }, new int[] { 2, 1, 1536, 5632 } }, new int[] { 50 });
            raster.Draw(40, snapshot, SightFor(map, TypesWithPost(), null, snapshot), Corners(8, 0));
            CheckPixel(report, "shapes node", raster, 4, 29, GOLD);
            CheckPixel(report, "shapes node", raster, 9, 34, GOLD);
            CheckPixel(report, "shapes node", raster, 3, 32, BASE);
            CheckPixel(report, "shapes node", raster, 10, 32, BASE);
            CheckPixel(report, "shapes node", raster, 7, 28, BASE);
            CheckPixel(report, "shapes node", raster, 7, 35, BASE);
            CheckPixel(report, "shapes structure", raster, 20, 5, BLUE);
            CheckPixel(report, "shapes structure", raster, 29, 14, BLUE);
            CheckPixel(report, "shapes structure", raster, 19, 10, BASE);
            CheckPixel(report, "shapes structure", raster, 30, 10, BASE);
            CheckPixel(report, "shapes structure", raster, 25, 4, BASE);
            CheckPixel(report, "shapes structure", raster, 25, 15, BASE);
            CheckPixel(report, "shapes post", raster, 5, 10, RED);
            CheckPixel(report, "shapes post", raster, 9, 14, RED);
            CheckPixel(report, "shapes post", raster, 4, 12, BASE);
            CheckPixel(report, "shapes post", raster, 10, 12, BASE);
            CheckPixel(report, "shapes post", raster, 7, 9, BASE);
            CheckPixel(report, "shapes post", raster, 7, 15, BASE);
        }

        /// Spectator, a 3 x 3 map at 9 pixels: 3 pixels per tile. Node at tile (1, 1): side Max(2 * 2, 1.2 * 3 = 3.6) = 4,
        /// the floor in client units; centre (4.5, 4.5); [2.5, 6.5): columns and rows 2-5. Both edges lie on pixel
        /// centres. Corners at world (3, 0) = pixel (9, 9): the outline covers pixel (8, 8) only.
        private static void CheckMinimapNodeFloor(Report report)
        {
            MapRender map = FlatMap(3, 3);
            ResourceNode[] nodes = { new ResourceNode { tileX = 1, tileY = 1, amount = 50 } };
            MinimapRaster raster = new MinimapRaster(map, nodes, Types());
            Snapshot snapshot = MakeSnapshot(new int[0][], new int[] { 50 });
            raster.Draw(9, snapshot, SightFor(map, Types(), null, snapshot), Corners(3, 0));
            CheckPixel(report, "node floor", raster, 2, 2, GOLD);
            CheckPixel(report, "node floor", raster, 5, 5, GOLD);
            CheckPixel(report, "node floor", raster, 1, 4, BASE);
            CheckPixel(report, "node floor", raster, 6, 4, BASE);
            CheckPixel(report, "node floor", raster, 4, 1, BASE);
            CheckPixel(report, "node floor", raster, 4, 6, BASE);
        }

        /// Viewer 0 on the 4 x 4 map at 8 pixels. The unit of player 0 at world (0.5, 0.5) sees tiles (0, 0), (1, 0) and
        /// (0, 1). The unit of player 1 at world (3.5, 3.5) stands on an unseen tile and attacks nobody: it is not drawn
        /// (its dot would cover columns 5-7, rows 0-2). The node at tile (3, 2) lies on an explored tile, so it is
        /// drawn: centre (7, 3), side 4, columns 5-7, rows 1-4. Pixel (6, 0) shows the unseen tile (3, 3): black.
        /// Corners at world (0, 0) = pixel (0, 8): the outline covers pixel (0, 7) only.
        private static void CheckMinimapHidden(Report report)
        {
            MapRender map = GrassMap();
            ResourceNode[] nodes = { new ResourceNode { tileX = 3, tileY = 2, amount = 50 } };
            MinimapRaster raster = new MinimapRaster(map, nodes, Types());
            Snapshot snapshot = MakeSnapshot(new int[][] { new int[] { 0, 0, 512, 512 }, new int[] { 0, 1, 3584, 3584 } }, new int[] { 50 });
            Sight sight = SightFor(map, Types(), 0, snapshot);
            report.Check(sight.drawn[0] == 1 && sight.drawn[1] == 0, "hud-text minimap hidden: the sight hides the unit of player 1",
                "drawn " + sight.drawn[0] + ", " + sight.drawn[1]);
            sight.tiles[2 * 4 + 3] = (byte)TypesModule.VISION_EXPLORED;
            raster.Draw(SIDE, snapshot, sight, Corners(0, 0));
            CheckPixel(report, "hidden", raster, 6, 0, BLACK);
            CheckPixel(report, "hidden", raster, 7, 0, BLACK);
            CheckPixel(report, "hidden", raster, 6, 1, GOLD);
            CheckPixel(report, "hidden", raster, 6, 3, GOLD);
        }

        /// Spectator, the 4 x 4 map. At 16 pixels (4 per tile) the corners (1, 1), (3, 1), (3, 3) and (1, 3) are the
        /// pixels (4, 12), (12, 12), (12, 4) and (4, 4). Each edge is a row of squares of side 2.5 around the line: the
        /// edge at x = 4 covers columns PixelStart(2.75) = 3 to PixelStart(5.25) - 1 = 4 and rows 3-12. The ring is
        /// columns and rows 3-12 without the inside 5-10. The edge from the last corner back to the first is the left one.
        /// A second draw with all corners at world (4, 0) = pixel (16, 16) covers pixel (15, 15) only: the ring is gone.
        /// At 8 pixels, all corners at world (1.875, 1.875) = pixel (3.75, 4.25): the square [2.5, 5) x [3, 5.5) covers
        /// columns 2-4 and rows 3-4. Its left edge and its lower edge lie on pixel centres, so a line width that differs
        /// a little adds or drops a pixel.
        private static void CheckMinimapOutline(Report report)
        {
            MinimapRaster raster = new MinimapRaster(GrassMap(), new ResourceNode[0], Types());
            Snapshot empty = MakeSnapshot(new int[0][], new int[0]);
            Sight sight = SightOf(null, empty);
            GroundPoint[] ring = new GroundPoint[]
            {
                new GroundPoint { x = 1, z = 1 },
                new GroundPoint { x = 3, z = 1 },
                new GroundPoint { x = 3, z = 3 },
                new GroundPoint { x = 1, z = 3 },
            };
            raster.Draw(16, empty, sight, ring);
            CheckPixel(report, "outline ring", raster, 3, 8, OUTLINE_ON_BASE);
            CheckPixel(report, "outline ring", raster, 4, 8, OUTLINE_ON_BASE);
            CheckPixel(report, "outline ring", raster, 8, 4, OUTLINE_ON_BASE);
            CheckPixel(report, "outline ring", raster, 8, 11, OUTLINE_ON_BASE);
            CheckPixel(report, "outline ring", raster, 11, 8, OUTLINE_ON_BASE);
            CheckPixel(report, "outline ring", raster, 12, 12, OUTLINE_ON_BASE);
            CheckPixel(report, "outline ring", raster, 2, 8, BASE);
            CheckPixel(report, "outline ring", raster, 5, 8, BASE);
            CheckPixel(report, "outline ring", raster, 8, 8, BASE);
            CheckPixel(report, "outline ring", raster, 10, 10, BASE);
            CheckPixel(report, "outline ring", raster, 8, 2, BASE);
            CheckPixel(report, "outline ring", raster, 8, 13, BASE);
            CheckPixel(report, "outline ring", raster, 13, 8, BASE);

            raster.Draw(16, empty, sight, Corners(4, 0));
            CheckPixel(report, "outline redraw", raster, 3, 8, BASE);
            CheckPixel(report, "outline redraw", raster, 12, 8, BASE);
            CheckPixel(report, "outline redraw", raster, 15, 15, OUTLINE_ON_BASE);

            raster.Draw(SIDE, empty, sight, Corners(1.875, 1.875));
            CheckPixel(report, "outline width", raster, 2, 3, OUTLINE_ON_BASE);
            CheckPixel(report, "outline width", raster, 4, 4, OUTLINE_ON_BASE);
            CheckPixel(report, "outline width", raster, 1, 3, BASE);
            CheckPixel(report, "outline width", raster, 5, 3, BASE);
            CheckPixel(report, "outline width", raster, 2, 2, BASE);
            CheckPixel(report, "outline width", raster, 2, 5, BASE);
        }
    }
}
