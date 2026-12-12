// The city plan of a map: maps/<name>/layout.json, which tools/make-paris.mjs writes next to the map files
// (docs/design/map-paris.md). One character per tile (b block, s street, o open, w water, d bridge deck, l landmark),
// the bridge decks and the landmark footprints. Visual only: the simulation never reads it. A map without the file
// is not a city, and every city path of the look stays off.
using System;
using System.IO;
using UnityEngine;

namespace Rts.Game
{
    public sealed class CityLayout
    {
        public const string FILE = "layout.json";
        public const char BLOCK = 'b', STREET = 's', OPEN = 'o', WATER = 'w', BRIDGE = 'd', LANDMARK = 'l';

        [Serializable] public sealed class Box { public string name; public int x, y, w, h; }
        [Serializable] private sealed class Raw { public string name; public int size; public string[] rows; public Box[] landmarks; public Box[] bridges; }

        public readonly string name;
        public readonly int size;
        public readonly string[] rows;
        public readonly Box[] landmarks;
        public readonly Box[] bridges;

        private CityLayout(Raw raw)
        {
            name = raw.name;
            size = raw.size;
            rows = raw.rows;
            landmarks = raw.landmarks ?? new Box[0];
            bridges = raw.bridges ?? new Box[0];
        }

        /// The layout of a map from the streaming assets, or null when the map has none. Throws on a broken file.
        public static CityLayout Load(string mapName)
        {
            if (string.IsNullOrEmpty(mapName)) return null;
            // RelativePath checks the map name (it lists only the four map files, so the plan's name is put next to them).
            string path = Path.Combine(Application.streamingAssetsPath, Rts.Run.MapFiles.RelativePath(mapName, "map.json"));
            path = Path.Combine(Path.GetDirectoryName(path), FILE);
            return File.Exists(path) ? Parse(File.ReadAllText(path)) : null;
        }

        public static CityLayout Parse(string json)
        {
            Raw raw = JsonUtility.FromJson<Raw>(json);
            if (raw == null || raw.size <= 0 || raw.rows == null || raw.rows.Length != raw.size)
            {
                throw new InvalidOperationException("CityLayout: " + FILE + " has no rows of its size");
            }
            foreach (string row in raw.rows)
            {
                if (row == null || row.Length != raw.size) throw new InvalidOperationException("CityLayout: a row of " + FILE + " is not " + raw.size + " long");
            }
            return new CityLayout(raw);
        }

        /// The class of tile (x, y); '\0' outside the map.
        public char At(int x, int y)
        {
            return x < 0 || y < 0 || x >= size || y >= size ? '\0' : rows[y][x];
        }

        /// Tiles that a building or a set piece covers.
        public bool Raised(int x, int y)
        {
            char c = At(x, y);
            return c == BLOCK || c == LANDMARK;
        }
    }
}
