// The resource nodes (docs/unity/unity-layer.md, section 7, part "feed"): one deposit per node of the map file, made
// at the first Apply. A deposit is a copy of the prefab that DepositAssets made from a Codex model with four stage
// groups (Full, TwoThirds, OneThird, Empty, docs/art/briefs/ore-deposit.md): an ore outcrop on the desert maps, a
// salvage dump on a city map. The stage follows the remembered share of the node's amount; a node seen empty shows
// its scraped pit. When the prefab is missing, the old crystal piles of MatchFeed.CRYSTAL_PIECES show instead.
// It holds no rule: which deposits show, where, how full and how turned come from Rts.Run.MatchFeed.
using System.Globalization;
using Rts.Run;
using UnityEngine;

namespace Rts.Game
{
    public sealed class ResourceViews
    {
        public const string RESOURCES = "Rts/Deposits/";
        public const string ORE = "ore-deposit-codex";
        public const string SALVAGE = "salvage-dump-codex";
        /// The stage groups of a deposit model, from full to empty.
        public static readonly string[] STAGES = { "Full", "TwoThirds", "OneThird", "Empty" };

        private readonly Transform parent;
        /// The deposit prefab; null: the crystal piles.
        private readonly GameObject deposit;
        private Transform[][] stages;
        private int[] stageNow;
        // Indexed by the MatchMaterials index; only the entries that CRYSTAL_PIECES names are set.
        private readonly Material[] crystalMaterials = new Material[MatchMaterials.COUNT];
        private GameObject[] piles;
        private bool[] shownNow;
        private bool disposed;

        /// The stage of a node: Full above 2/3 of its amount, TwoThirds above 1/3, OneThird above 0, Empty when seen spent.
        public static int StageOf(double amount, bool spent)
        {
            if (spent || amount <= 0) return 3;
            if (amount > 2.0 / 3.0) return 0;
            return amount > 1.0 / 3.0 ? 1 : 2;
        }

        /// The deposit model of a map: the salvage dump on a city map, else the ore deposit.
        public static string ModelOf(bool city)
        {
            return city ? SALVAGE : ORE;
        }

        /// Loads the deposit prefab of the map (ModelOf(city)); without it, makes copies of the materials that the
        /// boxes of MatchFeed.CRYSTAL_PIECES name.
        public ResourceViews(Transform parent, bool city = false)
        {
            if (parent == null) throw new System.InvalidOperationException("ResourceViews: the parent transform is null. MatchBoot must give the match root.");
            this.parent = parent;
            deposit = Resources.Load<GameObject>(RESOURCES + ModelOf(city));
            if (deposit != null) return;
            Debug.LogWarning("ResourceViews: no deposit prefab " + RESOURCES + ModelOf(city) + "; the crystal piles show. Run " + MatchResources.MENU_MODELS + ".");
            try
            {
                CrystalPiece[] pieces = MatchFeed.CRYSTAL_PIECES;
                for (int p = 0; p < pieces.Length; p++)
                {
                    int material = pieces[p].material;
                    if (material < 0 || material >= crystalMaterials.Length)
                    {
                        throw new System.InvalidOperationException("ResourceViews: the crystal piece " + p + " names the material index " + material
                            + ", which is outside MatchMaterials (0 to " + (crystalMaterials.Length - 1) + ").");
                    }
                    if (crystalMaterials[material] == null)
                    {
                        // The look: glassy crystals with an inner glow that the bloom picks up.
                        Material copy = MatchResources.CopyMaterial(material);
                        Color baseColour = copy.GetColor(MatchMaterials.LIT_BASE_COLOR);
                        copy.SetFloat(MatchMaterials.LIT_SMOOTHNESS, 0.88f);
                        copy.EnableKeyword("_EMISSION");
                        copy.globalIlluminationFlags = MaterialGlobalIlluminationFlags.None;
                        copy.SetColor("_EmissionColor", baseColour * 0.55f);
                        crystalMaterials[material] = copy;
                    }
                }
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        /// Once per frame, after MatchApp.Frame. The first call with resources makes resources.count piles;
        /// a later call with another count throws. Null resources hide every pile (the feed part is off).
        public void Apply(FeedResources resources)
        {
            if (disposed) throw new System.InvalidOperationException("ResourceViews: Apply after Dispose. MatchBoot must make a new view for a new match.");
            if (resources == null)
            {
                if (piles != null)
                {
                    for (int i = 0; i < piles.Length; i++) SetShown(i, false);
                }
                return;
            }
            if (piles == null) MakePiles(resources.count);
            if (resources.count != piles.Length)
            {
                throw new System.InvalidOperationException("ResourceViews: the feed has " + resources.count + " resource nodes, but the view made "
                    + piles.Length + " piles. MatchBoot must make a new view for a new match.");
            }
            for (int i = 0; i < piles.Length; i++)
            {
                if (deposit != null)
                {
                    bool seen = resources.shown[i] || resources.spent[i];
                    SetShown(i, seen);
                    if (!seen) continue;
                    piles[i].transform.SetPositionAndRotation(
                        new Vector3((float)resources.x[i], (float)resources.y[i], (float)resources.z[i]),
                        Quaternion.Euler(0f, (float)resources.yawDegrees[i], 0f));
                    SetStage(i, StageOf(resources.amount[i], resources.spent[i]));
                    continue;
                }
                bool shown = resources.shown[i];
                SetShown(i, shown);
                if (!shown) continue;
                Transform pile = piles[i].transform;
                pile.SetPositionAndRotation(
                    new Vector3((float)resources.x[i], (float)resources.y[i], (float)resources.z[i]),
                    Quaternion.Euler(0f, (float)resources.yawDegrees[i], 0f));
                float scale = (float)resources.scale[i];
                pile.localScale = new Vector3(scale, scale, scale);
            }
        }

        /// Destroys every pile (with its boxes) and the material copies.
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (piles != null)
            {
                for (int i = 0; i < piles.Length; i++) WorldViewParts.DestroyIfAlive(piles[i]);
            }
            for (int m = 0; m < crystalMaterials.Length; m++) WorldViewParts.DestroyIfAlive(crystalMaterials[m]);
        }

        /// One pile per node: an empty object named by the node index, with one unit cube per box of
        /// CRYSTAL_PIECES in pile space. Every pile starts hidden. The fields are set only when every pile
        /// is made; a failure destroys the piles made so far, so the next Apply tries again.
        private void MakePiles(int count)
        {
            if (deposit != null)
            {
                MakeDeposits(count);
                return;
            }
            GameObject[] made = new GameObject[count];
            CrystalPiece[] pieces = MatchFeed.CRYSTAL_PIECES;
            try
            {
                for (int i = 0; i < count; i++)
                {
                    GameObject pile = new GameObject(i.ToString(CultureInfo.InvariantCulture));
                    made[i] = pile;
                    pile.transform.SetParent(parent, false);
                    for (int p = 0; p < pieces.Length; p++)
                    {
                        CrystalPiece piece = pieces[p];
                        GameObject box = GameObject.CreatePrimitive(PrimitiveType.Cube);
                        Transform boxTransform = box.transform;
                        boxTransform.SetParent(pile.transform, false);
                        boxTransform.localPosition = new Vector3((float)piece.x, (float)piece.y, (float)piece.z);
                        boxTransform.localRotation = Quaternion.Euler((float)piece.rxDegrees, (float)piece.ryDegrees, (float)piece.rzDegrees);
                        boxTransform.localScale = new Vector3((float)piece.width, (float)piece.height, (float)piece.depth);
                        box.GetComponent<Renderer>().sharedMaterial = crystalMaterials[piece.material];
                    }
                    pile.SetActive(false);
                }
            }
            catch
            {
                for (int i = 0; i < made.Length; i++) WorldViewParts.DestroyIfAlive(made[i]);
                throw;
            }
            piles = made;
            shownNow = new bool[count];
        }

        /// One copy of the deposit prefab per node, named by the node index, every stage hidden until SetStage.
        private void MakeDeposits(int count)
        {
            GameObject[] made = new GameObject[count];
            Transform[][] groups = new Transform[count][];
            try
            {
                for (int i = 0; i < count; i++)
                {
                    GameObject copy = Object.Instantiate(deposit, parent, false);
                    copy.name = i.ToString(CultureInfo.InvariantCulture);
                    made[i] = copy;
                    LookModels.Apply(copy);
                    groups[i] = new Transform[STAGES.Length];
                    for (int s = 0; s < STAGES.Length; s++)
                    {
                        groups[i][s] = FindDeep(copy.transform, STAGES[s]);
                        if (groups[i][s] == null) throw new System.InvalidOperationException("ResourceViews: the deposit model has no stage group " + STAGES[s] + ".");
                        groups[i][s].gameObject.SetActive(false);
                    }
                    copy.SetActive(false);
                }
            }
            catch
            {
                for (int i = 0; i < made.Length; i++) WorldViewParts.DestroyIfAlive(made[i]);
                throw;
            }
            piles = made;
            stages = groups;
            stageNow = new int[count];
            for (int i = 0; i < count; i++) stageNow[i] = -1;
            shownNow = new bool[count];
        }

        private void SetStage(int i, int stage)
        {
            if (stageNow[i] == stage) return;
            if (stageNow[i] >= 0) stages[i][stageNow[i]].gameObject.SetActive(false);
            stages[i][stage].gameObject.SetActive(true);
            stageNow[i] = stage;
        }

        private static Transform FindDeep(Transform root, string name)
        {
            if (root.name == name) return root;
            for (int c = 0; c < root.childCount; c++)
            {
                Transform found = FindDeep(root.GetChild(c), name);
                if (found != null) return found;
            }
            return null;
        }

        private void SetShown(int i, bool shown)
        {
            if (shownNow[i] == shown) return;
            piles[i].SetActive(shown);
            shownNow[i] = shown;
        }
    }
}
