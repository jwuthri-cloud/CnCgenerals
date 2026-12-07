// Shared types of the render benchmark. Contract: docs/spike/render-spec.md, section 4.
import type { Scene } from '@babylonjs/core/scene.js';
import type { Engine } from '@babylonjs/core/Engines/engine.js';
import type { ArcRotateCamera } from '@babylonjs/core/Cameras/arcRotateCamera.js';
import type { DirectionalLight } from '@babylonjs/core/Lights/directionalLight.js';
import type { CascadedShadowGenerator } from '@babylonjs/core/Lights/Shadows/cascadedShadowGenerator.js';

/** Map side in world units. 1 world unit = 1 map tile. */
export const MAP_SIZE = 256;

/** Unit kinds drawn by the spike. Index = UnitFeed.kind value. */
export const KIND_INFANTRY_RIFLE = 0;
export const KIND_INFANTRY_ROCKET = 1;
export const KIND_VEHICLE_SCOUT = 2;
export const KIND_VEHICLE_TANK = 3;
/** Drawn in the match only; the benchmark's mock feed has no harvesters. */
export const KIND_VEHICLE_HARVESTER = 4;
export const KIND_COUNT = 5;

export const UNIT_STATE_IDLE = 0;
export const UNIT_STATE_MOVING = 1;
export const UNIT_STATE_ATTACKING = 2;

/** Positions of all units at the two latest simulation ticks. The renderer interpolates. */
export type UnitFeed = {
  readonly capacity: number;
  /** Units 0..count-1 are alive. */
  count: number;
  readonly kind: Uint8Array;
  /** 0 or 1. */
  readonly owner: Uint8Array;
  /** One of the UNIT_STATE_* constants. */
  readonly state: Uint8Array;
  /** 0..255 = fraction of the maximum hit points. */
  readonly hp: Uint8Array;
  /** Position at the previous tick. */
  readonly prevX: Float32Array;
  readonly prevZ: Float32Array;
  /** Position at the latest tick. */
  readonly x: Float32Array;
  readonly z: Float32Array;
  /** Radians around Y: hull or body. 0 points to +X, PI/2 to +Z (the simulation's convention). */
  readonly facing: Float32Array;
  /** Radians around Y in the same convention as facing, in world space (not relative to the hull): turret or weapon. */
  readonly aim: Float32Array;
  /** Advances the feed by wall-clock time and returns alpha in [0,1] between the previous and the latest tick. */
  update(nowMs: number): number;
};

export type BenchOptions = {
  /** Total units. Default 500. */
  units: number;
  /** Share of infantry, 0..1. Default 0.4. */
  infantryShare: number;
  shadows: boolean;
  bloom: boolean;
  /** Number of particle systems. Default 20. */
  particles: number;
  fog: boolean;
  healthBars: boolean;
  /** Cap on the device pixel ratio. Default 2. */
  maxDpr: number;
  /** true = automatic camera path and timed measurement. */
  bench: boolean;
  /** Measurement length in seconds. Default 30. */
  seconds: number;
  seed: number;
  /**
   * true = vehicle and infantry kinds that have a model in the match's table (src/render/match/unit-models.ts) are drawn by it.
   * Default false: the gate scene keeps the built-in shapes, so its numbers stay comparable.
   */
  models: boolean;
};

export type RenderContext = {
  readonly engine: Engine;
  readonly scene: Scene;
  readonly camera: ArcRotateCamera;
  readonly sun: DirectionalLight;
  /** null when shadows are switched off. */
  readonly shadows: CascadedShadowGenerator | null;
  readonly options: BenchOptions;
  /** Terrain height at a map position, in world units. */
  heightAt(x: number, z: number): number;
};

/** Every drawable part follows this shape. */
export type RenderPart = {
  /** Called once per rendered frame before scene.render(). alpha is the factor returned by UnitFeed.update. */
  update(feed: UnitFeed, alpha: number, dtMs: number): void;
  dispose(): void;
};

export type PerfStats = { p50: number; p95: number; p99: number; max: number; mean: number };

export type PerfResult = {
  options: BenchOptions;
  frames: number;
  /** requestAnimationFrame deltas. */
  frameMs: PerfStats;
  /** CPU time of the whole frame callback. */
  cpuMs: PerfStats;
  /**
   * GPU time per frame from the timer-query extension; null when the browser has no such extension or it
   * returned no sample. Not every frame gets a sample.
   */
  gpuMs: PerfStats | null;
  /** Frames with a delta above 16.7 ms. */
  over16: number;
  /** Frames with a delta above 33.4 ms. */
  over33: number;
  drawCalls: number;
  activeParticles: number;
  canvas: [number, number];
  devicePixelRatio: number;
  effectiveDpr: number;
  /** WebGL renderer string. */
  renderer: string;
  userAgent: string;
  /** document.hidden at the end of the measurement. */
  hidden: boolean;
};
