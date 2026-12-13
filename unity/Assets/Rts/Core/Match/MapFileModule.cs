// Port of src/match/map-file.ts (docs/unity/port-conventions.md).
// Loader for baked map files, maps/<name>/map.json (docs/spike/match-spec.md, section 6).
// Strict: unknown or missing keys, wrong types, wrong lengths and values out of range
// are errors. Uses atob and no Node API, so it also runs in a browser.
//
// C#: no regular expressions (conventions section 10.10). Each pattern of the TypeScript is kept as
// text for the error messages, and a private function checks the characters by hand. JavaScript's
// `$` without the m flag is the end of the input, so a final line break never matches.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;

namespace Rts.Matches
{
    public static class MapFileModule
    {
        // Limits of a map file, shared with the map tools and the command-line runners.
        public const int MAP_FORMAT = 1;
        public const int MAP_MAX_SIDE = 1024;
        public const int MAP_MIN_PLAYERS = 2;
        public const int MAP_MAX_PLAYERS = 8;
        public const int MAP_MAX_RESOURCES = 4096;
        public const int MAP_MAX_RESOURCE_AMOUNT = 1000000000;
        public const int MAP_MAX_POINTS = 64;
        public const int MAP_MAX_SEEPS = 64;
        /// Point kinds in the file, by the simulation's kind index (POINT_PUMP = 0, POINT_RADAR = 1).
        public static readonly string[] POINT_KIND_NAMES = { "pump", "radar" };
        public static readonly string[] MAP_SOURCE_FILES = { "height.png", "blend.png", "entities.json" };
        /// Map names are folder names under maps/: lowercase letters, digits and hyphens.
        /// TS: a RegExp. The test is IsMapName.
        public const string MAP_NAME_PATTERN = "/^[a-z0-9][a-z0-9-]*$/";

        private static readonly string[] MAP_KEYS = { "format", "name", "width", "height", "passable", "players", "resources", "sources" };
        private static readonly string[] PLAYER_KEYS = { "tileX", "tileY" };
        private static readonly string[] RESOURCE_KEYS = { "tileX", "tileY", "amount" };
        // Keys a map may leave out; a map without them has no capture points or oil seeps.
        private static readonly string[] OPTIONAL_MAP_KEYS = { "points", "seeps" };
        private static readonly string[] POINT_KEYS = { "kind", "tileX", "tileY" };
        private static readonly string[] NO_KEYS = new string[0];

        // TS: RegExps. The tests are IsBase64 and IsSha256.
        private const string BASE64_PATTERN = "/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/";
        private const string SHA256_PATTERN = "/^[0-9a-f]{64}$/";

        // TS: type RawRecord = Record<string, unknown>: a JsonValue of kind Object; no C# declaration.

        /// TS: MAP_NAME_PATTERN.test(text).
        public static bool IsMapName(string text)
        {
            if (text.Length == 0) return false;
            for (int i = 0; i < text.Length; i++)
            {
                char c = text[i];
                bool allowed = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || (i > 0 && c == '-');
                if (!allowed) return false;
            }
            return true;
        }

        /// TS: BASE64_PATTERN.test(text): groups of 4 alphabet characters; the last group may end in "==" or "=".
        private static bool IsBase64(string text)
        {
            int length = text.Length;
            if (length % 4 != 0) return false;
            int padding = 0;
            if (length >= 4 && text[length - 1] == '=') padding = text[length - 2] == '=' ? 2 : 1;
            for (int i = 0; i < length - padding; i++)
            {
                if (!IsBase64Char(text[i])) return false;
            }
            return true;
        }

        /// One character of [A-Za-z0-9+/].
        private static bool IsBase64Char(char c)
        {
            return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '+' || c == '/';
        }

        /// TS: SHA256_PATTERN.test(text).
        private static bool IsSha256(string text)
        {
            if (text.Length != 64) return false;
            for (int i = 0; i < text.Length; i++)
            {
                char c = text[i];
                if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) return false;
            }
            return true;
        }

        /// TS: fail(...): never. The caller writes `throw Fail(...)`.
        private static SimException Fail(string path, string message)
        {
            return new SimException("invalid map file at " + path + ": " + message);
        }

        /// Text for an error message only.
        private static string Describe(JsonValue value)
        {
            if (value == null) return "undefined";
            if (value.kind == JsonKind.Null) return "null";
            if (value.kind == JsonKind.Array) return "an array";
            if (value.kind == JsonKind.String) return value.stringValue.Length > 40 ? "a string" : "\"" + value.stringValue + "\"";
            if (value.kind == JsonKind.Number) return value.numberText;
            if (value.kind == JsonKind.Bool) return "boolean";
            return "object";
        }

        private static JsonValue ExpectRecord(JsonValue value, string path, string[] keys)
        {
            return ExpectRecord(value, path, keys, NO_KEYS);
        }

        private static JsonValue ExpectRecord(JsonValue value, string path, string[] keys, string[] optional)
        {
            if (value == null || value.kind != JsonKind.Object)
            {
                throw Fail(path, "expected an object, got " + Describe(value));
            }
            JsonValue record = value;
            foreach (string key in record.keys)
            {
                if (!Includes(keys, key) && !Includes(optional, key)) throw Fail(path, "unknown key \"" + key + "\"");
            }
            foreach (string key in keys)
            {
                if (!record.Has(key)) throw Fail(path, "missing key \"" + key + "\"");
            }
            return record;
        }

        private static List<JsonValue> ExpectArray(JsonValue value, string path, int minLength, int maxLength)
        {
            if (value == null || value.kind != JsonKind.Array) throw Fail(path, "expected an array, got " + Describe(value));
            if (value.items.Count < minLength || value.items.Count > maxLength)
            {
                throw Fail(path, "expected " + minLength + " to " + maxLength + " entries, got " + value.items.Count);
            }
            return value.items;
        }

        /// Every caller's max is at most MAP_MAX_RESOURCE_AMOUNT (1e9), so the value fits an int after the check.
        private static int ExpectInteger(JsonValue value, string path, int min, int max)
        {
            // TS: typeof value !== 'number' || !Number.isSafeInteger(value)
            if (value == null || value.kind != JsonKind.Number || !value.isInteger
                || value.intValue < -9007199254740991L || value.intValue > 9007199254740991L)
            {
                throw Fail(path, "expected an integer, got " + Describe(value));
            }
            if (value.intValue < min || value.intValue > max)
            {
                throw Fail(path, "expected a value in [" + min + ", " + max + "], got " + value.numberText);
            }
            return (int)value.intValue;
        }

        /// TS: expectString(value, path, pattern: RegExp). C#: the pattern text (for the message) and its test.
        private static string ExpectString(JsonValue value, string path, string pattern, Func<string, bool> test)
        {
            if (value == null || value.kind != JsonKind.String || !test(value.stringValue))
            {
                throw Fail(path, "expected a string matching " + pattern + ", got " + Describe(value));
            }
            return value.stringValue;
        }

        private static byte[] DecodePassable(JsonValue value, int width, int height)
        {
            string text = ExpectString(value, "passable", BASE64_PATTERN, IsBase64);
            byte[] binary = Atob(text);
            // width and height are in [1, MAP_MAX_SIDE]: the product is at most 1,048,576.
            if (binary.Length != width * height)
            {
                throw Fail("passable", "expected " + (width * height) + " bytes (width * height), got " + binary.Length);
            }
            byte[] passable = new byte[binary.Length];
            for (int i = 0; i < binary.Length; i++)
            {
                byte b = binary[i];
                if (b > 1) throw Fail("passable", "tile " + i + " has value " + b + ", expected 0 or 1");
                passable[i] = b;
            }
            return passable;
        }

        private static MatchMapPlayer[] ParsePlayers(JsonValue value, int width, int height)
        {
            List<JsonValue> entries = ExpectArray(value, "players", MAP_MIN_PLAYERS, MAP_MAX_PLAYERS);
            MatchMapPlayer[] players = new MatchMapPlayer[entries.Count];
            for (int i = 0; i < entries.Count; i++)
            {
                string path = "players[" + i + "]";
                JsonValue player = ExpectRecord(entries[i], path, PLAYER_KEYS);
                players[i] = new MatchMapPlayer
                {
                    tileX = ExpectInteger(player.Get("tileX"), path + ".tileX", 0, width - 1),
                    tileY = ExpectInteger(player.Get("tileY"), path + ".tileY", 0, height - 1),
                };
            }
            return players;
        }

        private static ResourceNode[] ParseResources(JsonValue value, MapData map)
        {
            List<JsonValue> entries = ExpectArray(value, "resources", 0, MAP_MAX_RESOURCES);
            ResourceNode[] resources = new ResourceNode[entries.Count];
            for (int i = 0; i < entries.Count; i++)
            {
                string path = "resources[" + i + "]";
                JsonValue node = ExpectRecord(entries[i], path, RESOURCE_KEYS);
                ResourceNode resource = new ResourceNode
                {
                    tileX = ExpectInteger(node.Get("tileX"), path + ".tileX", 0, map.width - 1),
                    tileY = ExpectInteger(node.Get("tileY"), path + ".tileY", 0, map.height - 1),
                    amount = ExpectInteger(node.Get("amount"), path + ".amount", 1, MAP_MAX_RESOURCE_AMOUNT),
                };
                if (map.passable[resource.tileY * map.width + resource.tileX] != 1)
                {
                    throw Fail(path, "tile (" + resource.tileX + ", " + resource.tileY + ") is not passable");
                }
                resources[i] = resource;
            }
            // Lookups only; never iterated.
            HashSet<int> seen = new HashSet<int>();
            for (int i = 0; i < resources.Length; i++)
            {
                ResourceNode resource = resources[i];
                int tile = resource.tileY * map.width + resource.tileX;
                if (seen.Contains(tile))
                {
                    throw Fail("resources[" + i + "]", "tile (" + resource.tileX + ", " + resource.tileY + ") already has a node");
                }
                seen.Add(tile);
            }
            return resources;
        }

        /// A passable tile per entry, one entry per tile. TS: parseTiles with the reader of the points.
        private static CapturePoint[] ParsePoints(JsonValue value, MapData map)
        {
            if (value == null) return new CapturePoint[0];
            List<JsonValue> entries = ExpectArray(value, "points", 0, MAP_MAX_POINTS);
            CapturePoint[] points = new CapturePoint[entries.Count];
            HashSet<int> seen = new HashSet<int>();
            for (int i = 0; i < entries.Count; i++)
            {
                string path = "points[" + i + "]";
                JsonValue record = ExpectRecord(entries[i], path, POINT_KEYS);
                JsonValue kindValue = record.Get("kind");
                int kind = kindValue != null && kindValue.kind == JsonKind.String ? Js.IndexOf(POINT_KIND_NAMES, kindValue.stringValue) : -1;
                if (kind < 0) throw Fail(path + ".kind", "expected one of " + string.Join(", ", POINT_KIND_NAMES) + ", got " + Describe(kindValue));
                CapturePoint point = new CapturePoint
                {
                    kind = kind,
                    tileX = ExpectInteger(record.Get("tileX"), path + ".tileX", 0, map.width - 1),
                    tileY = ExpectInteger(record.Get("tileY"), path + ".tileY", 0, map.height - 1),
                };
                CheckTile(path, point.tileX, point.tileY, map, seen);
                points[i] = point;
            }
            return points;
        }

        private static MatchMapPlayer[] ParseSeeps(JsonValue value, MapData map)
        {
            if (value == null) return new MatchMapPlayer[0];
            List<JsonValue> entries = ExpectArray(value, "seeps", 0, MAP_MAX_SEEPS);
            MatchMapPlayer[] seeps = new MatchMapPlayer[entries.Count];
            HashSet<int> seen = new HashSet<int>();
            for (int i = 0; i < entries.Count; i++)
            {
                string path = "seeps[" + i + "]";
                JsonValue record = ExpectRecord(entries[i], path, PLAYER_KEYS);
                MatchMapPlayer seep = new MatchMapPlayer
                {
                    tileX = ExpectInteger(record.Get("tileX"), path + ".tileX", 0, map.width - 1),
                    tileY = ExpectInteger(record.Get("tileY"), path + ".tileY", 0, map.height - 1),
                };
                CheckTile(path, seep.tileX, seep.tileY, map, seen);
                seeps[i] = seep;
            }
            return seeps;
        }

        private static void CheckTile(string path, int tileX, int tileY, MapData map, HashSet<int> seen)
        {
            int tile = tileY * map.width + tileX;
            if (map.passable[tile] != 1) throw Fail(path, "tile (" + tileX + ", " + tileY + ") is not passable");
            if (seen.Contains(tile)) throw Fail(path, "tile (" + tileX + ", " + tileY + ") is used twice");
            seen.Add(tile);
        }

        /// The SHA-256 of each source file, keyed by file name.
        /// C#: a Dictionary has no order. Never iterate it; iterate MAP_SOURCE_FILES and look up each name.
        private static Dictionary<string, string> ParseSources(JsonValue value)
        {
            JsonValue sources = ExpectRecord(value, "sources", MAP_SOURCE_FILES);
            Dictionary<string, string> hashes = new Dictionary<string, string>();
            foreach (string file in MAP_SOURCE_FILES)
            {
                hashes[file] = ExpectString(sources.Get(file), "sources[\"" + file + "\"]", SHA256_PATTERN, IsSha256);
            }
            return hashes;
        }

        public static MatchMap ParseMapFile(JsonValue json)
        {
            JsonValue file = ExpectRecord(json, "root", MAP_KEYS, OPTIONAL_MAP_KEYS);
            JsonValue format = file.Get("format");
            // TS: file.format !== MAP_FORMAT
            if (!(format != null && format.kind == JsonKind.Number && format.isInteger && format.intValue == MAP_FORMAT))
            {
                throw Fail("format", "expected " + MAP_FORMAT + ", got " + Describe(format));
            }
            string name = ExpectString(file.Get("name"), "name", MAP_NAME_PATTERN, IsMapName);
            int width = ExpectInteger(file.Get("width"), "width", 1, MAP_MAX_SIDE);
            int height = ExpectInteger(file.Get("height"), "height", 1, MAP_MAX_SIDE);
            MapData map = new MapData { width = width, height = height, passable = DecodePassable(file.Get("passable"), width, height) };
            MatchMapPlayer[] players = ParsePlayers(file.Get("players"), width, height);
            ResourceNode[] resources = ParseResources(file.Get("resources"), map);
            CapturePoint[] points = ParsePoints(file.Has("points") ? file.Get("points") : null, map);
            MatchMapPlayer[] seeps = ParseSeeps(file.Has("seeps") ? file.Get("seeps") : null, map);
            ParseSources(file.Get("sources"));
            return new MatchMap { name = name, map = map, players = players, resources = resources, points = points, seeps = seeps };
        }

        /// The validated `sources` block of a map file: the SHA-256 of each source file the map was
        /// baked from. A replay names the map by these hashes. The rest of the file is checked as well.
        public static Dictionary<string, string> ReadMapSources(JsonValue json)
        {
            ParseMapFile(json);
            return ParseSources(json.Get("sources"));
        }
    }

    public sealed class MatchMap
    {
        public string name;
        public MapData map;
        public MatchMapPlayer[] players;
        public ResourceNode[] resources;
        /// Capture points (milestone-1 section 3.7); kind is the index of its name in POINT_KIND_NAMES.
        public CapturePoint[] points;
        /// Oil seeps: tiles where only a USA Oil Well may stand (slice 6). TS: { tileX, tileY }[].
        public MatchMapPlayer[] seeps;
    }

    /// TS: the element type of MatchMap.players, { tileX: number; tileY: number }.
    public sealed class MatchMapPlayer
    {
        public int tileX;
        public int tileY;
    }
}
