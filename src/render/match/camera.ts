// Camera of the match (contract: docs/spike/play-spec.md, section 11 "Camera"): the context's ArcRotateCamera with
// a fixed direction from the -z side towards +z (no rotation), pan input scaled by the zoom, a radius from 18 to 95,
// and a target that stays at least 4 tiles inside the map and follows the ground height.
import type { CameraControl, GroundPoint, ScreenMapper } from '../../play/types.ts';
import type { RenderContext } from '../types.ts';
import { createPixelRays, type Ray } from './pixel-ray.ts';

/** The camera sits on the -z side: +x is right and +z is up on the screen. */
const FIXED_ALPHA = -Math.PI / 2;
const MIN_RADIUS = 18;
const MAX_RADIUS = 95;
const START_RADIUS = 45;
const EDGE_MARGIN = 4;
/** World units per second per unit of radius at full pan input: the screen moves at the same rate at any zoom. */
const PAN_SPEED_PER_RADIUS = 0.9;
/** Wheel pixels of one notch of a mouse wheel (Chrome sends 100 per notch). */
export const WHEEL_TICK_PIXELS = 100;
/** Wheel ticks from the start radius to the closest one: one tick changes the radius by about 12 to 14%. */
const TICKS_START_TO_CLOSEST = 7;
const ZOOM_PER_WHEEL_PIXEL = Math.log(START_RADIUS / MIN_RADIUS) / (TICKS_START_TO_CLOSEST * WHEEL_TICK_PIXELS);
/** How far a ray that points above the horizon is followed before it is clamped to the map. */
const HORIZON_DISTANCE = 10_000;

export function createMatchCamera(ctx: RenderContext, map: { width: number; height: number }, mapper: ScreenMapper): CameraControl {
  if (map.width < 2 * EDGE_MARGIN || map.height < 2 * EDGE_MARGIN) {
    throw new Error(`createMatchCamera: the map (${map.width} x ${map.height}) is smaller than twice the edge margin of ${EDGE_MARGIN} tiles`);
  }
  const camera = ctx.camera;
  const rays = createPixelRays(ctx);
  const ray: Ray = { origin: [0, 0, 0], direction: [0, 0, 0] };
  const target: GroundPoint = { x: map.width / 2, z: map.height / 2 };
  const corners: GroundPoint[] = [0, 1, 2, 3].map(() => ({ x: 0, z: 0 }));
  let panAcross = 0;
  let panAhead = 0;
  let wheelPixels = 0;

  camera.alpha = FIXED_ALPHA;
  camera.radius = START_RADIUS;
  moveTarget(target.x, target.z);

  function moveTarget(x: number, z: number): void {
    target.x = Math.min(map.width - EDGE_MARGIN, Math.max(EDGE_MARGIN, x));
    target.z = Math.min(map.height - EDGE_MARGIN, Math.max(EDGE_MARGIN, z));
    camera.target.copyFromFloats(target.x, mapper.heightAt(target.x, target.z), target.z);
  }

  /** The ground point under a client pixel; a miss gives the map-edge point nearest to where the ray meets the target's level. */
  function cornerPoint(clientX: number, clientY: number, out: GroundPoint): void {
    const hit = mapper.groundAt(clientX, clientY);
    if (hit !== null) {
      out.x = hit.x;
      out.z = hit.z;
      return;
    }
    rays.cast(clientX, clientY, ray);
    const [ox, oy, oz] = ray.origin;
    const [dx, dy, dz] = ray.direction;
    const level = camera.target.y;
    // Down to the target's level, or along the horizontal direction when the ray does not go down.
    const distance = dy < 0 ? (level - oy) / dy : HORIZON_DISTANCE / Math.max(Math.hypot(dx, dz), Number.EPSILON);
    out.x = Math.min(map.width, Math.max(0, ox + dx * distance));
    out.z = Math.min(map.height, Math.max(0, oz + dz * distance));
  }

  return {
    setPan(across: number, ahead: number): void {
      if (!(Math.abs(across) <= 1) || !(Math.abs(ahead) <= 1)) throw new Error(`camera: pan input must be in [-1, 1], got (${across}, ${ahead})`);
      panAcross = across;
      panAhead = ahead;
    },
    zoom(pixels: number): void {
      wheelPixels += wheelEventPixels(pixels);
    },
    lookAt(x: number, z: number): void {
      if (!Number.isFinite(x) || !Number.isFinite(z)) throw new Error(`camera: invalid point (${x}, ${z})`);
      moveTarget(x, z);
    },
    target,
    /** The array and its points are reused: each call overwrites the values of the last one. */
    viewCorners(): readonly GroundPoint[] {
      const rect = rays.canvasRect();
      cornerPoint(rect.left, rect.top, corners[0]);
      cornerPoint(rect.right, rect.top, corners[1]);
      cornerPoint(rect.right, rect.bottom, corners[2]);
      cornerPoint(rect.left, rect.bottom, corners[3]);
      return corners;
    },
    update(dtMs: number): void {
      camera.alpha = FIXED_ALPHA;
      camera.radius = zoomedRadius(camera.radius, wheelPixels);
      wheelPixels = 0;
      const step = (PAN_SPEED_PER_RADIUS * camera.radius * dtMs) / 1000;
      moveTarget(target.x + panAcross * step, target.z + panAhead * step);
    },
  };
}

/**
 * The wheel pixels of one event, at most one tick either way. Some browsers send a fast notch, or
 * several notches, as one large event (300 pixels and more); one event then still zooms one step.
 * A touchpad sends many small events, which add up as they come.
 */
export function wheelEventPixels(pixels: number): number {
  if (!Number.isFinite(pixels)) throw new Error(`camera: invalid zoom ${pixels}`);
  return Math.min(WHEEL_TICK_PIXELS, Math.max(-WHEEL_TICK_PIXELS, pixels));
}

/** The radius after `wheelPixels` of zoom (positive = away from the ground), kept from 18 to 95. */
export function zoomedRadius(radius: number, wheelPixels: number): number {
  return Math.min(MAX_RADIUS, Math.max(MIN_RADIUS, radius * Math.exp(wheelPixels * ZOOM_PER_WHEEL_PIXEL)));
}
