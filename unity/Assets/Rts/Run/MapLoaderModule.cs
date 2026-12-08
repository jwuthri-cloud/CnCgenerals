// Port of src/render/match/map-loader.ts, lines 1-105: the pure part (docs/unity/port-conventions.md).
// Loads a map folder for the match (docs/unity/unity-layer.md, sections 7.4 and 7.5): map.json for the simulation,
// and the heights, blend weights and water level for the display.
//
// BuildMapRender is the pure part (parsed JSON, hashes and pixel arrays in, MapRender out, every check).
// The browser part of the TypeScript file (fetchBytes, sha256Hex, parseJson, decodePng, loadMap) is not ported:
// MapFiles.cs, written by hand, does its job.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using Rts.Play;
using Rts.Matches;
using static Rts.Matches.MapFileModule;

namespace Rts.Run
{
    public static class MapLoaderModule
    {
        private const int MAX_HEIGHT_STEP = 255;
        private const int OPAQUE = 255;

        /// TS: fail(message): never. The caller writes `throw Fail(...)`.
        private static SimException Fail(string message)
        {
            return new SimException("map files: " + message);
        }

        /// C#: the text of JSON.stringify(value) in an error text. A missing value (TS undefined) gives "undefined".
        private static string JsonText(JsonValue value)
        {
            if (value == null) return "undefined";
            switch (value.kind)
            {
                case JsonKind.Null: return "null";
                case JsonKind.Bool: return value.boolValue ? "true" : "false";
                case JsonKind.Number: return value.numberText;
                case JsonKind.String: return "\"" + value.stringValue + "\"";
                case JsonKind.Array: return "an array";
                default: return "an object";
            }
        }

        /// TS: readStep(record, key). The value must be a JSON number, an integer, in [0, MAX_HEIGHT_STEP].
        /// C#: a number written as 48.0 or 4.8e1 is not an integer here (conventions section 11).
        private static int ReadStep(JsonValue record, string key)
        {
            JsonValue value = record.Get(key);
            if (value == null || value.kind != JsonKind.Number || !value.isInteger || value.intValue < 0 || value.intValue > MAX_HEIGHT_STEP)
            {
                throw Fail("entities.json \"" + key + "\" must be an integer in [0, " + MAX_HEIGHT_STEP + "], got " + JsonText(value));
            }
            return (int)value.intValue;
        }

        /// The fields of entities.json that the page reads. The bake validated the rest when it wrote map.json.
        private static MapEntities ReadEntities(JsonValue json, string mapName)
        {
            // TS: typeof json !== 'object' || json === null || Array.isArray(json)
            if (json == null || json.kind != JsonKind.Object) throw Fail("entities.json must hold an object");
            JsonValue record = json;
            JsonValue name = record.Get("name");
            // TS: record.name !== mapName
            if (name == null || name.kind != JsonKind.String || name.stringValue != mapName)
            {
                throw Fail("entities.json names map " + JsonText(name) + ", map.json names \"" + mapName + "\"");
            }
            return new MapEntities { waterLevel = ReadStep(record, "waterLevel"), maxSlope = ReadStep(record, "maxSlope") };
        }

        /// The `sources` block of a map.json that ParseMapFile has accepted (it checked the keys and the hash format).
        private static JsonValue ReadSources(JsonValue mapJson)
        {
            return mapJson.Get("sources");
        }

        private static void CheckHashes(JsonValue mapJson, Dictionary<string, string> actual)
        {
            JsonValue expected = ReadSources(mapJson);
            foreach (string file in MAP_SOURCE_FILES)
            {
                // TS: actual[file] reads undefined for a missing key; TryGetValue leaves null then.
                string actualHash;
                actual.TryGetValue(file, out actualHash);
                string expectedHash = expected.Get(file).stringValue;
                if (actualHash != expectedHash)
                {
                    throw Fail(file + " has SHA-256 " + (actualHash ?? "undefined") + ", map.json expects " + expectedHash + "; run tools/bake-map.mjs");
                }
            }
        }

        /// width and height come from ParseMapFile (at most MAP_MAX_SIDE, 1024), so width * height * 4 fits an int.
        private static void CheckImage(string name, DecodedImage image, int width, int height)
        {
            if (image.width != width || image.height != height)
            {
                throw Fail(name + " is " + image.width + " x " + image.height + " pixels, the map is " + width + " x " + height + " tiles");
            }
            if (image.data.Length != width * height * 4)
            {
                throw Fail(name + " has " + image.data.Length + " bytes of pixels, expected " + (width * height * 4) + " (RGBA)");
            }
        }

        /// The bake's passable rule: a tile is impassable when it lies below the water level or a 4-neighbour differs by
        /// more than maxSlope. If the decoded heights do not give map.json's passable tiles, the decoder changed the
        /// picture (colour conversion) and the drawn ground would not match the simulation.
        private static void CheckPassable(byte[] heights, byte[] passable, int width, int height, int waterLevel, int maxSlope)
        {
            // TS: the arrow function steep. Math.abs on ints is Js.Abs(int).
            bool Steep(int here, int x, int y)
            {
                return x >= 0 && y >= 0 && x < width && y < height && Abs(here - heights[y * width + x]) > maxSlope;
            }
            for (int y = 0; y < height; y++)
            {
                for (int x = 0; x < width; x++)
                {
                    int here = heights[y * width + x];
                    bool blocked = here < waterLevel || Steep(here, x - 1, y) || Steep(here, x + 1, y) || Steep(here, x, y - 1) || Steep(here, x, y + 1);
                    // TS: Number(!blocked) !== passable[y * width + x]
                    if ((blocked ? 0 : 1) != passable[y * width + x])
                    {
                        throw Fail("height.png gives tile (" + x + ", " + y + ") " + (blocked ? "impassable" : "passable") + ", map.json says otherwise; was the picture decoded with colour conversion?");
                    }
                }
            }
        }

        /// Pure part of loadMap: every check, then the MapRender. Arrays are row-major, row 0 = tileY 0 = the first pixel row.
        public static MapRender BuildMapRender(MapFiles_ files)
        {
            MatchMap parsed = ParseMapFile(files.mapJson);
            int width = parsed.map.width;
            int height = parsed.map.height;
            byte[] passable = parsed.map.passable;
            CheckHashes(files.mapJson, files.sourceHashes);
            MapEntities entities = ReadEntities(files.entitiesJson, parsed.name);
            int waterLevel = entities.waterLevel;
            int maxSlope = entities.maxSlope;
            CheckImage("height.png", files.heightImage, width, height);
            CheckImage("blend.png", files.blendImage, width, height);

            byte[] heights = new byte[width * height];
            for (int tile = 0; tile < width * height; tile++)
            {
                heights[tile] = files.heightImage.data[tile * 4];
                int grass = files.blendImage.data[tile * 4];
                int dirt = files.blendImage.data[tile * 4 + 1];
                int rock = files.blendImage.data[tile * 4 + 2];
                int alpha = files.blendImage.data[tile * 4 + 3];
                if (alpha != OPAQUE) throw Fail("blend.png pixel " + tile + " has alpha " + alpha + ", expected " + OPAQUE);
                if (grass + dirt + rock == 0) throw Fail("blend.png pixel " + tile + " has no weight (red, green and blue are 0)");
            }
            // TS: Uint8Array.from(files.blendImage.data)
            byte[] blend = Copy(files.blendImage.data);
            CheckPassable(heights, passable, width, height, waterLevel, maxSlope);
            return new MapRender { width = width, height = height, heights = heights, blend = blend, passable = passable, waterLevel = waterLevel };
        }

        // ---------------------------------------------------------------------------------------------
        // Browser part of map-loader.ts (fetchBytes, sha256Hex, parseJson, decodePng, loadMap): not ported; see MapFiles.cs.
    }

    /// TS: DecodedImage. A decoded picture: RGBA, 4 bytes per pixel, row 0 = the first row of the file.
    /// data.Length == width * height * 4.
    public sealed class DecodedImage
    {
        public int width;   // pixels
        public int height;  // pixels
        public byte[] data; // TS: Uint8Array | Uint8ClampedArray
    }

    /// TS: type MapFiles. C#: MapFiles_, because the static class MapFiles takes the name (conventions section 3).
    public sealed class MapFiles_
    {
        public JsonValue mapJson;      // the parsed map.json
        public JsonValue entitiesJson; // the parsed entities.json
        /// Lower-case hex SHA-256 of each source file, keyed by file name. Lookup only, never iterated.
        public Dictionary<string, string> sourceHashes;
        public DecodedImage heightImage;
        public DecodedImage blendImage;
    }

    /// TS: the return type of readEntities, { waterLevel: number; maxSlope: number }. Not exported in TS.
    internal sealed class MapEntities
    {
        public int waterLevel; // height steps, [0, 255]
        public int maxSlope;   // height steps, [0, 255]
    }
}
