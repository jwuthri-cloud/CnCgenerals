// The placement ghost of the Unity build (new): a see-through copy of the building that is being placed, at the tile
// under the pointer, tinted green when it can go there, red when it cannot and grey while the answer is pending. The
// overlay draws the footprint's outline and the build range (SelectionMarks.GhostFrame, BuildRange).
using Rts.Play;
using Rts.Run;
using UnityEngine;
using UnityEngine.Rendering;

namespace Rts.Game
{
    public sealed class PlacementView
    {
        private static readonly Color OK = new Color(0.35f, 1f, 0.5f, 0.38f);
        private static readonly Color BLOCKED = new Color(1f, 0.28f, 0.22f, 0.42f);
        private static readonly Color PENDING = new Color(0.8f, 0.82f, 0.85f, 0.3f);

        private readonly Transform parent;
        private readonly string[] typeIds;
        private readonly Material material;
        private readonly FootprintGround level = new FootprintGround();
        private GameObject ghost;
        private int ghostType = -1;

        /// parent: the match root. typeIds: MatchFeed.typeIds, for the prefabs.
        public PlacementView(Transform parent, string[] typeIds)
        {
            this.parent = parent;
            this.typeIds = typeIds;
            // The alpha-blended particle material: unlit, both faces, no depth write, above the fog.
            material = LookMaterials.Make(LookMaterials.FX_ALPHA);
            material.SetTexture("_BaseMap", Texture2D.whiteTexture);
        }

        /// Once per frame. Shows the ghost in place mode with a tile, hides it otherwise.
        public void Apply(Mode mode, Heightfield ground)
        {
            GhostState state = mode == null ? null : SelectionMarks.GhostOf(mode);
            if (state == null)
            {
                if (ghost != null) ghost.SetActive(false);
                return;
            }
            if (ghostType != mode.typeIndex) Make(mode.typeIndex);
            ghost.SetActive(true);
            FootprintModule.FootprintGround_(ground.HeightAt, state.tileX, state.tileY, state.footprint, level);
            ghost.transform.SetPositionAndRotation(
                new Vector3(state.tileX + state.footprint / 2f, (float)(level.max + FootprintModule.SLAB_RISE), state.tileY + state.footprint / 2f),
                Quaternion.identity);
            material.SetColor("_BaseColor", state.state == "ok" ? OK : state.state == "blocked" ? BLOCKED : PENDING);
        }

        private void Make(int typeIndex)
        {
            if (ghost != null) Object.Destroy(ghost);
            ghost = Object.Instantiate(MatchResources.LoadPrefab(typeIds[typeIndex]), parent, false);
            ghost.name = "PlacementGhost";
            ghostType = typeIndex;
            foreach (Renderer r in ghost.GetComponentsInChildren<Renderer>(true))
            {
                Material[] shared = new Material[r.sharedMaterials.Length];
                for (int i = 0; i < shared.Length; i++) shared[i] = material;
                r.sharedMaterials = shared;
                r.shadowCastingMode = ShadowCastingMode.Off;
                r.receiveShadows = false;
            }
        }

        public void Dispose()
        {
            if (ghost != null) Object.Destroy(ghost);
            ghost = null;
            WorldViewParts.DestroyIfAlive(material);
        }
    }
}
