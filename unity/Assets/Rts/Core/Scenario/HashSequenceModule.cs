// Port of src/scenario/hash-sequence.ts (docs/unity/port-conventions.md).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using static Rts.Sim.HashModule;
using static Rts.Sim.StepModule;

namespace Rts.Scenarios
{
    public static class HashSequenceModule
    {
        /// Golden hashes are sampled every 30 ticks (one simulated second).
        public const int HASH_INTERVAL_TICKS = 30;

        /// Steps `world` forward `ticks` times. Returns `HashWorld` taken before the first step and
        /// after every `HASH_INTERVAL_TICKS` steps: element k is the hash at tick start + 30 * k,
        /// so 1,500 ticks give 51 hashes. The hashes are unsigned 32-bit values (hash.ts: h >>> 0).
        public static List<uint> CollectHashes(WorldState world, int ticks)
        {
            // TS: Number.isInteger(ticks) is always true for an int (conventions 5).
            if (ticks < 0 || ticks % HASH_INTERVAL_TICKS != 0)
            {
                throw new SimException("ticks must be a non-negative multiple of " + HASH_INTERVAL_TICKS + ", got " + ticks);
            }
            List<uint> hashes = new List<uint> { HashWorld(world) };
            for (int i = 1; i <= ticks; i++)
            {
                StepModule.Step(world);
                if (i % HASH_INTERVAL_TICKS == 0) hashes.Add(HashWorld(world));
            }
            return hashes;
        }
    }
}
