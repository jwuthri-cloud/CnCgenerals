// Pictures of the unit types for the HUD ("icon:<typeId>"): each prefab is drawn once, in a three-quarter view, into
// its own render texture, on a stage that only the icon camera sees (layer ICON_LAYER, far below the map).
// A studio of three point lights (a warm key, a cool rim from behind, a soft fill) lights the model; the lights are
// on only while a picture is drawn, and they reach no further than the stage. The picture is drawn at SIZE texels
// with a mip chain, so the 66 to 200 unit boxes of the HUD shrink it smoothly.
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace Rts.Game
{
    public sealed class UnitIcons
    {
        public const int ICON_LAYER = 31;
        private const int SIZE = 512;
        /// The samples per pixel of the draw; the result is resolved into the mip-mapped picture.
        private const int MSAA_SAMPLES = 8;
        private const string FIT_NODE = "Fit"; // Rts.Editor.ModelPipeline.FIT_NODE
        private static readonly Vector3 STAGE = new Vector3(0, -2000, 0);
        private static readonly Color TEAM = new Color32(0x3D, 0x8B, 0xFF, 0xFF);

        private readonly Dictionary<string, RenderTexture> icons = new Dictionary<string, RenderTexture>();
        private readonly GameObject stage;
        private readonly Camera camera;
        private readonly Light[] lights = new Light[3];
        /// Direction from the model (x right, y up, z towards the far side), colour and strength of each light.
        private static readonly Vector3[] LIGHT_DIRECTIONS = { new Vector3(0.9f, 0.9f, -0.6f), new Vector3(-0.8f, 0.7f, 1.0f), new Vector3(-0.6f, 0.1f, -1.0f) };
        private static readonly Color[] LIGHT_COLORS = { new Color(1f, 0.93f, 0.82f), new Color(0.55f, 0.78f, 1f), new Color(0.7f, 0.75f, 0.85f) };
        private static readonly float[] LIGHT_STRENGTHS = { 0.45f, 0.9f, 0.15f };

        public UnitIcons(Transform parent)
        {
            stage = new GameObject("Icon Stage");
            stage.transform.SetParent(parent, false);
            stage.transform.position = STAGE;
            GameObject cameraObject = new GameObject("Icon Camera");
            cameraObject.transform.SetParent(stage.transform, false);
            camera = cameraObject.AddComponent<Camera>();
            camera.enabled = false;
            camera.cullingMask = 1 << ICON_LAYER;
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(0, 0, 0, 0);
            camera.fieldOfView = 22f;
            camera.nearClipPlane = 0.05f;
            camera.farClipPlane = 400f;
            for (int i = 0; i < lights.Length; i++)
            {
                GameObject lightObject = new GameObject("Icon Light " + i);
                lightObject.transform.SetParent(stage.transform, false);
                Light light = lightObject.AddComponent<Light>();
                light.type = LightType.Point;
                light.color = LIGHT_COLORS[i];
                light.shadows = LightShadows.None;
                light.enabled = false;
                lights[i] = light;
            }
        }

        /// The picture of the type, drawn on first use. Null when the type has no prefab.
        public Texture Get(string typeId)
        {
            RenderTexture icon;
            if (icons.TryGetValue(typeId, out icon)) return icon;
            icon = Draw(typeId);
            icons[typeId] = icon;
            return icon;
        }

        public void Dispose()
        {
            foreach (RenderTexture icon in icons.Values)
            {
                if (icon != null) Object.Destroy(icon);
            }
            icons.Clear();
            if (stage != null) Object.Destroy(stage);
        }

        private RenderTexture Draw(string typeId)
        {
            GameObject prefab = Resources.Load<GameObject>(MatchResources.PREFABS + typeId);
            if (prefab == null) return null;
            GameObject unit = Object.Instantiate(prefab, stage.transform);
            unit.transform.localPosition = Vector3.zero;
            unit.transform.localRotation = Quaternion.Euler(0, -25f, 0);
            SetLayer(unit.transform);
            LookModels.Apply(unit);
            UnitVisual visual = unit.GetComponent<UnitVisual>();
            if (visual != null)
            {
                visual.SetTeamColor(TEAM);
                Transform fit = unit.transform.Find(FIT_NODE);
                if (visual.idle != null && fit != null && fit.childCount > 0) visual.idle.SampleAnimation(fit.GetChild(0).gameObject, 0f);
            }

            // Frame the bounds of the model from the front right and above.
            Bounds bounds = new Bounds(unit.transform.position, Vector3.zero);
            bool any = false;
            foreach (Renderer renderer in unit.GetComponentsInChildren<Renderer>())
            {
                if (!any) bounds = renderer.bounds;
                else bounds.Encapsulate(renderer.bounds);
                any = true;
            }
            float radius = Mathf.Max(0.3f, bounds.extents.magnitude);
            float distance = radius / Mathf.Sin(camera.fieldOfView * 0.5f * Mathf.Deg2Rad) * 0.74f;
            Vector3 direction = new Vector3(0.75f, 0.55f, -0.45f).normalized;
            camera.transform.position = bounds.center + direction * distance;
            camera.transform.rotation = Quaternion.LookRotation(bounds.center - camera.transform.position, Vector3.up);

            // Each light sits at 2.5 radii; its strength grows with the square of that, so a big building and a soldier
            // get the same light.
            float lightDistance = radius * 2.5f;
            for (int i = 0; i < lights.Length; i++)
            {
                lights[i].transform.position = bounds.center + LIGHT_DIRECTIONS[i].normalized * lightDistance;
                lights[i].range = lightDistance * 3f;
                lights[i].intensity = LIGHT_STRENGTHS[i] * lightDistance * lightDistance;
                lights[i].enabled = true;
            }

            RenderTexture icon = new RenderTexture(SIZE, SIZE, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            icon.name = "Icon " + typeId;
            icon.useMipMap = true;
            icon.autoGenerateMips = true;
            icon.filterMode = FilterMode.Trilinear;
            icon.anisoLevel = 4;
            icon.Create();
            // Draw with MSAA into a temporary target, then resolve it into the picture, which makes its mips.
            RenderTexture drawn = RenderTexture.GetTemporary(SIZE, SIZE, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB, MSAA_SAMPLES);
            RenderPipeline.StandardRequest request = new RenderPipeline.StandardRequest();
            if (RenderPipeline.SupportsRenderRequest(camera, request))
            {
                request.destination = drawn;
                // The first draw after a shader compile can be wrong (round 3): draw twice.
                RenderPipeline.SubmitRenderRequest(camera, request);
                RenderPipeline.SubmitRenderRequest(camera, request);
                Graphics.Blit(drawn, icon);
            }
            RenderTexture.ReleaseTemporary(drawn);
            for (int i = 0; i < lights.Length; i++) lights[i].enabled = false;
            unit.SetActive(false);
            Object.Destroy(unit);
            return icon;
        }

        private static void SetLayer(Transform node)
        {
            node.gameObject.layer = ICON_LAYER;
            for (int i = 0; i < node.childCount; i++) SetLayer(node.GetChild(i));
        }
    }
}
