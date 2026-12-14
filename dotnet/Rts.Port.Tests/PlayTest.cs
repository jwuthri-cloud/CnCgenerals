// The differential test of the play layer (docs/unity/port-conventions.md, sections 9 and 12): the ported Rts.Play
// against the text that tools/port/write-play-oracles.mjs wrote to dotnet/oracle/play/. Keep the two files in step:
// every line format below has its twin in the Node program.
//
// An oracle file is a list of sections ("## <name>"). This test writes the same sections from the ported code and
// makes one check per section; on a difference it reports the first line that differs, with both texts. An
// exception in one section fails that section with its stack trace; the other sections still run.
// - session-watch.txt and session-scripted.txt: the test runs the two sessions of seed 4 itself. The scripted one
//   takes the intents of player 0 from the "intent" lines of its file, at the ticks written there.
// - The sections of the other files that are named after a session ("scripted ...", "watch ...") are computed from
//   the snapshots of those runs (one every 30 ticks and the last one).
// - Case lines "<input> => <output>": the test reads the input, runs the ported code and writes its own output.
//   Definition lines (snapshot, map, layout, json, controller) are inputs and are copied.
// - Numbers: integers in decimal; a real x as the integer floor(x * 1e6 + 0.5) (micro-units). picking.txt is
//   compared with a tolerance of 2 micro-units per number (its march depends on a square root of a sum); every
//   other file is compared byte for byte.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using Rts.Matches;
using Rts.Play;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class PlayTest
    {
        // The same numbers as tools/port/write-play-oracles.mjs.
        internal const int SEED = 4;
        internal const int WATCH_MAX_TICKS = 54000;
        internal const int SCRIPTED_TICKS = 3000;
        internal const int STORE_EVERY = 30;
        internal const int SAMPLE_EVERY = 150;
        private const long PICK_TOLERANCE = 2;

        private const string WATCH_FILE = "session-watch.txt";
        private const string SCRIPTED_FILE = "session-scripted.txt";

        private static readonly string[] FILES =
        {
            WATCH_FILE, SCRIPTED_FILE, "sight.txt", "hud-model.txt", "view.txt", "hit-test.txt", "controller.txt",
            "minimap.txt", "heightfield.txt", "picking.txt", "convert.txt", "pacer.txt", "probe-gate.txt", "replay.txt",
        };

        public static void Run(string root, Report report)
        {
            string folder = Path.Combine(root, "dotnet", "oracle", "play");
            PlayWorld world = new PlayWorld(root);
            ExceptionLog exceptions = new ExceptionLog();

            Dictionary<string, OracleText> oracles = new Dictionary<string, OracleText>();
            foreach (string file in FILES)
            {
                string path = Path.Combine(folder, file);
                if (!File.Exists(path))
                {
                    report.Fail(file, "no oracle file " + path + "; run node tools/port/write-play-oracles.mjs");
                    continue;
                }
                oracles[file] = OracleText.Read(path);
            }

            // The sessions run first: the sections of the other files that are named after a session use their snapshots.
            SessionRun watch = oracles.ContainsKey(WATCH_FILE) ? SessionRunner.Run(world, false, oracles[WATCH_FILE]) : SessionRunner.Missing(false);
            SessionRun scripted = oracles.ContainsKey(SCRIPTED_FILE) ? SessionRunner.Run(world, true, oracles[SCRIPTED_FILE]) : SessionRunner.Missing(true);
            report.Note("watch session: " + watch.Describe() + "; scripted session: " + scripted.Describe());

            foreach (string file in FILES)
            {
                OracleText oracle;
                if (!oracles.TryGetValue(file, out oracle)) continue;
                ProducedText produced;
                if (file == WATCH_FILE) produced = watch.text;
                else if (file == SCRIPTED_FILE) produced = scripted.text;
                else produced = Produce(file, oracle, world, watch, scripted);
                Compare(report, file, oracle, produced, file == "picking.txt", exceptions);
            }
        }

        /// One produced section per oracle section, in the same order; an exception fails only its section.
        private static ProducedText Produce(string file, OracleText oracle, PlayWorld world, SessionRun watch, SessionRun scripted)
        {
            ProducedText produced = new ProducedText();
            foreach (OracleSection section in oracle.sections)
            {
                SectionOut output = produced.Section(section.header);
                try
                {
                    switch (file)
                    {
                        case "sight.txt": SightCases.Produce(section, output, world, watch, scripted); break;
                        case "hud-model.txt": HudCases.Produce(section, output, world, watch, scripted); break;
                        case "view.txt": ViewCases.Produce(section, output, world, scripted); break;
                        case "hit-test.txt": HitCases.Produce(section, output, world, watch, scripted); break;
                        case "controller.txt": ControllerCases.Produce(section, output, world); break;
                        case "minimap.txt": SmallCases.MinimapCases(section, output); break;
                        case "heightfield.txt": SmallCases.HeightfieldCases(section, output); break;
                        case "picking.txt": SmallCases.PickingCases(section, output); break;
                        case "convert.txt": SmallCases.ConvertCases(section, output); break;
                        case "pacer.txt": SmallCases.PacerCases(section, output); break;
                        case "probe-gate.txt": SmallCases.ProbeGateCases(section, output); break;
                        case "replay.txt": ReplayCases.Produce(section, output, world); break;
                        default: throw new InvalidOperationException("no producer for " + file);
                    }
                }
                catch (Exception error)
                {
                    output.fault = error;
                }
            }
            return produced;
        }

        /// One check per oracle section: the first line that differs, with both texts. `tolerant` lets integers
        /// differ by PICK_TOLERANCE micro-units. Internal: RunTestTools.cs uses it for the oracles of Rts.Run.
        internal static void Compare(Report report, string file, OracleText oracle, ProducedText produced, bool tolerant, ExceptionLog exceptions)
        {
            int count = Math.Max(oracle.sections.Count, produced.sections.Count);
            for (int i = 0; i < count; i++)
            {
                OracleSection expected = i < oracle.sections.Count ? oracle.sections[i] : null;
                SectionOut actual = i < produced.sections.Count ? produced.sections[i] : null;
                string name = file + " / " + (expected != null ? expected.header : actual.header);
                if (expected == null)
                {
                    report.Fail(name, "the C# test wrote a section that the oracle does not have");
                    continue;
                }
                if (actual == null)
                {
                    string why = produced.fault == null ? "" : "; the run stopped with " + exceptions.Describe(produced.fault);
                    report.Fail(name, "the C# test wrote no such section (it wrote " + produced.sections.Count + " sections)" + why);
                    continue;
                }
                if (actual.header != expected.header)
                {
                    report.Fail(name, "section " + (i + 1) + " is \"" + actual.header + "\" in the C# text");
                    continue;
                }
                int k = FirstDifference(actual.lines, expected.lines, tolerant);
                if (k < 0 && actual.fault == null)
                {
                    report.Pass();
                    continue;
                }
                StringBuilder detail = new StringBuilder();
                if (k < 0)
                {
                    detail.Append("the lines are the same, but the section stopped");
                }
                else if (k >= actual.lines.Count)
                {
                    detail.Append("the C# section ends before line ").Append(k + 1).Append(", expected: ").Append(Excerpt(expected.lines[k], 0));
                }
                else if (k >= expected.lines.Count)
                {
                    detail.Append("the C# section has more lines than the oracle; line ").Append(k + 1).Append(": ").Append(Excerpt(actual.lines[k], 0));
                }
                else
                {
                    int at = FirstDifferentChar(actual.lines[k], expected.lines[k]);
                    detail.Append("line ").Append(k + 1).Append(" differs at character ").Append(at + 1)
                        .Append("\n    got      ").Append(Excerpt(actual.lines[k], at))
                        .Append("\n    expected ").Append(Excerpt(expected.lines[k], at));
                }
                Exception lineError;
                if (k >= 0 && actual.errors.TryGetValue(k, out lineError)) detail.Append("\n    the case threw: ").Append(exceptions.Describe(lineError));
                if (actual.fault != null) detail.Append("\n    the section stopped with: ").Append(exceptions.Describe(actual.fault));
                report.Fail(name, detail.ToString());
            }
        }

        /// The index of the first line that differs (also where one list ends first), or -1.
        private static int FirstDifference(List<string> actual, List<string> expected, bool tolerant)
        {
            int count = Math.Min(actual.Count, expected.Count);
            for (int k = 0; k < count; k++)
            {
                if (actual[k] == expected[k]) continue;
                if (tolerant && NearlySame(actual[k], expected[k])) continue;
                return k;
            }
            return actual.Count == expected.Count ? -1 : count;
        }

        /// Same words, except integers that differ by at most PICK_TOLERANCE micro-units.
        private static bool NearlySame(string a, string b)
        {
            string[] left = a.Split(' ');
            string[] right = b.Split(' ');
            if (left.Length != right.Length) return false;
            for (int i = 0; i < left.Length; i++)
            {
                if (left[i] == right[i]) continue;
                long x;
                long y;
                if (!long.TryParse(left[i], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out x)) return false;
                if (!long.TryParse(right[i], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out y)) return false;
                if (Math.Abs(x - y) > PICK_TOLERANCE) return false;
            }
            return true;
        }

        private static int FirstDifferentChar(string a, string b)
        {
            int count = Math.Min(a.Length, b.Length);
            for (int i = 0; i < count; i++)
            {
                if (a[i] != b[i]) return i;
            }
            return count;
        }

        /// At most 300 characters of a line, from a little before `at`.
        private static string Excerpt(string line, int at)
        {
            int start = Math.Max(0, at - 80);
            int length = Math.Min(300, line.Length - start);
            string text = line.Substring(start, length);
            return (start > 0 ? "..." : "") + text + (start + length < line.Length ? "..." : "");
        }
    }

    // ---------------------------------------------------------------- oracle and produced text

    internal sealed class OracleSection
    {
        public string header; // without "## "
        public readonly List<string> lines = new List<string>();
    }

    internal sealed class OracleText
    {
        public readonly List<OracleSection> sections = new List<OracleSection>();

        public static OracleText Read(string path)
        {
            OracleText text = new OracleText();
            OracleSection current = null;
            foreach (string line in TraceTools.ReadLines(path))
            {
                if (line.StartsWith("## ", StringComparison.Ordinal))
                {
                    current = new OracleSection { header = line.Substring(3) };
                    text.sections.Add(current);
                    continue;
                }
                if (current == null) throw new InvalidOperationException(path + ": a line comes before the first section");
                current.lines.Add(line);
            }
            return text;
        }

        /// The input parts of the lines "intent <tick> ... => ..." of every section, by tick, in file order.
        public Dictionary<int, List<string>> Intents()
        {
            Dictionary<int, List<string>> intents = new Dictionary<int, List<string>>();
            foreach (OracleSection section in sections)
            {
                foreach (string line in section.lines)
                {
                    if (!line.StartsWith("intent ", StringComparison.Ordinal)) continue;
                    string input = Lines.InputOf(line);
                    int tick = Lines.Int(input.Split(' ')[1]);
                    List<string> list;
                    if (!intents.TryGetValue(tick, out list))
                    {
                        list = new List<string>();
                        intents[tick] = list;
                    }
                    list.Add(input);
                }
            }
            return intents;
        }
    }

    internal sealed class SectionOut
    {
        public readonly string header;
        public readonly List<string> lines = new List<string>();
        /// Line index -> the exception of a case that gave "throws", to show when that line differs.
        public readonly Dictionary<int, Exception> errors = new Dictionary<int, Exception>();
        /// The exception that stopped the section, or null.
        public Exception fault;

        public SectionOut(string header)
        {
            this.header = header;
        }

        public void Line(string text)
        {
            lines.Add(text);
        }

        /// "<input> => <output>", or "<input> => throws".
        public void Case(string input, Func<string> compute)
        {
            string output;
            try
            {
                output = compute();
            }
            catch (Exception error) when (!IsHarnessError(error))
            {
                errors[lines.Count] = error;
                output = "throws";
            }
            lines.Add(input + " => " + output);
        }

        /// A FormatException comes from the parsers of this test (Lines), never from Rts.Core: it stops the section
        /// instead of passing for a "throws" of the oracle.
        public static bool IsHarnessError(Exception error)
        {
            return error is FormatException;
        }
    }

    internal sealed class ProducedText
    {
        public readonly List<SectionOut> sections = new List<SectionOut>();
        /// The exception that stopped a run that writes many sections (a session), or null.
        public Exception fault;

        public SectionOut Section(string header)
        {
            SectionOut section = new SectionOut(header);
            sections.Add(section);
            return section;
        }
    }

    /// The map of the two sessions and the match data, shared by every section.
    internal sealed class PlayWorld
    {
        public readonly MatchMap map;
        public readonly Dictionary<string, string> mapSources;
        public readonly MapSize mapSize;
        public readonly UnitTypeDef[] types = Rts.Data.MatchDataModule.MATCH_UNIT_TYPES;
        public readonly int cap = Rts.Data.MatchDataModule.MATCH_START.maxUnitsPerPlayer;
        public readonly int HQ = Rts.Data.MatchDataModule.MatchTypeIndex("usa_headquarters");
        public readonly int BARRACKS = Rts.Data.MatchDataModule.MatchTypeIndex("usa_training_ground");
        public readonly int TANK = Rts.Data.MatchDataModule.MatchTypeIndex("usa_strike_tank");

        public PlayWorld(string root)
        {
            // TS: JSON.parse(readFileSync('maps/spike-crossing/map.json')), parseMapFile and readMapSources once.
            string text = File.ReadAllText(Path.Combine(root, "maps", "spike-crossing", "map.json"), Encoding.UTF8);
            JsonValue json = JsonValue.Parse(text);
            map = MapFileModule.ParseMapFile(json);
            mapSources = MapFileModule.ReadMapSources(json);
            mapSize = new MapSize { width = map.map.width, height = map.map.height };
        }

        public static AiPlayer CreateAi(AiOptions options)
        {
            return Rts.Ai.IndexModule.CreateAiPlayer(options);
        }

        /// The match types, or a variant in which the tank also needs a barracks (test/play-hud-model.test.ts).
        public UnitTypeDef[] TypesOf(string name)
        {
            if (name == "match") return types;
            if (name != "tank-needs-barracks") throw new InvalidOperationException("unknown types " + name);
            UnitTypeDef[] copy = new UnitTypeDef[types.Length];
            for (int i = 0; i < types.Length; i++) copy[i] = types[i];
            UnitTypeDef tank = types[TANK];
            copy[TANK] = new UnitTypeDef
            {
                id = tank.id,
                armorClass = tank.armorClass,
                maxHp = tank.maxHp,
                radius = tank.radius,
                speed = tank.speed,
                sight = tank.sight,
                weapon = tank.weapon,
                structure = tank.structure,
                harvester = tank.harvester,
                build = new BuildDef { cost = tank.build.cost, ticks = tank.build.ticks, requires = new[] { BARRACKS } },
            };
            return copy;
        }
    }

    // ---------------------------------------------------------------- text formats (twins of the Node program)

    internal static class Lines
    {
        public static string N(long value)
        {
            return value.ToString(CultureInfo.InvariantCulture);
        }

        /// A real number as micro-units: Math.floor(x * 1e6 + 0.5).
        public static string R(double x)
        {
            if (double.IsNaN(x)) return "NaN";
            if (double.IsPositiveInfinity(x)) return "Infinity";
            if (double.IsNegativeInfinity(x)) return "-Infinity";
            return N((long)Math.Floor(x * 1000000 + 0.5));
        }

        public static string B(bool value)
        {
            return value ? "true" : "false";
        }

        public static string Join(List<string> items)
        {
            return items.Count == 0 ? "-" : string.Join(",", items);
        }

        public static string NumberList(IList<int> values)
        {
            List<string> items = new List<string>();
            foreach (int value in values) items.Add(N(value));
            return Join(items);
        }

        public static string NumberList(IList<uint> values)
        {
            List<string> items = new List<string>();
            foreach (uint value in values) items.Add(N(value));
            return Join(items);
        }

        public static string NumberList(IList<byte> values)
        {
            List<string> items = new List<string>();
            foreach (byte value in values) items.Add(N(value));
            return Join(items);
        }

        public static string NumberList(IList<ushort> values)
        {
            List<string> items = new List<string>();
            foreach (ushort value in values) items.Add(N(value));
            return Join(items);
        }

        public static string RealList(IList<double> values)
        {
            List<string> items = new List<string>();
            foreach (double value in values) items.Add(R(value));
            return Join(items);
        }

        /// TS: list(Float32Array, R): each float read as a double.
        public static string RealList(float[] values)
        {
            List<string> items = new List<string>();
            foreach (float value in values) items.Add(R((double)value));
            return Join(items);
        }

        /// A hand-made snapshot without vision gets what its entities see now, by the rule of the simulation's
        /// VisionModule (units and complete structures; a structure sees from its edge): the default vision of
        /// makeSnapshot in test/helpers/snapshots.ts. A snapshot that has vision is left as it is. Returns `s`.
        public static Snapshot SeeNow(Snapshot s, UnitTypeDef[] types, int width, int height)
        {
            if (s.vision != null && s.vision.Length > 0) return s;
            int players = s.credits.Length;
            int area = width * height;
            byte[] vision = new byte[players * area];
            for (int row = 0; row < s.count; row++)
            {
                if (s.typeIndex[row] >= types.Length || s.owner[row] >= players) continue;
                UnitTypeDef type = types[s.typeIndex[row]];
                if (type.structure != null && s.constructionLeft[row] != 0) continue;
                long reach = type.sight + (type.structure == null ? 0 : type.radius);
                for (int tileY = 0; tileY < height; tileY++)
                {
                    for (int tileX = 0; tileX < width; tileX++)
                    {
                        long dx = (long)tileX * ConstantsModule.FP_ONE + (ConstantsModule.FP_ONE >> 1) - s.x[row];
                        long dy = (long)tileY * ConstantsModule.FP_ONE + (ConstantsModule.FP_ONE >> 1) - s.y[row];
                        if (dx * dx + dy * dy <= reach * reach) vision[s.owner[row] * area + tileY * width + tileX] = (byte)ConstantsModule.VISION_SEEN;
                    }
                }
            }
            s.vision = vision;
            if (s.memory == null) s.memory = new int[0];
            if (s.power == null) s.power = new int[s.credits.Length * ProtocolModule.POWER_FIELDS];
            if (s.points == null) s.points = new int[0];
            return s;
        }

        /// The text of Runs: "<value>x<count>,...", "-" when empty.
        public static byte[] ParseRuns(string text)
        {
            List<byte> values = new List<byte>();
            if (text == "-") return values.ToArray();
            foreach (string part in text.Split(','))
            {
                int x = part.IndexOf('x');
                if (x < 0) throw new FormatException("not a run: " + part);
                int value = Int(part.Substring(0, x));
                int count = Int(part.Substring(x + 1));
                if (value < 0 || value > 255 || count < 1) throw new FormatException("not a run: " + part);
                for (int k = 0; k < count; k++) values.Add((byte)value);
            }
            return values.ToArray();
        }

        public static string Runs(byte[] values)
        {
            List<string> parts = new List<string>();
            int k = 0;
            while (k < values.Length)
            {
                int end = k;
                while (end < values.Length && values[end] == values[k]) end++;
                parts.Add(N(values[k]) + "x" + N(end - k));
                k = end;
            }
            return Join(parts);
        }

        public static string Bits(byte[] values)
        {
            if (values.Length == 0) return "-";
            StringBuilder text = new StringBuilder();
            foreach (byte value in values) text.Append(N(value));
            return text.ToString();
        }

        public static string Ref(EntityRef value)
        {
            return value == null ? "~" : N(value.id) + ":" + N(value.serial);
        }

        public static string Refs(IList<EntityRef> refs)
        {
            if (refs.Count == 0) return "-";
            List<string> items = new List<string>();
            foreach (EntityRef value in refs) items.Add(Ref(value));
            return string.Join(",", items);
        }

        public static string Speed(int speed)
        {
            return speed == ProtocolModule.SPEED_MAX ? "max" : N(speed);
        }

        public static string Player(int? player)
        {
            return player.HasValue ? N(player.Value) : "null";
        }

        public static string Result(MatchResult result)
        {
            if (result == null) return "null";
            List<string> players = new List<string>();
            foreach (MatchPlayerSummary p in result.players) players.Add(N(p.credits) + "/" + N(p.units) + "/" + N(p.structures) + "/" + B(p.defeated));
            return "seed=" + N(result.seed) + " ticks=" + N(result.ticks) + " winner=" + Player(result.winner) + " reason=" + result.reason
                + " finalHash=" + N(result.finalHash) + " players=" + string.Join(";", players);
        }

        /// The rows of Snapshot.path with orders: row=kind/x/y,... joined by ";"; "-" when none or left out.
        public static string PathText(Snapshot s)
        {
            if (s.path == null) return "-";
            List<string> rows = new List<string>();
            for (int row = 0; row < s.count; row++)
            {
                int at = row * ProtocolModule.PATH_FIELDS;
                List<string> steps = new List<string>();
                for (int k = 0; k < s.path[at]; k++) steps.Add(N(s.path[at + 1 + 3 * k]) + "/" + N(s.path[at + 2 + 3 * k]) + "/" + N(s.path[at + 3 + 3 * k]));
                if (steps.Count > 0) rows.Add(N(row) + "=" + string.Join(",", steps));
            }
            return rows.Count == 0 ? "-" : string.Join(";", rows);
        }

        public static string CommandText(Command command)
        {
            string head = "tick=" + N(command.tick) + " player=" + N(command.player) + " seq=" + N(command.seq) + " type=" + command.type;
            if (command.type == "build") return head + " typeIndex=" + N(command.typeIndex) + " tileX=" + N(command.tileX) + " tileY=" + N(command.tileY);
            if (command.type == "train") return head + " structure=" + N(command.structure) + " typeIndex=" + N(command.typeIndex);
            if (command.type == "capture") return head + " units=" + NumberList(command.units) + " point=" + N(command.point);
            if (command.type == "rally") return head + " structure=" + N(command.structure) + " x=" + N(command.x) + " y=" + N(command.y);
            if (command.type == "fire") return head + " structure=" + N(command.structure) + " x=" + N(command.x) + " y=" + N(command.y);
            if (command.type == "attack") return head + " units=" + NumberList(command.units) + " target=" + N(command.target);
            if (command.type == "hold") return head + " units=" + NumberList(command.units);
            if (command.type == "waypoint")
            {
                return head + " units=" + NumberList(command.units) + " order=" + N(command.order) + " x=" + N(command.x) + " y=" + N(command.y) + " target=" + N(command.target);
            }
            if (command.type == "buyPower") return head + " power=" + N(command.power);
            if (command.type == "cast") return head + " power=" + N(command.power) + " x=" + N(command.x) + " y=" + N(command.y) + " units=" + NumberList(command.units);
            return head + " units=" + NumberList(command.units) + " x=" + N(command.x) + " y=" + N(command.y);
        }

        public static string HitText(Hit hit)
        {
            if (hit.kind == "entity") return "entity " + N(hit.row);
            if (hit.kind == "ground") return "ground " + R(hit.x) + " " + R(hit.z);
            return "none";
        }

        public static string Seen(SeenStructure seen)
        {
            return Ref(seen.ref_) + "/" + N(seen.typeIndex) + "/" + N(seen.owner) + "/" + N(seen.tileX) + "/" + N(seen.tileY) + "/" + N(seen.hp)
                + "/" + N(seen.constructionLeft) + "/" + B(seen.current) + "/" + N(seen.row);
        }

        public static string Structures(IList<SeenStructure> structures)
        {
            if (structures.Count == 0) return "-";
            List<string> items = new List<string>();
            foreach (SeenStructure seen in structures) items.Add(Seen(seen));
            return string.Join(";", items);
        }

        public static string Buttons(IList<ButtonState> buttons)
        {
            if (buttons.Count == 0) return "-";
            List<string> items = new List<string>();
            foreach (ButtonState b in buttons)
            {
                string missing = b.missing.Length == 0 ? "-" : string.Join("+", b.missing);
                items.Add(N(b.typeIndex) + "/" + b.id + "/" + b.label + "/" + N(b.cost) + "/" + N(b.seconds) + "/" + b.hotkey + "/" + B(b.enabled)
                    + "/" + (b.reason ?? "null") + "/" + missing);
            }
            return string.Join(";", items);
        }

        public static string Queue(QueueView queue)
        {
            List<string> entries = new List<string>();
            foreach (QueueEntry entry in queue.entries) entries.Add(N(entry.typeIndex) + ":" + entry.label);
            string text = entries.Count == 0 ? "-" : string.Join(";", entries);
            return "entries=" + text + " progress=" + R(queue.progress) + " waiting=" + B(queue.waiting);
        }

        public static string Summary(SelectionSummary summary)
        {
            List<string> groups = new List<string>();
            foreach (SelectionGroup g in summary.groups) groups.Add(N(g.typeIndex) + ":" + g.label + ":" + N(g.count) + ":" + N(g.hp) + ":" + N(g.maxHp));
            string single = "null";
            if (summary.single != null)
            {
                SelectionSingle s = summary.single;
                string cargo = s.cargo == null ? "null" : N(s.cargo.carried) + ":" + N(s.cargo.capacity);
                single = N(s.hp) + ":" + N(s.maxHp) + ":" + N(s.level) + ":" + s.levelName + ":" + cargo + ":" + (s.construction.HasValue ? R(s.construction.Value) : "null");
            }
            return "title=\"" + summary.title + "\" groups=" + (groups.Count == 0 ? "-" : string.Join(";", groups)) + " single=" + single;
        }

        public static string Stats(PlayerStats stats)
        {
            return "credits=" + N(stats.credits) + " units=" + N(stats.units) + " unitCap=" + N(stats.unitCap) + " structures=" + N(stats.structures)
                + " defeated=" + B(stats.defeated);
        }

        public static string Power(PowerView v)
        {
            return "shown=" + B(v.shown) + " " + N(v.supply) + "/" + N(v.demand) + " " + v.level + " grace=" + N(v.graceSeconds) + " speed=" + N(v.speed)
                + " off=" + (v.switchedOff.Length == 0 ? "-" : string.Join("/", v.switchedOff)) + " minimap=" + B(v.minimap);
        }

        public static string Rings(IList<RingItem> rings)
        {
            if (rings.Count == 0) return "-";
            List<string> items = new List<string>();
            foreach (RingItem ring in rings) items.Add(R(ring.x) + ":" + R(ring.z) + ":" + R(ring.size) + ":" + B(ring.square));
            return string.Join(";", items);
        }

        public static void SnapshotLines(SectionOut t, string prefix, Snapshot s)
        {
            t.Line(prefix + " tick " + N(s.tick));
            t.Line(prefix + " over " + B(s.over));
            t.Line(prefix + " count " + N(s.count));
            t.Line(prefix + " id " + NumberList(s.id));
            t.Line(prefix + " serial " + NumberList(s.serial));
            t.Line(prefix + " typeIndex " + NumberList(s.typeIndex));
            t.Line(prefix + " owner " + NumberList(s.owner));
            t.Line(prefix + " state " + NumberList(s.state));
            t.Line(prefix + " x " + NumberList(s.x));
            t.Line(prefix + " y " + NumberList(s.y));
            t.Line(prefix + " facing " + NumberList(s.facing));
            t.Line(prefix + " hp " + NumberList(s.hp));
            t.Line(prefix + " targetRow " + NumberList(s.targetRow));
            t.Line(prefix + " constructionLeft " + NumberList(s.constructionLeft));
            t.Line(prefix + " cargo " + NumberList(s.cargo));
            t.Line(prefix + " queueLength " + NumberList(s.queueLength));
            t.Line(prefix + " queueTypes " + NumberList(s.queueTypes));
            t.Line(prefix + " queueTicksLeft " + NumberList(s.queueTicksLeft));
            t.Line(prefix + " credits " + NumberList(s.credits));
            t.Line(prefix + " rejected " + NumberList(s.rejected));
            t.Line(prefix + " defeated " + NumberList(s.defeated));
            t.Line(prefix + " resourceAmount " + NumberList(s.resourceAmount));
            t.Line(prefix + " unitCosts " + (s.unitCosts == null ? "-" : NumberList(s.unitCosts)));
            t.Line(prefix + " upgrades " + (s.upgrades == null ? "-" : NumberList(s.upgrades)));
            t.Line(prefix + " maxHp " + (s.maxHp == null ? "-" : NumberList(s.maxHp)));
            t.Line(prefix + " air " + (s.air == null ? "-" : NumberList(s.air)));
            t.Line(prefix + " freePads " + (s.freePads == null ? "-" : NumberList(s.freePads)));
            t.Line(prefix + " level " + (s.level == null ? "-" : NumberList(s.level)));
            t.Line(prefix + " rally " + (s.rally == null ? "-" : NumberList(s.rally)));
            t.Line(prefix + " path " + PathText(s));
            t.Line(prefix + " points " + NumberList(s.points));
            t.Line(prefix + " superweapons " + (s.superweapons == null ? "-" : NumberList(s.superweapons)));
            t.Line(prefix + " strikes " + (s.strikes == null ? "-" : NumberList(s.strikes)));
            t.Line(prefix + " ranks " + (s.ranks == null ? "-" : NumberList(s.ranks)));
            t.Line(prefix + " powers " + (s.powers == null ? "-" : NumberList(s.powers)));
            t.Line(prefix + " boosts " + (s.boosts == null ? "-" : NumberList(s.boosts)));
            t.Line(prefix + " zones " + (s.zones == null ? "-" : NumberList(s.zones)));
        }

        // ---- reading inputs

        /// The part of a case line before " => ".
        public static string InputOf(string line)
        {
            int arrow = line.IndexOf(" => ", StringComparison.Ordinal);
            return arrow < 0 ? line : line.Substring(0, arrow);
        }

        public static bool IsCase(string line)
        {
            return line.IndexOf(" => ", StringComparison.Ordinal) >= 0;
        }

        public static int Int(string text)
        {
            return int.Parse(text, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture);
        }

        public static long Long(string text)
        {
            return long.Parse(text, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture);
        }

        /// A real written by String(x) in JavaScript: the shortest text that reads back as the same double.
        public static double Real(string text)
        {
            if (text == "NaN") return double.NaN;
            if (text == "Infinity") return double.PositiveInfinity;
            if (text == "-Infinity") return double.NegativeInfinity;
            return double.Parse(text, NumberStyles.Float, CultureInfo.InvariantCulture);
        }

        public static bool Bool(string text)
        {
            if (text == "true") return true;
            if (text == "false") return false;
            throw new FormatException("not a boolean: " + text);
        }

        public static int? Viewer(string text)
        {
            return text == "null" ? (int?)null : Int(text);
        }

        public static int SpeedOf(string text)
        {
            return text == "max" ? ProtocolModule.SPEED_MAX : Int(text);
        }

        public static int[] Ints(string text)
        {
            if (text == "-") return new int[0];
            string[] parts = text.Split(',');
            int[] values = new int[parts.Length];
            for (int i = 0; i < parts.Length; i++) values[i] = Int(parts[i]);
            return values;
        }

        public static byte[] Bytes(string text)
        {
            int[] values = Ints(text);
            byte[] bytes = new byte[values.Length];
            for (int i = 0; i < values.Length; i++) bytes[i] = (byte)values[i];
            return bytes;
        }

        public static double[] Reals(string text)
        {
            string[] parts = text.Split(',');
            double[] values = new double[parts.Length];
            for (int i = 0; i < parts.Length; i++) values[i] = Real(parts[i]);
            return values;
        }

        /// "key=value" words from index `from` on; the value is everything after the first "=".
        public static Dictionary<string, string> Keys(string[] words, int from)
        {
            Dictionary<string, string> keys = new Dictionary<string, string>();
            for (int i = from; i < words.Length; i++)
            {
                int equals = words[i].IndexOf('=');
                if (equals < 0) throw new FormatException("not key=value: " + words[i]);
                keys[words[i].Substring(0, equals)] = words[i].Substring(equals + 1);
            }
            return keys;
        }

        public static EntityRef ParseRef(string text)
        {
            if (text == "~") return null;
            string[] parts = text.Split(':');
            return new EntityRef { id = Int(parts[0]), serial = uint.Parse(parts[1], NumberStyles.None, CultureInfo.InvariantCulture) };
        }

        public static EntityRef[] ParseRefs(string text)
        {
            if (text == "-") return new EntityRef[0];
            string[] parts = text.Split(',');
            EntityRef[] refs = new EntityRef[parts.Length];
            for (int i = 0; i < parts.Length; i++) refs[i] = ParseRef(parts[i]);
            return refs;
        }

        /// "<type> key=value ...", the text of intentText in the Node program.
        public static PlayerIntent ParseIntent(string[] words, int from)
        {
            Dictionary<string, string> keys = Keys(words, from + 1);
            PlayerIntent intent = new PlayerIntent { type = words[from] };
            switch (intent.type)
            {
                case "move":
                case "attackMove":
                    intent.units = ParseRefs(keys["units"]);
                    intent.x = Int(keys["x"]);
                    intent.y = Int(keys["y"]);
                    break;
                case "stop":
                    intent.units = ParseRefs(keys["units"]);
                    break;
                case "build":
                    intent.typeIndex = Int(keys["typeIndex"]);
                    intent.tileX = Int(keys["tileX"]);
                    intent.tileY = Int(keys["tileY"]);
                    break;
                case "train":
                    intent.structure = ParseRef(keys["structure"]);
                    intent.typeIndex = Int(keys["typeIndex"]);
                    break;
                case "capture":
                    intent.units = ParseRefs(keys["units"]);
                    intent.point = Int(keys["point"]);
                    break;
                case "rally":
                    intent.structure = ParseRef(keys["structure"]);
                    intent.x = Int(keys["x"]);
                    intent.y = Int(keys["y"]);
                    break;
                case "attack":
                    intent.units = ParseRefs(keys["units"]);
                    intent.target = ParseRef(keys["target"]);
                    break;
                case "hold":
                    intent.units = ParseRefs(keys["units"]);
                    break;
                case "guard":
                case "patrol":
                case "attackGround":
                    intent.units = ParseRefs(keys["units"]);
                    intent.x = Int(keys["x"]);
                    intent.y = Int(keys["y"]);
                    break;
                case "waypoint":
                    intent.units = ParseRefs(keys["units"]);
                    intent.order = Int(keys["order"]);
                    intent.x = Int(keys["x"]);
                    intent.y = Int(keys["y"]);
                    intent.target = ParseRef(keys["target"]);
                    intent.point = Int(keys["point"]);
                    break;
                default:
                    throw new FormatException("unknown intent " + intent.type);
            }
            return intent;
        }

        /// "snapshot <name> tick= over= credits= rejected= defeated= resources= entities= vision= memory=": makeSnapshot of
        /// test/helpers/snapshots.ts. An entity is id,serial,typeIndex,owner,x,y,state,facing,hp,targetRow,
        /// constructionLeft,cargo,queueTicksLeft,queue (queue entries joined by "/", "-" when empty). vision is
        /// in runs ("<value>x<count>,..."), memory a list of MEMORY_FIELDS numbers per entry. A line without
        /// them (a hand-made line of a run test) gets none: only a sight of a viewer reads them.
        public static Snapshot ParseSnapshot(string line, out string name)
        {
            string[] words = line.Split(' ');
            name = words[1];
            Dictionary<string, string> keys = Keys(words, 2);
            string[] entities = keys["entities"] == "-" ? new string[0] : keys["entities"].Split(';');
            int count = entities.Length;
            int limit = ConstantsModule.QUEUE_LIMIT;
            Snapshot s = new Snapshot
            {
                tick = Int(keys["tick"]),
                over = Bool(keys["over"]),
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
                queueTypes = new byte[count * limit],
                queueTicksLeft = new int[count],
                credits = Ints(keys["credits"]),
                rejected = Ints(keys["rejected"]),
                defeated = Bytes(keys["defeated"]),
                resourceAmount = Ints(keys["resources"]),
                vision = keys.ContainsKey("vision") ? ParseRuns(keys["vision"]) : new byte[0],
                memory = keys.ContainsKey("memory") ? Ints(keys["memory"]) : new int[0],
                power = new int[Ints(keys["credits"]).Length * ProtocolModule.POWER_FIELDS],
                points = keys.ContainsKey("points") ? Ints(keys["points"]) : new int[0],
            };
            for (int row = 0; row < count; row++)
            {
                string[] f = entities[row].Split(',');
                s.id[row] = (ushort)Int(f[0]);
                s.serial[row] = (uint)Long(f[1]);
                s.typeIndex[row] = (byte)Int(f[2]);
                s.owner[row] = (byte)Int(f[3]);
                s.x[row] = Int(f[4]);
                s.y[row] = Int(f[5]);
                s.state[row] = (byte)Int(f[6]);
                s.facing[row] = (ushort)Int(f[7]);
                s.hp[row] = Int(f[8]);
                s.targetRow[row] = Int(f[9]);
                s.constructionLeft[row] = Int(f[10]);
                s.cargo[row] = Int(f[11]);
                s.queueTicksLeft[row] = Int(f[12]);
                if (f[13] != "-")
                {
                    string[] queue = f[13].Split('/');
                    s.queueLength[row] = (byte)queue.Length;
                    for (int slot = 0; slot < queue.Length; slot++) s.queueTypes[row * limit + slot] = (byte)Int(queue[slot]);
                }
            }
            return s;
        }

        /// "map <name> width= height= water= heights= blend= passable=".
        public static MapRender ParseMap(string line, out string name)
        {
            string[] words = line.Split(' ');
            name = words[1];
            Dictionary<string, string> keys = Keys(words, 2);
            return new MapRender
            {
                width = Int(keys["width"]),
                height = Int(keys["height"]),
                heights = Bytes(keys["heights"]),
                blend = Bytes(keys["blend"]),
                passable = Bytes(keys["passable"]),
                waterLevel = Real(keys["water"]),
            };
        }

        /// "entity:<row>", "ground:<x>:<z>" or "none".
        public static Hit ParseHit(string text)
        {
            if (text == "none") return new Hit { kind = "none" };
            string[] parts = text.Split(':');
            if (parts[0] == "entity") return new Hit { kind = "entity", row = Int(parts[1]) };
            if (parts[0] == "ground") return new Hit { kind = "ground", x = Real(parts[1]), z = Real(parts[2]) };
            throw new FormatException("unknown hit " + text);
        }
    }

    // ---------------------------------------------------------------- sessions

    internal sealed class SessionRun
    {
        public readonly bool scripted;
        public readonly ProducedText text = new ProducedText();
        /// A snapshot every STORE_EVERY ticks and at the last tick.
        public readonly List<Snapshot> stored = new List<Snapshot>();
        public ReplayFile replay;

        public SessionRun(bool scripted)
        {
            this.scripted = scripted;
        }

        public string Name
        {
            get { return scripted ? "scripted" : "watch"; }
        }

        public string Describe()
        {
            if (text.fault != null) return "stopped with " + text.fault.GetType().Name + " after " + stored.Count + " kept snapshots";
            return stored.Count == 0 ? "no snapshot" : "ended at tick " + stored[stored.Count - 1].tick;
        }

        /// The kept snapshots of a run that finished; throws when it did not.
        public List<Snapshot> Snapshots()
        {
            if (text.fault != null) throw new InvalidOperationException("the " + Name + " session did not finish: " + text.fault.Message, text.fault);
            if (stored.Count == 0) throw new InvalidOperationException("the " + Name + " session has no snapshot (no oracle file?)");
            return stored;
        }
    }

    internal static class SessionRunner
    {
        public static SessionRun Missing(bool scripted)
        {
            SessionRun run = new SessionRun(scripted);
            run.text.fault = new InvalidOperationException("the oracle file of the " + run.Name + " session is missing");
            return run;
        }

        /// TS: runSession of tools/port/write-play-oracles.mjs.
        public static SessionRun Run(PlayWorld world, bool scripted, OracleText oracle)
        {
            SessionRun run = new SessionRun(scripted);
            ProducedText text = run.text;
            try
            {
                Dictionary<int, List<string>> intents = oracle.Intents();
                SessionOptions options = new SessionOptions
                {
                    seed = PlayTest.SEED,
                    map = world.map,
                    mapSources = world.mapSources,
                    humanPlayer = scripted ? (int?)0 : null,
                    maxTicks = scripted ? ProtocolModule.PLAY_MAX_TICKS : PlayTest.WATCH_MAX_TICKS,
                };
                Session session = SessionModule.CreateSession(options, PlayWorld.CreateAi);
                SectionOut t = text.Section("setup seed=" + Lines.N(options.seed) + " humanPlayer=" + Lines.Player(options.humanPlayer) + " maxTicks=" + Lines.N(options.maxTicks));
                t.Line("session humanPlayer=" + Lines.Player(session.humanPlayer) + " over=" + Lines.B(session.over) + " serialLength=" + Lines.N(session.serial.Length));
                for (;;)
                {
                    int tick = session.world.tick;
                    bool last = scripted ? tick == PlayTest.SCRIPTED_TICKS : session.over;
                    Snapshot snapshot = null;
                    if (tick % PlayTest.STORE_EVERY == 0 || last)
                    {
                        snapshot = SnapshotModule.TakeSnapshot(session);
                        run.stored.Add(snapshot);
                    }
                    if (tick % PlayTest.SAMPLE_EVERY == 0 || last)
                    {
                        t = text.Section("tick " + Lines.N(tick));
                        SessionLines(t, session, snapshot);
                    }
                    if (last) break;
                    SubmitAll(t, session, intents, tick);
                    session.Step();
                }

                t = text.Section("end");
                SubmitAll(t, session, intents, session.world.tick);
                if (scripted)
                {
                    t.Line("hash " + Lines.N(HashModule.HashWorld(session.world)));
                    t.Case("result", () => Lines.Result(session.Result()));
                }
                else
                {
                    t.Case("result", () => Lines.Result(session.Result()));
                    t.Case("step", () =>
                    {
                        session.Step();
                        return "ok";
                    });
                }
                run.replay = session.Replay();
                ReplayLines(t, run.replay);
            }
            catch (Exception error)
            {
                text.fault = error;
                // The section in progress stopped too: Compare shows the exception with its first different line.
                if (text.sections.Count > 0) text.sections[text.sections.Count - 1].fault = error;
            }
            return run;
        }

        /// The intents of the file for this tick, in file order.
        private static void SubmitAll(SectionOut t, Session session, Dictionary<int, List<string>> intents, int tick)
        {
            List<string> list;
            if (!intents.TryGetValue(tick, out list)) return;
            foreach (string input in list)
            {
                // "intent <tick> <type> key=value ..."
                PlayerIntent intent = Lines.ParseIntent(input.Split(' '), 2);
                t.Case(input, () => Lines.B(session.Submit(intent)));
            }
        }

        private static void SessionLines(SectionOut t, Session session, Snapshot snapshot)
        {
            Lines.SnapshotLines(t, "s", snapshot);
            WorldState world = session.world;
            t.Line("session tick=" + Lines.N(world.tick) + " over=" + Lines.B(session.over) + " hash=" + Lines.N(HashModule.HashWorld(world))
                + " highWater=" + Lines.N(world.highWater) + " capacity=" + Lines.N(world.capacity));
            uint[] serial = new uint[world.highWater];
            Array.Copy(session.serial, serial, world.highWater);
            t.Line("session serial " + Lines.NumberList(serial));
            ReplayFile replay = session.Replay();
            string last = replay.hashes.Length == 0 ? "-" : Lines.N(replay.hashes[replay.hashes.Length - 1]);
            t.Line("session replay commands=" + Lines.N(replay.commands.Length) + " endTick=" + Lines.N(replay.endTick) + " hashes=" + Lines.N(replay.hashes.Length)
                + " lastHash=" + last + " finalHash=" + Lines.N(replay.finalHash) + " result=" + Lines.Result(replay.result));
        }

        private static void ReplayLines(SectionOut t, ReplayFile replay)
        {
            t.Line("replay format=" + Lines.N(replay.format) + " seed=" + Lines.N(replay.seed) + " mapName=" + replay.mapName + " humanPlayer=" + Lines.Player(replay.humanPlayer)
                + " endTick=" + Lines.N(replay.endTick) + " finalHash=" + Lines.N(replay.finalHash));
            List<string> sources = new List<string>();
            foreach (string file in MapFileModule.MAP_SOURCE_FILES)
            {
                string hash;
                sources.Add(file + "=" + (replay.mapSources.TryGetValue(file, out hash) ? hash : "undefined"));
            }
            t.Line("replay mapSources " + string.Join(" ", sources) + " count=" + Lines.N(replay.mapSources.Count));
            t.Line("replay hashes " + Lines.NumberList(replay.hashes));
            t.Line("replay commands " + Lines.N(replay.commands.Length));
            for (int k = 0; k < replay.commands.Length; k++) t.Line("replay command " + Lines.N(k) + " " + Lines.CommandText(replay.commands[k]));
            t.Line("replay result " + Lines.Result(replay.result));
        }
    }

    // ---------------------------------------------------------------- sight

    internal static class SightCases
    {
        public static void Produce(OracleSection section, SectionOut t, PlayWorld world, SessionRun watch, SessionRun scripted)
        {
            switch (section.header)
            {
                case "scripted viewer 0": SessionSight(t, world, scripted.Snapshots(), 0, 150); return;
                case "scripted viewer 1": SessionSight(t, world, scripted.Snapshots(), 1, 300); return;
                case "watch viewer null": SessionSight(t, world, watch.Snapshots(), null, 600); return;
                case "watch viewer 1": SessionSight(t, world, watch.Snapshots(), 1, 600); return;
            }
            Cases(section, t, world);
        }

        private static void SessionSight(SectionOut t, PlayWorld world, List<Snapshot> stored, int? viewer, int every)
        {
            Sight sight = SightModule.CreateSight(world.mapSize, world.types, viewer);
            int lastTick = stored[stored.Count - 1].tick;
            foreach (Snapshot snapshot in stored)
            {
                sight.Update(snapshot);
                if (snapshot.tick % every == 0 || snapshot.tick == lastTick) Sample(t, world, sight, snapshot);
            }
        }

        private static void Sample(SectionOut t, PlayWorld world, Sight sight, Snapshot snapshot)
        {
            string p = "v " + Lines.N(snapshot.tick);
            t.Line(p + " tiles " + Lines.Runs(sight.tiles));
            t.Line(p + " drawn " + Lines.Bits(sight.drawn));
            t.Line(p + " structures " + Lines.N(sight.structures.Count));
            foreach (SeenStructure seen in sight.structures) t.Line(p + " st " + Lines.Seen(seen));
            byte[] visible = new byte[18];
            for (int k = 0; k < 16; k++) visible[k] = (byte)(sight.IsVisible(k * 8 + 3.25, 124.75 - k * 8) ? 1 : 0);
            visible[16] = (byte)(sight.IsVisible(-0.5, 3) ? 1 : 0);
            visible[17] = (byte)(sight.IsVisible(world.mapSize.width, 5) ? 1 : 0);
            t.Line(p + " visible " + Lines.Bits(visible));
        }

        private static void Cases(OracleSection section, SectionOut t, PlayWorld world)
        {
            Dictionary<string, Snapshot> snapshots = new Dictionary<string, Snapshot>();
            Dictionary<string, Sight> sights = new Dictionary<string, Sight>();
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line))
                {
                    string name;
                    Snapshot snapshot = Lines.ParseSnapshot(line, out name);
                    snapshots[name] = snapshot;
                    t.Line(line);
                    continue;
                }
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "sight":
                        t.Case(input, () =>
                        {
                            Dictionary<string, string> keys = Lines.Keys(w, 2);
                            MapSize size = new MapSize { width = Lines.Int(keys["width"]), height = Lines.Int(keys["height"]) };
                            sights[w[1]] = SightModule.CreateSight(size, world.types, Lines.Viewer(keys["viewer"]));
                            return "ok";
                        });
                        break;
                    case "update":
                        t.Case(input, () =>
                        {
                            Sight sight = sights[w[1]];
                            sight.Update(snapshots[w[2]]);
                            return "drawn=" + Lines.Bits(sight.drawn) + " structures=" + Lines.Structures(sight.structures) + " tiles=" + Lines.Runs(sight.tiles);
                        });
                        break;
                    case "visible":
                        t.Case(input, () => Lines.B(sights[w[1]].IsVisible(Lines.Real(w[2]), Lines.Real(w[3]))));
                        break;
                    default:
                        throw new FormatException("unknown sight case: " + input);
                }
            }
        }
    }

    // ---------------------------------------------------------------- hud model

    internal static class HudCases
    {
        public static void Produce(OracleSection section, SectionOut t, PlayWorld world, SessionRun watch, SessionRun scripted)
        {
            switch (section.header)
            {
                case "scripted hud": SessionHud(t, world, scripted.Snapshots(), new[] { 0, 1 }, 300); return;
                case "watch hud": SessionHud(t, world, watch.Snapshots(), new[] { 1, 0 }, 1200); return;
            }
            Cases(section, t, world);
        }

        private static void SessionHud(SectionOut t, PlayWorld world, List<Snapshot> stored, int[] players, int every)
        {
            MatchView view = ViewModule.CreateMatchView(1);
            int lastTick = stored[stored.Count - 1].tick;
            foreach (Snapshot snapshot in stored)
            {
                view.Push(snapshot, snapshot.tick * 33);
                if (snapshot.tick % every == 0 || snapshot.tick == lastTick) Sample(t, world, view, snapshot, players);
            }
        }

        /// TS: hudSample with alphas 0, 0.5 and 1.
        private static void Sample(SectionOut t, PlayWorld world, MatchView view, Snapshot snapshot, int[] players)
        {
            UnitTypeDef[] types = world.types;
            string T = Lines.N(snapshot.tick);
            t.Line("h " + T + " clock " + HudModelModule.FormatClock(snapshot.tick));
            foreach (int player in players)
            {
                string p = "h " + T + " p" + Lines.N(player);
                t.Line(p + " stats " + Lines.Stats(HudModelModule.PlayerStats_(snapshot, player, types, world.cap)));
                t.Line(p + " cap " + Lines.N(HudModelModule.UnitsTowardCap(snapshot, player, types)));
                t.Line(p + " power " + Lines.Power(HudModelModule.PowerView_(snapshot, player)));
                RankPanel rank = HudModelModule.RankPanel_(snapshot, player);
                t.Line(p + " rank " + Lines.N(rank.rank) + "/" + Lines.N(rank.topRank) + " merit=" + Lines.N(rank.merit) + " next=" + (rank.nextMerit == null ? "-" : Lines.N(rank.nextMerit.Value)) + " points=" + Lines.N(rank.points));
                List<string> powerTexts = new List<string>();
                foreach (PowerButton b in HudModelModule.PowerButtons(snapshot, player))
                {
                    powerTexts.Add(b.id + ":" + b.hotkey + ":" + Lines.N(b.rank) + ":" + b.state + ":" + Lines.N(b.seconds) + "/" + Lines.N(b.cooldownSeconds) + ":" + b.aim + ":" + Lines.R(b.radius));
                }
                t.Line(p + " powers " + (powerTexts.Count == 0 ? "-" : string.Join(" ", powerTexts)));
                t.Line(p + " build " + Lines.Buttons(HudModelModule.BuildButtons(snapshot, player, types)));
                List<int> units = new List<int>();
                int firstUnit = -1;
                for (int row = 0; row < snapshot.count; row++)
                {
                    if (snapshot.owner[row] != player) continue;
                    if (types[snapshot.typeIndex[row]].structure == null)
                    {
                        units.Add(row);
                        if (firstUnit < 0) firstUnit = row;
                        continue;
                    }
                    t.Line(p + " train " + Lines.N(row) + " " + Lines.Buttons(HudModelModule.TrainButtons(snapshot, player, types, world.cap, row)));
                    t.Line(p + " queue " + Lines.N(row) + " " + Lines.Queue(HudModelModule.QueueOf(snapshot, row, types)));
                    t.Line(p + " single " + Lines.N(row) + " " + Lines.Summary(HudModelModule.Summarize(snapshot, new[] { row }, types)));
                }
                t.Line(p + " units " + Lines.Summary(HudModelModule.Summarize(snapshot, units.ToArray(), types)));
                if (firstUnit >= 0) t.Line(p + " single " + Lines.N(firstUnit) + " " + Lines.Summary(HudModelModule.Summarize(snapshot, new[] { firstUnit }, types)));
            }
            List<string> markerTexts = new List<string>();
            foreach (PowerMarker m in HudModelModule.PowerMarkers(snapshot))
            {
                markerTexts.Add(Lines.N(m.owner) + "/" + Lines.N(m.power) + "/" + m.kind + "/" + Lines.R(m.x) + "," + Lines.R(m.z) + "/" + Lines.R(m.radius) + "/" + Lines.N(m.seconds) + "/" + Lines.N(m.age) + "/" + Lines.N(m.length));
            }
            t.Line("h " + T + " markers " + (markerTexts.Count == 0 ? "-" : string.Join(" ", markerTexts)));
            // Rings: every entity of the first player, and a ref that is gone (its serial + 1).
            List<EntityRef> selection = new List<EntityRef>();
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] == players[0]) selection.Add(new EntityRef { id = snapshot.id[row], serial = snapshot.serial[row] });
            }
            if (snapshot.count > 0) selection.Add(new EntityRef { id = snapshot.id[0], serial = snapshot.serial[0] + 1 });
            string[] alphaTexts = { "0", "0.5", "1" };
            double[] alphas = { 0, 0.5, 1 };
            for (int i = 0; i < alphas.Length; i++)
            {
                t.Line("h " + T + " rings " + alphaTexts[i] + " " + Lines.Rings(HudModelModule.SelectionRings(view, selection.ToArray(), types, alphas[i])));
            }
        }

        private static void Cases(OracleSection section, SectionOut t, PlayWorld world)
        {
            Dictionary<string, Snapshot> snapshots = new Dictionary<string, Snapshot>();
            MatchView view = ViewModule.CreateMatchView(1); // TS: the view of the section "cases rings"
            UnitTypeDef[] types = world.types;
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line))
                {
                    string name;
                    Snapshot snapshot = Lines.ParseSnapshot(line, out name);
                    snapshots[name] = snapshot;
                    t.Line(line);
                    continue;
                }
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "label":
                        t.Case(input, () => HudModelModule.LabelOf(types[Lines.Int(w[1])]));
                        break;
                    case "clock":
                        t.Case(input, () => HudModelModule.FormatClock(Lines.Int(w[1])));
                        break;
                    case "build":
                        // build <snapshot> <player> types=<name>
                        t.Case(input, () => Lines.Buttons(HudModelModule.BuildButtons(snapshots[w[1]], Lines.Int(w[2]), world.TypesOf(Lines.Keys(w, 3)["types"]))));
                        break;
                    case "train":
                        // train <snapshot> <player> cap=<n> row=<r> types=<name>
                        t.Case(input, () =>
                        {
                            Dictionary<string, string> keys = Lines.Keys(w, 3);
                            return Lines.Buttons(HudModelModule.TrainButtons(snapshots[w[1]], Lines.Int(w[2]), world.TypesOf(keys["types"]), Lines.Int(keys["cap"]), Lines.Int(keys["row"])));
                        });
                        break;
                    case "cap":
                        t.Case(input, () => Lines.N(HudModelModule.UnitsTowardCap(snapshots[w[1]], Lines.Int(w[2]), types)));
                        break;
                    case "headquarters":
                        t.Case(input, () => Lines.B(HudModelModule.IsHeadquarters(types[Lines.Int(w[1])], types)));
                        break;
                    case "shown":
                        // shown <snapshot> <player> <selectionKind> <structureRow>
                        t.Case(input, () => Lines.Buttons(HudModelModule.ShownBuildButtons(snapshots[w[1]], Lines.Int(w[2]), types, w[3], Lines.Int(w[4]))));
                        break;
                    case "queue":
                        t.Case(input, () => Lines.Queue(HudModelModule.QueueOf(snapshots[w[1]], Lines.Int(w[2]), types)));
                        break;
                    case "summary":
                        t.Case(input, () => Lines.Summary(HudModelModule.Summarize(snapshots[w[1]], Lines.Ints(w[2]), types)));
                        break;
                    case "stats":
                        // stats <snapshot> <player> cap=<n>
                        t.Case(input, () => Lines.Stats(HudModelModule.PlayerStats_(snapshots[w[1]], Lines.Int(w[2]), types, Lines.Int(Lines.Keys(w, 3)["cap"]))));
                        break;
                    case "push":
                        t.Case(input, () =>
                        {
                            view.Push(snapshots[w[1]], Lines.Real(w[2]));
                            return "ok";
                        });
                        break;
                    case "rings-empty":
                    case "rings":
                        // rings <refs> alpha=<a>
                        t.Case(input, () => Lines.Rings(HudModelModule.SelectionRings(view, Lines.ParseRefs(w[1]), types, Lines.Real(Lines.Keys(w, 2)["alpha"]))));
                        break;
                    default:
                        throw new FormatException("unknown hud case: " + input);
                }
            }
        }
    }

    // ---------------------------------------------------------------- view

    internal static class ViewCases
    {
        public static void Produce(OracleSection section, SectionOut t, PlayWorld world, SessionRun scripted)
        {
            if (section.header == "scripted view")
            {
                SessionView(t, scripted.Snapshots(), 300);
                return;
            }
            Cases(section, t);
        }

        /// TS: sessionView.
        private static void SessionView(SectionOut t, List<Snapshot> stored, int every)
        {
            MatchView view = ViewModule.CreateMatchView(1);
            int lastTick = stored[stored.Count - 1].tick;
            double[] offsets = { 0, 7.25, 23, 500 };
            foreach (Snapshot snapshot in stored)
            {
                int T = snapshot.tick;
                // TS: T * 33 + ((T / STORE_EVERY) % 5); every kept tick of the scripted run is a multiple of 30.
                int now = T * 33 + ((T / PlayTest.STORE_EVERY) % 5);
                view.Push(snapshot, now);
                if (T == 1500) view.speed = 2;
                if (T == 2100) view.speed = 1;
                if (T % every != 0 && T != lastTick) continue;
                List<double> alphas = new List<double>();
                foreach (double dt in offsets) alphas.Add(view.Alpha(now + dt));
                string p = "p " + Lines.N(T);
                t.Line(p + " now=" + Lines.N(now) + " speed=" + Lines.Speed(view.speed) + " alpha " + Lines.RealList(alphas));
                List<int> previous = new List<int>();
                List<double> xs = new List<double>();
                List<double> zs = new List<double>();
                List<int> rows = new List<int>();
                GroundPoint out_ = new GroundPoint { x = 0, z = 0 };
                for (int row = 0; row < snapshot.count; row++)
                {
                    previous.Add(view.PreviousRow(row));
                    view.PositionOf(row, 0.3, out_);
                    xs.Add(out_.x);
                    zs.Add(out_.z);
                }
                for (int row = 0; row < snapshot.count; row++) rows.Add(view.RowOf(new EntityRef { id = snapshot.id[row], serial = snapshot.serial[row] }));
                t.Line(p + " previousRow " + Lines.NumberList(previous));
                t.Line(p + " x " + Lines.RealList(xs));
                t.Line(p + " z " + Lines.RealList(zs));
                t.Line(p + " rowOf " + Lines.NumberList(rows));
            }
        }

        private static void Cases(OracleSection section, SectionOut t)
        {
            Dictionary<string, Snapshot> snapshots = new Dictionary<string, Snapshot>();
            Dictionary<string, MatchView> views = new Dictionary<string, MatchView>();
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line))
                {
                    string name;
                    Snapshot snapshot = Lines.ParseSnapshot(line, out name);
                    snapshots[name] = snapshot;
                    t.Line(line);
                    continue;
                }
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "view":
                        // view <name> speed=<s>
                        t.Case(input, () =>
                        {
                            views[w[1]] = ViewModule.CreateMatchView(Lines.SpeedOf(Lines.Keys(w, 2)["speed"]));
                            return "ok";
                        });
                        break;
                    case "push":
                        t.Case(input, () =>
                        {
                            views[w[1]].Push(snapshots[w[2]], Lines.Real(w[3]));
                            return "ok";
                        });
                        break;
                    case "alpha":
                        t.Case(input, () => Lines.R(views[w[1]].Alpha(Lines.Real(w[2]))));
                        break;
                    case "speed":
                        t.Case(input, () =>
                        {
                            views[w[1]].speed = Lines.SpeedOf(w[2]);
                            return "ok";
                        });
                        break;
                    case "state":
                        t.Case(input, () =>
                        {
                            MatchView view = views[w[1]];
                            return "latest=" + (view.latest == null ? "null" : Lines.N(view.latest.tick)) + " previous=" + (view.previous == null ? "null" : Lines.N(view.previous.tick))
                                + " speed=" + Lines.Speed(view.speed);
                        });
                        break;
                    case "rowOf":
                        t.Case(input, () => Lines.N(views[w[1]].RowOf(Lines.ParseRef(w[2]))));
                        break;
                    case "previousRow":
                        t.Case(input, () => Lines.N(views[w[1]].PreviousRow(Lines.Int(w[2]))));
                        break;
                    case "position":
                        t.Case(input, () =>
                        {
                            GroundPoint out_ = new GroundPoint { x = -1, z = -1 };
                            GroundPoint result = views[w[1]].PositionOf(Lines.Int(w[2]), Lines.Real(w[3]), out_);
                            return Lines.R(result.x) + " " + Lines.R(result.z) + " same=" + Lines.B(ReferenceEquals(result, out_));
                        });
                        break;
                    default:
                        throw new FormatException("unknown view case: " + input);
                }
            }
        }
    }

    // ---------------------------------------------------------------- hit test

    /// The fake screen mappers of tools/port/write-play-oracles.mjs (mapperOf), with the same arithmetic in the same order.
    internal sealed class FakeMapper : ScreenMapper
    {
        private readonly string kind; // "topdown", "topdown-hidden20" or "tilted"
        private readonly int width;
        private readonly int height;

        public FakeMapper(string kind, MapSize size)
        {
            if (kind != "topdown" && kind != "topdown-hidden20" && kind != "tilted") throw new InvalidOperationException("unknown mapper " + kind);
            this.kind = kind;
            width = size.width;
            height = size.height;
        }

        public GroundPoint GroundAt(double clientX, double clientY)
        {
            double x;
            double z;
            if (kind == "tilted")
            {
                z = (clientY + 12) / 9;
                x = (clientX + z * 2) / 12;
            }
            else
            {
                x = clientX / 10;
                z = clientY / 10;
            }
            return x >= 0 && z >= 0 && x <= width && z <= height ? new GroundPoint { x = x, z = z } : null;
        }

        public ScreenPoint Project(double x, double y, double z)
        {
            if (kind == "tilted") return y > 6 ? null : new ScreenPoint { x = x * 12 - z * 2, y = z * 9 - y * 6 };
            return kind == "topdown-hidden20" && x > 20 ? null : new ScreenPoint { x = x * 10, y = z * 10 };
        }

        public double HeightAt(double x, double z)
        {
            return kind == "tilted" ? 1 + x * 0.05 + z * 0.02 : 2;
        }
    }

    internal static class HitCases
    {
        public static void Produce(OracleSection section, SectionOut t, PlayWorld world, SessionRun watch, SessionRun scripted)
        {
            switch (section.header)
            {
                case "scripted hits viewer 0": SessionHits(t, world, scripted.Snapshots(), 0, 600); return;
                case "watch hits viewer 1": SessionHits(t, world, watch.Snapshots(), 1, 1200); return;
            }
            Cases(section, t, world);
        }

        /// TS: sessionHits.
        private static void SessionHits(SectionOut t, PlayWorld world, List<Snapshot> stored, int viewer, int every)
        {
            MatchView view = ViewModule.CreateMatchView(1);
            Sight sight = SightModule.CreateSight(world.mapSize, world.types, viewer);
            string[] mappers = { "topdown", "tilted" };
            HitTester[] testers = new HitTester[mappers.Length];
            for (int m = 0; m < mappers.Length; m++)
            {
                testers[m] = HitTestModule.CreateHitTester(new HitTesterDeps
                {
                    view = view,
                    sight = sight,
                    mapper = new FakeMapper(mappers[m], world.mapSize),
                    unitTypes = world.types,
                    viewer = viewer,
                });
            }
            int[][] boxes = { new[] { -300, -300, 1600, 1600 }, new[] { 1600, 1600, -300, -300 }, new[] { 100, 50, 400, 600 }, new[] { 0, 0, 260, 300 } };
            int lastTick = stored[stored.Count - 1].tick;
            foreach (Snapshot snapshot in stored)
            {
                view.Push(snapshot, snapshot.tick * 33);
                sight.Update(snapshot);
                if (snapshot.tick % every != 0 && snapshot.tick != lastTick) continue;
                for (int m = 0; m < mappers.Length; m++)
                {
                    FakeMapper mapper = new FakeMapper(mappers[m], world.mapSize);
                    List<string> hits = new List<string>();
                    for (int row = 0; row < snapshot.count; row++)
                    {
                        // The pixel of the entity's centre, 0.6 above the ground, moved by (3, -4). TS: toWorld(fixed) = fixed / 1024.
                        double x = snapshot.x[row] / 1024.0;
                        double z = snapshot.y[row] / 1024.0;
                        ScreenPoint pixel = mapper.Project(x, mapper.HeightAt(x, z) + 0.6, z) ?? new ScreenPoint { x = x * 10, y = z * 10 };
                        hits.Add(Lines.HitText(testers[m].HitAt(pixel.x + 3, pixel.y - 4)));
                    }
                    string p = "k " + Lines.N(snapshot.tick) + " " + mappers[m];
                    t.Line(p + " hits " + (hits.Count == 0 ? "-" : string.Join(";", hits)));
                    foreach (int[] box in boxes)
                    {
                        t.Line(p + " box " + Lines.N(box[0]) + " " + Lines.N(box[1]) + " " + Lines.N(box[2]) + " " + Lines.N(box[3]) + " "
                            + Lines.NumberList(testers[m].UnitsInBox(box[0], box[1], box[2], box[3])));
                    }
                }
            }
        }

        private static void Cases(OracleSection section, SectionOut t, PlayWorld world)
        {
            Dictionary<string, Snapshot> snapshots = new Dictionary<string, Snapshot>();
            Dictionary<string, MatchView> views = new Dictionary<string, MatchView>();
            Dictionary<string, HitTester> testers = new Dictionary<string, HitTester>();
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line))
                {
                    string name;
                    Snapshot snapshot = Lines.ParseSnapshot(line, out name);
                    snapshots[name] = snapshot;
                    t.Line(line);
                    continue;
                }
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "hits":
                        // hits <name> mapper=<m> viewer=<v> snapshots=<list>: a view of speed 1 and a sight of a 40 x 40 map,
                        // each snapshot pushed at i * 33 ms and given to the sight.
                        t.Case(input, () =>
                        {
                            Dictionary<string, string> keys = Lines.Keys(w, 2);
                            MapSize size = new MapSize { width = 40, height = 40 };
                            int? viewer = Lines.Viewer(keys["viewer"]);
                            MatchView view = ViewModule.CreateMatchView(1);
                            Sight sight = SightModule.CreateSight(size, world.types, viewer);
                            string[] names = keys["snapshots"] == "-" ? new string[0] : keys["snapshots"].Split(',');
                            for (int i = 0; i < names.Length; i++)
                            {
                                view.Push(snapshots[names[i]], i * 33);
                                sight.Update(snapshots[names[i]]);
                            }
                            views[w[1]] = view;
                            testers[w[1]] = HitTestModule.CreateHitTester(new HitTesterDeps
                            {
                                view = view,
                                sight = sight,
                                mapper = new FakeMapper(keys["mapper"], size),
                                unitTypes = world.types,
                                viewer = viewer,
                            });
                            return "ok";
                        });
                        break;
                    case "hitAt":
                        t.Case(input, () => Lines.HitText(testers[w[1]].HitAt(Lines.Real(w[2]), Lines.Real(w[3]))));
                        break;
                    case "box":
                        t.Case(input, () => Lines.NumberList(testers[w[1]].UnitsInBox(Lines.Real(w[2]), Lines.Real(w[3]), Lines.Real(w[4]), Lines.Real(w[5]))));
                        break;
                    case "pushView":
                        t.Case(input, () =>
                        {
                            views[w[1]].Push(snapshots[w[2]], Lines.Real(w[3]));
                            return "ok";
                        });
                        break;
                    default:
                        throw new FormatException("unknown hit-test case: " + input);
                }
            }
        }
    }

    // ---------------------------------------------------------------- controller

    internal static class ControllerCases
    {
        /// One harness per section (TS: harness of controllerCases): a controller of viewer 0 on a 64 x 64 map, a view
        /// of speed 1, a sight, and deps that record each call as a line.
        private sealed class Harness
        {
            public MatchView view;
            public Sight sight;
            public Controller controller;
            public readonly List<string> records = new List<string>();
        }

        public static void Produce(OracleSection section, SectionOut t, PlayWorld world)
        {
            Dictionary<string, Snapshot> snapshots = new Dictionary<string, Snapshot>();
            Harness h = null;
            foreach (string line in section.lines)
            {
                if (line.StartsWith("controller ", StringComparison.Ordinal))
                {
                    // controller viewer=0 map=64x64 max=<n>
                    Dictionary<string, string> keys = Lines.Keys(line.Split(' '), 1);
                    h = Create(world, Lines.Int(keys["max"]));
                    t.Line(line);
                    continue;
                }
                if (!Lines.IsCase(line))
                {
                    string name;
                    Snapshot snapshot = Lines.ParseSnapshot(line, out name);
                    snapshots[name] = snapshot;
                    t.Line(line);
                    continue;
                }
                if (h == null) throw new FormatException("a call before the controller line: " + line);
                string input = Lines.InputOf(line);
                Call(t, h, input, ActionOf(h, input, snapshots));
            }
        }

        private static Harness Create(PlayWorld world, int maxUnitsPerPlayer)
        {
            Harness h = new Harness();
            MapSize map = new MapSize { width = 64, height = 64 };
            h.view = ViewModule.CreateMatchView(1);
            h.sight = SightModule.CreateSight(map, world.types, 0);
            List<string> records = h.records;
            ControllerDeps deps = new ControllerDeps
            {
                viewer = 0,
                view = h.view,
                sight = h.sight,
                unitTypes = world.types,
                maxUnitsPerPlayer = maxUnitsPerPlayer,
                map = map,
                send = intent => records.Add(IntentRecord(intent)),
                probe = (request, typeIndex, tileX, tileY) => records.Add("probe " + Lines.N(request) + " " + Lines.N(typeIndex) + " " + Lines.N(tileX) + " " + Lines.N(tileY)),
                marker = (x, z, kind) => records.Add("marker " + Lines.R(x) + " " + Lines.R(z) + " " + kind),
                notify = notice => records.Add("notify " + notice),
            };
            h.controller = ControllerModule.CreateController(deps);
            return h;
        }

        private static string IntentRecord(PlayerIntent intent)
        {
            switch (intent.type)
            {
                case "move":
                case "attackMove":
                    return "send " + intent.type + " " + Lines.Refs(intent.units) + " " + Lines.N(intent.x) + " " + Lines.N(intent.y);
                case "stop":
                    return "send stop " + Lines.Refs(intent.units);
                case "build":
                    return "send build " + Lines.N(intent.typeIndex) + " " + Lines.N(intent.tileX) + " " + Lines.N(intent.tileY);
                case "capture":
                    return "send capture " + Lines.Refs(intent.units) + " " + Lines.N(intent.point);
                case "rally":
                    return "send rally " + Lines.Ref(intent.structure) + " " + Lines.N(intent.x) + " " + Lines.N(intent.y);
                case "attack":
                    return "send attack " + Lines.Refs(intent.units) + " " + Lines.Ref(intent.target);
                case "hold":
                    return "send hold " + Lines.Refs(intent.units);
                case "guard":
                case "patrol":
                case "attackGround":
                    return "send " + intent.type + " " + Lines.Refs(intent.units) + " " + Lines.N(intent.x) + " " + Lines.N(intent.y);
                case "waypoint":
                    return "send waypoint " + Lines.Refs(intent.units) + " " + Lines.N(intent.order) + " " + Lines.N(intent.x) + " " + Lines.N(intent.y)
                        + " " + Lines.Ref(intent.target) + " " + Lines.N(intent.point);
                default:
                    return "send train " + Lines.Ref(intent.structure) + " " + Lines.N(intent.typeIndex);
            }
        }

        private static string ModeText(Mode mode)
        {
            if (mode.kind != "place") return mode.kind;
            string tile = mode.tile == null ? "null" : Lines.N(mode.tile.x) + "," + Lines.N(mode.tile.y);
            return "place:" + Lines.N(mode.typeIndex) + ":" + Lines.N(mode.footprint) + ":" + tile + ":" + (mode.refusal ?? "null");
        }

        /// "<input> => <ok|throws> <records> | sel=<refs> kind=<kind> mode=<mode> rev=<n>".
        private static void Call(SectionOut t, Harness h, string input, Action action)
        {
            h.records.Clear();
            string status = "ok";
            Exception error = null;
            try
            {
                action();
            }
            catch (Exception thrown) when (!SectionOut.IsHarnessError(thrown))
            {
                error = thrown;
                status = "throws";
            }
            Controller c = h.controller;
            string records = h.records.Count == 0 ? "-" : string.Join("; ", h.records);
            if (error != null) t.errors[t.lines.Count] = error;
            t.Line(input + " => " + status + " " + records + " | sel=" + Lines.Refs(c.selection) + " kind=" + c.selectionKind + " mode=" + ModeText(c.mode) + " rev=" + Lines.N(c.revision));
        }

        private static Action ActionOf(Harness h, string input, Dictionary<string, Snapshot> snapshots)
        {
            string[] w = input.Split(' ');
            Controller c = h.controller;
            switch (w[0])
            {
                case "push":
                    return () =>
                    {
                        Snapshot snapshot = snapshots[w[1]];
                        h.view.Push(snapshot, Lines.Real(w[2]));
                        h.sight.Update(snapshot);
                        c.OnSnapshot();
                    };
                case "leftClick": return () => c.LeftClick(Lines.ParseHit(w[1]), Lines.Bool(w[2]));
                case "doubleClick": return () => c.DoubleClick(Lines.ParseHit(w[1]), Lines.Ints(w[2]));
                case "boxSelect": return () => c.BoxSelect(Lines.Ints(w[1]), Lines.Bool(w[2]));
                case "rightClick": return () => c.RightClick(Lines.ParseHit(w[1]), Lines.Bool(w[2]), Lines.Bool(w[3]));
                case "pointerMove": return () => c.PointerMove(Lines.ParseHit(w[1]));
                case "startAttackMove": return () => c.StartAttackMove();
                case "stop": return () => c.Stop();
                case "hold": return () => c.Hold();
                case "startPatrol": return () => c.StartPatrol();
                case "startGuard": return () => c.StartGuard();
                case "startForceFire": return () => c.StartForceFire();
                case "startPlacing": return () => c.StartPlacing(Lines.Int(w[1]));
                case "train": return () => c.Train(Lines.Int(w[1]));
                case "cancel": return () => c.Cancel();
                case "assignGroup": return () => c.AssignGroup(Lines.Int(w[1]));
                case "recallGroup": return () => c.RecallGroup(Lines.Int(w[1]));
                case "onProbe": return () => c.OnProbe(Lines.Int(w[1]), w[2] == "null" ? null : w[2]);
                case "orderTo": return () => c.OrderTo(Lines.Real(w[1]), Lines.Real(w[2]));
                case "capturePointAt": return () => h.records.Add("point " + Lines.N(c.CapturePointAt(Lines.ParseHit(w[1]))));
                default: throw new FormatException("unknown controller call: " + input);
            }
        }
    }

    // ---------------------------------------------------------------- small modules

    internal static class SmallCases
    {
        public static void ConvertCases(OracleSection section, SectionOut t)
        {
            foreach (string line in section.lines)
            {
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "toWorld": t.Case(input, () => Lines.R(ConvertModule.ToWorld(Lines.Real(w[1])))); break;
                    case "toFixedPoint": t.Case(input, () => Lines.N(ConvertModule.ToFixedPoint(Lines.Real(w[1]), Lines.Int(w[2])))); break;
                    case "facing": t.Case(input, () => Lines.R(ConvertModule.FacingToRadians(Lines.Int(w[1])))); break;
                    default: throw new FormatException("unknown convert case: " + input);
                }
            }
        }

        public static void HeightfieldCases(OracleSection section, SectionOut t)
        {
            Dictionary<string, MapRender> maps = new Dictionary<string, MapRender>();
            Dictionary<string, Heightfield> fields = new Dictionary<string, Heightfield>();
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line))
                {
                    string name;
                    MapRender map = Lines.ParseMap(line, out name);
                    maps[name] = map;
                    t.Line(line);
                    continue;
                }
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "field":
                        t.Case(input, () =>
                        {
                            Heightfield ground = HeightfieldModule.CreateHeightfield(maps[w[1]]);
                            fields[w[1]] = ground;
                            return "width=" + Lines.N(ground.width) + " height=" + Lines.N(ground.height) + " max=" + Lines.R(ground.maxHeight)
                                + " water=" + Lines.R(ground.waterHeight) + " corners=" + Lines.RealList(ground.corners);
                        });
                        break;
                    case "heightAt":
                        t.Case(input, () => Lines.R(fields[w[1]].HeightAt(Lines.Real(w[2]), Lines.Real(w[3]))));
                        break;
                    default:
                        throw new FormatException("unknown heightfield case: " + input);
                }
            }
        }

        /// The map lines define the grounds (TS: field(name, map) builds the heightfield at once).
        public static void PickingCases(OracleSection section, SectionOut t)
        {
            Dictionary<string, Heightfield> fields = new Dictionary<string, Heightfield>();
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line))
                {
                    string name;
                    MapRender map = Lines.ParseMap(line, out name);
                    fields[name] = HeightfieldModule.CreateHeightfield(map);
                    t.Line(line);
                    continue;
                }
                // pick <map> <ox,oy,oz> <dx,dy,dz>
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                if (w[0] != "pick") throw new FormatException("unknown picking case: " + input);
                t.Case(input, () =>
                {
                    GroundPoint point = PickingModule.PickGround(Lines.Reals(w[2]), Lines.Reals(w[3]), fields[w[1]]);
                    return point == null ? "null" : Lines.R(point.x) + " " + Lines.R(point.z);
                });
            }
        }

        public static void MinimapCases(OracleSection section, SectionOut t)
        {
            Dictionary<string, MapRender> maps = new Dictionary<string, MapRender>();
            Dictionary<string, MinimapLayout> layouts = new Dictionary<string, MinimapLayout>();
            foreach (string line in section.lines)
            {
                if (line.StartsWith("layout ", StringComparison.Ordinal))
                {
                    // layout <name> size= mapWidth= mapHeight=
                    string[] words = line.Split(' ');
                    Dictionary<string, string> keys = Lines.Keys(words, 2);
                    layouts[words[1]] = new MinimapLayout { size = Lines.Real(keys["size"]), mapWidth = Lines.Real(keys["mapWidth"]), mapHeight = Lines.Real(keys["mapHeight"]) };
                    t.Line(line);
                    continue;
                }
                if (!Lines.IsCase(line))
                {
                    string name;
                    MapRender map = Lines.ParseMap(line, out name);
                    maps[name] = map;
                    t.Line(line);
                    continue;
                }
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "w2m":
                        t.Case(input, () => Lines.RealList(MinimapModelModule.WorldToMinimap(layouts[w[1]], Lines.Real(w[2]), Lines.Real(w[3]))));
                        break;
                    case "m2w":
                        t.Case(input, () =>
                        {
                            GroundPoint point = MinimapModelModule.MinimapToWorld(layouts[w[1]], Lines.Real(w[2]), Lines.Real(w[3]));
                            return Lines.R(point.x) + " " + Lines.R(point.z);
                        });
                        break;
                    case "base":
                        t.Case(input, () => Lines.NumberList(MinimapModelModule.MinimapBase(maps[w[1]])));
                        break;
                    default:
                        throw new FormatException("unknown minimap case: " + input);
                }
            }
        }

        public static void PacerCases(OracleSection section, SectionOut t)
        {
            Pacer pacer = null;
            foreach (string line in section.lines)
            {
                if (line.StartsWith("total speed=", StringComparison.Ordinal))
                {
                    // TS: wakes of the current pacer at 4, 8, ..., 2000 ms; the sum of their ticks.
                    string head = line.Substring(0, line.LastIndexOf(' '));
                    long total = 0;
                    for (int now = 4; now <= 2000; now += 4) total += pacer.Wake(now).ticks;
                    t.Line(head + " " + Lines.N(total));
                    continue;
                }
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "pacer":
                        t.Case(input, () =>
                        {
                            pacer = PacerModule.CreatePacer(Lines.SpeedOf(w[1]), Lines.Real(w[2]));
                            return "ok";
                        });
                        break;
                    case "wake":
                        t.Case(input, () =>
                        {
                            WakePlan plan = pacer.Wake(Lines.Real(w[1]));
                            return plan.kind == "ticks" ? "ticks " + Lines.N(plan.ticks) : "budget " + Lines.R(plan.untilMs);
                        });
                        break;
                    case "setSpeed":
                        t.Case(input, () =>
                        {
                            pacer.SetSpeed(Lines.SpeedOf(w[1]));
                            return "ok";
                        });
                        break;
                    case "pause":
                        t.Case(input, () =>
                        {
                            pacer.SetPaused(Lines.Bool(w[1]), Lines.Real(w[2]));
                            return "ok";
                        });
                        break;
                    case "state":
                        t.Case(input, () => "speed=" + Lines.Speed(pacer.speed) + " paused=" + Lines.B(pacer.paused) + " delay=" + Lines.N(pacer.NextDelayMs()));
                        break;
                    default:
                        throw new FormatException("unknown pacer case: " + input);
                }
            }
        }

        public static void ProbeGateCases(OracleSection section, SectionOut t)
        {
            ProbeGate gate = null;
            int barracks = Rts.Data.MatchDataModule.MatchTypeIndex("usa_training_ground");
            foreach (string line in section.lines)
            {
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "gate":
                        t.Case(input, () =>
                        {
                            gate = ProbeGateModule.CreateProbeGate();
                            return "ok";
                        });
                        break;
                    case "scheduled":
                        // TS: intentOf(type): the gate reads only the type.
                        t.Case(input, () =>
                        {
                            gate.Scheduled(IntentOf(w[1], barracks), Lines.Int(w[2]));
                            return "ok";
                        });
                        break;
                    case "ask":
                        t.Case(input, () =>
                        {
                            PlayRequest probe = new PlayRequest { kind = "probe", request = Lines.Int(w[1]), typeIndex = barracks, tileX = 1, tileY = 2 };
                            return Requests(gate.Ask(probe, Lines.Int(w[2])));
                        });
                        break;
                    case "release":
                        t.Case(input, () => Requests(gate.Release(Lines.Int(w[1]))));
                        break;
                    default:
                        throw new FormatException("unknown probe-gate case: " + input);
                }
            }
        }

        private static PlayerIntent IntentOf(string type, int barracks)
        {
            EntityRef unit = new EntityRef { id = 1, serial = 1 };
            if (type == "build") return new PlayerIntent { type = type, typeIndex = barracks, tileX = 1, tileY = 2 };
            if (type == "train") return new PlayerIntent { type = type, structure = new EntityRef { id = 0, serial = 1 }, typeIndex = 2 };
            if (type == "stop") return new PlayerIntent { type = type, units = new[] { unit } };
            return new PlayerIntent { type = type, units = new[] { unit }, x = 0, y = 0 };
        }

        private static string Requests(List<PlayRequest> probes)
        {
            List<int> requests = new List<int>();
            foreach (PlayRequest probe in probes) requests.Add(probe.request);
            return Lines.NumberList(requests);
        }
    }

    // ---------------------------------------------------------------- replay

    internal static class ReplayCases
    {
        /// "json <label> <text>" defines a replay file (written by JSON.stringify in Node); "check <label>" runs it.
        public static void Produce(OracleSection section, SectionOut t, PlayWorld world)
        {
            Dictionary<string, string> files = new Dictionary<string, string>();
            foreach (string line in section.lines)
            {
                if (line.StartsWith("json ", StringComparison.Ordinal))
                {
                    int space = line.IndexOf(' ', 5);
                    files[line.Substring(5, space - 5)] = line.Substring(space + 1);
                    t.Line(line);
                    continue;
                }
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                if (w[0] != "check") throw new FormatException("unknown replay case: " + input);
                t.Case(input, () =>
                {
                    JsonValue replay = JsonValue.Parse(files[w[1]]);
                    ReplayCheck result = ReplayModule.RunReplay(replay, world.map, world.mapSources, PlayWorld.CreateAi);
                    string mismatch = result.mismatch == null
                        ? "null"
                        : Lines.N(result.mismatch.tick) + ":" + Lines.N(result.mismatch.expected) + ":" + Lines.N(result.mismatch.actual);
                    return "ok=" + Lines.B(result.ok) + " mismatch=" + mismatch + " finalHash=" + Lines.N(result.finalHash) + " result=" + Lines.Result(result.result);
                });
            }
        }
    }
}
