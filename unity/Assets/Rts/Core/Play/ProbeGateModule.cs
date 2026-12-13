// Port of src/play/probe-gate.ts (docs/unity/port-conventions.md).
// When the match worker may answer a placement probe (play-spec section 7, "probe"). A probe
// asks whether a build would pass now. A build or train command scheduled for the current tick
// (a build pays and takes tiles, a train pays) runs only in the next step, so an answer given
// before that step would describe a world the person has already changed. Such probes wait,
// and are answered after the step. Unit orders change nothing a probe checks before that step,
// so they hold no probe. No clock: the worker passes world.tick.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;

namespace Rts.Play
{
    public static class ProbeGateModule
    {
        public static ProbeGate CreateProbeGate()
        {
            return new ProbeGate();
        }
    }

    // TS: ProbeRequest = Extract<PlayRequest, { kind: 'probe' }>. No C# type: a PlayRequest whose kind is "probe".

    /// TS: the object literal of createProbeGate; closures become methods, captured state becomes private fields.
    public sealed class ProbeGate
    {
        /// Tick of the last scheduled build or train; -1 before the first.
        private int waitingTick;
        private readonly List<PlayRequest> held; // TS ProbeRequest[]: held probes in arrival order

        internal ProbeGate()
        {
            waitingTick = -1;
            held = new List<PlayRequest>();
        }

        private void CheckTick(int tick)
        {
            // JS: Number.isInteger is always true for an int; only the sign check is left.
            if (tick < 0) throw new SimException("probe gate: tick must be a non-negative integer, got " + tick);
        }

        /// The session scheduled this intent at `tick`; it runs in the step that leaves `tick`.
        public void Scheduled(PlayerIntent intent, int tick)
        {
            CheckTick(tick);
            if (intent.type != "build" && intent.type != "train" && intent.type != "cancel") return;
            if (tick < waitingTick) throw new SimException("probe gate: tick " + tick + " is before the last scheduled tick " + waitingTick);
            waitingTick = tick;
        }

        /// The probes to answer now at `tick`: none while a scheduled command waits, else the held ones and this one.
        /// A new list every call.
        public List<PlayRequest> Ask(PlayRequest probe, int tick)
        {
            CheckTick(tick);
            held.Add(probe);
            return tick > waitingTick ? TakeAll() : new List<PlayRequest>();
        }

        /// The held probes, in arrival order, once the world is past the tick of the waiting command.
        /// A new list every call.
        public List<PlayRequest> Release(int tick)
        {
            CheckTick(tick);
            return tick > waitingTick ? TakeAll() : new List<PlayRequest>();
        }

        /// TS: held.splice(0): every held probe in a new list, and `held` is empty after.
        private List<PlayRequest> TakeAll()
        {
            List<PlayRequest> all = new List<PlayRequest>(held);
            held.Clear();
            return all;
        }
    }
}
