// Post-processing of the match camera: bloom (so fire and flashes glow), ACES tone mapping, a warmer and richer
// grade, and a light vignette. One global URP Volume with a profile made in code.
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
            Bloom bloom = profile.Add<Bloom>(true);
            bloom.threshold.Override(0.95f);
            bloom.intensity.Override(1.3f);
            bloom.scatter.Override(0.72f);
            // Bicubic upsampling: no blocky halo around bright pixels.
            bloom.highQualityFiltering.Override(true);

            Tonemapping tonemapping = profile.Add<Tonemapping>(true);
            tonemapping.mode.Override(TonemappingMode.ACES);

            ColorAdjustments colour = profile.Add<ColorAdjustments>(true);
            colour.postExposure.Override(1.05f);
            colour.contrast.Override(14f);
            colour.saturation.Override(4f);
            colour.colorFilter.Override(new Color(1f, 0.97f, 0.92f));

            Vignette vignette = profile.Add<Vignette>(true);
            vignette.intensity.Override(0.18f);
            vignette.smoothness.Override(0.45f);

            volume.sharedProfile = profile;

            UniversalAdditionalCameraData data = camera.GetUniversalAdditionalCameraData();
            data.renderPostProcessing = true;
            // The pipeline's 4x MSAA smooths the geometry edges; SMAA on top only blurred the textures.
            data.antialiasing = AntialiasingMode.None;
            return made;
        }
    }
}
