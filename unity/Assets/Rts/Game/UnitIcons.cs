// Pictures of the unit types for the HUD ("icon:<typeId>"): each prefab is drawn once, in a three-quarter view, into
// its own render texture, on a stage that only the icon camera sees (layer ICON_LAYER, far below the map).
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace Rts.Game
{
    public sealed class UnitIcons
    {
        public const int ICON_LAYER = 31;
        private const int SIZE = 256;
        private const string FIT_NODE = "Fit"; // Rts.Editor.ModelPipeline.FIT_NODE
        private static readonly Vector3 STAGE = new Vector3(0, -2000, 0);
        private static readonly Color TEAM = new Color32(0x3D, 0x8B, 0xFF, 0xFF);

        private readonly Dictionary<string, RenderTexture> icons = new Dictionary<string, RenderTexture>();
        private readonly GameObject stage;
        private readonly Camera camera;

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
            camera.fieldOfView = 28f;
            camera.nearClipPlane = 0.05f;
            camera.farClipPlane = 200f;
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
            float distance = radius / Mathf.Sin(camera.fieldOfView * 0.5f * Mathf.Deg2Rad) * 0.78f;
            Vector3 direction = new Vector3(0.75f, 0.55f, -0.45f).normalized;
            camera.transform.position = bounds.center + direction * distance;
            camera.transform.rotation = Quaternion.LookRotation(bounds.center - camera.transform.position, Vector3.up);

            RenderTexture icon = new RenderTexture(SIZE, SIZE, 24, RenderTextureFormat.ARGB32);
            icon.name = "Icon " + typeId;
            icon.Create();
            RenderPipeline.StandardRequest request = new RenderPipeline.StandardRequest();
            if (RenderPipeline.SupportsRenderRequest(camera, request))
            {
                request.destination = icon;
                // The first draw after a shader compile can be wrong (round 3): draw twice.
                RenderPipeline.SubmitRenderRequest(camera, request);
                RenderPipeline.SubmitRenderRequest(camera, request);
            }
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
