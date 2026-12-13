// The dressing of the map, made in code (no model files) and placed by rule from MapShape, never by hand:
// woods and crags on the ridges (the land units cannot enter), a forest band at the map edge, deep woods on the land
// past the edge, lone bushes and stones on open ground, ruined walls near the roads, burnt wrecks by the roadside and
// in craters, fences along the main road, and around each start base a ring of concrete barriers, two helipads (off: nothing lands on them, see SHOW_HELIPADS) and a
// smokestack (FxView draws its smoke). Everything keeps clear of the roads, the start bases and the crystal
// fields. The same map gives the same dressing (a hash, no random source).
//
// The trees are the Codex plane trees of the Paris map, alpha-cut leaf cards (LoadTreeModel); without them, code-made trees.
// The realistic look: leaves are a CC0 leaf photo cut out on soft crowns (Rts/Foliage), rocks, wrecks and ruined
// walls carry CC0 rock and concrete photos (Rts/Triplanar), every mesh bakes a little ambient occlusion toward its
// foot into its vertex colour, grass tufts cover the open grass near the camera and small stones the dirt. When the
// saved look materials are missing (no textures), each part falls back to its flat colour on URP Lit.
//
// Drawing: each kind of prop is one small mesh, drawn with Graphics.RenderMeshInstanced (GPU instancing) in regions
// of REGION x REGION world units, so Unity culls the regions out of view. Props inside the map show once their tile
// is explored (chunks of CHUNK tiles); props past the edge always show.
using System;
using System.Collections.Generic;
using Rts.Play;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Rts.Game
{
    public sealed class PropsView
    {
        // The materials.
        private const int TRUNK = 0, LEAF_DARK = 1, LEAF_LIGHT = 2, LEAF_AUTUMN = 3, LEAF_OLIVE = 4, ROCK = 5, ROCK_DARK = 6,
                          STONE = 7, BURNT = 8, RUST = 9, WOOD = 10, DEADWOOD = 11, GRASS = 12, NEEDLE = 13, PAINT = 14, GREY_CONCRETE = 15, MATERIALS = 16;
        private static readonly Color[] COLOURS =
        {
            new Color(0.3f, 0.21f, 0.14f), new Color(0.13f, 0.27f, 0.12f), new Color(0.27f, 0.42f, 0.16f),
            new Color(0.58f, 0.42f, 0.15f), new Color(0.3f, 0.34f, 0.15f), new Color(0.5f, 0.48f, 0.44f), new Color(0.33f, 0.31f, 0.29f),
            new Color(0.62f, 0.58f, 0.5f), new Color(0.11f, 0.1f, 0.09f), new Color(0.27f, 0.17f, 0.11f), new Color(0.42f, 0.32f, 0.2f),
            new Color(0.4f, 0.37f, 0.33f), new Color(0.3f, 0.36f, 0.18f), new Color(0.12f, 0.22f, 0.14f), new Color(0.86f, 0.82f, 0.68f),
            new Color(0.55f, 0.56f, 0.57f),
        };
        /// Per material: the look material it uses (-1: flat colour on Lit) and the tint of the photo.
        private static readonly int[] LOOK_KIND =
        {
            -1, LookMaterials.CANOPY, LookMaterials.CANOPY, LookMaterials.CANOPY, LookMaterials.CANOPY, LookMaterials.ROCK, LookMaterials.ROCK,
            LookMaterials.CONCRETE, LookMaterials.ROCK, LookMaterials.ROCK, -1, -1, LookMaterials.GRASS, LookMaterials.CANOPY, -1,
            LookMaterials.CONCRETE,
        };
        private static readonly Color[] LOOK_TINT =
        {
            Color.white, new Color(0.5f, 0.58f, 0.46f), new Color(0.74f, 0.78f, 0.58f), new Color(0.92f, 0.74f, 0.46f), new Color(0.72f, 0.72f, 0.5f),
            new Color(0.92f, 0.9f, 0.86f), new Color(0.62f, 0.6f, 0.57f), new Color(0.95f, 0.92f, 0.86f), new Color(0.2f, 0.19f, 0.18f),
            new Color(0.5f, 0.32f, 0.2f), Color.white, Color.white, new Color(0.95f, 0.95f, 0.85f), new Color(0.5f, 0.6f, 0.5f), Color.white,
            new Color(1.2f, 1.3f, 1.58f),
        };
        /// Grass tufts are drawn only this close to the camera (world units): past it they are a few pixels.
        private const float GRASS_DISTANCE = 110f;

        // The kinds of prop (one mesh each).
        private const int PINE_DARK = 0, PINE_LIGHT = 1, LEAFY_LIGHT = 2, LEAFY_DARK = 3, LEAFY_AUTUMN = 4, DEAD_TREE = 5,
                          BUSH = 6, ROCK_BIG = 7, ROCK_FLAT = 8, WALL = 9, WALL_CORNER = 10, WRECK = 11, FENCE = 12,
                          LOG = 13, GRASS_TUFT = 14, BARRIER = 15, HELIPAD = 16, STACK = 17, KINDS = 18;

        /// The height of a smokestack's top above its foot.
        private const float STACK_TOP = 10f;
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
        /// Per kind drawn from a model (the trees): its own materials per sub-mesh, and the dim copies; null otherwise.
        private readonly Material[][] modelMaterials = new Material[KINDS][];
        private readonly Material[][] modelDimMaterials = new Material[KINDS][];
        private readonly Dictionary<int, Region> regionOf = new Dictionary<int, Region>();
        private readonly List<Region> regions = new List<Region>();
        private readonly int chunkColumns, chunkRows;
        private readonly bool[] chunkShown;
        private bool dirty = true;
        private Vector3? eye;
        /// The ground decals (tyre tracks along the roads, scorch in old craters); empty without decals.
        private readonly List<GameObject> decals = new List<GameObject>();
        /// The tops of the base smokestacks (world), for the smoke of FxView.
        public readonly List<Vector3> chimneys = new List<Vector3>();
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
                    materials[m] = MakeMaterial(m, 1f);
                    dimMaterials[m] = MakeMaterial(m, 0.62f);
                }
                BuildMeshes();
                PlaceRidges();
                PlaceOpenGround();
                PlaceGrass();
                PlaceDecals(parent);
                PlaceRuins();
                PlaceRoadside();
                PlaceBases();
                PlaceSkirt();
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        /// The material of one part: its CC0 look material, tinted, or its flat colour on Lit.
        private static Material MakeMaterial(int m, float light)
        {
            int look = LOOK_KIND[m];
            if (look >= 0)
            {
                Material made = LookMaterials.TryMake(look);
                if (made != null && made.GetTexture("_BaseMap") != null)
                {
                    Color tint = LOOK_TINT[m] * light;
                    tint.a = 1f;
                    made.SetColor("_BaseColor", tint);
                    if (look == LookMaterials.CANOPY || look == LookMaterials.GRASS)
                    {
                        made.SetColor("_TintA", new Color(0.84f, 0.9f, 0.84f));
                        made.SetColor("_TintB", new Color(1.1f, 1.04f, 0.92f));
                    }
                    // The barriers: the warm photo turned neutral grey (the tint above), shaded at the foot, few streaks.
                    if (m == GREY_CONCRETE) { made.SetFloat("_VertexAO", 1f); made.SetFloat("_Tiling", 6f); }
                    made.enableInstancing = true;
                    return made;
                }
                if (made != null) WorldViewParts.DestroyIfAlive(made);
            }
            Material lit = LookMaterials.Make(LookMaterials.PROP);
            lit.SetColor("_BaseColor", COLOURS[m] * light);
            lit.enableInstancing = true;
            return lit;
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            for (int k = 0; k < KINDS; k++) WorldViewParts.DestroyIfAlive(meshes[k]);
            foreach (GameObject decal in decals) WorldViewParts.DestroyIfAlive(decal);
            decals.Clear();
            for (int m = 0; m < MATERIALS; m++) { WorldViewParts.DestroyIfAlive(materials[m]); WorldViewParts.DestroyIfAlive(dimMaterials[m]); }
            for (int k = 0; k < KINDS; k++)
            {
                foreach (Material m in modelMaterials[k] ?? new Material[0]) WorldViewParts.DestroyIfAlive(m);
                foreach (Material m in modelDimMaterials[k] ?? new Material[0]) WorldViewParts.DestroyIfAlive(m);
            }
        }

        /// Called once per frame: updates which chunks show (with no viewer, a watched match, all show) and draws.
        /// `camera` (may be null) limits the grass to the land near it.
        public void Apply(Sight sight, Camera camera = null)
        {
            eye = camera != null ? camera.transform.position : (Vector3?)null;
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

        /// True when the props at world point `at` show (their chunk is explored, or `at` is past the map edge).
        public bool Shown(Vector3 at)
        {
            if (at.x < 0 || at.z < 0 || at.x >= shape.width || at.z >= shape.height) return true;
            return chunkShown[((int)at.z / CHUNK) * chunkColumns + (int)at.x / CHUNK];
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
                bool grassNear = !region.dim && (!eye.HasValue || (region.bounds.ClosestPoint(eye.Value) - eye.Value).magnitude < GRASS_DISTANCE);
                for (int k = 0; k < KINDS; k++)
                {
                    List<Matrix4x4> shown = region.shown[k];
                    if (shown.Count == 0) continue;
                    if (k == GRASS_TUFT && !grassNear) continue;
                    int[] parts = kindMaterials[k];
                    Material[] own = (region.dim ? modelDimMaterials : modelMaterials)[k];
                    for (int sub = 0; sub < parts.Length; sub++)
                    {
                        RenderParams rp = new RenderParams(own != null ? own[sub] : (region.dim ? dimMaterials : materials)[parts[sub]]);
                        rp.worldBounds = region.bounds;
                        // Props past the edge cast no shadow: they are far and dim, and shadows are the dearest part.
                        rp.shadowCastingMode = region.dim || k == GRASS_TUFT ? ShadowCastingMode.Off : ShadowCastingMode.On;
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
            // Off the base barrier ring and what it holds, so the barriers never stand in the wood line.
            foreach (Vector2 c in shape.bases) if ((new Vector2(x, z) - c).sqrMagnitude < TREE_CLEAR_OF_BASE * TREE_CLEAR_OF_BASE) return;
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
                    else if (r > 0.93f && r < 0.93f + 0.05f * shape.map.blend[4 * (ty * shape.width + tx) + 1] / 255f)
                    {
                        // Small stones on the dirt.
                        float s = 0.07f + 0.1f * H(seed, 13);
                        Add(ROCK_FLAT, x, z, 360f * H(seed, 14), new Vector3(s, s * 0.55f, s), 0.01f);
                    }
                    else if (r > 0.9985f)
                    {
                        Add(LOG, x, z, 360f * H(seed, 11), Vector3.one * (0.8f + 0.5f * H(seed, 12)), 0.05f);
                    }
                }
            }
        }

        /// Tyre tracks along the roads: one unbroken strip per road, a little off the centre line, cut into pieces of at
        /// most TRACK_PIECE so each piece follows the ground, with the tiling texture carried on from piece to piece.
        /// Scorch in the larger old craters. Decals stay put; they ignore the fog of war (the fog sheet covers them).
        private const float TRACK_PIECE = 6f;
        private const float TRACK_REPEAT = 4.4f;   // world units per repeat of the tyre texture
        private void PlaceDecals(Transform parent)
        {
            for (int r = 0; r < shape.roads.Count; r++)
            {
                List<Vector2> road = shape.roads[r];
                float side = (H(r, 71) - 0.5f) * 0.8f;
                float along = H(r, 70) * TRACK_REPEAT;   // the texture runs on along the road
                for (int i = 0; i + 1 < road.Count; i++)
                {
                    Vector2 a = road[i], b = road[i + 1];
                    float step = (b - a).magnitude;
                    if (step <= 0) continue;
                    Vector2 dir = (b - a) / step, across = new Vector2(-dir.y, dir.x);
                    // The texture's long side (x) along the road.
                    float yaw = Mathf.Atan2(dir.x, dir.y) * Mathf.Rad2Deg - 90f;
                    int pieces = Mathf.CeilToInt(step / TRACK_PIECE);
                    float piece = step / pieces;
                    for (int k = 0; k < pieces; k++)
                    {
                        Vector2 at = a + dir * (piece * (k + 0.5f)) + across * side;
                        if (!shape.InMap((int)at.x, (int)at.y)) continue;
                        // A little overlap at each end hides the joins at road bends.
                        float length = piece + 0.3f;
                        DecalProjector projector = Decal(parent, LookMaterials.DECAL_TRACKS, at, yaw, length, 1.6f);
                        if (projector == null) continue;
                        projector.uvScale = new Vector2(length / TRACK_REPEAT, 1f);
                        projector.uvBias = new Vector2((along + piece * k - 0.15f) / TRACK_REPEAT, 0f);
                    }
                    along += step;
                }
            }
            for (int i = 0; i < shape.craters.Count; i++)
            {
                Vector3 c = shape.craters[i];
                if (c.z < 0.9f) continue;
                Decal(parent, LookMaterials.DECAL_SCORCH, new Vector2(c.x, c.y), 360f * H(i, 73), c.z * 3f, c.z * 3f);
            }
        }

        private DecalProjector Decal(Transform parent, int kind, Vector2 at, float yaw, float width, float length)
        {
            // A shallow box, 0.35 above the ground to 1.25 below, so units on the road are hardly painted.
            DecalProjector projector = LookModels.Decal(parent, kind, width, length, 0f, 1.6f);
            if (projector == null) return null;
            projector.transform.localPosition = new Vector3(at.x, shape.Height(at.x, at.y) + 0.35f, at.y);
            projector.transform.localRotation = Quaternion.Euler(90f, yaw, 0f);
            decals.Add(projector.gameObject);
            return projector;
        }

        /// Grass tufts in patches over the open grass, off the roads and clear of bases and crystal fields.
        private void PlaceGrass()
        {
            for (int ty = 0; ty < shape.height; ty++)
            {
                for (int tx = 0; tx < shape.width; tx++)
                {
                    if (!shape.Passable(tx, ty) || shape.roadDistance[ty * shape.width + tx] < 1.8f) continue;
                    float grass = shape.map.blend[4 * (ty * shape.width + tx)] / 255f;
                    if (grass < 0.35f) continue;
                    float patch = MapShape.Smooth(0.38f, 0.72f, MapShape.Fbm(tx * 0.11f + 7f, ty * 0.11f - 3f, 3));
                    int seed = 313131 + ty * 4096 + tx;
                    int n = (int)(4.5f * grass * patch + H(seed, 1));
                    for (int k = 0; k < n; k++)
                    {
                        float x = tx + H(seed, 2 + k * 5), z = ty + H(seed, 3 + k * 5);
                        if (!shape.Clear(x, z, 0.3f) || shape.Height(x, z) < shape.waterY + 0.3f) continue;
                        float size = 0.22f + 0.2f * H(seed, 4 + k * 5);
                        Add(GRASS_TUFT, x, z, 360f * H(seed, 5 + k * 5), new Vector3(size * 1.4f, size, size * 1.4f), 0.02f);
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

        /// The dressing of each start base, just outside the ground kept clear for its buildings: a ring of low concrete
        /// barriers with gaps (roads, capture points, crystal fields, water, a few at random), two helipads (hidden: nothing
        /// lands on them) and a smokestack.
        private const float BARRIER_RING = 18.5f;
        /// No tree within this of a base centre: the ring and a tree crown past it.
        private const float TREE_CLEAR_OF_BASE = BARRIER_RING + 4f;
        /// Off, also after slice 8: helicopters hover in the field and need no pad, and jets park only on the pads of their
        /// own air building (milestone-1 section 3.5), so nothing would ever land on a base-ring helipad; an empty one
        /// reads as a landing spot the game does not have. The sites stay reserved, so the smokestack keeps its place.
        private static readonly bool SHOW_HELIPADS = false;
        private void PlaceBases()
        {
            for (int bi = 0; bi < shape.bases.Count; bi++)
            {
                Vector2 c = shape.bases[bi];
                int n = Mathf.RoundToInt(2f * Mathf.PI * BARRIER_RING / 2.2f);
                for (int i = 0; i < n; i++)
                {
                    float a = i * 2f * Mathf.PI / n;
                    Vector2 at = c + new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * BARRIER_RING;
                    int tx = (int)at.x, tz = (int)at.y;
                    if (!Fits(at, 1.2f) || shape.roadDistance[tz * shape.width + tx] < 3.5f || H(bi * 977 + i, 81) < 0.12f) continue;
                    // The barrier's long side (x) along the ring.
                    Add(BARRIER, at.x, at.y, -a * Mathf.Rad2Deg - 90f, Vector3.one, 0.04f);
                }
                // Helipads and the stack: the first sites round the ring, a little further out, that are flat and free.
                float start = 360f * H(bi, 80);
                int pads = 0;
                float lastPad = -999f;
                bool stack = false;
                for (int k = 0; k < 24 && (pads < 2 || !stack); k++)
                {
                    float deg = start + k * 15f;
                    float a = deg * Mathf.Deg2Rad;
                    Vector2 dir = new Vector2(Mathf.Cos(a), Mathf.Sin(a));
                    if (pads < 2 && deg - lastPad >= 45f)
                    {
                        Vector2 at = c + dir * 23.5f;
                        if (Fits(at, 3.2f) && Flat(at, 2.4f) && shape.roadDistance[(int)at.y * shape.width + (int)at.x] > 4f)
                        {
                            // Hidden until aircraft arrive (slice 8): the site is still kept, so the stack does not move.
                            if (SHOW_HELIPADS) Add(HELIPAD, at.x, at.y, -deg, Vector3.one, 0.06f);
                            pads++;
                            lastPad = deg;
                            continue;
                        }
                    }
                    if (!stack && deg - lastPad >= 30f)
                    {
                        Vector2 at = c + dir * 26f;
                        if (Fits(at, 2.2f) && Flat(at, 1.4f) && shape.roadDistance[(int)at.y * shape.width + (int)at.x] > 3f)
                        {
                            Add(STACK, at.x, at.y, -deg, Vector3.one, 0.1f);
                            chimneys.Add(new Vector3(at.x, shape.Height(at.x, at.y) - 0.1f + STACK_TOP, at.y));
                            stack = true;
                        }
                    }
                }
            }
        }

        /// The ground within `half` of `at` rises or falls less than 0.5 and stays in the map.
        private bool Flat(Vector2 at, float half)
        {
            float h0 = shape.Height(at.x, at.y);
            for (int k = 0; k < 4; k++)
            {
                Vector2 p = at + new Vector2(k < 2 ? -half : half, k % 2 == 0 ? -half : half);
                if (!shape.InMap((int)p.x, (int)p.y) || Mathf.Abs(shape.Height(p.x, p.y) - h0) > 0.5f) return false;
            }
            return true;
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

        // ---- the meshes, one sub-mesh per material; flat shaded but for the leaves (normals out of the crown)

        private sealed class Builder
        {
            public readonly List<Vector3> v = new List<Vector3>();
            public readonly List<Vector3> n = new List<Vector3>();
            public readonly List<Vector2> uv = new List<Vector2>();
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
                foreach (Vector3 p in new[] { a, b, c }) { part.Add(v.Count); v.Add(p); n.Add(normal); uv.Add(Vector2.zero); }
            }

            /// A triangle with its own corner normals (soft shading).
            public void Triangle(int material, Vector3 a, Vector3 b, Vector3 c, Vector3 na, Vector3 nb, Vector3 nc)
            {
                List<int> part = Part(material);
                part.Add(v.Count); v.Add(a); n.Add(na.normalized); uv.Add(Vector2.zero);
                part.Add(v.Count); v.Add(b); n.Add(nb.normalized); uv.Add(Vector2.zero);
                part.Add(v.Count); v.Add(c); n.Add(nc.normalized); uv.Add(Vector2.zero);
            }

            /// A quad card on uv 0..1 (v up), normals up.
            public void Card(int material, Vector3 bottomLeft, Vector3 bottomRight, Vector3 topRight, Vector3 topLeft)
            {
                List<int> part = Part(material);
                int at = v.Count;
                v.Add(bottomLeft); v.Add(bottomRight); v.Add(topRight); v.Add(topLeft);
                uv.Add(new Vector2(0, 0)); uv.Add(new Vector2(1, 0)); uv.Add(new Vector2(1, 1)); uv.Add(new Vector2(0, 1));
                for (int i = 0; i < 4; i++) n.Add(Vector3.up);
                part.Add(at); part.Add(at + 3); part.Add(at + 2);
                part.Add(at); part.Add(at + 2); part.Add(at + 1);
            }

            public Mesh Make(string name, out int[] used)
            {
                Mesh mesh = new Mesh();
                mesh.name = name;
                mesh.SetVertices(v);
                mesh.SetNormals(n);
                mesh.SetUVs(0, uv);
                // Baked occlusion in the red of the vertex colour: darker toward the foot of the prop.
                float bottom = float.MaxValue, top = float.MinValue;
                foreach (Vector3 p in v) { bottom = Mathf.Min(bottom, p.y); top = Mathf.Max(top, p.y); }
                float span = Mathf.Max(1e-3f, top - bottom);
                Color[] colours = new Color[v.Count];
                for (int i = 0; i < v.Count; i++)
                {
                    float up = Mathf.Clamp01((v[i].y - bottom) / (span * 0.7f));
                    float ao = Mathf.Lerp(0.42f, 1f, Mathf.Sqrt(up)) * (n[i].y < -0.3f ? 0.75f : 1f);
                    colours[i] = new Color(ao, ao, ao, 1f);
                }
                mesh.colors = colours;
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
            Pine(b[PINE_DARK], NEEDLE, 0);
            Pine(b[PINE_LIGHT], NEEDLE, 1);
            Leafy(b[LEAFY_LIGHT], LEAF_LIGHT, 2);
            Leafy(b[LEAFY_DARK], LEAF_DARK, 3);
            Leafy(b[LEAFY_AUTUMN], LEAF_AUTUMN, 4);
            Prism(b[DEAD_TREE], DEADWOOD, Vector3.zero, 0.05f, 0.9f, 5, 0.3f, 0.6f);
            Branch(b[DEAD_TREE], DEADWOOD, new Vector3(0, 0.5f, 0), new Vector3(0.28f, 0.82f, 0.05f), 0.025f);
            Branch(b[DEAD_TREE], DEADWOOD, new Vector3(0, 0.62f, 0), new Vector3(-0.22f, 0.9f, -0.12f), 0.02f);
            Vector3 bushCrown = new Vector3(0, 0.15f, 0);
            Crown(b[BUSH], LEAF_OLIVE, new Vector3(0, 0.42f, 0), new Vector3(0.6f, 0.42f, 0.6f), 5, bushCrown);
            Crown(b[BUSH], LEAF_OLIVE, new Vector3(0.32f, 0.32f, 0.22f), new Vector3(0.4f, 0.32f, 0.4f), 6, bushCrown);
            Crown(b[BUSH], LEAF_OLIVE, new Vector3(-0.28f, 0.28f, -0.2f), new Vector3(0.36f, 0.28f, 0.36f), 7, bushCrown);
            // Grass: three crossed cards one unit tall and wide.
            for (int k = 0; k < 3; k++)
            {
                float a = k * Mathf.PI / 3f;
                Vector3 half = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)) * 0.5f;
                b[GRASS_TUFT].Card(GRASS, -half, half, half + Vector3.up, -half + Vector3.up);
            }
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
            // A grey concrete road barrier 2 long (x), 0.8 tall: a short upright foot, a shallow slope, then a steep one
            // to a narrow top. The ring spaces them about 2.2 apart, so a dark joint shows between blocks.
            Extrude(b[BARRIER], GREY_CONCRETE, 2f, new[]
            {
                new Vector2(-0.31f, 0f), new Vector2(0.31f, 0f), new Vector2(0.31f, 0.08f), new Vector2(0.17f, 0.26f),
                new Vector2(0.1f, 0.8f), new Vector2(-0.1f, 0.8f), new Vector2(-0.17f, 0.26f), new Vector2(-0.31f, 0.08f),
            });
            // A helipad: a concrete slab 4.4 wide with a painted border and an H.
            Box(b[HELIPAD], STONE, new Vector3(0, 0.08f, 0), new Vector3(4.4f, 0.16f, 4.4f));
            for (int e = 0; e < 4; e++)
            {
                float o = (e < 2 ? -1f : 1f) * 1.95f;
                Box(b[HELIPAD], PAINT, e % 2 == 0 ? new Vector3(o, 0.17f, 0) : new Vector3(0, 0.17f, o), e % 2 == 0 ? new Vector3(0.12f, 0.02f, 3.9f) : new Vector3(3.9f, 0.02f, 0.12f));
            }
            Box(b[HELIPAD], PAINT, new Vector3(-0.65f, 0.17f, 0), new Vector3(0.26f, 0.02f, 1.9f));
            Box(b[HELIPAD], PAINT, new Vector3(0.65f, 0.17f, 0), new Vector3(0.26f, 0.02f, 1.9f));
            Box(b[HELIPAD], PAINT, new Vector3(0, 0.17f, 0), new Vector3(1.04f, 0.02f, 0.26f));
            // A smokestack: a concrete plinth, a tapering stack, a soot band and a dark cap at STACK_TOP.
            Box(b[STACK], STONE, new Vector3(0, 0.6f, 0), new Vector3(2.2f, 1.2f, 2.2f));
            Prism(b[STACK], STONE, new Vector3(0, 1.2f, 0), 0.6f, STACK_TOP - 1.9f, 10, 0f, 0.78f);
            Prism(b[STACK], BURNT, new Vector3(0, STACK_TOP - 0.7f, 0), 0.475f, 0.7f, 10, 0f, 0.98f);
            Prism(b[STACK], BURNT, new Vector3(0, STACK_TOP, 0), 0.47f, 0.01f, 10, 0f, 0f);
            for (int k = 0; k < KINDS; k++) meshes[k] = b[k].Make("Prop " + k, out kindMaterials[k]);
            for (int k = PINE_DARK; k <= DEAD_TREE; k++) LoadTreeModel(k);
        }

        // ---- the tree models

        /// Per tree kind (PINE_DARK .. DEAD_TREE): the Paris plane trees, Codex models of alpha-cut leaf cards
        /// (docs/art/briefs/paris-trees.md; prefabs that CityAssets made under Generated/Resources/Rts/City/), and the
        /// tint of their leaves, so the kinds still differ: darker and lighter, a dry olive and an autumn one.
        private static readonly string[] TREE_MODELS =
        {
            "paris-plane-tree-codex", "paris-plane-tree-codex", "paris-plane-tree-codex", "paris-plane-tree-codex",
            "paris-plane-tree-codex", "paris-plane-tree-bare-codex",
        };
        private static readonly Color[] TREE_LEAF_TINT =
        {
            new Color(0.72f, 0.8f, 0.74f), new Color(0.95f, 0.98f, 0.86f), new Color(1.08f, 1.06f, 0.86f), new Color(0.86f, 0.9f, 0.8f),
            new Color(1.2f, 0.98f, 0.64f), Color.white,
        };

        /// Puts the model of tree kind `k` in place of its code-made mesh: one mesh one unit tall (the instance scale gives
        /// the size, as before), a sub-mesh for the bark (Lit) and one for the leaf cards (Rts/Foliage, uv mode, alpha cut).
        /// A missing or unreadable model keeps the code-made tree.
        private void LoadTreeModel(int k)
        {
            GameObject prefab = Resources.Load<GameObject>(CityView.RESOURCES + TREE_MODELS[k]);
            if (prefab == null) return;
            List<Vector3> v = new List<Vector3>(), n = new List<Vector3>();
            List<Vector2> uv = new List<Vector2>();
            List<int>[] parts = { new List<int>(), new List<int>() }; // bark, leaves
            Texture texture = null;
            Matrix4x4 toRoot = prefab.transform.worldToLocalMatrix;
            foreach (MeshFilter filter in prefab.GetComponentsInChildren<MeshFilter>(true))
            {
                Mesh mesh = filter.sharedMesh;
                MeshRenderer renderer = filter.GetComponent<MeshRenderer>();
                // The street grate at the foot stays in Paris.
                if (mesh == null || renderer == null || !mesh.isReadable || filter.name.EndsWith("_Grate")) continue;
                Matrix4x4 t = toRoot * filter.transform.localToWorldMatrix;
                int at = v.Count;
                Vector3[] mv = mesh.vertices, mn = mesh.normals;
                Vector2[] muv = mesh.uv;
                for (int i = 0; i < mv.Length; i++)
                {
                    v.Add(t.MultiplyPoint3x4(mv[i]));
                    n.Add(mn.Length == mv.Length ? t.MultiplyVector(mn[i]).normalized : Vector3.up);
                    uv.Add(muv.Length == mv.Length ? muv[i] : Vector2.zero);
                }
                Material[] used = renderer.sharedMaterials;
                for (int sub = 0; sub < mesh.subMeshCount; sub++)
                {
                    Material source = used.Length == 0 ? null : used[Math.Min(sub, used.Length - 1)];
                    if (texture == null) texture = BaseTexture(source);
                    List<int> part = parts[source != null && source.name.StartsWith("Leaves") ? 1 : 0];
                    foreach (int i in mesh.GetTriangles(sub)) part.Add(at + i);
                }
            }
            if (v.Count == 0 || texture == null) return;
            // One unit tall, foot at 0; the leaf normals point out of the crown (it lights as one mass) and the red of the
            // vertex colour darkens toward the foot and the inside of the crown.
            float top = 1e-3f;
            foreach (Vector3 p in v) top = Mathf.Max(top, p.y);
            Bounds crown = new Bounds();
            bool first = true;
            foreach (int i in parts[1]) { if (first) crown = new Bounds(v[i] / top, Vector3.zero); else crown.Encapsulate(v[i] / top); first = false; }
            bool[] leaf = new bool[v.Count];
            foreach (int i in parts[1]) leaf[i] = true;
            Color[] colours = new Color[v.Count];
            float reach = Mathf.Max(1e-3f, crown.extents.magnitude);
            for (int i = 0; i < v.Count; i++)
            {
                v[i] /= top;
                float ao = Mathf.Lerp(0.42f, 1f, Mathf.Sqrt(Mathf.Clamp01(v[i].y / 0.7f)));
                if (leaf[i])
                {
                    Vector3 outward = v[i] - crown.center;
                    n[i] = (outward.normalized + 0.5f * Vector3.up).normalized;
                    ao = Mathf.Lerp(0.6f, 1f, Mathf.Clamp01(outward.magnitude / reach * 1.4f)) * Mathf.Lerp(0.8f, 1f, Mathf.Clamp01(v[i].y));
                }
                colours[i] = new Color(ao, ao, ao, 1f);
            }
            Mesh made = new Mesh { name = TREE_MODELS[k] };
            made.SetVertices(v);
            made.SetNormals(n);
            made.SetUVs(0, uv);
            made.colors = colours;
            int subs = parts[1].Count > 0 ? 2 : 1;
            made.subMeshCount = subs;
            for (int s = 0; s < subs; s++) made.SetTriangles(parts[s], s);
            made.RecalculateBounds();
            Material[] lit = new Material[subs], dim = new Material[subs];
            for (int s = 0; s < subs; s++)
            {
                lit[s] = TreeMaterial(s == 1, texture, TREE_LEAF_TINT[k], 1f);
                dim[s] = TreeMaterial(s == 1, texture, TREE_LEAF_TINT[k], 0.62f);
                if (lit[s] == null || dim[s] == null)
                {
                    foreach (Material m in lit) WorldViewParts.DestroyIfAlive(m);
                    foreach (Material m in dim) WorldViewParts.DestroyIfAlive(m);
                    WorldViewParts.DestroyIfAlive(made);
                    return;
                }
            }
            WorldViewParts.DestroyIfAlive(meshes[k]);
            meshes[k] = made;
            kindMaterials[k] = new int[subs];
            modelMaterials[k] = lit;
            modelDimMaterials[k] = dim;
        }

        /// The base-colour texture of a glTF material (glTFast's shader graphs call it baseColorTexture).
        private static Texture BaseTexture(Material m)
        {
            if (m == null) return null;
            foreach (string name in new[] { "baseColorTexture", "_BaseMap", "_MainTex" })
                if (m.HasProperty(name) && m.GetTexture(name) != null) return m.GetTexture(name);
            return null;
        }

        /// The bark: Lit with the model's atlas. The leaves: Rts/Foliage in tree mode (the atlas on uv0, cut at the glTF
        /// MASK cutoff 0.5, both faces, alpha to coverage), instanced. Null when a shader is missing.
        private static Material TreeMaterial(bool leaves, Texture texture, Color tint, float light)
        {
            Material m = leaves ? LookMaterials.TryMake(LookMaterials.CANOPY) : LookMaterials.Make(LookMaterials.PROP);
            if (m == null) return null;
            m.SetTexture("_BaseMap", texture);
            m.SetTextureScale("_BaseMap", Vector2.one);
            Color c = (leaves ? tint : Color.white) * light;
            c.a = 1f;
            m.SetColor("_BaseColor", c);
            if (leaves)
            {
                m.EnableKeyword("_TREE");
                m.SetFloat("_Cutoff", 0.5f);
                m.SetColor("_TintA", new Color(0.88f, 0.92f, 0.86f));
                m.SetColor("_TintB", new Color(1.08f, 1.04f, 0.94f));
            }
            else m.SetFloat("_Smoothness", 0.08f);
            m.enableInstancing = true;
            return m;
        }

        /// A conifer: a thin trunk and five drooping tiers of needles with ragged rims, narrowing to a spire.
        private static void Pine(Builder b, int leaf, int seed)
        {
            Prism(b, TRUNK, Vector3.zero, 0.045f, 0.5f, 6, seed, 0.7f);
            for (int k = 0; k < 5; k++)
            {
                float baseY = 0.16f + 0.155f * k;
                float radius = 0.36f * (1f - 0.17f * k);
                FoliageCone(b, leaf, new Vector3(0, baseY, 0), radius, 0.3f - 0.02f * k, 14, seed * 31 + k);
            }
        }

        /// A broadleaf tree: a trunk with two limbs and a crown of six overlapping leafy lumps.
        private static void Leafy(Builder b, int leaf, int seed)
        {
            Prism(b, TRUNK, Vector3.zero, 0.055f, 0.58f, 6, seed, 0.75f);
            Branch(b, TRUNK, new Vector3(0, 0.42f, 0), new Vector3(0.16f, 0.66f, 0.05f), 0.022f);
            Branch(b, TRUNK, new Vector3(0, 0.48f, 0), new Vector3(-0.12f, 0.7f, -0.1f), 0.02f);
            Vector3 crown = new Vector3(0, 0.66f, 0);
            Crown(b, leaf, new Vector3(0, 0.7f, 0), new Vector3(0.3f, 0.24f, 0.3f), 20 + seed, crown);
            for (int k = 0; k < 5; k++)
            {
                float a = (k + 0.3f * seed) * 6.2832f / 5f;
                float r = 0.2f + 0.04f * MapShape.Hash(k, seed, 61);
                Vector3 at = crown + new Vector3(Mathf.Cos(a) * r, 0.02f + 0.14f * MapShape.Hash(k, seed, 62) - 0.06f, Mathf.Sin(a) * r);
                float size = 0.16f + 0.06f * MapShape.Hash(k, seed, 63);
                Crown(b, leaf, at, new Vector3(size, size * 0.85f, size), 30 + seed * 7 + k, crown);
            }
        }

        /// One tier of a conifer: a cone whose rim alternates long and short (branch tips), drooping at the tips,
        /// with a shallow underside. Normals lean out of the tree's axis, so the tier lights as one soft mass.
        private static void FoliageCone(Builder b, int part, Vector3 at, float radius, float height, int sides, int salt)
        {
            Vector3 tip = at + Vector3.up * height;
            Vector3 under = at + Vector3.up * height * 0.25f;
            Vector3[] rim = new Vector3[sides];
            for (int i = 0; i < sides; i++)
            {
                float angle = i * 6.2832f / sides + 0.4f * MapShape.Hash(i, salt, 64);
                float r = radius * (i % 2 == 0 ? 1f : 0.72f) * (0.88f + 0.24f * MapShape.Hash(i, salt, 65));
                float droop = i % 2 == 0 ? -0.05f : 0.01f;
                rim[i] = at + new Vector3(Mathf.Cos(angle) * r, droop, Mathf.Sin(angle) * r);
            }
            for (int i = 0; i < sides; i++)
            {
                Vector3 a = rim[i], c = rim[(i + 1) % sides];
                Vector3 na = Out(a, at) + Vector3.up * 0.8f, nc = Out(c, at) + Vector3.up * 0.8f;
                b.Triangle(part, a, tip, c, na, Vector3.up, nc);
                b.Triangle(part, a, c, under, Out(a, at) - Vector3.up * 0.4f, Out(c, at) - Vector3.up * 0.4f, Vector3.down);
            }
        }

        private static Vector3 Out(Vector3 p, Vector3 axisPoint)
        {
            Vector3 d = p - axisPoint;
            d.y = 0;
            return d.sqrMagnitude > 1e-6f ? d.normalized : Vector3.zero;
        }

        /// A leafy lump of the crown: a split octahedron with pushed corners, its normals pointing away from the
        /// crown's centre (with a little up), so the whole crown shades as one round mass.
        private static void Crown(Builder b, int part, Vector3 centre, Vector3 radius, int salt, Vector3 crown)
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
                    Vector3 p0 = Lump(tri[k], centre, radius, salt), p1 = Lump(tri[k + 1], centre, radius, salt), p2 = Lump(tri[k + 2], centre, radius, salt);
                    b.Triangle(part, p0, p1, p2, CrownNormal(p0, crown), CrownNormal(p1, crown), CrownNormal(p2, crown));
                }
            }
        }

        private static Vector3 CrownNormal(Vector3 p, Vector3 crown)
        {
            return (p - crown).normalized + Vector3.up * 0.35f;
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

        /// A convex profile (z, y), run `length` along x and centred, with flat ends; the bottom face is left out.
        private static void Extrude(Builder b, int part, float length, Vector2[] profile)
        {
            float h = length * 0.5f;
            Vector3 centre = Vector3.zero;
            foreach (Vector2 p in profile) centre += new Vector3(0, p.y, p.x) / profile.Length;
            for (int i = 0; i < profile.Length; i++)
            {
                Vector2 p = profile[i], q = profile[(i + 1) % profile.Length];
                if (p.y == 0f && q.y == 0f) continue;
                Vector3 a = new Vector3(-h, p.y, p.x), c = new Vector3(h, q.y, q.x);
                Outward(b, part, centre, a, new Vector3(h, p.y, p.x), c);
                Outward(b, part, centre, a, c, new Vector3(-h, q.y, q.x));
            }
            for (int i = 1; i + 1 < profile.Length; i++)
            {
                foreach (float x in new[] { -h, h })
                    Outward(b, part, new Vector3(0, centre.y, centre.z), new Vector3(x, profile[0].y, profile[0].x),
                            new Vector3(x, profile[i].y, profile[i].x), new Vector3(x, profile[i + 1].y, profile[i + 1].x));
            }
        }

        /// A triangle turned to face away from `centre` (the builder's normal is cross(b - a, c - a)).
        private static void Outward(Builder b, int part, Vector3 centre, Vector3 p, Vector3 q, Vector3 r)
        {
            if (Vector3.Dot(Vector3.Cross(q - p, r - p), (p + q + r) / 3f - centre) < 0f) b.Triangle(part, p, r, q);
            else b.Triangle(part, p, q, r);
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

        /// An octahedron split twice (128 faces), its corners pushed by a hash: a craggy lump.
        private static void Blob(Builder b, int part, Vector3 centre, Vector3 radius, int salt)
        {
            Vector3[] o = { Vector3.right, Vector3.up, Vector3.forward, Vector3.left, Vector3.down, Vector3.back };
            int[,] faces = { { 0, 1, 2 }, { 2, 1, 3 }, { 3, 1, 5 }, { 5, 1, 0 }, { 0, 2, 4 }, { 2, 3, 4 }, { 3, 5, 4 }, { 5, 0, 4 } };
            List<Vector3> tris = new List<Vector3>();
            for (int f = 0; f < 8; f++) { tris.Add(o[faces[f, 0]]); tris.Add(o[faces[f, 1]]); tris.Add(o[faces[f, 2]]); }
            for (int split = 0; split < 2; split++)
            {
                List<Vector3> finer = new List<Vector3>();
                for (int t = 0; t < tris.Count; t += 3)
                {
                    Vector3 a = tris[t], bb = tris[t + 1], c = tris[t + 2];
                    Vector3 ab = (a + bb).normalized, bc = (bb + c).normalized, ca = (c + a).normalized;
                    finer.AddRange(new[] { a, ab, ca, ab, bb, bc, ca, bc, c, ab, bc, ca });
                }
                tris = finer;
            }
            for (int t = 0; t < tris.Count; t += 3)
            {
                b.Triangle(part, Lump(tris[t], centre, radius, salt), Lump(tris[t + 1], centre, radius, salt), Lump(tris[t + 2], centre, radius, salt));
            }
        }

        private static Vector3 Lump(Vector3 dir, Vector3 centre, Vector3 radius, int salt)
        {
            // The same direction gets the same push, so shared corners stay shared and the lump has no cracks.
            int key = Mathf.RoundToInt(dir.x * 40) * 6561 + Mathf.RoundToInt(dir.y * 40) * 81 + Mathf.RoundToInt(dir.z * 40);
            // A coarse push for the shape and a fine one for the crags.
            float coarse = MapShape.Hash(Mathf.RoundToInt(dir.x * 3) * 49 + Mathf.RoundToInt(dir.y * 3) * 7 + Mathf.RoundToInt(dir.z * 3), salt, 41);
            float push = 0.72f + 0.36f * coarse + 0.16f * MapShape.Hash(key, salt, 40);
            return centre + Vector3.Scale(dir * push, radius);
        }
    }
}
