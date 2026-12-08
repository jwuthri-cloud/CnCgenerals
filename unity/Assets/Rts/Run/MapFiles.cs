// The map files of a match (docs/unity/unity-layer.md, sections 7.4 and 7.5). Written by hand.
// It does the job of the browser part of src/render/match/map-loader.ts (lines 107-170): the SHA-256 of the source
// files, the JSON text, the PNG decode, and the order of loadMap. The PNG reader follows the rules of tools/lib/png.mjs
// (the reader of the map bake). It adds colour type 4 and refuses tRNS.
// This is the only file of Rts.Run that may use System.IO (MemoryStream), System.IO.Compression (DeflateStream) and
// System.Security.Cryptography (SHA256). It reads no file: the caller gives the bytes.
using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using static Rts.Sim.Js;
using Rts.Sim;
using Rts.Play;
using Rts.Matches;

namespace Rts.Run
{
    public static class MapFiles
    {
        /// The four files of a map folder, in the fetch order of map-loader.ts:151.
        public static readonly string[] FILE_NAMES = { "map.json", "height.png", "blend.png", "entities.json" };

        /// The folder of the maps under the StreamingAssets folder (unity-layer.md section 7.5).
        public const string FOLDER = "Maps";

        // png.mjs:8-10.
        private static readonly byte[] SIGNATURE = { 137, 80, 78, 71, 13, 10, 26, 10 };
        private const int MAX_DIMENSION = 16384;
        private const int IHDR_LENGTH = 13;

        // RFC 1950: a zlib stream is a 2-byte header, the deflate data and the Adler-32 of the data (4 bytes, big-endian).
        private const int ZLIB_HEADER = 2;
        private const int ZLIB_TRAILER = 4;
        private const uint ADLER_MOD = 65519;

        private const string HEX_DIGITS = "0123456789abcdef";

        /// TextDecoder of the browser: UTF-8, a bad sequence becomes U+FFFD (no exception), no byte order mark is written.
        private static readonly UTF8Encoding UTF8 = new UTF8Encoding(false, false);

        private static readonly uint[] CRC_TABLE = BuildCrcTable();

        /// "Maps/<mapName>/<file>", with "/" separators, relative to the StreamingAssets folder.
        public static string RelativePath(string mapName, string file)
        {
            if (mapName == null || !MapFileModule.IsMapName(mapName))
            {
                throw new SimException("map files: \"" + mapName + "\" is not a map name (lower-case letters, digits and hyphens)");
            }
            if (!Includes(FILE_NAMES, file))
            {
                throw new SimException("map files: \"" + file + "\" is not a map file; the files are " + string.Join(", ", FILE_NAMES));
            }
            return FOLDER + "/" + mapName + "/" + file;
        }

        /// The whole load, in the order of loadMap (map-loader.ts:150-168), then ParseMapFile as the page and the worker
        /// do (play-page.ts:243, play-worker.ts:61). Every fault is a SimException; nothing is returned in part.
        public static LoadedMap Load(MapFileBytes bytes)
        {
            if (bytes == null) throw new SimException("loadMap: no map file bytes");
            foreach (string file in FILE_NAMES)
            {
                if (BytesOf(bytes, file) == null) throw new SimException("loadMap: " + file + " is missing");
            }
            // map-loader.ts:158-159. Lookup only, never iterated.
            Dictionary<string, string> sourceHashes = new Dictionary<string, string>();
            foreach (string file in MapFileModule.MAP_SOURCE_FILES)
            {
                sourceHashes[file] = Sha256Hex(BytesOf(bytes, file));
            }
            // map-loader.ts:161-168: the parses and the decodes in the order of the object literal.
            JsonValue mapJson = ParseJson(bytes.mapJson, "map.json");
            JsonValue entitiesJson = ParseJson(bytes.entitiesJson, "entities.json");
            DecodedImage heightImage = DecodePng(bytes.heightPng, "height.png");
            DecodedImage blendImage = DecodePng(bytes.blendPng, "blend.png");
            MapRender render = MapLoaderModule.BuildMapRender(new MapFiles_
            {
                mapJson = mapJson,
                entitiesJson = entitiesJson,
                sourceHashes = sourceHashes,
                heightImage = heightImage,
                blendImage = blendImage,
            });
            MatchMap matchMap = MapFileModule.ParseMapFile(mapJson);
            return new LoadedMap { mapJson = mapJson, matchMap = matchMap, render = render };
        }

        /// The bytes of one of FILE_NAMES.
        private static byte[] BytesOf(MapFileBytes bytes, string file)
        {
            switch (file)
            {
                case "map.json": return bytes.mapJson;
                case "height.png": return bytes.heightPng;
                case "blend.png": return bytes.blendPng;
                case "entities.json": return bytes.entitiesJson;
                default: throw new SimException("loadMap: \"" + file + "\" is not a map file");
            }
        }

        /// TS: parseJson(bytes, name) of map-loader.ts:121. UTF-8 with replacement; one leading U+FEFF is removed, as
        /// TextDecoder drops the byte order mark; then JsonValue.Parse.
        public static JsonValue ParseJson(byte[] bytes, string name)
        {
            if (bytes == null) throw new SimException("loadMap: " + name + " is missing");
            string text = UTF8.GetString(bytes);
            if (text.Length > 0 && text[0] == '\uFEFF') text = text.Substring(1);
            try
            {
                return JsonValue.Parse(text);
            }
            catch (SimException error)
            {
                throw new SimException("loadMap: " + name + " is not valid JSON (" + error.Message + ")");
            }
        }

        /// Lower-case hex SHA-256 of all of `bytes` (64 characters), as sha256Hex of map-loader.ts:116.
        public static string Sha256Hex(byte[] bytes)
        {
            if (bytes == null) throw new SimException("sha256: no bytes");
            byte[] digest;
            using (SHA256 sha = SHA256.Create())
            {
                digest = sha.ComputeHash(bytes);
            }
            char[] text = new char[digest.Length * 2];
            for (int i = 0; i < digest.Length; i++)
            {
                text[2 * i] = HEX_DIGITS[digest[i] >> 4];
                text[2 * i + 1] = HEX_DIGITS[digest[i] & 0x0f];
            }
            return new string(text);
        }

        /// Decodes a PNG of 8 bits per channel, colour type 0, 2, 4 or 6, without interlace, to RGBA (4 bytes per pixel,
        /// row 0 = the first row of the file). `name` only goes into the error texts: "png: <name>: <reason>".
        /// The order of the checks is that of decodePng of png.mjs:194-220.
        public static DecodedImage DecodePng(byte[] bytes, string name)
        {
            if (bytes == null) throw PngFail(name, "no bytes");
            List<PngChunk> chunks = ReadChunks(bytes, name);

            // png.mjs:132-150 (parseHeader). ReadChunks gives at least one chunk.
            PngChunk header = chunks[0];
            if (header.type != "IHDR") throw PngFail(name, "first chunk is not IHDR");
            if (header.length != IHDR_LENGTH) throw PngFail(name, "IHDR has " + header.length + " bytes, expected 13");
            uint widthValue = ReadUint32(bytes, header.start);
            uint heightValue = ReadUint32(bytes, header.start + 4);
            CheckDimension(widthValue, "width", name);
            CheckDimension(heightValue, "height", name);
            int width = (int)widthValue;
            int height = (int)heightValue;
            int bitDepth = bytes[header.start + 8];
            int colorType = bytes[header.start + 9];
            int compression = bytes[header.start + 10];
            int filterMethod = bytes[header.start + 11];
            int interlace = bytes[header.start + 12];
            if (bitDepth != 8) throw PngFail(name, "bit depth " + bitDepth + " is not supported (only 8)");
            int channels = ChannelsOf(colorType, name);
            if (compression != 0) throw PngFail(name, "unknown compression method " + compression);
            if (filterMethod != 0) throw PngFail(name, "unknown filter method " + filterMethod);
            if (interlace != 0) throw PngFail(name, "interlaced images are not supported");

            // png.mjs:199-208: the chunks after the first. tRNS is refused here (png.mjs skips it).
            int idatCount = 0;
            long idatLength = 0;
            for (int k = 1; k < chunks.Count; k++)
            {
                PngChunk chunk = chunks[k];
                if (chunk.type == "IHDR") throw PngFail(name, "more than one IHDR chunk");
                if (chunk.type == "IDAT")
                {
                    idatCount += 1;
                    idatLength += chunk.length;
                }
                else if (chunk.type == "tRNS")
                {
                    throw PngFail(name, "chunk tRNS (transparency) is not supported");
                }
                else if (chunk.type != "IEND" && chunk.type[0] < 'a')
                {
                    // An upper-case first letter marks a critical chunk that a decoder must understand.
                    throw PngFail(name, "chunk " + chunk.type + " is not supported");
                }
            }
            if (idatCount == 0) throw PngFail(name, "missing IDAT chunk");
            // The joined IDAT data is shorter than `bytes`, so its length fits an int.
            byte[] zlib = new byte[(int)idatLength];
            int at = 0;
            foreach (PngChunk chunk in chunks)
            {
                if (chunk.type != "IDAT") continue;
                Array.Copy(bytes, chunk.start, zlib, at, chunk.length);
                at += chunk.length;
            }

            // (width * channels + 1) * height is at most 1,073,758,208 for 16384 x 16384 x 4: it fits an int.
            int expected = (int)(((long)width * channels + 1) * height);
            byte[] raw = Inflate(zlib, expected, name);
            byte[] pixels = Unfilter(raw, width, height, channels, name);
            return new DecodedImage { width = width, height = height, data = ToRgba(pixels, width, height, channels) };
        }

        /// CRC-32 of PNG (png.mjs:24-41) over bytes[start .. start + count).
        public static uint Crc32(byte[] bytes, int start, int count)
        {
            CheckRange(bytes, start, count, "crc32");
            uint c = 0xffffffffu;
            for (int i = start; i < start + count; i++)
            {
                c = CRC_TABLE[(int)((c ^ bytes[i]) & 0xffu)] ^ (c >> 8);
            }
            return c ^ 0xffffffffu;
        }

        /// Adler-32 of zlib (RFC 1950) over bytes[start .. start + count): a = 1, b = 0; for each byte
        /// a = (a + byte) % 65521, b = (b + a) % 65521; the result is (b << 16) | a.
        public static uint Adler32(byte[] bytes, int start, int count)
        {
            CheckRange(bytes, start, count, "adler32");
            uint a = 1;
            uint b = 0;
            for (int i = start; i < start + count; i++)
            {
                a = (a + bytes[i]) % ADLER_MOD;
                b = (b + a) % ADLER_MOD;
            }
            return (b << 16) | a;
        }

        // ---------------------------------------------------------------- private: the PNG reader

        /// One chunk of a PNG file. `start` is the offset of its data in the file, `length` the size of the data.
        private sealed class PngChunk
        {
            public string type;
            public int start;
            public int length;
        }

        private static SimException PngFail(string name, string reason)
        {
            return new SimException("png: " + name + ": " + reason);
        }

        private static void CheckRange(byte[] bytes, int start, int count, string what)
        {
            if (bytes == null) throw new SimException(what + ": no bytes");
            if (start < 0 || count < 0 || (long)start + count > bytes.Length)
            {
                throw new SimException(what + ": the range [" + start + ", " + start + " + " + count + ") is outside " + bytes.Length + " bytes");
            }
        }

        /// png.mjs:26-34: the table of the polynomial 0xedb88320.
        private static uint[] BuildCrcTable()
        {
            uint[] table = new uint[256];
            for (int n = 0; n < 256; n++)
            {
                uint c = (uint)n;
                for (int k = 0; k < 8; k++) c = (c & 1u) != 0 ? 0xedb88320u ^ (c >> 1) : c >> 1;
                table[n] = c;
            }
            return table;
        }

        /// Big-endian uint32 at `offset`.
        private static uint ReadUint32(byte[] bytes, int offset)
        {
            return ((uint)bytes[offset] << 24) | ((uint)bytes[offset + 1] << 16) | ((uint)bytes[offset + 2] << 8) | bytes[offset + 3];
        }

        /// png.mjs:43-47 (checkDimension).
        private static void CheckDimension(uint value, string what, string name)
        {
            if (value < 1 || value > MAX_DIMENSION)
            {
                throw PngFail(name, what + " must be an integer in [1, " + MAX_DIMENSION + "], got " + value);
            }
        }

        /// png.mjs:108-130 (readChunks): the signature, then every chunk up to IEND with its CRC.
        private static List<PngChunk> ReadChunks(byte[] bytes, string name)
        {
            if (bytes.Length < SIGNATURE.Length) throw PngFail(name, "bad signature");
            for (int i = 0; i < SIGNATURE.Length; i++)
            {
                if (bytes[i] != SIGNATURE[i]) throw PngFail(name, "bad signature");
            }
            // ReadChunks stops at IEND; data without IEND ends in a truncation error.
            List<PngChunk> chunks = new List<PngChunk>();
            int offset = SIGNATURE.Length;
            while (true)
            {
                if ((long)offset + 8 > bytes.Length) throw PngFail(name, "truncated data (chunk header)");
                uint length = ReadUint32(bytes, offset);
                // TS: String.fromCharCode of the 4 type bytes (Latin-1).
                string type = new string(new char[] { (char)bytes[offset + 4], (char)bytes[offset + 5], (char)bytes[offset + 6], (char)bytes[offset + 7] });
                long end = (long)offset + 12 + length;
                if (end > bytes.Length) throw PngFail(name, "truncated data (chunk " + type + ")");
                // end fits in the file, so the length and the end fit an int.
                int dataLength = (int)length;
                uint expectedCrc = ReadUint32(bytes, (int)end - 4);
                if (Crc32(bytes, offset + 4, dataLength + 4) != expectedCrc) throw PngFail(name, "bad CRC in chunk " + type);
                chunks.Add(new PngChunk { type = type, start = offset + 8, length = dataLength });
                offset = (int)end;
                if (type == "IEND") break;
            }
            if (offset != bytes.Length) throw PngFail(name, "data after IEND");
            return chunks;
        }

        /// png.mjs:13-22 and 142-145: bytes per pixel of a colour type. This reader adds type 4 (grey and alpha).
        private static int ChannelsOf(int colorType, string name)
        {
            switch (colorType)
            {
                case 0: return 1; // grey
                case 2: return 3; // red, green, blue
                case 4: return 2; // grey and alpha
                case 6: return 4; // red, green, blue, alpha
                case 3: throw PngFail(name, "palette images are not supported");
                default: throw PngFail(name, "unknown colour type " + colorType);
            }
        }

        /// The zlib stream of the IDAT chunks to the filtered rows: `expected` bytes. The header checks have the texts
        /// and the order of zlib's own checks. DeflateStream reads raw deflate data only, so the header and the
        /// Adler-32 are checked here. The last 4 bytes of the stream are taken as the Adler-32.
        private static byte[] Inflate(byte[] zlib, int expected, string name)
        {
            if (zlib.Length < ZLIB_HEADER + ZLIB_TRAILER) throw InflateFail(name, "the zlib stream has " + zlib.Length + " bytes");
            if (((zlib[0] << 8) | zlib[1]) % 31 != 0) throw InflateFail(name, "incorrect header check");
            if ((zlib[0] & 0x0f) != 8) throw InflateFail(name, "unknown compression method");
            if ((zlib[0] >> 4) > 7) throw InflateFail(name, "invalid window size");
            if ((zlib[1] & 0x20) != 0) throw InflateFail(name, "preset dictionary");

            // One byte more than expected shows a stream that is too long.
            byte[] raw = new byte[expected + 1];
            int total = 0;
            try
            {
                using (MemoryStream input = new MemoryStream(zlib, ZLIB_HEADER, zlib.Length - ZLIB_HEADER - ZLIB_TRAILER, false))
                using (DeflateStream inflater = new DeflateStream(input, CompressionMode.Decompress))
                {
                    while (total < raw.Length)
                    {
                        int n = inflater.Read(raw, total, raw.Length - total);
                        if (n == 0) break;
                        total += n;
                    }
                }
            }
            catch (Exception error)
            {
                // The type and the text of a fault of the deflate data differ between .NET and Mono: only the text is kept.
                throw InflateFail(name, error.Message);
            }
            if (total > expected)
            {
                throw PngFail(name, "image data has more than " + expected + " bytes after inflate, expected " + expected);
            }
            if (Adler32(raw, 0, total) != ReadUint32(zlib, zlib.Length - ZLIB_TRAILER)) throw InflateFail(name, "incorrect data check");
            if (total != expected) throw PngFail(name, "image data has " + total + " bytes after inflate, expected " + expected);
            return raw;
        }

        /// png.mjs:210-215: every fault of the zlib stream has this form.
        private static SimException InflateFail(string name, string detail)
        {
            return PngFail(name, "image data does not inflate (" + detail + ")");
        }

        /// png.mjs:152-159.
        private static int Paeth(int left, int up, int upLeft)
        {
            int p = left + up - upLeft;
            int pa = Abs(p - left);
            int pb = Abs(p - up);
            int pc = Abs(p - upLeft);
            if (pa <= pb && pa <= pc) return left;
            return pb <= pc ? up : upLeft;
        }

        /// png.mjs:161-187 (unfilter): reverses the per-row filters of the first (width * channels + 1) * height bytes
        /// of `raw`; returns the pixels without the filter bytes.
        private static byte[] Unfilter(byte[] raw, int width, int height, int channels, string name)
        {
            int stride = width * channels;
            byte[] pixels = new byte[stride * height];
            for (int y = 0; y < height; y++)
            {
                int filter = raw[y * (stride + 1)];
                int src = y * (stride + 1) + 1;
                int row = y * stride;
                int prev = row - stride;
                for (int i = 0; i < stride; i++)
                {
                    int left = i >= channels ? pixels[row + i - channels] : 0;
                    int up = y > 0 ? pixels[prev + i] : 0;
                    int upLeft = y > 0 && i >= channels ? pixels[prev + i - channels] : 0;
                    int predictor;
                    switch (filter)
                    {
                        case 0: predictor = 0; break;
                        case 1: predictor = left; break;
                        case 2: predictor = up; break;
                        case 3: predictor = (left + up) >> 1; break;
                        case 4: predictor = Paeth(left, up, upLeft); break;
                        default: throw PngFail(name, "unknown filter type " + filter + " in row " + y);
                    }
                    pixels[row + i] = (byte)((raw[src + i] + predictor) & 0xff);
                }
            }
            return pixels;
        }

        /// What the browser's getImageData gives for an opaque picture: grey g -> g, g, g, 255; grey and alpha
        /// g, a -> g, g, g, a; red, green, blue -> r, g, b, 255. RGBA pixels are the result as they are.
        private static byte[] ToRgba(byte[] pixels, int width, int height, int channels)
        {
            if (channels == 4) return pixels;
            int count = width * height;
            byte[] rgba = new byte[count * 4];
            for (int p = 0; p < count; p++)
            {
                int s = p * channels;
                int d = p * 4;
                switch (channels)
                {
                    case 1:
                        rgba[d] = pixels[s];
                        rgba[d + 1] = pixels[s];
                        rgba[d + 2] = pixels[s];
                        rgba[d + 3] = 255;
                        break;
                    case 2:
                        rgba[d] = pixels[s];
                        rgba[d + 1] = pixels[s];
                        rgba[d + 2] = pixels[s];
                        rgba[d + 3] = pixels[s + 1];
                        break;
                    case 3:
                        rgba[d] = pixels[s];
                        rgba[d + 1] = pixels[s + 1];
                        rgba[d + 2] = pixels[s + 2];
                        rgba[d + 3] = 255;
                        break;
                    default:
                        throw new SimException("png: " + channels + " channels per pixel have no RGBA rule");
                }
            }
            return rgba;
        }
    }

    /// The raw bytes of the four files of a map folder. MatchBoot or a test fills it; Load keeps no reference to it.
    public sealed class MapFileBytes
    {
        public byte[] mapJson;      // map.json
        public byte[] heightPng;    // height.png
        public byte[] blendPng;     // blend.png
        public byte[] entitiesJson; // entities.json
    }

    /// What MapFiles.Load gives. Nobody writes into it after Load; a part copies what it keeps.
    public sealed class LoadedMap
    {
        public JsonValue mapJson;   // the parsed map.json (MatchRunner parses it again, as the worker does)
        public MatchMap matchMap;   // MapFileModule.ParseMapFile(mapJson); .resources for the feed and the hud
        public MapRender render;    // ground, sight, camera, minimap
    }
}
