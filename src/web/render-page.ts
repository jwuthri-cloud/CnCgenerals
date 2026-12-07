// Render benchmark page (docs/spike/render-spec.md): builds the scene from the query options, runs one
// requestAnimationFrame loop and, with bench=1, measures frame times and uploads the result.
// The gate run (gate-page.ts) chains several benchmark runs: with next=<path>, a valid run ends by opening
// that path, and a run made invalid by a hidden page is repeated.
import { MATCH_UNIT_TYPES } from '../data/match-data.ts';
import { readOptions } from '../render/options.ts';
import { createRenderContext } from '../render/scene.ts';
import { createTerrain } from '../render/terrain.ts';
import type { Terrain } from '../render/terrain.ts';
import { createCameraRig } from '../render/camera-rig.ts';
import { createPerfMeter } from '../render/perf.ts';
import type { PerfMeter } from '../render/perf.ts';
import { createMockFeed } from '../render/feed/mock-feed.ts';
import { createVisibleFeed } from '../render/visible-feed.ts';
import { createFogOfWar } from '../render/fx/fog.ts';
import { createBattleParticles } from '../render/fx/particles.ts';
import { createVehicles } from '../render/units/vehicles.ts';
import { loadUnitModels } from '../render/match/unit-models.ts';
import { createInfantry } from '../render/units/infantry.ts';
import { createHealthBars, hasHealthBar } from '../render/overlay/health-bars.ts';
import { createSelection } from '../render/overlay/selection.ts';
import { createHud } from '../render/hud.ts';
import type { PerfResult, RenderContext, RenderPart, UnitFeed } from '../render/types.ts';
import { errorMessage, postReport, setStatus } from './page-ui.ts';

/** The player whose view is drawn: fog of war, selection. */
const VIEWER = 0;
const REPORT_NAME = 'render-bench';
const MODEL_MANIFEST_URL = '/assets/models.json';
/** A run that was hidden shows its status this long before it starts again. */
const REPEAT_DELAY_MS = 2000;
/**
 * Upper bound of the time step given to animation and camera. After a stall (hidden tab, debugger) the scene
 * continues from where it was instead of jumping; the feed has its own cap on catch-up ticks.
 */
const MAX_STEP_MS = 100;

declare global {
  interface Window {
    __benchResult?: PerfResult;
  }
}

function requireElement<T extends HTMLElement>(id: string, type: new () => T): T {
  const element = document.getElementById(id);
  if (!(element instanceof type)) throw new Error(`page has no ${type.name} with id "${id}"`);
  return element;
}

/** The units drawn for VIEWER, and the fog of war that darkens the terrain (null without fog). */
type ViewerFeed = { feed: UnitFeed; fog: RenderPart | null };

/**
 * Without fog, every unit is drawn. With fog, the unit parts draw only what VIEWER can see, except in bench mode:
 * the gate scene (render-spec section 1) times all units, their shadows and health bars, so the benchmark keeps
 * the fog work (mask rebuild, upload, terrain darkening) but draws every unit.
 */
function createViewerFeed(ctx: RenderContext, terrain: Terrain, source: UnitFeed): ViewerFeed {
  if (!ctx.options.fog) return { feed: source, fog: null };
  const fog = createFogOfWar(ctx, source, VIEWER);
  terrain.setFogTexture(fog.texture);
  return { feed: ctx.options.bench ? source : createVisibleFeed(source, VIEWER, fog), fog };
}

/** Units and health bars in the timed scene, logged next to the result because PerfResult has no field for them. */
function describeDrawnScene(feed: UnitFeed, healthBars: boolean): string {
  let bars = 0;
  if (healthBars) {
    for (let i = 0; i < feed.count; i++) {
      if (hasHealthBar(feed.hp[i], true)) bars++;
    }
  }
  return `render-bench: drew ${feed.count} units and ${bars} health bars in the last frame`;
}

/**
 * Removes "next" from the query and returns it: the page to open after a valid benchmark run. Only a path on
 * this site is accepted.
 */
function takeNextPage(params: URLSearchParams): string | null {
  const next = params.get('next');
  if (next === null) return null;
  params.delete('next');
  if (!next.startsWith('/') || new URL(next, location.href).origin !== location.origin) {
    throw new Error(`query parameter "next" must be a path on this site, got "${next}"`);
  }
  return next;
}

async function main(): Promise<void> {
  const params = new URLSearchParams(location.search);
  const nextPage = takeNextPage(params);
  const options = readOptions(params.toString());
  if (nextPage !== null && !options.bench) throw new Error('query parameter "next" needs bench=1');
  const canvas = requireElement('render-canvas', HTMLCanvasElement);
  const overlay = requireElement('overlay', HTMLDivElement);

  const base = createRenderContext(canvas, options);
  const terrain = createTerrain(base);
  const ctx: RenderContext = { ...base, heightAt: terrain.heightAt };
  const { engine, scene } = ctx;

  const source = createMockFeed(options);
  // The fog is built from all units of VIEWER; the other parts draw from the viewer feed.
  const { feed, fog } = createViewerFeed(ctx, terrain, source);
  // With models=1 the vehicle and infantry kinds of the match's model table are drawn by their models (the mock feed has
  // soldiers, scout cars and tanks): the cost of real models at the benchmark's unit counts. The table's structure
  // models are loaded too, but not drawn: this scene has no structures. A model that fails to load stops the page;
  // there is no switch back to shapes.
  const unitModels = options.models ? await loadUnitModels(ctx, MODEL_MANIFEST_URL, MATCH_UNIT_TYPES) : null;
  const parts: RenderPart[] = [
    createVehicles(ctx, feed, unitModels?.vehicles),
    await createInfantry(ctx, feed, unitModels?.infantry),
    createBattleParticles(ctx, feed),
  ];
  if (options.healthBars) parts.push(createHealthBars(ctx, feed));
  const selection = createSelection(ctx, feed, overlay);
  parts.push(selection);
  const hud = createHud(overlay, feed, selection.selected);
  const rig = createCameraRig(ctx);
  // Every shadow caster exists now and keeps a fixed map-sized box: compute the casters' bounds once, not per frame.
  if (ctx.shadows !== null) ctx.shadows.freezeShadowCastersBoundingInfo = true;

  // One update before the first frame makes the unit meshes visible, so that their shaders compile now.
  const firstAlpha = feed.update(performance.now());
  fog?.update(source, firstAlpha, 0);
  for (const part of parts) part.update(feed, firstAlpha, 0);
  await scene.whenReadyAsync();

  // Created just before the loop: its instrumentation resets the draw-call counter every frame.
  const perf: PerfMeter | null = options.bench ? createPerfMeter(ctx) : null;
  let reported = false;
  let previousMs = Number.NaN;

  const frame = (nowMs: number): void => {
    try {
      const startMs = performance.now();
      const stepMs = Number.isNaN(previousMs) ? 0 : Math.min(MAX_STEP_MS, nowMs - previousMs);
      previousMs = nowMs;

      const alpha = feed.update(nowMs);
      rig.update(stepMs);
      fog?.update(source, alpha, stepMs);
      for (const part of parts) part.update(feed, alpha, stepMs);
      hud.update(nowMs);
      engine.beginFrame();
      scene.render();
      engine.endFrame();

      if (perf !== null && !reported) {
        perf.frame(nowMs, performance.now() - startMs);
        if (perf.done) {
          reported = true;
          console.info(describeDrawnScene(feed, options.healthBars));
          void report(perf, nextPage);
        }
      }
      requestAnimationFrame(frame);
    } catch (error) {
      fail(error);
    }
  };

  setStatus('RUNNING');
  requestAnimationFrame(frame);
}

/**
 * Stores the result; uploads it only when the timing is valid, so results/ holds no throttled runs. In a chain
 * (nextPage is not null), a valid run opens the next page and a run that was hidden starts again.
 */
async function report(perf: PerfMeter, nextPage: string | null): Promise<void> {
  const result = perf.result();
  window.__benchResult = result;
  const invalid = perf.invalidReason();
  if (invalid !== null) {
    if (nextPage !== null && invalid.kind === 'hidden') {
      setStatus('RUNNING', `${invalid.message}: this run starts again, keep the window on screen`);
      setTimeout(() => location.reload(), REPEAT_DELAY_MS);
      return;
    }
    setStatus('ERROR', `invalid timing, not uploaded: ${invalid.message}`);
    return;
  }
  try {
    await postReport(REPORT_NAME, result);
    setStatus('DONE');
    if (nextPage !== null) location.assign(nextPage);
  } catch (error) {
    fail(error);
  }
}

function fail(error: unknown): void {
  console.error(error);
  setStatus('ERROR', errorMessage(error));
}

window.addEventListener('error', (event) => fail(event.error ?? event.message));
window.addEventListener('unhandledrejection', (event) => fail(event.reason));
main().catch(fail);
