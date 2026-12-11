// The look of the models: each flat-coloured glTF material (no base colour texture, opaque) is swapped for a
// Rts/ModelGrime copy with the same colour, metal and roughness, so plain plastic-looking boxes get grain, dirt,
// dust from the ground and a fine bump. Textured and transparent materials stay. One copy per source material, shared
// by every instance; the team colour still goes through UnitVisual's property block (_BaseColor).
using System.Collections.Generic;
using UnityEngine;

namespace Rts.Game
{
    public static class LookModels
    {
        public const string SHADER = "Rts/ModelGrime";
        private static readonly Dictionary<Material, Material> copies = new Dictionary<Material, Material>();
        private static Material template;
        private static Texture2D grime;
        private static Texture2D bump;
        private static MaterialPropertyBlock block;

        /// Swaps the materials of every renderer under `root` and sets each renderer's ground height (the root's
        /// origin is the model's lowest point). Call once per instance, before UnitVisual.SetTeamColor.
        public static void Apply(GameObject root)
        {
            if (!Ready()) return;
            if (block == null) block = new MaterialPropertyBlock();
            foreach (Renderer renderer in root.GetComponentsInChildren<Renderer>(true))
            {
                if (!(renderer is MeshRenderer) && !(renderer is SkinnedMeshRenderer)) continue;
                Material[] materials = renderer.sharedMaterials;
                bool changed = false;
                for (int i = 0; i < materials.Length; i++)
                {
                    Material swapped = Swap(materials[i]);
                    if (swapped == materials[i]) continue;
                    materials[i] = swapped;
                    changed = true;
                }
                if (!changed) continue;
                renderer.sharedMaterials = materials;
                float ground = renderer.transform.InverseTransformPoint(root.transform.position).y;
                for (int i = 0; i < materials.Length; i++)
                {
                    renderer.GetPropertyBlock(block, i);
                    block.SetFloat("_GroundOS", ground);
                    renderer.SetPropertyBlock(block, i);
                }
            }
        }

        /// A concrete pad for the footprint of a structure (a unit cube scaled to the slab): the grime shader with
        /// dust toward its foot. A new material that the caller destroys.
        public static Material Pad(Color colour)
        {
            Ready();
            Material pad = new Material(template);
            pad.name = "Pad";
            pad.SetColor("_BaseColor", colour);
            pad.SetFloat("_Metallic", 0f);
            pad.SetFloat("_Smoothness", 0.18f);
            pad.SetFloat("_GrimeStrength", 0.8f);
            pad.SetFloat("_GrimeTiling", 3.5f);
            pad.SetFloat("_DustHeight", 0.35f);
            pad.SetFloat("_GroundOS", -0.5f);
            return pad;
        }

        /// Destroys the copies and the textures (a new match makes them again).
        public static void Dispose()
        {
            // A kept material maps to itself: it is the model file's asset, not ours to destroy.
            foreach (KeyValuePair<Material, Material> pair in copies) if (pair.Value != pair.Key) Object.Destroy(pair.Value);
            copies.Clear();
            if (template != null) Object.Destroy(template);
            if (grime != null) Object.Destroy(grime);
            if (bump != null) Object.Destroy(bump);
            template = null;
            grime = null;
            bump = null;
        }

        private static bool Ready()
        {
            if (template != null) return true;
            template = LookMaterials.Make(LookMaterials.MODEL);
            grime = GroundDetail.GrimeTexture(41);
            bump = GroundDetail.NormalTexture(43, 5f);
            template.SetTexture("_GrimeMap", grime);
            template.SetTexture("_GrimeNormal", bump);
            return true;
        }

        private static Material Swap(Material source)
        {
            if (source == null || source.shader == template.shader) return source;
            Material copy;
            if (copies.TryGetValue(source, out copy)) return copy;
            copy = source;
            if (source.renderQueue <= 2500 && Texture(source, "baseColorTexture", "_BaseMap", "_MainTex") == null)
            {
                copy = new Material(template);
                copy.name = source.name;
                Color colour = ColourOf(source);
                copy.SetColor("_BaseColor", colour);
                float metal = FloatOf(source, 0f, "metallicFactor", "_Metallic");
                float smooth = 1f - FloatOf(source, 0.6f, "roughnessFactor");
                if (source.HasProperty("_Smoothness") && !source.HasProperty("roughnessFactor")) smooth = source.GetFloat("_Smoothness");
                string lower = source.name.ToLowerInvariant();
                bool glass = lower.Contains("window") || lower.Contains("glass");
                // Glass: dark and shiny, no dirt. Everything else: painted metal, a little sheen.
                copy.SetFloat("_Metallic", glass ? 0.1f : Mathf.Clamp(metal, 0.15f, 0.6f));
                copy.SetFloat("_Smoothness", glass ? 0.9f : Mathf.Clamp(smooth, 0.25f, 0.55f));
                copy.SetFloat("_GrimeStrength", glass ? 0.1f : 0.6f);
            }
            copies[source] = copy;
            return copy;
        }

        private static Texture Texture(Material m, params string[] names)
        {
            foreach (string name in names) if (m.HasProperty(name) && m.GetTexture(name) != null) return m.GetTexture(name);
            return null;
        }

        private static Color ColourOf(Material m)
        {
            foreach (string name in new[] { "baseColorFactor", "_BaseColor", "_Color" }) if (m.HasProperty(name)) return m.GetColor(name);
            return Color.grey;
        }

        private static float FloatOf(Material m, float fallback, params string[] names)
        {
            foreach (string name in names) if (m.HasProperty(name)) return m.GetFloat(name);
            return fallback;
        }
    }
}
