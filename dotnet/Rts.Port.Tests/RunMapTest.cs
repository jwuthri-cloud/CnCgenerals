// The test of the part "map" (docs/unity/unity-layer.md, section 7.7): MapFiles and MapLoaderModule of Rts.Run.
// 1. The sections of dotnet/oracle/run/map.txt, written by tools/port/run-oracles/map.mjs. That file describes every
//    line format and every edit; this file writes the same lines from the C# code. Keep the two files in step.
// 2. Checks of the hand-written code with expected values worked out by hand (the CRC-32 and Adler-32 check values of
//    their standards, the SHA-256 of no bytes, a picture of one pixel built here byte by byte, the UTF-8 rule of
//    TextDecoder).
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using Rts.Matches;
using Rts.Play;
using Rts.Run;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class RunMapTest
    {
        private const string KEY = "map";
        private const string MAP_FOLDER = "maps/spike-crossing";
        private const string BASE_MAP = "spike-crossing";
        private const int MAX_LISTED_BYTES = 64;
        private static readonly string[] FILES = { "map.json", "height.png", "blend.png", "entities.json" };

        public static void Run(string root, Report report)
        {
            RunTestTools.CheckSections(root, KEY, report, (section, output) => Produce(root, section, output));
            HandChecks(root, report);
        }

        private static void Produce(string root, OracleSection section, SectionOut t)
        {
            switch (section.header)
            {
                case "crc32":
                case "adler32":
                case "sha256":
                case "png":
                    ByteCases(root, section, t);
                    break;
                case "render":
                    RenderCases(root, section, t);
                    break;
                case "load":
                    LoadCases(root, section, t);
                    break;
                default:
                    throw new FormatException("unknown map section: " + section.header);
            }
        }

        // ---------------------------------------------------------------- crc32, adler32, sha256, png

        private static void ByteCases(string root, OracleSection section, SectionOut t)
        {
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line)) throw new FormatException("a line of section " + section.header + " without a case: " + line);
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                if (w[0] != section.header) throw new FormatException("a case of another section: " + input);
                if (w[0] == "png")
                {
                    if (w.Length != 3) throw new FormatException("png <label> <bytes>: " + input);
                    string label = w[1];
                    byte[] file = BytesOf(root, w[2]);
                    t.Case(input, () =>
                    {
                        DecodedImage image = MapFiles.DecodePng(file, label);
                        return "width=" + Lines.N(image.width) + " height=" + Lines.N(image.height) + " rgba=" + BytesText(image.data);
                    });
                    continue;
                }
                if (w.Length != 2) throw new FormatException("<operation> <bytes>: " + input);
                byte[] bytes = BytesOf(root, w[1]);
                switch (w[0])
                {
                    case "crc32": t.Case(input, () => Lines.N(MapFiles.Crc32(bytes, 0, bytes.Length))); break;
                    case "adler32": t.Case(input, () => Lines.N(MapFiles.Adler32(bytes, 0, bytes.Length))); break;
                    case "sha256": t.Case(input, () => MapFiles.Sha256Hex(bytes)); break;
                    default: throw new FormatException("unknown case: " + input);
                }
            }
        }

        // ---------------------------------------------------------------- render

        /// The definitions of a small map in the render section, as text.
        private sealed class SmallMap
        {
            public string mapJson;
            public string entitiesJson;
            public string hashes;
            public DecodedImage heightImage;
            public DecodedImage blendImage;
        }

        private static void RenderCases(string root, OracleSection section, SectionOut t)
        {
            Dictionary<string, byte[]> files = RealFiles(root);
            Dictionary<string, SmallMap> smallMaps = new Dictionary<string, SmallMap>();
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line))
                {
                    Define(smallMaps, line);
                    t.Line(line);
                    continue;
                }
                string input = Lines.InputOf(line);
                const string prefix = "render ";
                int at = input.IndexOf(" edit=", StringComparison.Ordinal);
                if (!input.StartsWith(prefix, StringComparison.Ordinal) || at < prefix.Length) throw new FormatException("render <map> edit=<edit>: " + input);
                string mapName = input.Substring(prefix.Length, at - prefix.Length);
                string edit = input.Substring(at + " edit=".Length);
                MapFiles_ set;
                if (mapName == BASE_MAP)
                {
                    set = SetFromFiles(files);
                }
                else
                {
                    SmallMap small;
                    if (!smallMaps.TryGetValue(mapName, out small)) throw new FormatException("no map named " + mapName + ": " + input);
                    set = SetFromSmallMap(small);
                }
                // The edit runs outside the case, as in map.mjs: a fault of an edit stops the section instead of passing for "throws".
                ApplyRenderEdit(set, edit);
                t.Case(input, () => RenderText(MapLoaderModule.BuildMapRender(set)));
            }
        }

        /// "mapjson <name> <JSON>", "entities <name> <JSON>", "hashes <name> <file>=<hex>,...",
        /// "image <name> height|blend <width> <height> <RGBA bytes>".
        private static void Define(Dictionary<string, SmallMap> smallMaps, string line)
        {
            string[] w = line.Split(' ');
            if (w.Length < 3) throw new FormatException("a definition needs a kind, a name and a value: " + line);
            SmallMap small;
            if (!smallMaps.TryGetValue(w[1], out small))
            {
                small = new SmallMap();
                smallMaps[w[1]] = small;
            }
            string rest = line.Substring(w[0].Length + 1 + w[1].Length + 1);
            switch (w[0])
            {
                case "mapjson": small.mapJson = rest; break;
                case "entities": small.entitiesJson = rest; break;
                case "hashes": small.hashes = rest; break;
                case "image":
                    if (w.Length != 6) throw new FormatException("image <name> height|blend <width> <height> <bytes>: " + line);
                    DecodedImage image = new DecodedImage { width = Lines.Int(w[3]), height = Lines.Int(w[4]), data = Lines.Bytes(w[5]) };
                    if (w[2] == "height") small.heightImage = image;
                    else if (w[2] == "blend") small.blendImage = image;
                    else throw new FormatException("an image is height or blend: " + line);
                    break;
                default:
                    throw new FormatException("unknown definition: " + line);
            }
        }

        /// The inputs of BuildMapRender from the four files, in the order of loadMap (map-loader.ts:158-168).
        private static MapFiles_ SetFromFiles(Dictionary<string, byte[]> files)
        {
            Dictionary<string, string> sourceHashes = new Dictionary<string, string>();
            foreach (string file in MapFileModule.MAP_SOURCE_FILES) sourceHashes[file] = Sha256(files[file]);
            JsonValue mapJson = MapFiles.ParseJson(files["map.json"], "map.json");
            JsonValue entitiesJson = MapFiles.ParseJson(files["entities.json"], "entities.json");
            DecodedImage heightImage = MapFiles.DecodePng(files["height.png"], "height.png");
            DecodedImage blendImage = MapFiles.DecodePng(files["blend.png"], "blend.png");
            return new MapFiles_ { mapJson = mapJson, entitiesJson = entitiesJson, sourceHashes = sourceHashes, heightImage = heightImage, blendImage = blendImage };
        }

        /// Fresh inputs from the definitions of a small map: no case sees the edits of another.
        private static MapFiles_ SetFromSmallMap(SmallMap small)
        {
            if (small.mapJson == null || small.entitiesJson == null || small.hashes == null || small.heightImage == null || small.blendImage == null)
            {
                throw new FormatException("a small map needs mapjson, entities, hashes and two images");
            }
            Dictionary<string, string> sourceHashes = new Dictionary<string, string>();
            foreach (string pair in small.hashes.Split(','))
            {
                string[] parts = Pair(pair);
                sourceHashes[parts[0]] = parts[1];
            }
            return new MapFiles_
            {
                mapJson = EditJson(small.mapJson),
                entitiesJson = EditJson(small.entitiesJson),
                sourceHashes = sourceHashes,
                heightImage = CopyImage(small.heightImage),
                blendImage = CopyImage(small.blendImage),
            };
        }

        private static DecodedImage CopyImage(DecodedImage image)
        {
            byte[] data = new byte[image.data.Length];
            Array.Copy(image.data, data, data.Length);
            return new DecodedImage { width = image.width, height = image.height, data = data };
        }

        /// The edits of the render section (map.mjs, applyRenderEdit).
        private static void ApplyRenderEdit(MapFiles_ set, string edit)
        {
            if (edit == "none") return;
            if (edit == "blend-data-short")
            {
                byte[] shorter = new byte[set.blendImage.data.Length - 4];
                Array.Copy(set.blendImage.data, shorter, shorter.Length);
                set.blendImage.data = shorter;
                return;
            }
            int colon = edit.IndexOf(':');
            if (colon < 0) throw new FormatException("unknown render edit: " + edit);
            string op = edit.Substring(0, colon);
            string arg = edit.Substring(colon + 1);
            switch (op)
            {
                case "hash":
                {
                    string[] pair = Pair(arg);
                    set.sourceHashes[pair[0]] = pair[1];
                    return;
                }
                case "hash-missing":
                    set.sourceHashes.Remove(arg);
                    return;
                case "entities":
                    set.entitiesJson = EditJson(arg);
                    return;
                case "map.json":
                    set.mapJson = EditJson(arg);
                    return;
                case "height-size":
                    SetSize(set.heightImage, arg);
                    return;
                case "blend-size":
                    SetSize(set.blendImage, arg);
                    return;
                case "blend-alpha":
                {
                    string[] pair = Pair(arg);
                    set.blendImage.data[Lines.Int(pair[0]) * 4 + 3] = ByteOf(pair[1]);
                    return;
                }
                case "blend-rgb-zero":
                {
                    int tile = Lines.Int(arg);
                    set.blendImage.data[tile * 4] = 0;
                    set.blendImage.data[tile * 4 + 1] = 0;
                    set.blendImage.data[tile * 4 + 2] = 0;
                    return;
                }
                case "height":
                {
                    string[] pair = Pair(arg);
                    set.heightImage.data[Lines.Int(pair[0]) * 4] = ByteOf(pair[1]);
                    return;
                }
                default:
                    throw new FormatException("unknown render edit: " + edit);
            }
        }

        /// A JSON text of an edit or a definition. A text that does not parse is a fault of the test, not a "throws".
        private static JsonValue EditJson(string text)
        {
            try
            {
                return JsonValue.Parse(text);
            }
            catch (SimException error)
            {
                throw new FormatException("not JSON: " + text + " (" + error.Message + ")");
            }
        }

        /// "<w>x<h>".
        private static void SetSize(DecodedImage image, string text)
        {
            string[] parts = text.Split('x');
            if (parts.Length != 2) throw new FormatException("<width>x<height>: " + text);
            image.width = Lines.Int(parts[0]);
            image.height = Lines.Int(parts[1]);
        }

        /// "<key>=<value>", split at the first "=".
        private static string[] Pair(string text)
        {
            int equals = text.IndexOf('=');
            if (equals < 0) throw new FormatException("<key>=<value>: " + text);
            return new[] { text.Substring(0, equals), text.Substring(equals + 1) };
        }

        private static byte ByteOf(string text)
        {
            int value = Lines.Int(text);
            if (value < 0 || value > 255) throw new FormatException("not a byte: " + text);
            return (byte)value;
        }

        private static string RenderText(MapRender render)
        {
            return "width=" + Lines.N(render.width) + " height=" + Lines.N(render.height) + " " + RenderFields(render);
        }

        /// The fields of a MapRender after its size.
        private static string RenderFields(MapRender render)
        {
            return "water=" + Lines.R(render.waterLevel) + " heights=" + BytesText(render.heights) + " blend=" + BytesText(render.blend)
                + " passable=" + BytesText(render.passable);
        }

        // ---------------------------------------------------------------- load

        private static void LoadCases(string root, OracleSection section, SectionOut t)
        {
            Dictionary<string, byte[]> real = RealFiles(root);
            foreach (string line in section.lines)
            {
                if (!Lines.IsCase(line)) throw new FormatException("a line of section load without a case: " + line);
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                if (w.Length != 3 || w[0] != "load" || w[1] != BASE_MAP || !w[2].StartsWith("edit=", StringComparison.Ordinal))
                {
                    throw new FormatException("load spike-crossing edit=<edit>: " + input);
                }
                Dictionary<string, byte[]> files = new Dictionary<string, byte[]>(real);
                ApplyLoadEdit(files, w[2].Substring("edit=".Length));
                MapFileBytes bytes = new MapFileBytes
                {
                    mapJson = files["map.json"],
                    heightPng = files["height.png"],
                    blendPng = files["blend.png"],
                    entitiesJson = files["entities.json"],
                };
                t.Case(input, () => LoadText(MapFiles.Load(bytes)));
            }
        }

        private static string LoadText(LoadedMap loaded)
        {
            MatchMap matchMap = loaded.matchMap;
            Dictionary<string, string> sources = MapFileModule.ReadMapSources(loaded.mapJson);
            List<string> players = new List<string>();
            foreach (MatchMapPlayer player in matchMap.players) players.Add(Lines.N(player.tileX) + ":" + Lines.N(player.tileY));
            List<string> resources = new List<string>();
            foreach (ResourceNode node in matchMap.resources) resources.Add(Lines.N(node.tileX) + ":" + Lines.N(node.tileY) + ":" + Lines.N(node.amount));
            List<string> sourceItems = new List<string>();
            foreach (string file in MapFileModule.MAP_SOURCE_FILES) sourceItems.Add(file + ":" + sources[file]);
            return "name=" + matchMap.name + " width=" + Lines.N(matchMap.map.width) + " height=" + Lines.N(matchMap.map.height)
                + " players=" + Lines.Join(players) + " resources=" + Lines.Join(resources) + " sources=" + Lines.Join(sourceItems)
                + " " + RenderFields(loaded.render);
        }

        /// The edits of the load section (map.mjs, applyLoadEdit). Each edit makes new arrays; the shared bytes stay.
        private static void ApplyLoadEdit(Dictionary<string, byte[]> files, string edit)
        {
            if (edit == "none") return;
            string file = null;
            foreach (string name in FILES)
            {
                if (edit.StartsWith(name + "-", StringComparison.Ordinal))
                {
                    file = name;
                    break;
                }
            }
            if (file == null) throw new FormatException("unknown load edit: " + edit);
            string rest = edit.Substring(file.Length + 1);
            byte[] bytes = files[file];
            if (rest == "bom")
            {
                files[file] = Concat(new byte[] { 0xef, 0xbb, 0xbf }, bytes);
            }
            else if (rest == "append-space")
            {
                files[file] = Concat(bytes, new byte[] { 0x20 });
            }
            else if (rest == "last-byte-xor-1")
            {
                byte[] copy = Concat(bytes, new byte[0]);
                copy[copy.Length - 1] ^= 1;
                files[file] = copy;
            }
            else if (rest.StartsWith("cut:", StringComparison.Ordinal))
            {
                int cut = Lines.Int(rest.Substring("cut:".Length));
                if (cut < 0 || cut > bytes.Length) throw new FormatException("a cut outside the file: " + edit);
                byte[] shorter = new byte[bytes.Length - cut];
                Array.Copy(bytes, shorter, shorter.Length);
                files[file] = shorter;
            }
            else if (rest.StartsWith("is-", StringComparison.Ordinal) && Array.IndexOf(FILES, rest.Substring("is-".Length)) >= 0)
            {
                files[file] = files[rest.Substring("is-".Length)];
            }
            else
            {
                throw new FormatException("unknown load edit: " + edit);
            }
        }

        // ---------------------------------------------------------------- bytes

        private static Dictionary<string, byte[]> RealFiles(string root)
        {
            Dictionary<string, byte[]> files = new Dictionary<string, byte[]>();
            foreach (string file in FILES) files[file] = ReadFile(root, MAP_FOLDER + "/" + file);
            return files;
        }

        private static byte[] ReadFile(string root, string relative)
        {
            return System.IO.File.ReadAllBytes(System.IO.Path.Combine(root, relative.Replace('/', System.IO.Path.DirectorySeparatorChar)));
        }

        /// hex:<hex> | b64:<base64> | fill:<byte>x<count> | file:<path from the repository root>.
        private static byte[] BytesOf(string root, string text)
        {
            if (text.StartsWith("hex:", StringComparison.Ordinal)) return Hex(text.Substring("hex:".Length));
            if (text.StartsWith("b64:", StringComparison.Ordinal)) return Convert.FromBase64String(text.Substring("b64:".Length));
            if (text.StartsWith("file:", StringComparison.Ordinal)) return ReadFile(root, text.Substring("file:".Length));
            if (text.StartsWith("fill:", StringComparison.Ordinal))
            {
                string[] parts = text.Substring("fill:".Length).Split('x');
                if (parts.Length != 2) throw new FormatException("fill:<byte>x<count>: " + text);
                byte value = ByteOf(parts[0]);
                byte[] bytes = new byte[Lines.Int(parts[1])];
                for (int i = 0; i < bytes.Length; i++) bytes[i] = value;
                return bytes;
            }
            throw new FormatException("unknown bytes: " + text);
        }

        private static byte[] Hex(string text)
        {
            if (text.Length % 2 != 0) throw new FormatException("hex text of odd length: " + text);
            byte[] bytes = new byte[text.Length / 2];
            for (int i = 0; i < bytes.Length; i++) bytes[i] = (byte)(HexDigit(text[2 * i]) * 16 + HexDigit(text[2 * i + 1]));
            return bytes;
        }

        private static int HexDigit(char c)
        {
            if (c >= '0' && c <= '9') return c - '0';
            if (c >= 'a' && c <= 'f') return c - 'a' + 10;
            throw new FormatException("not a lower-case hex digit: " + c);
        }

        /// The list of the values when there are at most 64, else "sha256:<hex>" (map.mjs, bytesText).
        private static string BytesText(byte[] bytes)
        {
            return bytes.Length <= MAX_LISTED_BYTES ? Lines.NumberList(bytes) : "sha256:" + Sha256(bytes);
        }

        /// The SHA-256 of the test itself, apart from MapFiles.Sha256Hex.
        private static string Sha256(byte[] bytes)
        {
            byte[] digest;
            using (System.Security.Cryptography.SHA256 sha = System.Security.Cryptography.SHA256.Create())
            {
                digest = sha.ComputeHash(bytes);
            }
            StringBuilder text = new StringBuilder();
            foreach (byte value in digest) text.Append(value.ToString("x2", CultureInfo.InvariantCulture));
            return text.ToString();
        }

        private static byte[] Concat(byte[] a, byte[] b)
        {
            byte[] result = new byte[a.Length + b.Length];
            Array.Copy(a, result, a.Length);
            Array.Copy(b, 0, result, a.Length, b.Length);
            return result;
        }

        private static byte[] Ascii(string text)
        {
            return Encoding.ASCII.GetBytes(text);
        }

        // ---------------------------------------------------------------- checks by hand

        private const string EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";
        private const string BLEND_SHA256 = "fd6ffba11e091f1bf7d7c0a61517efd157b43b933114ceb88e8ca1b85cbfb262";

        private static void HandChecks(string root, Report report)
        {
            const string name = "map hand";
            report.Check(string.Join(",", MapFiles.FILE_NAMES) == "map.json,height.png,blend.png,entities.json", name + ": FILE_NAMES", string.Join(",", MapFiles.FILE_NAMES));
            report.Check(MapFiles.FOLDER == "Maps", name + ": FOLDER", MapFiles.FOLDER);

            // The check values of the standards: CRC-32 of "123456789" and Adler-32 of "Wikipedia".
            report.Check(MapFiles.Crc32(Ascii("123456789"), 0, 9) == 0xcbf43926u, name + ": crc32 of 123456789", Lines.N(MapFiles.Crc32(Ascii("123456789"), 0, 9)));
            report.Check(MapFiles.Adler32(Ascii("Wikipedia"), 0, 9) == 0x11e60398u, name + ": adler32 of Wikipedia", Lines.N(MapFiles.Adler32(Ascii("Wikipedia"), 0, 9)));
            report.Check(MapFiles.Adler32(Ascii("xWikipediay"), 1, 9) == 0x11e60398u, name + ": adler32 of a range", Lines.N(MapFiles.Adler32(Ascii("xWikipediay"), 1, 9)));
            report.Check(MapFiles.Adler32(new byte[3], 3, 0) == 1u, name + ": adler32 of an empty range", Lines.N(MapFiles.Adler32(new byte[3], 3, 0)));
            ExpectFault(report, name + ": crc32 of a range outside the bytes", () => MapFiles.Crc32(new byte[3], 2, 2), null, null);

            string empty = MapFiles.Sha256Hex(new byte[0]);
            report.Check(empty == EMPTY_SHA256, name + ": sha256 of no bytes", empty);
            string blend = MapFiles.Sha256Hex(ReadFile(root, MAP_FOLDER + "/blend.png"));
            report.Check(blend == BLEND_SHA256 && IsLowerHex(blend), name + ": sha256 of blend.png", blend);

            // A grey picture of one pixel with the value 7, built here: the zlib stream is the header 78 01, one stored
            // deflate block (final, 2 bytes: the filter byte 0 and the pixel 7) and the Adler-32 of 00 07: a = 1 + 0 + 7 = 8,
            // b = 1 + 8 = 9, so 0x00090008.
            byte[] zlib = { 0x78, 0x01, 0x01, 0x02, 0x00, 0xfd, 0xff, 0x00, 0x07, 0x00, 0x09, 0x00, 0x08 };
            byte[] plain = Png(new byte[0][], new string[0], zlib);
            DecodedImage pixel = MapFiles.DecodePng(plain, "test.png");
            bool pixelOk = pixel.width == 1 && pixel.height == 1 && pixel.data.Length == 4
                && pixel.data[0] == 7 && pixel.data[1] == 7 && pixel.data[2] == 7 && pixel.data[3] == 255;
            report.Check(pixelOk, name + ": a picture of one grey pixel 7 gives 7,7,7,255", Lines.NumberList(pixel.data));

            byte[] transparent = Png(new[] { new byte[] { 0x00, 0x07 } }, new[] { "tRNS" }, zlib);
            ExpectFault(report, name + ": a tRNS chunk is refused", () => MapFiles.DecodePng(transparent, "test.png"), "png: test.png: ", "tRNS");
            byte[] trailing = Concat(zlib, new byte[] { 0, 0, 0 });
            byte[] afterTrailer = Png(new byte[0][], new string[0], trailing);
            ExpectFault(report, name + ": bytes after the Adler-32 are refused", () => MapFiles.DecodePng(afterTrailer, "test.png"), "png: test.png: ", null);
            ExpectFault(report, name + ": no bytes", () => MapFiles.DecodePng(null, "test.png"), "png: test.png: ", null);
            ExpectFault(report, name + ": a bad signature", () => MapFiles.DecodePng(new byte[] { 137, 80, 78 }, "test.png"), "png: test.png: ", null);

            DecodedImage height = MapFiles.DecodePng(ReadFile(root, MAP_FOLDER + "/height.png"), "height.png");
            bool heightOk = height.width == 128 && height.height == 128 && height.data.Length == 65536 && height.data[3] == 255
                && height.data[0] == height.data[1] && height.data[1] == height.data[2];
            report.Check(heightOk, name + ": height.png is 128 x 128 grey RGBA", "width " + height.width + ", height " + height.height + ", " + height.data.Length + " bytes");

            JsonValue marked = MapFiles.ParseJson(new byte[] { 0xef, 0xbb, 0xbf, 0x7b, 0x7d }, "test.json");
            report.Check(marked.kind == JsonKind.Object && marked.keys.Count == 0, name + ": one byte order mark is dropped", marked.kind.ToString());
            ExpectFault(report, name + ": a second byte order mark is not dropped",
                () => MapFiles.ParseJson(new byte[] { 0xef, 0xbb, 0xbf, 0xef, 0xbb, 0xbf, 0x7b, 0x7d }, "test.json"), "loadMap: test.json is not valid JSON (", null);
            ExpectFault(report, name + ": a text that is not JSON", () => MapFiles.ParseJson(Ascii("{"), "test.json"), "loadMap: test.json is not valid JSON (", null);
            // JSON.parse of an empty text throws, so no bytes give the same fault text (not an index fault).
            ExpectFault(report, name + ": no bytes are not JSON", () => MapFiles.ParseJson(new byte[0], "test.json"), "loadMap: test.json is not valid JSON (", null);
            // TextDecoder replaces a bad UTF-8 byte with U+FFFD and throws nothing: the bytes 22 FF 22 give a string of one U+FFFD.
            JsonValue replaced = MapFiles.ParseJson(new byte[] { 0x22, 0xff, 0x22 }, "test.json");
            report.Check(replaced.kind == JsonKind.String && replaced.stringValue == "\uFFFD", name + ": a bad UTF-8 byte becomes U+FFFD", replaced.kind.ToString());

            string path = MapFiles.RelativePath("spike-crossing", "map.json");
            report.Check(path == "Maps/spike-crossing/map.json", name + ": RelativePath", path);
            ExpectFault(report, name + ": RelativePath of a path as map name", () => MapFiles.RelativePath("../x", "map.json"), null, null);
            ExpectFault(report, name + ": RelativePath of no map name", () => MapFiles.RelativePath(null, "map.json"), null, null);
            ExpectFault(report, name + ": RelativePath of another file", () => MapFiles.RelativePath("spike-crossing", "other.txt"), null, null);

            Dictionary<string, byte[]> files = RealFiles(root);
            MapFileBytes noHeight = new MapFileBytes { mapJson = files["map.json"], heightPng = null, blendPng = files["blend.png"], entitiesJson = files["entities.json"] };
            ExpectFault(report, name + ": Load without height.png", () => MapFiles.Load(noHeight), null, "height.png");

            MapFileBytes all = new MapFileBytes { mapJson = files["map.json"], heightPng = files["height.png"], blendPng = files["blend.png"], entitiesJson = files["entities.json"] };
            LoadedMap first = MapFiles.Load(all);
            report.Check(SameBytes(first.render.passable, first.matchMap.map.passable), name + ": Load gives the passable tiles of map.json", "they differ");
            string blendSource = MapFileModule.ReadMapSources(first.mapJson)["blend.png"];
            report.Check(blendSource == BLEND_SHA256, name + ": the sources of map.json", blendSource);
            JsonValue mapName = first.mapJson.Get("name");
            report.Check(mapName != null && mapName.kind == JsonKind.String && mapName.stringValue == "spike-crossing", name + ": mapJson is map.json", "no name spike-crossing");
            LoadedMap second = MapFiles.Load(all);
            bool same = SameBytes(first.render.heights, second.render.heights) && SameBytes(first.render.blend, second.render.blend)
                && SameBytes(first.render.passable, second.render.passable) && first.render.waterLevel == second.render.waterLevel;
            report.Check(same, name + ": two loads give the same map", "they differ");

            MapFiles_ wrongHash = SetFromFiles(files);
            wrongHash.sourceHashes["height.png"] = new string('0', 64);
            ExpectFault(report, name + ": a hash that differs", () => MapLoaderModule.BuildMapRender(wrongHash), "map files: ", "run tools/bake-map.mjs");
        }

        /// A grey PNG of one pixel: IHDR, the extra chunks, one IDAT with `zlib`, IEND. The CRCs come from MapFiles.Crc32,
        /// which the checks above test against the standard's check value.
        private static byte[] Png(byte[][] extraData, string[] extraTypes, byte[] zlib)
        {
            byte[] header = { 0, 0, 0, 1, 0, 0, 0, 1, 8, 0, 0, 0, 0 };
            List<byte> file = new List<byte> { 137, 80, 78, 71, 13, 10, 26, 10 };
            AddChunk(file, "IHDR", header);
            for (int i = 0; i < extraTypes.Length; i++) AddChunk(file, extraTypes[i], extraData[i]);
            AddChunk(file, "IDAT", zlib);
            AddChunk(file, "IEND", new byte[0]);
            return file.ToArray();
        }

        private static void AddChunk(List<byte> file, string type, byte[] data)
        {
            byte[] body = Concat(Ascii(type), data);
            AddUint32(file, (uint)data.Length);
            file.AddRange(body);
            AddUint32(file, MapFiles.Crc32(body, 0, body.Length));
        }

        private static void AddUint32(List<byte> file, uint value)
        {
            file.Add((byte)(value >> 24));
            file.Add((byte)((value >> 16) & 0xff));
            file.Add((byte)((value >> 8) & 0xff));
            file.Add((byte)(value & 0xff));
        }

        /// The call must throw a SimException whose text starts with `start` and holds `part` (each when not null).
        private static void ExpectFault(Report report, string check, Action call, string start, string part)
        {
            try
            {
                call();
            }
            catch (SimException error)
            {
                bool ok = (start == null || error.Message.StartsWith(start, StringComparison.Ordinal)) && (part == null || error.Message.Contains(part));
                report.Check(ok, check, "the text is: " + error.Message);
                return;
            }
            catch (Exception error)
            {
                report.Fail(check, "not a SimException: " + error);
                return;
            }
            report.Fail(check, "no exception");
        }

        private static bool SameBytes(byte[] a, byte[] b)
        {
            if (a.Length != b.Length) return false;
            for (int i = 0; i < a.Length; i++)
            {
                if (a[i] != b[i]) return false;
            }
            return true;
        }

        private static bool IsLowerHex(string text)
        {
            if (text.Length != 64) return false;
            foreach (char c in text)
            {
                if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) return false;
            }
            return true;
        }
    }
}
