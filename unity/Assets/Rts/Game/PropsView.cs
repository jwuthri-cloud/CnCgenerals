// The dressing of the map, made in code (no model files) and placed by rule from MapShape, never by hand:
// woods and crags on the ridges (the land units cannot enter), a forest band at the map edge, deep woods on the land
// past the edge, lone bushes and stones on open ground, ruined walls near the roads, burnt wrecks by the roadside and
// in craters, and fences along the main road. Everything keeps clear of the roads, the start bases and the crystal
// fields. The same map gives the same dressing (a hash, no random source).
//
// Drawing: each kind of prop is one small mesh, drawn with Graphics.RenderMeshInstanced (GPU instancing) in regions
// of REGION x REGION world units, so Unity culls the regions out of view. Props inside the map show once their tile
// is explored (chunks of CHUNK tiles); props past the edge always show.
using System;
using System.Collections.Generic;
using Rts.Play;
using UnityEngine;
using UnityEngine.Rendering;

namespace Rts.Game
{
    public sealed class PropsView
    {
        // The materials.
        private const int TRUNK = 0, LEAF_DARK = 1, LEAF_LIGHT = 2, LEAF_AUTUMN = 3, LEAF_OLIVE = 4, ROCK = 5, ROCK_DARK = 6,
                          STONE = 7, BURNT = 8, RUST = 9, WOOD = 10, DEADWOOD = 11, MATERIALS = 12;
        private static readonly Color[] COLOURS =
        {
            new Color(0.3f, 0.21f, 0.14f), new Color(0.13f, 0.27f, 0.12f), new Color(0.27f, 0.42f, 0.16f),
            new Color(0.58f, 0.42f, 0.15f), new Color(0.3f, 0.34f, 0.15f), new Color(0.5f, 0.48f, 0.44f), new Color(0.33f, 0.31f, 0.29f),
            new Color(0.62f, 0.58f, 0.5f), new Color(0.11f, 0.1f, 0.09f), new Color(0.27f, 0.17f, 0.11f), new Color(0.42f, 0.32f, 0.2f),
            new Color(0.4f, 0.37f, 0.33f),
        };

        // The kinds of prop (one mesh each).
        private const int PINE_DARK = 0, PINE_LIGHT = 1, LEAFY_LIGHT = 2, LEAFY_DARK = 3, LEAFY_AUTUMN = 4, DEAD_TREE = 5,
                          BUSH = 6, ROCK_BIG = 7, ROCK_FLAT = 8, WALL = 9, WALL_CORNER = 10, WRECK = 11, FENCE = 12,
                          LOG = 13, KINDS = 14;

        private const int CHUNK = 8;
        private const int REGION = 64;
        /// Lit shaders send two matrices per instance: at most 511 instances per draw.
        private const int BATCH = 511;

        private readonly MapShape shape;
        private readonly Material[] materials = new Material[MATERIALS];
        /// The same colours, darker: props past the map edge sit in the same dim haze as the skirt ground.
        private readonly Material[] dimMaterials = new Material[MATERIALS];
        private readonly Mesh[] meshes = new Mesh[KINDS];
        private readonly int[][] kindMaterials = new int[KINDS][];
        private readonly Dictionary<int, Region> regionOf = new Dictionary<int, Region>();
        private readonly List<Region> regions = new List<Region>();
        private readonly int chunkColumns, chunkRows;
        private readonly bool[] chunkShown;
        private bool dirty = true;
        private bool disposed;

        private sealed class Region
        {
            public Bounds bounds;
            public bool dim;
            /// Per kind: the instances and their fog chunk (-1: always shown).
            public readonly List<Matrix4x4>[] all = new List<Matrix4x4>[KINDS];
            public readonly List<int>[] chunk = new List<int>[KINDS];
            public readonly List<Matrix4x4>[] shown = new List<Matrix4x4>[KINDS];
        }

        public int count { get; private set; }

        public PropsView(Transform parent, MapShape shape)
        {
            if (shape == null) throw new InvalidOperationException("PropsView needs the map shape.");
            this.shape = shape;
            chunkColumns = (shape.width + CHUNK - 1) / CHUNK;
            chunkRows = (shape.height + CHUNK - 1) / CHUNK;
            chunkShown = new bool[chunkColumns * chunkRows];
            for (int i = 0; i < chunkShown.Length; i++) chunkShown[i] = true;
            try
            {
                for (int m = 0; m < MATERIALS; m++)
                {
                    materials[m] = LookMaterials.Make(LookMaterials.PROP);
                    materials[m].SetColor("_BaseColor", COLOURS[m]);
                    materials[m].enableInstancing = true;
                    dimMaterials[m] = LookMaterials.Make(LookMaterials.PROP);
                    dimMaterials[m].SetColor("_BaseColor", COLOURS[m] * 0.62f);
                    dimMaterials[m].enableInstancing = true;
                }
                BuildMeshes();
                PlaceRidges();
                PlaceOpenGround();
                PlaceRuins();
                PlaceRoadside();
                PlaceSkirt();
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
            for (int k = 0; k < KINDS; k++) WorldViewParts.DestroyIfAlive(meshes[k]);
            for (int m = 0; m < MATERIALS; m++) { WorldViewParts.DestroyIfAlive(materials[m]); WorldViewParts.DestroyIfAlive(dimMaterials[m]); }
        }

        /// Called once per frame: updates which chunks show (with no viewer, a watched match, all show) and draws.
        public void Apply(Sight sight)
        {
            if (disposed) return;
            bool all = sight == null || !sight.viewer.HasValue;
            for (int cy = 0; cy < chunkRows; cy++)
            {
                for (int cx = 0; cx < chunkColumns; cx++)
                {
                    bool show = all || Explored(sight, cx * CHUNK, cy * CHUNK);
                    int c = cy * chunkColumns + cx;
                    if (show == chunkShown[c]) continue;
                    chunkShown[c] = show;
                    dirty = true;
                }
            }
            if (dirty) Refresh();
            Draw();
        }

        private bool Explored(Sight sight, int x0, int y0)
        {
            int height = sight.tiles.Length / shape.width;
            for (int y = y0; y < Math.Min(height, y0 + CHUNK); y++)
                for (int x = x0; x < Math.Min(shape.width, x0 + CHUNK); x++)
                    if (sight.tiles[y * shape.width + x] != TypesModule.VISION_UNSEEN) return true;
            return false;
        }

        private void Refresh()
        {
            dirty = false;
            foreach (Region region in regions)
            {
                for (int k = 0; k < KINDS; k++)
                {
                    List<Matrix4x4> shown = region.shown[k];
                    shown.Clear();
                    for (int i = 0; i < region.all[k].Count; i++)
                    {
                        int c = region.chunk[k][i];
                        if (c < 0 || chunkShown[c]) shown.Add(region.all[k][i]);
                    }
                }
            }
        }

        private void Draw()
        {
            foreach (Region region in regions)
            {
                for (int k = 0; k < KINDS; k++)
                {
                    List<Matrix4x4> shown = region.shown[k];
                    if (shown.Count == 0) continue;
                    int[] parts = kindMaterials[k];
                    for (int sub = 0; sub < parts.Length; sub++)
                    {
                        RenderParams rp = new RenderParams((region.dim ? dimMaterials : materials)[parts[sub]]);
                        rp.worldBounds = region.bounds;
                        // Props past the edge cast no shadow: they are far and dim, and shadows are the dearest part.
                        rp.shadowCastingMode = region.dim ? ShadowCastingMode.Off : ShadowCastingMode.On;
                        rp.receiveShadows = true;
                        rp.layer = 0;
                        for (int start = 0; start < shown.Count; start += BATCH)
                        {
                            Graphics.RenderMeshInstanced(rp, meshes[k], sub, shown, Math.Min(BATCH, shown.Count - start), start);
                        }
                    }
                }
            }
        }

        // ---- placement

        private void Add(int kind, float x, float z, float yawDegrees, Vector3 scale, float sink)
        {
            float y = shape.Height(x, z) - sink;
            int rx = Mathf.FloorToInt((x + MapShape.SKIRT) / REGION), rz = Mathf.FloorToInt((z + MapShape.SKIRT) / REGION);
            bool outside = x < 0 || z < 0 || x >= shape.width || z >= shape.height;
            int key = (rz * 1024 + rx) * 2 + (outside ? 1 : 0);
            if (!regionOf.TryGetValue(key, out Region region))
            {
                region = new Region { dim = outside };
                float x0 = rx * REGION - MapShape.SKIRT, z0 = rz * REGION - MapShape.SKIRT;
                region.bounds = new Bounds(new Vector3(x0 + REGION / 2f, 20f, z0 + REGION / 2f), new Vector3(REGION + 8f, 70f, REGION + 8f));
                for (int k = 0; k < KINDS; k++)
                {
                    region.all[k] = new List<Matrix4x4>();
                    region.chunk[k] = new List<int>();
                    region.shown[k] = new List<Matrix4x4>();
                }
                regionOf[key] = region;
                regions.Add(region);
            }
            int chunk = -1;
            if (!outside) chunk = ((int)z / CHUNK) * chunkColumns + (int)x / CHUNK;
            region.all[kind].Add(Matrix4x4.TRS(new Vector3(x, y, z), Quaternion.Euler(0, yawDegrees, 0), scale));
            region.chunk[kind].Add(chunk);
            count++;
        }

        private void Tree(float x, float z, float size, int seed, bool pinesOnly)
        {
            float pick = H(seed, 1);
            int kind;
            if (pinesOnly || pick < 0.42f) kind = H(seed, 2) < 0.55f ? PINE_DARK : PINE_LIGHT;
            else if (pick < 0.97f) { float c = H(seed, 3); kind = c < 0.45f ? LEAFY_LIGHT : c < 0.85f ? LEAFY_DARK : LEAFY_AUTUMN; }
            else kind = DEAD_TREE;
            float wide = size * (0.85f + 0.3f * H(seed, 4));
            Add(kind, x, z, 360f * H(seed, 5), new Vector3(wide, size, wide), 0.05f);
        }

        /// The ridges: pines and crags on their slopes, bare rock on the crests.
        private void PlaceRidges()
        {
            for (int ty = 0; ty < shape.height; ty++)
            {
                for (int tx = 0; tx < shape.width; tx++)
                {
                    if (!shape.Ridge(tx, ty)) continue;
                    int seed = ty * 4096 + tx;
                    float x = tx + 0.15f + 0.7f * H(seed, 10), z = ty + 0.15f + 0.7f * H(seed, 11);
                    float crest = shape.LiftAt(x, z);
                    float rock = shape.map.blend[4 * (ty * shape.width + tx) + 2] / 255f;
                    if (H(seed, 12) < 0.3f + 0.25f * Math.Min(1f, crest / 2f) || rock > 0.6f && H(seed, 13) < 0.5f)
                    {
                        float s = 0.5f + 1.1f * H(seed, 14);
                        Add(H(seed, 15) < 0.6f ? ROCK_BIG : ROCK_FLAT, x, z, 360f * H(seed, 16), new Vector3(s, s * (0.7f + 0.6f * H(seed, 17)), s * (0.8f + 0.4f * H(seed, 18))), 0.15f * s);
                    }
                    if (crest < 2.6f && H(seed, 19) < 0.62f)
                    {
                        float x2 = tx + 0.1f + 0.8f * H(seed, 20), z2 = ty + 0.1f + 0.8f * H(seed, 21);
                        Tree(x2, z2, 1.6f + 1.8f * H(seed, 22), seed, H(seed, 23) < 0.6f);
                    }
                }
            }
        }

        /// The open land: the forest band at the edge, and here and there a bush, a stone or a fallen log.
        private void PlaceOpenGround()
        {
            const int EDGE_BAND = 7;
            for (int ty = 0; ty < shape.height; ty++)
            {
                for (int tx = 0; tx < shape.width; tx++)
                {
                    if (!shape.Passable(tx, ty)) continue;
                    int seed = 77777 + ty * 4096 + tx;
                    float x = tx + 0.15f + 0.7f * H(seed, 1), z = ty + 0.15f + 0.7f * H(seed, 2);
                    if (shape.roadDistance[ty * shape.width + tx] < 2.6f || !shape.Clear(x, z, 0.5f)) continue;
                    if (shape.Height(x, z) < shape.waterY + 0.35f) continue;
                    int edge = Math.Min(Math.Min(tx, ty), Math.Min(shape.width - 1 - tx, shape.height - 1 - ty));
                    if (edge < EDGE_BAND)
                    {
                        float chance = 0.9f * (EDGE_BAND - edge) / EDGE_BAND * (0.6f + 0.6f * MapShape.Fbm(tx * 0.15f, ty * 0.15f, 2));
                        if (H(seed, 3) < chance) { Tree(x, z, 1.5f + 1.9f * H(seed, 4), seed, false); continue; }
                    }
                    float grass = shape.map.blend[4 * (ty * shape.width + tx)] / 255f;
                    // Clumps: a slow noise decides where the scrub grows.
                    float clump = MapShape.Smooth(0.55f, 0.8f, MapShape.Fbm(tx * 0.09f + 40f, ty * 0.09f, 3));
                    float r = H(seed, 5);
                    if (r < 0.06f * grass * (0.25f + clump))
                    {
                        float s = 0.45f + 0.5f * H(seed, 6);
                        Add(BUSH, x, z, 360f * H(seed, 7), new Vector3(s, s * (0.7f + 0.4f * H(seed, 8)), s), 0.05f);
                    }
                    else if (r < 0.06f * grass * (0.25f + clump) + 0.006f)
                    {
                        float s = 0.25f + 0.35f * H(seed, 9);
                        Add(ROCK_FLAT, x, z, 360f * H(seed, 10), new Vector3(s, s * 0.6f, s), 0.05f);
                    }
                    else if (r > 0.9985f)
                    {
                        Add(LOG, x, z, 360f * H(seed, 11), Vector3.one * (0.8f + 0.5f * H(seed, 12)), 0.05f);
                    }
                }
            }
        }

        /// Old farm and village ruins: low broken walls on a rectangle, near a road, on flat open ground.
        private void PlaceRuins()
        {
            int wanted = Math.Max(3, shape.width * shape.height / 3000);
            int made = 0;
            for (int tries = 0; tries < 4000 && made < wanted; tries++)
            {
                float x = 6 + (shape.width - 12) * H(tries, 31), z = 6 + (shape.height - 12) * H(tries, 32);
                int tx = (int)x, tz = (int)z;
                float road = shape.roadDistance[tz * shape.width + tx];
                if (!shape.Passable(tx, tz) || road < 4f || road > 14f || !shape.Clear(x, z, 5f) || shape.NearBlocked(tx, tz, 4)) continue;
                if (Craters(x, z, 4f)) continue;
                float yaw = 90f * Mathf.Floor(4 * H(tries, 33)) + 20f * (H(tries, 34) - 0.5f);
                float w = 3.5f + 2.5f * H(tries, 35), d = 2.8f + 2f * H(tries, 36);
                Quaternion turn = Quaternion.Euler(0, yaw, 0);
                // Walls along the four sides in 1.4-unit segments, some missing, of broken heights.
                for (int side = 0; side < 4; side++)
                {
                    float length = side % 2 == 0 ? w : d;
                    int segments = Mathf.Max(1, Mathf.RoundToInt(length / 1.4f));
                    for (int i = 0; i < segments; i++)
                    {
                        int seed = tries * 97 + side * 13 + i;
                        if (H(seed, 40) < 0.3f) continue;
                        float along = (i + 0.5f) / segments - 0.5f;
                        Vector3 local = side == 0 ? new Vector3(along * w, 0, -d / 2) : side == 1 ? new Vector3(w / 2, 0, along * d)
                                      : side == 2 ? new Vector3(-along * w, 0, d / 2) : new Vector3(-w / 2, 0, -along * d);
                        Vector3 at = turn * local;
                        float h = 0.35f + 0.75f * H(seed, 41);
                        Add(WALL, x + at.x, z + at.z, yaw + (side % 2 == 0 ? 0 : 90), new Vector3(length / segments * 1.02f, h, 1), 0.05f);
                    }
                    Vector3 corner = turn * new Vector3(side < 2 ? w / 2 : -w / 2, 0, side == 0 || side == 3 ? -d / 2 : d / 2);
                    Add(WALL_CORNER, x + corner.x, z + corner.z, yaw, Vector3.one * (0.9f + 0.4f * H(tries * 7 + side, 42)), 0.05f);
                }
                // Rubble inside.
                for (int i = 0; i < 4; i++)
                {
                    Vector3 at = turn * new Vector3((H(tries * 5 + i, 43) - 0.5f) * w * 0.7f, 0, (H(tries * 5 + i, 44) - 0.5f) * d * 0.7f);
                    float s = 0.25f + 0.3f * H(tries * 5 + i, 45);
                    Add(ROCK_FLAT, x + at.x, z + at.z, 360f * H(tries * 5 + i, 46), new Vector3(s, s * 0.5f, s), 0.03f);
                }
                shape.keepClear.Add(new Vector3(x, z, Math.Max(w, d) * 0.75f));
                made++;
            }
        }

        private bool Craters(float x, float z, float margin)
        {
            foreach (Vector3 c in shape.craters) if (new Vector2(c.x - x, c.y - z).magnitude < c.z + margin) return true;
            return false;
        }

        /// Wrecks by the roadside and in the large craters; fences along stretches of the main road.
        private void PlaceRoadside()
        {
            for (int r = 0; r < shape.roads.Count; r++)
            {
                List<Vector2> road = shape.roads[r];
                float walked = 0, nextWreck = 18f + 20f * H(r, 50), nextPost = 0;
                for (int i = 0; i + 1 < road.Count; i++)
                {
                    Vector2 a = road[i], b = road[i + 1];
                    float step = (b - a).magnitude;
                    if (step <= 0) continue;
                    Vector2 dir = (b - a) / step, across = new Vector2(-dir.y, dir.x);
                    float yaw = Mathf.Atan2(dir.x, dir.y) * Mathf.Rad2Deg;
                    walked += step;
                    if (walked >= nextWreck)
                    {
                        int seed = r * 1000 + i;
                        float sideSign = H(seed, 51) < 0.5f ? -1f : 1f;
                        Vector2 at = a + across * sideSign * (2.3f + 0.8f * H(seed, 52));
                        if (Fits(at, 1.2f)) Add(WRECK, at.x, at.y, yaw + 25f * (H(seed, 53) - 0.5f) + (H(seed, 54) < 0.3f ? 180f : 0f), Vector3.one, 0.08f);
                        nextWreck = walked + 22f + 30f * H(seed, 55);
                    }
                    // Fences: the main road only, in stretches chosen by a slow noise along its length.
                    if (r == 0 && walked >= nextPost)
                    {
                        nextPost = walked + 1.5f;
                        if (MapShape.Noise(walked * 0.06f, 3.3f) > 0.6f)
                        {
                            Vector2 at = a + across * 2.5f;
                            if (Fits(at, 0.4f)) Add(FENCE, at.x, at.y, yaw + 90f, Vector3.one, 0.02f);
                        }
                    }
                }
            }
            for (int i = 0; i < shape.craters.Count; i++)
            {
                Vector3 c = shape.craters[i];
                if (c.z > 1.4f && H(i, 60) < 0.4f) Add(WRECK, c.x, c.y, 360f * H(i, 61), Vector3.one * 0.95f, 0.25f);
            }
        }

        private bool Fits(Vector2 at, float margin)
        {
            int tx = (int)at.x, tz = (int)at.y;
            return shape.InMap(tx, tz) && shape.Passable(tx, tz) && shape.Clear(at.x, at.y, margin) && shape.Height(at.x, at.y) > shape.waterY + 0.3f;
        }

        /// The land past the edge: woods that thin and thicken by a slow noise, with rocky clearings.
        private void PlaceSkirt()
        {
            const float STEP = 2.2f;
            int s = MapShape.SKIRT;
            for (float z = -s; z < shape.height + s; z += STEP)
            {
                for (float x = -s; x < shape.width + s; x += STEP)
                {
                    int seed = 555555 + Mathf.RoundToInt(z * 3) * 4096 + Mathf.RoundToInt(x * 3);
                    float px = x + STEP * H(seed, 1), pz = z + STEP * H(seed, 2);
                    float d = shape.Outside(px, pz);
                    if (d < 1.2f) continue;
                    if (shape.Height(px, pz) < shape.waterY + 0.4f) continue;
                    float density = MapShape.Smooth(0.36f, 0.6f, MapShape.Fbm(px * 0.03f, pz * 0.03f, 3)) * Math.Min(1f, d / 5f);
                    float r = H(seed, 3);
                    if (r < density * 0.85f) Tree(px, pz, 1.8f + 1.8f * H(seed, 4), seed, H(seed, 6) < MapShape.Smooth(10f, 60f, d) * 0.7f);
                    else if (r > 0.985f)
                    {
                        float sc = 0.6f + 1.2f * H(seed, 5);
                        Add(ROCK_BIG, px, pz, 360f * H(seed, 7), new Vector3(sc, sc * 0.8f, sc), 0.2f * sc);
                    }
                }
            }
        }

        private static float H(int seed, int salt) { return MapShape.Hash(seed, salt * 7919, 101); }

        // ---- the meshes, flat shaded, one sub-mesh per material

        private sealed class Builder
        {
            public readonly List<Vector3> v = new List<Vector3>();
            public readonly List<Vector3> n = new List<Vector3>();
            public readonly List<int> materials = new List<int>();
            public readonly List<List<int>> indices = new List<List<int>>();

            public List<int> Part(int material)
            {
                int i = materials.IndexOf(material);
                if (i >= 0) return indices[i];
                materials.Add(material);
                indices.Add(new List<int>());
                return indices[indices.Count - 1];
            }

            public void Triangle(int material, Vector3 a, Vector3 b, Vector3 c)
            {
                List<int> part = Part(material);
                Vector3 normal = Vector3.Cross(b - a, c - a).normalized;
                foreach (Vector3 p in new[] { a, b, c }) { part.Add(v.Count); v.Add(p); n.Add(normal); }
            }

            public Mesh Make(string name, out int[] used)
            {
                Mesh mesh = new Mesh();
                mesh.name = name;
                mesh.SetVertices(v);
                mesh.SetNormals(n);
                mesh.subMeshCount = indices.Count;
                for (int i = 0; i < indices.Count; i++) mesh.SetTriangles(indices[i], i);
                mesh.RecalculateBounds();
                used = materials.ToArray();
                return mesh;
            }
        }

        private void BuildMeshes()
        {
            Builder[] b = new Builder[KINDS];
            for (int k = 0; k < KINDS; k++) b[k] = new Builder();
            // Trees are one unit tall; the instance scale gives the size.
            Pine(b[PINE_DARK], LEAF_DARK, 0);
            Pine(b[PINE_LIGHT], LEAF_LIGHT, 1);
            Leafy(b[LEAFY_LIGHT], LEAF_LIGHT, 2);
            Leafy(b[LEAFY_DARK], LEAF_DARK, 3);
            Leafy(b[LEAFY_AUTUMN], LEAF_AUTUMN, 4);
            Prism(b[DEAD_TREE], DEADWOOD, Vector3.zero, 0.05f, 0.9f, 5, 0.3f, 0.6f);
            Branch(b[DEAD_TREE], DEADWOOD, new Vector3(0, 0.5f, 0), new Vector3(0.28f, 0.82f, 0.05f), 0.025f);
            Branch(b[DEAD_TREE], DEADWOOD, new Vector3(0, 0.62f, 0), new Vector3(-0.22f, 0.9f, -0.12f), 0.02f);
            Blob(b[BUSH], LEAF_OLIVE, new Vector3(0, 0.45f, 0), new Vector3(0.6f, 0.45f, 0.6f), 5);
            Blob(b[BUSH], LEAF_DARK, new Vector3(0.3f, 0.35f, 0.2f), new Vector3(0.4f, 0.35f, 0.4f), 6);
            Blob(b[ROCK_BIG], ROCK, new Vector3(0, 0.35f, 0), new Vector3(1f, 0.75f, 0.9f), 7);
            Blob(b[ROCK_BIG], ROCK_DARK, new Vector3(0.55f, 0.2f, 0.35f), new Vector3(0.45f, 0.4f, 0.4f), 8);
            Blob(b[ROCK_FLAT], ROCK_DARK, new Vector3(0, 0.2f, 0), new Vector3(1f, 0.45f, 0.85f), 9);
            // A wall segment one unit long (x) and 0.32 thick (z), one unit tall, with a broken top.
            Box(b[WALL], STONE, new Vector3(0, 0.35f, 0), new Vector3(1f, 0.7f, 0.32f));
            Box(b[WALL], STONE, new Vector3(-0.22f, 0.82f, 0), new Vector3(0.52f, 0.3f, 0.3f));
            Box(b[WALL], ROCK_DARK, new Vector3(0.3f, 0.06f, 0.28f), new Vector3(0.35f, 0.12f, 0.25f));
            Box(b[WALL_CORNER], STONE, new Vector3(0, 0.55f, 0), new Vector3(0.45f, 1.1f, 0.45f));
            // A burnt car: chassis, cabin, four wheels, rust patches.
            Box(b[WRECK], BURNT, new Vector3(0, 0.38f, 0), new Vector3(0.95f, 0.38f, 2f));
            Box(b[WRECK], RUST, new Vector3(0, 0.72f, -0.15f), new Vector3(0.85f, 0.32f, 0.95f));
            Box(b[WRECK], RUST, new Vector3(0, 0.6f, 0.75f), new Vector3(0.9f, 0.08f, 0.45f));
            for (int w = 0; w < 4; w++)
            {
                Vector3 at = new Vector3(w < 2 ? -0.5f : 0.5f, 0, w % 2 == 0 ? -0.65f : 0.65f);
                Wheel(b[WRECK], BURNT, at, 0.22f, 0.16f);
            }
            // A fence segment 1.5 long: two posts and two rails.
            Box(b[FENCE], WOOD, new Vector3(-0.72f, 0.4f, 0), new Vector3(0.08f, 0.8f, 0.08f));
            Box(b[FENCE], WOOD, new Vector3(0.72f, 0.4f, 0), new Vector3(0.08f, 0.8f, 0.08f));
            Box(b[FENCE], WOOD, new Vector3(0, 0.62f, 0), new Vector3(1.5f, 0.07f, 0.04f));
            Box(b[FENCE], DEADWOOD, new Vector3(0, 0.32f, 0), new Vector3(1.5f, 0.07f, 0.04f));
            // A fallen log.
            Box(b[LOG], TRUNK, new Vector3(0, 0.12f, 0), new Vector3(1.6f, 0.22f, 0.22f));
            for (int k = 0; k < KINDS; k++) meshes[k] = b[k].Make("Prop " + k, out kindMaterials[k]);
        }

        private static void Pine(Builder b, int leaf, int seed)
        {
            Prism(b, TRUNK, Vector3.zero, 0.06f, 0.4f, 5, seed, 1f);
            for (int k = 0; k < 3; k++)
            {
                float baseY = 0.25f + 0.21f * k;
                Cone(b, leaf, new Vector3(0, baseY, 0), 0.34f * (1f - 0.25f * k), 0.42f, 7, seed * 1.7f + k);
            }
        }

        private static void Leafy(Builder b, int leaf, int seed)
        {
            Prism(b, TRUNK, Vector3.zero, 0.065f, 0.55f, 5, seed, 1f);
            Blob(b, leaf, new Vector3(0, 0.62f, 0), new Vector3(0.3f, 0.26f, 0.3f), 20 + seed);
            Blob(b, leaf, new Vector3(0.12f, 0.8f, -0.06f), new Vector3(0.2f, 0.19f, 0.2f), 30 + seed);
            Blob(b, leaf, new Vector3(-0.14f, 0.7f, 0.1f), new Vector3(0.18f, 0.16f, 0.18f), 40 + seed);
        }

        private static void Prism(Builder b, int part, Vector3 at, float radius, float height, int sides, float turn, float taper)
        {
            for (int i = 0; i < sides; i++)
            {
                Vector3 a = Ring(at, radius, turn + i * 6.2832f / sides), c = Ring(at, radius, turn + (i + 1) * 6.2832f / sides);
                Vector3 a2 = Ring(at + Vector3.up * height, radius * taper, turn + i * 6.2832f / sides);
                Vector3 c2 = Ring(at + Vector3.up * height, radius * taper, turn + (i + 1) * 6.2832f / sides);
                // Clockwise seen from outside: Unity's front faces.
                b.Triangle(part, a, a2, c2);
                b.Triangle(part, a, c2, c);
            }
        }

        private static void Cone(Builder b, int part, Vector3 at, float radius, float height, int sides, float turn)
        {
            Vector3 tip = at + Vector3.up * height;
            for (int i = 0; i < sides; i++)
            {
                Vector3 a = Ring(at, radius, turn + i * 6.2832f / sides), c = Ring(at, radius, turn + (i + 1) * 6.2832f / sides);
                b.Triangle(part, a, tip, c);
                b.Triangle(part, a, c, at);
            }
        }

        /// A thin square stick from one point to another.
        private static void Branch(Builder b, int part, Vector3 from, Vector3 to, float radius)
        {
            Vector3 axis = (to - from).normalized;
            Vector3 side = Vector3.Cross(axis, Vector3.forward).normalized * radius;
            if (side.sqrMagnitude < 1e-6f) side = Vector3.Cross(axis, Vector3.right).normalized * radius;
            Vector3 other = Vector3.Cross(axis, side).normalized * radius;
            Vector3[] ring = { side, -other, -side, other };
            for (int i = 0; i < 4; i++)
            {
                Vector3 p = ring[i], q = ring[(i + 1) % 4];
                b.Triangle(part, from + p, to + p, to + q);
                b.Triangle(part, from + p, to + q, from + q);
            }
        }

        private static void Box(Builder b, int part, Vector3 centre, Vector3 size)
        {
            Vector3 h = size * 0.5f;
            Vector3[] c =
            {
                centre + new Vector3(-h.x, -h.y, -h.z), centre + new Vector3(h.x, -h.y, -h.z), centre + new Vector3(h.x, h.y, -h.z), centre + new Vector3(-h.x, h.y, -h.z),
                centre + new Vector3(-h.x, -h.y, h.z), centre + new Vector3(h.x, -h.y, h.z), centre + new Vector3(h.x, h.y, h.z), centre + new Vector3(-h.x, h.y, h.z),
            };
            // Each face clockwise seen from outside.
            int[,] faces = { { 0, 3, 2, 1 }, { 5, 6, 7, 4 }, { 4, 7, 3, 0 }, { 1, 2, 6, 5 }, { 3, 7, 6, 2 }, { 4, 0, 1, 5 } };
            for (int f = 0; f < 6; f++)
            {
                b.Triangle(part, c[faces[f, 0]], c[faces[f, 1]], c[faces[f, 2]]);
                b.Triangle(part, c[faces[f, 0]], c[faces[f, 2]], c[faces[f, 3]]);
            }
        }

        /// A wheel lying on its side along x: a short six-sided prism turned on its axis.
        private static void Wheel(Builder b, int part, Vector3 at, float radius, float width)
        {
            for (int i = 0; i < 6; i++)
            {
                float a0 = i * 6.2832f / 6, a1 = (i + 1) * 6.2832f / 6;
                Vector3 p = at + new Vector3(0, radius + Mathf.Sin(a0) * radius, Mathf.Cos(a0) * radius);
                Vector3 q = at + new Vector3(0, radius + Mathf.Sin(a1) * radius, Mathf.Cos(a1) * radius);
                Vector3 w = new Vector3(width / 2, 0, 0);
                b.Triangle(part, p - w, q + w, q - w);
                b.Triangle(part, p - w, p + w, q + w);
                b.Triangle(part, at + new Vector3(width / 2, radius, 0), q + w, p + w);
                b.Triangle(part, at + new Vector3(-width / 2, radius, 0), p - w, q - w);
            }
        }

        private static Vector3 Ring(Vector3 centre, float radius, float angle)
        {
            return centre + new Vector3(Mathf.Cos(angle) * radius, 0, Mathf.Sin(angle) * radius);
        }

        /// An octahedron split once (32 faces), its corners pushed by a hash: a low-poly lump.
        private static void Blob(Builder b, int part, Vector3 centre, Vector3 radius, int salt)
        {
            Vector3[] o = { Vector3.right, Vector3.up, Vector3.forward, Vector3.left, Vector3.down, Vector3.back };
            int[,] faces = { { 0, 1, 2 }, { 2, 1, 3 }, { 3, 1, 5 }, { 5, 1, 0 }, { 0, 2, 4 }, { 2, 3, 4 }, { 3, 5, 4 }, { 5, 0, 4 } };
            for (int f = 0; f < 8; f++)
            {
                Vector3 a = o[faces[f, 0]], bb = o[faces[f, 1]], c = o[faces[f, 2]];
                Vector3 ab = (a + bb).normalized, bc = (bb + c).normalized, ca = (c + a).normalized;
                Vector3[] tri = { a, ab, ca, ab, bb, bc, ca, bc, c, ab, bc, ca };
                for (int k = 0; k < 12; k += 3)
                {
                    b.Triangle(part, Lump(tri[k], centre, radius, salt), Lump(tri[k + 1], centre, radius, salt), Lump(tri[k + 2], centre, radius, salt));
                }
            }
        }

        private static Vector3 Lump(Vector3 dir, Vector3 centre, Vector3 radius, int salt)
        {
            // The same direction gets the same push, so shared corners stay shared and the lump has no cracks.
            int key = Mathf.RoundToInt(dir.x * 7) * 131 + Mathf.RoundToInt(dir.y * 7) * 17 + Mathf.RoundToInt(dir.z * 7);
            float push = 0.78f + 0.44f * MapShape.Hash(key, salt, 40);
            return centre + Vector3.Scale(dir * push, radius);
        }
    }
}
