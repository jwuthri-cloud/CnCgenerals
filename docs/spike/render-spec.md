# Spike: render benchmark specification

Status: contract for the spike (2026-12-07). Scope: one benchmark page that draws a battle-sized scene in the target look and measures frame time. It is not the game client.

## 1. Gate

| Gate | Pass | Fail |
|---|---|---|
| 500 units (300 vehicles, 200 animated infantry), terrain, cascaded shadows, bloom, 20 particle systems, fog-of-war mask at 10 Hz, 500 health bars | p95 frame time 16.7 ms or less in Chrome at native resolution | p95 above 25 ms after one optimisation round |
| Same scene with 4x CPU throttling | p95 33 ms or less | |
| Stretch: 1,000 units | reported, no gate | |

## 2. Look

Clean stylized 3D, readable from a high camera:

- Chunky proportions, simple shapes, flat painted surfaces. No photo-real detail.
- Strong team colours on large surfaces (player 0 blue `#2f6fe4`, player 1 red `#d8433a`), neutral dark parts for tracks, wheels and barrels.
- Warm sunlight with soft shadows, a cool ambient light, mild bloom on bright effects, filmic tone mapping.
- Terrain in a few clear colour bands (sand, grass, dirt, rock) that blend softly.

All models in the spike are built in code from simple shapes. No model files are loaded (when this contract was written, the spike had no model loader; see [asset-spec.md](asset-spec.md)).

## 3. Stack and rules

- Babylon.js `@babylonjs/core` 9.35.0, WebGL2 `Engine` (not WebGPU). Import by deep path, for example `import { Engine } from '@babylonjs/core/Engines/engine.js'`, and add the side-effect imports that a feature needs. The page resolves `@babylonjs/core/` through an import map to `/node_modules/@babylonjs/core/`. There is no bundler.
- Check every Babylon API you use against the type files in `node_modules/@babylonjs/core/**/*.d.ts`, and type-check with `node node_modules/typescript/bin/tsc --noEmit -p tsconfig.render.json`.
- TypeScript is erasable-only (no `enum`, `namespace`, parameter properties, decorators). Relative imports end in `.ts`.
- No other packages. No network requests except the page's own files and `POST /report`.
- World units: 1 unit = 1 map tile. The map is 256 x 256. Y is up. The simulation's `(x, y)` on the map is the renderer's `(x, z)`.
- The renderer never changes simulation state. It reads a unit feed.

## 4. Module contract

All shared types live in `src/render/types.ts` (written by the scene builder first; the other builders code against this section).

```ts
import type { Scene } from '@babylonjs/core/scene.js';
import type { Engine } from '@babylonjs/core/Engines/engine.js';
import type { ArcRotateCamera } from '@babylonjs/core/Cameras/arcRotateCamera.js';
import type { DirectionalLight } from '@babylonjs/core/Lights/directionalLight.js';
import type { CascadedShadowGenerator } from '@babylonjs/core/Lights/Shadows/cascadedShadowGenerator.js';

export const MAP_SIZE = 256;

/** Unit kinds drawn by the spike. Index = UnitFeed.kind value. */
export const KIND_INFANTRY_RIFLE = 0;
export const KIND_INFANTRY_ROCKET = 1;
export const KIND_VEHICLE_SCOUT = 2;
export const KIND_VEHICLE_TANK = 3;
export const KIND_COUNT = 4;

export const UNIT_STATE_IDLE = 0;
export const UNIT_STATE_MOVING = 1;
export const UNIT_STATE_ATTACKING = 2;

/** Positions of all units at the two latest simulation ticks. The renderer interpolates. */
export type UnitFeed = {
  readonly capacity: number;
  count: number;                    // units 0..count-1 are alive
  readonly kind: Uint8Array;
  readonly owner: Uint8Array;       // 0 or 1
  readonly state: Uint8Array;       // UNIT_STATE_*
  readonly hp: Uint8Array;          // 0..255 = fraction of max hit points
  readonly prevX: Float32Array;     // position at the previous tick
  readonly prevZ: Float32Array;
  readonly x: Float32Array;         // position at the latest tick
  readonly z: Float32Array;
  readonly facing: Float32Array;    // radians around Y, hull or body
  readonly aim: Float32Array;       // radians around Y, turret or weapon
  /** Advances the feed by wall-clock time and returns alpha in [0,1] between prev and latest tick. */
  update(nowMs: number): number;
};

export type RenderContext = {
  readonly engine: Engine;
  readonly scene: Scene;
  readonly camera: ArcRotateCamera;
  readonly sun: DirectionalLight;
  readonly shadows: CascadedShadowGenerator | null;   // null when shadows are switched off
  readonly options: BenchOptions;
  /** Terrain height at a map position, in world units. */
  heightAt(x: number, z: number): number;
};

export type BenchOptions = {
  units: number;          // total units, default 500
  infantryShare: number;  // 0..1, default 0.4
  shadows: boolean;       // default true
  bloom: boolean;         // default true
  particles: number;      // particle systems, default 20
  fog: boolean;           // default true
  healthBars: boolean;    // default true
  maxDpr: number;         // device pixel ratio cap, default 2
  bench: boolean;         // true = automatic camera path and timed measurement
  seconds: number;        // measurement length, default 30
  seed: number;           // default 1
};

/** Every drawable part follows this shape. */
export type RenderPart = {
  /** Called once per rendered frame before scene.render(). alpha is the interpolation factor from UnitFeed.update. */
  update(feed: UnitFeed, alpha: number, dtMs: number): void;
  dispose(): void;
};
```

| File | Owner | Exports |
|---|---|---|
| `src/render/types.ts` | scene | the types above |
| `src/render/options.ts` | scene | `readOptions(search: string): BenchOptions` (query string to options, strict: unknown keys are errors) |
| `src/render/scene.ts` | scene | `createRenderContext(canvas: HTMLCanvasElement, options: BenchOptions): RenderContext` (engine, scene, camera, lights, cascaded shadows, post-processing pipeline) |
| `src/render/terrain.ts` | scene | `createTerrain(ctx: Omit<RenderContext, 'heightAt'>): { heightAt(x: number, z: number): number; setFogTexture(texture: BaseTexture | null): void; dispose(): void }` |
| `src/render/camera-rig.ts` | scene | `createCameraRig(ctx: RenderContext): { update(dtMs: number): void }` (keys WASD or arrows to pan, Q and E to rotate, wheel to zoom; with `options.bench` an automatic path over the battle) |
| `src/render/perf.ts` | scene | `createPerfMeter(ctx: RenderContext): { frame(frameStartMs: number, cpuMs: number): void; readonly done: boolean; result(): PerfResult }` |
| `src/render/units/vehicles.ts` | units | `createVehicles(ctx: RenderContext, feed: UnitFeed): RenderPart` |
| `src/render/units/infantry.ts` | units | `createInfantry(ctx: RenderContext, feed: UnitFeed): Promise<RenderPart>` (baking is asynchronous) |
| `src/render/fx/particles.ts` | effects | `createBattleParticles(ctx: RenderContext, feed: UnitFeed): RenderPart` |
| `src/render/fx/fog.ts` | effects | `createFogOfWar(ctx: RenderContext, feed: UnitFeed, viewer: number): RenderPart & { readonly texture: BaseTexture; isVisible(x: number, z: number): boolean }` |
| `src/render/overlay/health-bars.ts` | effects | `createHealthBars(ctx: RenderContext, feed: UnitFeed): RenderPart` |
| `src/render/overlay/selection.ts` | effects | `createSelection(ctx: RenderContext, feed: UnitFeed, overlay: HTMLElement): RenderPart & { readonly selected: ReadonlySet<number> }` |
| `src/render/feed/mock-feed.ts` | feed | `createMockFeed(options: BenchOptions): UnitFeed` |
| `src/render/hud.ts` | feed | `createHud(root: HTMLElement, feed: UnitFeed): { update(nowMs: number): void }` (top bar, bottom command bar, minimap canvas at 10 Hz; plain HTML and CSS) |
| `src/web/render-page.ts`, `public/render.html` | integrator | wires everything, runs the loop, shows status, posts the result |

## 5. Parts

**Scene.** WebGL2 engine with `powerPreference: 'high-performance'`, hardware scaling so that the effective device pixel ratio is `min(devicePixelRatio, maxDpr)`. Perspective `ArcRotateCamera` looking down at about 50 degrees. Hemispheric ambient light plus a directional sun. `CascadedShadowGenerator`, 4 cascades, 2048 map, soft filtering, stable cascades. `DefaultRenderingPipeline` with bloom, ACES tone mapping and FXAA.

**Terrain.** A 256 x 256 ground mesh with heights from seeded value noise (gentle hills, flat battle area in the middle). Colours baked once on the CPU into one texture from height and slope. The material receives shadows. Fog of war darkens the terrain through `setFogTexture` (for example as a light map that multiplies the final colour).

**Vehicles.** Kinds 2 and 3. Each kind is built from simple shapes and split into team-coloured parts and neutral parts, hull and turret, drawn as thin instances: one draw call per part mesh for all units of that kind. The hull follows the terrain height and `facing`; the turret follows `aim`. Team colour per instance. All parts cast shadows. Dead or out-of-range slots are not drawn.

**Infantry.** Kinds 0 and 1. A low-poly soldier built in code with a skeleton and three clips (idle, walk, fire), baked to a vertex-animation texture with `VertexAnimationBaker`, played by `BakedVertexAnimationManager`, drawn as thin instances with per-instance animation settings (clip by `state`, a per-unit time offset) and team colour. Infantry casts animated shadows; verify that the shadow pass uses the baked animation.

**Particles.** `options.particles` GPU particle systems (explosions and smoke) with a texture made in code, placed where units are attacking, moved a few times per second.

**Fog of war.** A 128 x 128 single-channel mask for player `viewer`: each friendly unit reveals a disc. Recomputed on the CPU and uploaded at 10 Hz. `isVisible` lets the unit parts hide enemies outside vision.

**Health bars.** One thin-instance quad per visible damaged unit, camera-facing, width by `hp`, colour from green to red, unlit, no shadows. With `bench=1` every live unit gets a bar, damaged or not, so the gate scene has one bar per unit.

**Selection.** Drag a box with the left mouse button on the overlay element; on release, select the units of player 0 whose screen position is inside; draw flat rings under selected units as thin instances.

**Mock feed.** Deterministic from `seed` (own integer generator, no `Math.random`). Two armies start on opposite sides, advance, meet in the middle and mill around there in formation; some units are in the attacking state with their `aim` on an enemy; hit points vary. It ticks 30 times per second of wall-clock time and keeps the previous and latest positions.

**HUD.** HTML over the canvas: a top bar with mock money and power, a bottom command bar with a 3 x 4 button grid and a unit portrait box, and a 180 x 180 minimap canvas redrawn at 10 Hz.

## 6. Measurement (`perf.ts`, with `bench=1`)

1. Warm up for 5 seconds, then measure for `seconds`.
2. Per frame record the `requestAnimationFrame` delta and the CPU time of the whole frame callback (all part updates plus `scene.render()`).
3. Result:

```ts
export type PerfResult = {
  options: BenchOptions;
  frames: number;
  frameMs: { p50: number; p95: number; p99: number; max: number; mean: number };
  cpuMs: { p50: number; p95: number; p99: number; max: number; mean: number };
  gpuMs: { p50: number; p95: number; p99: number; max: number; mean: number } | null;  // timer query; null without the extension
  over16: number;            // frames with delta above 16.7 ms
  over33: number;            // frames with delta above 33.4 ms
  drawCalls: number;         // from Babylon instrumentation, last frame
  activeParticles: number;
  canvas: [number, number];
  devicePixelRatio: number;
  effectiveDpr: number;
  renderer: string;          // WebGL renderer string
  userAgent: string;
  hidden: boolean;           // document.hidden at the end
};
```

4. The page sets the element `#status` to `LOADING`, `RUNNING`, then `DONE` (or `ERROR` plus the message), stores the result in `window.__benchResult`, and POSTs it to `/report?name=render-bench`.
5. A run is valid only when the page stayed visible and `requestAnimationFrame` was not slowed down (at least 30 frames per second, median frame 50 ms or less). An invalid run is not uploaded.
6. `gpuMs` is a relative number for comparing configurations. With vertical sync it does not fall far below the frame interval, so the gate is decided by `frameMs`.
7. `next=<path on this site>` (only with `bench=1`): after a valid run the page opens that path; a run that was hidden starts again. The gate run (`/gate.html`, `src/web/gate-page.ts`) uses it to chain the gate scene at 500 and 1,000 units and four comparison runs (shadows off, bloom off, no particles, device pixel ratio 1).

Query string, for example: `/render.html?bench=1&units=500&seconds=30&shadows=1&bloom=1&particles=20&fog=1&healthBars=1&maxDpr=2&seed=1`.
