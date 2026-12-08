// The look of the match scene that the display driver copies (hand-written): the colour around the map, the sun
// and the ambient light of src/web/play-page.ts:63-69 and src/render/scene.ts:32, :119-127 and :154.
// Colours are uint 0xRRGGBBAA in sRGB. These are start values for a look pass: Babylon.js light units are not the
// light units of the Universal Render Pipeline.
namespace Rts.Run
{
    public static class MatchLook
    {
        /// The camera's clear colour. The browser gives linear values that its tone mapping turns into #0b0f14 on
        /// screen; the first Unity version has no post-processing, so the screen colour is given.
        public const uint SURROUND_COLOR = 0x0B0F14FF;
        /// The direction in which the sun's light travels, in world axes (scene.ts:32, before normalize).
        public const double SUN_DIRECTION_X = 0.5;
        public const double SUN_DIRECTION_Y = -0.65;
        public const double SUN_DIRECTION_Z = 0.55;
        /// round(255 * (1, 0.9, 0.74)), the sun's diffuse colour (scene.ts:127).
        public const uint SUN_COLOR = 0xFFE6BDFF;
        public const double SUN_INTENSITY = 1.3;        // scene.ts:126
        /// 1 - darkness 0.3 (scene.ts:154): a surface in shadow keeps 30% of the sun.
        public const double SHADOW_STRENGTH = 0.7;
        /// Trilight ambient has no intensity, so the hemispheric light's intensity 0.6 is folded into the colours:
        /// round(255 * 0.6 * colour). Sky = diffuse (0.62, 0.72, 0.9), ground = groundColor (0.3, 0.28, 0.26),
        /// equator = their mean (scene.ts:119-122).
        public const uint AMBIENT_SKY = 0x5F6E8AFF;     // from above
        public const uint AMBIENT_EQUATOR = 0x464D59FF; // from the sides
        public const uint AMBIENT_GROUND = 0x2E2B28FF;  // from below
    }
}
