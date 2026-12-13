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
        /// The state nodes of a building (by name, ModelPipeline): "Scaffold" shows while it is built, "Rubble" is the
        /// destroyed state. Both are hidden in the prefab. Null when the model has no such node.
        public GameObject scaffold;
        public GameObject rubble;
        /// Cosmetic parts that turn (radar, dish, fans, wheels): each turns about spinAxes[i], in its own space, at
        /// spinDegrees[i] per second. The look only: nothing here reaches the simulation.
        public Transform[] spinners = new Transform[0];
        public Vector3[] spinAxes = new Vector3[0];
        public float[] spinDegrees = new float[0];
        /// An aircraft's landing gear (shown only near the ground); null when the model has none.
        public GameObject gear;
        /// An air building's jet pads, Pad1 first: where its docked jets park. Empty for every other model.
        public Transform[] pads = new Transform[0];

        /// Shows the landing gear only near the ground.
        public void ShowGear(bool down)
        {
            if (gear != null && gear.activeSelf != down) gear.SetActive(down);
        }

        private MaterialPropertyBlock block;
        private Quaternion[] spinRest;

        /// Shows the scaffold while the structure is built.
        public void ShowConstruction(bool building)
        {
            if (scaffold != null && scaffold.activeSelf != building) scaffold.SetActive(building);
        }

        /// Turns the spinners to their angle at `seconds` of a shared clock.
        public void Spin(double seconds)
        {
            if (spinners.Length == 0) return;
            if (spinRest == null)
            {
                spinRest = new Quaternion[spinners.Length];
                for (int i = 0; i < spinners.Length; i++) spinRest[i] = spinners[i].localRotation;
            }
            for (int i = 0; i < spinners.Length; i++)
            {
                float angle = (float)((seconds * spinDegrees[i]) % 360.0);
                spinners[i].localRotation = spinRest[i] * Quaternion.AngleAxis(angle, spinAxes[i]);
            }
        }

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
