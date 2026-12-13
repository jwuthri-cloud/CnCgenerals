// When the match worker may answer a placement probe (play-spec section 7, "probe"). A probe
// asks whether a build would pass now. A build, train or cancel command scheduled for the current tick
// (a build pays and takes tiles, a train pays, a cancel refunds) runs only in the next step, so an answer given
// before that step would describe a world the person has already changed. Such probes wait,
// and are answered after the step. Unit orders change nothing a probe checks before that step,
// so they hold no probe. No clock: the worker passes world.tick.

import type { PlayRequest, PlayerIntent } from './protocol.ts';

export type ProbeRequest = Extract<PlayRequest, { kind: 'probe' }>;

export type ProbeGate = {
  /** The session scheduled this intent at `tick`; it runs in the step that leaves `tick`. */
  scheduled(intent: PlayerIntent, tick: number): void;
  /** The probes to answer now at `tick`: none while a scheduled command waits, else the held ones and this one. */
  ask(probe: ProbeRequest, tick: number): ProbeRequest[];
  /** The held probes, in arrival order, once the world is past the tick of the waiting command. */
  release(tick: number): ProbeRequest[];
};

export function createProbeGate(): ProbeGate {
  /** Tick of the last scheduled build or train; -1 before the first. */
  let waitingTick = -1;
  const held: ProbeRequest[] = [];

  function checkTick(tick: number): void {
    if (!Number.isInteger(tick) || tick < 0) throw new Error(`probe gate: tick must be a non-negative integer, got ${tick}`);
  }

  return {
    scheduled(intent, tick) {
      checkTick(tick);
      if (intent.type !== 'build' && intent.type !== 'train' && intent.type !== 'cancel') return;
      if (tick < waitingTick) throw new Error(`probe gate: tick ${tick} is before the last scheduled tick ${waitingTick}`);
      waitingTick = tick;
    },
    ask(probe, tick) {
      checkTick(tick);
      held.push(probe);
      return tick > waitingTick ? held.splice(0) : [];
    },
    release(tick) {
      checkTick(tick);
      return tick > waitingTick ? held.splice(0) : [];
    },
  };
}
