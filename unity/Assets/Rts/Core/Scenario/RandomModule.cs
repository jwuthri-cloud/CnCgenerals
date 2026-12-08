// Port of src/scenario/random.ts (docs/unity/port-conventions.md).
// Small 32-bit integer random generator for map generation (mulberry32 mixing).
// Integer-only and engine-independent, so the same seed gives the same map everywhere.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;

namespace Rts.Scenarios
{
    public static class RandomModule
    {
        // internal, not private: the methods of ScenarioRandom (the TS closures) read it. long: does not fit an int.
        internal const long MAX_UINT32 = 0xffffffff;

        public static ScenarioRandom CreateRandom(long seed)
        {
            // TS: Number.isInteger(seed) is always true for a long (conventions 5).
            if (seed < 0 || seed > MAX_UINT32)
            {
                throw new SimException("random seed must be an unsigned 32-bit integer, got " + seed);
            }
            // JS: seed | 0, negative for a seed >= 2^31.
            int state = ToInt32(seed);
            return new ScenarioRandom(state);
        }
    }

    /// TS: Random = { nextUint32(); nextInt(bound) }, two closures over `state` made by createRandom.
    /// C#: ScenarioRandom (conventions 10.6); the field is the captured state, the methods hold the
    /// closure bodies. Each CreateRandom call gives an independent state.
    public sealed class ScenarioRandom
    {
        private int state; // TS: `let state = seed | 0`, changed by nextUint32

        internal ScenarioRandom(int state)
        {
            this.state = state;
        }

        public uint NextUint32()
        {
            // The generator wraps on purpose: every operation is 32-bit.
            unchecked
            {
                state = state + 0x6d2b79f5; // JS: (state + 0x6d2b79f5) | 0
                int mixed = Imul(state ^ (int)((uint)state >> 15), state | 1);
                // JS: the sum is exact, and ^= cuts it to 32 bits: the same low bits as the wrapped int sum.
                mixed ^= mixed + Imul(mixed ^ (int)((uint)mixed >> 7), mixed | 61);
                return (uint)(mixed ^ (int)((uint)mixed >> 14)); // JS: >>> 0
            }
        }

        // uniform-ish integer in [0, bound)
        // The full TS range: a bound up to 2^32 - 1 gives a value that does not fit an int.
        public long NextInt(long bound)
        {
            // TS: Number.isInteger(bound) is always true for a long (conventions 5).
            if (bound < 1 || bound > RandomModule.MAX_UINT32)
            {
                throw new SimException("random bound must be an integer in [1, " + RandomModule.MAX_UINT32 + "], got " + bound);
            }
            // Unsigned remainder: NextUint32() can pass 2^31.
            return NextUint32() % (uint)bound;
        }

        // The width that map.ts uses (every bound <= 1024). The result is below bound, so it fits an int.
        public int NextInt(int bound)
        {
            return (int)NextInt((long)bound);
        }
    }
}
