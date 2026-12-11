// Post-processing of the match camera: bloom (so fire and flashes glow), ACES tone mapping, a muted military grade
// (less saturation, cool shadows, warm highlights), and a light vignette. One global URP Volume with a profile made in code.
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Rts.Game
{
    public static class LookPost
    {
        /// Makes the volume under `parent` and turns post-processing on for `camera`. The caller destroys the
        /// returned object and `profile`.
        public static GameObject Make(Transform parent, Camera camera, out VolumeProfile profile)
        {
            GameObject made = new GameObject("Look Volume");
            made.transform.SetParent(parent, false);
            Volume volume = made.AddComponent<Volume>();
            volume.isGlobal = true;
            volume.priority = 1f;

            profile = ScriptableObject.CreateInstance<VolumeProfile>();
            // Bloom only on what really glows (fire, flashes, muzzle light), not on sunlit concrete.
            Bloom bloom = profile.Add<Bloom>(true);
            bloom.threshold.Override(1.15f);
            bloom.intensity.Override(0.75f);
            bloom.scatter.Override(0.65f);
            // Bicubic upsampling: no blocky halo around bright pixels.
            bloom.highQualityFiltering.Override(true);

            Tonemapping tonemapping = profile.Add<Tonemapping>(true);
            tonemapping.mode.Override(TonemappingMode.ACES);

            // The grade of a modern war game: a little under-saturated, firm contrast, a neutral-to-cool white balance.
            ColorAdjustments colour = profile.Add<ColorAdjustments>(true);
            colour.postExposure.Override(0.9f);
            colour.contrast.Override(16f);
            colour.saturation.Override(-14f);
            colour.colorFilter.Override(new Color(0.98f, 0.98f, 0.96f));

            WhiteBalance balance = profile.Add<WhiteBalance>(true);
            balance.temperature.Override(-6f);
            balance.tint.Override(2f);

            // Cool, slightly green-grey shadows and warm, soft highlights: depth without the orange cast.
            ShadowsMidtonesHighlights tones = profile.Add<ShadowsMidtonesHighlights>(true);
            tones.shadows.Override(new Vector4(0.94f, 0.98f, 1.04f, -0.04f));
            tones.midtones.Override(new Vector4(1f, 1f, 0.98f, 0f));
            tones.highlights.Override(new Vector4(1.03f, 1.01f, 0.96f, 0f));

            Vignette vignette = profile.Add<Vignette>(true);
            vignette.intensity.Override(0.24f);
            vignette.smoothness.Override(0.5f);

            volume.sharedProfile = profile;

            UniversalAdditionalCameraData data = camera.GetUniversalAdditionalCameraData();
            data.renderPostProcessing = true;
            // The pipeline's 4x MSAA smooths the geometry edges; SMAA on top only blurred the textures.
            data.antialiasing = AntialiasingMode.None;
            return made;
        }
    }
}
