// The test of the part "feed" (docs/unity/unity-layer.md, section 7.7): Rts.Run.MatchFeed and Rts.Run.FeedGeometry.
//
// 1. Against dotnet/oracle/run/feed.txt, which tools/port/run-oracles/feed.mjs writes from the TypeScript code. The
//    line formats are described at the top of that file. A word "key=value" must be equal; a bare integer word is a
//    real that went through Sin, Cos, Atan2 or Sqrt and may differ by 2 micro-units (the tolerant comparison).
// 2. Hand checks with expected values worked out by hand: colours, crystal pieces, clip names, slot phases, the
//    quaternion branches, the facing interpolation, the turret direction, the growth of the arrays, errors, Clear.
// 3. The form of every frame of the watched sessions: finite values, unit quaternions, phases and bars in range.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using Rts.Play;
using Rts.Run;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class RunFeedTest
    {
        private const string KEY = "feed";
        private const string FRAMES_HEADER = "frames watch viewer ";
        private const int SEED = 4;
        private const int WATCH_MAX_TICKS = 54000;
        private const double EXACT = 1e-12;
        private const int MAX_FORM_PROBLEMS = 20;

        public static void Run(string root, Report report)
        {
            List<string> formProblems = new List<string>();
            OracleText oracle = RunTestTools.ReadOracle(root, KEY, report);
            if (oracle != null)
            {
                int framesChecked = 0;
                ProducedText produced = Produce(root, oracle, formProblems, ref framesChecked);
                RunTestTools.Compare(report, KEY, oracle, produced, true);
                report.Check(framesChecked > 0 && formProblems.Count == 0, "feed: form of the watched frames",
                    framesChecked + " frames checked; " + string.Join("; ", formProblems));
            }
            HandChecks(report);
        }

        // ---------------------------------------------------------------- oracle sections

        private static ProducedText Produce(string root, OracleText oracle, List<string> formProblems, ref int framesChecked)
        {
            ProducedText produced = new ProducedText();
            List<OracleSection> frameSections = new List<OracleSection>();
            List<SectionOut> frameOutputs = new List<SectionOut>();
            foreach (OracleSection section in oracle.sections)
            {
                SectionOut output = produced.Section(section.header);
                if (section.header.StartsWith(FRAMES_HEADER, StringComparison.Ordinal))
                {
                    frameSections.Add(section);
                    frameOutputs.Add(output);
                    continue;
                }
                try
                {
                    ProduceSection(section, output);
                }
                catch (Exception error)
                {
                    output.fault = error;
                }
            }
            if (frameSections.Count > 0)
            {
                try
                {
                    framesChecked = ProduceFrames(root, frameSections, frameOutputs, formProblems);
                }
                catch (Exception error)
                {
                    foreach (SectionOut output in frameOutputs) output.fault = error;
                }
            }
            return produced;
        }

        private static void ProduceSection(OracleSection section, SectionOut t)
        {
            switch (section.header)
            {
                case "kinds":
                    foreach (string line in section.lines) KindCase(t, Lines.InputOf(line));
                    break;
                case "slot phase":
                    foreach (string line in section.lines) PhaseCase(t, Lines.InputOf(line));
                    break;
                case "colours":
                    foreach (string line in section.lines) ColourCase(t, Lines.InputOf(line));
                    break;
                case "vehicle basis":
                    BasisSection(section, t);
                    break;
                case "upright":
                    foreach (string line in section.lines) UprightCase(t, Lines.InputOf(line));
                    break;
                case "cases":
                    CaseSection(section, t);
                    break;
                default:
                    throw new FormatException("unknown feed section: " + section.header);
            }
        }

        private static void KindCase(SectionOut t, string input)
        {
            if (!input.StartsWith("kind ", StringComparison.Ordinal)) throw new FormatException("unknown kinds case: " + input);
            string typeId = input.Substring("kind ".Length);
            t.Case(input, () =>
            {
                int kind = MatchFeed.KindOfTypeId(typeId);
                return "k=" + (kind == MatchFeed.KIND_NONE ? "none" : Lines.N(kind));
            });
        }

        private static void PhaseCase(SectionOut t, string input)
        {
            string[] w = input.Split(' ');
            if (w[0] != "phase") throw new FormatException("unknown slot phase case: " + input);
            int slot = Lines.Int(w[1]);
            t.Case(input, () => "p=" + Lines.R(MatchFeed.SlotPhase(slot)));
        }

        private static void ColourCase(SectionOut t, string input)
        {
            string[] w = input.Split(' ');
            switch (w[0])
            {
                case "team":
                    {
                        int owner = Lines.Int(w[1]);
                        t.Case(input, () => "c=" + Hex(MatchFeed.TeamColour(owner)));
                        break;
                    }
                case "shade":
                    {
                        uint rgba = ParseHex(w[1]);
                        double factor = Lines.Real(w[2]);
                        t.Case(input, () => "c=" + Hex(MatchFeed.ShadeColour(rgba, factor)));
                        break;
                    }
                default:
                    throw new FormatException("unknown colours case: " + input);
            }
        }

        private static void BasisSection(OracleSection section, SectionOut t)
        {
            Dictionary<string, Heightfield> grounds = new Dictionary<string, Heightfield>();
            foreach (string line in section.lines)
            {
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "map":
                        {
                            string name;
                            MapRender map = Lines.ParseMap(line, out name);
                            grounds[name] = HeightfieldModule.CreateHeightfield(map);
                            t.Line(line);
                            break;
                        }
                    case "basis":
                        {
                            Heightfield ground = grounds[w[1]];
                            double x = Lines.Real(w[2]);
                            double z = Lines.Real(w[3]);
                            double facing = Lines.Real(w[4]);
                            t.Case(input, () => "y " + Lines.R(ground.HeightAt(x, z)) + " " + AxesText(VehicleRotation(ground, x, z, facing)));
                            break;
                        }
                    case "turret":
                        {
                            Heightfield ground = grounds[w[1]];
                            double x = Lines.Real(w[2]);
                            double z = Lines.Real(w[3]);
                            double facing = Lines.Real(w[4]);
                            double aim = Lines.Real(w[5]);
                            t.Case(input, () =>
                            {
                                double[] hull = VehicleRotation(ground, x, z, facing);
                                double[] turret = TurretRotation(hull, FeedGeometry.YawDegreesOfRadians(aim - facing));
                                double[] forward = new double[3];
                                FeedGeometry.Rotate(turret, 1, 0, 0, forward);
                                return "turret " + Lines.R(forward[0]) + " " + Lines.R(forward[1]) + " " + Lines.R(forward[2]);
                            });
                            break;
                        }
                    default:
                        throw new FormatException("unknown vehicle basis case: " + input);
                }
            }
        }

        private static void UprightCase(SectionOut t, string input)
        {
            string[] w = input.Split(' ');
            if (w[0] != "upright") throw new FormatException("unknown upright case: " + input);
            double yaw = Lines.Real(w[1]);
            t.Case(input, () =>
            {
                double[] basis = new double[9];
                double[] rotation = new double[4];
                FeedGeometry.UprightBasis(yaw, basis);
                FeedGeometry.QuaternionOfBasis(basis, rotation);
                return AxesText(rotation);
            });
        }

        private static double[] VehicleRotation(Heightfield ground, double x, double z, double facing)
        {
            double[] basis = new double[9];
            double[] rotation = new double[4];
            FeedGeometry.VehicleBasis(ground.HeightAt, x, z, facing, basis);
            FeedGeometry.QuaternionOfBasis(basis, rotation);
            return rotation;
        }

        /// The hull rotation times Quaternion.Euler(0, yawDegrees, 0): the turret turned about the hull's up axis.
        private static double[] TurretRotation(double[] hull, double yawDegrees)
        {
            double half = yawDegrees * Math.PI / 360;
            double[] yaw = { 0, Math.Sin(half), 0, Math.Cos(half) };
            double[] turret = new double[4];
            FeedGeometry.Multiply(hull, yaw, turret);
            return turret;
        }

        /// "forward R R R up R R R side R R R": the model axes rotated by the quaternion.
        private static string AxesText(double[] rotation)
        {
            StringBuilder text = new StringBuilder();
            string[] names = { "forward", "up", "side" };
            double[] axis = new double[3];
            for (int k = 0; k < 3; k++)
            {
                FeedGeometry.Rotate(rotation, k == 0 ? 1 : 0, k == 1 ? 1 : 0, k == 2 ? 1 : 0, axis);
                if (k > 0) text.Append(' ');
                text.Append(names[k]).Append(' ').Append(Lines.R(axis[0])).Append(' ').Append(Lines.R(axis[1])).Append(' ').Append(Lines.R(axis[2]));
            }
            return text.ToString();
        }

        // ---------------------------------------------------------------- section "cases"

        private sealed class Scene
        {
            public MatchView view;
            public Sight sight;
            public MatchFeed feed;
        }

        private sealed class CaseState
        {
            public readonly Dictionary<string, MapRender> maps = new Dictionary<string, MapRender>();
            public readonly Dictionary<string, UnitTypeDef[]> typeLists = new Dictionary<string, UnitTypeDef[]>();
            public readonly Dictionary<string, ResourceNode[]> nodeLists = new Dictionary<string, ResourceNode[]>();
            public readonly Dictionary<string, Snapshot> snapshots = new Dictionary<string, Snapshot>();
            public readonly Dictionary<string, Scene> scenes = new Dictionary<string, Scene>();
        }

        private static void CaseSection(OracleSection section, SectionOut t)
        {
            CaseState state = new CaseState();
            state.typeLists["match"] = Rts.Data.MatchDataModule.MATCH_UNIT_TYPES;
            foreach (string line in section.lines)
            {
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "map":
                        {
                            string name;
                            MapRender map = Lines.ParseMap(line, out name);
                            state.maps[name] = map;
                            t.Line(line);
                            break;
                        }
                    case "types":
                        state.typeLists[w[1]] = ParseTypes(w[2]);
                        t.Line(line);
                        break;
                    case "nodes":
                        state.nodeLists[w[1]] = ParseNodes(w[2]);
                        t.Line(line);
                        break;
                    case "snapshot":
                        {
                            string name;
                            Snapshot snapshot = Lines.ParseSnapshot(line, out name);
                            state.snapshots[name] = snapshot;
                            t.Line(line);
                            break;
                        }
                    case "setup":
                        t.Case(input, () => Setup(state, w));
                        break;
                    case "push":
                    case "pushview":
                        {
                            Scene scene = state.scenes[w[1]];
                            Snapshot snapshot = state.snapshots[w[2]];
                            scene.view.Push(snapshot, Lines.Real(w[3]));
                            if (w[0] == "push") scene.sight.Update(snapshot);
                            t.Line(line);
                            break;
                        }
                    case "frame":
                        {
                            Scene scene = state.scenes[w[1]];
                            Frame(t, input, scene.view, scene.feed, Lines.Real(w[2]), Lines.Real(w[3]));
                            break;
                        }
                    case "u":
                    case "st":
                    case "rs":
                        // Entry lines: Frame writes them from the C# run.
                        break;
                    default:
                        throw new FormatException("unknown feed case: " + input);
                }
            }
        }

        /// "setup <scene> map= types= nodes= viewer= speed=": a view, a sight, a ground and a feed.
        private static string Setup(CaseState state, string[] w)
        {
            Dictionary<string, string> keys = Lines.Keys(w, 2);
            MapRender map = state.maps[keys["map"]];
            UnitTypeDef[] types = state.typeLists[keys["types"]];
            ResourceNode[] nodes = state.nodeLists[keys["nodes"]];
            int? viewer = Lines.Viewer(keys["viewer"]);
            int speed = Lines.Int(keys["speed"]);
            Scene scene = new Scene { view = ViewModule.CreateMatchView(speed) };
            scene.sight = SightModule.CreateSight(new MapSize { width = map.width, height = map.height }, types, viewer);
            scene.feed = new MatchFeed(scene.view, scene.sight, HeightfieldModule.CreateHeightfield(map), types, nodes);
            state.scenes[w[1]] = scene;
            return "ok";
        }

        /// "<id>:<maxHp>:<footprint or ->:<build ticks or ->,...": the fields that the feed and a spectator's sight read.
        private static UnitTypeDef[] ParseTypes(string text)
        {
            string[] items = text.Split(',');
            UnitTypeDef[] types = new UnitTypeDef[items.Length];
            for (int i = 0; i < items.Length; i++)
            {
                string[] f = items[i].Split(':');
                if (f.Length != 4) throw new FormatException("a type is id:maxHp:footprint:ticks, got " + items[i]);
                types[i] = new UnitTypeDef
                {
                    id = f[0],
                    maxHp = Lines.Int(f[1]),
                    structure = f[2] == "-" ? null : new StructureDef { footprint = Lines.Int(f[2]) },
                    build = f[3] == "-" ? null : new BuildDef { ticks = Lines.Int(f[3]) },
                };
            }
            return types;
        }

        /// "<tileX>:<tileY>:<amount>,..." or "-".
        private static ResourceNode[] ParseNodes(string text)
        {
            if (text == "-") return new ResourceNode[0];
            string[] items = text.Split(',');
            ResourceNode[] nodes = new ResourceNode[items.Length];
            for (int i = 0; i < items.Length; i++)
            {
                int[] f = Lines.Ints(items[i].Replace(':', ','));
                if (f.Length != 3) throw new FormatException("a node is tileX:tileY:amount, got " + items[i]);
                nodes[i] = new ResourceNode { tileX = f[0], tileY = f[1], amount = f[2] };
            }
            return nodes;
        }

        /// "<input> => <summary>" and the entry lines, or "<input> => throws". Returns true when the update ran.
        private static bool Frame(SectionOut t, string input, MatchView view, MatchFeed feed, double nowMs, double stepMs)
        {
            bool done = false;
            t.Case(input, () =>
            {
                double alpha = view.Alpha(nowMs);
                feed.Update(alpha, stepMs);
                done = true;
                return "alpha=" + Lines.R(alpha) + " seconds=" + Lines.R(feed.animationSeconds) + " units=" + Lines.N(feed.units.count)
                    + " structures=" + Lines.N(feed.structures.count) + " shown=" + Lines.N(ShownCount(feed.resources));
            });
            if (done) EntryLines(t, feed);
            return done;
        }

        private static int ShownCount(FeedResources resources)
        {
            int shown = 0;
            for (int i = 0; i < resources.count; i++)
            {
                if (resources.shown[i]) shown++;
            }
            return shown;
        }

        private static void EntryLines(SectionOut t, MatchFeed feed)
        {
            FeedUnits u = feed.units;
            double[] rotation = new double[4];
            for (int i = 0; i < u.count; i++)
            {
                rotation[0] = u.rotX[i];
                rotation[1] = u.rotY[i];
                rotation[2] = u.rotZ[i];
                rotation[3] = u.rotW[i];
                t.Line("u " + Lines.N(u.id[i]) + ":" + Lines.N(u.serial[i]) + " key=" + Lines.N(u.key[i]) + " t=" + Lines.N(u.typeIndex[i])
                    + " k=" + Lines.N(u.kind[i]) + " o=" + Lines.N(u.owner[i]) + " s=" + Lines.N(u.state[i]) + " r=" + Lines.N(u.row[i])
                    + " c=" + Hex(u.colour[i]) + " x=" + Lines.R(u.x[i]) + " y=" + Lines.R(u.y[i]) + " z=" + Lines.R(u.z[i])
                    + " clip=" + Lines.N(u.clip[i]) + " phase=" + Lines.R(u.clipPhase[i]) + " health=" + Lines.R(u.health[i])
                    + " yaw " + Lines.R(u.yawDegrees[i]) + " aim " + Lines.R(u.aimRadians[i]) + " turret " + Lines.R(u.turretYawDegrees[i])
                    + " " + AxesText(rotation));
            }
            FeedStructures s = feed.structures;
            for (int j = 0; j < s.count; j++)
            {
                t.Line("st " + Lines.N(s.id[j]) + ":" + Lines.N(s.serial[j]) + " key=" + Lines.N(s.key[j]) + " t=" + Lines.N(s.typeIndex[j])
                    + " o=" + Lines.N(s.owner[j]) + " cur=" + Lines.B(s.current[j]) + " r=" + Lines.N(s.row[j]) + " c=" + Hex(s.colour[j])
                    + " x=" + Lines.R(s.x[j]) + " y=" + Lines.R(s.y[j]) + " z=" + Lines.R(s.z[j]) + " grow=" + Lines.R(s.grow[j])
                    + " slab=" + Lines.R(s.slabCentreY[j]) + "," + Lines.R(s.slabHeight[j]) + "," + Lines.R(s.slabSide[j])
                    + " mat=" + Lines.N(s.slabMaterial[j]) + " health=" + Lines.R(s.health[j]) + " build=" + Lines.R(s.construction[j]));
            }
            FeedResources r = feed.resources;
            for (int i = 0; i < r.count; i++)
            {
                if (!r.shown[i])
                {
                    t.Line("rs " + Lines.N(i) + " shown=false x=- y=- z=- scale=- yaw=- amount=-");
                    continue;
                }
                t.Line("rs " + Lines.N(i) + " shown=true x=" + Lines.R(r.x[i]) + " y=" + Lines.R(r.y[i]) + " z=" + Lines.R(r.z[i])
                    + " scale=" + Lines.R(r.scale[i]) + " yaw=" + Lines.R(r.yawDegrees[i]) + " amount=" + Lines.R(r.amount[i]));
            }
        }

        // ---------------------------------------------------------------- sections "frames watch viewer ..."

        private sealed class FrameInput
        {
            public int tick;
            public string input;
            public double nowMs;
            public double stepMs;
        }

        private sealed class FrameRun
        {
            public string name;
            public SectionOut output;
            public Sight sight;
            public MatchFeed feed;
            public readonly List<FrameInput> frames = new List<FrameInput>();
            public int next;
        }

        /// The watched session of seed 4, as feed.mjs runs it: every tick a snapshot into one view (speed 1) at
        /// tick * 100 / 3 ms and into the sight of each section's viewer; the frames of each section at their tick.
        /// Returns the number of frames whose form was checked.
        private static int ProduceFrames(string root, List<OracleSection> sections, List<SectionOut> outputs, List<string> formProblems)
        {
            PlayWorld world = new PlayWorld(root);
            MatchView view = ViewModule.CreateMatchView(1);
            List<FrameRun> runs = new List<FrameRun>();
            for (int s = 0; s < sections.Count; s++)
            {
                OracleSection section = sections[s];
                FrameRun run = new FrameRun { name = section.header, output = outputs[s] };
                Heightfield ground = null;
                foreach (string line in section.lines)
                {
                    string input = Lines.InputOf(line);
                    string[] w = input.Split(' ');
                    if (w[0] == "heights")
                    {
                        if (ground != null) throw new FormatException(section.header + ": a second heights line");
                        ground = HeightfieldModule.CreateHeightfield(ParseHeights(w));
                        run.output.Line(line);
                    }
                    else if (w[0] == "frame")
                    {
                        run.frames.Add(new FrameInput { tick = Lines.Int(w[1]), input = input, nowMs = Lines.Real(w[2]), stepMs = Lines.Real(w[3]) });
                    }
                    else if (w[0] != "u" && w[0] != "st" && w[0] != "rs")
                    {
                        throw new FormatException("unknown frames line: " + input);
                    }
                }
                if (ground == null) throw new FormatException(section.header + ": no heights line");
                int? viewer = Lines.Viewer(section.header.Substring(FRAMES_HEADER.Length));
                run.sight = SightModule.CreateSight(world.mapSize, world.types, viewer);
                run.feed = new MatchFeed(view, run.sight, ground, world.types, world.map.resources);
                runs.Add(run);
            }

            SessionOptions options = new SessionOptions
            {
                seed = SEED,
                map = world.map,
                mapSources = world.mapSources,
                humanPlayer = null,
                maxTicks = WATCH_MAX_TICKS,
            };
            Session session = SessionModule.CreateSession(options, PlayWorld.CreateAi);
            int checkedFrames = 0;
            for (;;)
            {
                int tick = session.world.tick;
                Snapshot snapshot = SnapshotModule.TakeSnapshot(session);
                view.Push(snapshot, (double)(tick * 100) / 3);
                foreach (FrameRun run in runs) run.sight.Update(snapshot);
                bool waiting = false;
                foreach (FrameRun run in runs)
                {
                    while (run.next < run.frames.Count && run.frames[run.next].tick <= tick)
                    {
                        FrameInput frame = run.frames[run.next];
                        if (frame.tick < tick) throw new FormatException(run.name + ": the frame ticks do not ascend at " + frame.input);
                        if (Frame(run.output, frame.input, view, run.feed, frame.nowMs, frame.stepMs))
                        {
                            CheckForm(run.feed, run.name + " tick " + tick, formProblems);
                            checkedFrames++;
                        }
                        run.next++;
                    }
                    if (run.next < run.frames.Count) waiting = true;
                }
                if (!waiting || session.over) break;
                session.Step();
            }
            return checkedFrames;
        }

        /// "heights <name> width= height= water= runs=<value>x<count>,...": a MapRender with these heights, all grass,
        /// every tile passable (the heightfield reads only the heights).
        private static MapRender ParseHeights(string[] w)
        {
            Dictionary<string, string> keys = Lines.Keys(w, 2);
            int width = Lines.Int(keys["width"]);
            int height = Lines.Int(keys["height"]);
            byte[] heights = ParseRuns(keys["runs"]);
            if (heights.Length != width * height) throw new FormatException("heights: " + heights.Length + " values for " + width + " x " + height);
            byte[] blend = new byte[width * height * 4];
            byte[] passable = new byte[width * height];
            for (int tile = 0; tile < width * height; tile++)
            {
                blend[tile * 4] = 255;
                blend[tile * 4 + 3] = 255;
                passable[tile] = 1;
            }
            return new MapRender { width = width, height = height, heights = heights, blend = blend, passable = passable, waterLevel = Lines.Real(keys["water"]) };
        }

        /// The text of runs() of format.mjs: "<value>x<count>,...".
        private static byte[] ParseRuns(string text)
        {
            List<byte> values = new List<byte>();
            if (text == "-") return values.ToArray();
            foreach (string part in text.Split(','))
            {
                int x = part.IndexOf('x');
                if (x < 0) throw new FormatException("not a run: " + part);
                int value = Lines.Int(part.Substring(0, x));
                int count = Lines.Int(part.Substring(x + 1));
                if (value < 0 || value > 255 || count < 1) throw new FormatException("not a run: " + part);
                for (int k = 0; k < count; k++) values.Add((byte)value);
            }
            return values.ToArray();
        }

        // ---------------------------------------------------------------- form

        /// The form rules of the feed's arrays, for the entries below each count: finite values, unit quaternions,
        /// phases in [0, 1), bars and progress in range, and the keys and materials that the display driver reads.
        private static void CheckForm(MatchFeed feed, string where, List<string> problems)
        {
            FeedUnits u = feed.units;
            for (int i = 0; i < u.count; i++)
            {
                double[] values = { u.x[i], u.y[i], u.z[i], u.yawDegrees[i], u.rotX[i], u.rotY[i], u.rotZ[i], u.rotW[i], u.turretYawDegrees[i], u.aimRadians[i], u.clipPhase[i], u.health[i] };
                if (!AllFinite(values)) Problem(problems, where, "unit " + i + " has a value that is not finite");
                double length = Math.Sqrt(u.rotX[i] * u.rotX[i] + u.rotY[i] * u.rotY[i] + u.rotZ[i] * u.rotZ[i] + u.rotW[i] * u.rotW[i]);
                if (Math.Abs(length - 1) > 1e-9) Problem(problems, where, "unit " + i + " has a quaternion of length " + length);
                if (!(u.clipPhase[i] >= 0 && u.clipPhase[i] < 1)) Problem(problems, where, "unit " + i + " has the phase " + u.clipPhase[i]);
                if (!(u.health[i] == MatchFeed.NO_BAR || (u.health[i] > 0 && u.health[i] < 1))) Problem(problems, where, "unit " + i + " has the health " + u.health[i]);
                if (u.clip[i] < MatchFeed.CLIP_IDLE || u.clip[i] > MatchFeed.CLIP_FIRE) Problem(problems, where, "unit " + i + " has the clip " + u.clip[i]);
                if (u.kind[i] < 0 || u.kind[i] >= MatchFeed.KIND_COUNT) Problem(problems, where, "unit " + i + " has the kind " + u.kind[i]);
                if (u.key[i] != MatchFeed.KeyOf(u.id[i], u.serial[i])) Problem(problems, where, "unit " + i + " has a key that is not KeyOf(id, serial)");
            }
            FeedStructures s = feed.structures;
            for (int j = 0; j < s.count; j++)
            {
                double[] values = { s.x[j], s.y[j], s.z[j], s.grow[j], s.slabCentreY[j], s.slabHeight[j], s.slabSide[j], s.health[j], s.construction[j] };
                if (!AllFinite(values)) Problem(problems, where, "structure " + j + " has a value that is not finite");
                if (!(s.health[j] == MatchFeed.NO_BAR || (s.health[j] >= 0 && s.health[j] <= 1))) Problem(problems, where, "structure " + j + " has the health " + s.health[j]);
                if (!(s.construction[j] == MatchFeed.COMPLETE || (s.construction[j] >= 0 && s.construction[j] <= 1))) Problem(problems, where, "structure " + j + " has the progress " + s.construction[j]);
                if (!(s.grow[j] >= MatchFeed.GROW_START && s.grow[j] <= 1)) Problem(problems, where, "structure " + j + " has the growth " + s.grow[j]);
                if (s.slabMaterial[j] != MatchMaterials.SLAB && s.slabMaterial[j] != MatchMaterials.SLAB_REMEMBERED) Problem(problems, where, "structure " + j + " has the slab material " + s.slabMaterial[j]);
                if (s.current[j] != (s.row[j] >= 0)) Problem(problems, where, "structure " + j + " has current " + s.current[j] + " and row " + s.row[j]);
                if (!(s.slabHeight[j] > 0)) Problem(problems, where, "structure " + j + " has the slab height " + s.slabHeight[j]);
            }
            FeedResources r = feed.resources;
            for (int i = 0; i < r.count; i++)
            {
                if (!r.shown[i]) continue;
                double[] values = { r.x[i], r.y[i], r.z[i], r.scale[i], r.yawDegrees[i], r.amount[i] };
                if (!AllFinite(values)) Problem(problems, where, "node " + i + " has a value that is not finite");
                if (!(r.scale[i] >= MatchFeed.PILE_MIN_SCALE && r.scale[i] <= 1)) Problem(problems, where, "node " + i + " has the scale " + r.scale[i]);
                if (!(r.amount[i] >= 0 && r.amount[i] <= 1)) Problem(problems, where, "node " + i + " has the amount " + r.amount[i]);
            }
        }

        private static bool AllFinite(double[] values)
        {
            foreach (double value in values)
            {
                if (double.IsNaN(value) || double.IsInfinity(value)) return false;
            }
            return true;
        }

        private static void Problem(List<string> problems, string where, string text)
        {
            if (problems.Count < MAX_FORM_PROBLEMS) problems.Add(where + ": " + text);
        }

        // ---------------------------------------------------------------- hand checks

        /// A view, a sight and a feed on a flat map of the match's unit types.
        private sealed class Rig
        {
            public MatchView view;
            public Sight sight;
            public MatchFeed feed;

            public Rig(int side, byte level, int? viewer, ResourceNode[] nodes)
            {
                byte[] heights = new byte[side * side];
                for (int tile = 0; tile < heights.Length; tile++) heights[tile] = level;
                MapRender map = new MapRender
                {
                    width = side,
                    height = side,
                    heights = heights,
                    blend = new byte[side * side * 4],
                    passable = new byte[side * side],
                    waterLevel = 0,
                };
                view = ViewModule.CreateMatchView(1);
                sight = SightModule.CreateSight(new MapSize { width = side, height = side }, Types, viewer);
                feed = new MatchFeed(view, sight, HeightfieldModule.CreateHeightfield(map), Types, nodes);
            }

            /// The snapshot line of PlayTest (Lines.ParseSnapshot) into the view and the sight.
            public void Push(int tick, string resources, string entities, double nowMs)
            {
                string name;
                Snapshot snapshot = Lines.ParseSnapshot("snapshot hand tick=" + tick + " over=false credits=0,0 rejected=0,0 defeated=0,0 resources=" + resources
                    + " entities=" + entities, out name);
                view.Push(snapshot, nowMs);
                sight.Update(snapshot);
            }
        }

        private static UnitTypeDef[] Types
        {
            get { return Rts.Data.MatchDataModule.MATCH_UNIT_TYPES; }
        }

        private static int TypeIndex(string id)
        {
            return Rts.Data.MatchDataModule.MatchTypeIndex(id);
        }

        /// An entity of the snapshot line: id,serial,typeIndex,owner,x,y,state,facing,hp,targetRow,constructionLeft,cargo,
        /// queueTicksLeft,queue. Positions in tiles (multiples of 1 / 1024).
        private static string Entity(int id, string typeId, int owner, double x, double y, int state, int facing, int hp, int targetRow, int constructionLeft)
        {
            return id + ",1," + TypeIndex(typeId) + "," + owner + "," + (int)(x * 1024) + "," + (int)(y * 1024) + "," + state + "," + facing + "," + hp + ","
                + targetRow + "," + constructionLeft + ",0,0,-";
        }

        private static void HandChecks(Report report)
        {
            Hand(report, "constants", ConstantChecks);
            Hand(report, "slot phase", SlotPhaseChecks);
            Hand(report, "quaternions", QuaternionChecks);
            Hand(report, "facing interpolation", FacingChecks);
            Hand(report, "aim and turret", AimChecks);
            Hand(report, "structure and node", StructureChecks);
            Hand(report, "growth", GrowthChecks);
            Hand(report, "errors", ErrorChecks);
            Hand(report, "clear", ClearChecks);
        }

        /// Runs one group of hand checks; each returns its failures. A throw is one failure.
        private static void Hand(Report report, string name, Action<List<string>> checks)
        {
            List<string> failures = new List<string>();
            try
            {
                checks(failures);
            }
            catch (Exception error)
            {
                failures.Add("threw " + error);
            }
            report.Check(failures.Count == 0, "feed hand: " + name, string.Join("; ", failures));
        }

        private static void Expect(List<string> failures, bool ok, string text)
        {
            if (!ok) failures.Add(text);
        }

        private static void Near(List<string> failures, double actual, double expected, double tolerance, string text)
        {
            if (!(Math.Abs(actual - expected) <= tolerance)) failures.Add(text + ": got " + actual.ToString("R", CultureInfo.InvariantCulture) + ", expected " + expected.ToString("R", CultureInfo.InvariantCulture));
        }

        private static void ConstantChecks(List<string> f)
        {
            Expect(f, MatchFeed.TEAM_COLOURS.Length == 2 && MatchFeed.TEAM_COLOURS[0] == 0x2F6FE4FFu && MatchFeed.TEAM_COLOURS[1] == 0xD8433AFFu, "TEAM_COLOURS");
            // 255 * 0.22 = 56.1 -> 56 = 0x38; 255 * 0.121 = 30.855 -> 31 = 0x1F: the slab colours of MatchMaterials.
            Expect(f, MatchFeed.ShadeColour(0xFFFFFFFFu, 0.22) == 0x383838FFu, "ShadeColour(white, 0.22)");
            Expect(f, MatchFeed.ShadeColour(0xFFFFFFFFu, 0.22 * 0.55) == 0x1F1F1FFFu, "ShadeColour(white, 0.22 * 0.55)");
            Expect(f, MatchMaterials.BASE_COLOURS[MatchMaterials.SLAB] == 0x383838FFu, "MatchMaterials slab colour");
            Expect(f, MatchMaterials.BASE_COLOURS[MatchMaterials.SLAB_REMEMBERED] == 0x1F1F1FFFu, "MatchMaterials remembered slab colour");
            // 0x2F 47 * 0.55 = 25.85 -> 26; 0x6F 111 -> 61.05 -> 61; 0xE4 228 -> 125.4 -> 125. 0xD8 216 -> 118.8 -> 119;
            // 0x43 67 -> 36.85 -> 37; 0x3A 58 -> 31.9 -> 32.
            Expect(f, MatchFeed.ShadeColour(0x2F6FE4FFu, 0.55) == 0x1A3D7DFFu, "ShadeColour(blue, 0.55)");
            Expect(f, MatchFeed.ShadeColour(0xD8433AFFu, 0.55) == 0x772520FFu, "ShadeColour(red, 0.55)");
            Expect(f, MatchFeed.CLIP_NAMES.Length == 3 && MatchFeed.CLIP_NAMES[MatchFeed.CLIP_IDLE] == "idle" && MatchFeed.CLIP_NAMES[MatchFeed.CLIP_WALK] == "walk"
                && MatchFeed.CLIP_NAMES[MatchFeed.CLIP_FIRE] == "fire", "CLIP_NAMES");
            Expect(f, MatchFeed.KeyOf(3, 7) == 12884901895L, "KeyOf(3, 7)");
            Expect(f, MatchFeed.KeyOf(65535, 4294967295u) == 281474976710655L, "KeyOf(65535, 2^32 - 1) = 2^48 - 1");

            // resources.ts:32-36, degrees = radians * 180 / PI.
            double[,] pieces =
            {
                { 0.22, 0.7, 0.22, 0, 0.32, 0, 5.729578, 22.918312, 4.583662 },
                { 0.18, 0.5, 0.18, 0.24, 0.2, 0.1, 11.459156, 51.566202, -20.053523 },
                { 0.18, 0.46, 0.18, -0.22, 0.18, 0.14, -14.323945, 11.459156, 17.188734 },
                { 0.16, 0.4, 0.16, 0.06, 0.15, -0.24, -20.053523, 68.754935, 5.729578 },
                { 0.14, 0.32, 0.14, -0.12, 0.12, -0.18, 17.188734, 34.377468, 14.323945 },
            };
            int[] materials = { MatchMaterials.CRYSTAL_LIGHT, MatchMaterials.CRYSTAL_MID, MatchMaterials.CRYSTAL_MID, MatchMaterials.CRYSTAL_DEEP, MatchMaterials.CRYSTAL_LIGHT };
            Expect(f, MatchFeed.CRYSTAL_PIECES.Length == 5, "CRYSTAL_PIECES has 5 pieces");
            for (int k = 0; k < 5 && k < MatchFeed.CRYSTAL_PIECES.Length; k++)
            {
                CrystalPiece p = MatchFeed.CRYSTAL_PIECES[k];
                double[] actual = { p.width, p.height, p.depth, p.x, p.y, p.z, p.rxDegrees, p.ryDegrees, p.rzDegrees };
                for (int c = 0; c < 9; c++) Near(f, actual[c], pieces[k, c], c < 6 ? 0 : 1e-6, "crystal piece " + k + " value " + c);
                Expect(f, p.material == materials[k], "crystal piece " + k + " material");
            }
        }

        private static void SlotPhaseChecks(List<string> f)
        {
            // slotPhase of instancing.ts, run in Node.
            int[] slots = { 0, 1, 2, 5, 100 };
            double[] phases = { 0.39081773115321994, 0.9910268569365144, 0.6125257581006736, 0.4342238975223154, 0.17045262781903148 };
            for (int k = 0; k < slots.Length; k++) Near(f, MatchFeed.SlotPhase(slots[k]), phases[k], 0, "SlotPhase(" + slots[k] + ")");
        }

        private static void QuaternionChecks(List<string> f)
        {
            double[] basis = new double[9];
            double[] q = new double[4];
            // Upright: Quaternion.Euler(0, t, 0) with t = -a radians is (0, sin(t / 2), 0, cos(t / 2)).
            foreach (double a in new double[] { 0, 0.5, Math.PI, -3, 6 })
            {
                FeedGeometry.UprightBasis(a, basis);
                FeedGeometry.QuaternionOfBasis(basis, q);
                ExpectQuaternion(f, q, new double[] { 0, Math.Sin(-a / 2), 0, Math.Cos(-a / 2) }, "upright " + a);
            }
            // One basis per branch: identity (trace > 0), a roll of 170 degrees about x (m00 largest), a yaw of PI
            // (m11 largest), a roll of 170 degrees about z (m22 largest).
            double r = 170 * Math.PI / 180;
            double c = Math.Cos(r);
            double s = Math.Sin(r);
            double h = r / 2;
            ExpectBranch(f, new double[] { 1, 0, 0, 0, 1, 0, 0, 0, 1 }, new double[] { 0, 0, 0, 1 }, "identity");
            ExpectBranch(f, new double[] { 1, 0, 0, 0, c, s, 0, -s, c }, new double[] { Math.Sin(h), 0, 0, Math.Cos(h) }, "roll about x");
            ExpectBranch(f, new double[] { -1, 0, 0, 0, 1, 0, 0, 0, -1 }, new double[] { 0, 1, 0, 0 }, "yaw PI");
            ExpectBranch(f, new double[] { c, s, 0, -s, c, 0, 0, 0, 1 }, new double[] { 0, 0, Math.Sin(h), Math.Cos(h) }, "roll about z");

            // Rotate: Quaternion.Euler(0, 90, 0) * Vector3.right = (0, 0, -1) in Unity.
            double[] v = new double[3];
            double half = Math.Sqrt(0.5);
            double[] yaw90 = { 0, half, 0, half };
            FeedGeometry.Rotate(yaw90, 1, 0, 0, v);
            ExpectVector(f, v, 0, 0, -1, "Euler(0, 90, 0) * right");
            // Multiply(a, b) turns by b first: b = 90 degrees about x maps up to (0, 0, 1), then a = 90 degrees about y
            // maps (0, 0, 1) to (1, 0, 0). The other order would give (0, 0, 1).
            double[] roll90 = { half, 0, 0, half };
            double[] product = new double[4];
            FeedGeometry.Multiply(yaw90, roll90, product);
            FeedGeometry.Rotate(product, 0, 1, 0, v);
            ExpectVector(f, v, 1, 0, 0, "Multiply order");
            Near(f, FeedGeometry.YawDegreesOfRadians(Math.PI / 2), -90, EXACT, "YawDegreesOfRadians(PI / 2)");
            Near(f, FeedGeometry.YawDegreesOfRadians(-Math.PI), 180, EXACT, "YawDegreesOfRadians(-PI)");
        }

        private static void ExpectBranch(List<string> f, double[] basis, double[] expected, string name)
        {
            double[] q = new double[4];
            FeedGeometry.QuaternionOfBasis(basis, q);
            ExpectQuaternion(f, q, expected, name);
            double[] v = new double[3];
            for (int k = 0; k < 3; k++)
            {
                FeedGeometry.Rotate(q, k == 0 ? 1 : 0, k == 1 ? 1 : 0, k == 2 ? 1 : 0, v);
                ExpectVector(f, v, basis[3 * k], basis[3 * k + 1], basis[3 * k + 2], name + " axis " + k);
            }
        }

        /// Equal within EXACT up to the sign of the whole quaternion, and of length 1.
        private static void ExpectQuaternion(List<string> f, double[] q, double[] expected, string name)
        {
            double same = 0;
            double opposite = 0;
            for (int k = 0; k < 4; k++)
            {
                same = Math.Max(same, Math.Abs(q[k] - expected[k]));
                opposite = Math.Max(opposite, Math.Abs(q[k] + expected[k]));
            }
            Expect(f, Math.Min(same, opposite) <= EXACT, name + ": quaternion " + string.Join(",", q) + ", expected +-" + string.Join(",", expected));
            Near(f, Math.Sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]), 1, EXACT, name + ": length");
        }

        private static void ExpectVector(List<string> f, double[] v, double x, double y, double z, string name)
        {
            Expect(f, Math.Abs(v[0] - x) <= EXACT && Math.Abs(v[1] - y) <= EXACT && Math.Abs(v[2] - z) <= EXACT,
                name + ": got " + string.Join(",", v) + ", expected " + x + "," + y + "," + z);
        }

        private static double[] RotationOf(FeedUnits units, int i)
        {
            return new double[] { units.rotX[i], units.rotY[i], units.rotZ[i], units.rotW[i] };
        }

        private static void FacingChecks(List<string> f)
        {
            int moving = ConstantsModule.STATE_MOVING;
            Rig rig = new Rig(10, 30, null, new ResourceNode[0]);
            rig.Push(0, "-", Entity(1, "vehicle_scout", 0, 2.5, 2.5, moving, 1020, 160, -1, 0) + ";" + Entity(2, "vehicle_scout", 0, 4.5, 2.5, moving, 4, 160, -1, 0)
                + ";" + Entity(3, "vehicle_tank", 1, 6.5, 2.5, moving, 0, 400, -1, 0), 0);
            rig.Push(3, "-", Entity(1, "vehicle_scout", 0, 2.5, 2.5, moving, 4, 160, -1, 0) + ";" + Entity(2, "vehicle_scout", 0, 4.5, 2.5, moving, 1020, 160, -1, 0)
                + ";" + Entity(3, "vehicle_tank", 1, 6.5, 2.5, moving, 512, 400, -1, 0), 100);
            FeedUnits u = rig.feed.units;
            double[] v = new double[3];
            // 1020 -> 4 at alpha 0.5: 1020 + 8 * 0.5 = 1024, which wraps to 0: yaw 0 (-0 allowed).
            rig.feed.Update(0.5, 0);
            Expect(f, u.count == 3, "three units");
            Near(f, u.yawDegrees[0], 0, 0, "1020 -> 4 at 0.5");
            // 0 -> 512 at alpha 0.5: delta -512, facing -256 + 1024 = 768: yaw -270; the front points to -z.
            Near(f, u.yawDegrees[2], -270, 0, "0 -> 512 at 0.5");
            FeedGeometry.Rotate(RotationOf(u, 2), 1, 0, 0, v);
            ExpectVector(f, v, 0, 0, -1, "front at facing 768");
            // 4 -> 1020 at alpha 0.25: 4 - 8 * 0.25 = 2: yaw -(2 * 360) / 1024 = -0.703125.
            rig.feed.Update(0.25, 0);
            Near(f, u.yawDegrees[1], -0.703125, 0, "4 -> 1020 at 0.25");
            // On flat ground the rotation is Quaternion.Euler(0, yaw, 0) and the turret has no turn without a target.
            double t = u.yawDegrees[1] * Math.PI / 360;
            ExpectQuaternion(f, RotationOf(u, 1), new double[] { 0, Math.Sin(t), 0, Math.Cos(t) }, "flat rotation of unit 1");
            Near(f, u.turretYawDegrees[1], 0, 0, "turret without a target");
            Expect(f, u.clip[0] == MatchFeed.CLIP_WALK, "moving -> walk");

            // Facing 256 points to +z (contract 7.2): yaw -90.
            Rig single = new Rig(10, 30, null, new ResourceNode[0]);
            single.Push(0, "-", Entity(1, "vehicle_scout", 0, 2.5, 2.5, moving, 256, 160, -1, 0), 0);
            single.feed.Update(1, 0);
            Near(f, single.feed.units.yawDegrees[0], -90, 0, "facing 256");
            FeedGeometry.Rotate(RotationOf(single.feed.units, 0), 1, 0, 0, v);
            ExpectVector(f, v, 0, 0, 1, "front at facing 256");
        }

        private static void AimChecks(List<string> f)
        {
            int attacking = ConstantsModule.STATE_ATTACKING;
            int idle = ConstantsModule.STATE_IDLE;
            Rig rig = new Rig(10, 30, null, new ResourceNode[0]);
            // Row 0: a tank at (2, 2), facing 0, its target at (2, 5): aim PI / 2, turret -90 degrees.
            // Row 1: a rifleman at (6, 2) facing 512 (-x) who fires at row 2 at (8, 2): the body turns to aim 0.
            // Row 2: an idle rifleman of the other side.
            rig.Push(0, "-", Entity(1, "vehicle_tank", 0, 2, 2, attacking, 0, 400, 3, 0) + ";" + Entity(2, "infantry_rifle", 0, 6, 2, attacking, 512, 100, 2, 0)
                + ";" + Entity(3, "infantry_rifle", 1, 8, 2, idle, 0, 100, -1, 0) + ";" + Entity(4, "infantry_rifle", 1, 2, 5, idle, 0, 50, -1, 0), 0);
            rig.feed.Update(1, 16.5);
            FeedUnits u = rig.feed.units;
            double[] v = new double[3];
            Expect(f, u.count == 4, "four units");
            Near(f, u.aimRadians[0], Math.PI / 2, EXACT, "tank aim");
            Near(f, u.turretYawDegrees[0], -90, EXACT, "tank turret");
            // The hull has no turn on flat ground at facing 0; hull * Euler(0, -90, 0) maps the barrel (+x) to +z.
            FeedGeometry.Rotate(TurretRotation(RotationOf(u, 0), u.turretYawDegrees[0]), 1, 0, 0, v);
            ExpectVector(f, v, 0, 0, 1, "barrel towards the target");
            Expect(f, u.clip[0] == MatchFeed.CLIP_FIRE, "attacking -> fire");
            Near(f, u.aimRadians[1], 0, 0, "soldier aim");
            Near(f, u.yawDegrees[1], 0, 0, "soldier body turns to the aim");
            Near(f, u.turretYawDegrees[1], 0, 0, "soldier turret");
            Expect(f, u.clip[2] == MatchFeed.CLIP_IDLE, "idle -> idle");
            // 50 of 100 hit points: round(127.5) = 128 (a half goes up), bar 128 / 255.
            Near(f, u.health[3], 128 / 255.0, 0, "health 50 of 100");
            Near(f, u.health[0], MatchFeed.NO_BAR, 0, "full health has no bar");
            Near(f, u.clipPhase[0], 0.9910268569365144, 0, "phase of entity 1 is SlotPhase(1)");
            Near(f, rig.feed.animationSeconds, 0.0165, 1e-15, "clock after one step of 16.5 ms");
            Expect(f, u.colour[0] == 0x2F6FE4FFu && u.colour[2] == 0xD8433AFFu, "army colours");
        }

        private static void StructureChecks(List<string> f)
        {
            // A flat map at height step 50: every corner is 5.0 world units.
            Rig rig = new Rig(12, 50, null, new ResourceNode[] { new ResourceNode { tileX = 4, tileY = 4, amount = 1000 } });
            // A barracks (footprint 3, 450 build ticks) at tile (2, 3), 225 ticks left, 600 of 1200 hit points.
            rig.Push(0, "250", "7,1," + TypeIndex("barracks") + ",1," + (2 * 1024 + 1536) + "," + (3 * 1024 + 1536) + ",0,0,600,-1,225,0,0,-", 0);
            rig.feed.Update(1, 0);
            FeedStructures s = rig.feed.structures;
            Expect(f, s.count == 1, "one structure");
            Near(f, s.x[0], 3.5, 0, "centre x = 2 + 3 / 2");
            Near(f, s.z[0], 4.5, 0, "centre z = 3 + 3 / 2");
            Near(f, s.y[0], 5.12, EXACT, "floor = 5 + SLAB_RISE");
            Near(f, s.slabCentreY[0], 4.91, EXACT, "slab centre = (5.12 + 4.7) / 2");
            Near(f, s.slabHeight[0], 0.42, EXACT, "slab height = 5.12 - 4.7");
            Near(f, s.slabSide[0], 3.2, EXACT, "slab side = 3 + 0.2");
            Near(f, s.construction[0], 0.5, 0, "progress = 1 - 225 / 450");
            Near(f, s.grow[0], 0.575, EXACT, "grow = 0.15 + 0.85 * 0.5");
            Near(f, s.health[0], 0.5, 0, "health = 600 / 1200");
            Expect(f, s.current[0] && s.row[0] == 0 && s.slabMaterial[0] == MatchMaterials.SLAB && s.colour[0] == 0xD8433AFFu, "a current structure of owner 1");
            // The node at tile (4, 4) holds 250 of 1000: scale 0.35 + 0.65 * 0.25 = 0.5125.
            FeedResources r = rig.feed.resources;
            Expect(f, r.count == 1 && r.shown[0], "one node shown");
            Near(f, r.x[0], 4.5, 0, "node x");
            Near(f, r.y[0], 5, 0, "node height");
            Near(f, r.scale[0], 0.5125, EXACT, "node scale");
            Near(f, r.amount[0], 0.25, 0, "node amount");
            Near(f, r.yawDegrees[0], 0.39081773115321994 * 360, 0, "node turn = SlotPhase(0) * 360");
            // Emptied while in view: explored, remembered amount 0, not shown.
            rig.Push(1, "0", "7,1," + TypeIndex("barracks") + ",1," + (2 * 1024 + 1536) + "," + (3 * 1024 + 1536) + ",0,0,600,-1,0,0,0,-", 100);
            rig.feed.Update(1, 0);
            Expect(f, !r.shown[0], "an emptied node is not shown");
            Near(f, s.construction[0], MatchFeed.COMPLETE, 0, "complete");
            Near(f, s.grow[0], 1, 0, "complete: grow 1");
        }

        private static void GrowthChecks(List<string> f)
        {
            // 300 riflemen (ids 0..299) and 200 barracks (ids 300..499): above INITIAL_CAPACITY in both lists.
            Rig rig = new Rig(40, 10, null, new ResourceNode[0]);
            StringBuilder entities = new StringBuilder();
            for (int id = 0; id < 500; id++)
            {
                if (id > 0) entities.Append(';');
                if (id < 300) entities.Append(Entity(id, "infantry_rifle", id % 2, 0.5 + id % 30, 0.5 + id / 30, ConstantsModule.STATE_IDLE, id % 1024, 100, -1, 0));
                else entities.Append(Entity(id, "barracks", id % 2, 1.5 + (id - 300) % 20, 1.5 + (id - 300) / 20, ConstantsModule.STATE_IDLE, 0, 1200, -1, 0));
            }
            rig.Push(0, "-", entities.ToString(), 0);
            rig.feed.Update(1, 0);
            FeedUnits u = rig.feed.units;
            FeedStructures s = rig.feed.structures;
            Expect(f, u.count == 300, "300 units, got " + u.count);
            Expect(f, s.count == 200, "200 structures, got " + s.count);
            bool inOrder = true;
            for (int i = 0; i < u.count; i++) inOrder &= u.row[i] == i && u.id[i] == i;
            for (int j = 0; j < s.count; j++) inOrder &= s.id[j] == 300 + j;
            Expect(f, inOrder, "entries in row order");
            List<string> problems = new List<string>();
            CheckForm(rig.feed, "growth", problems);
            Expect(f, problems.Count == 0, string.Join("; ", problems));
        }

        private static void ErrorChecks(List<string> f)
        {
            ExpectThrow(f, "a unit type with no kind", () =>
            {
                UnitTypeDef[] types = { new UnitTypeDef { id = "tower", maxHp = 100 } };
                Rig rig = new Rig(4, 0, null, new ResourceNode[0]);
                new MatchFeed(rig.view, rig.sight, HeightfieldModule.CreateHeightfield(FlatMap(4)), types, new ResourceNode[0]);
            });
            ExpectThrow(f, "a null view", () => new MatchFeed(null, new Rig(4, 0, null, new ResourceNode[0]).sight, HeightfieldModule.CreateHeightfield(FlatMap(4)), Types, new ResourceNode[0]));
            ExpectThrow(f, "TeamColour(2)", () => MatchFeed.TeamColour(2));
            ExpectThrow(f, "TeamColour(-1)", () => MatchFeed.TeamColour(-1));
            ExpectThrow(f, "ShadeColour with NaN", () => MatchFeed.ShadeColour(0xFFFFFFFFu, double.NaN));
            foreach (double step in new double[] { -1, double.NaN, double.PositiveInfinity })
            {
                Rig rig = new Rig(4, 0, null, new ResourceNode[0]);
                ExpectThrow(f, "a step of " + step, () => rig.feed.Update(1, step));
                Near(f, rig.feed.animationSeconds, 0, 0, "the clock after a bad step of " + step);
            }
            Rig alphaRig = new Rig(4, 0, null, new ResourceNode[0]);
            ExpectThrow(f, "a blend factor of 1.5", () => alphaRig.feed.Update(1.5, 0));
        }

        private static MapRender FlatMap(int side)
        {
            return new MapRender { width = side, height = side, heights = new byte[side * side], blend = new byte[side * side * 4], passable = new byte[side * side], waterLevel = 0 };
        }

        private static void ExpectThrow(List<string> f, string name, Action action)
        {
            try
            {
                action();
                f.Add(name + ": no exception");
            }
            catch (SimException)
            {
                // The expected type.
            }
            catch (Exception error)
            {
                f.Add(name + ": " + error.GetType().Name + " instead of SimException: " + error.Message);
            }
        }

        private static void ClearChecks(List<string> f)
        {
            Rig rig = new Rig(10, 0, null, new ResourceNode[] { new ResourceNode { tileX = 1, tileY = 1, amount = 100 } });
            // No snapshot yet: nothing is drawn.
            rig.feed.Update(1, 0);
            Expect(f, rig.feed.units.count == 0 && rig.feed.structures.count == 0 && !rig.feed.resources.shown[0], "nothing before the first snapshot");
            rig.Push(0, "100", Entity(1, "infantry_rifle", 0, 3.5, 3.5, ConstantsModule.STATE_IDLE, 0, 100, -1, 0) + ";"
                + "2,1," + TypeIndex("factory") + ",0," + (5 * 1024 + 1536) + "," + (5 * 1024 + 1536) + ",0,0,1800,-1,0,0,0,-", 0);
            rig.feed.Update(1, 0);
            Expect(f, rig.feed.units.count == 1 && rig.feed.structures.count == 1 && rig.feed.resources.shown[0], "one of each before Clear");
            rig.feed.Clear();
            Expect(f, rig.feed.units.count == 0 && rig.feed.structures.count == 0 && !rig.feed.resources.shown[0], "Clear empties the lists");
            rig.feed.Update(1, 0);
            Expect(f, rig.feed.units.count == 1 && rig.feed.structures.count == 1 && rig.feed.resources.shown[0], "the next Update fills them again");
        }

        // ---------------------------------------------------------------- text

        private static string Hex(uint value)
        {
            return value.ToString("X8", CultureInfo.InvariantCulture);
        }

        private static uint ParseHex(string text)
        {
            if (text.Length != 8) throw new FormatException("a colour is 8 hex digits, got " + text);
            return uint.Parse(text, NumberStyles.AllowHexSpecifier, CultureInfo.InvariantCulture);
        }
    }
}
