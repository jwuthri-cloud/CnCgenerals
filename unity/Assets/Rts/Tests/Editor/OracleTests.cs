// The oracle check of the logic port, inside Unity (docs/unity/port-conventions.md, section 9).
//
// CI compares the C# port with the oracle files outside Unity (dotnet/Rts.Port.Tests). These tests do the
// same comparison with Unity's own compiler and runtime, so they prove that Unity gives the same bytes.
// Each test builds its JSON line as bench/engine-hashes.mjs and bench/engine-match-hashes.mjs do
// (JSON.stringify: no spaces, an absent winner is null, hashes unsigned) and compares it with the line
// of the same seed in dotnet/oracle/.
//
// The tests that run all 20 seeds of a file are in the category "Slow" and are explicit: they run only
// when a run selects that category (for example -testCategory "Slow").
//
// The test framework has a default time limit per test (its changelog names it, without a number), so each
// test sets its own limit with NUnit's Timeout attribute, which the framework honours (changelog 1.3.4,
// 1.4.6). The test bodies use only Rts.Core and System.IO, no Unity API, so they do not depend on the
// thread that runs them. The repository folder is found once, in OneTimeSetUp.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using NUnit.Framework;
using Rts.Sim;

namespace Rts.Tests
{
    [TestFixture]
    public sealed class OracleTests
    {
        // The same numbers as bench/engine-hashes.mjs, bench/engine-match-hashes.mjs and tools/port/write-oracles.mjs.
        private const int SEEDS = 20;
        private const int UNITS_PER_SIDE = 250;
        private const int SCENARIO_TICKS = 10020;
        private const int SCENARIO_HASH_INTERVAL_TICKS = 30; // src/scenario/hash-sequence.ts
        // 60 minutes of game time (30 before slice 9: the watched match of seed 4 now runs 52 minutes).
        private const int MATCH_MAX_TICKS = 108000;
        private const int MATCH_HASH_INTERVAL_TICKS = 300;

        // Milliseconds. Generous: the Mono back end of the editor is slower than Node.
        private const int ONE_SEED_TIMEOUT = 600000; // 10 minutes
        private const int ALL_SEEDS_TIMEOUT = 3600000; // 1 hour

        private string repositoryFolder;

        [OneTimeSetUp]
        public void FindRepository()
        {
            // Application.dataPath is <repository>/unity/Assets in the editor.
            string assets = UnityEngine.Application.dataPath;
            repositoryFolder = Path.GetFullPath(Path.Combine(assets, "..", ".."));
        }

        [TestCase(1)]
        [TestCase(2)]
        [TestCase(3)]
        [Timeout(ONE_SEED_TIMEOUT)]
        public void ScenarioSeedGivesTheOracleLine(int seed)
        {
            string fault = CheckScenarioSeed(seed, ReadOracle("engine-hashes.jsonl"));
            if (fault != null) Assert.Fail(fault);
        }

        [Test]
        [Timeout(ONE_SEED_TIMEOUT)]
        public void MatchSeed4GivesTheOracleLine()
        {
            JsonValue mapJson = ReadMapJson();
            string fault = CheckMatchSeed(4, mapJson, ReadOracle("engine-match-hashes.jsonl"));
            if (fault != null) Assert.Fail(fault);
        }

        /// The parity check of the match setting "Resources per deposit": seed 4 at 25%, against
        /// dotnet/oracle/engine-match-resources.jsonl (tools/port/write-oracles.mjs).
        [Test]
        [Timeout(ONE_SEED_TIMEOUT)]
        public void MatchSeed4WithLowResourcesGivesTheOracleLine()
        {
            JsonValue mapJson = ReadMapJson();
            string fault = CheckMatchSeed(4, mapJson, ReadOracle("engine-match-resources.jsonl"), 25);
            if (fault != null) Assert.Fail(fault);
        }

        [Test]
        [Category("Slow")]
        [Explicit("Runs all 20 seeds of the scenario; select the category Slow")]
        [Timeout(ALL_SEEDS_TIMEOUT)]
        public void AllScenarioSeedsGiveTheOracleFile()
        {
            string[] expected = ReadOracle("engine-hashes.jsonl");
            List<string> faults = new List<string>();
            if (expected.Length != SEEDS) faults.Add("engine-hashes.jsonl has " + expected.Length + " lines, expected " + SEEDS);
            for (int seed = 1; seed <= SEEDS; seed++)
            {
                string fault = CheckScenarioSeed(seed, expected);
                if (fault != null) faults.Add(fault);
            }
            if (faults.Count > 0) Assert.Fail(faults.Count + " fault(s):\n" + string.Join("\n", faults.ToArray()));
        }

        [Test]
        [Category("Slow")]
        [Explicit("Runs all 20 matches; select the category Slow")]
        [Timeout(ALL_SEEDS_TIMEOUT)]
        public void AllMatchSeedsGiveTheOracleFile()
        {
            string[] expected = ReadOracle("engine-match-hashes.jsonl");
            JsonValue mapJson = ReadMapJson();
            List<string> faults = new List<string>();
            if (expected.Length != SEEDS) faults.Add("engine-match-hashes.jsonl has " + expected.Length + " lines, expected " + SEEDS);
            for (int seed = 1; seed <= SEEDS; seed++)
            {
                string fault = CheckMatchSeed(seed, mapJson, expected);
                if (fault != null) faults.Add(fault);
            }
            if (faults.Count > 0) Assert.Fail(faults.Count + " fault(s):\n" + string.Join("\n", faults.ToArray()));
        }

        /// TS: collectHashes(startScenario(buildScenario({ seed, unitsPerSide: 250 })), 10020).
        /// Returns null when the line equals the oracle line of the seed, else a description of the fault.
        private static string CheckScenarioSeed(int seed, string[] oracleLines)
        {
            string name = "scenario seed " + seed;
            List<uint> hashes;
            try
            {
                Rts.Scenarios.ScenarioOptions options = new Rts.Scenarios.ScenarioOptions { seed = seed, unitsPerSide = UNITS_PER_SIDE };
                WorldState world = Rts.Scenarios.IndexModule.StartScenario(Rts.Scenarios.BuildModule.BuildScenario(options));
                hashes = Rts.Scenarios.HashSequenceModule.CollectHashes(world, SCENARIO_TICKS);
            }
            catch (Exception error)
            {
                return name + ": the run threw " + error.GetType().FullName + ": " + error.Message;
            }

            // TS: JSON.stringify({ seed, unitsPerSide, ticks, hashes })
            StringBuilder line = new StringBuilder();
            line.Append("{\"seed\":").Append(N(seed));
            line.Append(",\"unitsPerSide\":").Append(N(UNITS_PER_SIDE));
            line.Append(",\"ticks\":").Append(N(SCENARIO_TICKS));
            line.Append(",\"hashes\":[");
            AppendHashes(line, hashes);
            line.Append("]}");

            // Hash k is the hash at tick 30 * k (the first one is taken before the first step).
            return CompareLine(name, seed, line.ToString(), hashes, oracleLines, SCENARIO_HASH_INTERVAL_TICKS, 0);
        }

        /// TS: createMatch({ seed, map: parseMapFile(mapJson), maxTicks: 108000 }, createAiPlayer), stepped until
        /// it is over, with the world hash after every step that ends on a multiple of 300 ticks.
        /// resourcePercent: null leaves the setting out, as the 20 lines of engine-match-hashes.jsonl do.
        private static string CheckMatchSeed(int seed, JsonValue mapJson, string[] oracleLines, int? resourcePercent = null)
        {
            string name = "match seed " + seed;
            List<uint> hashes = new List<uint>();
            Rts.Matches.MatchResult result;
            try
            {
                Rts.Matches.MatchOptions options = new Rts.Matches.MatchOptions
                {
                    seed = seed,
                    map = Rts.Matches.MapFileModule.ParseMapFile(mapJson),
                    maxTicks = MATCH_MAX_TICKS,
                    resourcePercent = resourcePercent,
                    // Each parity match plays the faction pairing of its seed (tools/port/write-oracles.mjs).
                    factions = Rts.Matches.MatchModule.OraclePairing(seed),
                };
                Rts.Matches.Match match = Rts.Matches.MatchModule.CreateMatch(options, Rts.Ai.IndexModule.CreateAiPlayer);
                while (!match.over)
                {
                    match.Step();
                    if (match.world.tick % MATCH_HASH_INTERVAL_TICKS == 0) hashes.Add(HashModule.HashWorld(match.world));
                }
                result = match.Result();
            }
            catch (Exception error)
            {
                return name + ": the run threw " + error.GetType().FullName + ": " + error.Message;
            }

            // TS: JSON.stringify({ seed, winner, reason, ticks, finalHash, hashes }); an absent winner is null.
            StringBuilder line = new StringBuilder();
            line.Append("{\"seed\":").Append(N(seed));
            if (resourcePercent.HasValue) line.Append(",\"resourcePercent\":").Append(N(resourcePercent.Value));
            line.Append(",\"winner\":").Append(result.winner.HasValue ? N(result.winner.Value) : "null");
            line.Append(",\"reason\":").Append(JsonString(result.reason));
            line.Append(",\"ticks\":").Append(N(result.ticks));
            line.Append(",\"finalHash\":").Append(N(result.finalHash));
            line.Append(",\"hashes\":[");
            AppendHashes(line, hashes);
            line.Append("]}");

            // Hash k is the hash at tick 300 * (k + 1).
            return CompareLine(name, seed, line.ToString(), hashes, oracleLines, MATCH_HASH_INTERVAL_TICKS, MATCH_HASH_INTERVAL_TICKS);
        }

        /// Null when the line equals the oracle line of the seed. Else the seed and the index of the first
        /// hash that differs, or the other field that differs.
        private static string CompareLine(string name, int seed, string actual, List<uint> hashes, string[] oracleLines, int interval, int firstTick)
        {
            string expected = FindLine(oracleLines, seed);
            if (expected == null) return name + ": the oracle file has no line for seed " + seed;
            if (actual == expected) return null;

            JsonValue expectedJson;
            JsonValue actualJson;
            try
            {
                expectedJson = JsonValue.Parse(expected);
                actualJson = JsonValue.Parse(actual);
            }
            catch (SimException error)
            {
                return name + ": the lines differ, and one of them is not JSON: " + error.Message;
            }

            JsonValue expectedHashes = expectedJson.Get("hashes");
            if (expectedHashes == null || expectedHashes.kind != JsonKind.Array) return name + ": the oracle line has no hash list";
            int count = expectedHashes.items.Count;
            for (int i = 0; i < hashes.Count && i < count; i++)
            {
                JsonValue item = expectedHashes.items[i];
                if (!item.isInteger || item.intValue != hashes[i])
                {
                    return name + ": first different hash at index " + i + " (tick " + (firstTick + interval * i) + "): expected "
                        + item.numberText + ", found " + N(hashes[i]);
                }
            }
            if (hashes.Count != count)
            {
                int index = hashes.Count < count ? hashes.Count : count;
                return name + ": first different hash at index " + index + ": expected " + count + " hashes, found " + hashes.Count;
            }

            // The hashes agree: name the first other field that differs.
            foreach (string key in expectedJson.keys)
            {
                if (key == "hashes") continue;
                string expectedText = FieldText(expectedJson.Get(key));
                string actualText = FieldText(actualJson.Get(key));
                if (expectedText != actualText) return name + ": the hashes agree, but " + key + " differs: expected " + expectedText + ", found " + actualText;
            }
            return name + ": the hashes and the fields agree, but the text of the line differs (order of the keys or spacing)";
        }

        /// The line of the oracle file whose "seed" is `seed`, or null.
        private static string FindLine(string[] lines, int seed)
        {
            foreach (string line in lines)
            {
                JsonValue json;
                try
                {
                    json = JsonValue.Parse(line);
                }
                catch (SimException)
                {
                    continue;
                }
                JsonValue lineSeed = json.Get("seed");
                if (lineSeed != null && lineSeed.isInteger && lineSeed.intValue == seed) return line;
            }
            return null;
        }

        /// The lines of an oracle file written by Node: split at "\n", without the empty piece after the last line feed.
        private string[] ReadOracle(string fileName)
        {
            string path = Path.Combine(repositoryFolder, "dotnet", "oracle", fileName);
            if (!File.Exists(path)) Assert.Fail("the oracle file dotnet/oracle/" + fileName + " is missing");
            string text = File.ReadAllText(path);
            List<string> lines = new List<string>(text.Split('\n'));
            if (lines.Count > 0 && lines[lines.Count - 1].Length == 0) lines.RemoveAt(lines.Count - 1);
            for (int i = 0; i < lines.Count; i++) lines[i] = lines[i].TrimEnd('\r');
            return lines.ToArray();
        }

        private JsonValue ReadMapJson()
        {
            string path = Path.Combine(repositoryFolder, "maps", "spike-crossing", "map.json");
            if (!File.Exists(path)) Assert.Fail("the map file maps/spike-crossing/map.json is missing");
            return JsonValue.Parse(File.ReadAllText(path));
        }

        private static void AppendHashes(StringBuilder text, List<uint> hashes)
        {
            for (int i = 0; i < hashes.Count; i++)
            {
                if (i > 0) text.Append(',');
                text.Append(N(hashes[i]));
            }
        }

        private static string N(long value)
        {
            return value.ToString(CultureInfo.InvariantCulture);
        }

        /// JSON.stringify of a plain string (the match reasons have no character that needs an escape but these two); null as null.
        private static string JsonString(string value)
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

        /// A member of a JSON line as JSON.stringify writes it, or "(missing)".
        private static string FieldText(JsonValue value)
        {
            if (value == null) return "(missing)";
            if (value.kind == JsonKind.Null) return "null";
            if (value.kind == JsonKind.Number) return value.numberText;
            if (value.kind == JsonKind.String) return JsonString(value.stringValue);
            if (value.kind == JsonKind.Bool) return value.boolValue ? "true" : "false";
            return "(" + value.kind + ")";
        }
    }
}
