// The scenario test of the C# port (docs/unity/port-conventions.md, section 9), and the helpers that the
// match test shares (TraceTools, SteppedRun, ExceptionLog).
//
// Part 2 runs first, because it is the quickest way to a first fault: the world hash of seed 1 at tick 0
// and after every tick, against dotnet/oracle/trace/scenario-seed1.txt. At the first tick T that differs,
// it writes the dumps of ticks T - 1 and T to dotnet/out/, comparable with
//   node tools/port/dump-state.mjs scenario 1 <T-1> <T>
// Part 1: seeds 1 to 20 as bench/engine-hashes.mjs runs them, one JSON line per seed, against
// dotnet/oracle/engine-hashes.jsonl; at the end, the whole output against the bytes of that file.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class ScenarioTest
    {
        // The same numbers as bench/engine-hashes.mjs and tools/port/write-oracles.mjs.
        private const int SEEDS = 20;
        private const int UNITS_PER_SIDE = 250;
        private const int TICKS = 10020;
        private const int HASH_INTERVAL_TICKS = 30; // src/scenario/hash-sequence.ts
        private const int TRACE_SEED = 1;
        // When the trace fails, part 1 runs these seeds only, to see whether the fault depends on the seed.
        private const int SEEDS_AFTER_TRACE_FAULT = 3;
        private const string KIND = "scenario";

        public static void Run(string root, Report report)
        {
            ExceptionLog exceptions = new ExceptionLog();
            string tracePath = Path.Combine(root, "dotnet", "oracle", "trace", "scenario-seed1.txt");
            Stopwatch watch = Stopwatch.StartNew();
            bool tracePassed = TraceTools.CheckTrace(KIND, TRACE_SEED, () => new ScenarioRun(TRACE_SEED), tracePath, false, report, exceptions);
            report.Note("trace of seed " + TRACE_SEED + (tracePassed ? " passed" : " failed") + " in " + TraceTools.Seconds(watch));

            int lastSeed = tracePassed ? SEEDS : SEEDS_AFTER_TRACE_FAULT;
            watch.Restart();
            RunSeeds(root, report, lastSeed, tracePassed, exceptions);
            report.Note("seeds 1 to " + lastSeed + " in " + TraceTools.Seconds(watch));
            if (lastSeed < SEEDS)
            {
                report.Note("skipped after the trace fault: seeds " + (lastSeed + 1) + " to " + SEEDS + " and the whole-file check");
            }
        }

        /// TS: startScenario(buildScenario({ seed, unitsPerSide: 250 }))
        public static WorldState StartWorld(int seed)
        {
            Rts.Scenarios.ScenarioOptions options = new Rts.Scenarios.ScenarioOptions { seed = seed, unitsPerSide = UNITS_PER_SIDE };
            return Rts.Scenarios.IndexModule.StartScenario(Rts.Scenarios.BuildModule.BuildScenario(options));
        }

        /// Part 1. writeWindow: write the dumps of the window around the first fault of the first failing seed.
        private static void RunSeeds(string root, Report report, int lastSeed, bool writeWindow, ExceptionLog exceptions)
        {
            string oraclePath = Path.Combine(root, "dotnet", "oracle", "engine-hashes.jsonl");
            string[] expectedLines = TraceTools.ReadLines(oraclePath);
            StringBuilder output = new StringBuilder();
            bool windowWritten = !writeWindow;
            for (int seed = 1; seed <= lastSeed; seed++)
            {
                int runSeed = seed; // the lambdas below capture this copy, not the loop variable
                Func<SteppedRun> create = () => new ScenarioRun(runSeed);
                string name = KIND + " seed " + seed;
                string expected = seed <= expectedLines.Length ? expectedLines[seed - 1] : null;
                WorldState world = null;
                IList<uint> hashes = null;
                try
                {
                    world = StartWorld(seed);
                    hashes = Rts.Scenarios.HashSequenceModule.CollectHashes(world, TICKS);
                }
                catch (Exception error)
                {
                    // Step adds 1 to world.tick at its end, so the step that threw leads to world.tick + 1.
                    int failedTick = world == null ? -1 : world.tick + 1;
                    string where = failedTick < 0 ? "while building the scenario" : "in the step to tick " + failedTick + " (or in the hash after it)";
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

                string line = ScenarioLine(seed, hashes);
                output.Append(line).Append('\n');
                if (line == expected)
                {
                    report.Pass();
                    continue;
                }
                string detail;
                int index = -1;
                if (expected == null)
                {
                    detail = "the oracle has no line for this seed";
                }
                else
                {
                    JsonValue expectedHashes = TraceTools.ParseField(expected, "hashes");
                    index = TraceTools.FirstDifference(hashes, expectedHashes);
                    detail = TraceTools.DescribeHashDifference(hashes, expectedHashes, index, HASH_INTERVAL_TICKS, 0);
                    if (index < 0) detail = "the line differs outside the hashes";
                }
                if (!windowWritten && index >= 0)
                {
                    // Hash k is the hash at tick 30 * k: the window is the tick of hash k - 1 and every tick after it, to tick 30 * k.
                    int last = index * HASH_INTERVAL_TICKS;
                    int first = index == 0 ? 0 : last - HASH_INTERVAL_TICKS;
                    detail += "; dumps: dotnet/out/" + TraceTools.WriteWindow(report, KIND, seed, create, first, last);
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
                KIND + " output = dotnet/oracle/engine-hashes.jsonl",
                "the bytes differ from byte " + at + " (" + actualBytes.Length + " bytes, expected " + expectedBytes.Length + ")");
        }

        /// TS: JSON.stringify({ seed, unitsPerSide, ticks, hashes })
        private static string ScenarioLine(int seed, IList<uint> hashes)
        {
            StringBuilder line = new StringBuilder();
            line.Append("{\"seed\":").Append(TraceTools.N(seed));
            line.Append(",\"unitsPerSide\":").Append(TraceTools.N(UNITS_PER_SIDE));
            line.Append(",\"ticks\":").Append(TraceTools.N(TICKS));
            line.Append(",\"hashes\":[");
            TraceTools.AppendList(line, hashes);
            line.Append("]}");
            return line.ToString();
        }
    }

    /// A world and the way to step it by one tick: the two-army scenario or a match.
    internal abstract class SteppedRun
    {
        public abstract WorldState World { get; }

        /// True when the run may not step again (a match that is over).
        public abstract bool Over { get; }

        public abstract void Advance();
    }

    internal sealed class ScenarioRun : SteppedRun
    {
        private readonly WorldState world;

        public ScenarioRun(int seed)
        {
            world = ScenarioTest.StartWorld(seed);
        }

        public override WorldState World
        {
            get { return world; }
        }

        public override bool Over
        {
            get { return false; }
        }

        public override void Advance()
        {
            StepModule.Step(world);
        }
    }

    /// Prints the full text and stack trace of an exception the first time, and only its type and message after that.
    internal sealed class ExceptionLog
    {
        private readonly HashSet<string> seen = new HashSet<string>();

        public string Describe(Exception error)
        {
            string head = error.GetType().FullName + ": " + error.Message;
            if (!seen.Add(head)) return head + " (stack trace printed above)";
            return error.ToString();
        }
    }

    internal static class TraceTools
    {
        public static string N(long value)
        {
            return value.ToString(CultureInfo.InvariantCulture);
        }

        public static string Seconds(Stopwatch watch)
        {
            return (watch.ElapsedMilliseconds / 1000.0).ToString("0.0", CultureInfo.InvariantCulture) + " s";
        }

        /// The lines of a text file written by Node: split at "\n", without the empty piece after the last line feed.
        public static string[] ReadLines(string path)
        {
            string text = File.ReadAllText(path);
            List<string> lines = new List<string>(text.Split('\n'));
            if (lines.Count > 0 && lines[lines.Count - 1].Length == 0) lines.RemoveAt(lines.Count - 1);
            for (int i = 0; i < lines.Count; i++) lines[i] = lines[i].TrimEnd('\r');
            return lines.ToArray();
        }

        public static void AppendList(StringBuilder text, IList<uint> values)
        {
            for (int i = 0; i < values.Count; i++)
            {
                if (i > 0) text.Append(',');
                text.Append(N(values[i]));
            }
        }

        /// JSON.stringify of a string with no unusual characters (the match reasons); null as JSON null.
        public static string JsonString(string value)
        {
            if (value == null) return "null";
            StringBuilder text = new StringBuilder("\"");
            foreach (char c in value)
            {
                if (c == '"' || c == '\\') text.Append('\\');
                text.Append(c);
            }
            return text.Append('"').ToString();
        }

        /// A member of a JSON line of an oracle file, or null when the line is not JSON or has no such member.
        public static JsonValue ParseField(string line, string key)
        {
            try
            {
                return JsonValue.Parse(line).Get(key);
            }
            catch (SimException)
            {
                return null;
            }
        }

        /// The member as JSON.stringify writes it, or "(missing)".
        public static string FieldText(JsonValue value)
        {
            if (value == null) return "(missing)";
            if (value.kind == JsonKind.Null) return "null";
            if (value.kind == JsonKind.Number) return value.numberText;
            if (value.kind == JsonKind.String) return JsonString(value.stringValue);
            return "(" + value.kind + ")";
        }

        /// The first index where the hashes differ (also where one list ends before the other), or -1 when they are the same.
        public static int FirstDifference(IList<uint> actual, JsonValue expected)
        {
            if (expected == null || expected.kind != JsonKind.Array) return 0;
            int count = expected.items.Count;
            for (int i = 0; i < actual.Count && i < count; i++)
            {
                JsonValue item = expected.items[i];
                if (!item.isInteger || item.intValue != actual[i]) return i;
            }
            if (actual.Count != count) return actual.Count < count ? actual.Count : count;
            return -1;
        }

        /// Hash k is the hash at tick firstTick + interval * k.
        public static string DescribeHashDifference(IList<uint> actual, JsonValue expected, int index, int interval, int firstTick)
        {
            if (index < 0) return "the hashes are the same";
            if (expected == null || expected.kind != JsonKind.Array) return "the oracle line has no hash list";
            int count = expected.items.Count;
            if (index < actual.Count && index < count)
            {
                return "first different hash at index " + index + " (tick " + (firstTick + interval * index) + "): got " + N(actual[index])
                    + ", expected " + FieldText(expected.items[index]);
            }
            return "got " + actual.Count + " hashes, expected " + count + " (the lists agree up to index " + (index - 1) + ")";
        }

        public static int FirstDifferentByte(byte[] actual, byte[] expected)
        {
            int count = actual.Length < expected.Length ? actual.Length : expected.Length;
            for (int i = 0; i < count; i++)
            {
                if (actual[i] != expected[i]) return i;
            }
            return actual.Length == expected.Length ? -1 : count;
        }

        /// Steps a run tick by tick and compares its world hash with line k of the trace (the hash at tick k).
        /// endsWhenOver: the trace ends where the run is over (a match); else it simply ends at its last line.
        /// At the first fault it writes the dumps of ticks T - 1 and T. Returns true when every line matched.
        public static bool CheckTrace(string kind, int seed, Func<SteppedRun> create, string tracePath, bool endsWhenOver, Report report, ExceptionLog exceptions)
        {
            string name = kind + " trace seed " + seed;
            string[] expected = ReadLines(tracePath);
            if (expected.Length == 0)
            {
                report.Fail(name, tracePath + " is empty");
                return false;
            }
            SteppedRun run = null;
            int tick = 0;
            bool stepFailed = false;
            string fault = null;
            try
            {
                run = create();
                for (;;)
                {
                    string hash = N(HashModule.HashWorld(run.World));
                    if (hash != expected[tick])
                    {
                        fault = "hash " + hash + ", expected " + expected[tick];
                        break;
                    }
                    bool last = tick == expected.Length - 1;
                    if (last)
                    {
                        if (endsWhenOver && !run.Over) fault = "the trace ends at tick " + tick + ", but the C# run is not over";
                        break;
                    }
                    if (endsWhenOver && run.Over)
                    {
                        fault = "the C# run is over at tick " + tick + ", but the trace goes on to tick " + (expected.Length - 1);
                        break;
                    }
                    tick += 1;
                    stepFailed = true;
                    run.Advance();
                    stepFailed = false;
                }
            }
            catch (Exception error)
            {
                string where = run == null ? "while building the world" : stepFailed ? "in the step to tick " + tick : "in the hash of tick " + tick;
                fault = "exception " + where + ": " + exceptions.Describe(error);
            }
            if (fault == null)
            {
                report.Pass();
                return true;
            }
            if (run == null)
            {
                report.Fail(name, fault);
                return false;
            }

            StringBuilder dumps = new StringBuilder();
            if (tick > 0) dumps.Append(DumpTicks(kind, seed, create, tick - 1, tick - 1));
            if (!stepFailed) dumps.Append(DumpBlock(kind, seed, tick, run.World));
            string file = kind + "-trace-seed" + seed + ".txt";
            report.WriteArtifact(file, dumps.ToString());
            string compare = "node tools/port/dump-state.mjs " + kind + " " + seed + " " + (tick > 0 ? (tick - 1) + " " : "") + tick;
            report.Fail(name, "first fault at tick " + tick + ": " + fault + " | dumps: dotnet/out/" + file + "; compare with: " + compare);
            return false;
        }

        /// Writes the dumps of ticks first to last of a new run to dotnet/out/<kind>-window-seed<seed>.txt; returns the file name.
        public static string WriteWindow(Report report, string kind, int seed, Func<SteppedRun> create, int first, int last)
        {
            string file = kind + "-window-seed" + seed + ".txt";
            report.WriteArtifact(file, DumpTicks(kind, seed, create, first, last));
            report.Note("compare with: node tools/port/dump-state.mjs " + kind + " " + seed + " $(seq " + first + " " + last + ")");
            return file;
        }

        /// The dumps of ticks first to last of a new run, each headed as tools/port/dump-state.mjs heads it.
        /// A step that throws ends the text with a line that starts with "!!!".
        public static string DumpTicks(string kind, int seed, Func<SteppedRun> create, int first, int last)
        {
            StringBuilder text = new StringBuilder();
            SteppedRun run;
            try
            {
                run = create();
            }
            catch (Exception error)
            {
                text.Append("!!! building the world threw ").Append(OneLine(error)).Append('\n');
                return text.ToString();
            }
            // Count the steps here rather than trust world.tick of the port.
            int at = 0;
            for (int tick = first; tick <= last; tick++)
            {
                try
                {
                    while (at < tick)
                    {
                        run.Advance();
                        at += 1;
                    }
                }
                catch (Exception error)
                {
                    text.Append("!!! the step to tick ").Append(N(at + 1)).Append(" threw ").Append(OneLine(error)).Append('\n');
                    break;
                }
                text.Append(DumpBlock(kind, seed, tick, run.World));
            }
            return text.ToString();
        }

        /// "=== <kind> seed=<seed> tick=<tick>" and the dump, as tools/port/dump-state.mjs writes them.
        public static string DumpBlock(string kind, int seed, int tick, WorldState world)
        {
            string head = "=== " + kind + " seed=" + N(seed) + " tick=" + N(tick) + "\n";
            try
            {
                return head + WorldDump.Dump(world);
            }
            catch (Exception error)
            {
                return head + "!!! the dump threw " + OneLine(error) + "\n";
            }
        }

        private static string OneLine(Exception error)
        {
            return (error.GetType().FullName + ": " + error.Message).Replace('\n', ' ').Replace('\r', ' ');
        }
    }
}
