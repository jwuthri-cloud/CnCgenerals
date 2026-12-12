// Match page (docs/spike/play-spec.md, section 13): a real match of the simulation runs in a Web Worker and is
// drawn with Babylon.js. A person plays player 0 against the computer player; with watch=1 two computer players
// play and the person only looks. The page sends intents and draws snapshots; it never changes the world.
import { MATCH_START, MATCH_UNIT_TYPES } from '../data/match-data.ts';
import { parseMapFile } from '../match/map-file.ts';
import type { MatchResult } from '../match/match.ts';
import type { BuildRefusal } from '../sim/index.ts';
import { SPEEDS } from '../play/protocol.ts';
import type { PlayEvent, PlayRequest, PlayerIntent, ReplayFile, Snapshot, Speed } from '../play/protocol.ts';
import type { CameraControl, Controller, GhostState, MapRender, MatchView, Mode } from '../play/types.ts';
import { toWorld } from '../play/convert.ts';
import { createMatchView } from '../play/view.ts';
import { createSight } from '../play/sight.ts';
import { createHeightfield } from '../play/heightfield.ts';
import { createHitTester } from '../play/hit-test.ts';
import { createController } from '../play/controller.ts';
import { playerStats, selectionRings } from '../play/hud-model.ts';
import { Color4 } from '@babylonjs/core/Maths/math.color.js';
import { createRenderContext } from '../render/scene.ts';
import type { BenchOptions, RenderContext, RenderPart } from '../render/types.ts';
import { createVehicles } from '../render/units/vehicles.ts';
import { createInfantry } from '../render/units/infantry.ts';
import { createHealthBars } from '../render/overlay/health-bars.ts';
import { createBattleParticles } from '../render/fx/particles.ts';
import { loadMap } from '../render/match/map-loader.ts';
import { createMapTerrain } from '../render/match/map-terrain.ts';
import { createMatchFeed } from '../render/match/feed.ts';
import type { MatchFeed } from '../render/match/feed.ts';
import { loadUnitModels } from '../render/match/unit-models.ts';
import { createFogTexture } from '../render/match/fog-texture.ts';
import { createStructures } from '../render/match/structures.ts';
import { createResourceNodes } from '../render/match/resources.ts';
import { createRings } from '../render/match/rings.ts';
import { createGhost } from '../render/match/ghost.ts';
import { createMarkers } from '../render/match/markers.ts';
import { createScreenMapper } from '../render/match/screen-mapper.ts';
import { createMatchCamera } from '../render/match/camera.ts';
import { createPlayHud } from './play/hud.ts';
import type { PlayHud } from './play/hud.ts';
import { createInput } from './play/input.ts';
import { firstStructureCentre } from './play/input-rules.ts';
import { createFrameTimes } from './play/frame-times.ts';
import type { FrameTimeStats } from './play/frame-times.ts';
import { readPlayOptions } from './play-options.ts';
import type { PlayOptions } from './play-options.ts';
import { errorMessage, postReport, setStatus } from './page-ui.ts';

/** The human player (play-spec section 13). */
const HUMAN_PLAYER = 0;
const REPORT_NAME = 'play-replay';
const MODEL_MANIFEST_URL = '/assets/models.json';
const FEED_CAPACITY = 192;
const PARTICLE_SYSTEMS = 8;
const FRAME_SAMPLES = 600;
/** The top bar's frames per second are averaged over this many frames. */
const FRAME_RATE_FRAMES = 60;
/** Speeds a person can choose while playing; 8 and max are for watching only (play-options.ts). */
const PLAY_SPEEDS: readonly Speed[] = [1, 2, 4];
/** Watch mode starts zoomed out over the map centre. */
const WATCH_RADIUS = 95;
/** Upper bound of the time step given to animation and camera, as on the render benchmark page. */
const MAX_STEP_MS = 100;
/**
 * Seen around the map: a dark blue-grey next to the fog, instead of the light sky of the benchmark
 * scene. The clear colour goes through the scene's image processing (src/render/scene.ts: ACES tone
 * mapping, exposure 1.1, contrast 1.1, then gamma), which crushes dark values; these linear values
 * are chosen so that the screen shows #0b0f14. A hex colour given here shows much lighter (#212a33).
 */
const SURROUND_COLOR = new Color4(0.0097, 0.015, 0.0231, 1);

type PlayState = {
  status: string;
  tick: number;
  over: boolean;
  result: MatchResult | null;
  viewer: number | null;
  players: { credits: number; units: number; structures: number; defeated: boolean; rejected: number }[];
  /** The selected entities with their type and latest world position. */
  selection: { id: number; serial: number; type: string; x: number; z: number }[];
  selectionKind: Controller['selectionKind'] | null;
  mode: Mode | null;
  camera: { x: number; z: number; radius: number };
  frameTime: FrameTimeStats | null;
  lastReport: string | null;
  /** Ids of the models that draw unit types: vehicles, then infantry, then structures; empty with models=0. */
  models: string[];
};

type PlayHook = {
  state(): PlayState;
  controller: Controller | null;
  send(intent: PlayerIntent): void;
  saveReplay(): Promise<ReplayFile>;
  reportReplay(): Promise<string>;
  renderNow(): void;
};

declare global {
  interface Window {
    __play?: PlayHook;
  }
}

function requireElement<T extends HTMLElement>(id: string, type: new () => T): T {
  const element = document.getElementById(id);
  if (!(element instanceof type)) throw new Error(`page has no ${type.name} with id "${id}"`);
  return element;
}

function requireLatest(view: MatchView): Snapshot {
  const snapshot = view.latest;
  if (snapshot === null) throw new Error('match page: no snapshot yet');
  return snapshot;
}

/** The context options of the render benchmark that the match uses; the mock-feed options do not apply. */
function renderOptions(options: PlayOptions): BenchOptions {
  return {
    units: FEED_CAPACITY,
    infantryShare: 0,
    shadows: options.shadows,
    bloom: options.bloom,
    particles: PARTICLE_SYSTEMS,
    fog: options.fog,
    healthBars: true,
    maxDpr: options.maxDpr,
    bench: false,
    seconds: 1,
    seed: options.seed,
    models: options.models,
  };
}

function ghostOf(mode: Mode): GhostState | null {
  if (mode.kind !== 'place' || mode.tile === null) return null;
  const state = mode.refusal === null ? 'ok' : mode.refusal === 'pending' ? 'pending' : 'blocked';
  return { tileX: mode.tile.x, tileY: mode.tile.y, footprint: mode.footprint, state };
}

/**
 * The worker of the match and the answers the page waits for. Replay events answer saveReplay requests in
 * order, except the one the worker sends by itself after `ended`.
 */
type WorkerLink = {
  post(request: PlayRequest): void;
  /** Rejects at once when the worker has stopped: a stopped worker answers nothing. */
  saveReplay(): Promise<ReplayFile>;
};

type EventSink = {
  snapshot(snapshot: Snapshot): void;
  probe(request: number, refusal: BuildRefusal | null): void;
  ended(result: MatchResult): void;
  finalReplay(replay: ReplayFile): void;
  error(message: string): void;
};

function createWorkerLink(sink: EventSink): WorkerLink {
  const worker = new Worker(new URL('./play-worker.js', import.meta.url), { type: 'module' });
  const pendingReplays: { resolve(replay: ReplayFile): void; reject(error: Error): void }[] = [];
  let ended = false;
  let finalReceived = false;
  /** Set when the worker stopped (an error event or a failed script). */
  let stoppedError: Error | null = null;

  function stop(message: string): void {
    stoppedError = new Error(`worker stopped: ${message}`);
    for (const pending of pendingReplays.splice(0)) pending.reject(stoppedError);
    sink.error(message);
  }

  worker.addEventListener('message', (event: MessageEvent<PlayEvent>) => {
    const message = event.data;
    switch (message.kind) {
      case 'snapshot': sink.snapshot(message.snapshot); return;
      case 'probe': sink.probe(message.request, message.refusal); return;
      case 'ended':
        ended = true;
        sink.ended(message.result);
        return;
      case 'replay': {
        if (ended && !finalReceived) {
          finalReceived = true;
          sink.finalReplay(message.replay);
          return;
        }
        const pending = pendingReplays.shift();
        if (pending === undefined) throw new Error('match page: the worker sent a replay nobody asked for');
        pending.resolve(message.replay);
        return;
      }
      case 'error':
        stop(message.message);
        return;
      default:
        throw new Error(`match page: unknown worker event ${String((message as { kind: unknown }).kind)}`);
    }
  });
  worker.addEventListener('error', (event) => {
    event.preventDefault();
    stop(`worker failed to run: ${event.message || 'no message (did the worker script load?)'}`);
  });

  return {
    post: (request) => worker.postMessage(request),
    saveReplay() {
      return new Promise((resolve, reject) => {
        if (stoppedError !== null) {
          reject(stoppedError);
          return;
        }
        pendingReplays.push({ resolve, reject });
        worker.postMessage({ kind: 'saveReplay' } satisfies PlayRequest);
      });
    },
  };
}

/** The parts drawn each frame, created once the first snapshot is in. */
type PageParts = {
  feed: MatchFeed;
  unitParts: RenderPart[];
  structures: ReturnType<typeof createStructures>;
  resources: ReturnType<typeof createResourceNodes>;
  fog: ReturnType<typeof createFogTexture> | null;
  rings: ReturnType<typeof createRings>;
  ghost: ReturnType<typeof createGhost>;
  markers: ReturnType<typeof createMarkers>;
  camera: CameraControl;
  controller: Controller | null;
  hud: PlayHud;
  input: { update(): void };
};

async function main(): Promise<void> {
  const options = readPlayOptions(location.search);
  const canvas = requireElement('play-canvas', HTMLCanvasElement);
  const overlay = requireElement('overlay', HTMLDivElement);
  const unitTypes = MATCH_UNIT_TYPES;
  const viewer = options.watch ? null : HUMAN_PLAYER;

  const { mapJson, render: map } = await loadMap(`/maps/${options.map}/`);
  const nodes = parseMapFile(mapJson).resources;
  const base = createRenderContext(canvas, renderOptions(options));
  base.scene.clearColor = SURROUND_COLOR;
  const ground = createHeightfield(map);
  const terrain = createMapTerrain(base, map, ground);
  const ctx: RenderContext = { ...base, heightAt: ground.heightAt };

  const view = createMatchView(options.speed);
  // With fog=0 the person still plays player 0, but sees everything.
  const sight = createSight(map, unitTypes, options.fog ? viewer : null);
  const frames = createFrameTimes(FRAME_SAMPLES);
  let parts: PageParts | null = null;
  let result: MatchResult | null = null;
  let lastReport: string | null = null;
  let paused = false;

  function requireParts(): PageParts {
    if (parts === null) throw new Error('match page: an event arrived before the page was ready');
    return parts;
  }

  let firstSnapshotArrived: () => void = () => {};
  const firstSnapshot = new Promise<void>((resolve) => {
    firstSnapshotArrived = resolve;
  });
  const worker = createWorkerLink({
    snapshot(snapshot) {
      view.push(snapshot, performance.now());
      sight.update(snapshot);
      parts?.controller?.onSnapshot();
      firstSnapshotArrived();
    },
    probe(request, refusal) {
      requireParts().controller?.onProbe(request, refusal);
    },
    ended(matchResult) {
      // After a page error the match may still end in the worker; the page shows the error, not a result.
      if (failed) return;
      result = matchResult;
      setStatus('DONE', `${matchResult.reason}, winner ${matchResult.winner ?? 'none'}`);
      requireParts().hud.showEnd(matchResult);
    },
    finalReplay(replay) {
      // A page that failed drew only part of the match: its replay is no evidence of a good run.
      if (failed) return;
      uploadReplay(replay).catch((error: unknown) => {
        if (!failed) setStatus('ERROR', `replay upload failed: ${errorMessage(error)}`);
      });
    },
    error(message) {
      failPage(new Error(`worker: ${message}`));
    },
  });

  async function uploadReplay(replay: ReplayFile): Promise<string> {
    const file = await postReport(REPORT_NAME, {
      mode: options.watch ? 'watch' : 'play',
      seed: options.seed,
      userAgent: navigator.userAgent,
      replay,
    });
    lastReport = file;
    return file;
  }

  haltMatch = () => worker.post({ kind: 'pause', paused: true });
  // The match waits, paused, until the page draws: a person loses no game time while the scene loads.
  worker.post({ kind: 'start', seed: options.seed, mapJson, humanPlayer: viewer, speed: options.speed, resourcePercent: options.resources });
  worker.post({ kind: 'pause', paused: true });
  // The models load while the paused match sends its first snapshot. A model that fails to load stops the page:
  // drawing built-in shapes instead would hide the failure.
  const [unitModels] = await Promise.all([options.models ? loadUnitModels(ctx, MODEL_MANIFEST_URL, unitTypes) : null, firstSnapshot]);
  // Vehicles, then infantry, then structures, each in the order of the model table.
  const modelIds =
    unitModels === null
      ? []
      : [...unitModels.vehicles.values(), ...unitModels.infantry.values(), ...unitModels.structures.values()].map((model) => model.prepared.id);

  const feed = createMatchFeed(view, sight, unitTypes, FEED_CAPACITY);
  const unitParts: RenderPart[] = [
    createVehicles(ctx, feed, unitModels?.vehicles),
    await createInfantry(ctx, feed, unitModels?.infantry),
    createHealthBars(ctx, feed),
    createBattleParticles(ctx, feed),
  ];
  const structures = createStructures(ctx, unitTypes, map, unitModels?.structures);
  const resources = createResourceNodes(ctx, nodes);
  const fog = sight.viewer === null ? null : createFogTexture(ctx, sight, map);
  if (fog !== null) {
    terrain.setFogTexture(fog.texture);
    // Structure models read no shade per copy: the mask darkens one as last seen like the ground under it.
    structures.setFogTexture(fog.texture);
  }
  const rings = createRings(ctx);
  const ghost = createGhost(ctx);
  const markers = createMarkers(ctx);
  const mapper = createScreenMapper(ctx, ground);
  const camera = createMatchCamera(ctx, map, mapper);

  const send = (intent: PlayerIntent): void => worker.post({ kind: 'intent', intent });
  const setPaused = (next: boolean): void => {
    paused = next;
    worker.post({ kind: 'pause', paused });
  };
  const controller = viewer === null
    ? null
    : createController({
      viewer,
      view,
      sight,
      unitTypes,
      maxUnitsPerPlayer: MATCH_START.maxUnitsPerPlayer,
      map,
      send,
      probe: (request, typeIndex, tileX, tileY) => worker.post({ kind: 'probe', request, typeIndex, tileX, tileY }),
      marker: (x, z, kind) => markers.add(x, z, kind),
      notify: (notice) => requireParts().hud.notify(notice),
    });
  const hitTester = createHitTester({ view, sight, mapper, unitTypes, viewer });
  const hud = createPlayHud(overlay, {
    viewer,
    view,
    sight,
    controller,
    camera,
    map,
    nodes,
    unitTypes,
    maxUnitsPerPlayer: MATCH_START.maxUnitsPerPlayer,
    speeds: viewer === null ? SPEEDS : PLAY_SPEEDS,
    setSpeed(speed) {
      view.speed = speed;
      worker.post({ kind: 'speed', speed });
    },
    setPaused,
    paused: () => paused,
    frameRate: () => frames.frameRate(FRAME_RATE_FRAMES),
  });
  const input = createInput({
    overlay,
    controller,
    hitTester,
    camera,
    view,
    togglePause: () => setPaused(!paused),
    groundAt: (clientX, clientY) => mapper.groundAt(clientX, clientY),
    refreshCommands: () => hud.refreshCommands(),
  });
  placeCamera(ctx, camera, map, requireLatest(view), viewer);
  parts = { feed, unitParts, structures, resources, fog, rings, ghost, markers, camera, controller, hud, input };
  // Every shadow caster exists now and keeps a fixed map-sized box: compute the casters' bounds once, not per frame.
  if (ctx.shadows !== null) ctx.shadows.freezeShadowCastersBoundingInfo = true;

  const draw = (current: PageParts, nowMs: number, stepMs: number): void => {
    const snapshot = requireLatest(view);
    const alpha = current.feed.update(nowMs);
    current.input.update();
    current.camera.update(stepMs);
    for (const part of current.unitParts) part.update(current.feed, alpha, stepMs);
    current.structures.update(sight.structures);
    current.resources.update(snapshot.resourceAmount, sight);
    current.fog?.update(stepMs);
    current.rings.update(current.controller === null ? [] : selectionRings(view, current.controller.selection, unitTypes, alpha));
    current.ghost.update(current.controller === null ? null : ghostOf(current.controller.mode));
    current.markers.update(stepMs);
    current.hud.update(nowMs);
    ctx.engine.beginFrame();
    ctx.scene.render();
    ctx.engine.endFrame();
  };

  // One draw before the first frame makes every mesh visible, so that its shaders compile now.
  draw(parts, performance.now(), 0);
  await ctx.scene.whenReadyAsync();

  let previousMs = Number.NaN;
  let hiddenSinceLastFrame = document.hidden;
  document.addEventListener('visibilitychange', () => {
    hiddenSinceLastFrame = true;
  });
  const frame = (nowMs: number): void => {
    if (failed) return;
    try {
      const startMs = performance.now();
      const stepMs = Number.isNaN(previousMs) ? 0 : Math.min(MAX_STEP_MS, nowMs - previousMs);
      draw(requireParts(), nowMs, stepMs);
      if (!Number.isNaN(previousMs)) frames.add(nowMs - previousMs, performance.now() - startMs, hiddenSinceLastFrame || document.hidden);
      hiddenSinceLastFrame = false;
      previousMs = nowMs;
      requestAnimationFrame(frame);
    } catch (error) {
      failPage(error);
    }
  };

  window.__play = {
    state: () => playState(),
    controller,
    send,
    saveReplay: () => worker.saveReplay(),
    reportReplay: async () => uploadReplay(await worker.saveReplay()),
    renderNow: () => draw(requireParts(), performance.now(), 0),
  };

  function playState(): PlayState {
    const snapshot = requireLatest(view);
    return {
      status: requireElement('status', HTMLDivElement).textContent ?? '',
      tick: snapshot.tick,
      over: snapshot.over,
      result,
      viewer,
      players: Array.from(snapshot.credits, (_, player) => {
        const stats = playerStats(snapshot, player, unitTypes, MATCH_START.maxUnitsPerPlayer);
        return { credits: stats.credits, units: stats.units, structures: stats.structures, defeated: stats.defeated, rejected: snapshot.rejected[player] };
      }),
      selection: controller === null ? [] : controller.selection.map((ref) => {
        const row = view.rowOf(ref);
        if (row < 0) throw new Error(`match page: selected entity ${ref.id}/${ref.serial} is not in the latest snapshot`);
        return { id: ref.id, serial: ref.serial, type: unitTypes[snapshot.typeIndex[row]].id, x: toWorld(snapshot.x[row]), z: toWorld(snapshot.y[row]) };
      }),
      selectionKind: controller?.selectionKind ?? null,
      mode: controller === null ? null : structuredClone(controller.mode),
      camera: { x: camera.target.x, z: camera.target.z, radius: ctx.camera.radius },
      frameTime: frames.stats(),
      lastReport,
      models: [...modelIds],
    };
  }

  if (failed) return;
  if (result === null) setStatus('RUNNING');
  worker.post({ kind: 'pause', paused });
  requestAnimationFrame(frame);
}

/** The human player looks at its first structure (its headquarters); a spectator sees the whole map. */
function placeCamera(ctx: RenderContext, camera: CameraControl, map: MapRender, snapshot: Snapshot, viewer: number | null): void {
  if (viewer === null) {
    camera.lookAt(map.width / 2, map.height / 2);
    ctx.camera.radius = WATCH_RADIUS;
    return;
  }
  const base = firstStructureCentre(snapshot, viewer, MATCH_UNIT_TYPES);
  if (base === null) throw new Error(`match page: player ${viewer} has no structure at tick ${snapshot.tick}`);
  camera.lookAt(base.x, base.z);
}

/** Set by the first error: the frame loop stops, the match is paused and the status keeps the first message. */
let failed = false;
/** Pauses the match in the worker; set once the worker exists. */
let haltMatch: (() => void) | null = null;

function failPage(error: unknown): void {
  console.error(error);
  if (failed) return;
  failed = true;
  setStatus('ERROR', errorMessage(error));
  haltMatch?.();
}

window.addEventListener('error', (event) => failPage(event.error ?? event.message));
window.addEventListener('unhandledrejection', (event) => failPage(event.reason));
main().catch(failPage);
