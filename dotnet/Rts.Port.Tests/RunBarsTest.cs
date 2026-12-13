// The test of the part "bars" (docs/unity/unity-layer.md, section 7.7): HealthBars, BattleEffects and Overlay of Rts.Run.
// It has two kinds of checks:
// - The sections "unit bars" and "structure bars" of dotnet/oracle/run/bars.txt. tools/port/run-oracles/bars.mjs writes
//   them from the TypeScript drawing code on Babylon.js's NullEngine (health-bars.ts, structures.ts, bar-quads.ts). A
//   quad is R of m0:m1:m2:m4:m5:m6:m12:m13:m14:r:g:b of a thin instance; this test makes the same numbers from each
//   billboard mark and the camera axes, each stored as a float first, as the browser's Float32Array does.
// - Hand checks of what has no TypeScript twin: the checks of the constructors, the aim, the schedule of shot flashes
//   and smoke, the death bursts, and the draw order, bounds and alpha of Overlay.Build. The expected numbers were
//   worked out from the rules of the overlay (docs/unity/unity-layer.md) and written down here.
using System;
using System.Collections.Generic;
using Rts.Data;
using Rts.Play;
using Rts.Run;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class RunBarsTest
    {
        private const string KEY = "bars";
        private const double CLOSE = 1e-9;
        private const double HALF_PI = 1.5707963267948966;
        /// For a muzzle: the aim is stored as a float, so cos and sin of it miss by up to 1e-7.
        private const double NEAR = 1e-6;

        public static void Run(string root, Report report)
        {
            RunTestTools.CheckSections(root, KEY, report, Produce);
            Guard(report, "bars: HealthBars constructor", CheckHealthBarsConstructor);
            Guard(report, "bars: structure model heights", CheckModelHeights);
            Guard(report, "bars: AimOf", CheckAimOf);
            Guard(report, "bars: shot schedule", CheckShotSchedule);
            Guard(report, "bars: deaths", CheckDeaths);
            Guard(report, "bars: Overlay.Build", CheckOverlayBuild);
            Guard(report, "bars: attacker round robin", CheckRoundRobin);
            Guard(report, "bars: hidden attacker", CheckHiddenAttacker);
            Guard(report, "bars: structure death", CheckStructureDeath);
            Guard(report, "bars: Overlay bounds", CheckOverlayBounds);
            Guard(report, "bars: Overlay alpha", CheckOverlayAlpha);
            Guard(report, "bars: ineffective mark", CheckIneffective);
            Guard(report, "bars: weak against", CheckWeakAgainst);
            Guard(report, "bars: rank marks", CheckRanks);
        }

        /// Slice 7: one gold stripe per veterancy level on a dark backing; a promotion adds a gold square behind them
        /// for PROMOTION_GLOW_TICKS; level 0 and hand-made snapshots without levels draw nothing.
        private static void CheckRanks(Report report)
        {
            UnitTypeDef[] types = MatchDataModule.MATCH_UNIT_TYPES;
            Heightfield ground = FlatGround(10);
            HealthBars bars = new HealthBars(types, TableHeights());
            const string ENTITIES = "0,1,11,0,5632,6656,0,0,480,-1,0,0,0,-;1,1,8,1,8704,6656,0,0,100,-1,0,0,0,-";
            Snapshot before = Snap(1, "0,0", ENTITIES);
            Snapshot after = Snap(2, "0,0", ENTITIES);
            Snapshot later = Snap(2 + OverlayStyle.PROMOTION_GLOW_TICKS, "0,0", ENTITIES);
            MatchView view = ViewModule.CreateMatchView(1);
            Sight sight = SightOf(null);
            MarkList marks = new MarkList(8);
            view.Push(before, 0);
            sight.Update(before);
            bars.Ranks(view, sight, 1, ground, marks);
            report.Check(marks.count == 0, "bars: no rank marks without levels", marks.count + " marks");
            before.level = new[] { 1, 0 };
            after.level = new[] { 2, 0 };
            later.level = new[] { 2, 0 };
            bars.Ranks(view, sight, 1, ground, marks);
            report.Check(marks.count == 2, "bars: level 1 is a backing and one stripe", marks.count + " marks");
            bool gold = marks.count == 2 && marks.items[1].r == (float)OverlayStyle.RANK_GOLD[0] && marks.items[0].r == (float)OverlayStyle.BAR_BACKING_GREY;
            report.Check(gold, "bars: the stripe is gold on a dark backing", marks.count > 1 ? MarkText(marks.items[0]) + "; " + MarkText(marks.items[1]) : "-");
            marks.Clear();
            view.Push(after, 33);
            sight.Update(after);
            bars.Ranks(view, sight, 1, ground, marks);
            report.Check(marks.count == 4, "bars: a promotion to level 2 adds the glow, a backing and two stripes", marks.count + " marks");
            marks.Clear();
            view.Push(later, 66);
            sight.Update(later);
            bars.Ranks(view, sight, 1, ground, marks);
            report.Check(marks.count == 3, "bars: the glow is gone after PROMOTION_GLOW_TICKS", marks.count + " marks");
        }

        // ---------------------------------------------------------------- the oracle

        /// The inputs that the definition lines of a section give.
        private sealed class Inputs
        {
            public MapRender map;
            public Heightfield ground;
            public CameraPose camera;
            public double[] heights;
            public readonly Dictionary<string, Snapshot> snapshots = new Dictionary<string, Snapshot>();
        }

        private static void Produce(OracleSection section, SectionOut t)
        {
            if (section.header != "unit bars" && section.header != "structure bars") throw new FormatException("unknown bars section: " + section.header);
            Inputs inputs = new Inputs();
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line))
                {
                    ReadInput(line, inputs);
                    t.Line(line);
                    continue;
                }
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                if (section.header == "unit bars" && w[0] == "bars" && w.Length == 5) t.Case(input, () => UnitBarsCase(w, inputs));
                else if (section.header == "structure bars" && w[0] == "structures" && w.Length == 2) t.Case(input, () => StructureBarsCase(w[1], inputs));
                else throw new FormatException("unknown case of the section " + section.header + ": " + input);
            }
        }

        private static void ReadInput(string line, Inputs inputs)
        {
            string[] w = line.Split(' ');
            switch (w[0])
            {
                case "map":
                    inputs.map = Lines.ParseMap(line, out _);
                    inputs.ground = HeightfieldModule.CreateHeightfield(inputs.map);
                    break;
                case "camera":
                    Dictionary<string, string> keys = Lines.Keys(w, 1);
                    double[] right = Lines.Reals(keys["right"]);
                    double[] up = Lines.Reals(keys["up"]);
                    if (right.Length != 3 || up.Length != 3) throw new FormatException("a camera line needs 3 values per axis: " + line);
                    inputs.camera = new CameraPose { rightX = right[0], rightY = right[1], rightZ = right[2], upX = up[0], upY = up[1], upZ = up[2] };
                    break;
                case "snapshot":
                    string name;
                    Snapshot snapshot = Lines.ParseSnapshot(line, out name);
                    inputs.snapshots[name] = snapshot;
                    break;
                case "heights":
                    inputs.heights = ParseHeights(w);
                    break;
                default:
                    throw new FormatException("unknown input line of the bars oracle: " + line);
            }
        }

        /// "heights <typeIndex>=<height>,...": the model height of each structure type; 0 for the other types.
        private static double[] ParseHeights(string[] w)
        {
            if (w.Length != 2) throw new FormatException("a heights line has one list");
            double[] heights = new double[MatchDataModule.MATCH_UNIT_TYPES.Length];
            foreach (string pair in w[1].Split(','))
            {
                string[] parts = pair.Split('=');
                if (parts.Length != 2) throw new FormatException("not typeIndex=height: " + pair);
                heights[Lines.Int(parts[0])] = Lines.Real(parts[1]);
            }
            return heights;
        }

        /// "bars <previous|-> <latest> viewer=<player|null> alpha=<a>".
        private static string UnitBarsCase(string[] w, Inputs inputs)
        {
            if (inputs.ground == null || inputs.camera == null) throw new FormatException("a bars case comes before the map or the camera line");
            Dictionary<string, string> keys = Lines.Keys(w, 3);
            MatchView view = ViewModule.CreateMatchView(1);
            if (w[1] != "-") view.Push(SnapshotNamed(inputs, w[1]), 0);
            view.Push(SnapshotNamed(inputs, w[2]), 100);
            Sight sight = SightModule.CreateSight(new MapSize { width = inputs.map.width, height = inputs.map.height }, MatchDataModule.MATCH_UNIT_TYPES, Lines.Viewer(keys["viewer"]));
            sight.Update(view.latest);
            HealthBars bars = new HealthBars(MatchDataModule.MATCH_UNIT_TYPES, TableHeights());
            MarkList marks = new MarkList(4);
            bars.Units(view, sight, Lines.Real(keys["alpha"]), inputs.ground, marks);
            return QuadsText(marks, inputs.camera);
        }

        /// "structures <s>;<s>..." with s = typeIndex:owner:tileX:tileY:hp:constructionLeft:current, or "-".
        private static string StructureBarsCase(string text, Inputs inputs)
        {
            if (inputs.ground == null || inputs.camera == null || inputs.heights == null)
            {
                throw new FormatException("a structures case comes before the map, camera or heights line");
            }
            List<SeenStructure> structures = new List<SeenStructure>();
            if (text != "-")
            {
                foreach (string entry in text.Split(';'))
                {
                    string[] f = entry.Split(':');
                    if (f.Length != 7) throw new FormatException("a structure has 7 fields: " + entry);
                    bool current = Lines.Bool(f[6]);
                    structures.Add(new SeenStructure
                    {
                        ref_ = new EntityRef { id = structures.Count, serial = 1 },
                        typeIndex = Lines.Int(f[0]),
                        owner = Lines.Int(f[1]),
                        tileX = Lines.Int(f[2]),
                        tileY = Lines.Int(f[3]),
                        hp = Lines.Int(f[4]),
                        constructionLeft = Lines.Int(f[5]),
                        current = current,
                        row = current ? structures.Count : -1,
                    });
                }
            }
            HealthBars bars = new HealthBars(MatchDataModule.MATCH_UNIT_TYPES, inputs.heights);
            MarkList marks = new MarkList(4);
            bars.Structures(structures, inputs.ground, marks);
            return QuadsText(marks, inputs.camera);
        }

        private static Snapshot SnapshotNamed(Inputs inputs, string name)
        {
            Snapshot snapshot;
            if (!inputs.snapshots.TryGetValue(name, out snapshot)) throw new FormatException("no snapshot line named " + name);
            return snapshot;
        }

        /// The thin instance numbers of each billboard, as health-bars.ts and bar-quads.ts write them: matrix rows
        /// right x width and up x height, the centre moved along the right axis by the shift, and the colour.
        private static string QuadsText(MarkList marks, CameraPose c)
        {
            List<string> quads = new List<string>();
            for (int i = 0; i < marks.count; i++)
            {
                Mark m = marks.items[i];
                if (m.shape != MarkShape.Billboard) throw new InvalidOperationException("mark " + i + " is a " + m.shape + ", not a billboard");
                double[] values =
                {
                    c.rightX * m.size, c.rightY * m.size, c.rightZ * m.size,
                    c.upX * m.height, c.upY * m.height, c.upZ * m.height,
                    m.x + c.rightX * m.shift, m.y + c.rightY * m.shift, m.z + c.rightZ * m.shift,
                    m.r, m.g, m.b,
                };
                string[] texts = new string[values.Length];
                for (int k = 0; k < values.Length; k++) texts[k] = Lines.R((float)values[k]);
                quads.Add(string.Join(":", texts));
            }
            return Lines.Join(quads);
        }

        /// The model heights that Overlay gives HealthBars: OverlayStyle.StructureModelHeight for structure types.
        private static double[] TableHeights()
        {
            UnitTypeDef[] types = MatchDataModule.MATCH_UNIT_TYPES;
            double[] heights = new double[types.Length];
            for (int t = 0; t < types.Length; t++) heights[t] = types[t].structure == null ? 0 : OverlayStyle.StructureModelHeight(types[t].id);
            return heights;
        }

        // ---------------------------------------------------------------- hand checks

        private static void Guard(Report report, string name, Action<Report> check)
        {
            try
            {
                check(report);
            }
            catch (Exception error)
            {
                report.Fail(name, error.ToString());
            }
        }

        private static bool Throws(Action action)
        {
            try
            {
                action();
                return false;
            }
            catch (SimException)
            {
                return true;
            }
        }

        private static bool Close(double actual, double expected)
        {
            return Math.Abs(actual - expected) <= CLOSE;
        }

        /// A 16 x 16 map whose tiles all have the height step `step` (world height step x 0.1).
        private static Heightfield FlatGround(byte step)
        {
            return FlatGround(16, 16, step);
        }

        /// A width x height map whose tiles all have the height step `step` (world height step x 0.1).
        private static Heightfield FlatGround(int width, int height, byte step)
        {
            int tiles = width * height;
            MapRender map = new MapRender
            {
                width = width,
                height = height,
                heights = new byte[tiles],
                blend = new byte[tiles * 4],
                passable = new byte[tiles],
                waterLevel = 0,
            };
            for (int i = 0; i < tiles; i++)
            {
                map.heights[i] = step;
                map.blend[i * 4] = 255;
                map.blend[i * 4 + 3] = 255;
                map.passable[i] = 1;
            }
            return HeightfieldModule.CreateHeightfield(map);
        }

        /// A snapshot of two players from entity texts id,serial,typeIndex,owner,x,y,state,facing,hp,targetRow,
        /// constructionLeft,cargo,queueTicksLeft,queue (the format of Lines.ParseSnapshot).
        /// Type indices in these texts: 0 usa_headquarters, 7 usa_cargo_hauler, 8 usa_rifleman, 11 usa_strike_tank
        /// (slice 6 put the Research Lab and the Oil Well before the units: they were 5, 6 and 9).
        private static Snapshot Snap(int tick, string credits, string entities)
        {
            string line = "snapshot hand tick=" + tick + " over=false credits=" + credits + " rejected=0,0 defeated=0,0 resources=- entities=" + entities;
            // The 16 x 16 map of SightOf; the entities see what the simulation's rule gives.
            return Lines.SeeNow(Lines.ParseSnapshot(line, out _), MatchDataModule.MATCH_UNIT_TYPES, 16, 16);
        }

        private static Sight SightOf(int? viewer)
        {
            return SightModule.CreateSight(new MapSize { width = 16, height = 16 }, MatchDataModule.MATCH_UNIT_TYPES, viewer);
        }

        private static string MarkText(Mark m)
        {
            return m.shape + " x=" + m.x + " y=" + m.y + " z=" + m.z + " size=" + m.size + " height=" + m.height + " rgba=" + m.r + "," + m.g + "," + m.b + "," + m.a;
        }

        private static void CheckHealthBarsConstructor(Report report)
        {
            UnitTypeDef[] types = MatchDataModule.MATCH_UNIT_TYPES;
            report.Check(!Throws(() => new HealthBars(types, TableHeights())), "bars: HealthBars takes the match types", "it threw");

            UnitTypeDef[] withWalker = new UnitTypeDef[types.Length + 1];
            Array.Copy(types, withWalker, types.Length);
            withWalker[types.Length] = new UnitTypeDef { id = "mech_walker", maxHp = 100, radius = 512 };
            double[] walkerHeights = new double[withWalker.Length];
            Array.Copy(TableHeights(), walkerHeights, types.Length);
            report.Check(Throws(() => new HealthBars(withWalker, walkerHeights)), "bars: a unit type without a bar size throws", "no SimException");

            double[] zeroHeight = TableHeights();
            zeroHeight[0] = 0; // type 0 is the headquarters
            report.Check(Throws(() => new HealthBars(types, zeroHeight)), "bars: a structure type with model height 0 throws", "no SimException");

            report.Check(Throws(() => new HealthBars(types, new double[types.Length - 1])), "bars: model heights of the wrong length throw", "no SimException");
        }

        /// structure-models.ts heights (the oracle's heights line shows the same numbers).
        private static void CheckModelHeights(Report report)
        {
            report.Check(OverlayStyle.StructureModelHeight("usa_headquarters") == 3.25, "bars: model height of headquarters", "expected 3.25");
            report.Check(OverlayStyle.StructureModelHeight("usa_training_ground") == 1.65, "bars: model height of barracks", "expected 1.65");
            report.Check(OverlayStyle.StructureModelHeight("usa_vehicle_plant") == 2.15, "bars: model height of factory", "expected 2.15");
            report.Check(Throws(() => OverlayStyle.StructureModelHeight("usa_rifleman")), "bars: a model height of a unit type throws", "no SimException");
        }

        /// feed.ts aimOf: 0 = +x, PI / 2 = +z; the facing without a target or on the target's point.
        private static void CheckAimOf(Report report)
        {
            Snapshot s = Snap(1, "0,0",
                "0,1,11,0,5120,5120,2,0,400,1,0,0,0,-;" +   // row 0 at (5, 5), target row 1 at (8, 5)
                "1,1,8,1,8192,5120,0,0,100,-1,0,0,0,-;" +
                "2,1,11,0,5120,5120,2,0,400,3,0,0,0,-;" +   // row 2 at (5, 5), target row 3 at (5, 7)
                "3,1,8,1,5120,7168,0,0,100,-1,0,0,0,-;" +
                "4,1,11,0,5120,5120,0,256,400,-1,0,0,0,-;" + // row 4: no target, facing 256
                "5,1,11,0,5120,5120,2,0,400,0,0,0,0,-");    // row 5: its target stands on the same point
            double aimX = BattleEffects.AimOf(s, 0, 5, 5, 0);
            report.Check(Math.Abs(aimX) <= 1e-12, "bars: AimOf a target 3 tiles along +x", "got " + aimX + ", expected 0");
            double aimZ = BattleEffects.AimOf(s, 2, 5, 5, 0);
            report.Check(Math.Abs(aimZ - HALF_PI) <= 1e-12, "bars: AimOf a target 2 tiles along +z", "got " + aimZ + ", expected PI / 2");
            double facing256 = 256 * (2 * Math.PI / 1024);
            double aimFacing = BattleEffects.AimOf(s, 4, 5, 5, facing256);
            report.Check(Math.Abs(aimFacing - HALF_PI) <= 1e-12, "bars: AimOf without a target is the facing", "got " + aimFacing + ", expected PI / 2");
            double aimSame = BattleEffects.AimOf(s, 5, 5, 5, 1.25);
            report.Check(aimSame == 1.25, "bars: AimOf on the target's point is the facing", "got " + aimSame + ", expected 1.25");
            report.Check(Throws(() => BattleEffects.AimOf(s, 6, 5, 5, 0)), "bars: AimOf of a row outside the snapshot throws", "no SimException");
        }

        /// One tank of player 0 at (5.5, 6.5) attacks a rifle 3 tiles along +x on flat ground of height 1; the viewer
        /// sees everything. Steps of 31.25 ms: slot k relocates at update k (slot k starts at k x 31.25 ms). The tank
        /// stops attacking from update 2 on, so only the first flash and the first puff are ever made.
        private static void CheckShotSchedule(Report report)
        {
            UnitTypeDef[] types = MatchDataModule.MATCH_UNIT_TYPES;
            Heightfield ground = FlatGround(10);
            Snapshot attacking = Snap(1, "0,0", "0,1,11,0,5632,6656,2,0,400,1,0,0,0,-;1,1,8,1,8704,6656,0,0,100,-1,0,0,0,-");
            Snapshot idle = Snap(2, "0,0", "0,1,11,0,5632,6656,0,0,400,-1,0,0,0,-;1,1,8,1,8704,6656,0,0,100,-1,0,0,0,-");
            MatchView view = ViewModule.CreateMatchView(1);
            Sight sight = SightOf(null);
            BattleEffects effects = new BattleEffects(types);
            view.Push(attacking, 0);
            sight.Update(attacking);
            effects.OnSnapshot(view, sight);
            MarkList marks = new MarkList(8);

            // Update 0 (dt 0): slot 0 flashes at the muzzle, 0.9 along the aim (+x) and 0.9 above the ground.
            effects.Update(0, view, sight, ground, marks);
            bool first = marks.count == 1;
            if (first)
            {
                Mark m = marks.items[0];
                first = m.shape == MarkShape.Billboard && Close(m.x, 6.4) && Close(m.y, 1.9) && Close(m.z, 6.5)
                    && Close(m.size, 0.45) && Close(m.height, 0.45) && m.a == 1 && m.r == 1 && m.g == 0.925 && m.b == 0.425;
            }
            report.Check(first, "bars: the first update makes one flash at the muzzle", marks.count + " marks" + (marks.count > 0 ? ": " + MarkText(marks.items[0]) : ""));

            // Update 1 (31.25 ms): slot 1 puffs; both effects are 31.25 ms old.
            marks.Clear();
            effects.Update(31.25, view, sight, ground, marks);
            bool second = marks.count == 2;
            if (second)
            {
                Mark flash = marks.items[0];
                Mark smoke = marks.items[1];
                // Flash: size 0.45 + (2.0 - 0.45) x 31.25 / 290, alpha 1 - 31.25 / 290.
                second = Close(flash.size, 0.6170258620689655) && Close(flash.a, 0.8922413793103449) && Close(flash.x, 6.4);
                // Smoke, s = 0.03125 s: x + 0.125 s^2, 1 + 0.6 + 0.845 s + 0.175 s^2, z + 0.05 s^2;
                // size 0.65 + (2.7 - 0.65) x 31.25 / 2000; alpha 0.475 x (1 - 31.25 / 2000).
                second = second && Close(smoke.x, 5.5001220703125) && Close(smoke.y, 1.6265771484375) && Close(smoke.z, 6.500048828125)
                    && Close(smoke.size, 0.68203125) && Close(smoke.a, 0.467578125);
            }
            report.Check(second, "bars: the second update adds the first puff", marks.count + " marks" + (marks.count == 2 ? ": " + MarkText(marks.items[0]) + "; " + MarkText(marks.items[1]) : ""));
            // The colours run from the start colour to the end colour over the life: c = from + (to - from) x t.
            // Flash, t = 31.25 / 290: (1 - 0.5 t, 0.925 - 0.775 t, 0.425 - 0.425 t).
            // Smoke, t = 31.25 / 2000 = 0.015625: (0.485 + 0.015 t, 0.465 + 0.035 t, 0.44 + 0.06 t).
            bool colours = marks.count == 2
                && Close(marks.items[0].r, 0.9461206896551724) && Close(marks.items[0].g, 0.8414870689655173) && Close(marks.items[0].b, 0.37920258620689656)
                && Close(marks.items[1].r, 0.485234375) && Close(marks.items[1].g, 0.465546875) && Close(marks.items[1].b, 0.4409375);
            report.Check(colours, "bars: flash and smoke colours move to their end colours", marks.count + " marks" + (marks.count == 2 ? ": " + MarkText(marks.items[0]) + "; " + MarkText(marks.items[1]) : ""));

            view.Push(idle, 31.25);
            sight.Update(idle);
            effects.OnSnapshot(view, sight);
            for (int k = 2; k <= 9; k++)
            {
                marks.Clear();
                effects.Update(31.25, view, sight, ground, marks);
            }
            // Update 9: the flash is 281.25 ms old (< 290) and the tank attacks no longer: no new flash or puff.
            report.Check(marks.count == 2, "bars: no new flash once nobody attacks; the first flash lives 290 ms", marks.count + " marks at update 9, expected 2");
            marks.Clear();
            effects.Update(31.25, view, sight, ground, marks);
            // Update 10: the flash is 312.5 ms old and gone; the puff is 312.5 ms old: size 0.65 + 2.05 x 312.5 / 2000.
            bool tenth = marks.count == 1 && Close(marks.items[0].size, 0.9703125);
            report.Check(tenth, "bars: after 290 ms only the puff is left", marks.count + " marks at update 10" + (marks.count > 0 ? ": " + MarkText(marks.items[0]) : ""));
        }

        /// A rifle (radius 256: diameter 0.5) at (8.5, 6.5) that is gone from the next snapshot.
        private static void CheckDeaths(Report report)
        {
            const string TANK = "0,1,11,0,5632,6656,0,0,400,-1,0,0,0,-";
            Heightfield ground = FlatGround(10);

            // Seen by a spectator: one death burst, then one puff, 16 ms old.
            MarkList marks = DeathMarks(ground, null, TANK + ";3,1,8,1,8704,6656,0,0,100,-1,0,0,0,-", TANK, out _);
            bool seen = marks.count == 2;
            if (seen)
            {
                Mark death = marks.items[0];
                Mark puff = marks.items[1];
                // Death: size 0.5 x (0.6 + (1.6 - 0.6) x 16 / 700), alpha 1 - 16 / 700, 0.6 above the ground.
                seen = Close(death.x, 8.5) && Close(death.z, 6.5) && Close(death.y, 1.6) && Close(death.size, 0.31142857142857144)
                    && Close(death.a, 0.9771428571428571);
                // Puff: scale max(1, 0.6 x 0.5) = 1, size 0.65 + 2.05 x 16 / 2000.
                seen = seen && Close(puff.size, 0.6664) && Close(puff.x, 8.500032);
            }
            report.Check(seen, "bars: a seen death makes a burst and a puff", marks.count + " marks" + (marks.count > 0 ? ": " + MarkText(marks.items[0]) : ""));
            // Burst, t = 16 / 700: the flash colours (1 - 0.5 t, 0.925 - 0.775 t, 0.425 - 0.425 t).
            // Puff, t = 16 / 2000 = 0.008: (0.485 + 0.015 t, 0.465 + 0.035 t, 0.44 + 0.06 t), alpha 0.475 x (1 - t).
            bool tints = marks.count == 2
                && Close(marks.items[0].r, 0.9885714285714285) && Close(marks.items[0].g, 0.9072857142857144) && Close(marks.items[0].b, 0.41528571428571426)
                && Close(marks.items[1].r, 0.48512) && Close(marks.items[1].g, 0.46528) && Close(marks.items[1].b, 0.44048) && Close(marks.items[1].a, 0.4712);
            report.Check(tints, "bars: colours of a death burst and its puff", marks.count + " marks" + (marks.count == 2 ? ": " + MarkText(marks.items[0]) + "; " + MarkText(marks.items[1]) : ""));

            // Player 0's tank at (1.5, 1.5) cannot see (14.5, 14.5): no burst.
            const string FAR_TANK = "0,1,11,0,1536,1536,0,0,400,-1,0,0,0,-";
            Sight farSight;
            marks = DeathMarks(ground, 0, FAR_TANK + ";3,1,8,1,14848,14848,0,0,100,-1,0,0,0,-", FAR_TANK, out farSight);
            report.Check(!farSight.IsVisible(14.5, 14.5), "bars: the far tile is out of view (test set-up)", "it is in view");
            report.Check(marks.count == 0, "bars: a death out of view makes nothing", marks.count + " marks");

            // The same id with a new serial: the old entity died.
            marks = DeathMarks(ground, null, TANK + ";3,1,8,1,8704,6656,0,0,100,-1,0,0,0,-", TANK + ";3,2,8,1,8704,6656,0,0,100,-1,0,0,0,-", out _);
            report.Check(marks.count == 2, "bars: a new serial on the same id is a death", marks.count + " marks");

            // One snapshot only: no previous, no death.
            BattleEffects lone = new BattleEffects(MatchDataModule.MATCH_UNIT_TYPES);
            MatchView loneView = ViewModule.CreateMatchView(1);
            Sight loneSight = SightOf(null);
            loneView.Push(Snap(1, "0,0", TANK), 0);
            loneSight.Update(loneView.latest);
            lone.OnSnapshot(loneView, loneSight);
            MarkList loneMarks = new MarkList(4);
            lone.Update(16, loneView, loneSight, ground, loneMarks);
            report.Check(loneMarks.count == 0, "bars: no death without a previous snapshot", loneMarks.count + " marks");
        }

        /// Pushes two snapshots (OnSnapshot after each), then one update of 16 ms; returns its marks.
        private static MarkList DeathMarks(Heightfield ground, int? viewer, string before, string after, out Sight sight)
        {
            BattleEffects effects = new BattleEffects(MatchDataModule.MATCH_UNIT_TYPES);
            MatchView view = ViewModule.CreateMatchView(1);
            sight = SightOf(viewer);
            view.Push(Snap(1, "0,0", before), 0);
            sight.Update(view.latest);
            effects.OnSnapshot(view, sight);
            view.Push(Snap(2, "0,0", after), 100);
            sight.Update(view.latest);
            effects.OnSnapshot(view, sight);
            MarkList marks = new MarkList(4);
            effects.Update(16, view, sight, ground, marks);
            return marks;
        }

        /// A person with a selected, damaged, attacking tank, one move marker, a damaged headquarters and a barracks
        /// being placed. The marks come in the order ghost, ring, marker, flash, structure bar, unit bar.
        private static void CheckOverlayBuild(Report report)
        {
            UnitTypeDef[] types = MatchDataModule.MATCH_UNIT_TYPES;
            Heightfield ground = FlatGround(10);
            Snapshot snapshot = Snap(1, "5000,0",
                "0,1,0,0,4096,4096,0,0,2000,-1,0,0,0,-;" + // headquarters, footprint 4 at tile (2, 2), 2000 of 3000 hp
                "1,1,11,0,8704,8704,2,0,200,-1,0,0,0,-");    // tank at (8.5, 8.5), attacking, 200 of 400 hp
            MatchView view = ViewModule.CreateMatchView(1);
            Sight sight = SightOf(0);
            view.Push(snapshot, 0);
            sight.Update(snapshot);
            Overlay overlay = new Overlay(types, ground);
            overlay.OnSnapshot(view, sight);
            Controller controller = ControllerModule.CreateController(new ControllerDeps
            {
                viewer = 0,
                view = view,
                sight = sight,
                unitTypes = types,
                maxUnitsPerPlayer = MatchDataModule.MATCH_START.maxUnitsPerPlayer,
                map = new MapSize { width = 16, height = 16 },
                send = intent => { },
                probe = (request, typeIndex, tileX, tileY) => { },
                marker = (x, z, kind) => overlay.AddMarker(x, z, kind),
                notify = notice => { },
            });
            controller.LeftClick(new Hit { kind = "entity", row = 1 }, false);
            controller.RightClick(new Hit { kind = "ground", x = 10, z = 12 });
            controller.PointerMove(new Hit { kind = "ground", x = 12, z = 4 });
            controller.StartPlacing(1); // barracks
            bool ready = controller.selection.Length == 1 && controller.mode.kind == "place" && controller.mode.tile != null;
            report.Check(ready, "bars: Overlay.Build set-up (one unit selected, a barracks placed)", "selection " + controller.selection.Length + ", mode " + controller.mode.kind);

            CameraPose pose = new CameraPose { rightX = 1, upY = 1, forwardZ = 1 };
            OverlayInput input = new OverlayInput { view = view, sight = sight, controller = controller, alpha = 1, stepMs = 0, camera = pose };
            overlay.Build(input);
            MarkShape[] expected =
            {
                MarkShape.Plate, MarkShape.Band, MarkShape.Band,
                MarkShape.Billboard, MarkShape.Billboard, MarkShape.Billboard, MarkShape.Billboard, MarkShape.Billboard,
            };
            bool order = SameShapes(overlay.marks, expected);
            // Ring 2.6 x 576 / 1024; marker 1.8 at age 0; flash 0.45; headquarters backing 4 x 0.8 + 0.06;
            // tank backing (float) 1.9 + 0.06.
            order = order && Close(overlay.marks.items[1].size, 1.4625) && Close(overlay.marks.items[2].size, 1.8)
                && Close(overlay.marks.items[3].size, 0.45) && Close(overlay.marks.items[4].size, 3.26)
                && Close(overlay.marks.items[6].size, 1.9599999761581421);
            report.Check(order, "bars: Overlay.Build draws ghost, ring, marker, flash, structure bar, unit bar", ShapesText(overlay.marks));
            CheckBatch(report, overlay.batch, "person");

            input.controller = null;
            overlay.Build(input);
            MarkShape[] watched = { MarkShape.Band, MarkShape.Billboard, MarkShape.Billboard, MarkShape.Billboard, MarkShape.Billboard, MarkShape.Billboard };
            report.Check(SameShapes(overlay.marks, watched), "bars: Overlay.Build without a controller has no ghost and no ring", ShapesText(overlay.marks));
            CheckBatch(report, overlay.batch, "watch");
        }

        /// Three tanks of player 0 attack, each a rifle 3 tiles away: A at (3.5, 3.5) aims +z, B at (8.5, 3.5) aims -x,
        /// C at (12.5, 8.5) aims -z. The viewer sees everything. The first step is 0 ms, the next ones 31.25 ms, so slot
        /// k relocates at update k, slot 0 again at update 8 and slot 1 again at update 9. The round robin is
        /// next = (next + 1) % 3 from 0: the picks are B, C, A, B, C, A, B, C, then A for slot 0 at update 8. A smoke
        /// slot keeps its tank while it attacks: slot 1 puffs at C again at update 9. Each update adds one effect and
        /// none dies before update 10 (a flash lives 290 ms), so the newest effect is the last mark.
        private static void CheckRoundRobin(Report report)
        {
            Heightfield ground = FlatGround(10);
            Snapshot s = Snap(1, "0,0",
                "0,1,11,0,3584,3584,2,0,400,3,0,0,0,-;" +  // A at (3.5, 3.5), target row 3
                "1,1,11,0,8704,3584,2,0,400,4,0,0,0,-;" +  // B at (8.5, 3.5), target row 4
                "2,1,11,0,12800,8704,2,0,400,5,0,0,0,-;" + // C at (12.5, 8.5), target row 5
                "3,1,8,1,3584,6656,0,0,100,-1,0,0,0,-;" + // rifle at (3.5, 6.5)
                "4,1,8,1,5632,3584,0,0,100,-1,0,0,0,-;" + // rifle at (5.5, 3.5)
                "5,1,8,1,12800,5632,0,0,100,-1,0,0,0,-"); // rifle at (12.5, 5.5)
            MatchView view = ViewModule.CreateMatchView(1);
            Sight sight = SightOf(null);
            BattleEffects effects = new BattleEffects(MatchDataModule.MATCH_UNIT_TYPES);
            view.Push(s, 0);
            sight.Update(s);
            effects.OnSnapshot(view, sight);
            // A flash stands at the muzzle, 0.9 along the aim. A puff stands on its tank. After s = 0.03125 s of age it
            // has drifted by 0.125 s^2 along x and 0.05 s^2 along z.
            const double DRIFT_X = 0.0001220703125;
            const double DRIFT_Z = 0.000048828125;
            double[] expected =
            {
                7.6, 3.5,                      // update 0: flash of B
                12.5 + DRIFT_X, 8.5 + DRIFT_Z, // update 1: puff of C
                3.5, 4.4,                      // update 2: flash of A
                8.5 + DRIFT_X, 3.5 + DRIFT_Z,  // update 3: puff of B
                12.5, 7.6,                     // update 4: flash of C
                3.5 + DRIFT_X, 3.5 + DRIFT_Z,  // update 5: puff of A
                7.6, 3.5,                      // update 6: flash of B
                12.5 + DRIFT_X, 8.5 + DRIFT_Z, // update 7: puff of C
                3.5, 4.4,                      // update 8: flash of A
                12.5 + DRIFT_X, 8.5 + DRIFT_Z, // update 9: puff of C again
            };
            MarkList marks = new MarkList(16);
            string wrong = null;
            for (int k = 0; k < 10 && wrong == null; k++)
            {
                marks.Clear();
                effects.Update(k == 0 ? 0 : 31.25, view, sight, ground, marks);
                Mark newest = marks.count > 0 ? marks.items[marks.count - 1] : null;
                if (marks.count != k + 1 || Math.Abs(newest.x - expected[2 * k]) > NEAR || Math.Abs(newest.z - expected[2 * k + 1]) > NEAR)
                {
                    wrong = "update " + k + ": " + marks.count + " marks" + (newest != null ? ", newest " + MarkText(newest) : "");
                }
            }
            report.Check(wrong == null, "bars: flashes take the attackers in turn and a puff keeps its tank", wrong);
        }

        /// Player 0's tank at (1.5, 1.5) cannot see player 1's tank at (14.5, 14.5). That tank attacks row 2, an entity
        /// of its own player, so the rule that draws a unit which attacks the viewer does not apply (a unit that attacks
        /// one of the viewer's entities is always drawn). A hidden attacker makes no flash and no puff: nine updates
        /// (slots 0 to 7, then slot 0 again) draw nothing.
        private static void CheckHiddenAttacker(Report report)
        {
            Heightfield ground = FlatGround(10);
            Snapshot s = Snap(1, "0,0", "0,1,11,0,1536,1536,0,0,400,-1,0,0,0,-;1,1,11,1,14848,14848,2,0,400,2,0,0,0,-;2,1,11,1,13824,14848,0,0,400,-1,0,0,0,-");
            MatchView view = ViewModule.CreateMatchView(1);
            Sight sight = SightOf(0);
            BattleEffects effects = new BattleEffects(MatchDataModule.MATCH_UNIT_TYPES);
            view.Push(s, 0);
            sight.Update(s);
            effects.OnSnapshot(view, sight);
            report.Check(sight.drawn[0] == 1 && sight.drawn[1] == 0 && sight.drawn[2] == 0, "bars: the attacking enemy tank is hidden (test set-up)", "drawn " + sight.drawn[0] + "," + sight.drawn[1] + "," + sight.drawn[2]);
            MarkList marks = new MarkList(4);
            int total = 0;
            for (int k = 0; k <= 8; k++)
            {
                marks.Clear();
                effects.Update(k == 0 ? 0 : 31.25, view, sight, ground, marks);
                total += marks.count;
            }
            report.Check(total == 0, "bars: a hidden attacker makes no flash and no puff", total + " marks in 9 updates");
        }

        /// Milestone 1 slice 2: a rifle (Bullet, 20% against Heavy) attacking an enemy tank puts one "ineffective" mark
        /// (backing, then bar) over the tank at (5.5, 6.5); a rocket team (Rocket, 175%) or a rifle that is not
        /// attacking puts none.
        private static void CheckIneffective(Report report)
        {
            const string TANK = "0,1,11,1,5632,6656,0,0,300,-1,0,0,0,-";
            Heightfield ground = FlatGround(10);
            Func<string, int> count = attackers =>
            {
                Snapshot s = Snap(1, "0,0", TANK + ";" + attackers);
                MatchView view = ViewModule.CreateMatchView(1);
                Sight sight = SightOf(0);
                view.Push(s, 0);
                sight.Update(s);
                HealthBars bars = new HealthBars(MatchDataModule.MATCH_UNIT_TYPES, TableHeights());
                MarkList marks = new MarkList(4);
                bars.Ineffective(view, sight, 1, ground, MatchDataModule.MATCH_ARMOR_TABLE, marks);
                bool placed = marks.count == 0 || (marks.count == 2 && Close(marks.items[0].x, 5.5) && Close(marks.items[0].z, 6.5)
                    && Close(marks.items[0].size, OverlayStyle.INEFFECTIVE_SIZE) && Close(marks.items[1].size, OverlayStyle.INEFFECTIVE_BAR_WIDTH));
                return placed ? marks.count : -1;
            };
            const string RIFLE_ATTACKING = "1,1,8,0,3584,6656,2,0,100,0,0,0,0,-";
            const string RIFLE_IDLE = "1,1,8,0,3584,6656,0,0,100,0,0,0,0,-";
            const string ROCKET_ATTACKING = "2,1,7,0,3584,5632,2,0,90,0,0,0,0,-";
            report.Check(count(RIFLE_ATTACKING + ";" + ROCKET_ATTACKING) == 2, "bars: a rifle on a tank marks it ineffective", "marks " + count(RIFLE_ATTACKING + ";" + ROCKET_ATTACKING));
            report.Check(count(ROCKET_ATTACKING) == 0, "bars: a rocket team on a tank makes no ineffective mark", "marks " + count(ROCKET_ATTACKING));
            report.Check(count(RIFLE_IDLE) == 0, "bars: a rifle that does not attack makes no ineffective mark", "marks " + count(RIFLE_IDLE));
        }

        /// The card's "weak against" text of the four armed match types (Bullet G, Rocket GA, Bullet G, Cannon G).
        private static void CheckWeakAgainst(Report report)
        {
            string[] ids = { "usa_rifleman", "usa_missile_team", "usa_recon_car", "usa_strike_tank" };
            string[] expected = { "Heavy, Structure, Air", "Infantry", "Heavy, Structure, Air", "Infantry, Air" };
            for (int k = 0; k < ids.Length; k++)
            {
                string text = Hud.WeakAgainst(MatchDataModule.MATCH_UNIT_TYPES[MatchDataModule.MatchTypeIndex(ids[k])], MatchDataModule.MATCH_ARMOR_TABLE);
                report.Check(text == expected[k], "bars: " + ids[k] + " is weak against " + expected[k], text);
            }
            report.Check(Hud.WeakAgainst(MatchDataModule.MATCH_UNIT_TYPES[MatchDataModule.MatchTypeIndex("usa_cargo_hauler")], MatchDataModule.MATCH_ARMOR_TABLE) == "",
                "bars: an unarmed type has no weak-against text", "not empty");
        }

        /// Player 1's headquarters (footprint 4) with its centre at (4, 4) is gone from the next snapshot. After 16 ms the
        /// burst is 4 x (0.6 + (1.6 - 0.6) x 16 / 700) wide. The puff has the scale max(1, 0.6 x 4) = 2.4, so it is
        /// 2.4 x (0.65 + 2.05 x 16 / 2000) = 1.59936 wide.
        private static void CheckStructureDeath(Report report)
        {
            const string TANK = "0,1,11,0,5632,6656,0,0,400,-1,0,0,0,-";
            Heightfield ground = FlatGround(10);
            MarkList marks = DeathMarks(ground, null, TANK + ";5,1,0,1,4096,4096,0,0,3000,-1,0,0,0,-", TANK, out _);
            bool ok = marks.count == 2
                && Close(marks.items[0].x, 4) && Close(marks.items[0].z, 4) && Close(marks.items[0].size, 2.4914285714285715)
                && Close(marks.items[1].size, 1.59936) && Close(marks.items[1].height, 1.59936);
            report.Check(ok, "bars: the death of a structure is as large as its footprint", marks.count + " marks" + (marks.count == 2 ? ": " + MarkText(marks.items[0]) + "; " + MarkText(marks.items[1]) : ""));
        }

        /// The bounds hold x in [-8, width + 8], z in [-8, height + 8] and y in [-8, maxHeight + 64]. On a 24 x 16 ground
        /// of height 1 that is the centre (12, (65 - 8) / 2, 8) = (12, 28.5, 8) and the size (40, 73, 32).
        private static void CheckOverlayBounds(Report report)
        {
            Heightfield ground = FlatGround(24, 16, 10);
            report.Check(Close(ground.maxHeight, 1), "bars: the top of the 24 x 16 ground is 1 (test set-up)", "maxHeight " + ground.maxHeight);
            Overlay overlay = new Overlay(MatchDataModule.MATCH_UNIT_TYPES, ground);
            double[] centre = overlay.batch.boundsCenter;
            double[] size = overlay.batch.boundsSize;
            bool ok = Close(centre[0], 12) && Close(centre[1], 28.5) && Close(centre[2], 8) && Close(size[0], 40) && Close(size[1], 73) && Close(size[2], 32);
            report.Check(ok, "bars: Overlay bounds of a 24 x 16 ground",
                "centre " + centre[0] + "," + centre[1] + "," + centre[2] + ", size " + size[0] + "," + size[1] + "," + size[2]);
        }

        /// A damaged tank (200 of 400 hp) moves from (8.5, 8.5) to (9.5, 8.5) between two snapshots. Overlay.Build with
        /// alpha 0.25 and no controller draws only its bar: first the backing at x = 8.5 + (9.5 - 8.5) x 0.25 = 8.75,
        /// z = 8.5, then the bar.
        private static void CheckOverlayAlpha(Report report)
        {
            Heightfield ground = FlatGround(10);
            MatchView view = ViewModule.CreateMatchView(1);
            Sight sight = SightOf(null);
            Overlay overlay = new Overlay(MatchDataModule.MATCH_UNIT_TYPES, ground);
            Snapshot first = Snap(1, "0,0", "0,1,11,0,8704,8704,0,0,200,-1,0,0,0,-");
            Snapshot second = Snap(2, "0,0", "0,1,11,0,9728,8704,0,0,200,-1,0,0,0,-");
            view.Push(first, 0);
            sight.Update(first);
            overlay.OnSnapshot(view, sight);
            view.Push(second, 100);
            sight.Update(second);
            overlay.OnSnapshot(view, sight);
            CameraPose pose = new CameraPose { rightX = 1, upY = 1, forwardZ = 1 };
            overlay.Build(new OverlayInput { view = view, sight = sight, controller = null, alpha = 0.25, stepMs = 16, camera = pose });
            bool ok = overlay.marks.count == 2 && Close(overlay.marks.items[0].x, 8.75) && Close(overlay.marks.items[0].z, 8.5);
            report.Check(ok, "bars: Overlay.Build gives its alpha to the unit bars",
                ShapesText(overlay.marks) + (overlay.marks.count > 0 ? ": " + MarkText(overlay.marks.items[0]) : ""));
        }

        private static bool SameShapes(MarkList marks, MarkShape[] expected)
        {
            if (marks.count != expected.Length) return false;
            for (int i = 0; i < expected.Length; i++)
            {
                if (marks.items[i].shape != expected[i]) return false;
            }
            return true;
        }

        private static string ShapesText(MarkList marks)
        {
            List<string> shapes = new List<string>();
            for (int i = 0; i < marks.count; i++) shapes.Add(marks.items[i].shape + "(" + marks.items[i].size + ")");
            return Lines.Join(shapes);
        }

        /// Counts that agree, and every vertex finite and inside the bounds.
        private static void CheckBatch(Report report, QuadBatch batch, string name)
        {
            bool counts = batch.vertexCount > 0 && batch.positionCount == 3 * batch.vertexCount && batch.colorCount == 4 * batch.vertexCount
                && batch.indexCount > 0 && batch.indexCount % 3 == 0;
            report.Check(counts, "bars: batch counts (" + name + ")",
                "vertices " + batch.vertexCount + ", positions " + batch.positionCount + ", colours " + batch.colorCount + ", indices " + batch.indexCount);
            string outside = null;
            for (int v = 0; v < batch.vertexCount && outside == null; v++)
            {
                for (int axis = 0; axis < 3; axis++)
                {
                    double value = batch.positions[3 * v + axis];
                    double half = batch.boundsSize[axis] / 2;
                    if (!double.IsFinite(value) || value < batch.boundsCenter[axis] - half || value > batch.boundsCenter[axis] + half)
                    {
                        outside = "vertex " + v + " axis " + axis + " = " + value;
                        break;
                    }
                }
            }
            report.Check(outside == null, "bars: every vertex inside the bounds (" + name + ")", outside);
        }
    }
}
