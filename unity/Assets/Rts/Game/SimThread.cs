// The match worker of the Unity build: MatchRunner on its own thread, as the browser runs the same sim in a Web Worker
// (src/web/play-page.ts:159, src/web/play-worker.ts). Rts.Run may not use threads (PurityTest), so the thread lives here.
// - The main thread queues commands (Submit, Probe, SetSpeed, SetPaused, ReleaseHold) in a locked inbox; the worker
//   applies them in order at its next wake, at its own time, as play-worker.ts handles its messages.
// - The worker wakes as the worker's timer does (Pacer.NextDelayMs: 0 at speed max, else 4 ms), runs MatchRunner.Pump
//   and moves its events, each snapshot complete, to a locked outbox. Pump on the main thread takes the whole outbox.
// - Snapshots are double-buffered through a pool: MatchApp hands back a snapshot two frames after it left the view
//   (Recycle), and the worker writes the next snapshot into its arrays (SnapshotModule.TakeSnapshot with a spare).
// - Dispose stops and joins the thread: end of the app (Play again, a stop, OnDestroy and the exit of play mode).
// The worker calls no Unity API: its clock is Stopwatch.GetTimestamp (MatchBoot.ClockMs).
using System;
using System.Collections.Generic;
using System.Threading;
using Rts.Play;
using Rts.Run;
using Rts.Sim;

namespace Rts.Game
{
    public sealed class SimThread : IRunnerLink, IDisposable
    {
        /// The wait of the worker after the end or a stop: it only answers probes then.
        private const int IDLE_MS = 50;
        private const int JOIN_MS = 2000;
        /// The longest that SetPaused waits for the worker to apply the pause (a wake at speed max takes about 12 ms).
        private const int PAUSE_WAIT_MS = 250;

        private enum Kind { Submit, Probe, Speed, Pause, Release }

        private struct Command
        {
            public Kind kind;
            public PlayerIntent intent;
            public int request, typeIndex, tileX, tileY, speed;
            public bool paused;
        }

        private readonly MatchRunner runner;
        private readonly Func<double> clock;
        /// Guards inbox, outbox and spares: held for a few instructions only.
        private readonly object gate = new object();
        /// Held by the worker for a whole wake; Replay takes it so that the session does not change under it.
        private readonly object sim = new object();
        private List<Command> inbox = new List<Command>();
        private List<Command> applying = new List<Command>();
        private List<RunnerEvent> outbox = new List<RunnerEvent>();
        private List<RunnerEvent> handed = new List<RunnerEvent>();
        private readonly Stack<Snapshot> spares = new Stack<Snapshot>();
        private readonly AutoResetEvent wake = new AutoResetEvent(false);
        private readonly Thread thread;
        private volatile bool stopping;
        /// Commands queued and commands applied, counted from the start (under gate).
        private long queued;
        private long applied;

        /// The person's pause state, kept on the main thread (the runner's own copy changes at the worker's next wake).
        public bool paused { get; private set; }

        /// runner: made and pumped once on the main thread (the tick-0 snapshot); from now on only the worker touches it.
        /// clock: thread-safe, on the timeline of the runner's nowMs.
        public SimThread(MatchRunner runner, Func<double> clock)
        {
            this.runner = runner ?? throw new ArgumentNullException(nameof(runner));
            this.clock = clock ?? throw new ArgumentNullException(nameof(clock));
            paused = runner.paused;
            runner.spare = TakeSpare;
            thread = new Thread(Run) { IsBackground = true, Name = "Rts sim" };
            thread.Start();
        }

        public void ReleaseHold(double nowMs) { Queue(new Command { kind = Kind.Release }); }
        public void Submit(PlayerIntent intent) { Queue(new Command { kind = Kind.Submit, intent = intent }); }
        public void Probe(int request, int typeIndex, int tileX, int tileY)
        {
            Queue(new Command { kind = Kind.Probe, request = request, typeIndex = typeIndex, tileX = tileX, tileY = tileY });
        }
        public void SetSpeed(int speed)
        {
            Queue(new Command { kind = Kind.Speed, speed = speed });
        }
        /// Waits (at most PAUSE_WAIT_MS) until the worker has applied the pause: the snapshot of a wake that was under
        /// way is then already in the outbox, so the next Pump gives the last tick and no later one follows.
        public void SetPaused(bool paused, double nowMs)
        {
            this.paused = paused;
            long seq = Queue(new Command { kind = Kind.Pause, paused = paused });
            long deadline = System.Diagnostics.Stopwatch.GetTimestamp() + System.Diagnostics.Stopwatch.Frequency * PAUSE_WAIT_MS / 1000;
            lock (gate)
            {
                while (applied < seq && !stopping && thread.IsAlive)
                {
                    long left = (deadline - System.Diagnostics.Stopwatch.GetTimestamp()) * 1000 / System.Diagnostics.Stopwatch.Frequency;
                    if (left <= 0) break;
                    Monitor.Wait(gate, (int)left);
                }
            }
        }

        /// Every event that the worker finished since the last call, in order. Valid until the next call.
        public List<RunnerEvent> Pump(double nowMs)
        {
            handed.Clear();
            lock (gate)
            {
                List<RunnerEvent> ready = outbox;
                outbox = handed;
                handed = ready;
            }
            return handed;
        }

        public ReplayFile Replay()
        {
            lock (sim) return runner.Replay();
        }

        public void Recycle(Snapshot snapshot)
        {
            lock (gate) spares.Push(snapshot);
        }

        /// Stops the worker and waits for it. A second call does nothing.
        public void Dispose()
        {
            if (stopping) return;
            stopping = true;
            wake.Set();
            if (Thread.CurrentThread != thread) thread.Join(JOIN_MS);
        }

        /// Returns the number of the command (1 for the first).
        private long Queue(Command command)
        {
            long seq;
            lock (gate)
            {
                inbox.Add(command);
                seq = ++queued;
            }
            wake.Set();
            return seq;
        }

        private Snapshot TakeSpare()
        {
            lock (gate) return spares.Count > 0 ? spares.Pop() : null;
        }

        private void Run()
        {
            try
            {
                while (!stopping)
                {
                    int delay;
                    lock (sim)
                    {
                        double now = clock();
                        long taking;
                        lock (gate)
                        {
                            List<Command> taken = inbox;
                            inbox = applying;
                            applying = taken;
                            taking = queued;
                        }
                        for (int i = 0; i < applying.Count; i++) Apply(applying[i], now);
                        applying.Clear();
                        lock (gate)
                        {
                            applied = taking;
                            Monitor.PulseAll(gate);
                        }
                        List<RunnerEvent> events = runner.Pump(now);
                        if (events.Count > 0) lock (gate) outbox.AddRange(events);
                        delay = runner.ended || runner.stopped ? IDLE_MS : runner.NextDelayMs();
                    }
                    if (delay > 0) wake.WaitOne(delay);
                }
            }
            catch (Exception error)
            {
                // MatchRunner never throws; this is a fault of the thread itself. It reaches MatchApp as the runner's error.
                lock (gate) outbox.Add(new RunnerEvent { kind = "error", message = "sim thread: " + error.Message });
            }
        }

        private void Apply(Command command, double now)
        {
            switch (command.kind)
            {
                case Kind.Submit: runner.Submit(command.intent); break;
                case Kind.Probe: runner.Probe(command.request, command.typeIndex, command.tileX, command.tileY); break;
                case Kind.Speed: runner.SetSpeed(command.speed); break;
                case Kind.Pause: runner.SetPaused(command.paused, now); break;
                case Kind.Release: runner.ReleaseHold(now); break;
            }
        }
    }
}
