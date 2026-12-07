// Engine, scene, camera, lights, cascaded shadows and post-processing. Contract: docs/spike/render-spec.md, sections 4 and 5.
import { Engine } from '@babylonjs/core/Engines/engine.js';
import { Scene } from '@babylonjs/core/scene.js';
import { ArcRotateCamera } from '@babylonjs/core/Cameras/arcRotateCamera.js';
import { HemisphericLight } from '@babylonjs/core/Lights/hemisphericLight.js';
import { DirectionalLight } from '@babylonjs/core/Lights/directionalLight.js';
import { ShadowGenerator } from '@babylonjs/core/Lights/Shadows/shadowGenerator.js';
import { CascadedShadowGenerator } from '@babylonjs/core/Lights/Shadows/cascadedShadowGenerator.js';
import '@babylonjs/core/Lights/Shadows/shadowGeneratorSceneComponent.js';
import { DefaultRenderingPipeline } from '@babylonjs/core/PostProcesses/RenderPipeline/Pipelines/defaultRenderingPipeline.js';
import '@babylonjs/core/PostProcesses/RenderPipeline/postProcessRenderPipelineManagerSceneComponent.js';
import { ImageProcessingConfiguration } from '@babylonjs/core/Materials/imageProcessingConfiguration.js';
import { Color3, Color4 } from '@babylonjs/core/Maths/math.color.js';
import { Vector3 } from '@babylonjs/core/Maths/math.vector.js';
import { MAP_SIZE } from './types.ts';
import type { BenchOptions, RenderContext } from './types.ts';

const SKY_COLOR = new Color4(0.55, 0.66, 0.78, 1);

/** Camera elevation: the view looks down at about 50 degrees, so the polar angle from +Y is 40 degrees. */
const CAMERA_BETA = (40 * Math.PI) / 180;
const CAMERA_START_RADIUS = 110;
const CAMERA_FOV = 0.8;
const CAMERA_NEAR = 1;
const CAMERA_FAR = 800;

/**
 * Warm sun from behind and to the left of the default camera (which sits at -Z and looks towards +Z), about 41
 * degrees above the horizon: the camera-facing sides of units are lit, and shadows fall to the right and away
 * from the viewer.
 */
const SUN_DIRECTION = new Vector3(0.5, -0.65, 0.55).normalize();

const SHADOW_MAP_SIZE = 2048;
const SHADOW_CASCADES = 4;
/**
 * The cascades cover only the view depths where ground can be seen, as multiples of the camera radius. With the
 * camera's 40-degree polar angle and 0.8 rad vertical field of view, flat ground spans view depths of about
 * 0.74 to 1.55 x radius; the margins cover hills and units standing on them.
 */
const SHADOW_NEAR_PER_RADIUS = 0.55;
const SHADOW_FAR_PER_RADIUS = 1.8;

/**
 * Creates the engine, scene, camera, lights, shadows and post-processing.
 *
 * The returned `heightAt` throws: the terrain owns the heights. Build the full context with
 * `{ ...base, heightAt: createTerrain(base).heightAt }` before creating the other parts.
 */
export function createRenderContext(canvas: HTMLCanvasElement, options: BenchOptions): RenderContext {
  const engine = new Engine(canvas, false, { powerPreference: 'high-performance' }, false);
  if (engine.webGLVersion < 2) throw new Error('createRenderContext: WebGL2 is required');
  applyPixelRatio(engine, options.maxDpr);
  watchResize(engine, options.maxDpr);

  const scene = new Scene(engine);
  scene.clearColor = SKY_COLOR;
  // Selection uses screen-space boxes, not picking, so pointer moves need no ray casts.
  scene.skipPointerMovePicking = true;

  const camera = createCamera(scene);
  const sun = createLights(scene);
  const shadows = options.shadows ? createShadows(scene, camera, sun) : null;
  createPipeline(scene, camera, options.bloom);

  return {
    engine,
    scene,
    camera,
    sun,
    shadows,
    options,
    heightAt(): number {
      throw new Error('heightAt: the base context has no terrain; use { ...ctx, heightAt: createTerrain(ctx).heightAt }');
    },
  };
}

/** Effective device pixel ratio = min(devicePixelRatio, maxDpr), applied as a hardware scaling level (this also resizes). */
function applyPixelRatio(engine: Engine, maxDpr: number): void {
  engine.setHardwareScalingLevel(1 / Math.min(window.devicePixelRatio, maxDpr));
}

/**
 * Re-applies the pixel ratio when the canvas size or devicePixelRatio changes. A page zoom fires 'resize'; moving
 * the window to a screen with another devicePixelRatio may not, so a media query on the current ratio is watched
 * too, and re-armed with the new ratio after each change.
 */
function watchResize(engine: Engine, maxDpr: number): void {
  const onResize = (): void => applyPixelRatio(engine, maxDpr);
  let ratioQuery: MediaQueryList | null = null;
  const watchRatio = (): void => {
    ratioQuery?.removeEventListener('change', onRatioChange);
    ratioQuery = window.matchMedia(`(resolution: ${window.devicePixelRatio}dppx)`);
    ratioQuery.addEventListener('change', onRatioChange);
  };
  const onRatioChange = (): void => {
    applyPixelRatio(engine, maxDpr);
    watchRatio();
  };
  window.addEventListener('resize', onResize);
  watchRatio();
  engine.onDisposeObservable.addOnce(() => {
    window.removeEventListener('resize', onResize);
    ratioQuery?.removeEventListener('change', onRatioChange);
  });
}

function createCamera(scene: Scene): ArcRotateCamera {
  const center = new Vector3(MAP_SIZE / 2, 0, MAP_SIZE / 2);
  const camera = new ArcRotateCamera('camera', -Math.PI / 2, CAMERA_BETA, CAMERA_START_RADIUS, center, scene);
  camera.fov = CAMERA_FOV;
  camera.minZ = CAMERA_NEAR;
  camera.maxZ = CAMERA_FAR;
  return camera;
}

function createLights(scene: Scene): DirectionalLight {
  const ambient = new HemisphericLight('ambient', Vector3.Up(), scene);
  ambient.intensity = 0.6;
  ambient.diffuse = new Color3(0.62, 0.72, 0.9);
  ambient.groundColor = new Color3(0.3, 0.28, 0.26);
  ambient.specular = Color3.Black();

  const sun = new DirectionalLight('sun', SUN_DIRECTION, scene);
  sun.intensity = 1.3;
  sun.diffuse = new Color3(1, 0.9, 0.74);
  sun.specular = new Color3(0.35, 0.32, 0.27);
  return sun;
}

function createShadows(scene: Scene, camera: ArcRotateCamera, sun: DirectionalLight): CascadedShadowGenerator {
  const shadows = new CascadedShadowGenerator(SHADOW_MAP_SIZE, sun);
  shadows.numCascades = SHADOW_CASCADES;
  shadows.stabilizeCascades = true;
  shadows.usePercentageCloserFiltering = true;
  shadows.filteringQuality = ShadowGenerator.QUALITY_MEDIUM;
  // Every cascade draws every caster, so no cascade may cover depths without visible ground. The range follows
  // the zoom; setMinMaxDistance (fractions of the camera's near..far range) only marks the splits for a
  // recompute, while changing shadowMaxZ would also mark every mesh's lighting dirty.
  scene.onBeforeRenderObservable.add(() => {
    const depthRange = camera.maxZ - camera.minZ;
    shadows.setMinMaxDistance(
      (SHADOW_NEAR_PER_RADIUS * camera.radius - camera.minZ) / depthRange,
      (SHADOW_FAR_PER_RADIUS * camera.radius - camera.minZ) / depthRange,
    );
  });
  shadows.lambda = 0.8;
  shadows.cascadeBlendPercentage = 0.08;
  shadows.depthClamp = true;
  shadows.bias = 0.004;
  shadows.normalBias = 0.01;
  // Soft, not black: the cool ambient light keeps shaded areas readable.
  shadows.darkness = 0.3;
  return shadows;
}

function createPipeline(scene: Scene, camera: ArcRotateCamera, bloom: boolean): void {
  const pipeline = new DefaultRenderingPipeline('post', true, scene, [camera]);
  pipeline.fxaaEnabled = true;
  pipeline.bloomEnabled = bloom;
  pipeline.bloomThreshold = 0.85;
  pipeline.bloomWeight = 0.35;
  pipeline.bloomKernel = 48;
  pipeline.bloomScale = 0.5;
  pipeline.imageProcessingEnabled = true;
  pipeline.imageProcessing.toneMappingEnabled = true;
  pipeline.imageProcessing.toneMappingType = ImageProcessingConfiguration.TONEMAPPING_ACES;
  pipeline.imageProcessing.exposure = 1.1;
  pipeline.imageProcessing.contrast = 1.1;
}
