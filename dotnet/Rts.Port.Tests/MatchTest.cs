// The match test of the C# port (docs/unity/port-conventions.md, section 9): two computer players of the
// port on maps/spike-crossing, as bench/engine-match-hashes.mjs runs them. The helpers are in ScenarioTest.cs.
//
// Part 2 runs first: the world hash of the match of seed 4 at tick 0 and after every tick, against
// dotnet/oracle/trace/match-seed4.txt (line k is the hash at tick k; the file ends when the match is over).
// At the first tick T that differs it writes the dumps of ticks T - 1 and T to dotnet/out/, comparable with
//   node tools/port/dump-state.mjs match 4 <T-1> <T>
// Part 1: seeds 1 to 20, one JSON line per seed, against dotnet/oracle/engine-match-hashes.jsonl; at the end,
// the whole output against the bytes of that file.
// Part 3: the match setting "Resources per deposit", one line per entry of dotnet/oracle/engine-match-resources.jsonl.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class MatchTest
    {
        // The same numbers as bench/engine-match-hashes.mjs and tools/port/write-oracles.mjs.
        private const int SEEDS = 20;
        // 60 minutes of game time (30 before slice 9: the watched match of seed 4 now runs 52 minutes).
        private const int MAX_TICKS = 108000;
        private const int HASH_INTERVAL_TICKS = 300;
        private const int TRACE_SEED = 4;
        // When the trace fails, part 1 runs these seeds only, to see whether the fault depends on the seed.
        private const int SEEDS_AFTER_TRACE_FAULT = 3;
        private const string KIND = "match";

        public static void Run(string root, Report report)
        {
            // TS: JSON.parse(readFileSync('maps/spike-crossing/map.json', 'utf8')), once; parseMapFile once per match.
            string mapText = File.ReadAllText(Path.Combine(root, "maps", "spike-crossing", "map.json"), Encoding.UTF8);
            JsonValue mapJson = JsonValue.Parse(mapText);

            ExceptionLog exceptions = new ExceptionLog();
            string tracePath = Path.Combine(root, "dotnet", "oracle", "trace", "match-seed4.txt");
            Stopwatch watch = Stopwatch.StartNew();
            bool tracePassed = TraceTools.CheckTrace(KIND, TRACE_SEED, () => new MatchRun(TRACE_SEED, mapJson), tracePath, true, report, exceptions);
            report.Note("trace of seed " + TRACE_SEED + (tracePassed ? " passed" : " failed") + " in " + TraceTools.Seconds(watch));

            int lastSeed = tracePassed ? SEEDS : SEEDS_AFTER_TRACE_FAULT;
            watch.Restart();
            RunSeeds(root, report, mapJson, lastSeed, tracePassed, exceptions);
            report.Note("seeds 1 to " + lastSeed + " in " + TraceTools.Seconds(watch));
            if (lastSeed < SEEDS)
            {
                report.Note("skipped after the trace fault: seeds " + (lastSeed + 1) + " to " + SEEDS + " and the whole-file check");
            }
            RunResourceSetting(root, report, mapJson, exceptions);
        }

        /// Part 3. Each oracle line names its seed and resourcePercent; the C# line must have the same bytes.
        private static void RunResourceSetting(string root, Report report, JsonValue mapJson, ExceptionLog exceptions)
        {
            string[] expectedLines = TraceTools.ReadLines(Path.Combine(root, "dotnet", "oracle", "engine-match-resources.jsonl"));
            foreach (string expected in expectedLines)
            {
                JsonValue oracle = JsonValue.Parse(expected);
                int seed = (int)oracle.Get("seed").intValue;
                int percent = (int)oracle.Get("resourcePercent").intValue;
                string name = KIND + " seed " + seed + " at resources " + percent + "%";
                try
                {
                    Rts.Matches.Match match = Rts.Matches.MatchModule.CreateMatch(new Rts.Matches.MatchOptions
                    {
                        seed = seed,
                        map = Rts.Matches.MapFileModule.ParseMapFile(mapJson),
                        maxTicks = MAX_TICKS,
                        resourcePercent = percent,
                        factions = Rts.Matches.MatchModule.OraclePairing(seed),
                    }, Rts.Ai.IndexModule.CreateAiPlayer);
                    List<uint> hashes = new List<uint>();
                    while (!match.over)
                    {
                        match.Step();
                        if (match.world.tick % HASH_INTERVAL_TICKS == 0) hashes.Add(HashModule.HashWorld(match.world));
                    }
                    // The line of part 1 with resourcePercent after the seed, as write-oracles.mjs writes it.
                    string line = MatchLine(seed, match.Result(), hashes).Replace("{\"seed\":" + TraceTools.N(seed) + ",",
                        "{\"seed\":" + TraceTools.N(seed) + ",\"resourcePercent\":" + TraceTools.N(percent) + ",");
                    if (line == expected) report.Pass();
                    else report.Fail(name, "the line differs from the oracle line " + DescribeEndDifference(line, expected));
                }
                catch (Exception error)
                {
                    report.Fail(name, "exception: " + exceptions.Describe(error));
                }
            }
        }

        /// TS: createMatch({ seed, map: parseMapFile(mapJson), maxTicks: 108_000, factions: oraclePairing(seed) }, createAiPlayer)
        public static Rts.Matches.Match CreateMatch(int seed, JsonValue mapJson)
        {
            Rts.Matches.MatchOptions options = new Rts.Matches.MatchOptions
            {
                seed = seed,
                map = Rts.Matches.MapFileModule.ParseMapFile(mapJson),
                maxTicks = MAX_TICKS,
                factions = Rts.Matches.MatchModule.OraclePairing(seed),
            };
            return Rts.Matches.MatchModule.CreateMatch(options, Rts.Ai.IndexModule.CreateAiPlayer);
        }

        /// Part 1. writeWindow: write the dumps of the window around the first fault of the first failing seed.
        private static void RunSeeds(string root, Report report, JsonValue mapJson, int lastSeed, bool writeWindow, ExceptionLog exceptions)
        {
            string oraclePath = Path.Combine(root, "dotnet", "oracle", "engine-match-hashes.jsonl");
            string[] expectedLines = TraceTools.ReadLines(oraclePath);
            StringBuilder output = new StringBuilder();
            bool windowWritten = !writeWindow;
            for (int seed = 1; seed <= lastSeed; seed++)
            {
                int runSeed = seed; // the lambdas below capture this copy, not the loop variable
                Func<SteppedRun> create = () => new MatchRun(runSeed, mapJson);
                string name = KIND + " seed " + seed;
                string expected = seed <= expectedLines.Length ? expectedLines[seed - 1] : null;
                Rts.Matches.Match match = null;
                List<uint> hashes = new List<uint>();
                string line = null;
                int ticks = 0;
                try
                {
                    match = CreateMatch(seed, mapJson);
                    while (!match.over)
                    {
                        match.Step();
                        if (match.world.tick % HASH_INTERVAL_TICKS == 0) hashes.Add(HashModule.HashWorld(match.world));
                    }
                    Rts.Matches.MatchResult result = match.Result();
                    ticks = result.ticks;
                    line = MatchLine(seed, result, hashes);
                }
                catch (Exception error)
                {
                    // Step adds 1 to world.tick at its end, so the step that threw leads to world.tick + 1.
                    int failedTick = match == null ? -1 : match.world.tick + 1;
                    string where = failedTick < 0 ? "while creating the match" : "in the step to tick " + failedTick + " (or in the hash or the result after it)";
                    string dumps = "";
                    if (!windowWritten && failedTick > 0)
                    {
                        int first = ((failedTick - 1) / HASH_INTERVAL_TICKS) * HASH_INTERVAL_TICKS;
                        dumps = "; dumps: dotnet/out/" + TraceTools.WriteWindow(report, KIND, seed, create, first, first + HASH_INTERVAL_TICKS);
                        windowWritten = true;
                    }
                    report.Fail(name, "exception " + where + dumps + ": " + exceptions.Describe(error));
                    continue;
                }

                output.Append(line).Append('\n');
                if (line == expected)
                {
                    report.Pass();
                    continue;
                }
                if (expected == null)
                {
                    report.Fail(name, "the oracle has no line for this seed");
                    continue;
                }

                // Hash k is the hash at tick 300 * (k + 1): the match pushes a hash after each step that ends on a multiple of 300.
                JsonValue expectedHashes = TraceTools.ParseField(expected, "hashes");
                int index = TraceTools.FirstDifference(hashes, expectedHashes);
                // The window may not pass the earlier of the two ends of the match: stepping a finished match
                // throws, in this test and in tools/port/dump-state.mjs.
                JsonValue expectedTicks = TraceTools.ParseField(expected, "ticks");
                int endTick = ticks;
                if (expectedTicks != null && expectedTicks.isInteger && expectedTicks.intValue < endTick) endTick = (int)expectedTicks.intValue;
                string detail;
                int windowFirst;
                int windowLast;
                if (index >= 0)
                {
                    detail = TraceTools.DescribeHashDifference(hashes, expectedHashes, index, HASH_INTERVAL_TICKS, HASH_INTERVAL_TICKS);
                    windowFirst = index * HASH_INTERVAL_TICKS;
                    windowLast = windowFirst + HASH_INTERVAL_TICKS;
                }
                else
                {
                    // Same hashes: the fault is after the last hash, in the end of the match.
                    detail = DescribeEndDifference(line, expected);
                    windowFirst = hashes.Count * HASH_INTERVAL_TICKS;
                    windowLast = endTick;
                }
                if (windowLast > endTick) windowLast = endTick;
                if (windowLast < windowFirst) windowLast = windowFirst;
                if (!windowWritten)
                {
                    detail += "; dumps: dotnet/out/" + TraceTools.WriteWindow(report, KIND, seed, create, windowFirst, windowLast);
                    windowWritten = true;
                }
                report.Fail(name, detail);
            }

            if (lastSeed < SEEDS) return;
            byte[] actualBytes = Encoding.UTF8.GetBytes(output.ToString());
            byte[] expectedBytes = File.ReadAllBytes(oraclePath);
            int at = TraceTools.FirstDifferentByte(actualBytes, expectedBytes);
            report.Check(
                at < 0,
                KIND + " output = dotnet/oracle/engine-match-hashes.jsonl",
                "the bytes differ from byte " + at + " (" + actualBytes.Length + " bytes, expected " + expectedBytes.Length + ")");
        }

        /// TS: JSON.stringify({ seed, winner, reason, ticks, finalHash, hashes }); a missing winner is null.
        private static string MatchLine(int seed, Rts.Matches.MatchResult result, List<uint> hashes)
        {
            StringBuilder line = new StringBuilder();
            line.Append("{\"seed\":").Append(TraceTools.N(seed));
            line.Append(",\"winner\":").Append(WinnerText(result));
            line.Append(",\"reason\":").Append(TraceTools.JsonString(result.reason));
            line.Append(",\"ticks\":").Append(TraceTools.N(result.ticks));
            line.Append(",\"finalHash\":").Append(TraceTools.N(result.finalHash));
            line.Append(",\"hashes\":[");
            TraceTools.AppendList(line, hashes);
            line.Append("]}");
            return line.ToString();
        }

        private static string WinnerText(Rts.Matches.MatchResult result)
        {
            return result.winner.HasValue ? TraceTools.N(result.winner.Value) : "null";
        }

        /// The fields other than the hashes that differ, as "name: got X, expected Y".
        private static string DescribeEndDifference(string line, string expected)
        {
            string[] keys = { "seed", "winner", "reason", "ticks", "finalHash" };
            List<string> parts = new List<string>();
            foreach (string key in keys)
            {
                string got = TraceTools.FieldText(TraceTools.ParseField(line, key));
                string want = TraceTools.FieldText(TraceTools.ParseField(expected, key));
                if (got != want) parts.Add(key + ": got " + got + ", expected " + want);
            }
            if (parts.Count == 0) return "the line differs, but not in a field (spacing or order of the keys)";
            return "same hashes; " + string.Join("; ", parts);
        }
    }

    /// A match of two computer players of the port, stepped one tick at a time.
    internal sealed class MatchRun : SteppedRun
    {
        private readonly int seed;
        private readonly Rts.Matches.Match match;

        public MatchRun(int seed, JsonValue mapJson)
        {
            this.seed = seed;
            match = MatchTest.CreateMatch(seed, mapJson);
        }

        public override WorldState World
        {
            get { return match.world; }
        }

        public override bool Over
        {
            get { return match.over; }
        }

        public override void Advance()
        {
            // As tools/port/dump-state.mjs: stepping a finished match is a fault of the caller.
            if (match.over) throw new InvalidOperationException("the match of seed " + seed + " is over at tick " + match.world.tick);
            match.Step();
        }
    }
}
