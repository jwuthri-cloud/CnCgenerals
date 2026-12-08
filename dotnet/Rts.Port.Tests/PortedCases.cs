// The unit cases of ported functions (dotnet/oracle/unit/cases.txt, written by unitCases in
// tools/port/write-oracles.mjs). A line is: name arg arg ... => result result ...
// Each case gives its results in the order that write-oracles.mjs writes them after "=>". A bool is 1 or 0.
// imul, clz32, toInt32, toUint32 and floorDiv are handled in UnitCasesTest.cs.
using System;
using System.Collections.Generic;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class PortedCases
    {
        /// The results of the ported function `name` for the arguments `a`, or null when the name is unknown.
        public static long[] Evaluate(string name, long[] a)
        {
            switch (name)
            {
                // src/sim/intmath.ts
                case "isqrt": return UnitCasesTest.One(IntmathModule.Isqrt(a[0]));
                case "isqrtSmall": return UnitCasesTest.One(IntmathModule.IsqrtSmall((int)a[0]));
                case "angleOf": return UnitCasesTest.One(IntmathModule.AngleOf(a[0], a[1]));
                case "divTrunc": return UnitCasesTest.One(IntmathModule.DivTrunc(a[0], a[1]));
                case "distSq": return UnitCasesTest.One(IntmathModule.DistSq((int)a[0], (int)a[1], (int)a[2], (int)a[3]));
                // src/sim/random.ts
                case "seedRandom": return UnitCasesTest.One(Rts.Sim.RandomModule.SeedRandom(a[0]));
                case "nextRandom": return NextRandom(a);
                // src/sim/symmetry.ts
                case "axisTile": return UnitCasesTest.One(SymmetryModule.AxisTile((int)a[0], (int)a[1], (int)a[2], (int)a[3]));
                case "isFarTile": return UnitCasesTest.One(Bit(SymmetryModule.IsFarTile((int)a[0], (int)a[1])));
                case "isFarPoint": return UnitCasesTest.One(Bit(SymmetryModule.IsFarPoint((int)a[0], (int)a[1], (int)a[2], (int)a[3])));
                // src/sim/directions.ts
                case "axisStep": return UnitCasesTest.One(DirectionsModule.AxisStep((int)a[0], (int)a[1]));
                // src/ai/random.ts
                case "aiNextUint32": return AiNextUint32(a);
                case "aiRandomBelow": return AiRandomBelow(a);
                // src/scenario/random.ts
                case "scenarioNextUint32": return ScenarioNextUint32(a);
                case "scenarioNextInt": return ScenarioNextInt(a);
                // src/match/match.ts
                case "aiSeed": return UnitCasesTest.One(Rts.Matches.MatchModule.AiSeed((uint)a[0], (int)a[1]));
                default: return null;
            }
        }

        private static long Bit(bool value)
        {
            return value ? 1 : 0;
        }

        /// nextRandom <state before> => <state after> <value>
        private static long[] NextRandom(long[] a)
        {
            uint random = (uint)a[0];
            uint value = Rts.Sim.RandomModule.NextRandom(ref random);
            return UnitCasesTest.Two(random, value);
        }

        /// aiNextUint32 <state before> => <state after> <value>. createAiRandom(seed) starts with state = seed.
        private static long[] AiNextUint32(long[] a)
        {
            var random = Rts.Ai.RandomModule.CreateAiRandom(a[0]);
            uint value = Rts.Ai.RandomModule.NextUint32(random);
            return UnitCasesTest.Two(random.state, value);
        }

        /// aiRandomBelow <state before> <bound> => <state after> <value>
        private static long[] AiRandomBelow(long[] a)
        {
            var random = Rts.Ai.RandomModule.CreateAiRandom(a[0]);
            int value = Rts.Ai.RandomModule.RandomBelow(random, (int)a[1]);
            return UnitCasesTest.Two(random.state, value);
        }

        /// scenarioNextUint32 <seed> <count> => <count values of one stream>
        private static long[] ScenarioNextUint32(long[] a)
        {
            var random = Rts.Scenarios.RandomModule.CreateRandom(a[0]);
            long[] results = new long[(int)a[1]];
            for (int i = 0; i < results.Length; i++) results[i] = random.NextUint32();
            return results;
        }

        /// scenarioNextInt <seed> <bound> <count> => <count values of one stream>
        private static long[] ScenarioNextInt(long[] a)
        {
            var random = Rts.Scenarios.RandomModule.CreateRandom(a[0]);
            long bound = a[1];
            long[] results = new long[(int)a[2]];
            for (int i = 0; i < results.Length; i++)
            {
                if (bound <= int.MaxValue)
                {
                    results[i] = random.NextInt((int)bound);
                }
                else
                {
                    // The TypeScript accepts bounds up to 2^32 - 1; the C# NextInt takes an int (conventions,
                    // section 10.6). For a larger bound these cases check the same draw that nextInt makes:
                    // nextUint32() % bound.
                    results[i] = random.NextUint32() % bound;
                }
            }
            return results;
        }
    }
}
