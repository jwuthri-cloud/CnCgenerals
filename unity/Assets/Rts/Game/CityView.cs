// The city of a city map (docs/design/map-paris.md, section 12; docs/art/briefs/paris-kit-plan.md): Haussmann
// facades, corners and roofs on the blocks, quay walls along the river, a bridge on each deck, the landmarks on their
// footprints and street props, placed by rule from CityLayout, never by hand. The city goes on for EXTEND tiles past
// the map edge. Each piece is a copy of a prefab that CityAssets made (Generated/Resources/Rts/City/<model id>);
// a missing prefab gives a plain box, so the greybox shows until the art is in. The same map gives the same city
// (a hash, no random source). Visual only. Takes the place of PropsView on a city map.
using System;
using System.Collections.Generic;
using Rts.Run;
using UnityEngine;

namespace Rts.Game
{
    public sealed class CityView
    {
        /// Tiles of city past each map edge.
        public const int EXTEND = 24;
        public const string RESOURCES = "Rts/City/";

        /// One piece: a model, the centre of its footprint (world x, z), its turn (degrees about up, 0 = front to +z),
        /// its footprint (x, z before the turn) and, for a box, its height.
        public struct Piece
        {
            public string model;
            public float x, z, yaw, sx, sz;
        }

        private readonly GameObject root;
        private readonly Dictionary<string, GameObject> prefabs = new Dictionary<string, GameObject>();
        private readonly Dictionary<string, Material> boxMaterials = new Dictionary<string, Material>();
        private Mesh boxMesh;
        public readonly int count;
        public readonly int boxes;

        public CityView(Transform parent, MapShape shape)
        {
            if (shape == null || shape.city == null) throw new InvalidOperationException("CityView needs a MapShape of a city map.");
            root = new GameObject("City");
            root.transform.SetParent(parent, false);
            float street = StreetHeight(shape);
            foreach (Piece piece in Plan(shape.city, shape.keepClear))
            {
                GameObject prefab = Prefab(piece.model);
                GameObject made;
                if (prefab != null)
                {
                    made = UnityEngine.Object.Instantiate(prefab, root.transform, false);
                    made.transform.localScale = new Vector3(piece.sx / Nominal(piece.model).x, 1f, piece.sz / Nominal(piece.model).y);
                }
                else
                {
                    made = Box(piece.model);
                    if (made == null) continue;
                    boxes++;
                    float h = BoxHeight(piece.model);
                    made.transform.SetParent(root.transform, false);
                    made.transform.localScale = new Vector3(piece.sx, h, piece.sz);
                }
                Vector3 at = new Vector3(piece.x, street, piece.z);
                if (prefab == null) at.y += BoxHeight(piece.model) / 2f + BoxBase(piece.model);
                made.transform.localPosition = at;
                made.transform.localRotation = Quaternion.Euler(0f, piece.yaw, 0f);
                count++;
            }
        }

        public void Dispose()
        {
            if (root != null) UnityEngine.Object.Destroy(root);
            foreach (Material material in boxMaterials.Values) UnityEngine.Object.Destroy(material);
            boxMaterials.Clear();
        }

        // ---- the plan (pure: tested from the layout alone)

        private static readonly string[] FACADES = { "paris-facade-2-shops-codex", "paris-facade-2-doors-codex", "paris-facade-2-damaged-codex", "paris-facade-2-ruin-codex" };
        private static readonly float[] FACADE_SHARE = { 0.36f, 0.36f, 0.18f, 0.10f };
        private static readonly Dictionary<string, string> LANDMARKS = new Dictionary<string, string>
        {
            { "Eiffel Tower", "paris-eiffel-tower-codex" },
            { "Arc de Triomphe", "paris-arc-de-triomphe-codex" },
            { "Invalides dome", "paris-invalides-dome-codex" },
            { "Notre-Dame", "paris-notre-dame-codex" },
            { "Obelisk and fountains", "paris-concorde-obelisk-codex" },
        };
        private static readonly Dictionary<string, string> BRIDGES = new Dictionary<string, string>
        {
            { "Pont d'Iena", "paris-bridge-arches-long-codex" },
            { "Pont Alexandre III", "paris-bridge-grand-codex" },
            { "Pont Neuf", "paris-bridge-arches-short-codex" },
            { "Pont Marie", "paris-bridge-arches-short-codex" },
            { "Pont Saint-Louis", "paris-bridge-foot-codex" },
        };

        /// The footprint (x, z) a model was made to, before the turn (paris-kit-plan.md).
        public static Vector2 Nominal(string model)
        {
            switch (model)
            {
                case "paris-facade-1-codex": return new Vector2(1, 2);
                case "paris-quay-wall-codex": case "paris-quay-corner-codex": return new Vector2(1, 1);
                case "paris-quay-wall-steps-codex": return new Vector2(2, 1);
                case "paris-bridge-arches-long-codex": return new Vector2(6, 18);
                case "paris-bridge-arches-short-codex": return new Vector2(6, 7);
                case "paris-bridge-grand-codex": return new Vector2(8, 18);
                case "paris-bridge-foot-codex": return new Vector2(6, 9);
                case "paris-eiffel-tower-codex": case "paris-arc-de-triomphe-codex": case "paris-invalides-dome-codex": case "paris-concorde-obelisk-codex": return new Vector2(5, 5);
                case "paris-notre-dame-codex": return new Vector2(6, 9);
                default: return model.StartsWith("paris-facade") || model.StartsWith("paris-corner") || model == "paris-roof-fill-codex" ? new Vector2(2, 2) : Vector2.one;
            }
        }

        /// Every piece of the city, in a fixed order.
        public static List<Piece> Plan(CityLayout city, List<Vector3> keepClear)
        {
            List<Piece> pieces = new List<Piece>();
            int n = city.size, lo = -EXTEND, hi = n + EXTEND;
            Func<int, int, char> at = (x, y) => Class(city, x, y);
            bool[] covered = new bool[(hi - lo) * (hi - lo)];
            Func<int, int, int> index = (x, y) => (y - lo) * (hi - lo) + (x - lo);
            Func<int, int, bool> block = (x, y) => x >= lo && y >= lo && x < hi && y < hi && at(x, y) == CityLayout.BLOCK;
            // The four sides: outward direction (dx, dy) and the turn that brings +z to it.
            int[][] sides = { new[] { 0, 1, 0 }, new[] { 1, 0, 90 }, new[] { 0, -1, 180 }, new[] { -1, 0, 270 } };
            Func<int, int, int, bool> faces = (x, y, s) => block(x, y) && !block(x + sides[s][0], y + sides[s][1])
                && x + sides[s][0] >= lo && y + sides[s][1] >= lo && x + sides[s][0] < hi && y + sides[s][1] < hi;

            // 1. Corners: a block tile that faces side s and side s+1 (a convex corner). The corner model's fronts are
            //    +z and +x, so side pair (s, s+1) takes the turn of side s.
            for (int y = lo; y < hi; y++)
                for (int x = lo; x < hi; x++)
                    for (int s = 0; s < 4; s++)
                    {
                        int t = (s + 1) % 4;
                        if (!faces(x, y, s) || !faces(x, y, t)) continue;
                        float cx = x + 0.5f - 0.5f * (sides[s][0] + sides[t][0]), cz = y + 0.5f - 0.5f * (sides[s][1] + sides[t][1]);
                        string model = Hash(x, y, 11) < 0.25f ? "paris-corner-damaged-codex" : "paris-corner-codex";
                        pieces.Add(new Piece { model = model, x = cx, z = cz, yaw = sides[s][2], sx = 2, sz = 2 });
                        Cover(covered, index, block, (int)Math.Floor(cx - 1), (int)Math.Floor(cz - 1), 2, 2);
                    }

            // 2. Facades: runs of block tiles facing one side, cut into pieces of 2 (and 1 at the end of an odd run).
            //    A run starts and ends 2 tiles short of a corner.
            for (int s = 0; s < 4; s++)
            {
                int dx = sides[s][0], dy = sides[s][1];
                int ax = dy != 0 ? 1 : 0, ay = dx != 0 ? 1 : 0; // along the run
                for (int line = lo; line < hi; line++)
                {
                    int pos = lo;
                    while (pos < hi)
                    {
                        int x = ax == 1 ? pos : line, y = ax == 1 ? line : pos;
                        if (!faces(x, y, s)) { pos++; continue; }
                        int start = pos;
                        while (pos < hi && faces(ax == 1 ? pos : line, ax == 1 ? line : pos, s)) pos++;
                        int end = pos; // exclusive
                        // Trim the corners.
                        if (IsCorner(faces, ax == 1 ? start : line, ax == 1 ? line : start, s)) start += 2;
                        if (IsCorner(faces, ax == 1 ? end - 1 : line, ax == 1 ? line : end - 1, s)) end -= 2;
                        for (int p = start; p < end;)
                        {
                            int width = end - p >= 2 ? 2 : 1;
                            float along = p + width / 2f;
                            float cx = ax == 1 ? along : line + 0.5f - dx * 0.5f;
                            float cz = ax == 1 ? line + 0.5f - dy * 0.5f : along;
                            string model = width == 1 ? "paris-facade-1-codex" : Pick(FACADES, FACADE_SHARE, Hash(p, line, 23 + s));
                            pieces.Add(new Piece { model = model, x = cx, z = cz, yaw = sides[s][2], sx = width, sz = 2 });
                            if (ax == 1) Cover(covered, index, block, p, line - (dy > 0 ? 1 : 0), width, 2);
                            else Cover(covered, index, block, line - (dx > 0 ? 1 : 0), p, 2, width);
                            p += width;
                        }
                    }
                }
            }

            // 3. Roofs on the block tiles no facade or corner covers, in pieces of up to 2 x 2.
            for (int y = lo; y < hi; y++)
                for (int x = lo; x < hi; x++)
                {
                    if (!block(x, y) || covered[index(x, y)]) continue;
                    int w = block(x + 1, y) && !covered[index(x + 1, y)] ? 2 : 1;
                    int h = block(x, y + 1) && !covered[index(x, y + 1)] && (w == 1 || (block(x + 1, y + 1) && !covered[index(x + 1, y + 1)])) ? 2 : 1;
                    Cover(covered, index, block, x, y, w, h);
                    pieces.Add(new Piece { model = "paris-roof-fill-codex", x = x + w / 2f, z = y + h / 2f, yaw = 0, sx = w, sz = h });
                }

            // 4. Quays: a land tile next to water gets a wall on that side; on two sides next to each other, a corner.
            for (int y = lo; y < hi; y++)
                for (int x = lo; x < hi; x++)
                {
                    char c = at(x, y);
                    if (c != CityLayout.STREET && c != CityLayout.OPEN) continue;
                    bool[] wet = new bool[4];
                    for (int s = 0; s < 4; s++) wet[s] = at(x + sides[s][0], y + sides[s][1]) == CityLayout.WATER;
                    for (int s = 0; s < 4; s++)
                    {
                        if (!wet[s]) continue;
                        int t = (s + 1) % 4;
                        if (wet[t]) pieces.Add(new Piece { model = "paris-quay-corner-codex", x = x + 0.5f, z = y + 0.5f, yaw = sides[s][2], sx = 1, sz = 1 });
                        else if (!wet[(s + 3) % 4])
                        {
                            bool steps = Hash(x, y, 31) < 0.06f;
                            pieces.Add(new Piece { model = steps ? "paris-quay-wall-steps-codex" : "paris-quay-wall-codex", x = x + 0.5f, z = y + 0.5f, yaw = sides[s][2], sx = 1, sz = 1 });
                        }
                    }
                }

            // 5. Bridges and landmarks on their rectangles (tile y grows with z).
            foreach (CityLayout.Box bridge in city.bridges)
            {
                if (!BRIDGES.TryGetValue(bridge.name, out string model)) continue;
                bool across = bridge.w > bridge.h; // a deck that runs along x: the model (length along z) turns a quarter
                pieces.Add(new Piece { model = model, x = bridge.x + bridge.w / 2f, z = bridge.y + bridge.h / 2f, yaw = across ? 90 : 0, sx = across ? bridge.h : bridge.w, sz = across ? bridge.w : bridge.h });
            }
            foreach (CityLayout.Box landmark in city.landmarks)
            {
                if (!LANDMARKS.TryGetValue(landmark.name, out string model)) continue;
                bool across = model == "paris-notre-dame-codex"; // made 6 x 9 with the front to +z; the front faces west
                pieces.Add(new Piece { model = model, x = landmark.x + landmark.w / 2f, z = landmark.y + landmark.h / 2f, yaw = across ? 270 : 0, sx = across ? landmark.h : landmark.w, sz = across ? landmark.w : landmark.h });
            }

            // 6. Street props, inside the map only, clear of the bases and crystal fields.
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    float px = x + 0.5f, pz = y + 0.5f;
                    if (Kept(keepClear, px, pz)) continue;
                    char c = at(x, y);
                    float r = Hash(x, y, 41);
                    bool besideBlock = false, besideStreet = false, besideWater = false;
                    int nearSide = 0;
                    for (int s = 0; s < 4; s++)
                    {
                        char o = at(x + sides[s][0], y + sides[s][1]);
                        if (o == CityLayout.BLOCK) { besideBlock = true; nearSide = s; }
                        if (o == CityLayout.STREET) besideStreet = true;
                        if (o == CityLayout.WATER) besideWater = true;
                    }
                    float yaw = 90f * Mathf.Floor(4f * Hash(x, y, 43));
                    if (c == CityLayout.OPEN && besideStreet && (x + y) % 3 == 0)
                    {
                        // Plane trees around the gardens and squares.
                        string tree = r < 0.6f ? "paris-plane-tree-codex" : r < 0.9f ? "paris-plane-tree-bare-codex" : "paris-plane-tree-fallen-codex";
                        pieces.Add(new Piece { model = tree, x = px, z = pz, yaw = yaw, sx = 1, sz = 1 });
                    }
                    else if (c == CityLayout.STREET && besideWater) { }
                    else if (c == CityLayout.STREET && !besideBlock && Distance2Water(at, x, y) && (x + y) % 3 == 0)
                    {
                        pieces.Add(new Piece { model = r < 0.75f ? "paris-plane-tree-codex" : "paris-plane-tree-bare-codex", x = px, z = pz, yaw = yaw, sx = 1, sz = 1 });
                    }
                    else if (c == CityLayout.STREET && besideBlock)
                    {
                        float side = sides[nearSide][2];
                        if (r < 0.03f) pieces.Add(new Piece { model = Pick(new[] { "paris-car-wreck-a-codex", "paris-car-wreck-b-codex", "paris-car-wreck-c-codex" }, new[] { 0.4f, 0.4f, 0.2f }, Hash(x, y, 47)), x = px, z = pz, yaw = side + 90f, sx = 1, sz = 1 });
                        else if (r < 0.07f) pieces.Add(new Piece { model = "paris-street-lamp-codex", x = px, z = pz, yaw = side, sx = 1, sz = 1 });
                        else if (r < 0.085f) pieces.Add(new Piece { model = "paris-rubble-pile-codex", x = px, z = pz, yaw = yaw, sx = 1, sz = 1 });
                    }
                    else if (c == CityLayout.OPEN && r < 0.012f)
                    {
                        pieces.Add(new Piece { model = Pick(new[] { "paris-bench-codex", "paris-kiosk-codex", "paris-sandbags-codex", "paris-barricade-codex" }, new[] { 0.35f, 0.2f, 0.25f, 0.2f }, Hash(x, y, 53)), x = px, z = pz, yaw = yaw, sx = 1, sz = 1 });
                    }
                }
            // Sandbags at both ends of every bridge.
            foreach (CityLayout.Box bridge in city.bridges)
            {
                bool across = bridge.w > bridge.h;
                for (int e = 0; e < 2; e++)
                {
                    float ex = across ? (e == 0 ? bridge.x - 0.5f : bridge.x + bridge.w + 0.5f) : bridge.x - 1f;
                    float ez = across ? bridge.y - 1f : (e == 0 ? bridge.y - 0.5f : bridge.y + bridge.h + 0.5f);
                    pieces.Add(new Piece { model = "paris-sandbags-codex", x = ex, z = ez, yaw = across ? 90 : 0, sx = 1, sz = 1 });
                }
            }
            return pieces;
        }

        private static bool IsCorner(Func<int, int, int, bool> faces, int x, int y, int s)
        {
            return faces(x, y, (s + 1) % 4) || faces(x, y, (s + 3) % 4);
        }

        private static void Cover(bool[] covered, Func<int, int, int> index, Func<int, int, bool> block, int x, int y, int w, int h)
        {
            for (int ty = y; ty < y + h; ty++)
                for (int tx = x; tx < x + w; tx++)
                    if (block(tx, ty)) covered[index(tx, ty)] = true;
        }

        /// A street two tiles from the river: the quay road, where the trees go.
        private static bool Distance2Water(Func<int, int, char> at, int x, int y)
        {
            return at(x, y + 2) == CityLayout.WATER || at(x, y - 2) == CityLayout.WATER || at(x + 2, y) == CityLayout.WATER || at(x - 2, y) == CityLayout.WATER;
        }

        private static bool Kept(List<Vector3> keepClear, float x, float z)
        {
            if (keepClear == null) return false;
            foreach (Vector3 k in keepClear) if ((x - k.x) * (x - k.x) + (z - k.y) * (z - k.y) < k.z * k.z) return true;
            return false;
        }

        /// The class of a tile, also past the edge: the river runs straight out, and the land repeats the map's
        /// block grid (13 x 11 tiles, blocks of 10 x 8, as tools/make-paris.mjs draws it).
        public static char Class(CityLayout city, int x, int y)
        {
            int n = city.size;
            if (x >= 0 && y >= 0 && x < n && y < n) return city.At(x, y);
            char edge = city.At(Mathf.Clamp(x, 0, n - 1), Mathf.Clamp(y, 0, n - 1));
            if (edge == CityLayout.WATER) return CityLayout.WATER;
            int mx = ((x % 13) + 13) % 13, my = ((y % 11) + 11) % 11;
            return mx < 10 && my < 8 ? CityLayout.BLOCK : CityLayout.STREET;
        }

        private static string Pick(string[] models, float[] shares, float r)
        {
            for (int i = 0; i < models.Length; i++)
            {
                if (r < shares[i]) return models[i];
                r -= shares[i];
            }
            return models[models.Length - 1];
        }

        /// A value in [0, 1) from integers.
        public static float Hash(int x, int y, int salt)
        {
            uint h = (uint)(x * 374761393 + y * 668265263 + salt * 2147483647);
            h = (h ^ (h >> 13)) * 1274126177u;
            h ^= h >> 16;
            return (h & 0xffffff) / 16777216f;
        }

        // ---- drawing

        private static float StreetHeight(MapShape shape)
        {
            for (int y = 0; y < shape.height; y++)
                for (int x = 0; x < shape.width; x++)
                    if (shape.city.At(x, y) == CityLayout.STREET) return (float)shape.ground.HeightAt(x + 0.5, y + 0.5);
            return 0f;
        }

        private GameObject Prefab(string model)
        {
            if (!prefabs.TryGetValue(model, out GameObject prefab))
            {
                prefab = Resources.Load<GameObject>(RESOURCES + model);
                prefabs[model] = prefab;
            }
            return prefab;
        }

        /// The box that stands for a missing model; null for the small props (nothing shows until the art is in).
        private GameObject Box(string model)
        {
            Color colour;
            if (model.StartsWith("paris-facade") || model.StartsWith("paris-corner") || model == "paris-roof-fill-codex") colour = new Color(0.82f, 0.78f, 0.68f);
            else if (model.StartsWith("paris-bridge")) colour = new Color(0.72f, 0.67f, 0.58f);
            else if (LANDMARKS.ContainsValue(model)) colour = new Color(0.9f, 0.86f, 0.74f);
            else return null;
            if (boxMesh == null)
            {
                GameObject cube = GameObject.CreatePrimitive(PrimitiveType.Cube);
                boxMesh = cube.GetComponent<MeshFilter>().sharedMesh;
                UnityEngine.Object.Destroy(cube);
            }
            if (!boxMaterials.TryGetValue(model, out Material material))
            {
                material = new Material(Shader.Find(LookMaterials.LIT)) { name = "City box " + model };
                material.SetColor("_BaseColor", colour);
                boxMaterials[model] = material;
            }
            GameObject box = new GameObject(model);
            box.AddComponent<MeshFilter>().sharedMesh = boxMesh;
            box.AddComponent<MeshRenderer>().sharedMaterial = material;
            return box;
        }

        private static float BoxHeight(string model)
        {
            switch (model)
            {
                case "paris-eiffel-tower-codex": return 13f;
                case "paris-invalides-dome-codex": return 7f;
                case "paris-concorde-obelisk-codex": return 6f;
                case "paris-notre-dame-codex": return 4f;
                case "paris-arc-de-triomphe-codex": return 3.6f;
                case "paris-facade-2-ruin-codex": return 0.8f;
                default: return model.StartsWith("paris-bridge") ? 0.4f : 2.3f;
            }
        }

        private static float BoxBase(string model)
        {
            return model.StartsWith("paris-bridge") ? -0.4f : 0f;
        }
    }
}
