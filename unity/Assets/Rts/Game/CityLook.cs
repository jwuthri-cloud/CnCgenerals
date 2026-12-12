// The look of a city map (docs/design/map-paris.md, section 12): an overcast grey-blue sky, a soft high sun, cool
// light, limestone and zinc tones, and a paved ground. MatchBoot sets up the desert look first; Apply then changes
// what differs. Maps without a city plan keep the desert look. Visual only.
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Rts.Game
{
    public static class CityLook
    {
        /// The overcast haze: the camera background and the scene fog.
        public static readonly Color HAZE = new Color(0.66f, 0.7f, 0.76f);
        private static readonly Color SUN = new Color(0.96f, 0.95f, 0.93f);
        private const float SUN_INTENSITY = 1.75f;
        private const float SUN_ELEVATION_DEGREES = 47f;
        private const float SHADOW_STRENGTH = 0.72f;
        private static readonly Color FILL = new Color(0.78f, 0.79f, 0.82f);
        private const float FILL_INTENSITY = 0.3f;
        private static readonly Color AMBIENT_SKY = new Color(0.52f, 0.54f, 0.58f);
        private static readonly Color AMBIENT_EQUATOR = new Color(0.46f, 0.46f, 0.47f);
        private static readonly Color AMBIENT_GROUND = new Color(0.32f, 0.32f, 0.33f);
        /// The saved ground material of a city (CityAssets in the editor): paving for the streets, gravel and lawn in
        /// the gardens, stone on the blocks. Missing: the desert ground stays, tinted toward grey.
        public const string GROUND_MATERIAL = "Rts/Materials/Look/GroundCity";

        /// Changes the desert look of MatchBoot into the city look.
        public static void Apply(Camera camera, Light sun, Light fill, VolumeProfile profile)
        {
            if (camera != null) camera.backgroundColor = HAZE;
            RenderSettings.fogColor = HAZE;
            if (sun != null)
            {
                sun.color = SUN;
                sun.intensity = SUN_INTENSITY;
                sun.shadowStrength = SHADOW_STRENGTH;
                Vector3 across = Vector3.ProjectOnPlane(sun.transform.forward, Vector3.up).normalized;
                if (across.sqrMagnitude < 0.01f) across = Vector3.forward;
                float elevation = SUN_ELEVATION_DEGREES * Mathf.Deg2Rad;
                sun.transform.rotation = Quaternion.LookRotation(across * Mathf.Cos(elevation) + Vector3.down * Mathf.Sin(elevation), Vector3.up);
            }
            if (fill != null)
            {
                fill.color = FILL;
                fill.intensity = FILL_INTENSITY;
            }
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = AMBIENT_SKY;
            RenderSettings.ambientEquatorColor = AMBIENT_EQUATOR;
            RenderSettings.ambientGroundColor = AMBIENT_GROUND;
            if (profile != null)
            {
                // A cool, flat, slightly darker grade instead of the warm desert one.
                if (profile.TryGet(out ColorAdjustments colour))
                {
                    colour.postExposure.Override(0.85f);
                    colour.contrast.Override(14f);
                    colour.saturation.Override(-28f);
                    colour.colorFilter.Override(new Color(1f, 0.99f, 0.97f));
                }
                if (profile.TryGet(out WhiteBalance balance)) balance.temperature.Override(-2f);
                if (profile.TryGet(out ShadowsMidtonesHighlights tones))
                {
                    tones.shadows.Override(new Vector4(1f, 1f, 1.02f, 0.04f));
                    tones.highlights.Override(new Vector4(1f, 1f, 1.02f, 0f));
                }
            }
        }

        /// The ground material of a city, or null when the editor did not make it.
        public static Material LoadGround()
        {
            Material saved = Resources.Load<Material>(GROUND_MATERIAL);
            return saved != null ? new Material(saved) : null;
        }
    }
}
