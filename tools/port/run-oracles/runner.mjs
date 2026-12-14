// Oracle part "runner" (docs/unity/unity-layer.md, section 7.7): the cases that RunRunnerTest checks against
// MatchConfig, FrameTimesModule, TimingStatsModule and MatchRunner of unity/Assets/Rts/Run/.
//
// Sections and line formats (the C# test writes the same text):
//   ## timing-stats   "summarize <values|-> => p50=<R> p95=<R> p99=<R> max=<R> mean=<R>"
//   ## frame-times    "times <capacity> => ok"; "add <intervalMs> <cpuMs> <hidden> => ok"; "frameRate <recent> => <R>";
//                     "stats => null" or "stats => p50=<R> p95=<R> max=<R> cpuP95=<R> samples=<n> hidden=<bool>".
//                     The cases act on the frame times of the last "times" line that did not throw.
//   ## match-config   "config seed=<n> map=<name> watch=<bool> speed=<speed> fog=<true|false|default> =>
//                     seed=<n> map=<name> watch=<bool> speed=<speed> fog=<bool> viewer=<n|null> sightViewer=<n|null>
//                     speeds=<list>". readPlayOptions of a query built from the values; fog=default leaves fog out.
//   ## frame rates    "rate frameMs=<x> speed=<n> frames=<n> => ticks=<n> perFrame=<ticks>:<frames>,...": one pacer
//                     made at 1000 and woken at 1000 + k * frameMs for k = 1 to frames.
//   ## trace <name>   src/web/play-worker.ts itself, driven by messages, with a fake timer and a fake clock:
//     "start seed=<n> human=<n|null> speed=<speed> at=<ms> step=<ms> => -"   the "start" message, then "pause true"
//     "release at=<ms> => -"                         "pause false" (the end of the page's start hold)
//     "frame at=<ms> => <events>"                    fires the kept timer callback, then prints the posted events
//     "pause <bool> at=<ms> => -", "speed <speed> => -"
//     "probe request=<n> typeIndex=<n> tileX=<n> tileY=<n> => -"
//     "intent <type> <key=value ...> => -"           the intent text of tools/port/write-play-oracles.mjs
//     "replay => endTick=<n> finalHash=<n> commands=<n> hashes=<n>"   "saveReplay"; its event is taken at once
//   Events of a frame, joined with " | " ("-" when none):
//     "snapshot tick=<n> over=<bool> count=<n> credits=<list>", "probe <request> <refusal|null>",
//     "ended winner=<n|null> reason=<reason> ticks=<n> finalHash=<n>",
//     "replay endTick=<n> finalHash=<n> commands=<n> hashes=<n>", "error" (the texts differ between the languages).
//   The fake clock is base + step * reads, with base = the "at" of the action and reads counted from 0 in each
//   action: the wake reads base, and the budget loop at speed max reads base + step, base + 2 * step, and so on.
//   Posted events wait in a buffer until a "frame" line prints them: MatchRunner hands its events out only in Pump.
import { readFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { R, Text, bool, list, sampler } from './lib/format.mjs';
import { summarizeTimings } from '../../../src/web/timing-stats.ts';
import { createFrameTimes } from '../../../src/web/play/frame-times.ts';
import { readPlayOptions } from '../../../src/web/play-options.ts';
import { createPacer } from '../../../src/play/pacer.ts';
import { SPEEDS } from '../../../src/play/protocol.ts';

export const name = 'runner';

const WORKER_PATH = fileURLToPath(new URL('../../../src/web/play-worker.ts', import.meta.url));
const MAP_PATH = fileURLToPath(new URL('../../../maps/spike-crossing/map.json', import.meta.url));
const HUMAN_PLAYER = 0;
const PLAY_SPEEDS = [1, 2, 4];
const HEADQUARTERS = 0;
const BARRACKS = 1;
const HARVESTER = 3;
/** A trace stops with an error when its match has not ended after this many frames (5000 before the slice 11
 * balance pass made matches longer). */
const MAX_FRAMES = 20000;

function speedText(speed) {
  return speed === 'max' ? 'max' : String(speed);
}

// ---------------------------------------------------------------- timing-stats

function summaryText(summary) {
  return `p50=${R(summary.p50Ms)} p95=${R(summary.p95Ms)} p99=${R(summary.p99Ms)} max=${R(summary.maxMs)} mean=${R(summary.meanMs)}`;
}

function timingStats(t) {
  t.section('timing-stats');
  const s = sampler(0x5eed7101);
  // [3, NaN, 1, 2]: the typed-array sort puts NaN last, so p50 is 2 and the rest is NaN.
  const cases = [[7.5], [3, 1, 2], [4, 4, 1, 9, 9, 9, 2, 4, 0, 1], [3, Number.NaN, 1, 2], Array.from({ length: 100 }, () => s.real(0, 50)), []];
  for (const values of cases) {
    t.run(`summarize ${list(values)}`, () => summaryText(summarizeTimings(Float64Array.from(values))));
  }
}

// ---------------------------------------------------------------- frame-times

function statsText(stats) {
  if (stats === null) return 'null';
  return `p50=${R(stats.p50Ms)} p95=${R(stats.p95Ms)} max=${R(stats.maxMs)} cpuP95=${R(stats.cpuP95Ms)} samples=${stats.samples} hidden=${bool(stats.hidden)}`;
}

function frameTimes(t) {
  t.section('frame-times');
  let times = null;
  const create = (capacity) =>
    t.run(`times ${capacity}`, () => {
      times = createFrameTimes(capacity);
      return 'ok';
    });
  const add = (interval, cpu, hidden) =>
    t.run(`add ${String(interval)} ${String(cpu)} ${bool(hidden)}`, () => {
      times.add(interval, cpu, hidden);
      return 'ok';
    });
  const frameRate = (recent) => t.run(`frameRate ${recent}`, () => R(times.frameRate(recent)));
  const stats = () => t.run('stats', () => statsText(times.stats()));

  // The cases of test/play-frame-times.test.ts.
  create(4);
  stats();
  frameRate(10);
  create(4);
  add(100, 50, true);
  for (const interval of [10, 20, 30, 40]) add(interval, interval / 10, false);
  stats();
  frameRate(2);
  create(3);
  add(16, 2, false);
  add(500, 2, true);
  stats();
  for (let k = 0; k < 3; k++) add(16, 2, false);
  stats();
  create(8);
  add(100, 1, false);
  add(10, 1, false);
  add(10, 1, false);
  frameRate(2);
  frameRate(50);
  create(2);
  add(Number.NaN, 1, false);
  add(1, -1, false);
  add(Number.POSITIVE_INFINITY, 1, false);
  create(0);
  frameRate(0);
  // Sampled frames: a full window that wraps, with hidden frames now and then.
  const s = sampler(0x5eed7102);
  create(64);
  for (let k = 1; k <= 200; k++) {
    add(s.real(0, 100), s.real(0, 20), s.below(17) === 0);
    if (k % 10 === 0) {
      frameRate(60);
      frameRate(1);
    }
  }
  stats();
  // Capacity 1 is the smallest that passes. A time of 0 is valid: two frames on the same clock reading, or a CPU
  // time below the step of the clock. With every interval 0 the total is 0, so the frame rate is 0, not Infinity.
  create(1);
  add(0, 0, false);
  frameRate(1);
  stats();
  // Each frame replaces the one before, its hidden flag too.
  add(20, 3, true);
  add(25, 4, false);
  frameRate(5);
  stats();
}

// ---------------------------------------------------------------- match-config

function configText(options) {
  const viewer = options.watch ? null : HUMAN_PLAYER; // play-page.ts:240
  const sightViewer = options.fog ? viewer : null; // play-page.ts:252
  const speeds = viewer === null ? SPEEDS : PLAY_SPEEDS; // play-page.ts:372
  return (
    `seed=${options.seed} map=${options.map} watch=${bool(options.watch)} speed=${speedText(options.speed)} fog=${bool(options.fog)}` +
    ` viewer=${viewer ?? 'null'} sightViewer=${sightViewer ?? 'null'} speeds=${list(speeds, speedText)}`
  );
}

function matchConfig(t) {
  t.section('match-config');
  const config = (seed, map, watch, speed, fog) => {
    const input = `config seed=${seed} map=${map} watch=${bool(watch)} speed=${speedText(speed)} fog=${fog}`;
    let query = `seed=${seed}&map=${map}&watch=${watch ? 1 : 0}&speed=${speedText(speed)}`;
    if (fog !== 'default') query += `&fog=${fog === 'true' ? 1 : 0}`;
    t.run(input, () => configText(readPlayOptions(`?${query}`)));
  };
  for (const watch of [false, true]) {
    for (const speed of [1, 2, 4, 8, 'max', 3, 0]) config(1, 'spike-crossing', watch, speed, 'default');
  }
  for (const watch of [false, true]) {
    for (const fog of ['true', 'false', 'default']) config(4, 'spike-crossing', watch, 1, fog);
  }
  config(4, 'spike-crossing', true, 'max', 'default');
  config(7, 'spike-crossing', false, 2, 'false');
  for (const seed of [0, 4294967295, 4294967296, -1]) config(seed, 'spike-crossing', false, 1, 'default');
  for (const map of ['spike-crossing', 'other-map-2', 'a', 'a-', '0a', 'Spike', '-a', 'a_b', '']) config(1, map, false, 1, 'default');
  // Several faults at once. Both lines throw; the error texts differ between the languages, so RunRunnerTest
  // checks the order of the checks with its own texts.
  config(-1, 'Spike', false, 8, 'default');
  config(-1, 'Spike', true, 1, 'true');
}

// ---------------------------------------------------------------- frame rates

function frameRates(t) {
  t.section('frame rates');
  const frames = 600;
  for (const frameMs of [1000 / 144, 1000 / 60, 1000 / 30, 50, 100, 140, 250]) {
    for (const speed of [1, 2, 4, 8]) {
      t.run(`rate frameMs=${String(frameMs)} speed=${speed} frames=${frames}`, () => {
        const pacer = createPacer(speed, 1000);
        const counts = new Map();
        let total = 0;
        for (let k = 1; k <= frames; k++) {
          const plan = pacer.wake(1000 + k * frameMs);
          total += plan.ticks;
          counts.set(plan.ticks, (counts.get(plan.ticks) ?? 0) + 1);
        }
        const perFrame = [...counts].sort((a, b) => a[0] - b[0]).map(([ticks, count]) => `${ticks}:${count}`);
        return `ticks=${total} perFrame=${list(perFrame)}`;
      });
    }
  }
}

// ---------------------------------------------------------------- traces of the worker

function eventText(event) {
  switch (event.kind) {
    case 'snapshot': {
      const s = event.snapshot;
      return `snapshot tick=${s.tick} over=${bool(s.over)} count=${s.count} credits=${list(s.credits)}`;
    }
    case 'probe':
      return `probe ${event.request} ${event.refusal ?? 'null'}`;
    case 'ended': {
      const r = event.result;
      return `ended winner=${r.winner ?? 'null'} reason=${r.reason} ticks=${r.ticks} finalHash=${r.finalHash}`;
    }
    case 'replay':
      return replayText(event.replay);
    case 'error':
      return 'error';
    default:
      throw new Error(`runner oracle: unknown event kind ${event.kind}`);
  }
}

function replayText(replay) {
  return `replay endTick=${replay.endTick} finalHash=${replay.finalHash} commands=${replay.commands.length} hashes=${replay.hashes.length}`;
}

function refText(ref) {
  return `${ref.id}:${ref.serial}`;
}

/** The intent text of tools/port/write-play-oracles.mjs (C#: Lines.ParseIntent). */
function intentText(intent) {
  switch (intent.type) {
    case 'build':
      return `build typeIndex=${intent.typeIndex} tileX=${intent.tileX} tileY=${intent.tileY}`;
    case 'train':
      return `train structure=${refText(intent.structure)} typeIndex=${intent.typeIndex}`;
    case 'move':
      return `move units=${list(intent.units, refText)} x=${intent.x} y=${intent.y}`;
    default:
      throw new Error(`runner oracle: no text for intent ${intent.type}`);
  }
}

/**
 * Runs one trace section: imports a fresh copy of the worker with a fake self, timer and clock, runs `script` with
 * the actions below, and puts the globals back.
 */
async function trace(t, title, index, script) {
  t.section(`trace ${title}`);
  const mapJson = JSON.parse(readFileSync(MAP_PATH, 'utf8'));
  const saved = {
    self: Object.getOwnPropertyDescriptor(globalThis, 'self'),
    setTimeout: globalThis.setTimeout,
    clearTimeout: globalThis.clearTimeout,
    now: Object.getOwnPropertyDescriptor(performance, 'now'),
  };
  let base = 0;
  let reads = 0;
  let step = 0;
  let pending = null;
  let listener = null;
  const buffer = [];
  globalThis.self = {
    addEventListener: (type, callback) => {
      if (type !== 'message') throw new Error(`runner oracle: the worker listens to "${type}"`);
      listener = callback;
    },
    postMessage: (event) => buffer.push(event),
  };
  globalThis.setTimeout = (callback) => {
    pending = callback;
    return 1;
  };
  globalThis.clearTimeout = () => {
    pending = null;
  };
  Object.defineProperty(performance, 'now', { value: () => base + step * reads++, configurable: true });
  try {
    await import(`${pathToFileURL(WORKER_PATH).href}?trace=${index}`);
    if (listener === null) throw new Error('runner oracle: the worker added no message listener');
    const at = (ms) => {
      base = ms;
      reads = 0;
    };
    const send = (request) => listener({ data: request });
    // The person's pause state: what the page sends at the end of its start hold.
    let personPaused = false;
    let holding = false;
    const actions = {
      latest: null,
      start(seed, human, speed, startMs, stepMs) {
        step = stepMs;
        at(startMs);
        send({ kind: 'start', seed, mapJson, humanPlayer: human, speed });
        at(startMs);
        send({ kind: 'pause', paused: true });
        holding = true;
        t.line(`start seed=${seed} human=${human ?? 'null'} speed=${speedText(speed)} at=${startMs} step=${String(stepMs)} => -`);
      },
      release(ms) {
        if (!holding) throw new Error('runner oracle: release without a start hold');
        holding = false;
        at(ms);
        send({ kind: 'pause', paused: personPaused });
        t.line(`release at=${ms} => -`);
      },
      frame(ms) {
        at(ms);
        const fire = pending;
        pending = null;
        if (fire !== null) fire();
        const events = buffer.splice(0);
        for (const event of events) if (event.kind === 'snapshot') actions.latest = event.snapshot;
        t.line(`frame at=${ms} => ${events.length === 0 ? '-' : events.map(eventText).join(' | ')}`);
        return events;
      },
      pause(paused, ms) {
        // MatchRunner keeps a pause of the start hold until the release; the page sends it at once. Not modelled.
        if (holding) throw new Error('runner oracle: a pause during the start hold is not modelled');
        personPaused = paused;
        at(ms);
        send({ kind: 'pause', paused });
        t.line(`pause ${bool(paused)} at=${ms} => -`);
      },
      speed(speed) {
        send({ kind: 'speed', speed });
        t.line(`speed ${speedText(speed)} => -`);
      },
      probe(request, typeIndex, tileX, tileY) {
        send({ kind: 'probe', request, typeIndex, tileX, tileY });
        t.line(`probe request=${request} typeIndex=${typeIndex} tileX=${tileX} tileY=${tileY} => -`);
      },
      intent(intent) {
        send({ kind: 'intent', intent });
        t.line(`intent ${intentText(intent)} => -`);
      },
      replay() {
        const before = buffer.length;
        send({ kind: 'saveReplay' });
        const added = buffer.splice(before);
        if (added.length === 1 && added[0].kind === 'replay') {
          t.line(`replay => ${replayText(added[0].replay).slice('replay '.length)}`);
          return;
        }
        // No replay: the worker has stopped or failed. Its error event stays for the next frame.
        buffer.push(...added);
        t.line('replay => throws');
      },
    };
    await script(actions);
  } finally {
    if (saved.self === undefined) delete globalThis.self;
    else Object.defineProperty(globalThis, 'self', saved.self);
    globalThis.setTimeout = saved.setTimeout;
    globalThis.clearTimeout = saved.clearTimeout;
    if (saved.now === undefined) delete performance.now;
    else Object.defineProperty(performance, 'now', saved.now);
  }
}

/** Frames every `frameMs` from `fromMs` until a frame prints "ended"; returns the time of the next frame. */
function framesUntilEnded(h, fromMs, frameMs) {
  let ms = fromMs;
  for (let k = 0; k < MAX_FRAMES; k++) {
    const events = h.frame(ms);
    ms += frameMs;
    if (events.some((event) => event.kind === 'ended')) return ms;
  }
  throw new Error(`runner oracle: the match did not end in ${MAX_FRAMES} frames`);
}

/** The row of the human player's headquarters in a snapshot. */
function headquartersRow(snapshot) {
  for (let row = 0; row < snapshot.count; row++) {
    if (snapshot.owner[row] === HUMAN_PLAYER && snapshot.typeIndex[row] === HEADQUARTERS) return row;
  }
  throw new Error('runner oracle: the human player has no headquarters');
}

/** A watched match from the start hold to two frames after its end. */
function watchScript(speed, stepMs) {
  return (h) => {
    const frameMs = 33;
    h.start(4, null, speed, 1000, stepMs);
    h.frame(1000);
    h.release(1000 + frameMs);
    const next = framesUntilEnded(h, 1000 + frameMs, frameMs);
    h.frame(next);
    h.frame(next + frameMs);
  };
}

/** A person at speed 1: probes, a build, a train, speed changes, a pause, a move, a replay and a bad intent. */
function playScript(h) {
  const frameMs = 17;
  let ms = 1000;
  const frames = (count) => {
    for (let k = 0; k < count; k++) {
      h.frame(ms);
      ms += frameMs;
    }
  };
  h.start(4, HUMAN_PLAYER, 1, ms, 0);
  h.frame(ms);
  ms += frameMs;
  h.release(ms);
  const first = h.latest;
  const hq = headquartersRow(first);
  // A free place for a barracks, three tiles east and two north of the centre of the headquarters.
  const tileX = Math.floor(first.x[hq] / 1024) + 3;
  const tileY = Math.floor(first.y[hq] / 1024) - 2;
  const headquarters = { id: first.id[hq], serial: first.serial[hq] };
  frames(60);
  h.probe(1, BARRACKS, tileX, tileY);
  frames(1);
  // The build is scheduled for the current tick, so the gate holds the second probe until that tick has run.
  h.intent({ type: 'build', typeIndex: BARRACKS, tileX, tileY });
  h.probe(2, BARRACKS, tileX, tileY);
  for (let k = 0; ; k++) {
    if (k === 100) throw new Error('runner oracle: probe 2 was not answered');
    const events = h.frame(ms);
    ms += frameMs;
    if (events.some((event) => event.kind === 'probe')) break;
  }
  h.intent({ type: 'train', structure: headquarters, typeIndex: HARVESTER });
  h.speed(4);
  frames(30);
  h.pause(true, ms - frameMs);
  frames(10);
  h.probe(3, BARRACKS, tileX + 4, tileY);
  frames(1);
  h.pause(false, ms - frameMs);
  h.speed(2);
  frames(30);
  const latest = h.latest;
  const units = [];
  for (let row = 0; row < latest.count && units.length < 2; row++) {
    if (latest.owner[row] === HUMAN_PLAYER && latest.typeIndex[row] === HARVESTER) units.push({ id: latest.id[row], serial: latest.serial[row] });
  }
  h.intent({ type: 'move', units, x: 40 * 1024, y: 52 * 1024 });
  h.replay();
  frames(10);
  h.intent({ type: 'build', typeIndex: 999, tileX: 0, tileY: 0 });
  frames(3);
}

/** A person who does nothing at speed 4 until the computer player wins; then the end rules. */
function playToTheEndScript(h) {
  const frameMs = 100;
  h.start(4, HUMAN_PLAYER, 4, 1000, 0);
  h.frame(1000);
  h.release(1000 + frameMs);
  const first = h.latest;
  const hq = headquartersRow(first);
  const next = framesUntilEnded(h, 1000 + frameMs, frameMs);
  h.intent({ type: 'move', units: [], x: 0, y: 0 });
  h.probe(9, BARRACKS, Math.floor(first.x[hq] / 1024) + 3, Math.floor(first.y[hq] / 1024) - 2);
  h.frame(next);
  h.frame(next + frameMs);
  h.replay();
}

/**
 * A train order with a stale structure ref schedules nothing (play-worker.ts:37), so the next probe is answered at
 * once. A train order with the current ref holds the next probe until the tick of the order has run.
 */
function staleTrainScript(h) {
  h.start(4, HUMAN_PLAYER, 1, 1000, 0);
  h.frame(1000);
  h.release(1017);
  const first = h.latest;
  const hq = headquartersRow(first);
  const tileX = Math.floor(first.x[hq] / 1024) + 3;
  const tileY = Math.floor(first.y[hq] / 1024) - 2;
  h.intent({ type: 'train', structure: { id: first.id[hq], serial: first.serial[hq] + 1 }, typeIndex: HARVESTER });
  h.probe(7, BARRACKS, tileX, tileY);
  // 0 ms after the release: no tick.
  h.frame(1017);
  h.intent({ type: 'train', structure: { id: first.id[hq], serial: first.serial[hq] }, typeIndex: HARVESTER });
  h.probe(8, BARRACKS, tileX, tileY);
  // 34 ms after the release: floor(34 * 30 / 1000) = 1 tick.
  h.frame(1051);
}

export async function write() {
  const t = new Text();
  timingStats(t);
  frameTimes(t);
  matchConfig(t);
  frameRates(t);
  await trace(t, 'watch max', 1, watchScript('max', 0.25));
  await trace(t, 'watch 8 at 30 fps', 2, watchScript(8, 0));
  await trace(t, 'play', 3, playScript);
  await trace(t, 'play to the end', 4, playToTheEndScript);
  await trace(t, 'stale train', 5, staleTrainScript);
  return t.toString();
}
