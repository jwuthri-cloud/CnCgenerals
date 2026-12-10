// Trees and rocks, made in code (no model files). Rocks and trees on the land tiles that ground units cannot enter
// (MapRender.passable = 0, above the water level: the slopes), and a forest band along the map edges that thins
// toward the middle and keeps clear of the start bases and the crystal fields. The look only: the same map gives the
// same props (a hash of the tile).
using System;
using System.Collections.Generic;
using Rts.Play;
using UnityEngine;
using UnityEngine.Rendering;

namespace Rts.Game
{
    public sealed class PropsView
    {
        // The materials, one sub-mesh each.
        private const int TRUNK = 0, LEAF_DARK = 1, LEAF_LIGHT = 2, LEAF_AUTUMN = 3, LEAF_RED = 4, ROCK = 5, ROCK_DARK = 6, PARTS = 7;
        private static readonly Color[] COLOURS =
        {
            new Color(0.32f, 0.22f, 0.14f), new Color(0.16f, 0.32f, 0.13f), new Color(0.32f, 0.47f, 0.18f),
            new Color(0.62f, 0.45f, 0.16f), new Color(0.5f, 0.2f, 0.1f), new Color(0.52f, 0.5f, 0.46f), new Color(0.36f, 0.34f, 0.31f),
        };

        /// Props are grouped in square chunks of tiles; a chunk shows once one of its tiles is explored.
        private const int CHUNK = 4;

        private readonly GameObject root;
        private readonly Material[] materials = new Material[PARTS];
        private readonly List<Chunk> chunks = new List<Chunk>();
        private readonly Dictionary<int, Chunk> chunkOf = new Dictionary<int, Chunk>();
        private readonly int mapWidth;
        private Chunk current;
        private bool disposed;

        private sealed class Chunk
        {
            public int tileX, tileY;
            public readonly List<Vector3>[] verts = new List<Vector3>[PARTS];
            public readonly List<Vector3>[] norms = new List<Vector3>[PARTS];
            public GameObject gameObject;
            public Mesh mesh;
            public bool shown = true;
        }

        public int count { get; private set; }

        /// Forest band: tiles from the map edge.
        private const int EDGE_BAND = 7;
        /// No edge tree this close to a structure of the first frame (tiles) or to a crystal field.
        private const float CLEAR_OF_BASE = 13f;
        private const float CLEAR_OF_RESOURCE = 4f;

        private readonly List<Vector2> keepClear = new List<Vector2>();
        private readonly List<float> keepClearRadius = new List<float>();

        /// `start`: the latest snapshot (every structure of every player, seen or not); `units`: the match's unit types.
        public PropsView(Transform parent, MapRender map, Heightfield ground, Snapshot start, Rts.Sim.UnitTypeDef[] units, Rts.Run.FeedResources resources)
        {
            if (parent == null || map == null || ground == null) throw new InvalidOperationException("PropsView needs a parent, the map and the heightfield.");
            if (start != null && units != null)
            {
                for (int row = 0; row < start.count; row++)
                {
                    int type = start.typeIndex[row];
                    if (type < 0 || type >= units.Length || units[type].structure == null) continue;
                    keepClear.Add(new Vector2(start.x[row] / (float)Rts.Sim.ConstantsModule.FP_ONE, start.y[row] / (float)Rts.Sim.ConstantsModule.FP_ONE));
                    keepClearRadius.Add(CLEAR_OF_BASE);
                }
            }
            if (resources != null)
            {
                for (int i = 0; i < resources.count; i++) { keepClear.Add(new Vector2((float)resources.x[i], (float)resources.z[i])); keepClearRadius.Add(CLEAR_OF_RESOURCE); }
            }
            mapWidth = map.width;
            try
            {
                Place(map, ground);
                for (int p = 0; p < PARTS; p++)
                {
                    materials[p] = LookMaterials.Make(LookMaterials.PROP);
                    materials[p].SetColor("_BaseColor", COLOURS[p]);
                }
                root = new GameObject("Props");
                root.transform.SetParent(parent, false);
                foreach (Chunk chunk in chunks) Build(chunk);
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            foreach (Chunk chunk in chunks) WorldViewParts.DestroyIfAlive(chunk.mesh);
            WorldViewParts.DestroyIfAlive(root);
            for (int p = 0; p < PARTS; p++) WorldViewParts.DestroyIfAlive(materials[p]);
        }

        /// Shows the chunks that have an explored tile; with no viewer (a watched match) every chunk shows.
        public void Apply(Sight sight)
        {
            if (disposed) return;
            bool all = sight == null || !sight.viewer.HasValue;
            foreach (Chunk chunk in chunks)
            {
                bool show = all || Explored(sight, chunk);
                if (show == chunk.shown) continue;
                chunk.shown = show;
                chunk.gameObject.SetActive(show);
            }
        }

        private bool Explored(Sight sight, Chunk chunk)
        {
            int height = sight.tiles.Length / mapWidth;
            for (int y = chunk.tileY; y < Math.Min(height, chunk.tileY + CHUNK); y++)
            {
                for (int x = chunk.tileX; x < Math.Min(mapWidth, chunk.tileX + CHUNK); x++)
                {
                    if (sight.tiles[y * mapWidth + x] != TypesModule.VISION_UNSEEN) return true;
                }
            }
            return false;
        }

        private void Build(Chunk chunk)
        {
            Mesh mesh = new Mesh();
            mesh.indexFormat = IndexFormat.UInt32;
            List<Vector3> allV = new List<Vector3>();
            List<Vector3> allN = new List<Vector3>();
            int[][] indices = new int[PARTS][];
            for (int p = 0; p < PARTS; p++)
            {
                indices[p] = new int[chunk.verts[p].Count];
                for (int i = 0; i < chunk.verts[p].Count; i++) indices[p][i] = allV.Count + i;
                allV.AddRange(chunk.verts[p]);
                allN.AddRange(chunk.norms[p]);
            }
            mesh.vertices = allV.ToArray();
            mesh.normals = allN.ToArray();
            mesh.subMeshCount = PARTS;
            for (int p = 0; p < PARTS; p++) mesh.SetIndices(indices[p], 0, indices[p].Length, MeshTopology.Triangles, p, true, 0);
            chunk.mesh = mesh;
            chunk.gameObject = new GameObject("Props " + chunk.tileX + "," + chunk.tileY);
            chunk.gameObject.transform.SetParent(root.transform, false);
            chunk.gameObject.AddComponent<MeshFilter>().sharedMesh = mesh;
            MeshRenderer renderer = chunk.gameObject.AddComponent<MeshRenderer>();
            renderer.sharedMaterials = materials;
            renderer.shadowCastingMode = ShadowCastingMode.On;
            renderer.receiveShadows = true;
        }

        /// The chunk of a tile, made when first used.
        private void Use(int tx, int ty)
        {
            int cx = tx / CHUNK, cy = ty / CHUNK;
            int key = cy * 4096 + cx;
            if (!chunkOf.TryGetValue(key, out current))
            {
                current = new Chunk { tileX = cx * CHUNK, tileY = cy * CHUNK };
                for (int p = 0; p < PARTS; p++)
                {
                    current.verts[p] = new List<Vector3>();
                    current.norms[p] = new List<Vector3>();
                }
                chunkOf[key] = current;
                chunks.Add(current);
            }
        }

        private void Place(MapRender map, Heightfield ground)
        {
            for (int ty = 0; ty < map.height; ty++)
            {
                for (int tx = 0; tx < map.width; tx++)
                {
                    int t = ty * map.width + tx;
                    if (map.heights[t] < map.waterLevel) continue;
                    Use(tx, ty);
                    if (map.passable[t] != 0)
                    {
                        EdgeTree(map, ground, tx, ty);
                        continue;
                    }
                    // A tile next to water stays clear: it is the shore.
                    float h0 = Hash(tx, ty, 0);
                    float rock = map.blend[4 * t + 2] / 255f;
                    float grass = map.blend[4 * t] / 255f;
                    float x = tx + 0.2f + 0.6f * Hash(tx, ty, 1);
                    float z = ty + 0.2f + 0.6f * Hash(tx, ty, 2);
                    float y = (float)ground.HeightAt(x, z);
                    Vector3 at = new Vector3(x, y, z);
                    if (rock > 0.45f)
                    {
                        if (h0 < 0.45f) Rock(at, 0.4f + 0.9f * Hash(tx, ty, 3), tx, ty);
                    }
                    else if (h0 < 0.55f + 0.3f * grass)
                    {
                        Tree(at, 1.6f + 1.6f * Hash(tx, ty, 4), tx, ty);
                        // A second, smaller tree in the same tile on dense ground.
                        if (Hash(tx, ty, 9) < 0.35f)
                        {
                            float x2 = tx + 0.15f + 0.7f * Hash(tx, ty, 10);
                            float z2 = ty + 0.15f + 0.7f * Hash(tx, ty, 11);
                            Tree(new Vector3(x2, (float)ground.HeightAt(x2, z2), z2), 1.1f + 1.1f * Hash(tx, ty, 12), tx + 977, ty);
                        }
                    }
                    else if (h0 < 0.9f)
                    {
                        Rock(at, 0.25f + 0.4f * Hash(tx, ty, 3), tx, ty);
                    }
                }
            }
        }

        private void EdgeTree(MapRender map, Heightfield ground, int tx, int ty)
        {
            int edge = Math.Min(Math.Min(tx, ty), Math.Min(map.width - 1 - tx, map.height - 1 - ty));
            if (edge >= EDGE_BAND) return;
            float chance = 0.85f * (EDGE_BAND - edge) / EDGE_BAND;
            if (Hash(tx, ty, 20) >= chance) return;
            Vector2 centre = new Vector2(tx + 0.5f, ty + 0.5f);
            for (int i = 0; i < keepClear.Count; i++)
            {
                if ((keepClear[i] - centre).magnitude < keepClearRadius[i]) return;
            }
            float x = tx + 0.2f + 0.6f * Hash(tx, ty, 21);
            float z = ty + 0.2f + 0.6f * Hash(tx, ty, 22);
            Tree(new Vector3(x, (float)ground.HeightAt(x, z), z), 1.5f + 1.8f * Hash(tx, ty, 23), tx + 4099, ty);
        }

        private void Tree(Vector3 at, float height, int tx, int ty)
        {
            count++;
            float pick = Hash(tx, ty, 5);
            float trunkRadius = 0.07f * height;
            Prism(TRUNK, at, trunkRadius, height * 0.45f, 5, Hash(tx, ty, 6) * 6.28f);
            if (pick < 0.45f)
            {
                // A pine: three stacked cones.
                int leaf = Hash(tx, ty, 7) < 0.5f ? LEAF_DARK : LEAF_LIGHT;
                float r = 0.34f * height;
                for (int k = 0; k < 3; k++)
                {
                    float baseY = height * (0.28f + 0.2f * k);
                    Cone(leaf, at + Vector3.up * baseY, r * (1f - 0.24f * k), height * 0.42f, 7, Hash(tx, ty, 13 + k) * 6.28f);
                }
            }
            else
            {
                // A leafy tree: one or two lumpy blobs; some in autumn colours.
                float c = Hash(tx, ty, 7);
                int leaf = c < 0.5f ? LEAF_LIGHT : c < 0.85f ? LEAF_DARK : c < 0.96f ? LEAF_AUTUMN : LEAF_RED;
                float r = 0.27f * height;
                Blob(leaf, at + Vector3.up * (height * 0.62f), new Vector3(r, r * 0.85f, r), tx, ty, 0);
                if (Hash(tx, ty, 8) < 0.5f)
                {
                    Vector3 side = new Vector3(Hash(tx, ty, 14) - 0.5f, 0, Hash(tx, ty, 15) - 0.5f) * r;
                    Blob(leaf, at + side + Vector3.up * (height * 0.82f), new Vector3(r, r, r) * 0.65f, tx, ty, 1);
                }
            }
        }

        private void Rock(Vector3 at, float size, int tx, int ty)
        {
            count++;
            int part = Hash(tx, ty, 16) < 0.5f ? ROCK : ROCK_DARK;
            Blob(part, at + Vector3.up * (size * 0.15f), new Vector3(size, size * (0.45f + 0.3f * Hash(tx, ty, 17)), size * (0.7f + 0.4f * Hash(tx, ty, 18))), tx, ty, 2);
        }

        // ---- shapes, flat shaded: three vertices per triangle

        private void Triangle(int part, Vector3 a, Vector3 b, Vector3 c)
        {
            Vector3 n = Vector3.Cross(b - a, c - a).normalized;
            current.verts[part].Add(a); current.verts[part].Add(b); current.verts[part].Add(c);
            current.norms[part].Add(n); current.norms[part].Add(n); current.norms[part].Add(n);
        }

        private void Prism(int part, Vector3 at, float radius, float height, int sides, float turn)
        {
            for (int i = 0; i < sides; i++)
            {
                Vector3 a = Ring(at, radius, turn + i * 6.2832f / sides);
                Vector3 b = Ring(at, radius, turn + (i + 1) * 6.2832f / sides);
                Vector3 up = Vector3.up * height;
                // Clockwise seen from outside: Unity's front faces.
                Triangle(part, a, a + up, b + up);
                Triangle(part, a, b + up, b);
            }
        }

        private void Cone(int part, Vector3 at, float radius, float height, int sides, float turn)
        {
            Vector3 tip = at + Vector3.up * height;
            for (int i = 0; i < sides; i++)
            {
                Vector3 a = Ring(at, radius, turn + i * 6.2832f / sides);
                Vector3 b = Ring(at, radius, turn + (i + 1) * 6.2832f / sides);
                Triangle(part, a, tip, b);
                Triangle(part, a, b, at);
            }
        }

        private static Vector3 Ring(Vector3 centre, float radius, float angle)
        {
            return centre + new Vector3((float)Math.Cos(angle) * radius, 0, (float)Math.Sin(angle) * radius);
        }

        /// An octahedron split once (32 faces), its corners moved by the hash: a low-poly lump.
        private void Blob(int part, Vector3 centre, Vector3 radius, int tx, int ty, int salt)
        {
            Vector3[] o = { Vector3.right, Vector3.up, Vector3.forward, Vector3.left, Vector3.down, Vector3.back };
            int[,] faces = { { 0, 1, 2 }, { 2, 1, 3 }, { 3, 1, 5 }, { 5, 1, 0 }, { 0, 2, 4 }, { 2, 3, 4 }, { 3, 5, 4 }, { 5, 0, 4 } };
            for (int f = 0; f < 8; f++)
            {
                Vector3 a = o[faces[f, 0]], b = o[faces[f, 1]], c = o[faces[f, 2]];
                Vector3 ab = (a + b).normalized, bc = (b + c).normalized, ca = (c + a).normalized;
                Vector3[] tri = { a, ab, ca, ab, b, bc, ca, bc, c, ab, bc, ca };
                for (int k = 0; k < 12; k += 3)
                {
                    // The faces above are clockwise seen from outside (Cross(b - a, c - a) points out): Unity's front.
                    Triangle(part, Lump(tri[k], centre, radius, tx, ty, salt), Lump(tri[k + 1], centre, radius, tx, ty, salt), Lump(tri[k + 2], centre, radius, tx, ty, salt));
                }
            }
        }

        private static Vector3 Lump(Vector3 dir, Vector3 centre, Vector3 radius, int tx, int ty, int salt)
        {
            // The same direction gets the same push, so shared corners stay shared and the lump has no cracks.
            int key = (int)Math.Round(dir.x * 7) * 131 + (int)Math.Round(dir.y * 7) * 17 + (int)Math.Round(dir.z * 7);
            float push = 0.8f + 0.4f * Hash(tx * 31 + key, ty * 17 + salt, 40);
            return centre + Vector3.Scale(dir * push, radius);
        }

        /// A number in [0, 1) from a tile and a salt.
        private static float Hash(int x, int y, int salt)
        {
            unchecked
            {
                uint h = (uint)x * 374761393u + (uint)y * 668265263u + (uint)salt * 2246822519u;
                h = (h ^ (h >> 13)) * 1274126177u;
                h ^= h >> 16;
                return (h & 0xFFFFFF) / 16777216f;
            }
        }
    }
}
