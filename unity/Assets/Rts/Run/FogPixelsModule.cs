// Port of src/web/play/fog-pixels.ts (docs/unity/port-conventions.md).
// Fog layer of the minimap as RGBA pixels, one per tile (pure, tested without an engine).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.TypesModule;
using Rts.Sim;

namespace Rts.Run
{
    public static class FogPixelsModule
    {
        /// Darkness (alpha of black) per vision state: unseen black, explored half dark, in view clear.
        private const int FOG_ALPHA_UNSEEN = 255;
        private const int FOG_ALPHA_EXPLORED = 128;
        private const int FOG_ALPHA_VISIBLE = 0;

        /// Writes the fog of `tiles` (row-major, row 0 = tileY 0) into `out_` (RGBA, width * height pixels)
        /// with row 0 of the picture at the top, that is at the largest tileY, so that +z points up.
        /// out_: TS `out` (C# keyword); a Uint8ClampedArray in TS, every value stored here is in [0, 255].
        public static void WriteFogPixels(byte[] tiles, int width, int height, byte[] out_)
        {
            // long: JS keeps width * height exact, so a huge size gives these errors, not an OverflowException.
            long cells = (long)width * height;
            if (tiles.Length != cells) throw new SimException("fog: " + tiles.Length + " tiles for a " + width + " x " + height + " map");
            if (out_.Length != cells * 4) throw new SimException("fog: picture has " + out_.Length + " bytes, needs " + cells * 4);
            for (int tileY = 0; tileY < height; tileY++)
            {
                int pictureRow = height - 1 - tileY;
                for (int tileX = 0; tileX < width; tileX++)
                {
                    int o = (pictureRow * width + tileX) * 4;
                    out_[o] = 0;
                    out_[o + 1] = 0;
                    out_[o + 2] = 0;
                    out_[o + 3] = (byte)FogAlpha(tiles[tileY * width + tileX]);
                }
            }
        }

        private static int FogAlpha(int vision)
        {
            switch (vision)
            {
                case VISION_UNSEEN: return FOG_ALPHA_UNSEEN;
                case VISION_EXPLORED: return FOG_ALPHA_EXPLORED;
                case VISION_VISIBLE: return FOG_ALPHA_VISIBLE;
                default: throw new SimException("fog: unknown vision value " + vision);
            }
        }
    }
}
