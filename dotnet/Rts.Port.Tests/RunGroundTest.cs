// The test of the part "ground" (docs/unity/unity-layer.md, section 7.7). First the sections of
// dotnet/oracle/run/ground.txt (written by tools/port/run-oracles/ground.mjs from the TypeScript code): the ground mesh,
// the baked colours, the water quad and the fog mask. Then hand checks of the rules that have no TypeScript twin: the
// winding for Unity, the fog mesh and its lift, the fog alphas, the revision count and the fog size product.
//
// The line formats are described at the top of ground.mjs; this file writes the same text.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using Rts.Play;
using Rts.Run;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class RunGroundTest
    {
        private const string FILE_KEY = "file=";

        public static void Run(string root, Report report)
        {
            RunTestTools.CheckSections(root, "ground", report, (section, t) => Produce(root, section, t));
            HandChecks(root, report);
        }

        // ---------------------------------------------------------------- oracle sections

        private static void Produce(string root, OracleSection section, SectionOut t)
        {
            Dictionary<string, MapRender> maps = new Dictionary<string, MapRender>();
            Dictionary<string, GroundGeometry> geometries = new Dictionary<string, GroundGeometry>();
            FogCases fog = new FogCases();
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line))
                {
                    ReadMap(root, line, maps);
                    t.Line(line);
                    continue;
                }
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "counts":
                        t.Case(input, () =>
                        {
                            GroundGeometry geometry = GeometryOf(maps, geometries, w[1]);
                            return "vertices=" + Lines.N(geometry.positions.Length / 3) + " indices=" + Lines.N(geometry.indices.Length);
                        });
                        break;
                    case "positions":
                    case "normals":
                    case "uvs":
                    case "indices":
                        t.Case(input, () => ArrayText(GeometryOf(maps, geometries, w[1]), w[0], w[2]));
                        break;
                    case "colours":
                        t.Case(input, () => Colours(MapOf(maps, w[1]), MapOf(maps, w[2]), w[3]));
                        break;
                    case "water":
                        t.Case(input, () => Water(MapOf(maps, w[1])));
                        break;
                    case "fog":
                        t.Case(input, () => fog.Run(w));
                        break;
                    default:
                        throw new FormatException("unknown ground case: " + input);
                }
            }
        }

        /// "map <name> width= ..." (Lines.ParseMap) or "map <name> file=<folder>" (the four map files, through MapFiles).
        private static void ReadMap(string root, string line, Dictionary<string, MapRender> maps)
        {
            if (!line.StartsWith("map ", StringComparison.Ordinal)) throw new FormatException("not a map line: " + line);
            string[] words = line.Split(' ');
            if (words.Length == 3 && words[2].StartsWith(FILE_KEY, StringComparison.Ordinal))
            {
                maps[words[1]] = LoadMapFolder(root, words[2].Substring(FILE_KEY.Length));
                return;
            }
            string name;
            MapRender map = Lines.ParseMap(line, out name);
            maps[name] = map;
        }

        /// The map of a folder of the repository, read as MatchBoot reads it: the four files as bytes, then MapFiles.Load.
        private static MapRender LoadMapFolder(string root, string relativeFolder)
        {
            string folder = Path.Combine(root, relativeFolder);
            MapFileBytes bytes = new MapFileBytes
            {
                mapJson = File.ReadAllBytes(Path.Combine(folder, "map.json")),
                heightPng = File.ReadAllBytes(Path.Combine(folder, "height.png")),
                blendPng = File.ReadAllBytes(Path.Combine(folder, "blend.png")),
                entitiesJson = File.ReadAllBytes(Path.Combine(folder, "entities.json")),
            };
            return MapFiles.Load(bytes).render;
        }

        private static MapRender MapOf(Dictionary<string, MapRender> maps, string name)
        {
            MapRender map;
            if (!maps.TryGetValue(name, out map)) throw new FormatException("no map line for " + name);
            return map;
        }

        private static GroundGeometry GeometryOf(Dictionary<string, MapRender> maps, Dictionary<string, GroundGeometry> geometries, string name)
        {
            GroundGeometry geometry;
            if (!geometries.TryGetValue(name, out geometry))
            {
                geometry = GroundGeometryModule.GroundGeometry_(HeightfieldModule.CreateHeightfield(MapOf(maps, name)));
                geometries[name] = geometry;
            }
            return geometry;
        }

        /// "list": the values; "sha256": the SHA-256 of the UTF-8 text of the values.
        private static string ArrayText(GroundGeometry geometry, string array, string form)
        {
            string text;
            switch (array)
            {
                case "positions": text = Lines.RealList(geometry.positions); break;
                case "normals": text = Lines.RealList(geometry.normals); break;
                case "uvs": text = Lines.RealList(geometry.uvs); break;
                case "indices": text = Lines.NumberList(geometry.indices); break;
                default: throw new FormatException("unknown geometry array: " + array);
            }
            if (form == "list") return text;
            if (form == "sha256") return Sha256Hex(Encoding.UTF8.GetBytes(text));
            throw new FormatException("unknown form: " + form);
        }

        /// The colour texture of TerrainData.Build(map, ground of groundMap).
        private static string Colours(MapRender map, MapRender groundMap, string form)
        {
            if (form != "list" && form != "sha256") throw new FormatException("unknown form: " + form);
            TerrainData terrain = TerrainData.Build(map, HeightfieldModule.CreateHeightfield(groundMap));
            string head = "width=" + Lines.N(terrain.colorWidth) + " height=" + Lines.N(terrain.colorHeight) + " aniso=" + Lines.N(terrain.colorAnisoLevel);
            if (form == "list") return head + " pixels=" + Lines.NumberList(terrain.colorPixels);
            byte[] row0 = new byte[terrain.colorWidth * 4];
            Array.Copy(terrain.colorPixels, row0, row0.Length);
            return head + " sha256=" + Sha256Hex(terrain.colorPixels) + " row0=" + Lines.NumberList(row0);
        }

        /// The water quad; the indices back in the TypeScript's winding (2nd and 3rd of each triangle swapped back).
        private static string Water(MapRender map)
        {
            TerrainData terrain = TerrainData.Build(map, HeightfieldModule.CreateHeightfield(map));
            int[] indices = terrain.waterIndices;
            int[] typescript = new int[indices.Length];
            for (int k = 0; k < indices.Length; k += 3)
            {
                typescript[k] = indices[k];
                typescript[k + 1] = indices[k + 2];
                typescript[k + 2] = indices[k + 1];
            }
            return "positions=" + Lines.RealList(terrain.waterPositions) + " normals=" + Lines.RealList(terrain.waterNormals)
                + " indices=" + Lines.NumberList(typescript);
        }

        /// The fog lines of one section: "fog create <width> <height> tiles=<states>" makes a sight and a FogTexture;
        /// "fog step <dtMs> tiles=<states>" writes the states into the sight and calls Update.
        private sealed class FogCases
        {
            private Sight sight;
            private FogTexture fog;

            public string Run(string[] w)
            {
                if (w.Length < 2) throw new FormatException("a fog case needs a kind");
                if (w[1] == "create")
                {
                    if (w.Length != 5) throw new FormatException("fog create <width> <height> tiles=<states>");
                    int width = Lines.Int(w[2]);
                    int height = Lines.Int(w[3]);
                    byte[] tiles = TilesOf(w[4]);
                    fog = null;
                    // The TypeScript reads only sight.tiles: a sight of exactly these tiles stands for it.
                    sight = SightModule.CreateSight(new MapSize { width = tiles.Length, height = 1 }, Rts.Data.MatchDataModule.MATCH_UNIT_TYPES, null);
                    Array.Copy(tiles, sight.tiles, tiles.Length);
                    fog = new FogTexture(sight, width, height);
                    return "mask=" + MaskRuns(fog.pixels);
                }
                if (w[1] == "step")
                {
                    if (w.Length != 4) throw new FormatException("fog step <dtMs> tiles=<states>");
                    if (fog == null) throw new FormatException("a fog step needs a fog create that worked");
                    double dtMs = Lines.Real(w[2]);
                    byte[] tiles = TilesOf(w[3]);
                    if (tiles.Length != sight.tiles.Length) throw new FormatException("a fog step needs " + sight.tiles.Length + " tiles");
                    Array.Copy(tiles, sight.tiles, tiles.Length);
                    return fog.Update(dtMs) ? "uploaded=true mask=" + MaskRuns(fog.pixels) : "uploaded=false";
                }
                throw new FormatException("unknown fog case: " + w[1]);
            }

            private static byte[] TilesOf(string word)
            {
                const string KEY = "tiles=";
                if (!word.StartsWith(KEY, StringComparison.Ordinal)) throw new FormatException("not tiles=: " + word);
                return Lines.Bytes(word.Substring(KEY.Length));
            }
        }

        /// The browser's mask values of the fog pixels: alpha 248 -> 0, 172 -> 128, 0 -> 255, as runs. Any other byte, or a
        /// colour that is not black, throws (the case then gives "throws" and differs from the oracle).
        private static string MaskRuns(byte[] pixels)
        {
            byte[] mask = new byte[pixels.Length / 4];
            for (int tile = 0; tile < mask.Length; tile++)
            {
                int p = tile * 4;
                if (pixels[p] != 0 || pixels[p + 1] != 0 || pixels[p + 2] != 0)
                {
                    throw new InvalidOperationException("fog pixel " + tile + " is not black");
                }
                switch (pixels[p + 3])
                {
                    case FogTexture.ALPHA_UNSEEN: mask[tile] = 0; break;
                    case FogTexture.ALPHA_EXPLORED: mask[tile] = 128; break;
                    case FogTexture.ALPHA_VISIBLE: mask[tile] = 255; break;
                    default: throw new InvalidOperationException("fog pixel " + tile + " has alpha " + pixels[p + 3]);
                }
            }
            return Lines.Runs(mask);
        }

        private static string Sha256Hex(byte[] bytes)
        {
            using (SHA256 sha = SHA256.Create())
            {
                byte[] hash = sha.ComputeHash(bytes);
                StringBuilder hex = new StringBuilder();
                foreach (byte value in hash) hex.Append(value.ToString("x2", CultureInfo.InvariantCulture));
                return hex.ToString();
            }
        }

        // ---------------------------------------------------------------- hand checks

        private const string HAND = "ground hand: ";

        private static void HandChecks(string root, Report report)
        {
            // small: 2 x 2 tiles, heights 10, 20, 30, 40, water level 25 (water height (25 - 0.5) * 0.1 = 2.45).
            MapRender small = PlainMap(2, 2, new byte[] { 10, 20, 30, 40 }, 25);
            // rough: the heights of test/play-ground-geometry.test.ts on 6 x 6 tiles, water level 60.
            byte[] roughHeights = new byte[36];
            for (int i = 0; i < roughHeights.Length; i++) roughHeights[i] = (byte)((i * 97 + ((i * i) % 13) * 31) % 251);
            MapRender rough = PlainMap(6, 6, roughHeights, 60);

            Guard(report, "small counts", () =>
            {
                TerrainData terrain = TerrainData.Build(small, HeightfieldModule.CreateHeightfield(small));
                // 3 x 3 corners + 2 x 2 centres = 13 vertices; 4 tiles x 12 indices = 48.
                report.Check(terrain.vertexCount == 13 && terrain.positions.Length == 39 && terrain.normals.Length == 39
                             && terrain.uvs.Length == 26 && terrain.indices.Length == 48,
                             HAND + "small counts", "vertexCount " + terrain.vertexCount + ", positions " + terrain.positions.Length
                             + ", normals " + terrain.normals.Length + ", uvs " + terrain.uvs.Length + ", indices " + terrain.indices.Length);
            });

            Guard(report, "small water", () =>
            {
                TerrainData terrain = TerrainData.Build(small, HeightfieldModule.CreateHeightfield(small));
                float h = 2.45f;
                float[] positions = { 0, h, 0, 2, h, 0, 2, h, 2, 0, h, 2 };
                report.Check(SameFloats(terrain.waterPositions, positions), HAND + "small water positions", FloatText(terrain.waterPositions));
                report.Check(SameFloats(terrain.waterNormals, new float[] { 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0 }), HAND + "water normals", FloatText(terrain.waterNormals));
                report.Check(SameFloats(terrain.waterUvs, new float[] { 0, 0, 1, 0, 1, 1, 0, 1 }), HAND + "water uvs", FloatText(terrain.waterUvs));
                report.Check(SameInts(terrain.waterIndices, new int[] { 0, 2, 1, 0, 3, 2 }), HAND + "water indices", IntText(terrain.waterIndices));
                report.Check(CountNotClockwise(terrain.waterPositions, terrain.waterIndices) == 0, HAND + "water triangles clockwise from above",
                             CountNotClockwise(terrain.waterPositions, terrain.waterIndices) + " of 2 are not");
            });

            Guard(report, "small fog lift", () =>
            {
                TerrainData terrain = TerrainData.Build(small, HeightfieldModule.CreateHeightfield(small));
                // Worked out by hand from the rule (x, max(y, waterHeight) + 0.1, z), with the lift 0.1 of the design.
                // Vertex 0, corner (0, 0): height 10 * 0.1 = 1, below the water at 2.45, so 2.45 + 0.1 = 2.55.
                // Vertex 8, corner (2, 2): height 40 * 0.1 = 4, above the water, so 4 + 0.1 = 4.1.
                float overWater = terrain.fogPositions[0 * 3 + 1];
                float overGround = terrain.fogPositions[8 * 3 + 1];
                report.Check(overWater == (float)2.55 && overGround == (float)4.1, HAND + "small fog lift: 2.55 over the water, 4.1 over the ground",
                             Lines.R(overWater) + ", " + Lines.R(overGround));
            });

            Guard(report, "rough colours", () =>
            {
                TerrainData terrain = TerrainData.Build(rough, HeightfieldModule.CreateHeightfield(rough));
                bool opaque = true;
                for (int p = 3; p < terrain.colorPixels.Length; p += 4) opaque &= terrain.colorPixels[p] == 255;
                // 6 tiles x 4 texels = 24; 24 x 24 texels x 4 bytes = 2304.
                report.Check(terrain.colorWidth == 24 && terrain.colorHeight == 24 && terrain.colorPixels.Length == 2304 && opaque
                             && terrain.colorAnisoLevel == 8,
                             HAND + "rough colour texture", terrain.colorWidth + " x " + terrain.colorHeight + ", " + terrain.colorPixels.Length
                             + " bytes, opaque " + opaque + ", aniso " + terrain.colorAnisoLevel);
            });

            Guard(report, "rough mesh", () => MeshChecks(report, "rough", rough));
            Guard(report, "spike-crossing mesh", () => MeshChecks(report, "spike-crossing", LoadMapFolder(root, "maps/spike-crossing")));
            Guard(report, "fog", () => FogChecks(report));
            Guard(report, "fog size product", () =>
            {
                // 65536 x 65536 tiles = 2^32, which does not fit in an int. The sight has 6 tiles, so the sizes differ and
                // the constructor must throw its own error, as fog-texture.ts does. An int product would throw an
                // OverflowException instead (overflow checks are on).
                Sight sight = SightModule.CreateSight(new MapSize { width = 6, height = 1 }, Rts.Data.MatchDataModule.MATCH_UNIT_TYPES, null);
                string outcome = "no error";
                try
                {
                    new FogTexture(sight, 65536, 65536);
                }
                catch (SimException)
                {
                    outcome = "SimException";
                }
                report.Check(outcome == "SimException", HAND + "fog texture of 65536 x 65536 tiles throws SimException", outcome);
            });
            Guard(report, "texel noise", () =>
            {
                // texelNoise of map-terrain.ts worked out by hand: (h >>> 0) / 2^32 with h = 1899517741, 563391217, 4044669949.
                report.Check(MapTerrainModule.TexelNoise(0, 0) == 1899517741 / 4294967296.0, HAND + "texelNoise(0, 0)", Lines.R(MapTerrainModule.TexelNoise(0, 0)));
                report.Check(MapTerrainModule.TexelNoise(1, 0) == 563391217 / 4294967296.0, HAND + "texelNoise(1, 0)", Lines.R(MapTerrainModule.TexelNoise(1, 0)));
                report.Check(MapTerrainModule.TexelNoise(127, 511) == 4044669949 / 4294967296.0, HAND + "texelNoise(127, 511)", Lines.R(MapTerrainModule.TexelNoise(127, 511)));
            });
        }

        /// A hand check that throws is one failed check; the next one still runs.
        private static void Guard(Report report, string name, Action check)
        {
            try
            {
                check();
            }
            catch (Exception error)
            {
                report.Fail(HAND + name, "threw: " + error);
            }
        }

        private static MapRender PlainMap(int width, int height, byte[] heights, double waterLevel)
        {
            byte[] blend = new byte[width * height * 4];
            byte[] passable = new byte[width * height];
            for (int tile = 0; tile < width * height; tile++)
            {
                blend[tile * 4] = 255;
                blend[tile * 4 + 3] = 255;
                passable[tile] = 1;
            }
            return new MapRender { width = width, height = height, heights = heights, blend = blend, passable = passable, waterLevel = waterLevel };
        }

        /// The winding, the arrays shared with GroundGeometry_, the fog mesh and the finite values of one map.
        private static void MeshChecks(Report report, string name, MapRender map)
        {
            Heightfield ground = HeightfieldModule.CreateHeightfield(map);
            TerrainData terrain = TerrainData.Build(map, ground);
            GroundGeometry geometry = GroundGeometryModule.GroundGeometry_(ground);

            int notClockwise = CountNotClockwise(terrain.positions, terrain.indices);
            report.Check(notClockwise == 0, HAND + name + " ground triangles clockwise from above", notClockwise + " of " + terrain.indices.Length / 3 + " are not");

            bool swapped = terrain.indices.Length == geometry.indices.Length;
            for (int k = 0; swapped && k < terrain.indices.Length; k += 3)
            {
                swapped = terrain.indices[k] == geometry.indices[k] && terrain.indices[k + 1] == geometry.indices[k + 2]
                          && terrain.indices[k + 2] == geometry.indices[k + 1];
            }
            report.Check(swapped, HAND + name + " indices are the TypeScript's with the 2nd and 3rd swapped", "a triangle differs");

            report.Check(SameFloats(terrain.positions, geometry.positions) && SameFloats(terrain.normals, geometry.normals) && SameFloats(terrain.uvs, geometry.uvs),
                         HAND + name + " positions, normals and uvs of groundGeometry", "a value differs");

            bool fogPlaced = terrain.fogPositions.Length == terrain.positions.Length;
            for (int v = 0; fogPlaced && v < terrain.vertexCount; v++)
            {
                double y = terrain.positions[v * 3 + 1];
                fogPlaced = terrain.fogPositions[v * 3] == terrain.positions[v * 3]
                            && terrain.fogPositions[v * 3 + 2] == terrain.positions[v * 3 + 2]
                            && terrain.fogPositions[v * 3 + 1] == (float)Math.Max(y + TerrainData.FOG_LIFT, ground.waterHeight + TerrainData.FOG_LIFT);
            }
            report.Check(fogPlaced, HAND + name + " fog positions: ground raised by 0.1, never below the water plus 0.1", "a vertex differs");

            bool white = terrain.fogColors.Length == terrain.vertexCount * 4;
            foreach (byte value in terrain.fogColors) white &= value == 255;
            report.Check(white, HAND + name + " fog colours", terrain.fogColors.Length + " bytes for " + terrain.vertexCount + " vertices");

            bool finite = Finite(terrain.positions) && Finite(terrain.normals) && Finite(terrain.uvs) && Finite(terrain.waterPositions)
                          && Finite(terrain.waterNormals) && Finite(terrain.waterUvs) && Finite(terrain.fogPositions);
            report.Check(finite, HAND + name + " every float is finite", "a NaN or an infinity");
        }

        private static void FogChecks(Report report)
        {
            // The alphas: round(255 * (1 - factor^2.2)) with factor = mix(0.2, 1, mask / 255) for the mask 0, 128, 255.
            // Worked out by hand: 0.2^2.2 = 0.0290 -> 247.6; 0.6016^2.2 = 0.3269 -> 171.6; 1 -> 0.
            int[] masks = { 0, 128, 255 };
            byte[] constants = { FogTexture.ALPHA_UNSEEN, FogTexture.ALPHA_EXPLORED, FogTexture.ALPHA_VISIBLE };
            byte[] expected = { 248, 172, 0 };
            for (int i = 0; i < masks.Length; i++)
            {
                double alpha = Math.Floor(255 * (1 - Math.Pow(0.2 + 0.8 * masks[i] / 255.0, 2.2)) + 0.5);
                report.Check(alpha == expected[i] && constants[i] == expected[i], HAND + "fog alpha for mask " + masks[i],
                             "formula " + alpha + ", constant " + constants[i] + ", expected " + expected[i]);
            }

            // 3 x 2 tiles, all unseen but tile (x 1, y 1) = tile 4, which is in view.
            Sight sight = SightModule.CreateSight(new MapSize { width = 3, height = 2 }, Rts.Data.MatchDataModule.MATCH_UNIT_TYPES, 0);
            for (int tile = 0; tile < sight.tiles.Length; tile++) sight.tiles[tile] = (byte)TypesModule.VISION_UNSEEN;
            sight.tiles[1 * 3 + 1] = (byte)TypesModule.VISION_VISIBLE;
            FogTexture fog = new FogTexture(sight, 3, 2);
            bool pixelsRight = fog.width == 3 && fog.height == 2 && fog.pixels.Length == 24;
            for (int tile = 0; pixelsRight && tile < 6; tile++)
            {
                byte alpha = tile == 4 ? (byte)0 : (byte)248;
                pixelsRight = fog.pixels[tile * 4] == 0 && fog.pixels[tile * 4 + 1] == 0 && fog.pixels[tile * 4 + 2] == 0 && fog.pixels[tile * 4 + 3] == alpha;
            }
            report.Check(pixelsRight, HAND + "fog pixels of a 3 x 2 map with tile (1, 1) in view", Lines.NumberList(fog.pixels));

            int afterCreate = fog.revision;
            bool shortStep = fog.Update(50);
            int afterShortStep = fog.revision;
            sight.tiles[0] = (byte)TypesModule.VISION_EXPLORED;
            bool changingStep = fog.Update(50);
            int afterChange = fog.revision;
            bool sameStep = fog.Update(100);
            int afterSame = fog.revision;
            report.Check(afterCreate == 1 && !shortStep && afterShortStep == 1 && changingStep && afterChange == 2 && !sameStep && afterSame == 2
                         && fog.pixels[3] == 172,
                         HAND + "fog revision 1, 1, 2, 2",
                         afterCreate + ", " + afterShortStep + " (" + shortStep + "), " + afterChange + " (" + changingStep + "), " + afterSame + " (" + sameStep + ")");

            sight.tiles[0] = 3;
            bool threw = false;
            try
            {
                fog.Update(100);
            }
            catch (SimException)
            {
                threw = true;
            }
            report.Check(threw && fog.revision == 2, HAND + "fog Update throws on vision state 3 and keeps the revision", "threw " + threw + ", revision " + fog.revision);
        }

        /// Triangles that are not clockwise seen from above (x to the right, z up): cross product along y not below 0.
        private static int CountNotClockwise(float[] positions, int[] indices)
        {
            int count = 0;
            for (int k = 0; k < indices.Length; k += 3)
            {
                double ax = positions[indices[k] * 3];
                double az = positions[indices[k] * 3 + 2];
                double bx = positions[indices[k + 1] * 3];
                double bz = positions[indices[k + 1] * 3 + 2];
                double cx = positions[indices[k + 2] * 3];
                double cz = positions[indices[k + 2] * 3 + 2];
                double cross = (bx - ax) * (cz - az) - (cx - ax) * (bz - az);
                if (!(cross < 0)) count++;
            }
            return count;
        }

        private static bool SameFloats(float[] a, float[] b)
        {
            if (a.Length != b.Length) return false;
            for (int i = 0; i < a.Length; i++)
            {
                if (a[i] != b[i]) return false;
            }
            return true;
        }

        private static bool SameInts(int[] a, int[] b)
        {
            if (a.Length != b.Length) return false;
            for (int i = 0; i < a.Length; i++)
            {
                if (a[i] != b[i]) return false;
            }
            return true;
        }

        private static bool Finite(float[] values)
        {
            foreach (float value in values)
            {
                if (float.IsNaN(value) || float.IsInfinity(value)) return false;
            }
            return true;
        }

        private static string FloatText(float[] values)
        {
            return Lines.RealList(values);
        }

        private static string IntText(int[] values)
        {
            return Lines.NumberList(values);
        }
    }
}
