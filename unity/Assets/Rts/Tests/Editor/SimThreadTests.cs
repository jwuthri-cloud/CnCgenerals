// The simulation on its own thread (Rts.Game.SimThread) must give the same match as the runner in one thread.
// 1. A watched match of seed 4 at the highest speed: the same result, end tick, hash series and final hash as
//    MatchRunner pumped in this thread (OracleTests checks that one against the oracle line).
// 2. A person's match with random orders, speed and pause changes sent from this thread while the worker runs: the
//    worker's replay, run again tick by tick in one thread, gives every hash of the replay.
// 3. After SetPaused(true) returns, one Pump gives the last snapshot of the worker; none follows while paused.
// 4. A snapshot written into the arrays of an old one (SnapshotModule.TakeSnapshot with a spare) equals a new one.
// The test bodies use no Unity API.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Text;
using System.Threading;
using NUnit.Framework;
using Rts.Game;
using Rts.Matches;
using Rts.Play;
using Rts.Run;
using Rts.Sim;

namespace Rts.Tests
{
    [TestFixture]
    public sealed class SimThreadTests
    {
        private const string MAP = "spike-crossing";
        private const int TIMEOUT_MS = 600000;
        private const int PERSON_TICKS = 1500;
        private const double PERSON_LIMIT_MS = 60000;

        private JsonValue mapJson;
        private readonly Stopwatch watch = Stopwatch.StartNew();

        private double Clock() { return watch.Elapsed.TotalMilliseconds; }

        [OneTimeSetUp]
        public void ReadMap()
        {
            string repository = Path.GetFullPath(Path.Combine(UnityEngine.Application.dataPath, "..", ".."));
            mapJson = JsonValue.Parse(File.ReadAllText(Path.Combine(repository, "maps", MAP, "map.json"), Encoding.UTF8));
        }

        [Test, Timeout(TIMEOUT_MS)]
        public void WatchedMatchOnTheThreadEqualsOneThread()
        {
            MatchRunner alone = new MatchRunner(MatchConfig.Create(4, MAP, true, ProtocolModule.SPEED_MAX, null), mapJson, Clock, Clock());
            alone.ReleaseHold(Clock());
            while (!alone.ended && !alone.stopped) alone.Pump(Clock());
            Assert.IsNull(alone.error);

            MatchRunner runner = new MatchRunner(MatchConfig.Create(4, MAP, true, ProtocolModule.SPEED_MAX, null), mapJson, Clock, Clock());
            runner.Pump(Clock());
            ReplayFile replay = null;
            MatchResult result = null;
            using (SimThread thread = new SimThread(runner, Clock))
            {
                thread.ReleaseHold(Clock());
                Recycler recycler = new Recycler(thread);
                double start = Clock();
                while (replay == null && Clock() - start < TIMEOUT_MS)
                {
                    foreach (RunnerEvent e in thread.Pump(Clock()))
                    {
                        if (e.kind == "snapshot") recycler.Take(e.snapshot);
                        else if (e.kind == "ended") result = e.result;
                        else if (e.kind == "replay") replay = e.replay;
                        else if (e.kind == "error") Assert.Fail("the sim thread failed: " + e.message);
                    }
                    Thread.Sleep(1);
                }
            }
            Assert.IsNotNull(replay, "the match on the thread did not end");
            Assert.AreEqual(alone.result.winner, result.winner);
            Assert.AreEqual(alone.result.reason, result.reason);
            Assert.AreEqual(alone.finalReplay.endTick, replay.endTick);
            Assert.AreEqual(alone.finalReplay.finalHash, replay.finalHash);
            CollectionAssert.AreEqual(alone.finalReplay.hashes, replay.hashes);
        }

        [TestCase(1)]
        [TestCase(2)]
        [Timeout(TIMEOUT_MS)]
        public void PersonMatchOnTheThreadReplaysInOneThread(int seed)
        {
            MatchRunner runner = new MatchRunner(MatchConfig.Create(seed, MAP, false, 4, null), mapJson, Clock, Clock());
            runner.Pump(Clock());
            Random random = new Random(seed);
            ReplayFile replay;
            int intents = 0;
            using (SimThread thread = new SimThread(runner, Clock))
            {
                thread.ReleaseHold(Clock());
                Recycler recycler = new Recycler(thread);
                Snapshot latest = null;
                double start = Clock();
                while (Clock() - start < PERSON_LIMIT_MS && (latest == null || latest.tick < PERSON_TICKS))
                {
                    foreach (RunnerEvent e in thread.Pump(Clock()))
                    {
                        if (e.kind == "snapshot") latest = recycler.Take(e.snapshot);
                        else if (e.kind == "error") Assert.Fail("the sim thread failed: " + e.message);
                    }
                    if (latest != null && random.Next(3) == 0)
                    {
                        List<EntityRef> mine = new List<EntityRef>();
                        for (int row = 0; row < latest.count; row++)
                        {
                            if (latest.owner[row] == 0 && random.Next(3) == 0) mine.Add(new EntityRef { id = latest.id[row], serial = latest.serial[row] });
                        }
                        if (mine.Count > 0)
                        {
                            thread.Submit(new PlayerIntent { type = random.Next(2) == 0 ? "move" : "attackMove", units = mine.ToArray(), x = random.Next(64 * 1024), y = random.Next(64 * 1024) });
                            intents++;
                        }
                    }
                    int roll = random.Next(400);
                    if (roll == 0) thread.SetSpeed(new[] { 1, 2, 4 }[random.Next(3)]);
                    else if (roll == 1) thread.SetPaused(!thread.paused, Clock());
                    else if (thread.paused && roll < 40) thread.SetPaused(false, Clock());
                    Thread.Sleep(random.Next(3));
                }
                replay = thread.Replay();
            }
            Assert.Greater(intents, 0);
            Assert.Greater(replay.commands.Length, 0, "no order reached the simulation");

            MatchMap map = MapFileModule.ParseMapFile(mapJson);
            Session session = SessionModule.CreateSession(new SessionOptions
            {
                seed = replay.seed,
                map = map,
                mapSources = MapFileModule.ReadMapSources(mapJson),
                humanPlayer = replay.humanPlayer,
                maxTicks = ProtocolModule.PLAY_MAX_TICKS,
            }, Rts.Ai.IndexModule.CreateAiPlayer);
            int next = 0;
            while (session.world.tick < replay.endTick)
            {
                while (next < replay.commands.Length && replay.commands[next].tick == session.world.tick) CommandsModule.IssueCommand(session.world, replay.commands[next++]);
                session.Step();
                if (session.world.tick % ProtocolModule.HASH_INTERVAL_TICKS == 0)
                {
                    Assert.AreEqual(replay.hashes[session.world.tick / ProtocolModule.HASH_INTERVAL_TICKS - 1], HashModule.HashWorld(session.world), "hash at tick " + session.world.tick);
                }
            }
            Assert.AreEqual(replay.commands.Length, next);
            Assert.AreEqual(replay.finalHash, HashModule.HashWorld(session.world));
        }

        /// After SetPaused(true) returns, one Pump gives the last snapshot: no tick comes later while paused.
        [Test, Timeout(TIMEOUT_MS)]
        public void PauseStopsTheTicksAtOnce()
        {
            MatchRunner runner = new MatchRunner(MatchConfig.Create(4, MAP, true, ProtocolModule.SPEED_MAX, null), mapJson, Clock, Clock());
            runner.Pump(Clock());
            using (SimThread thread = new SimThread(runner, Clock))
            {
                thread.ReleaseHold(Clock());
                int tick = 0;
                for (int round = 0; round < 5; round++)
                {
                    double start = Clock();
                    while (Clock() - start < 30) { tick = Math.Max(tick, LastTick(thread.Pump(Clock()))); Thread.Sleep(1); }
                    thread.SetPaused(true, Clock());
                    tick = Math.Max(tick, LastTick(thread.Pump(Clock())));
                    Thread.Sleep(60);
                    Assert.AreEqual(0, LastTick(thread.Pump(Clock())), "a snapshot came after the pause, round " + round);
                    thread.SetPaused(false, Clock());
                }
                Assert.Greater(tick, 0);
            }
        }

        private static int LastTick(List<RunnerEvent> events)
        {
            int tick = 0;
            foreach (RunnerEvent e in events)
            {
                if (e.kind == "error") Assert.Fail("the sim thread failed: " + e.message);
                if (e.kind == "snapshot") tick = e.snapshot.tick;
            }
            return tick;
        }

        [Test, Timeout(TIMEOUT_MS)]
        public void SnapshotWithASpareEqualsANewOne()
        {
            MatchRunner runner = new MatchRunner(MatchConfig.Create(4, MAP, true, 1, null), mapJson, Clock, 0);
            Session session = (Session)typeof(MatchRunner).GetField("session", BindingFlags.NonPublic | BindingFlags.Instance).GetValue(runner);
            Snapshot[] ring = new Snapshot[3];
            for (int i = 0; i < 4000; i++)
            {
                session.Step();
                if (i % 7 != 0) continue;
                Snapshot fresh = SnapshotModule.TakeSnapshot(session);
                Snapshot reused = SnapshotModule.TakeSnapshot(session, ring[i % 3]);
                ring[i % 3] = reused;
                Assert.AreEqual(fresh.tick, reused.tick);
                Assert.AreEqual(fresh.count, reused.count);
                foreach (FieldInfo field in typeof(Snapshot).GetFields())
                {
                    object a = field.GetValue(fresh), b = field.GetValue(reused);
                    if (a is Array) CollectionAssert.AreEqual((Array)a, (Array)b, field.Name + " at tick " + session.world.tick);
                    else Assert.AreEqual(a, b, field.Name + " at tick " + session.world.tick);
                }
            }
        }

        /// MatchApp's rule: a snapshot goes back two pushes after it left the view.
        private sealed class Recycler
        {
            private readonly SimThread thread;
            private readonly Queue<Snapshot> held = new Queue<Snapshot>();
            public Recycler(SimThread thread) { this.thread = thread; }
            public Snapshot Take(Snapshot snapshot)
            {
                held.Enqueue(snapshot);
                if (held.Count > 4) thread.Recycle(held.Dequeue());
                return snapshot;
            }
        }
    }
}
