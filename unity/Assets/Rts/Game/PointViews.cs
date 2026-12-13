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
        private Material seepMaterial;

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

        /// Oil seeps (section 3.10): a dark, flat stain over the 2 x 2 tiles of each seep, so a USA player sees where an
        /// Oil Well can stand (the build ghost covers one seep tile). Made once; null or empty draws nothing.
        public void ShowSeeps(Rts.Matches.MatchMapPlayer[] seeps, Rts.Play.Heightfield ground)
        {
            if (disposed || seepMarks.Count > 0 || seeps == null || seeps.Length == 0 || ground == null) return;
            seepMaterial = MatchResources.CopyMaterial(MatchMaterials.SLAB);
            seepMaterial.SetColor(MatchMaterials.LIT_BASE_COLOR, new Color(0.07f, 0.06f, 0.05f));
            foreach (Rts.Matches.MatchMapPlayer seep in seeps)
            {
                GameObject stain = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
                Object.Destroy(stain.GetComponent<Collider>());
                stain.name = "oil seep " + seep.tileX.ToString(CultureInfo.InvariantCulture) + "," + seep.tileY.ToString(CultureInfo.InvariantCulture);
                stain.transform.SetParent(parent, false);
                float x = seep.tileX + 0.5f, z = seep.tileY + 0.5f;
                stain.transform.position = new Vector3(x, (float)ground.HeightAt(x, z) + 0.03f, z);
                stain.transform.localScale = new Vector3(1.7f, 0.02f, 1.7f);
                stain.GetComponent<Renderer>().sharedMaterial = seepMaterial;
                seepMarks.Add(stain);
            }
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            foreach (GameObject stain in seepMarks) WorldViewParts.DestroyIfAlive(stain);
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
