// Camera-facing flat quads in one draw call, for the bars over structures. Drawn like the unit health bars
// (src/render/overlay/health-bars.ts): unlit, in rendering group 1, so they stay readable over the models.
import type { Mesh } from '@babylonjs/core/Meshes/mesh.js';
import { CreatePlane } from '@babylonjs/core/Meshes/Builders/planeBuilder.js';
import { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import { Color3 } from '@babylonjs/core/Maths/math.color.js';
import '@babylonjs/core/Meshes/thinInstanceMesh.js';
import type { RenderContext } from '../types.ts';
import { setInstanceCount } from '../units/instancing.ts';

const MATRIX_STRIDE = 16;
const COLOR_STRIDE = 4;
const BAR_RENDERING_GROUP = 1;

export type BarQuads = {
  /** Starts a frame: reads the camera axes and forgets the quads of the last frame. */
  begin(): void;
  /** Adds a quad centred on (x, y, z); `shift` moves it along the screen's right axis. Throws past the capacity. */
  add(x: number, y: number, z: number, shift: number, width: number, height: number, r: number, g: number, b: number): void;
  /** Draws the quads added since begin(). */
  finish(): void;
  dispose(): void;
};

export function createBarQuads(ctx: RenderContext, name: string, capacity: number): BarQuads {
  const material = new StandardMaterial(name, ctx.scene);
  material.disableLighting = true;
  material.emissiveColor = Color3.White();
  material.backFaceCulling = false;
  material.disableDepthWrite = true;

  const mesh: Mesh = CreatePlane(name, { size: 1 }, ctx.scene);
  mesh.material = material;
  mesh.isPickable = false;
  mesh.renderingGroupId = BAR_RENDERING_GROUP;
  mesh.doNotSyncBoundingInfo = true;
  mesh.alwaysSelectAsActiveMesh = true;
  const matrices = new Float32Array(capacity * MATRIX_STRIDE);
  const colors = new Float32Array(capacity * COLOR_STRIDE);
  mesh.thinInstanceSetBuffer('matrix', matrices, MATRIX_STRIDE, false);
  mesh.thinInstanceSetBuffer('color', colors, COLOR_STRIDE, false);
  mesh.thinInstanceCount = 0;
  // A mesh with zero thin instances would be drawn as a plain quad.
  mesh.isVisible = false;

  // Camera axes in world space: the columns of the view matrix.
  const right = [0, 0, 0];
  const up = [0, 0, 0];
  const forward = [0, 0, 0];
  let count = 0;
  let colorsChanged = false;

  return {
    begin(): void {
      const view = ctx.camera.getViewMatrix().m;
      right[0] = view[0]; right[1] = view[4]; right[2] = view[8];
      up[0] = view[1]; up[1] = view[5]; up[2] = view[9];
      forward[0] = view[2]; forward[1] = view[6]; forward[2] = view[10];
      count = 0;
    },
    add(x, y, z, shift, width, height, r, g, b): void {
      if (count >= capacity) throw new Error(`${name}: more than ${capacity} bars`);
      const m = count * MATRIX_STRIDE;
      for (let axis = 0; axis < 3; axis++) {
        matrices[m + axis] = right[axis] * width;
        matrices[m + 4 + axis] = up[axis] * height;
        matrices[m + 8 + axis] = forward[axis];
      }
      matrices[m + 3] = 0;
      matrices[m + 7] = 0;
      matrices[m + 11] = 0;
      matrices[m + 12] = x + right[0] * shift;
      matrices[m + 13] = y + right[1] * shift;
      matrices[m + 14] = z + right[2] * shift;
      matrices[m + 15] = 1;
      const c = count * COLOR_STRIDE;
      // Compare at float32 precision, the precision the buffer stores.
      const red = Math.fround(r);
      const green = Math.fround(g);
      const blue = Math.fround(b);
      if (colors[c] !== red || colors[c + 1] !== green || colors[c + 2] !== blue || colors[c + 3] !== 1) {
        colors[c] = red;
        colors[c + 1] = green;
        colors[c + 2] = blue;
        colors[c + 3] = 1;
        colorsChanged = true;
      }
      count++;
    },
    finish(): void {
      setInstanceCount(mesh, count);
      if (count === 0) return;
      mesh.thinInstanceBufferUpdated('matrix');
      if (colorsChanged) {
        mesh.thinInstanceBufferUpdated('color');
        colorsChanged = false;
      }
    },
    dispose(): void {
      mesh.dispose();
      material.dispose();
    },
  };
}
