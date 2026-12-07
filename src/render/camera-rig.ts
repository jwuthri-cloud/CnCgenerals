// Camera control: manual keys and wheel, or a fixed automatic path for the benchmark.
// Contract: docs/spike/render-spec.md, section 4.
import { MAP_SIZE } from './types.ts';
import type { RenderContext } from './types.ts';

export type CameraRig = { update(dtMs: number): void };

const CENTER = MAP_SIZE / 2;
/** The camera target stays this far inside the map edge. */
const EDGE_MARGIN = 8;
const MIN_RADIUS = 25;
const MAX_RADIUS = 220;
/** Pan speed scales with the zoom so the screen moves at the same rate at any height. */
const PAN_SPEED_PER_RADIUS = 0.9;
const ROTATE_SPEED = 1.6;
const ZOOM_PER_WHEEL_PIXEL = 0.0012;
const WHEEL_LINE_PIXELS = 16;
const WHEEL_PAGE_PIXELS = 800;

// Automatic path: an orbit around the battle with slow drift and zoom; periods in seconds.
const PATH_ORBIT_PERIOD = 60;
const PATH_DRIFT_X = 30;
const PATH_DRIFT_X_PERIOD = 40;
const PATH_DRIFT_Z = 20;
const PATH_DRIFT_Z_PERIOD = 27;
const PATH_RADIUS = 100;
const PATH_RADIUS_SWING = 30;
const PATH_RADIUS_PERIOD = 23;

type ManualInput = {
  forward: boolean;
  back: boolean;
  left: boolean;
  right: boolean;
  rotateLeft: boolean;
  rotateRight: boolean;
  /** Wheel movement since the last update, in pixels; positive zooms out. */
  wheel: number;
};

export function createCameraRig(ctx: RenderContext): CameraRig {
  return ctx.options.bench ? createBenchPath(ctx) : createManualControls(ctx);
}

function createBenchPath(ctx: RenderContext): CameraRig {
  const camera = ctx.camera;
  const startAlpha = camera.alpha;
  let elapsedSeconds = 0;
  const update = (dtMs: number): void => {
    elapsedSeconds += dtMs / 1000;
    const t = elapsedSeconds * 2 * Math.PI;
    const x = CENTER + PATH_DRIFT_X * Math.sin(t / PATH_DRIFT_X_PERIOD);
    const z = CENTER + PATH_DRIFT_Z * Math.sin(t / PATH_DRIFT_Z_PERIOD);
    camera.target.copyFromFloats(x, ctx.heightAt(x, z), z);
    camera.alpha = startAlpha + t / PATH_ORBIT_PERIOD;
    camera.radius = PATH_RADIUS + PATH_RADIUS_SWING * Math.sin(t / PATH_RADIUS_PERIOD);
  };
  update(0);
  return { update };
}

function createManualControls(ctx: RenderContext): CameraRig {
  const camera = ctx.camera;
  const input = listenToInput(ctx);
  return {
    update(dtMs: number): void {
      const seconds = dtMs / 1000;
      const turn = Number(input.rotateLeft) - Number(input.rotateRight);
      camera.alpha += turn * ROTATE_SPEED * seconds;

      camera.radius = clamp(camera.radius * Math.exp(input.wheel * ZOOM_PER_WHEEL_PIXEL), MIN_RADIUS, MAX_RADIUS);
      input.wheel = 0;

      // Ground direction from the camera to its target, and its right-hand side (left-handed, Y up).
      const forwardX = -Math.cos(camera.alpha);
      const forwardZ = -Math.sin(camera.alpha);
      const ahead = Number(input.forward) - Number(input.back);
      const across = Number(input.right) - Number(input.left);
      const step = PAN_SPEED_PER_RADIUS * camera.radius * seconds;
      const target = camera.target;
      const x = clamp(target.x + (ahead * forwardX + across * forwardZ) * step, EDGE_MARGIN, MAP_SIZE - EDGE_MARGIN);
      const z = clamp(target.z + (ahead * forwardZ - across * forwardX) * step, EDGE_MARGIN, MAP_SIZE - EDGE_MARGIN);
      target.copyFromFloats(x, ctx.heightAt(x, z), z);
    },
  };
}

function listenToInput(ctx: RenderContext): ManualInput {
  const input: ManualInput = { forward: false, back: false, left: false, right: false, rotateLeft: false, rotateRight: false, wheel: 0 };
  const setKey = (code: string, down: boolean): boolean => {
    switch (code) {
      case 'KeyW': case 'ArrowUp': input.forward = down; return true;
      case 'KeyS': case 'ArrowDown': input.back = down; return true;
      case 'KeyA': case 'ArrowLeft': input.left = down; return true;
      case 'KeyD': case 'ArrowRight': input.right = down; return true;
      case 'KeyQ': input.rotateLeft = down; return true;
      case 'KeyE': input.rotateRight = down; return true;
      default: return false;
    }
  };
  const onKeyDown = (event: KeyboardEvent): void => {
    if (setKey(event.code, true)) event.preventDefault();
  };
  const onKeyUp = (event: KeyboardEvent): void => {
    setKey(event.code, false);
  };
  // Keys released while the window has no focus never send keyup.
  const onBlur = (): void => {
    input.forward = input.back = input.left = input.right = input.rotateLeft = input.rotateRight = false;
  };
  const onWheel = (event: WheelEvent): void => {
    event.preventDefault();
    input.wheel += event.deltaY * wheelUnitPixels(event.deltaMode);
  };

  // On the window, not the canvas: the HUD and the selection overlay lie on top of the canvas.
  window.addEventListener('keydown', onKeyDown);
  window.addEventListener('keyup', onKeyUp);
  window.addEventListener('blur', onBlur);
  window.addEventListener('wheel', onWheel, { passive: false });
  ctx.engine.onDisposeObservable.addOnce(() => {
    window.removeEventListener('keydown', onKeyDown);
    window.removeEventListener('keyup', onKeyUp);
    window.removeEventListener('blur', onBlur);
    window.removeEventListener('wheel', onWheel);
  });
  return input;
}

function wheelUnitPixels(deltaMode: number): number {
  if (deltaMode === WheelEvent.DOM_DELTA_LINE) return WHEEL_LINE_PIXELS;
  if (deltaMode === WheelEvent.DOM_DELTA_PAGE) return WHEEL_PAGE_PIXELS;
  return 1;
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}
