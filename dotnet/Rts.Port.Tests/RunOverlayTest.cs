// The test of the part "overlay", files of the group run-overlay (docs/unity/unity-layer.md, section 7.7).
// 1. The sections footprint, rings, ghost and markers of dotnet/oracle/run/overlay.txt, written by
//    tools/port/run-oracles/overlay.mjs from the TypeScript code. The line formats are described at the top of that
//    file. A value that the TypeScript reads from a Float32Array is cast to float here before it is printed.
// 2. Hand checks of the code that has no TypeScript twin: vertex colours, the quad batch, the geometry of each mark
//    shape, ghostOf, the fields of the marks that the oracle does not see, and the checks that throw. Every expected
//    value below was worked out by hand from the rule, not copied from the C# output.
using System;
using System.Collections.Generic;
using Rts.Play;
using Rts.Run;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class RunOverlayTest
    {
        public static void Run(string root, Report report)
        {
            RunTestTools.CheckSections(root, "overlay", report, Produce);
            Hand(report, "vertex colours", VertexColors);
            Hand(report, "quad batch limits", QuadBatchLimits);
            Hand(report, "mark list", MarkListReuse);
            Hand(report, "mark list resets every field", MarkReset);
            Hand(report, "counts per shape", CountsPerShape);
            Hand(report, "band on flat ground", BandOnFlatGround);
            Hand(report, "band triangles of two bands", BandTriangles);
            Hand(report, "band on a slope", BandOnSlope);
            Hand(report, "winding", Winding);
            Hand(report, "billboard corners", BillboardCorners);
            Hand(report, "frame and plate corners", FrameAndPlateCorners);
            Hand(report, "ghostOf", GhostOfModes);
            Hand(report, "selection mark fields", SelectionMarkFields);
            Hand(report, "ghost mark fields", GhostMarkFields);
            Hand(report, "order marker fields and checks", OrderMarkerChecks);
            Hand(report, "structure model heights", StructureModelHeights);
        }

        // ---------------------------------------------------------------- oracle sections

        private static void Produce(OracleSection section, SectionOut t)
        {
            switch (section.header)
            {
                case "footprint": FootprintCases(section, t); break;
                case "rings": RingsCases(section, t); break;
                case "ghost": GhostCases(section, t); break;
                case "markers": MarkerCases(section, t); break;
                default: throw new FormatException("unknown overlay section: " + section.header);
            }
        }

        /// A "map" line: builds its heightfield into grounds and copies the line. False for a case line.
        private static bool MapLine(string line, SectionOut t, Dictionary<string, Heightfield> grounds)
        {
            if (Lines.IsCase(line)) return false;
            if (!line.StartsWith("map ", StringComparison.Ordinal)) throw new FormatException("not a map line: " + line);
            string name;
            MapRender map = Lines.ParseMap(line, out name);
            grounds[name] = HeightfieldModule.CreateHeightfield(map);
            t.Line(line);
            return true;
        }

        private static Heightfield GroundOf(Dictionary<string, Heightfield> grounds, string name)
        {
            Heightfield ground;
            if (!grounds.TryGetValue(name, out ground)) throw new FormatException("no map line for " + name);
            return ground;
        }

        /// A value that the TypeScript reads from a Float32Array.
        private static string F(double value)
        {
            return Lines.R((double)(float)value);
        }

        private static void FootprintCases(OracleSection section, SectionOut t)
        {
            Dictionary<string, Heightfield> grounds = new Dictionary<string, Heightfield>();
            foreach (string line in section.lines)
            {
                if (MapLine(line, t, grounds)) continue;
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                if (w.Length != 5 || w[0] != "footprint") throw new FormatException("unknown footprint case: " + input);
                Heightfield ground = GroundOf(grounds, w[1]);
                double x0 = Lines.Real(w[2]);
                double z0 = Lines.Real(w[3]);
                int side = Lines.Int(w[4]);
                t.Case(input, () =>
                {
                    FootprintGround level = FootprintModule.FootprintGround_(ground.HeightAt, x0, z0, side, new FootprintGround());
                    return Lines.R(level.min) + "," + Lines.R(level.max);
                });
            }
        }

        private static void RingsCases(OracleSection section, SectionOut t)
        {
            Dictionary<string, Heightfield> grounds = new Dictionary<string, Heightfield>();
            foreach (string line in section.lines)
            {
                if (MapLine(line, t, grounds)) continue;
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                if (w.Length != 3 || w[0] != "rings") throw new FormatException("unknown rings case: " + input);
                Heightfield ground = GroundOf(grounds, w[1]);
                List<RingItem> items = ParseRingItems(w[2]);
                t.Case(input, () =>
                {
                    MarkList marks = new MarkList(8);
                    SelectionMarks.Rings(items, ground, marks);
                    return RingMarksText(marks);
                });
            }
        }

        /// "-" or "<kind>:<x>:<z>:<size>;..." with kind "ring" or "square".
        private static List<RingItem> ParseRingItems(string text)
        {
            List<RingItem> items = new List<RingItem>();
            if (text == "-") return items;
            foreach (string part in text.Split(';'))
            {
                string[] f = part.Split(':');
                if (f.Length != 4 || (f[0] != "ring" && f[0] != "square")) throw new FormatException("not a ring item: " + part);
                items.Add(new RingItem { x = Lines.Real(f[1]), z = Lines.Real(f[2]), size = Lines.Real(f[3]), square = f[0] == "square" });
            }
            return items;
        }

        /// "<kind>:<size>:<x>:<y>:<z>;..." (the TypeScript's m0, m12, m13, m14), "-" when empty.
        private static string RingMarksText(MarkList marks)
        {
            List<string> parts = new List<string>();
            for (int i = 0; i < marks.count; i++)
            {
                Mark mark = marks.items[i];
                string kind = mark.shape == MarkShape.Band ? "ring" : mark.shape == MarkShape.Frame ? "square" : "shape" + (int)mark.shape;
                parts.Add(kind + ":" + F(mark.size) + ":" + F(mark.x) + ":" + F(mark.y) + ":" + F(mark.z));
            }
            return parts.Count == 0 ? "-" : string.Join(";", parts);
        }

        private static void GhostCases(OracleSection section, SectionOut t)
        {
            Dictionary<string, Heightfield> grounds = new Dictionary<string, Heightfield>();
            foreach (string line in section.lines)
            {
                if (MapLine(line, t, grounds)) continue;
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                bool none = w.Length == 3 && w[2] == "null";
                if (w[0] != "ghost" || (!none && w.Length != 6)) throw new FormatException("unknown ghost case: " + input);
                Heightfield ground = GroundOf(grounds, w[1]);
                GhostState ghost = none ? null : new GhostState { tileX = Lines.Int(w[2]), tileY = Lines.Int(w[3]), footprint = Lines.Int(w[4]), state = w[5] };
                t.Case(input, () =>
                {
                    MarkList marks = new MarkList(2);
                    SelectionMarks.Ghost(ghost, ground, marks);
                    if (marks.count == 0) return "-";
                    Mark mark = marks.items[0];
                    if (marks.count != 1 || mark.shape != MarkShape.Plate) return "marks=" + marks.count + " shape=" + mark.shape;
                    // Doubles of Babylon's Vector3 and Color3 in the TypeScript: no float cast.
                    return string.Join(",", new string[]
                    {
                        Lines.R(mark.x), Lines.R(mark.y), Lines.R(mark.z), Lines.R(mark.size),
                        Lines.R(mark.r), Lines.R(mark.g), Lines.R(mark.b), Lines.R(mark.a),
                    });
                });
            }
        }

        /// One pool for the whole section, as the TypeScript's.
        private static void MarkerCases(OracleSection section, SectionOut t)
        {
            Dictionary<string, Heightfield> grounds = new Dictionary<string, Heightfield>();
            OrderMarkers markers = new OrderMarkers();
            foreach (string line in section.lines)
            {
                if (MapLine(line, t, grounds)) continue;
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                if (w[0] == "add" && w.Length == 4) AddCase(t, input, w, markers);
                else if (w[0] == "update" && w.Length == 3) UpdateCase(t, input, GroundOf(grounds, w[1]), Lines.Real(w[2]), markers);
                else throw new FormatException("unknown markers case: " + input);
            }
        }

        private static void AddCase(SectionOut t, string input, string[] w, OrderMarkers markers)
        {
            double x = Lines.Real(w[1]);
            double z = Lines.Real(w[2]);
            string kind = w[3];
            t.Case(input, () =>
            {
                markers.Add(x, z, kind);
                return "ok";
            });
        }

        /// "<x>:<y>:<z>:<diameter>:<r>:<g>:<b>:<a>;..." per live marker, "-" when none.
        private static void UpdateCase(SectionOut t, string input, Heightfield ground, double dtMs, OrderMarkers markers)
        {
            t.Case(input, () =>
            {
                MarkList marks = new MarkList(16);
                markers.Update(dtMs, ground, marks);
                List<string> parts = new List<string>();
                for (int i = 0; i < marks.count; i++)
                {
                    Mark mark = marks.items[i];
                    if (mark.shape != MarkShape.Band) return "shape=" + mark.shape;
                    parts.Add(F(mark.x) + ":" + F(mark.y) + ":" + F(mark.z) + ":" + F(mark.size) + ":" + F(mark.r) + ":" + F(mark.g) + ":" + F(mark.b) + ":" + F(mark.a));
                }
                return parts.Count == 0 ? "-" : string.Join(";", parts);
            });
        }

        // ---------------------------------------------------------------- hand checks

        /// One check: `check` returns null when it passes, else what went wrong. An exception fails only this check.
        private static void Hand(Report report, string name, Func<string> check)
        {
            string failure;
            try
            {
                failure = check();
            }
            catch (Exception error)
            {
                failure = "threw " + error.GetType().Name + ": " + error.Message;
            }
            report.Check(failure == null, "overlay: " + name, failure);
        }

        /// True when the action throws a SimException (the exception of Rts.Run).
        private static bool Throws(Action action)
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

        private static bool Near(double actual, double expected, double tolerance)
        {
            return Math.Abs(actual - expected) <= tolerance;
        }

        private static string PointText(QuadBatch batch, int vertex)
        {
            int p = 3 * vertex;
            return "(" + batch.positions[p] + ", " + batch.positions[p + 1] + ", " + batch.positions[p + 2] + ")";
        }

        /// A map whose tiles all have the height step `level`: the ground is level x 0.1 everywhere.
        private static Heightfield FlatGround(int width, int height, byte level)
        {
            byte[] heights = new byte[width * height];
            for (int i = 0; i < heights.Length; i++) heights[i] = level;
            return GroundOf(width, height, heights);
        }

        private static Heightfield GroundOf(int width, int height, byte[] heights)
        {
            int tiles = width * height;
            MapRender map = new MapRender
            {
                width = width,
                height = height,
                heights = heights,
                blend = new byte[tiles * 4],
                passable = new byte[tiles],
                waterLevel = 0,
            };
            return HeightfieldModule.CreateHeightfield(map);
        }

        private static CameraPose Pose(double rightX, double rightY, double rightZ, double upX, double upY, double upZ)
        {
            CameraPose pose = new CameraPose();
            pose.rightX = rightX;
            pose.rightY = rightY;
            pose.rightZ = rightZ;
            pose.upX = upX;
            pose.upY = upY;
            pose.upZ = upZ;
            return pose;
        }

        private static QuadBatch SmallBatch(int vertices, int indices)
        {
            return new QuadBatch(vertices, indices, new double[] { 0, 0, 0 }, new double[] { 1, 1, 1 });
        }

        /// A mark with every field given; colour SELECTION_COLOR, alpha 1.
        private static Mark AddMark(MarkList marks, MarkShape shape, double x, double y, double z, double size, double line)
        {
            Mark mark = marks.Add(shape);
            mark.x = x;
            mark.y = y;
            mark.z = z;
            mark.size = size;
            mark.line = line;
            mark.r = 0.35;
            mark.g = 1;
            mark.b = 0.45;
            mark.a = 1;
            return mark;
        }

        // The sRGB transfer function, worked out in double for each input: 0.04045 / 12.92 x 255 = 0.80 -> 1;
        // 0.08 -> 1.83 -> 2; 0.22 -> 10.12 -> 10; 0.35 -> 25.62 -> 26; 0.42 -> 37.57 -> 38; 0.5 -> 54.58 -> 55;
        // 0.62 -> 87.31 -> 87; 0.95 -> 226.95 -> 227. Alpha: 0.42 x 255 = 107.1 -> 107; 0.475 x 255 = 121.125 -> 121.
        // Two alphas round up, so that a cast that cuts the fraction fails: 0.5 x 255 = 127.5 -> 128 and
        // 0.002 x 255 = 0.51 -> 1.
        private static string VertexColors()
        {
            double[] inputs = { 0, 0.04045, 0.08, 0.22, 0.35, 0.42, 0.5, 0.62, 0.95, 1, -0.5, 1.5 };
            int[] expected = { 0, 1, 2, 10, 26, 38, 55, 87, 227, 255, 0, 255 };
            for (int i = 0; i < inputs.Length; i++)
            {
                byte got = VertexColor.LinearByte(inputs[i]);
                if (got != expected[i]) return "LinearByte(" + inputs[i] + ") = " + got + ", expected " + expected[i];
            }
            double[] alphas = { 0.42, 0.475, 0, 1, -1, 2, 0.5, 0.002 };
            int[] alphaBytes = { 107, 121, 0, 255, 0, 255, 128, 1 };
            for (int i = 0; i < alphas.Length; i++)
            {
                byte got = VertexColor.AlphaByte(alphas[i]);
                if (got != alphaBytes[i]) return "AlphaByte(" + alphas[i] + ") = " + got + ", expected " + alphaBytes[i];
            }
            if (!Throws(() => VertexColor.LinearByte(double.NaN))) return "LinearByte(NaN) did not throw";
            if (!Throws(() => VertexColor.AlphaByte(double.NaN))) return "AlphaByte(NaN) did not throw";
            return null;
        }

        private static string QuadBatchLimits()
        {
            QuadBatch batch = SmallBatch(4, 6);
            for (int i = 0; i < 4; i++)
            {
                int index = batch.AddVertex(i, 0.5, -i, 10, 20, 30, 40);
                if (index != i) return "vertex " + i + " got index " + index;
            }
            if (!Throws(() => batch.AddVertex(9, 0, 0, 0, 0, 0, 0))) return "a 5th vertex in a batch of 4 did not throw";
            batch.AddTriangle(0, 1, 2);
            batch.AddTriangle(0, 2, 3);
            if (!Throws(() => batch.AddTriangle(1, 2, 3))) return "a 3rd triangle in a batch of 6 indices did not throw";
            if (batch.vertexCount != 4 || batch.positionCount != 12 || batch.colorCount != 16 || batch.indexCount != 6)
            {
                return "counts after 4 vertices and 2 triangles: " + batch.vertexCount + ", " + batch.positionCount + ", " + batch.colorCount + ", " + batch.indexCount;
            }
            if (batch.positions[9] != 3f || batch.positions[10] != 0.5f || batch.positions[11] != -3f) return "vertex 3 is " + PointText(batch, 3);
            if (batch.colors[12] != 10 || batch.colors[15] != 40) return "the colour of vertex 3 is wrong";
            if (batch.indices[3] != 0 || batch.indices[4] != 2 || batch.indices[5] != 3) return "the second triangle is wrong";
            batch.Clear();
            if (batch.vertexCount != 0 || batch.positionCount != 0 || batch.colorCount != 0 || batch.indexCount != 0) return "Clear left a count above 0";
            if (!Throws(() => batch.AddVertex(double.NaN, 0, 0, 0, 0, 0, 0))) return "a NaN vertex did not throw";
            if (!Throws(() => batch.AddVertex(0, double.PositiveInfinity, 0, 0, 0, 0, 0))) return "an infinite vertex did not throw";
            if (!Throws(() => batch.AddVertex(0, 0, 1e300, 0, 0, 0, 0))) return "a vertex beyond the float range did not throw";
            if (batch.vertexCount != 0) return "a refused vertex was counted";
            batch.AddVertex(0, 0, 0, 0, 0, 0, 0);
            batch.AddVertex(1, 0, 0, 0, 0, 0, 0);
            batch.AddVertex(0, 0, 1, 0, 0, 0, 0);
            if (!Throws(() => batch.AddTriangle(0, 1, 9))) return "AddTriangle(0, 1, 9) with 3 vertices did not throw";
            if (!Throws(() => batch.AddTriangle(-1, 0, 1))) return "AddTriangle(-1, 0, 1) did not throw";
            if (!Throws(() => batch.AddTriangle(0, 1, 3))) return "AddTriangle(0, 1, 3) with 3 vertices did not throw";
            if (batch.indexCount != 0) return "a refused triangle was counted";
            if (!Throws(() => SmallBatch(2, 6))) return "a vertex capacity of 2 did not throw";
            if (!Throws(() => SmallBatch(QuadBatch.MAX_VERTICES + 1, 6))) return "a vertex capacity of 65537 did not throw";
            if (!Throws(() => SmallBatch(4, 7))) return "an index capacity of 7 did not throw";
            if (!Throws(() => SmallBatch(4, 0))) return "an index capacity of 0 did not throw";
            if (!Throws(() => new QuadBatch(4, 6, new double[] { 0, 0 }, new double[] { 1, 1, 1 }))) return "a bounds centre of 2 values did not throw";
            if (!Throws(() => new QuadBatch(4, 6, new double[] { 0, double.NaN, 0 }, new double[] { 1, 1, 1 }))) return "a NaN bounds centre did not throw";
            if (!Throws(() => new QuadBatch(4, 6, new double[] { 0, 0, 0 }, new double[] { 1, 0, 1 }))) return "a bounds size of 0 did not throw";
            QuadBatch full = new QuadBatch(QuadBatch.MAX_VERTICES, OverlayStyle.INDEX_CAPACITY, new double[] { 1, 2, 3 }, new double[] { 4, 5, 6 });
            if (full.positions.Length != 3 * QuadBatch.MAX_VERTICES || full.colors.Length != 4 * QuadBatch.MAX_VERTICES || full.indices.Length != OverlayStyle.INDEX_CAPACITY)
            {
                return "the arrays of a full-size batch have the wrong lengths";
            }
            if (full.boundsCenter[2] != 3 || full.boundsSize[0] != 4) return "the bounds were not kept";
            // A Unity mesh with 16-bit indices holds the vertices 0 to 65535: 65536 vertices at most. The constants go
            // through locals, so that the compiler does not fold the comparisons.
            int maxVertices = QuadBatch.MAX_VERTICES;
            int vertexCapacity = OverlayStyle.VERTEX_CAPACITY;
            int indexCapacity = OverlayStyle.INDEX_CAPACITY;
            if (maxVertices != 65536) return "MAX_VERTICES is " + maxVertices + ", expected 65536";
            if (!Throws(() => SmallBatch(65537, 6))) return "a vertex capacity of 65537 did not throw";
            // The smallest legal batch holds one triangle: 3 vertices and 3 indices.
            QuadBatch smallest = SmallBatch(3, 3);
            smallest.AddVertex(0, 0, 0, 0, 0, 0, 0);
            smallest.AddVertex(0, 0, 1, 0, 0, 0, 0);
            smallest.AddVertex(1, 0, 1, 0, 0, 0, 0);
            smallest.AddTriangle(0, 1, 2);
            if (smallest.vertexCount != 3 || smallest.indexCount != 3) return "the batch of 3 vertices and 3 indices did not take one triangle";
            if (!Throws(() => new QuadBatch(4, 6, new double[] { 0, 0, 0 }, new double[] { 1, double.PositiveInfinity, 1 }))) return "an infinite bounds size did not throw";
            if (!Throws(() => new QuadBatch(4, 6, new double[] { double.NegativeInfinity, 0, 0 }, new double[] { 1, 1, 1 }))) return "an infinite bounds centre did not throw";
            // Each shape adds at most one triangle per vertex (a band 64 of each, a quad 2 per 4 vertices), so the
            // overlay's indices must not run out before its vertices; and its vertices must fit a 16-bit mesh.
            if (indexCapacity < 3 * vertexCapacity) return "INDEX_CAPACITY " + indexCapacity + " is below 3 x VERTEX_CAPACITY " + vertexCapacity;
            if (vertexCapacity > 65536) return "VERTEX_CAPACITY " + vertexCapacity + " is above 65536";
            return null;
        }

        private static string MarkListReuse()
        {
            if (!Throws(() => new MarkList(0))) return "MarkList(0) did not throw";
            MarkList marks = new MarkList(1);
            Mark first = marks.Add(MarkShape.Band);
            first.x = 5;
            first.a = 0.5;
            marks.Add(MarkShape.Frame);
            marks.Add(MarkShape.Billboard);
            if (marks.count != 3 || marks.items.Length < 3) return "after 3 adds: count " + marks.count + ", capacity " + marks.items.Length;
            if (!ReferenceEquals(marks.items[0], first) || marks.items[2].shape != MarkShape.Billboard) return "the list did not keep its marks in order";
            marks.Clear();
            if (marks.count != 0) return "Clear left count " + marks.count;
            Mark again = marks.Add(MarkShape.Plate);
            if (!ReferenceEquals(again, first)) return "Add after Clear did not reuse the first Mark";
            if (again.shape != MarkShape.Plate || again.x != 0 || again.a != 0) return "Add did not reset the reused Mark";
            return null;
        }

        // A reused Mark must lose every value of the frame before: the shapes leave some fields unset (a plate sets no
        // line, a ring no shift), so a stale value would move or reshape the next mark. Every field gets a value that
        // is not 0, then Add must give 0 for each.
        private static string MarkReset()
        {
            MarkList marks = new MarkList(1);
            Mark old = marks.Add(MarkShape.Billboard);
            old.x = 1;
            old.y = 2;
            old.z = 3;
            old.size = 4;
            old.height = 5;
            old.line = 6;
            old.lift = 7;
            old.shift = 8;
            old.r = 0.1;
            old.g = 0.2;
            old.b = 0.3;
            old.a = 0.4;
            marks.Clear();
            Mark mark = marks.Add(MarkShape.Band);
            if (!ReferenceEquals(mark, old)) return "Add after Clear did not reuse the Mark";
            if (mark.shape != MarkShape.Band) return "the reused Mark has the shape " + mark.shape + ", expected Band";
            string[] names = { "x", "y", "z", "size", "height", "line", "lift", "shift", "r", "g", "b", "a" };
            double[] values = { mark.x, mark.y, mark.z, mark.size, mark.height, mark.line, mark.lift, mark.shift, mark.r, mark.g, mark.b, mark.a };
            for (int i = 0; i < names.Length; i++)
            {
                if (values[i] != 0) return "the reused Mark has " + names[i] + " = " + values[i] + ", expected 0";
            }
            return null;
        }

        private static string CountsPerShape()
        {
            Heightfield ground = FlatGround(32, 32, 20);
            CameraPose camera = Pose(1, 0, 0, 0, 1, 0);
            MarkShape[] shapes = { MarkShape.Band, MarkShape.Frame, MarkShape.Plate, MarkShape.Billboard };
            int[] vertices = { 64, 16, 4, 4 };
            int[] indices = { 192, 24, 6, 6 };
            QuadBatch batch = SmallBatch(256, 768);
            MarkList marks = new MarkList(1);
            for (int k = 0; k < shapes.Length; k++)
            {
                batch.Clear();
                marks.Clear();
                Mark mark = AddMark(marks, shapes[k], 10, 2, 20, 2, 0.1);
                mark.height = 0.5;
                mark.lift = 0.08;
                OverlayGeometry.Append(batch, marks, ground, camera);
                if (batch.vertexCount != vertices[k] || batch.indexCount != indices[k])
                {
                    return shapes[k] + ": " + batch.vertexCount + " vertices, " + batch.indexCount + " indices; expected " + vertices[k] + ", " + indices[k];
                }
                if (batch.positionCount != 3 * batch.vertexCount || batch.colorCount != 4 * batch.vertexCount) return shapes[k] + ": position or colour count is wrong";
            }
            // All four in one list: the counts add up, in list order.
            batch.Clear();
            marks.Clear();
            for (int k = 0; k < shapes.Length; k++) AddMark(marks, shapes[k], 10, 2, 20, 2, 0.1).height = 0.5;
            OverlayGeometry.Append(batch, marks, ground, camera);
            if (batch.vertexCount != 88 || batch.indexCount != 228) return "four marks: " + batch.vertexCount + " vertices, " + batch.indexCount + " indices; expected 88, 228";
            // A billboard needs the camera; the other shapes do not.
            batch.Clear();
            marks.Clear();
            AddMark(marks, MarkShape.Band, 10, 2, 20, 2, 0.1);
            OverlayGeometry.Append(batch, marks, ground, null);
            AddMark(marks, MarkShape.Billboard, 10, 2, 20, 2, 0.1);
            if (!Throws(() => OverlayGeometry.Append(batch, marks, ground, null))) return "a billboard without a camera pose did not throw";
            return null;
        }

        // Flat ground of height 20 x 0.1 = 2. Band at (10, 20), size 2, line 0.14: radii 0.93 and 1.07; lift 0.08,
        // so every vertex is at y 2.08. Vertex 2k is inner, vertex 2k + 1 outer, at the angle 2 PI k / 32.
        private static string BandOnFlatGround()
        {
            Heightfield ground = FlatGround(32, 32, 20);
            QuadBatch batch = SmallBatch(256, 768);
            MarkList marks = new MarkList(1);
            Mark mark = AddMark(marks, MarkShape.Band, 10, 2.08, 20, 2, 0.14);
            mark.lift = 0.08;
            OverlayGeometry.Append(batch, marks, ground, null);
            float[] p = batch.positions;
            if (!Near(p[0], 10.93, 1e-6) || !Near(p[1], 2.08, 1e-6) || !Near(p[2], 20, 1e-6)) return "vertex 0 is " + PointText(batch, 0) + ", expected (10.93, 2.08, 20)";
            if (!Near(p[3], 11.07, 1e-6) || !Near(p[4], 2.08, 1e-6) || !Near(p[5], 20, 1e-6)) return "vertex 1 is " + PointText(batch, 1) + ", expected (11.07, 2.08, 20)";
            for (int k = 0; k < OverlayGeometry.BAND_SEGMENTS; k++)
            {
                double angle = 2 * Math.PI * k / 32;
                double[] radii = { 0.93, 1.07 };
                for (int side = 0; side < 2; side++)
                {
                    int vertex = 2 * k + side;
                    double x = 10 + radii[side] * Math.Cos(angle);
                    double z = 20 + radii[side] * Math.Sin(angle);
                    if (!Near(p[3 * vertex], x, 1e-6) || !Near(p[3 * vertex + 1], 2.08, 1e-6) || !Near(p[3 * vertex + 2], z, 1e-6))
                    {
                        return "vertex " + vertex + " is " + PointText(batch, vertex) + ", expected (" + x + ", 2.08, " + z + ")";
                    }
                }
            }
            // SELECTION_COLOR (0.35, 1, 0.45) as linear bytes: 26, 255, 44; alpha 1: 255.
            for (int v = 0; v < batch.vertexCount; v++)
            {
                int c = 4 * v;
                if (batch.colors[c] != 26 || batch.colors[c + 1] != 255 || batch.colors[c + 2] != 44 || batch.colors[c + 3] != 255)
                {
                    return "vertex " + v + " has the colour " + batch.colors[c] + ", " + batch.colors[c + 1] + ", " + batch.colors[c + 2] + ", " + batch.colors[c + 3];
                }
            }
            return null;
        }

        // Two bands in one batch, as two selected units give. Flat ground at 2, lift 0.08. Band 0 at (10, 20), size 2,
        // line 0.14: vertices 0 to 63. Band 1 at (5, 8), size 1, line 0.1: vertices 64 to 127, radii 0.45 and 0.55,
        // so vertex 64 is (5.45, 2.08, 8) and vertex 65 is (5.55, 2.08, 8).
        // The rule, for a band whose first vertex is f and a segment k with k1 = (k + 1) % 32: the triangles
        // (f + 2k, f + 2k1, f + 2k1 + 1) and (f + 2k, f + 2k1 + 1, f + 2k + 1), at indices 6 (32 b + k) on.
        // Worked out by hand: band 0, k = 0: (0, 2, 3), (0, 3, 1). Band 1, k = 31 (k1 = 0): (126, 64, 65), (126, 65, 127).
        // The winding check cannot see a triangle of the right turn over the wrong corners, nor a second band that
        // points at the vertices of the first.
        private static string BandTriangles()
        {
            Heightfield ground = FlatGround(32, 32, 20);
            QuadBatch batch = SmallBatch(128, 384);
            MarkList marks = new MarkList(2);
            AddMark(marks, MarkShape.Band, 10, 2.08, 20, 2, 0.14).lift = 0.08;
            AddMark(marks, MarkShape.Band, 5, 2.08, 8, 1, 0.1).lift = 0.08;
            OverlayGeometry.Append(batch, marks, ground, null);
            if (batch.vertexCount != 128 || batch.indexCount != 384) return batch.vertexCount + " vertices, " + batch.indexCount + " indices; expected 128, 384";
            float[] p = batch.positions;
            if (!Near(p[192], 5.45, 1e-6) || !Near(p[193], 2.08, 1e-6) || !Near(p[194], 8, 1e-6)) return "vertex 64 is " + PointText(batch, 64) + ", expected (5.45, 2.08, 8)";
            if (!Near(p[195], 5.55, 1e-6) || !Near(p[196], 2.08, 1e-6) || !Near(p[197], 8, 1e-6)) return "vertex 65 is " + PointText(batch, 65) + ", expected (5.55, 2.08, 8)";
            int[] firstSegment = { 0, 2, 3, 0, 3, 1 };
            for (int j = 0; j < 6; j++)
            {
                if (batch.indices[j] != firstSegment[j]) return "band 0, segment 0: index " + j + " is " + batch.indices[j] + ", expected " + firstSegment[j];
            }
            int[] lastSegment = { 126, 64, 65, 126, 65, 127 };
            for (int j = 0; j < 6; j++)
            {
                if (batch.indices[378 + j] != lastSegment[j]) return "band 1, segment 31: index " + j + " is " + batch.indices[378 + j] + ", expected " + lastSegment[j];
            }
            for (int band = 0; band < 2; band++)
            {
                int f = 64 * band;
                for (int k = 0; k < 32; k++)
                {
                    int k1 = (k + 1) % 32;
                    int[] want = { f + 2 * k, f + 2 * k1, f + 2 * k1 + 1, f + 2 * k, f + 2 * k1 + 1, f + 2 * k + 1 };
                    int at = 6 * (32 * band + k);
                    for (int j = 0; j < 6; j++)
                    {
                        if (batch.indices[at + j] != want[j]) return "band " + band + ", segment " + k + ": index " + j + " is " + batch.indices[at + j] + ", expected " + want[j];
                    }
                }
            }
            return null;
        }

        // Tile columns of height steps 0, 15, 30, 45: the corner heights along x are 0, 0.75, 2.25, 3.75, 4.5.
        // Each vertex of a band must sit at the ground under it plus the lift. The positions are floats, so the
        // ground under the stored point differs from the ground under the computed point by at most a few 1e-6.
        private static string BandOnSlope()
        {
            byte[] heights = new byte[16];
            for (int i = 0; i < 16; i++) heights[i] = (byte)(15 * (i % 4));
            Heightfield ground = GroundOf(4, 4, heights);
            QuadBatch batch = SmallBatch(256, 768);
            MarkList marks = new MarkList(1);
            Mark mark = AddMark(marks, MarkShape.Band, 2, ground.HeightAt(2, 2) + 0.08, 2, 2, 0.2);
            mark.lift = 0.08;
            OverlayGeometry.Append(batch, marks, ground, null);
            double low = double.PositiveInfinity;
            double high = double.NegativeInfinity;
            for (int v = 0; v < batch.vertexCount; v++)
            {
                double x = batch.positions[3 * v];
                double y = batch.positions[3 * v + 1];
                double z = batch.positions[3 * v + 2];
                double expected = ground.HeightAt(x, z) + 0.08;
                if (!Near(y, expected, 1e-4)) return "vertex " + v + " is at y " + y + ", the ground under it gives " + expected;
                low = Math.Min(low, y);
                high = Math.Max(high, y);
            }
            // The band spans x 0.9 to 3.1: the ground there rises from 0.675 to 3.825, so y spans more than 3.
            if (high - low < 2) return "the band does not follow the slope: y from " + low + " to " + high;
            return null;
        }

        /// (b - a) x (c - a) in the plane of two coordinates: below 0 is clockwise when the first axis points right
        /// and the second points up.
        private static double Turn(double ax, double ay, double bx, double by, double cx, double cy)
        {
            return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
        }

        private static string Winding()
        {
            Heightfield ground = FlatGround(32, 32, 20);
            QuadBatch batch = SmallBatch(256, 768);
            MarkList marks = new MarkList(4);
            AddMark(marks, MarkShape.Band, 10, 2.08, 20, 2, 0.14).lift = 0.08;
            AddMark(marks, MarkShape.Frame, 5.5, 2.16, 7.5, 3, 0.15);
            AddMark(marks, MarkShape.Plate, 3, 2.16, 4, 2, 0);
            OverlayGeometry.Append(batch, marks, ground, null);
            for (int i = 0; i < batch.indexCount; i += 3)
            {
                int a = 3 * batch.indices[i];
                int b = 3 * batch.indices[i + 1];
                int c = 3 * batch.indices[i + 2];
                float[] p = batch.positions;
                double turn = Turn(p[a], p[a + 2], p[b], p[b + 2], p[c], p[c + 2]);
                if (!(turn < 0)) return "ground triangle " + (i / 3) + " is not clockwise from above (" + turn + ")";
            }
            // A billboard seen by a camera that looks down at 53 degrees: right (1, 0, 0), up (0, 0.6, 0.8).
            double[] right = { 1, 0, 0 };
            double[] up = { 0, 0.6, 0.8 };
            batch.Clear();
            marks.Clear();
            Mark bar = AddMark(marks, MarkShape.Billboard, 5, 2, 7, 1.9, 0);
            bar.height = 0.16;
            bar.shift = -0.3;
            OverlayGeometry.Append(batch, marks, ground, Pose(right[0], right[1], right[2], up[0], up[1], up[2]));
            double[] across = new double[4];
            double[] upward = new double[4];
            for (int v = 0; v < 4; v++)
            {
                double x = batch.positions[3 * v];
                double y = batch.positions[3 * v + 1];
                double z = batch.positions[3 * v + 2];
                across[v] = x * right[0] + y * right[1] + z * right[2];
                upward[v] = x * up[0] + y * up[1] + z * up[2];
            }
            for (int i = 0; i < 6; i += 3)
            {
                int a = batch.indices[i];
                int b = batch.indices[i + 1];
                int c = batch.indices[i + 2];
                double turn = Turn(across[a], upward[a], across[b], upward[b], across[c], upward[c]);
                if (!(turn < 0)) return "billboard triangle " + (i / 3) + " is not clockwise seen from the camera (" + turn + ")";
            }
            return null;
        }

        // Right (1, 0, 0), up (0, 1, 0), centre (5, 2, 7), shift -0.25: the centre moves to (4.75, 2, 7). Half width 1,
        // half height 0.25: corners (3.75, 1.75, 7), (3.75, 2.25, 7), (5.75, 2.25, 7), (5.75, 1.75, 7). All exact floats.
        private static string BillboardCorners()
        {
            Heightfield ground = FlatGround(8, 8, 0);
            QuadBatch batch = SmallBatch(16, 12);
            MarkList marks = new MarkList(1);
            Mark mark = AddMark(marks, MarkShape.Billboard, 5, 2, 7, 2, 0);
            mark.height = 0.5;
            mark.shift = -0.25;
            OverlayGeometry.Append(batch, marks, ground, Pose(1, 0, 0, 0, 1, 0));
            float[] expected = { 3.75f, 1.75f, 7, 3.75f, 2.25f, 7, 5.75f, 2.25f, 7, 5.75f, 1.75f, 7 };
            for (int i = 0; i < expected.Length; i++)
            {
                if (batch.positions[i] != expected[i]) return "corner " + (i / 3) + " is " + PointText(batch, i / 3);
            }
            int[] triangles = { 0, 1, 2, 0, 2, 3 };
            for (int i = 0; i < triangles.Length; i++)
            {
                if (batch.indices[i] != triangles[i]) return "the triangles are not (a, b, c), (a, c, d)";
            }
            return TurnedBillboardCorners(ground);
        }

        // A pose whose six components all differ and are not 0, so that a component read from the wrong axis or the
        // wrong coordinate moves a corner: right (0.5, 0.25, -0.75), up (0.125, 1, 0.375). The formula is linear, so
        // the axes need not be of length 1. Centre (5, 2, 7), shift 0.5: c = (5.25, 2.125, 6.625). Size 2 gives
        // across = right x 1 = (0.5, 0.25, -0.75); height 0.5 gives up x 0.25 = (0.03125, 0.25, 0.09375).
        // Bottom left c - across - up = (4.71875, 1.625, 7.28125); top left c - across + up = (4.78125, 2.125, 7.46875);
        // top right c + across + up = (5.78125, 2.625, 5.96875); bottom right c + across - up = (5.71875, 2.125, 5.78125).
        // All exact floats.
        private static string TurnedBillboardCorners(Heightfield ground)
        {
            QuadBatch batch = SmallBatch(16, 12);
            MarkList marks = new MarkList(1);
            Mark mark = AddMark(marks, MarkShape.Billboard, 5, 2, 7, 2, 0);
            mark.height = 0.5;
            mark.shift = 0.5;
            OverlayGeometry.Append(batch, marks, ground, Pose(0.5, 0.25, -0.75, 0.125, 1, 0.375));
            float[] expected = { 4.71875f, 1.625f, 7.28125f, 4.78125f, 2.125f, 7.46875f, 5.78125f, 2.625f, 5.96875f, 5.71875f, 2.125f, 5.78125f };
            for (int i = 0; i < expected.Length; i++)
            {
                if (batch.positions[i] != expected[i]) return "turned pose: corner " + (i / 3) + " is " + PointText(batch, i / 3);
            }
            return null;
        }

        // Frame of side 3 at (5.5, 7.5), line 0.15, y 1: the outer box is x in [4, 7], z in [6, 9] (exact floats).
        // The first quad is the near side along x: x in [4, 7], z in [6, 6.15]. The third is the left side along z:
        // x in [4, 4.15], z in [6.15, 8.85]. Plate of side 2 at (3, 4): x in [2, 4], z in [3, 5].
        private static string FrameAndPlateCorners()
        {
            Heightfield ground = FlatGround(16, 16, 0);
            QuadBatch batch = SmallBatch(64, 96);
            MarkList marks = new MarkList(2);
            AddMark(marks, MarkShape.Frame, 5.5, 1, 7.5, 3, 0.15);
            OverlayGeometry.Append(batch, marks, ground, null);
            float minX = float.MaxValue, maxX = float.MinValue, minZ = float.MaxValue, maxZ = float.MinValue;
            for (int v = 0; v < batch.vertexCount; v++)
            {
                float x = batch.positions[3 * v];
                float z = batch.positions[3 * v + 2];
                if (batch.positions[3 * v + 1] != 1f) return "frame vertex " + v + " is not at y 1";
                minX = Math.Min(minX, x);
                maxX = Math.Max(maxX, x);
                minZ = Math.Min(minZ, z);
                maxZ = Math.Max(maxZ, z);
            }
            if (minX != 4f || maxX != 7f || minZ != 6f || maxZ != 9f) return "frame box x " + minX + ".." + maxX + ", z " + minZ + ".." + maxZ;
            double[][] quads =
            {
                new double[] { 4, 7, 6, 6.15 },
                new double[] { 4, 7, 8.85, 9 },
                new double[] { 4, 4.15, 6.15, 8.85 },
                new double[] { 6.85, 7, 6.15, 8.85 },
            };
            for (int q = 0; q < 4; q++)
            {
                string failure = QuadCorners(batch, 4 * q, quads[q][0], quads[q][1], quads[q][2], quads[q][3]);
                if (failure != null) return "frame quad " + q + ": " + failure;
                failure = QuadTriangles(batch, 4 * q);
                if (failure != null) return "frame quad " + q + ": " + failure;
            }
            batch.Clear();
            marks.Clear();
            AddMark(marks, MarkShape.Plate, 3, 1, 4, 2, 0);
            OverlayGeometry.Append(batch, marks, ground, null);
            string plate = QuadCorners(batch, 0, 2, 4, 3, 5) ?? QuadTriangles(batch, 0);
            return plate == null ? null : "plate: " + plate;
        }

        /// The triangles (a, b, c) and (a, c, d) of the quad whose corner a is the vertex `first`, at the indices
        /// 6 x first / 4 on. The winding check passes for (b, c, d) too, which leaves a hole: only the exact list sees it.
        private static string QuadTriangles(QuadBatch batch, int first)
        {
            int[] corners = { 0, 1, 2, 0, 2, 3 };
            int at = 6 * first / 4;
            for (int j = 0; j < 6; j++)
            {
                if (batch.indices[at + j] != first + corners[j]) return "index " + (at + j) + " is " + batch.indices[at + j] + ", expected " + (first + corners[j]);
            }
            return null;
        }

        /// The corners a = (x0, z0), b = (x0, z1), c = (x1, z1), d = (x1, z0) from vertex `first` on, within 1e-6.
        private static string QuadCorners(QuadBatch batch, int first, double x0, double x1, double z0, double z1)
        {
            double[] xs = { x0, x0, x1, x1 };
            double[] zs = { z0, z1, z1, z0 };
            for (int k = 0; k < 4; k++)
            {
                int p = 3 * (first + k);
                if (!Near(batch.positions[p], xs[k], 1e-6) || !Near(batch.positions[p + 2], zs[k], 1e-6))
                {
                    return "corner " + k + " is " + PointText(batch, first + k) + ", expected x " + xs[k] + ", z " + zs[k];
                }
            }
            return null;
        }

        private static Mode Place(TilePoint tile, string refusal)
        {
            return new Mode { kind = "place", typeIndex = 1, footprint = 3, tile = tile, refusal = refusal };
        }

        private static string GhostOfModes()
        {
            TilePoint tile = new TilePoint { x = 4, y = 5 };
            if (SelectionMarks.GhostOf(new Mode { kind = "idle" }) != null) return "idle gave a ghost";
            if (SelectionMarks.GhostOf(new Mode { kind = "attackMove" }) != null) return "attackMove gave a ghost";
            if (SelectionMarks.GhostOf(Place(null, null)) != null) return "place without a tile gave a ghost";
            string[] refusals = { null, "pending", "credits", "placement", "requires" };
            string[] states = { "ok", "pending", "blocked", "blocked", "blocked" };
            for (int i = 0; i < refusals.Length; i++)
            {
                GhostState ghost = SelectionMarks.GhostOf(Place(tile, refusals[i]));
                if (ghost == null) return "place with refusal " + (refusals[i] ?? "null") + " gave no ghost";
                if (ghost.state != states[i]) return "refusal " + (refusals[i] ?? "null") + " gave the state " + ghost.state + ", expected " + states[i];
                if (ghost.tileX != 4 || ghost.tileY != 5 || ghost.footprint != 3) return "the ghost did not copy the tile (4, 5) and footprint 3";
            }
            return null;
        }

        // Flat ground at 2. A ring of size 1.6 at (10, 20): y = 2 + 0.08, band width 0.07 x 1.6, lift 0.08.
        // A square of side 3 at (10.5, 20.5): y = 2 + 0.12 + 0.04, line 0.05 x 3, no lift. Colour (0.35, 1, 0.45), alpha 1.
        private static string SelectionMarkFields()
        {
            Heightfield ground = FlatGround(32, 32, 20);
            List<RingItem> items = new List<RingItem>
            {
                new RingItem { x = 10, z = 20, size = 1.6, square = false },
                new RingItem { x = 10.5, z = 20.5, size = 3, square = true },
            };
            MarkList marks = new MarkList(1);
            SelectionMarks.Rings(items, ground, marks);
            if (marks.count != 2) return marks.count + " marks for 2 items";
            Mark ring = marks.items[0];
            Mark square = marks.items[1];
            if (ring.shape != MarkShape.Band || ring.x != 10 || ring.z != 20 || ring.y != 2.0 + 0.08 || ring.size != 1.6) return "the ring's place or size is wrong";
            if (ring.line != 0.07 * 1.6 || ring.lift != 0.08 || ring.height != 0 || ring.shift != 0) return "the ring's band width " + ring.line + " or lift " + ring.lift + " is wrong";
            if (square.shape != MarkShape.Frame || square.x != 10.5 || square.z != 20.5 || square.y != 2.0 + 0.12 + 0.04 || square.size != 3) return "the square's place or size is wrong";
            if (square.line != 0.05 * 3 || square.lift != 0) return "the square's line " + square.line + " or lift " + square.lift + " is wrong";
            for (int i = 0; i < 2; i++)
            {
                Mark mark = marks.items[i];
                if (mark.r != 0.35 || mark.g != 1 || mark.b != 0.45 || mark.a != 1) return "mark " + i + " has the wrong colour";
            }
            List<RingItem> half = new List<RingItem> { new RingItem { x = 10, z = 20, size = 2.5, square = true } };
            if (!Throws(() => SelectionMarks.Rings(half, ground, new MarkList(1)))) return "a square of side 2.5 did not throw";
            List<RingItem> many = new List<RingItem>();
            for (int i = 0; i < 256; i++) many.Add(new RingItem { x = 1 + i % 16, z = 1 + i / 16, size = 1, square = false });
            MarkList most = new MarkList(1);
            SelectionMarks.Rings(many, ground, most);
            if (most.count != 256) return "256 rings gave " + most.count + " marks";
            many.Add(new RingItem { x = 1, z = 1, size = 1, square = false });
            if (!Throws(() => SelectionMarks.Rings(many, ground, new MarkList(1)))) return "257 rings did not throw";
            return null;
        }

        // Flat ground at 2. Ghost at tile (2, 3), footprint 2, "ok": centre (3, 2 + 0.12 + 0.04, 4), side 2,
        // colour (0.3, 0.95, 0.4), alpha 0.42 (byte 107 in the batch).
        private static string GhostMarkFields()
        {
            Heightfield ground = FlatGround(16, 16, 20);
            MarkList marks = new MarkList(1);
            SelectionMarks.Ghost(new GhostState { tileX = 2, tileY = 3, footprint = 2, state = "ok" }, ground, marks);
            if (marks.count != 1) return marks.count + " marks for one ghost";
            Mark mark = marks.items[0];
            if (mark.shape != MarkShape.Plate || mark.x != 3 || mark.z != 4 || mark.y != 2.0 + 0.12 + 0.04 || mark.size != 2) return "the plate's place or size is wrong";
            if (mark.r != 0.3 || mark.g != 0.95 || mark.b != 0.4 || mark.a != 0.42 || mark.line != 0 || mark.lift != 0) return "the plate's colour or line is wrong";
            QuadBatch batch = SmallBatch(16, 12);
            OverlayGeometry.Append(batch, marks, ground, null);
            if (batch.colors[3] != 107) return "the ghost's alpha byte is " + batch.colors[3] + ", expected 107";
            marks.Clear();
            SelectionMarks.Ghost(null, ground, marks);
            if (marks.count != 0) return "a null ghost added a mark";
            if (!Throws(() => SelectionMarks.Ghost(new GhostState { tileX = 2, tileY = 3, footprint = 0, state = "ok" }, ground, marks))) return "footprint 0 did not throw";
            if (!Throws(() => SelectionMarks.Ghost(new GhostState { tileX = 2, tileY = 3, footprint = 2, state = "maybe" }, ground, marks))) return "an unknown state did not throw";
            if (marks.count != 0) return "a refused ghost added a mark";
            return null;
        }

        // Flat ground at 2. A new move marker after an update of 0 ms: t = 0, diameter 1.8, band width 0.09 x 1.8,
        // lift 0.1, y 2 + 0.1, colour (0.35, 1, 0.45), alpha 1.
        private static string OrderMarkerChecks()
        {
            Heightfield ground = FlatGround(16, 16, 20);
            OrderMarkers markers = new OrderMarkers();
            if (!Throws(() => markers.Add(1, 2, "teleport"))) return "the kind \"teleport\" did not throw";
            if (!Throws(() => markers.Add(double.NaN, 2, "move"))) return "a NaN x did not throw";
            markers.Add(3, 4, "move");
            MarkList marks = new MarkList(1);
            markers.Update(0, ground, marks);
            if (marks.count != 1) return marks.count + " marks for one marker";
            Mark mark = marks.items[0];
            if (mark.shape != MarkShape.Band || mark.x != 3 || mark.z != 4 || mark.y != 2.0 + 0.1 || mark.size != 1.8) return "the marker's place or size is wrong";
            if (mark.line != 0.09 * 1.8 || mark.lift != 0.1 || mark.a != 1) return "the marker's band width " + mark.line + ", lift " + mark.lift + " or alpha " + mark.a + " is wrong";
            if (mark.r != 0.35 || mark.g != 1 || mark.b != 0.45) return "the marker's colour is wrong";
            // 300 ms later: t = 300 / 600 = 0.5, diameter 1.8 x (1 - 0.65 x 0.5) = 1.215, band width 0.09 x 1.215
            // = 0.10935 (the torus thickness scales with the diameter, markers.ts:37,99-101), alpha 0.5. At t = 0 a
            // band width of 0.09 x the start diameter looks the same, so only an aged marker sees it.
            MarkList aged = new MarkList(1);
            markers.Update(300, ground, aged);
            if (aged.count != 1) return aged.count + " marks for one marker after 300 ms";
            Mark older = aged.items[0];
            if (!Near(older.size, 1.215, 1e-12) || !Near(older.line, 0.10935, 1e-12)) return "after 300 ms the diameter is " + older.size + " and the band width " + older.line + ", expected 1.215 and 0.10935";
            if (older.a != 0.5 || older.lift != 0.1 || !Near(older.y, 2.1, 1e-12)) return "after 300 ms the alpha is " + older.a + ", the lift " + older.lift + ", y " + older.y;
            if (!Throws(() => markers.Update(-1, ground, new MarkList(1)))) return "a negative dtMs did not throw";
            if (!Throws(() => markers.Update(double.NaN, ground, new MarkList(1)))) return "a NaN dtMs did not throw";
            return null;
        }

        private static string StructureModelHeights()
        {
            if (OverlayStyle.StructureModelHeight("usa_headquarters") != 3.25) return "usa_headquarters";
            if (OverlayStyle.StructureModelHeight("usa_training_ground") != 1.65) return "usa_training_ground";
            if (OverlayStyle.StructureModelHeight("usa_vehicle_plant") != 2.15) return "usa_vehicle_plant";
            if (!Throws(() => OverlayStyle.StructureModelHeight("usa_cargo_hauler"))) return "the id \"harvester\" did not throw";
            return null;
        }
    }
}
