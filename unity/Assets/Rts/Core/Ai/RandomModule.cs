// Port of src/ai/random.ts (docs/unity/port-conventions.md).
// Seeded 32-bit random generator of the computer player, built on Math.imul.
// It is separate from the world's stream, so the player never changes the simulation's state.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;

namespace Rts.Ai
{
    public static class RandomModule
    {
        private const uint STATE_INCREMENT = 0x9e3779b9; // above int.MaxValue: uint
        private const long UINT32_RANGE = 4294967296; // 2^32: long
        // Bounds above this would make value * bound exceed 2^53 and lose precision.
        private const int MAX_BOUND = 0x200000;

        public static AiRandom CreateAiRandom(long seed)
        {
            // Number.isInteger always holds for a long: only the range check stays.
            if (seed < 0 || seed >= UINT32_RANGE)
            {
                throw new SimException("ai seed must be an unsigned 32-bit integer, got " + seed);
            }
            return new AiRandom { state = (uint)seed };
        }

        /// Advances the stream and returns the next unsigned 32-bit value (an additive counter, then a mix).
        public static uint NextUint32(AiRandom random)
        {
            // JS: (state + STATE_INCREMENT) >>> 0, the wrap at 2^32.
            random.state = unchecked(random.state + STATE_INCREMENT);
            uint z = random.state;
            // JS: Math.imul; the low 32 bits of the uint product are the same bits. >> on uint is >>>.
            z = unchecked((z ^ (z >> 16)) * 0x21f0aaadu);
            z = unchecked((z ^ (z >> 15)) * 0x735a2d97u);
            return z ^ (z >> 15);
        }

        /// A uniform integer in [0, bound - 1].
        public static int RandomBelow(AiRandom random, int bound)
        {
            if (bound < 1 || bound > MAX_BOUND)
            {
                throw new SimException("randomBelow: bound must be an integer in [1, " + MAX_BOUND + "], got " + bound);
            }
            // value * bound < 2^53, and dividing by a power of two is exact.
            // Both sides are never negative, so / is Math.floor.
            return (int)(((long)NextUint32(random) * bound) / UINT32_RANGE);
        }
    }

    public sealed class AiRandom
    {
        public uint state;
    }
}
