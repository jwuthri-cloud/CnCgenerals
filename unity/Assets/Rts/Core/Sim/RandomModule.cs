// Port of src/sim/random.ts (docs/unity/port-conventions.md).
// The world's random stream: a 32-bit generator (mulberry32 style) built on Math.imul.
// Its state is any unsigned 32-bit value, so every seed is valid.
//
// All the arithmetic is on uint inside unchecked: a uint product keeps the low 32 bits, which are the
// bits of Math.imul; >> on a uint is >>> of JavaScript; a uint sum keeps the low 32 bits, which is what
// ^ and >>> 0 of JavaScript keep of the exact sum.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;

namespace Rts.Sim
{
    public static class RandomModule
    {
        private const uint STATE_INCREMENT = 0x6d2b79f5u;

        /// Initial random state for a seed: the seed itself, mixed so that nearby seeds diverge.
        /// seed: SimConfig.seed, checked in [0, 2^32 - 1] by ValidateConfig.
        public static uint SeedRandom(long seed)
        {
            unchecked
            {
                // JS: (seed ^ 0x9e3779b9) >>> 0; ^ cuts the seed to its low 32 bits.
                uint z = ToUint32(seed) ^ 0x9e3779b9u;
                // JS: Math.imul(z ^ (z >>> 16), 0x85ebca6b)
                z = (z ^ (z >> 16)) * 0x85ebca6bu;
                // JS: Math.imul(z ^ (z >>> 13), 0xc2b2ae35)
                z = (z ^ (z >> 13)) * 0xc2b2ae35u;
                // JS: (z ^ (z >>> 16)) >>> 0
                return z ^ (z >> 16);
            }
        }

        /// Advances the stream held in `owner.random` and returns the next unsigned 32-bit value.
        /// TS: nextRandom(owner: { random }); C# passes the field by ref: NextRandom(ref state.random).
        public static uint NextRandom(ref uint random)
        {
            unchecked
            {
                // JS: (owner.random + STATE_INCREMENT) >>> 0
                uint state = random + STATE_INCREMENT;
                random = state;
                // JS: Math.imul(state ^ (state >>> 15), state | 1)
                uint t = (state ^ (state >> 15)) * (state | 1u);
                // JS: t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
                t ^= t + (t ^ (t >> 7)) * (t | 61u);
                // JS: (t ^ (t >>> 14)) >>> 0
                return t ^ (t >> 14);
            }
        }
    }
}
