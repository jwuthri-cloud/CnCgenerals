// The capture points (milestone-1 section 3.7, slice 5): a Pump Station or Radar Mast model per point, the owner's
// colour on it, and a progress ring while a capture runs. It holds no rule: Rts.Run.PointFeed says where each point
// stands, which owner the viewer knows and how far the ring is filled.
//
// Models: Resources/Rts/Points/<MODEL_IDS[kind]>, made by Rts.Editor.ModelPipeline from the Codex models
// (docs/art/codex-pump-station, codex-radar-mast); its UnitVisual team slots take the owner's colour. Without the
// prefab a point is a placeholder of plain boxes, in the placeholder style of the structures, with one box in the
// owner's colour.
using System.Globalization;
using Rts.Run;
using Rts.Sim;
using UnityEngine;

namespace Rts.Game
{
    public sealed class PointViews
    {
        public const string RESOURCES = "Rts/Points/";
        /// The model ids by point kind (POINT_PUMP, POINT_RADAR): the slots a Codex art pass fills.
        public static readonly string[] MODEL_IDS = { "pump-station-codex", "radar-mast-codex" };
        private const int RING_SEGMENTS = 48;
        private const float RING_RADIUS = 1.35f;
        private const float RING_WIDTH = 0.13f;
        private const float RING_LIFT = 0.08f;

        /// One placeholder box: centre and size in tiles, and whether it takes the owner's colour.
        private struct Box
        {
            public Vector3 centre, size;
            public bool team;
            public Box(float x, float y, float z, float w, float h, float d, bool team) { centre = new Vector3(x, y, z); size = new Vector3(w, h, d); this.team = team; }
        }

        private static readonly Box[][] PLACEHOLDERS =
        {
            // Pump Station: a concrete pad, a squat tank with a coloured band, a pipe run and a pump housing.
            new[]
            {
                new Box(0f, 0.08f, 0f, 1.7f, 0.16f, 1.7f, false),
                new Box(-0.15f, 0.5f, 0f, 0.95f, 0.7f, 0.95f, false),
                new Box(-0.15f, 0.62f, 0f, 1.0f, 0.14f, 1.0f, true),
                new Box(0.35f, 0.32f, 0f, 1.1f, 0.18f, 0.18f, false),
                new Box(0.62f, 0.36f, 0.45f, 0.38f, 0.42f, 0.38f, false),
            },
            // Radar Mast: a pad, a lattice mast, a coloured cabin and the antenna on top.
            new[]
            {
                new Box(0f, 0.08f, 0f, 1.5f, 0.16f, 1.5f, false),
                new Box(0f, 1.4f, 0f, 0.2f, 2.6f, 0.2f, false),
                new Box(0.3f, 0.4f, 0.3f, 0.6f, 0.5f, 0.5f, true),
                new Box(0f, 2.75f, 0f, 1.0f, 0.4f, 0.12f, false),
            },
        };

        private readonly Transform parent;
        private readonly GameObject[] prefabs = new GameObject[MODEL_IDS.Length];
        private readonly Material concrete;
        private readonly Material ringMaterial;
        private GameObject[] roots;
        private UnitVisual[] visuals;
        private Material[] teamMaterials;
        private LineRenderer[] rings;
        private LineRenderer[] ringBacks;
        private uint[] colourNow;
        private bool disposed;
        private readonly System.Collections.Generic.List<GameObject> seepMarks = new System.Collections.Generic.List<GameObject>();
        private Material seepMaterial;  // the pebbles
        private readonly System.Collections.Generic.List<Material> seepStains = new System.Collections.Generic.List<Material>();

        public PointViews(Transform parent)
        {
            if (parent == null) throw new System.InvalidOperationException("PointViews: the parent transform is null. MatchBoot must give the match root.");
            this.parent = parent;
            for (int k = 0; k < MODEL_IDS.Length; k++) prefabs[k] = Resources.Load<GameObject>(RESOURCES + MODEL_IDS[k]);
            concrete = MatchResources.CopyMaterial(MatchMaterials.SLAB);
            concrete.SetColor(MatchMaterials.LIT_BASE_COLOR, new Color(0.56f, 0.55f, 0.51f));
            ringMaterial = MatchResources.CopyMaterial(MatchMaterials.OVERLAY);
        }

        /// Once per frame, after MatchApp.Frame. The first call with points makes the views; null hides them.
        public void Apply(PointFeed points)
        {
            if (disposed) throw new System.InvalidOperationException("PointViews: Apply after Dispose. MatchBoot must make a new view for a new match.");
            if (points == null || points.count == 0)
            {
                if (roots != null) for (int k = 0; k < roots.Length; k++) roots[k].SetActive(false);
                return;
            }
            if (roots == null) Make(points);
            if (points.count != roots.Length)
            {
                throw new System.InvalidOperationException("PointViews: the feed has " + points.count + " points, but the view made " + roots.Length + ".");
            }
            for (int k = 0; k < roots.Length; k++)
            {
                if (!roots[k].activeSelf) roots[k].SetActive(true);
                if (visuals[k] != null) visuals[k].Spin(Time.timeSinceLevelLoad); // the Radar Mast's antenna; view only
                Vector3 at = new Vector3((float)points.x[k], (float)points.y[k], (float)points.z[k]);
                roots[k].transform.position = at;
                if (colourNow[k] != points.ownerColour[k])
                {
                    colourNow[k] = points.ownerColour[k];
                    Color colour = ToColor(colourNow[k]);
                    if (visuals[k] != null) visuals[k].SetTeamColor(colour);
                    else if (teamMaterials[k] != null) teamMaterials[k].SetColor(MatchMaterials.LIT_BASE_COLOR, colour);
                }
                bool shown = points.ringShown[k];
                rings[k].enabled = shown;
                ringBacks[k].enabled = shown;
                if (!shown) continue;
                SetArc(ringBacks[k], at, 1.0, new Color(0.05f, 0.05f, 0.06f, 0.55f));
                SetArc(rings[k], at, points.ringFraction[k], ToColor(points.ringColour[k]));
            }
        }

        /// Oil seeps (section 3.10): an oily stain on the ground at each seep, so a USA player sees where an Oil Well can
        /// stand. Each stain is its own small texture made here from the seep's tile (no downloads, the same every match):
        /// an irregular glossy black core, a brown rim, a soft brownish fade into the ground and a few droplets, on a mesh
        /// that follows the ground, alpha blended, with the gloss painted in; a few small dark pebbles sit around it. It is
        /// drawn before the fog, so the fog covers it, and stays under an Oil Well. Made once; null or empty draws nothing.
        public void ShowSeeps(Rts.Matches.MatchMapPlayer[] seeps, Rts.Play.Heightfield ground)
        {
            if (disposed || seepMarks.Count > 0 || seeps == null || seeps.Length == 0 || ground == null) return;
            seepMaterial = MatchResources.CopyMaterial(MatchMaterials.SLAB);
            seepMaterial.SetColor(MatchMaterials.LIT_BASE_COLOR, new Color(0.13f, 0.11f, 0.09f));
            seepMaterial.SetFloat(MatchMaterials.LIT_SMOOTHNESS, 0.35f);
            foreach (Rts.Matches.MatchMapPlayer seep in seeps)
            {
                float x = seep.tileX + 0.5f, z = seep.tileY + 0.5f;
                Material stainMaterial = StainMaterial(StainTexture(seep.tileX, seep.tileY));
                seepStains.Add(stainMaterial);
                GameObject stain = new GameObject("oil seep " + seep.tileX.ToString(CultureInfo.InvariantCulture) + "," + seep.tileY.ToString(CultureInfo.InvariantCulture));
                stain.transform.SetParent(parent, false);
                stain.AddComponent<MeshFilter>().sharedMesh = StainMesh(ground, x, z, SeepHash(seep.tileX, seep.tileY, 99) * 360f);
                MeshRenderer renderer = stain.AddComponent<MeshRenderer>();
                renderer.sharedMaterial = stainMaterial;
                renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                seepMarks.Add(stain);
                for (int k = 0; k < SEEP_PEBBLES; k++)
                {
                    float angle = (k + SeepHash(seep.tileX, seep.tileY, 10 + k) * 0.7f) * (2f * Mathf.PI / SEEP_PEBBLES);
                    float reach = 0.75f + 0.55f * SeepHash(seep.tileX, seep.tileY, 20 + k);
                    float size = 0.07f + 0.1f * SeepHash(seep.tileX, seep.tileY, 30 + k);
                    float px = x + reach * Mathf.Cos(angle), pz = z + reach * Mathf.Sin(angle);
                    GameObject pebble = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                    Object.Destroy(pebble.GetComponent<Collider>());
                    pebble.name = "seep pebble";
                    pebble.transform.SetParent(stain.transform, true);
                    pebble.transform.position = new Vector3(px, (float)ground.HeightAt(px, pz) + size * 0.15f, pz);
                    pebble.transform.rotation = Quaternion.Euler(0f, angle * Mathf.Rad2Deg, 0f);
                    pebble.transform.localScale = new Vector3(size * 1.3f, size * 0.6f, size);
                    pebble.GetComponent<Renderer>().sharedMaterial = seepMaterial;
                }
            }
        }

        private const int SEEP_TEXTURE = 128;
        private const int SEEP_GRID = 12;          // mesh cells per side
        private const float SEEP_HALF = 1.9f;      // half the stain's side, in tiles
        private const float SEEP_LIFT = 0.025f;    // over the ground, against z-fighting
        private const int SEEP_PEBBLES = 4;
        private const int SEEP_DROPLETS = 5;
        /// Before the fog (2900) and after the ground: the fog covers the stain.
        private const int SEEP_QUEUE = 2460;

        /// A value in [0, 1) from a seep tile and a salt: a fixed integer hash, the same on every machine.
        private static float SeepHash(int tileX, int tileY, int salt)
        {
            uint h = (uint)tileX * 73856093u ^ (uint)tileY * 19349663u ^ (uint)salt * 83492791u;
            h ^= h >> 13;
            h *= 0x5bd1e995u;
            h ^= h >> 15;
            return (h & 0xFFFFFF) / 16777216f;
        }

        /// The stain picture of one seep, sRGB with alpha. The alpha is also the gloss: the wet core shines, the rim does not.
        private static Texture2D StainTexture(int tileX, int tileY)
        {
            float[] lobeAmp = new float[3], lobePhase = new float[3];
            int[] lobeCount = { 2, 3, 5 };
            for (int k = 0; k < 3; k++)
            {
                lobeAmp[k] = (0.04f + 0.07f * SeepHash(tileX, tileY, k)) / (k + 1);
                lobePhase[k] = SeepHash(tileX, tileY, 3 + k) * 2f * Mathf.PI;
            }
            Vector2[] drops = new Vector2[SEEP_DROPLETS];
            float[] dropSize = new float[SEEP_DROPLETS];
            for (int k = 0; k < SEEP_DROPLETS; k++)
            {
                float a = SeepHash(tileX, tileY, 40 + k) * 2f * Mathf.PI, r = 0.5f + 0.2f * SeepHash(tileX, tileY, 50 + k);
                drops[k] = new Vector2(r * Mathf.Cos(a), r * Mathf.Sin(a));
                dropSize[k] = 0.025f + 0.04f * SeepHash(tileX, tileY, 60 + k);
            }
            Color core = new Color(0.035f, 0.03f, 0.028f), rim = new Color(0.17f, 0.11f, 0.06f), soil = new Color(0.33f, 0.24f, 0.15f);
            Color[] pixels = new Color[SEEP_TEXTURE * SEEP_TEXTURE];
            for (int py = 0; py < SEEP_TEXTURE; py++)
            {
                for (int px = 0; px < SEEP_TEXTURE; px++)
                {
                    float u = (px + 0.5f) / SEEP_TEXTURE * 2f - 1f, v = (py + 0.5f) / SEEP_TEXTURE * 2f - 1f;
                    float angle = Mathf.Atan2(v, u);
                    float edge = 0.42f;
                    for (int k = 0; k < 3; k++) edge += lobeAmp[k] * Mathf.Sin(lobeCount[k] * angle + lobePhase[k]);
                    // Fine ragged edge and mottling: a small fixed noise, then the distance in edge radii.
                    float grain = Mathf.PerlinNoise(u * 6f + tileX * 0.37f, v * 6f + tileY * 0.53f);
                    float d = Mathf.Sqrt(u * u + v * v) / (edge * (0.9f + 0.2f * grain));
                    for (int k = 0; k < SEEP_DROPLETS; k++)
                    {
                        float dd = Vector2.Distance(new Vector2(u, v), drops[k]) / dropSize[k];
                        d = Mathf.Min(d, 0.6f + dd * 0.45f);
                    }
                    Color c;
                    float alpha;
                    if (d < 0.7f) { c = core; alpha = 0.97f; }
                    else if (d < 1f) { float t = (d - 0.7f) / 0.3f; c = Color.Lerp(core, rim, t); alpha = Mathf.Lerp(0.97f, 0.7f, t); }
                    else { float t = Mathf.Clamp01((d - 1f) / 0.75f); c = Color.Lerp(rim, soil, t); alpha = 0.7f * (1f - t) * (1f - t); }
                    // A faint sheen of lighter streaks in the wet core.
                    // The material is unlit: the wet gloss is painted in, a soft cool highlight off the centre and faint
                    // lighter streaks in the core.
                    if (d < 0.8f)
                    {
                        c = Color.Lerp(c, new Color(0.12f, 0.12f, 0.13f), 0.6f * Mathf.Clamp01(grain - 0.55f));
                        float hx = u + 0.12f, hy = v - 0.1f;
                        float shine = Mathf.Exp(-(hx * hx * 30f + hy * hy * 80f));
                        c = Color.Lerp(c, new Color(0.42f, 0.42f, 0.44f), 0.55f * shine * (1f - d / 0.8f));
                    }
                    float border = Mathf.Clamp01((1f - Mathf.Max(Mathf.Abs(u), Mathf.Abs(v))) * 8f);
                    c.a = alpha * border;
                    pixels[py * SEEP_TEXTURE + px] = c;
                }
            }
            Texture2D texture = new Texture2D(SEEP_TEXTURE, SEEP_TEXTURE, TextureFormat.RGBA32, true);
            texture.name = "oil seep stain";
            texture.wrapMode = TextureWrapMode.Clamp;
            texture.SetPixels(pixels);
            texture.Apply(true, true);
            return texture;
        }

        /// The alpha-blended effect material (Particles/Unlit, as FxView uses) with the stain picture, drawn before the fog.
        private static Material StainMaterial(Texture2D texture)
        {
            Material m = LookMaterials.Make(LookMaterials.FX_ALPHA);
            m.SetTexture("_BaseMap", texture);
            m.SetColor(MatchMaterials.LIT_BASE_COLOR, Color.white);
            m.renderQueue = SEEP_QUEUE;
            return m;
        }

        /// A square grid centred on (x, z), turned by `yawDegrees`, each vertex just over the ground.
        private static Mesh StainMesh(Rts.Play.Heightfield ground, float x, float z, float yawDegrees)
        {
            int n = SEEP_GRID + 1;
            Vector3[] vertices = new Vector3[n * n];
            Vector2[] uvs = new Vector2[n * n];
            Quaternion yaw = Quaternion.Euler(0f, yawDegrees, 0f);
            for (int j = 0; j < n; j++)
            {
                for (int i = 0; i < n; i++)
                {
                    float u = (float)i / SEEP_GRID, v = (float)j / SEEP_GRID;
                    Vector3 offset = yaw * new Vector3((u * 2f - 1f) * SEEP_HALF, 0f, (v * 2f - 1f) * SEEP_HALF);
                    float wx = x + offset.x, wz = z + offset.z;
                    vertices[j * n + i] = new Vector3(wx, (float)ground.HeightAt(wx, wz) + SEEP_LIFT, wz);
                    uvs[j * n + i] = new Vector2(u, v);
                }
            }
            int[] triangles = new int[SEEP_GRID * SEEP_GRID * 6];
            int t = 0;
            for (int j = 0; j < SEEP_GRID; j++)
            {
                for (int i = 0; i < SEEP_GRID; i++)
                {
                    int a = j * n + i;
                    triangles[t++] = a; triangles[t++] = a + n; triangles[t++] = a + 1;
                    triangles[t++] = a + 1; triangles[t++] = a + n; triangles[t++] = a + n + 1;
                }
            }
            Color32[] colours = new Color32[n * n];
            for (int k = 0; k < colours.Length; k++) colours[k] = new Color32(255, 255, 255, 255);
            Mesh mesh = new Mesh { name = "oil seep stain", vertices = vertices, uv = uvs, colors32 = colours, triangles = triangles };
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            return mesh;
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            foreach (GameObject stain in seepMarks)
            {
                if (stain != null && stain.GetComponent<MeshFilter>() != null) WorldViewParts.DestroyIfAlive(stain.GetComponent<MeshFilter>().sharedMesh);
                WorldViewParts.DestroyIfAlive(stain);
            }
            foreach (Material stainMaterial in seepStains)
            {
                if (stainMaterial != null) WorldViewParts.DestroyIfAlive(stainMaterial.GetTexture("_BaseMap"));
                WorldViewParts.DestroyIfAlive(stainMaterial);
            }
            WorldViewParts.DestroyIfAlive(seepMaterial);
            if (roots != null) for (int k = 0; k < roots.Length; k++) WorldViewParts.DestroyIfAlive(roots[k]);
            if (teamMaterials != null) for (int k = 0; k < teamMaterials.Length; k++) WorldViewParts.DestroyIfAlive(teamMaterials[k]);
            WorldViewParts.DestroyIfAlive(concrete);
            WorldViewParts.DestroyIfAlive(ringMaterial);
        }

        private void Make(PointFeed points)
        {
            int n = points.count;
            roots = new GameObject[n];
            visuals = new UnitVisual[n];
            teamMaterials = new Material[n];
            rings = new LineRenderer[n];
            ringBacks = new LineRenderer[n];
            colourNow = new uint[n];
            for (int k = 0; k < n; k++)
            {
                int kind = points.kind[k] == ConstantsModule.POINT_RADAR ? 1 : 0;
                GameObject root = new GameObject("point " + k.ToString(CultureInfo.InvariantCulture) + " " + MODEL_IDS[kind]);
                root.transform.SetParent(parent, false);
                roots[k] = root;
                if (prefabs[kind] != null)
                {
                    GameObject copy = Object.Instantiate(prefabs[kind], root.transform, false);
                    LookModels.Apply(copy, true);
                    visuals[k] = copy.GetComponent<UnitVisual>();
                }
                else MakePlaceholder(k, kind, root.transform);
                ringBacks[k] = MakeRing(root.transform, "ring back");
                rings[k] = MakeRing(root.transform, "ring");
                colourNow[k] = 0;
            }
        }

        private void MakePlaceholder(int k, int kind, Transform root)
        {
            teamMaterials[k] = MatchResources.CopyMaterial(MatchMaterials.SLAB);
            Box[] boxes = PLACEHOLDERS[kind];
            for (int b = 0; b < boxes.Length; b++)
            {
                GameObject box = GameObject.CreatePrimitive(PrimitiveType.Cube);
                Object.Destroy(box.GetComponent<Collider>());
                box.transform.SetParent(root, false);
                box.transform.localPosition = boxes[b].centre;
                box.transform.localScale = boxes[b].size;
                box.GetComponent<Renderer>().sharedMaterial = boxes[b].team ? teamMaterials[k] : concrete;
            }
        }

        private LineRenderer MakeRing(Transform root, string name)
        {
            GameObject ring = new GameObject(name);
            ring.transform.SetParent(root, false);
            LineRenderer line = ring.AddComponent<LineRenderer>();
            line.sharedMaterial = ringMaterial;
            line.useWorldSpace = true;
            line.widthMultiplier = RING_WIDTH;
            line.numCapVertices = 2;
            line.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            line.receiveShadows = false;
            line.enabled = false;
            return line;
        }

        /// An arc from the top of the circle (+z), clockwise as seen from above, over `fraction` of a turn.
        private static void SetArc(LineRenderer line, Vector3 centre, double fraction, Color colour)
        {
            int steps = Mathf.Max(1, Mathf.CeilToInt((float)(RING_SEGMENTS * fraction)));
            line.positionCount = steps + 1;
            for (int s = 0; s <= steps; s++)
            {
                float angle = (float)fraction * 2f * Mathf.PI * s / steps;
                line.SetPosition(s, centre + new Vector3(Mathf.Sin(angle) * RING_RADIUS, RING_LIFT, Mathf.Cos(angle) * RING_RADIUS));
            }
            line.startColor = colour;
            line.endColor = colour;
        }

        private static Color ToColor(uint rgba)
        {
            return new Color32((byte)(rgba >> 24), (byte)(rgba >> 16), (byte)(rgba >> 8), (byte)rgba);
        }
    }
}
