// The test of the part "runner" (docs/unity/unity-layer.md, section 7.7): MatchConfig, FrameTimesModule,
// TimingStatsModule and MatchRunner of unity/Assets/Rts/Run/.
// - Against dotnet/oracle/run/runner.txt (tools/port/run-oracles/runner.mjs): the line formats are described at the
//   top of that file, and every text below has its twin there. The trace sections were written by the browser
//   build's own worker (src/web/play-worker.ts) under a fake timer and clock; this test plays the same lines through
//   MatchRunner, with a "frame" line as one Pump.
// - Hand checks of the rules that have no TypeScript twin: the start hold, the pull model of the events, the guard,
//   the checks of the times and the clock, the header of the replay, and the makers of MatchConfig. One more check
//   covers -0 in the sort of the timings, which an oracle input cannot write. Their expected values are worked out in
//   the comments.
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using Rts.Matches;
using Rts.Play;
using Rts.Run;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class RunRunnerTest
    {
        private const string KEY = "runner";
        private const string MAP = "spike-crossing";
        private const int BARRACKS = 1;
        // A free tile for a barracks near the headquarters of player 0 (centre tile 18, 18) at the start of seed 4: the
        // tile of probe 1 of the trace "play", answered null there.
        private const int FREE_TILE_X = 21;
        private const int FREE_TILE_Y = 16;
        // The watched match of seed 4 (dotnet/oracle/play/session-watch.txt, its last "replay result" line);
        // milestone-1 slice 2 changed it on purpose (the 5 x 5 damage table and target flags; it was winner 0, 7183, 1764136411),
        // and slice 3 again (four factions; a watched match plays the oracle pairing, USA against China; it was 1, 12006,
        // 1639972452), and slice 4 again (power grid and defences; it was 1, 7501, 2388238927), and slice 5 again (capture
        // points; it was 0, 16130, 2079118892), and slice 6 again (tech buildings, upgrades and income buildings; it
        // was 0, 12830, 318444209), slice 7 again (veterancy; it was 1, 10168, 1454028605), and slice 10 again
        // (superweapons and the Iraq Forward Post; it was 1, 8987, 1934906261), and slice 8 again
        // (aircraft and anti-air; it was 1, 10900, 1107208871), and slice 11 again (the balance pass; it was
        // 0, 29718, 1625167083), and the AI habits again (it was 0, 48959, 4218450281), and slice 9 (player rank and rank
        // powers; it was 0, 39395, 1746421247): docs/unity/round-log.md.
        private const int WATCH_WINNER = 1;
        private const int WATCH_TICKS = 18467;
        private const uint WATCH_FINAL_HASH = 1939320688;

        public static void Run(string root, Report report)
        {
            JsonValue mapJson = ReadMapJson(root);
            RunTestTools.CheckSections(root, KEY, report, (section, t) => Produce(section, t, mapJson));
            HandChecks(report, mapJson);
        }

        private static JsonValue ReadMapJson(string root)
        {
            string text = File.ReadAllText(Path.Combine(root, "maps", MAP, "map.json"), Encoding.UTF8);
            return JsonValue.Parse(text);
        }

        private static void Produce(OracleSection section, SectionOut t, JsonValue mapJson)
        {
            switch (section.header)
            {
                case "timing-stats": TimingStats(section, t); return;
                case "frame-times": FrameTimesCases(section, t); return;
                case "match-config": MatchConfigCases(section, t); return;
                case "frame rates": FrameRates(section, t); return;
            }
            if (section.header.StartsWith("trace ", StringComparison.Ordinal))
            {
                Trace(section, t, mapJson);
                return;
            }
            throw new FormatException("unknown runner section: " + section.header);
        }

        // ---------------------------------------------------------------- timing-stats

        private static string SummaryText(TimingSummary s)
        {
            return "p50=" + Lines.R(s.p50Ms) + " p95=" + Lines.R(s.p95Ms) + " p99=" + Lines.R(s.p99Ms) + " max=" + Lines.R(s.maxMs)
                + " mean=" + Lines.R(s.meanMs);
        }

        private static void TimingStats(OracleSection section, SectionOut t)
        {
            foreach (string line in section.lines)
            {
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                if (w[0] != "summarize" || w.Length != 2) throw new FormatException("unknown timing-stats case: " + input);
                double[] values = w[1] == "-" ? new double[0] : Lines.Reals(w[1]);
                t.Case(input, () => SummaryText(TimingStatsModule.SummarizeTimings(values)));
            }
        }

        // ---------------------------------------------------------------- frame-times

        private static string StatsText(FrameTimeStats s)
        {
            if (s == null) return "null";
            return "p50=" + Lines.R(s.p50Ms) + " p95=" + Lines.R(s.p95Ms) + " max=" + Lines.R(s.maxMs) + " cpuP95=" + Lines.R(s.cpuP95Ms)
                + " samples=" + Lines.N(s.samples) + " hidden=" + Lines.B(s.hidden);
        }

        private static void FrameTimesCases(OracleSection section, SectionOut t)
        {
            // The cases act on the frame times of the last "times" line that did not throw.
            FrameTimes times = null;
            foreach (string line in section.lines)
            {
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "times":
                    {
                        int capacity = Lines.Int(w[1]);
                        t.Case(input, () =>
                        {
                            times = FrameTimesModule.CreateFrameTimes(capacity);
                            return "ok";
                        });
                        break;
                    }
                    case "add":
                    {
                        double interval = Lines.Real(w[1]);
                        double cpu = Lines.Real(w[2]);
                        bool hidden = Lines.Bool(w[3]);
                        t.Case(input, () =>
                        {
                            times.Add(interval, cpu, hidden);
                            return "ok";
                        });
                        break;
                    }
                    case "frameRate":
                    {
                        int recent = Lines.Int(w[1]);
                        t.Case(input, () => Lines.R(times.FrameRate(recent)));
                        break;
                    }
                    case "stats":
                        t.Case(input, () => StatsText(times.Stats()));
                        break;
                    default:
                        throw new FormatException("unknown frame-times case: " + input);
                }
            }
        }

        // ---------------------------------------------------------------- match-config

        private static string SpeedList(int[] speeds)
        {
            List<string> items = new List<string>();
            foreach (int speed in speeds) items.Add(Lines.Speed(speed));
            return Lines.Join(items);
        }

        private static string ConfigText(MatchConfig c)
        {
            return "seed=" + Lines.N(c.seed) + " map=" + c.mapName + " watch=" + Lines.B(c.watch) + " speed=" + Lines.Speed(c.speed)
                + " fog=" + Lines.B(c.fog) + " viewer=" + Lines.Player(c.viewer) + " sightViewer=" + Lines.Player(c.sightViewer)
                + " speeds=" + SpeedList(c.speedChoices);
        }

        private static void MatchConfigCases(OracleSection section, SectionOut t)
        {
            foreach (string line in section.lines)
            {
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                if (w[0] != "config") throw new FormatException("unknown match-config case: " + input);
                Dictionary<string, string> keys = Lines.Keys(w, 1);
                long seed = Lines.Long(keys["seed"]);
                string map = keys["map"];
                bool watch = Lines.Bool(keys["watch"]);
                int speed = Lines.SpeedOf(keys["speed"]);
                bool? fog = keys["fog"] == "default" ? (bool?)null : Lines.Bool(keys["fog"]);
                t.Case(input, () => ConfigText(MatchConfig.Create(seed, map, watch, speed, fog)));
            }
        }

        // ---------------------------------------------------------------- frame rates

        private static void FrameRates(OracleSection section, SectionOut t)
        {
            foreach (string line in section.lines)
            {
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                if (w[0] != "rate") throw new FormatException("unknown frame rates case: " + input);
                Dictionary<string, string> keys = Lines.Keys(w, 1);
                double frameMs = Lines.Real(keys["frameMs"]);
                int speed = Lines.SpeedOf(keys["speed"]);
                int frames = Lines.Int(keys["frames"]);
                t.Case(input, () =>
                {
                    // TS: createPacer(speed, 1000), then wake(1000 + k * frameMs) for k = 1 to frames.
                    Pacer pacer = PacerModule.CreatePacer(speed, 1000);
                    SortedDictionary<int, int> counts = new SortedDictionary<int, int>();
                    long total = 0;
                    for (int k = 1; k <= frames; k++)
                    {
                        WakePlan plan = pacer.Wake(1000 + k * frameMs);
                        total += plan.ticks;
                        int seen;
                        counts.TryGetValue(plan.ticks, out seen);
                        counts[plan.ticks] = seen + 1;
                    }
                    List<string> perFrame = new List<string>();
                    foreach (KeyValuePair<int, int> entry in counts) perFrame.Add(Lines.N(entry.Key) + ":" + Lines.N(entry.Value));
                    return "ticks=" + Lines.N(total) + " perFrame=" + Lines.Join(perFrame);
                });
            }
        }

        // ---------------------------------------------------------------- traces

        /// The fake clock of the traces: base + step * k, where k counts the reads since the last At. The worker's
        /// wake reads the clock once for the pacer (k = 0 there, base itself); MatchRunner takes that time as nowMs, so
        /// its first read at speed max is base + step, as the worker's second read.
        private sealed class TraceClock
        {
            public double step;
            private double base_; // "base" is a C# keyword
            private int k;

            public void At(double ms)
            {
                base_ = ms;
                k = 0;
            }

            public double Read()
            {
                k++;
                return base_ + step * k;
            }
        }

        private static string ReplayFields(ReplayFile replay)
        {
            return "endTick=" + Lines.N(replay.endTick) + " finalHash=" + Lines.N(replay.finalHash) + " commands=" + Lines.N(replay.commands.Length)
                + " hashes=" + Lines.N(replay.hashes.Length);
        }

        private static string EventText(RunnerEvent e)
        {
            switch (e.kind)
            {
                case "snapshot":
                {
                    Snapshot s = e.snapshot;
                    return "snapshot tick=" + Lines.N(s.tick) + " over=" + Lines.B(s.over) + " count=" + Lines.N(s.count) + " credits=" + Lines.NumberList(s.credits);
                }
                case "probe":
                    return "probe " + Lines.N(e.request) + " " + (e.refusal ?? "null");
                case "ended":
                {
                    MatchResult r = e.result;
                    return "ended winner=" + Lines.Player(r.winner) + " reason=" + r.reason + " ticks=" + Lines.N(r.ticks) + " finalHash=" + Lines.N(r.finalHash);
                }
                case "replay":
                    return "replay " + ReplayFields(e.replay);
                case "error":
                    return "error";
                default:
                    throw new InvalidOperationException("unknown runner event kind " + e.kind);
            }
        }

        private static string EventsText(List<RunnerEvent> events)
        {
            if (events.Count == 0) return "-";
            List<string> texts = new List<string>();
            foreach (RunnerEvent e in events) texts.Add(EventText(e));
            return string.Join(" | ", texts);
        }

        private static void Trace(OracleSection section, SectionOut t, JsonValue mapJson)
        {
            TraceClock clock = new TraceClock();
            MatchRunner runner = null;
            foreach (string line in section.lines)
            {
                string input = Lines.InputOf(line);
                string[] w = input.Split(' ');
                switch (w[0])
                {
                    case "start":
                    {
                        Dictionary<string, string> keys = Lines.Keys(w, 1);
                        long seed = Lines.Long(keys["seed"]);
                        int? human = Lines.Viewer(keys["human"]);
                        if (human != null && human.Value != MatchConfig.HUMAN_PLAYER) throw new FormatException("the human player must be " + MatchConfig.HUMAN_PLAYER + ": " + input);
                        int speed = Lines.SpeedOf(keys["speed"]);
                        double at = Lines.Real(keys["at"]);
                        double step = Lines.Real(keys["step"]);
                        t.Case(input, () =>
                        {
                            clock.step = step;
                            clock.At(at);
                            runner = new MatchRunner(MatchConfig.Create(seed, MAP, human == null, speed, null), mapJson, clock.Read, at);
                            return "-";
                        });
                        break;
                    }
                    case "release":
                    {
                        double at = Lines.Real(Lines.Keys(w, 1)["at"]);
                        t.Case(input, () =>
                        {
                            clock.At(at);
                            runner.ReleaseHold(at);
                            return "-";
                        });
                        break;
                    }
                    case "frame":
                    {
                        double at = Lines.Real(Lines.Keys(w, 1)["at"]);
                        t.Case(input, () =>
                        {
                            clock.At(at);
                            return EventsText(runner.Pump(at));
                        });
                        break;
                    }
                    case "pause":
                    {
                        bool paused = Lines.Bool(w[1]);
                        double at = Lines.Real(Lines.Keys(w, 2)["at"]);
                        t.Case(input, () =>
                        {
                            clock.At(at);
                            runner.SetPaused(paused, at);
                            return "-";
                        });
                        break;
                    }
                    case "speed":
                    {
                        int speed = Lines.SpeedOf(w[1]);
                        t.Case(input, () =>
                        {
                            runner.SetSpeed(speed);
                            return "-";
                        });
                        break;
                    }
                    case "probe":
                    {
                        Dictionary<string, string> keys = Lines.Keys(w, 1);
                        int request = Lines.Int(keys["request"]);
                        int typeIndex = Lines.Int(keys["typeIndex"]);
                        int tileX = Lines.Int(keys["tileX"]);
                        int tileY = Lines.Int(keys["tileY"]);
                        t.Case(input, () =>
                        {
                            runner.Probe(request, typeIndex, tileX, tileY);
                            return "-";
                        });
                        break;
                    }
                    case "intent":
                    {
                        PlayerIntent intent = Lines.ParseIntent(w, 1);
                        t.Case(input, () =>
                        {
                            runner.Submit(intent);
                            return "-";
                        });
                        break;
                    }
                    case "replay":
                        t.Case(input, () => ReplayFields(runner.Replay()));
                        break;
                    default:
                        throw new FormatException("unknown trace action: " + input);
                }
            }
        }

        // ---------------------------------------------------------------- hand checks

        private static void HandChecks(Report report, JsonValue mapJson)
        {
            Guarded(report, "runner: start hold", () => StartHold(report, mapJson));
            Guarded(report, "runner: pause while held", () => PauseWhileHeld(report, mapJson));
            Guarded(report, "runner: max budget", () => MaxBudget(report, mapJson));
            Guarded(report, "runner: queued events first", () => QueuedEventsFirst(report, mapJson));
            Guarded(report, "runner: watched match to the end", () => WatchedToTheEnd(report, mapJson));
            Guarded(report, "runner: release twice", () => ReleaseTwice(report, mapJson));
            Guarded(report, "runner: time not finite", () => TimeNotFinite(report, mapJson));
            Guarded(report, "runner: probe while watching", () => ProbeWhileWatching(report, mapJson));
            Guarded(report, "runner: bad speed", () => BadSpeed(report, mapJson));
            Guarded(report, "runner: bad constructor arguments", () => BadConstructorArguments(report, mapJson));
            Guarded(report, "runner: release at NaN", () => ReleaseNotFinite(report, mapJson));
            Guarded(report, "runner: clock not finite", () => ClockNotFinite(report, mapJson));
            Guarded(report, "runner: replay header", () => ReplayHeader(report, mapJson));
            Guarded(report, "match config: makers", () => ConfigMakers(report));
            Guarded(report, "match config: errors", () => ConfigErrors(report));
            Guarded(report, "timing stats: zeros", () => TimingZeros(report));
        }

        /// A check method that throws is one failed check with the exception.
        private static void Guarded(Report report, string name, Action check)
        {
            try
            {
                check();
            }
            catch (Exception error)
            {
                report.Fail(name, "threw " + error);
            }
        }

        private static void Expect(Report report, string name, string actual, string expected)
        {
            report.Check(actual == expected, name, "got \"" + actual + "\", expected \"" + expected + "\"");
        }

        private static MatchRunner PersonRunner(JsonValue mapJson, double nowMs)
        {
            return new MatchRunner(MatchConfig.Create(4, MAP, false, 1, null), mapJson, ClockNotRead, nowMs);
        }

        /// The clock of a runner at a numeric speed: MatchRunner reads it only at speed max.
        private static double ClockNotRead()
        {
            throw new InvalidOperationException("the clock was read at a numeric speed");
        }

        private static void StartHold(Report report, JsonValue mapJson)
        {
            MatchRunner runner = PersonRunner(mapJson, 0);
            Expect(report, "runner: start hold: first Pump", EventsText(runner.Pump(0)), "snapshot tick=0 over=false count=6 credits=3000,3000");
            report.Check(runner.holding && !runner.paused, "runner: start hold: state", "holding " + runner.holding + ", paused " + runner.paused);
            // Held for 4983 ms. Without the hold, each of these Pumps would run about one tick (33 ms at 30 ticks per second).
            int delivered = 0;
            for (int k = 1; k <= 151; k++) delivered += runner.Pump(33 * k).Count;
            report.Check(delivered == 0, "runner: start hold: no event while held", delivered + " events");
            // The held time never counts: at 5033, floor(33 * 30 * 1 / 1000) = 0 ticks; at 5034, floor(1.02) = 1.
            runner.ReleaseHold(5000);
            report.Check(!runner.holding, "runner: start hold: released", "holding " + runner.holding);
            Expect(report, "runner: start hold: 33 ms after the release", EventsText(runner.Pump(5033)), "-");
            Expect(report, "runner: start hold: 34 ms after the release", EventsText(runner.Pump(5034)), "snapshot tick=1 over=false count=6 credits=3000,3000");
        }

        private static void PauseWhileHeld(Report report, JsonValue mapJson)
        {
            MatchRunner runner = PersonRunner(mapJson, 0);
            runner.Pump(0);
            runner.SetPaused(true, 100);
            report.Check(runner.paused && runner.holding, "runner: pause while held: kept", "paused " + runner.paused + ", holding " + runner.holding);
            // The release gives the pacer the person's pause: still paused, so 9.8 s run no tick.
            runner.ReleaseHold(200);
            Expect(report, "runner: pause while held: after the release", EventsText(runner.Pump(10000)), "-");
            report.Check(runner.paused && !runner.holding, "runner: pause while held: state", "paused " + runner.paused + ", holding " + runner.holding);
            // Unpaused at 10000: floor(34 * 30 / 1000) = 1 tick at 10034.
            runner.SetPaused(false, 10000);
            Expect(report, "runner: pause while held: unpaused", EventsText(runner.Pump(10034)), "snapshot tick=1 over=false count=6 credits=3000,3000");
            report.Check(!runner.stopped, "runner: pause while held: no error", "error " + runner.error);
        }

        private static void MaxBudget(Report report, JsonValue mapJson)
        {
            TraceClock clock = new TraceClock { step = 1 };
            MatchRunner runner = new MatchRunner(MatchConfig.Create(4, MAP, true, ProtocolModule.SPEED_MAX, null), mapJson, clock.Read, 1000);
            clock.At(1000);
            Expect(report, "runner: max budget: held", EventsText(runner.Pump(1000)), "snapshot tick=0 over=false count=6 credits=3000,3000");
            // The budget ends at 2000 + 12. The reads give 2001 to 2011 (11 ticks), then 2012, which is not below it.
            runner.ReleaseHold(2000);
            clock.At(2000);
            List<RunnerEvent> events = runner.Pump(2000);
            report.Check(events.Count == 1 && events[0].kind == "snapshot" && events[0].snapshot.tick == 11 && !events[0].snapshot.over,
                "runner: max budget: 11 ticks", EventsText(events));
        }

        private static void QueuedEventsFirst(Report report, JsonValue mapJson)
        {
            MatchRunner runner = PersonRunner(mapJson, 0);
            List<RunnerEvent> first = runner.Pump(0);
            int count = first.Count;
            runner.ReleaseHold(0);
            // Nothing waits for a tick, so the gate lets the probe out at once; the answer waits for the next Pump.
            runner.Probe(5, BARRACKS, FREE_TILE_X, FREE_TILE_Y);
            report.Check(first.Count == count, "runner: queued events first: the handed list stays", first.Count + " events, expected " + count);
            // The probe of the call comes before the snapshot of the wake (floor(34 * 30 / 1000) = 1 tick).
            Expect(report, "runner: queued events first: order", EventsText(runner.Pump(34)), "probe 5 null | snapshot tick=1 over=false count=6 credits=3000,3000");
        }

        private static void WatchedToTheEnd(Report report, JsonValue mapJson)
        {
            TraceClock clock = new TraceClock { step = 0.25 };
            MatchRunner runner = new MatchRunner(MatchConfig.Create(4, MAP, true, ProtocolModule.SPEED_MAX, null), mapJson, clock.Read, 0);
            clock.At(0);
            runner.Pump(0);
            runner.ReleaseHold(33);
            List<RunnerEvent> last = null;
            double ms = 33;
            for (int frame = 0; frame < 2000 && !runner.ended; frame++)
            {
                clock.At(ms);
                last = runner.Pump(ms);
                ms += 33;
            }
            report.Check(runner.ended && !runner.stopped, "runner: watched: ended", "ended " + runner.ended + ", error " + runner.error);
            if (last == null || !runner.ended) return;
            report.Check(last.Count == 3 && last[0].kind == "snapshot" && last[0].snapshot.over && last[0].snapshot.tick == WATCH_TICKS
                && last[1].kind == "ended" && last[2].kind == "replay", "runner: watched: last events", EventsText(last));
            MatchResult result = runner.result;
            report.Check(result != null && result.winner == WATCH_WINNER && result.reason == "elimination" && result.ticks == WATCH_TICKS && result.finalHash == WATCH_FINAL_HASH,
                "runner: watched: result", result == null ? "null" : Lines.Result(result));
            report.Check(last.Count == 3 && ReferenceEquals(last[1].result, result) && ReferenceEquals(last[2].replay, runner.finalReplay),
                "runner: watched: the events hold the kept objects", EventsText(last));
            ReplayFile replay = runner.finalReplay;
            // 18467 / 300 = 61 interval hashes; no person, so no command.
            report.Check(replay != null && replay.finalHash == WATCH_FINAL_HASH && replay.endTick == WATCH_TICKS && replay.commands.Length == 0 && replay.hashes.Length == 61,
                "runner: watched: final replay", replay == null ? "null" : ReplayFields(replay));
            Expect(report, "runner: watched: no event after the end", EventsText(runner.Pump(ms)), "-");
            // An intent after the end is ignored before anything else, even in a watched match.
            runner.Submit(new PlayerIntent { type = "stop", units = new EntityRef[0] });
            Expect(report, "runner: watched: intent after the end", EventsText(runner.Pump(ms + 33)), "-");
            report.Check(!runner.stopped, "runner: watched: no error after the end", "error " + runner.error);
        }

        private static void ReleaseTwice(Report report, JsonValue mapJson)
        {
            const string message = "match runner: the start hold is already released";
            MatchRunner runner = PersonRunner(mapJson, 0);
            runner.Pump(0);
            runner.ReleaseHold(10);
            runner.ReleaseHold(20);
            report.Check(runner.stopped && runner.error == message, "runner: release twice: stopped", "error " + runner.error);
            List<RunnerEvent> events = runner.Pump(30);
            report.Check(events.Count == 1 && events[0].kind == "error" && events[0].message == message, "runner: release twice: one error event", EventsText(events));
            runner.Submit(new PlayerIntent { type = "build", typeIndex = BARRACKS, tileX = FREE_TILE_X, tileY = FREE_TILE_Y });
            runner.Probe(1, BARRACKS, FREE_TILE_X, FREE_TILE_Y);
            runner.SetSpeed(2);
            runner.SetPaused(true, 40);
            runner.ReleaseHold(40);
            Expect(report, "runner: release twice: nothing after the error", EventsText(runner.Pump(1000)), "-");
            string thrown = null;
            try
            {
                runner.Replay();
            }
            catch (SimException error)
            {
                thrown = error.Message;
            }
            Expect(report, "runner: release twice: Replay throws", thrown, "match runner: stopped: " + message);
        }

        private static void TimeNotFinite(Report report, JsonValue mapJson)
        {
            // The tick-0 snapshot of the constructor was queued before the fault, so it comes first.
            MatchRunner runner = PersonRunner(mapJson, 0);
            List<RunnerEvent> events = runner.Pump(double.NaN);
            report.Check(events.Count == 2 && events[0].kind == "snapshot" && events[1].kind == "error" && runner.stopped,
                "runner: Pump(NaN)", EventsText(events) + ", error " + runner.error);
            MatchRunner paused = PersonRunner(mapJson, 0);
            paused.Pump(0);
            paused.SetPaused(true, double.PositiveInfinity);
            report.Check(paused.stopped && !paused.paused, "runner: SetPaused(true, Infinity)", "error " + paused.error + ", paused " + paused.paused);
        }

        private static void ProbeWhileWatching(Report report, JsonValue mapJson)
        {
            MatchRunner runner = new MatchRunner(MatchConfig.Create(4, MAP, true, 1, null), mapJson, ClockNotRead, 0);
            runner.Pump(0);
            runner.Probe(1, BARRACKS, FREE_TILE_X, FREE_TILE_Y);
            // Held: the wake runs no tick, so the only event is the error of the probe.
            List<RunnerEvent> events = runner.Pump(1);
            report.Check(events.Count == 1 && events[0].kind == "error" && events[0].message == "match runner: a probe needs a human player",
                "runner: probe while watching", EventsText(events) + ", error " + runner.error);
        }

        private static void BadSpeed(Report report, JsonValue mapJson)
        {
            MatchRunner runner = PersonRunner(mapJson, 0);
            runner.Pump(0);
            runner.SetSpeed(3);
            List<RunnerEvent> events = runner.Pump(1);
            report.Check(events.Count == 1 && events[0].kind == "error" && events[0].message == "speed must be 1, 2, 4, 8 or 'max', got 3",
                "runner: SetSpeed(3)", EventsText(events) + ", error " + runner.error);
        }

        private static void BadConstructorArguments(Report report, JsonValue mapJson)
        {
            MatchConfig config = MatchConfig.Create(4, MAP, false, 1, null);
            ExpectThrows(report, "runner: config null", () => new MatchRunner(null, mapJson, ClockNotRead, 0));
            ExpectThrows(report, "runner: mapJson null", () => new MatchRunner(config, null, ClockNotRead, 0));
            ExpectThrows(report, "runner: clock null", () => new MatchRunner(config, mapJson, null, 0));
            ExpectThrows(report, "runner: nowMs NaN", () => new MatchRunner(config, mapJson, ClockNotRead, double.NaN));
            ExpectThrows(report, "runner: map.json not a map", () => new MatchRunner(config, JsonValue.Parse("{}"), ClockNotRead, 0));
        }

        private static void ReleaseNotFinite(Report report, JsonValue mapJson)
        {
            // The pacer does not check its times: only the runner's own check stops a release at NaN.
            MatchRunner runner = PersonRunner(mapJson, 0);
            runner.Pump(0);
            runner.ReleaseHold(double.NaN);
            report.Check(runner.stopped && runner.error.StartsWith("match runner: nowMs must be finite", StringComparison.Ordinal),
                "runner: ReleaseHold(NaN) stops the runner", "error " + runner.error);
            List<RunnerEvent> events = runner.Pump(100);
            report.Check(events.Count == 1 && events[0].kind == "error", "runner: ReleaseHold(NaN): one error event", EventsText(events));
        }

        private static void ClockNotFinite(Report report, JsonValue mapJson)
        {
            // Speed max reads the clock in the budget loop. NaN < untilMs is false, so without the check the wake would
            // run no tick and report nothing. The runner's design says that a clock read that is not finite stops it.
            MatchRunner runner = new MatchRunner(MatchConfig.Create(4, MAP, true, ProtocolModule.SPEED_MAX, null), mapJson, () => double.NaN, 0);
            runner.Pump(0);
            runner.ReleaseHold(0);
            List<RunnerEvent> events = runner.Pump(1);
            report.Check(events.Count == 1 && events[0].kind == "error"
                && events[0].message.StartsWith("match runner: the clock must give a finite time", StringComparison.Ordinal),
                "runner: a clock that gives NaN stops the runner", EventsText(events) + ", error " + runner.error);
        }

        private static void ReplayHeader(Report report, JsonValue mapJson)
        {
            // The replay names the match: format 1, the config's seed, the map's name, the human player and the hashes
            // of the map's source files as map.json lists them (MapFileModule.ReadMapSources, read here on its own).
            Dictionary<string, string> sources = MapFileModule.ReadMapSources(mapJson);
            MatchRunner person = PersonRunner(mapJson, 0);
            report.Check(SameHeader(person.Replay(), 4, 0, sources), "runner: replay header of a person's match", "another header");
            MatchRunner watched = new MatchRunner(MatchConfig.Create(9, MAP, true, 1, null), mapJson, ClockNotRead, 0);
            report.Check(SameHeader(watched.Replay(), 9, null, sources), "runner: replay header of a watched match", "another header");
        }

        private static bool SameHeader(ReplayFile replay, long seed, int? humanPlayer, Dictionary<string, string> sources)
        {
            if (replay.format != ProtocolModule.REPLAY_FORMAT || replay.seed != seed || replay.mapName != MAP || replay.humanPlayer != humanPlayer) return false;
            if (replay.mapSources == null || replay.mapSources.Count != MapFileModule.MAP_SOURCE_FILES.Length) return false;
            // A Dictionary has no order: look up each file of MAP_SOURCE_FILES.
            foreach (string file in MapFileModule.MAP_SOURCE_FILES)
            {
                string hash;
                if (!replay.mapSources.TryGetValue(file, out hash) || hash != sources[file]) return false;
            }
            return true;
        }

        private static void ExpectThrows(Report report, string name, Func<MatchRunner> make)
        {
            Exception thrown = null;
            try
            {
                make();
            }
            catch (Exception error)
            {
                thrown = error;
            }
            report.Check(thrown is SimException, name, thrown == null ? "no exception" : "threw " + thrown.GetType().Name + ": " + thrown.Message);
        }

        private static void ConfigMakers(Report report)
        {
            MatchConfig defaults = MatchConfig.Default();
            Expect(report, "match config: Default", ConfigText(defaults), "seed=1 map=spike-crossing watch=false speed=1 fog=true viewer=0 sightViewer=0 speeds=1,2,4");
            report.Check(ReferenceEquals(defaults.speedChoices, MatchConfig.PLAY_SPEEDS), "match config: a person's speeds are PLAY_SPEEDS", "another array");
            MatchConfig watched = MatchConfig.Create(MatchConfig.MAX_SEED, MAP, true, ProtocolModule.SPEED_MAX, null);
            report.Check(ReferenceEquals(watched.speedChoices, ProtocolModule.SPEEDS), "match config: watched speeds are SPEEDS", "another array");
            // (4294967295 + 1) mod 2^32 = 0; with watch the fog stays off and is passed as null.
            Expect(report, "match config: NextMatch of the last seed", ConfigText(watched.NextMatch()),
                "seed=0 map=spike-crossing watch=true speed=max fog=false viewer=null sightViewer=null speeds=1,2,4,8,max");
            // Without watch the fog value is copied: off stays off, so the sight shows everything.
            Expect(report, "match config: NextMatch keeps fog off", ConfigText(MatchConfig.Create(7, MAP, false, 2, false).NextMatch()),
                "seed=8 map=spike-crossing watch=false speed=2 fog=false viewer=0 sightViewer=null speeds=1,2,4");
            // Every value but the seed is copied: a map that is not the default, speed 4 and fog on stay as they are.
            Expect(report, "match config: NextMatch keeps the map and fog on", ConfigText(MatchConfig.Create(9, "other-map-2", false, 4, true).NextMatch()),
                "seed=10 map=other-map-2 watch=false speed=4 fog=true viewer=0 sightViewer=0 speeds=1,2,4");
        }

        private static void ConfigErrors(Report report)
        {
            ExpectConfigError(report, () => MatchConfig.Create(1, MAP, false, 3, null), "match config: speed must be one of 1, 2, 4, 8, max, got 3");
            ExpectConfigError(report, () => MatchConfig.Create(1, MAP, false, 8, null), "match config: speed 8 needs watch");
            ExpectConfigError(report, () => MatchConfig.Create(1, MAP, false, ProtocolModule.SPEED_MAX, null), "match config: speed max needs watch");
            ExpectConfigError(report, () => MatchConfig.Create(1, MAP, true, 1, false), "match config: fog is not allowed with watch");
            ExpectConfigError(report, () => MatchConfig.Create(4294967296, MAP, false, 1, null), "match config: seed must be between 0 and 4294967295, got 4294967296");
            ExpectConfigError(report, () => MatchConfig.Create(1, null, false, 1, null), "match config: map must be a map name (lowercase letters, digits and hyphens), got \"\"");
            ExpectConfigError(report, () => MatchConfig.Create(1, "a_b", false, 1, null), "match config: map must be a map name (lowercase letters, digits and hyphens), got \"a_b\"");
            // The order of the checks (play-options.ts:83-92): with several faults, the first check in that order wins.
            ExpectConfigError(report, () => MatchConfig.Create(-1, "Spike", false, 8, null), "match config: speed 8 needs watch");
            ExpectConfigError(report, () => MatchConfig.Create(-1, "Spike", true, 1, true), "match config: fog is not allowed with watch");
            ExpectConfigError(report, () => MatchConfig.Create(-1, "Spike", false, 1, null), "match config: seed must be between 0 and 4294967295, got -1");
        }

        private static void TimingZeros(Report report)
        {
            // The typed-array sort puts -0 before +0. Sorted [-0, +0]: p50 has rank ceil(0.5 * 2) = 1, so it is -0;
            // p95 has rank ceil(0.95 * 2) = 2, so it is +0. 1 / -0 is -Infinity and 1 / +0 is +Infinity.
            TimingSummary s = TimingStatsModule.SummarizeTimings(new double[] { 0.0, -0.0 });
            report.Check(double.IsNegativeInfinity(1 / s.p50Ms) && double.IsPositiveInfinity(1 / s.p95Ms), "timing stats: -0 before +0",
                "1 / p50 = " + (1 / s.p50Ms) + ", 1 / p95 = " + (1 / s.p95Ms));
        }

        private static void ExpectConfigError(Report report, Func<MatchConfig> make, string expected)
        {
            string thrown = null;
            try
            {
                make();
            }
            catch (SimException error)
            {
                thrown = error.Message;
            }
            Expect(report, "match config: error \"" + expected + "\"", thrown, expected);
        }
    }
}
