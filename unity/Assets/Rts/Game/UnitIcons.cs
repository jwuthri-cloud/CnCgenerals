// Pictures of the unit types for the HUD ("icon:<typeId>"): each prefab is drawn once, in a three-quarter view, into
// its own render texture, on a stage that only the icon camera sees (layer ICON_LAYER, far below the map).
// A studio of three point lights (a warm key, a cool rim from behind, a soft fill) lights the model; the lights are
// on only while a picture is drawn, and they reach no further than the stage. The picture is drawn at SIZE texels
// with a mip chain, so the 66 to 200 unit boxes of the HUD shrink it smoothly. The live portrait of the selection is
// one model kept on the stage and drawn again, turning, every few frames.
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

        /// The turn of a model on the stage, degrees about y; the live portrait turns at LIVE_DEGREES_PER_SECOND and is
        /// drawn every LIVE_EVERY frames.
        private const float TURN = -25f;
        private const float LIVE_DEGREES_PER_SECOND = 22f;
        private const int LIVE_EVERY = 4; // a full 512 px, MSAA 8 draw of the stage: 15 updates a second at 60 FPS is smooth for a slow turn

        private readonly Dictionary<string, RenderTexture> icons = new Dictionary<string, RenderTexture>();
        private string liveType;
        private GameObject liveModel;
        private Bounds liveBounds;
        private RenderTexture liveTexture;
        private int liveFrame;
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

        /// The live portrait: the type's model turning slowly on the stage, drawn again every LIVE_EVERY frames into
        /// one texture that stays the same object. One type at a time; another type replaces the model. Null when
        /// the type has no prefab.
        public Texture Live(string typeId)
        {
            if (typeId != liveType)
            {
                DropLive();
                liveType = typeId;
                liveModel = Stage(typeId, out liveBounds);
                if (liveModel != null) liveModel.SetActive(false);
                liveFrame = -LIVE_EVERY; // draws on the next call
            }
            if (liveModel == null) return null;
            if (liveTexture == null) liveTexture = NewPicture("Live portrait");
            int frame = Time.frameCount;
            if (frame >= liveFrame && frame - liveFrame < LIVE_EVERY) return liveTexture;
            liveFrame = frame;
            liveModel.SetActive(true);
            liveModel.transform.localRotation = Quaternion.Euler(0, TURN - Time.unscaledTime * LIVE_DEGREES_PER_SECOND, 0);
            Render(liveBounds, liveTexture, 1);
            liveModel.SetActive(false);
            return liveTexture;
        }

        public void Dispose()
        {
            foreach (RenderTexture icon in icons.Values)
            {
                if (icon != null) Object.Destroy(icon);
            }
            icons.Clear();
            DropLive();
            if (liveTexture != null) Object.Destroy(liveTexture);
            liveTexture = null;
            if (stage != null) Object.Destroy(stage);
        }

        private RenderTexture Draw(string typeId)
        {
            Bounds bounds;
            GameObject model = Stage(typeId, out bounds);
            if (model == null) return null;
            RenderTexture icon = NewPicture("Icon " + typeId);
            // The first draw after a shader compile can be wrong (round 3): draw twice.
            Render(bounds, icon, 2);
            model.SetActive(false);
            Object.Destroy(model);
            return icon;
        }

        private void DropLive()
        {
            if (liveModel != null) Object.Destroy(liveModel);
            liveModel = null;
            liveType = null;
        }

        /// Puts a copy of the type's prefab on the stage under a pivot at the centre of its footprint, turned TURN
        /// degrees, so that turning the pivot turns the model in place. Returns the pivot, or null when the type has
        /// no prefab. `bounds`: the model's bounds in world space.
        private GameObject Stage(string typeId, out Bounds bounds)
        {
            bounds = new Bounds(stage.transform.position, Vector3.zero);
            GameObject prefab = Resources.Load<GameObject>(MatchResources.PREFABS + typeId);
            if (prefab == null) return null;
            GameObject pivot = new GameObject("Icon " + typeId);
            pivot.transform.SetParent(stage.transform, false);
            GameObject unit = Object.Instantiate(prefab, pivot.transform);
            unit.transform.localPosition = Vector3.zero;
            unit.transform.localRotation = Quaternion.identity;
            SetLayer(pivot.transform);
            LookModels.Apply(unit);
            UnitVisual visual = unit.GetComponent<UnitVisual>();
            if (visual != null)
            {
                visual.SetTeamColor(TEAM);
                Transform fit = unit.transform.Find(FIT_NODE);
                if (visual.idle != null && fit != null && fit.childCount > 0) visual.idle.SampleAnimation(fit.GetChild(0).gameObject, 0f);
            }

            bool any = false;
            foreach (Renderer renderer in unit.GetComponentsInChildren<Renderer>())
            {
                if (!any) bounds = renderer.bounds;
                else bounds.Encapsulate(renderer.bounds);
                any = true;
            }
            // Centre the footprint over the pivot; the height stays.
            Vector3 offset = new Vector3(bounds.center.x - pivot.transform.position.x, 0f, bounds.center.z - pivot.transform.position.z);
            unit.transform.position -= offset;
            bounds.center -= offset;
            pivot.transform.localRotation = Quaternion.Euler(0, TURN, 0);
            return pivot;
        }

        /// A picture of SIZE texels with a mip chain, sRGB.
        private static RenderTexture NewPicture(string name)
        {
            RenderTexture picture = new RenderTexture(SIZE, SIZE, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            picture.name = name;
            picture.useMipMap = true;
            picture.autoGenerateMips = true;
            picture.filterMode = FilterMode.Trilinear;
            picture.anisoLevel = 4;
            picture.Create();
            return picture;
        }

        /// Frames the bounds from the front right and above, lights them with the studio and draws them `passes` times
        /// with MSAA into a temporary target, then resolves that into `target`, which makes its mips.
        private void Render(Bounds bounds, RenderTexture target, int passes)
        {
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

            RenderTexture drawn = RenderTexture.GetTemporary(SIZE, SIZE, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB, MSAA_SAMPLES);
            RenderPipeline.StandardRequest request = new RenderPipeline.StandardRequest();
            if (RenderPipeline.SupportsRenderRequest(camera, request))
            {
                request.destination = drawn;
                for (int i = 0; i < passes; i++) RenderPipeline.SubmitRenderRequest(camera, request);
                Graphics.Blit(drawn, target);
            }
            RenderTexture.ReleaseTemporary(drawn);
            for (int i = 0; i < lights.Length; i++) lights[i].enabled = false;
        }

        private static void SetLayer(Transform node)
        {
            node.gameObject.layer = ICON_LAYER;
            for (int i = 0; i < node.childCount; i++) SetLayer(node.GetChild(i));
        }
    }
}
