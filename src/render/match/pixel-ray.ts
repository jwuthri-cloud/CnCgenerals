// Rays and projections between client pixels (as in PointerEvent.clientX) and the world, from the camera matrices
// and the canvas rectangle. Shared by the screen mapper and the match camera.
import { Matrix, Vector3 } from '@babylonjs/core/Maths/math.vector.js';
import type { RenderContext } from '../types.ts';

export type Ray = { origin: [number, number, number]; direction: [number, number, number] };

export type PixelRays = {
  /** The canvas rectangle in client pixels; re-read when the engine resizes. */
  canvasRect(): DOMRect;
  /** The ray of a client pixel from the camera, written into `out` (direction not normalised). */
  cast(clientX: number, clientY: number, out: Ray): Ray;
  /** The client pixel of a world point, or null when the point is behind the camera. */
  project(x: number, y: number, z: number): { x: number; y: number } | null;
};

export function createPixelRays(ctx: RenderContext): PixelRays {
  const canvas = ctx.engine.getRenderingCanvas();
  if (canvas === null) throw new Error('pixel rays: the engine has no rendering canvas');
  // The canvas fills the window; its rectangle changes only on a resize, which also resizes the engine.
  let rect = canvas.getBoundingClientRect();
  ctx.engine.onResizeObservable.add(() => {
    rect = canvas.getBoundingClientRect();
  });
  const viewProjection = new Matrix();
  const inverse = new Matrix();
  const point = new Vector3();

  function updateViewProjection(): void {
    ctx.camera.getViewMatrix().multiplyToRef(ctx.camera.getProjectionMatrix(), viewProjection);
  }

  return {
    canvasRect: () => rect,
    cast(clientX: number, clientY: number, out: Ray): Ray {
      if (!Number.isFinite(clientX) || !Number.isFinite(clientY)) throw new Error(`pixel rays: invalid pixel (${clientX}, ${clientY})`);
      updateViewProjection();
      viewProjection.invertToRef(inverse);
      const ndcX = ((clientX - rect.left) / rect.width) * 2 - 1;
      const ndcY = 1 - ((clientY - rect.top) / rect.height) * 2;
      // NDC depth 1 is the far plane (the near plane with a reversed depth buffer): in front of the camera either way.
      Vector3.TransformCoordinatesFromFloatsToRef(ndcX, ndcY, 1, inverse, point);
      // getViewMatrix (above) moves an arc-rotate camera's position to match its target, angles and radius.
      const eye = ctx.camera.position;
      out.origin[0] = eye.x;
      out.origin[1] = eye.y;
      out.origin[2] = eye.z;
      out.direction[0] = point.x - eye.x;
      out.direction[1] = point.y - eye.y;
      out.direction[2] = point.z - eye.z;
      return out;
    },
    project(x: number, y: number, z: number): { x: number; y: number } | null {
      updateViewProjection();
      const m = viewProjection.m;
      const clipW = x * m[3] + y * m[7] + z * m[11] + m[15];
      if (clipW <= 0) return null;
      const ndcX = (x * m[0] + y * m[4] + z * m[8] + m[12]) / clipW;
      const ndcY = (x * m[1] + y * m[5] + z * m[9] + m[13]) / clipW;
      return { x: rect.left + (ndcX * 0.5 + 0.5) * rect.width, y: rect.top + (0.5 - ndcY * 0.5) * rect.height };
    },
  };
}
