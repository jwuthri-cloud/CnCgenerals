// The fog of war on the ground: one texel per tile, black with an alpha per vision state. Written by hand.
// It holds the rules of src/render/match/fog-texture.ts (one texel per tile, row r = tile row r, the states, the
// 100 ms upload rule, the order of copyTiles, the errors) and of src/render/match/fog-plugin.ts (how dark each state is).
// The display driver draws the texture with bilinear filtering, no mipmaps and clamp, as fog-texture.ts.
using System;
using Rts.Sim;
using Rts.Play;

namespace Rts.Run
{
    /// One RGBA texel per tile, black with an alpha per vision state; row r = tile row r (no flip).
    public sealed class FogTexture
    {
        /// fog-texture.ts: the mask is uploaded at most once per 100 ms of summed frame steps.
        public const double UPDATE_INTERVAL_MS = 100;
        /// Alpha of black per state. The browser multiplies the lit colour by mix(0.2, 1, mask) with mask 0, 128 / 255
        /// and 1 (fog-plugin.ts, fog-texture.ts): factors 0.2, 0.6016 and 1 on the colour as shown. Unity blends in
        /// linear space, so alpha = round(255 * (1 - factor^2.2)): 248, 172 and 0. A picture of a test round tunes them.
        public const byte ALPHA_UNSEEN = 248;
        public const byte ALPHA_EXPLORED = 171;
        public const byte ALPHA_VISIBLE = 0;

        /// Tiles.
        public readonly int width;
        /// Tiles.
        public readonly int height;
        /// r, g, b, a per tile: (0, 0, 0, alpha). width * height * 4 bytes. Row r = tile row r (z = r): no flip.
        public readonly byte[] pixels;
        /// Counts the changes of `pixels`: 1 after the constructor, + 1 after each Update that changed a byte.
        public int revision { get; private set; }

        private readonly Sight sight;
        private double sinceUploadMs;

        /// TS: createFogTexture(ctx, sight, map). Keeps `sight` and reads sight.tiles; fills `pixels` at once.
        /// Throws SimException when sight.tiles.Length != width * height, or on a vision state other than 0, 1, 2.
        public FogTexture(Sight sight, int width, int height)
        {
            // long: the product of two map sides may pass 2^31 before the check, and must give this error.
            long tileCount = (long)width * height;
            if (sight.tiles.Length != tileCount)
            {
                throw new SimException("fog texture: the sight has " + sight.tiles.Length + " tiles, the map " + width + " x " + height);
            }
            this.sight = sight;
            this.width = width;
            this.height = height;
            pixels = new byte[sight.tiles.Length * 4];
            CopyTiles();
            revision = 1;
        }

        /// TS: update(dtMs). dtMs is the frame step in ms. Returns true when `pixels` changed.
        /// The order of the TS: add the step; below UPDATE_INTERVAL_MS stop; start the sum again from 0; then write
        /// every tile in tile order. An unknown state throws at its tile: the bytes before it stay written and
        /// `revision` does not change.
        public bool Update(double dtMs)
        {
            sinceUploadMs += dtMs;
            if (sinceUploadMs < UPDATE_INTERVAL_MS) return false;
            sinceUploadMs = 0;
            if (!CopyTiles()) return false;
            revision += 1;
            return true;
        }

        /// TS: copyTiles. Writes the alpha of each tile's state; returns whether any texel changed.
        private bool CopyTiles()
        {
            byte[] tiles = sight.tiles;
            bool changed = false;
            for (int tile = 0; tile < tiles.Length; tile++)
            {
                byte value = AlphaOf(tiles[tile], tile);
                int alpha = tile * 4 + 3;
                if (pixels[alpha] != value)
                {
                    pixels[alpha] = value;
                    changed = true;
                }
            }
            return changed;
        }

        /// TS: MASK_VALUES[state], with the alphas of this class. Throws on a state that is not a vision state.
        private static byte AlphaOf(int vision, int tile)
        {
            switch (vision)
            {
                case TypesModule.VISION_UNSEEN: return ALPHA_UNSEEN;
                case TypesModule.VISION_EXPLORED: return ALPHA_EXPLORED;
                case TypesModule.VISION_VISIBLE: return ALPHA_VISIBLE;
                default: throw new SimException("fog texture: tile " + tile + " has vision state " + vision);
            }
        }
    }
}
