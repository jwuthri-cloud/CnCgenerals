// The component on the root of each generated unit prefab (docs/unity/unity-layer.md, section 5).
// The editor script ModelPipeline fills it in. The front of the model points along +x of the root,
// the centre of its horizontal box is on the root's origin, and its lowest point is at y = 0.
using UnityEngine;

namespace Rts.Game
{
    public sealed class UnitVisual : MonoBehaviour
    {
        /// The colour properties that a material may have, in the order of the search:
        /// the shaders of the glTF importer, the Universal Render Pipeline's Lit shader, the built-in shaders.
        private static readonly string[] COLOR_PROPERTIES = { "baseColorFactor", "_BaseColor", "_Color" };

        public string typeId;
        public string modelId;
        /// The node that turns with the aim; null when no part turns.
        public Transform turret;
        /// Each renderer with a material slot that takes the army colour, once per slot.
        public Renderer[] teamRenderers = new Renderer[0];
        /// The material slot of each entry of teamRenderers (the same length).
        public int[] teamMaterialIndices = new int[0];
        public AnimationClip idle;
        public AnimationClip walk;
        public AnimationClip fire;
        /// The Animation component that plays idle, walk and fire: the one on the object that the paths of the
        /// clips are relative to. It does not play on its own (playAutomatically is false). Null when the model
        /// has no clips.
        public Animation clipPlayer;
        /// True when this prefab is a plain box of the type's size: the model failed to load, or units.json
        /// gives the type no model.
        public bool placeholder;

        private MaterialPropertyBlock block;

        /// Gives every team material slot the army colour. The colour replaces the material's base colour
        /// (the browser build makes it white and multiplies it by the army colour, which is the same).
        /// A property block is used, so the shared materials of the model file stay as they are.
        public void SetTeamColor(Color color)
        {
            if (teamRenderers.Length != teamMaterialIndices.Length)
            {
                throw new System.InvalidOperationException(name + ": teamRenderers and teamMaterialIndices differ in length");
            }
            if (block == null) block = new MaterialPropertyBlock();
            // Army paint, not plastic: the army colour pulled toward a dark olive grey, so it reads as team but not as a toy.
            color = Color.Lerp(new Color(0.24f, 0.25f, 0.22f), color, 0.62f);
            for (int i = 0; i < teamRenderers.Length; i++)
            {
                Renderer target = teamRenderers[i];
                int slot = teamMaterialIndices[i];
                if (target == null) throw new System.InvalidOperationException(name + ": team renderer " + i + " is missing");
                Material[] materials = target.sharedMaterials;
                if (slot < 0 || slot >= materials.Length || materials[slot] == null)
                {
                    throw new System.InvalidOperationException(name + ": renderer " + target.name + " has no material in slot " + slot);
                }
                string property = ColorProperty(materials[slot]);
                if (property == null)
                {
                    Debug.LogWarning(name + ": the material " + materials[slot].name + " has none of the colour properties " + string.Join(", ", COLOR_PROPERTIES));
                    continue;
                }
                target.GetPropertyBlock(block, slot);
                block.SetColor(property, color);
                target.SetPropertyBlock(block, slot);
            }
        }

        private static string ColorProperty(Material material)
        {
            for (int i = 0; i < COLOR_PROPERTIES.Length; i++)
            {
                if (material.HasProperty(COLOR_PROPERTIES[i])) return COLOR_PROPERTIES[i];
            }
            return null;
        }
    }
}
