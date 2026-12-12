// The look of the models: each flat-coloured glTF material (no base colour texture, opaque) is swapped for a
// Rts/ModelGrime copy with the same colour, metal and roughness, so plain plastic-looking boxes get grain, dirt,
// dust from the ground and a fine bump. Textured and transparent materials stay. One copy per source material, shared
// by every instance; the team colour still goes through UnitVisual's property block (_BaseColor).
// Structures are also toned down (Retone): the bright orange panels of the sci-fi buildings turn to light sand and
// concrete, and the rest loses some colour, in their colour textures (a GPU blit through Hidden/Rts/Retone, once per texture)
// and in their flat colours. The model files stay as they are.
// Also here: the concrete pad material, the ground decals (dirt apron, contact blob) and the look scale of units.
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace Rts.Game
{
    public static class LookModels
    {
        public const string SHADER = "Rts/ModelGrime";
        private static readonly Dictionary<Material, Material> copies = new Dictionary<Material, Material>();
        private static readonly Dictionary<Material, Material> retoned = new Dictionary<Material, Material>();
        private static readonly Dictionary<Texture, RenderTexture> retonedTextures = new Dictionary<Texture, RenderTexture>();
        private static readonly Material[] decalMaterials = new Material[LookMaterials.COUNT];
        private static Material retone;
        private static bool retoneTried;

        /// The look scale of units against the buildings (visual only: rules, rings and bars keep their sizes). The
        /// model sizes of models.json make a soldier as tall as half a tank is long; these bring them nearer to life.
        /// A tank ends up about two fifths of a headquarters' width, so it still reads at the wide view.
        public const float VEHICLE_LOOK_SCALE = 0.92f;
        public const float INFANTRY_LOOK_SCALE = 0.74f;
        /// The light sand of the retone (hue, saturation share, value: the brightness is lifted toward 0.8) and how
        /// much colour the rest loses.
        private static readonly Vector4 OLIVE = new Vector4(0.11f, 0.32f, 0.82f, 1f);
        private const float DESATURATE = 0.3f;
        private static Material template;
        /// The ore in the harvesters' bins: the Codex trucks baked cyan crystals into their `Load` node. The deposits
        /// are dull iron ore now (docs/art/briefs/ore-deposit.md), so every `Load` gets this rusty, dark ore instead.
        public const string LOAD_NODE = "Load";
        private static readonly Color CARGO = new Color(0.33f, 0.2f, 0.14f);
        private static Material cargo;
        private static Texture2D grime;
        private static Texture2D bump;
        private static MaterialPropertyBlock block;

        /// Swaps the materials of every renderer under `root` and sets each renderer's ground height (the root's
        /// origin is the model's lowest point). Call once per instance, before UnitVisual.SetTeamColor.
        public static void Apply(GameObject root)
        {
            Apply(root, false);
        }

        /// As Apply(root); a structure is also toned down.
        public static void Apply(GameObject root, bool structure)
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
                    if (structure) swapped = Retone(swapped);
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

        /// Puts the ore material on every renderer under a node named LOAD_NODE (the harvesters' bins).
        public static void Cargo(GameObject root)
        {
            if (!Ready()) return;
            foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
            {
                if (t.name != LOAD_NODE) continue;
                if (cargo == null)
                {
                    cargo = new Material(template) { name = "Cargo" };
                    cargo.SetColor("_BaseColor", CARGO);
                    cargo.SetFloat("_Metallic", 0.3f);
                    cargo.SetFloat("_Smoothness", 0.28f);
                    if (cargo.HasProperty("_GrimeStrength")) cargo.SetFloat("_GrimeStrength", 1f);
                }
                foreach (Renderer renderer in t.GetComponentsInChildren<Renderer>(true))
                {
                    Material[] materials = renderer.sharedMaterials;
                    for (int i = 0; i < materials.Length; i++) materials[i] = cargo;
                    renderer.sharedMaterials = materials;
                }
            }
        }

        /// A concrete pad for the footprint of a structure (a unit cube scaled to the slab): the grime shader with
        /// dust toward its foot. A new material that the caller destroys.
        public static Material Pad(Color colour)
        {
            Ready();
            // The photo concrete when the saved material has its textures; its tint is relative to the photo's grey.
            Material concrete = LookMaterials.TryMake(LookMaterials.CONCRETE);
            if (concrete != null && concrete.GetTexture("_BaseMap") != null)
            {
                concrete.name = "Pad";
                concrete.SetColor("_BaseColor", colour * 1.9f);
                return concrete;
            }
            if (concrete != null) Object.Destroy(concrete);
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
            foreach (KeyValuePair<Material, Material> pair in retoned) if (pair.Value != pair.Key) Object.Destroy(pair.Value);
            retoned.Clear();
            foreach (RenderTexture texture in retonedTextures.Values) if (texture != null) { texture.Release(); Object.Destroy(texture); }
            retonedTextures.Clear();
            for (int k = 0; k < decalMaterials.Length; k++) { if (decalMaterials[k] != null) Object.Destroy(decalMaterials[k]); decalMaterials[k] = null; }
            if (retone != null) Object.Destroy(retone);
            retone = null;
            retoneTried = false;
            if (template != null) Object.Destroy(template);
            if (cargo != null) Object.Destroy(cargo);
            cargo = null;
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

        /// The toned-down copy of a structure material: its colour texture blitted through the retone, or its flat
        /// colour retoned. A transparent or unchanged material maps to itself.
        private static Material Retone(Material source)
        {
            if (source == null) return null;
            Material copy;
            if (retoned.TryGetValue(source, out copy)) return copy;
            copy = source;
            if (source.renderQueue <= 2500)
            {
                string[] slots = { "baseColorTexture", "_BaseMap", "_MainTex" };
                Texture colour = Texture(source, slots);
                if (colour != null)
                {
                    RenderTexture toned = RetoneTexture(colour);
                    if (toned != null)
                    {
                        copy = new Material(source);
                        copy.name = source.name + " (toned)";
                        foreach (string slot in slots) if (copy.HasProperty(slot) && copy.GetTexture(slot) == colour) copy.SetTexture(slot, toned);
                    }
                }
                else if (source.HasProperty("_BaseColor"))
                {
                    copy = new Material(source);
                    copy.name = source.name + " (toned)";
                    copy.SetColor("_BaseColor", RetoneColour(source.GetColor("_BaseColor")));
                }
            }
            retoned[source] = copy;
            return copy;
        }

        private static RenderTexture RetoneTexture(Texture source)
        {
            RenderTexture toned;
            if (retonedTextures.TryGetValue(source, out toned)) return toned;
            if (!retoneTried)
            {
                retoneTried = true;
                retone = LookMaterials.TryMake(LookMaterials.RETONE);
                if (retone != null) { retone.SetVector("_Olive", OLIVE); retone.SetFloat("_Desaturate", DESATURATE); }
            }
            if (retone == null) return null;
            toned = new RenderTexture(source.width, source.height, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            toned.name = source.name + " (toned)";
            toned.useMipMap = true;
            toned.autoGenerateMips = true;
            toned.wrapMode = source.wrapMode;
            toned.filterMode = FilterMode.Trilinear;
            toned.anisoLevel = 8;
            toned.Create();
            Graphics.Blit(source, toned, retone);
            retonedTextures[source] = toned;
            return toned;
        }

        /// The same tone change as Hidden/Rts/Retone, for an sRGB colour.
        public static Color RetoneColour(Color c)
        {
            float h, sat, v;
            Color.RGBToHSV(c, out h, out sat, out v);
            float hue = h > 0.5f ? h - 1f : h;
            float warm = (1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.05f, 0.1f, Mathf.Abs(hue - 0.06f)))) * Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.3f, 0.55f, sat));
            float value = Mathf.Lerp(v * OLIVE.z, Mathf.Lerp(OLIVE.z, v, 0.35f), OLIVE.w);
            Color olive = Color.HSVToRGB(OLIVE.x, OLIVE.y * sat, value);
            float grey = c.r * 0.299f + c.g * 0.587f + c.b * 0.114f;
            Color rest = Color.Lerp(c, new Color(grey, grey, grey, c.a), DESATURATE);
            Color result = Color.Lerp(rest, olive, warm);
            result.a = c.a;
            return result;
        }

        /// A ground decal under `parent`: `kind` one of LookMaterials.DECAL_*, `width` x `length` in world units across
        /// the ground, projecting `depth` units down from `top` above the parent's origin. Null when decals are not
        /// available (no saved material). The decal ignores the parent's scale.
        public static DecalProjector Decal(Transform parent, int kind, float width, float length, float top, float depth)
        {
            if (!LookMaterials.IsDecal(kind)) throw new System.ArgumentOutOfRangeException("kind");
            if (decalMaterials[kind] == null)
            {
                Material made = LookMaterials.TryMake(kind);
                if (made == null || made.GetTexture("Base_Map") == null)
                {
                    if (made != null) Object.Destroy(made);
                    return null;
                }
                decalMaterials[kind] = made;
            }
            GameObject holder = new GameObject(LookMaterials.NAMES[kind]);
            holder.transform.SetParent(parent, false);
            holder.transform.localPosition = new Vector3(0f, top, 0f);
            // A projector looks along its +z: turned to look down.
            holder.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
            DecalProjector projector = holder.AddComponent<DecalProjector>();
            projector.material = decalMaterials[kind];
            projector.scaleMode = DecalScaleMode.ScaleInvariant;
            projector.size = new Vector3(width, length, depth);
            projector.pivot = new Vector3(0f, 0f, depth * 0.5f);
            projector.drawDistance = 400f;
            projector.fadeScale = 0.9f;
            return projector;
        }

        /// The look scale of a unit model from its fitted size: taller than long is a soldier.
        public static float UnitLookScale(GameObject prefab)
        {
            Bounds bounds = BoundsOf(prefab);
            return bounds.size.y > Mathf.Max(bounds.size.x, bounds.size.z) ? INFANTRY_LOOK_SCALE : VEHICLE_LOOK_SCALE;
        }

        /// The bounds of every renderer under `root`, in the space of its parent; empty when it has none.
        public static Bounds BoundsOf(GameObject root)
        {
            Bounds bounds = new Bounds(root.transform.position, Vector3.zero);
            bool any = false;
            foreach (Renderer renderer in root.GetComponentsInChildren<Renderer>(true))
            {
                if (!(renderer is MeshRenderer) && !(renderer is SkinnedMeshRenderer)) continue;
                if (any) bounds.Encapsulate(renderer.bounds); else { bounds = renderer.bounds; any = true; }
            }
            return bounds;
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
