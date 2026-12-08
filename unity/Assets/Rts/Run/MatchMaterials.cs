// The one table of the materials of the match (hand-written). The editor makes each material from this table, and
// the views load copies by index. Colours are uint 0xRRGGBBAA in sRGB. The ground and water values follow
// src/render/match/map-terrain.ts; the slab and crystal colours follow src/render/match/structures.ts and
// src/render/match/resources.ts. No material has emission in the first version.
using System;
using Rts.Sim;

namespace Rts.Run
{
    public static class MatchMaterials
    {
        public const string RESOURCES_FOLDER = "Rts/Materials/";  // the path prefix for Resources.Load
        public const string LIT = "Universal Render Pipeline/Lit";
        public const string SPRITES = "Sprites/Default";
        public const string LIT_BASE_COLOR = "_BaseColor";
        public const string LIT_SMOOTHNESS = "_Smoothness";
        public const string SPRITES_COLOR = "_Color";

        public const int GROUND = 0;
        public const int WATER = 1;
        public const int FOG = 2;
        public const int OVERLAY = 3;
        public const int SLAB = 4;
        public const int SLAB_REMEMBERED = 5;
        public const int CRYSTAL_LIGHT = 6;
        public const int CRYSTAL_MID = 7;
        public const int CRYSTAL_DEEP = 8;
        public const int COUNT = 9;

        /// The asset name of each material, by index.
        public static readonly string[] NAMES = { "Ground", "Water", "Fog", "Overlay", "Slab", "SlabRemembered", "CrystalLight", "CrystalMid", "CrystalDeep" };
        /// The shader of each material: Lit for solid things, Sprites for vertex colours with blending.
        public static readonly string[] SHADERS = { LIT, LIT, SPRITES, SPRITES, LIT, LIT, LIT, LIT, LIT };
        /// 0xRRGGBBAA sRGB: the LIT_BASE_COLOR of a Lit material, the SPRITES_COLOR of a Sprites material.
        public static readonly uint[] BASE_COLOURS = { 0xFFFFFFFFu, 0x295C85FFu, 0xFFFFFFFFu, 0xFFFFFFFFu, 0x383838FFu, 0x1F1F1FFFu, 0x8CF2D9FFu, 0x4DC7B8FFu, 0x33999EFFu };
        /// LIT_SMOOTHNESS in [0, 1]; -1 = not set (Sprites).
        public static readonly double[] SMOOTHNESS = { 0, 0.58, -1, -1, 0, 0, 0.6, 0.6, 0.6 };
        /// Material.renderQueue; -1 = the shader's queue. The fog (2900) draws before the overlays (2950), and both
        /// draw before the heads-up display, whose shader has the queue 3000: a ring or a bar never shows over a panel.
        public static readonly int[] RENDER_QUEUES = { -1, -1, 2900, 2950, -1, -1, -1, -1, -1 };

        /// RESOURCES_FOLDER + NAMES[material]. Throws for an index outside [0, COUNT).
        public static string ResourcePath(int material)
        {
            if (material < 0 || material >= COUNT)
            {
                throw new SimException("match materials: material index " + material + " is outside [0, " + COUNT + ")");
            }
            return RESOURCES_FOLDER + NAMES[material];
        }
    }
}
