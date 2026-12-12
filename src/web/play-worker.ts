// Module worker of the match page (play-spec section 7): runs the session on a timer, answers
// the page's requests and sends a snapshot after the last tick of every wake. The timing rules
// are in src/play/pacer.ts; this file only wires messages, the timer and the session.

import { createAiPlayer } from '../ai/index.ts';
import { parseMapFile, readMapSources } from '../match/map-file.ts';
import { createPacer, type Pacer } from '../play/pacer.ts';
import { createProbeGate, type ProbeGate, type ProbeRequest } from '../play/probe-gate.ts';
import { PLAY_MAX_TICKS, type PlayEvent, type PlayRequest } from '../play/protocol.ts';
import { createSession, type Session } from '../play/session.ts';
import { snapshotBuffers, takeSnapshot } from '../play/snapshot.ts';
import { buildRefusal } from '../sim/index.ts';

type Running = { session: Session; pacer: Pacer; probes: ProbeGate };

let running: Running | null = null;
let timer: ReturnType<typeof setTimeout> | null = null;
/** Set after an error: the worker answers nothing more. */
let stopped = false;
/** Set at the end of the match: the timer is stopped and intents are ignored. */
let ended = false;

self.addEventListener('message', (event: MessageEvent<PlayRequest>) => {
  if (stopped) return;
  guard(() => handle(event.data));
});

function handle(request: PlayRequest): void {
  if (typeof request !== 'object' || request === null) throw new Error('play worker: a request must be an object');
  if (request.kind === 'start') {
    start(request);
    return;
  }
  const { session, pacer, probes } = requireRunning(request.kind);
  switch (request.kind) {
    case 'intent':
      if (!ended && session.submit(request.intent)) probes.scheduled(request.intent, session.world.tick);
      return;
    case 'speed':
      pacer.setSpeed(request.speed);
      return;
    case 'pause':
      pacer.setPaused(request.paused, performance.now());
      return;
    case 'probe':
      answerProbes(session, probes.ask(request, session.world.tick));
      return;
    case 'saveReplay':
      post({ kind: 'replay', replay: session.replay() });
      return;
    default:
      throw new Error(`play worker: unknown request kind ${String((request as { kind: unknown }).kind)}`);
  }
}

function start(request: Extract<PlayRequest, { kind: 'start' }>): void {
  if (running !== null) throw new Error('play worker: the match has already started');
  const session = createSession(
    {
      seed: request.seed,
      map: parseMapFile(request.mapJson),
      mapSources: readMapSources(request.mapJson),
      humanPlayer: request.humanPlayer,
      maxTicks: PLAY_MAX_TICKS,
      resourcePercent: request.resourcePercent,
    },
    createAiPlayer,
  );
  postSnapshot(session);
  running = { session, pacer: createPacer(request.speed, performance.now()), probes: createProbeGate() };
  schedule(running.pacer);
}

function requireRunning(kind: string): Running {
  if (running === null) throw new Error(`play worker: "${kind}" before "start"`);
  return running;
}

/** Answers probes on the world as it is now (the probe gate decides when that is). */
function answerProbes(session: Session, requests: readonly ProbeRequest[]): void {
  for (const request of requests) {
    if (!Number.isInteger(request.request)) throw new Error(`play worker: probe request must be an integer, got ${String(request.request)}`);
    if (session.humanPlayer === null) throw new Error('play worker: a probe needs a human player');
    const refusal = buildRefusal(session.world, session.humanPlayer, request.typeIndex, request.tileX, request.tileY);
    post({ kind: 'probe', request: request.request, refusal });
  }
}

function schedule(pacer: Pacer): void {
  timer = setTimeout(() => guard(wake), pacer.nextDelayMs());
}

/** Runs the ticks that are due, sends one snapshot after the last of them and sets the next timer. */
function wake(): void {
  timer = null;
  const { session, pacer, probes } = requireRunning('wake');
  const plan = pacer.wake(performance.now());
  let ran = 0;
  if (plan.kind === 'ticks') {
    for (; ran < plan.ticks && !session.over; ran++) session.step();
  } else {
    for (; !session.over && performance.now() < plan.untilMs; ran++) session.step();
  }
  if (ran > 0) postSnapshot(session);
  answerProbes(session, probes.release(session.world.tick));
  if (session.over) finish(session);
  else schedule(pacer);
}

function finish(session: Session): void {
  ended = true;
  post({ kind: 'ended', result: session.result() });
  post({ kind: 'replay', replay: session.replay() });
}

function postSnapshot(session: Session): void {
  const snapshot = takeSnapshot(session);
  const event: PlayEvent = { kind: 'snapshot', snapshot };
  self.postMessage(event, { transfer: snapshotBuffers(snapshot) });
}

function post(event: PlayEvent): void {
  self.postMessage(event);
}

/** Any exception stops the loop and reports the message to the page. */
function guard(action: () => void): void {
  try {
    action();
  } catch (error) {
    stopped = true;
    if (timer !== null) clearTimeout(timer);
    timer = null;
    post({ kind: 'error', message: error instanceof Error ? error.message : String(error) });
  }
}
