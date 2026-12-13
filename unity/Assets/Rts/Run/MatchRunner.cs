// The match loop of the Unity build: src/web/play-worker.ts without messages, thread or timer, and the worker link
// of src/web/play-page.ts (the start hold). Hand-written (docs/unity/unity-layer.md, section 7). One Pump is one wake
// of the pacer: MatchApp calls it once per frame (CI, tests with their own clock), or Rts.Game.SimThread calls it on
// its worker thread at the worker's timer (NextDelayMs), as the browser runs play-worker.ts in a Web Worker. The
// events leave the runner as the list that Pump returns, in the order in which the worker posts them.
// Left out of the worker: the timer (SimThread has it), snapshotBuffers (no transfer; SimThread hands old snapshots
// back through `spare` instead), the "start" message (the constructor) and the integer check of a probe's request
// number (an int in C#).
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Matches;
using Rts.Play;

namespace Rts.Run
{
    /// One event of the runner, in worker order. Fields per kind:
    ///   "snapshot": snapshot
    ///   "probe": request, refusal (an InspectModule.BuildRefusal text, or null when the build would pass)
    ///   "ended": result (once, after the last snapshot, whose over is true)
    ///   "replay": replay (the final replay, once, right after "ended")
    ///   "error": message (the runner has stopped; nothing follows)
    public sealed class RunnerEvent
    {
        public string kind;
        public Snapshot snapshot;
        public int request;
        public string refusal;
        public MatchResult result;
        public ReplayFile replay;
        public string message;
    }

    /// What MatchApp calls on its runner: the runner itself in the same thread (MatchRunner: CI, tests with their own
    /// clock), or the runner on a worker thread (Rts.Game.SimThread, the twin of the browser's Web Worker).
    public interface IRunnerLink
    {
        bool paused { get; }
        void ReleaseHold(double nowMs);
        List<RunnerEvent> Pump(double nowMs);
        void Submit(PlayerIntent intent);
        void Probe(int request, int typeIndex, int tileX, int tileY);
        void SetSpeed(int speed);
        void SetPaused(bool paused, double nowMs);
        ReplayFile Replay();
        /// MatchApp no longer reads this snapshot (it left the view two frames ago): its arrays may be written again.
        void Recycle(Snapshot snapshot);
    }

    public sealed class MatchRunner : IRunnerLink
    {
        private const string SNAPSHOT = "snapshot";
        private const string PROBE = "probe";
        private const string ENDED = "ended";
        private const string REPLAY = "replay";
        private const string ERROR = "error";

        public readonly MatchConfig config;
        /// MapFileModule.ParseMapFile(mapJson): the resource nodes, the players' start tiles and the name.
        public readonly MatchMap map;

        private readonly Session session;
        private readonly Pacer pacer;
        private readonly ProbeGate probes;
        private readonly Func<double> clock;
        /// Events queued since the last Pump.
        private List<RunnerEvent> outbox = new List<RunnerEvent>();
        /// The list that the last Pump returned. The next Pump clears it and uses it as the outbox.
        private List<RunnerEvent> handed = new List<RunnerEvent>();

        /// True from the constructor until ReleaseHold: the pacer is paused, whatever `paused` says.
        public bool holding { get; private set; }
        /// The person's pause state, which the heads-up display shows. False at the start.
        public bool paused { get; private set; }
        /// True after the wake that ended the match.
        public bool ended { get; private set; }
        /// The result once ended, else null.
        public MatchResult result { get; private set; }
        /// The final replay once ended, else null. The first version writes no file.
        public ReplayFile finalReplay { get; private set; }
        /// The first error message, or null.
        public string error { get; private set; }
        /// True once an error stopped the runner: every later call does nothing, and Replay throws.
        public bool stopped { get { return error != null; } }
        /// C# only: gives an old snapshot whose arrays the next snapshot may take (SnapshotModule.TakeSnapshot with a
        /// spare), or null. Null: every snapshot has new arrays, as in the worker.
        public Func<Snapshot> spare;

        /// The worker's start (play-worker.ts:56-71) and the page's "pause true" right after it (play-page.ts:310-311).
        /// Throws SimException on a null argument, a time that is not finite, a bad map file or a session that cannot
        /// start; no runner exists then, so no event reports it.
        /// clock: the time in ms on the timeline of nowMs. Read only at speed max, inside Pump; it must advance from
        /// one read to the next.
        public MatchRunner(MatchConfig config, JsonValue mapJson, Func<double> clock, double nowMs)
        {
            if (config == null) throw new SimException("match runner: config is null");
            if (mapJson == null) throw new SimException("match runner: mapJson is null");
            if (clock == null) throw new SimException("match runner: clock is null");
            RequireTime(nowMs);
            this.config = config;
            this.clock = clock;
            map = MapFileModule.ParseMapFile(mapJson);
            Dictionary<string, string> sources = MapFileModule.ReadMapSources(mapJson);
            // Rts.Data, Rts.Ai and Rts.Scenarios each have an IndexModule: the class is named in full.
            session = SessionModule.CreateSession(
                new SessionOptions
                {
                    seed = config.seed,
                    map = map,
                    mapSources = sources,
                    humanPlayer = config.viewer,
                    maxTicks = ProtocolModule.PLAY_MAX_TICKS,
                    resourcePercent = config.resourcePercent,
                    factions = config.factions,
                    superweapons = config.superweapons,
                },
                Rts.Ai.IndexModule.CreateAiPlayer);
            QueueSnapshot();
            pacer = PacerModule.CreatePacer(config.speed, nowMs);
            // The match waits, paused, until the first frame is drawn (play-page.ts:309-311).
            pacer.SetPaused(true, nowMs);
            holding = true;
            paused = false;
            probes = ProbeGateModule.CreateProbeGate();
        }

        /// Ends the start hold at nowMs: the pacer takes the person's pause state (the page's "pause <paused>" after
        /// the first draw, play-page.ts:475). The time held never counts. A second call stops the runner.
        public void ReleaseHold(double nowMs)
        {
            if (stopped) return;
            try
            {
                if (!holding) throw new SimException("match runner: the start hold is already released");
                RequireTime(nowMs);
                holding = false;
                pacer.SetPaused(paused, nowMs);
            }
            catch (Exception e)
            {
                Stop(e);
            }
        }

        /// One wake of the pacer at nowMs (none after the end or when stopped), then every event queued since the last
        /// Pump, in order: first those of Submit, Probe, SetSpeed, SetPaused and ReleaseHold, then those of the wake.
        /// The list is the runner's own and is valid until the next Pump. Never throws: a fault becomes an "error" event.
        public List<RunnerEvent> Pump(double nowMs)
        {
            handed.Clear();
            if (!stopped)
            {
                try
                {
                    RequireTime(nowMs);
                    if (!ended) Wake(nowMs);
                }
                catch (Exception e)
                {
                    Stop(e);
                }
            }
            List<RunnerEvent> ready = outbox;
            outbox = handed;
            handed = ready;
            return ready;
        }

        /// The worker's "intent" (play-worker.ts:36-38). Ignored after the end. Else Session.Submit, and when it
        /// scheduled a command, ProbeGate.Scheduled at the current tick. The command runs in the next tick. An intent
        /// that the session refuses stops the runner, as it stops the worker. The signature of ControllerDeps.send.
        public void Submit(PlayerIntent intent)
        {
            if (stopped) return;
            try
            {
                if (ended) return;
                if (session.Submit(intent)) probes.Scheduled(intent, session.world.tick);
            }
            catch (Exception e)
            {
                Stop(e);
            }
        }

        /// The worker's "probe" (play-worker.ts:45-47): would a build of typeIndex with its top-left tile at
        /// (tileX, tileY) pass now? The answer is a "probe" event of a later Pump: of the next one, or, when a
        /// scheduled build or train waits for the next tick, of the one whose wake runs that tick. Probes are still
        /// answered after the end. The signature of ControllerDeps.probe.
        public void Probe(int request, int typeIndex, int tileX, int tileY)
        {
            if (stopped) return;
            try
            {
                PlayRequest probe = new PlayRequest { kind = "probe", request = request, typeIndex = typeIndex, tileX = tileX, tileY = tileY };
                AnswerProbes(probes.Ask(probe, session.world.tick));
            }
            catch (Exception e)
            {
                Stop(e);
            }
        }

        /// The worker's "speed" (play-worker.ts:39-41): 1, 2, 4, 8 or ProtocolModule.SPEED_MAX; it applies at the next
        /// wake. Another value stops the runner. MatchApp sets MatchView.speed itself.
        public void SetSpeed(int speed)
        {
            if (stopped) return;
            try
            {
                pacer.SetSpeed(speed);
            }
            catch (Exception e)
            {
                Stop(e);
            }
        }

        /// The worker's "pause" (play-worker.ts:42-44). The runner keeps the person's state; while it holds, the pacer
        /// stays paused and takes the state at ReleaseHold.
        public void SetPaused(bool paused, double nowMs)
        {
            if (stopped) return;
            try
            {
                RequireTime(nowMs);
                this.paused = paused;
                if (!holding) pacer.SetPaused(paused, nowMs);
            }
            catch (Exception e)
            {
                Stop(e);
            }
        }

        /// The worker's "saveReplay" (play-worker.ts:48-50): Session.Replay() now, with the commands up to now.
        /// Throws SimException when the runner is stopped. A fault inside Session.Replay stops the runner, queues its
        /// "error" event and then throws the same way.
        public ReplayFile Replay()
        {
            if (stopped) throw StoppedError();
            try
            {
                return session.Replay();
            }
            catch (Exception e)
            {
                Stop(e);
                throw StoppedError();
            }
        }

        /// The delay of the worker's timer before the next wake (play-worker.ts: Pacer.NextDelayMs): 0 at speed max, else
        /// PacerModule.WAKE_INTERVAL_MS.
        public int NextDelayMs()
        {
            return pacer.NextDelayMs();
        }

        /// The runner in the same thread keeps no snapshot: they all get new arrays.
        public void Recycle(Snapshot snapshot)
        {
        }

        /// The worker's wake (play-worker.ts:93-107): runs the ticks that are due, queues one snapshot after the last
        /// of them, answers the probes that the gate lets out, and finishes when the match is over.
        private void Wake(double nowMs)
        {
            WakePlan plan = pacer.Wake(nowMs);
            int ran = 0;
            if (plan.kind == "ticks")
            {
                for (; ran < plan.ticks && !session.over; ran++) session.Step();
            }
            else
            {
                // Speed max: ticks for MAX_SPEED_BUDGET_MS of the clock. The clock must advance, or this loop runs
                // until the match is over.
                for (; !session.over && ReadClock() < plan.untilMs; ran++) session.Step();
            }
            if (ran > 0) QueueSnapshot();
            AnswerProbes(probes.Release(session.world.tick));
            if (session.over) Finish();
        }

        /// play-worker.ts:109-113. Ended before the events, as in the worker: no later Pump wakes the pacer.
        private void Finish()
        {
            ended = true;
            result = session.Result();
            outbox.Add(new RunnerEvent { kind = ENDED, result = result });
            finalReplay = session.Replay();
            outbox.Add(new RunnerEvent { kind = REPLAY, replay = finalReplay });
        }

        /// Answers probes on the world as it is now; the probe gate decides when that is (play-worker.ts:79-86).
        private void AnswerProbes(List<PlayRequest> requests)
        {
            foreach (PlayRequest probe in requests)
            {
                if (session.humanPlayer == null) throw new SimException("match runner: a probe needs a human player");
                string refusal = InspectModule.BuildRefusal(session.world, session.humanPlayer.Value, probe.typeIndex, probe.tileX, probe.tileY);
                outbox.Add(new RunnerEvent { kind = PROBE, request = probe.request, refusal = refusal });
            }
        }

        private void QueueSnapshot()
        {
            outbox.Add(new RunnerEvent { kind = SNAPSHOT, snapshot = SnapshotModule.TakeSnapshot(session, spare == null ? null : spare()) });
        }

        /// The worker's guard (play-worker.ts:126-135): the first fault stops the runner and queues one "error" event.
        /// Events queued before the fault stay queued, as messages that the worker posted before its error.
        private void Stop(Exception e)
        {
            error = e.Message;
            outbox.Add(new RunnerEvent { kind = ERROR, message = error });
        }

        private SimException StoppedError()
        {
            return new SimException("match runner: stopped: " + error);
        }

        /// The clock at speed max. A time that is not finite would make the budget loop wrong without an error.
        private double ReadClock()
        {
            double now = clock();
            if (!JsNumber.IsFinite(now)) throw new SimException("match runner: the clock must give a finite time, got " + now);
            return now;
        }

        /// CI checks overflow, Unity does not: a time that is not finite would give a wrong tick count without an
        /// error there, so every time is checked here.
        private static void RequireTime(double nowMs)
        {
            if (!JsNumber.IsFinite(nowMs)) throw new SimException("match runner: nowMs must be finite, got " + nowMs);
        }
    }
}
