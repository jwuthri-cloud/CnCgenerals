// The crystal piles of the resource nodes (docs/unity/unity-layer.md, section 7, part "feed").
// One pile per node of the map file, made at the first Apply from the boxes of MatchFeed.CRYSTAL_PIECES.
// It holds no rule: which piles show, where, how large and how turned come from Rts.Run.MatchFeed.
using System.Globalization;
using Rts.Run;
using UnityEngine;

namespace Rts.Game
{
    public sealed class ResourceViews
    {
        private readonly Transform parent;
        // Indexed by the MatchMaterials index; only the entries that CRYSTAL_PIECES names are set.
        private readonly Material[] crystalMaterials = new Material[MatchMaterials.COUNT];
        private GameObject[] piles;
        private bool[] shownNow;
        private bool disposed;

        /// Makes copies of the materials that the boxes of MatchFeed.CRYSTAL_PIECES name.
        public ResourceViews(Transform parent)
        {
            if (parent == null) throw new System.InvalidOperationException("ResourceViews: the parent transform is null. MatchBoot must give the match root.");
            this.parent = parent;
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

        private void SetShown(int i, bool shown)
        {
            if (shownNow[i] == shown) return;
            piles[i].SetActive(shown);
            shownNow[i] = shown;
        }
    }
}
