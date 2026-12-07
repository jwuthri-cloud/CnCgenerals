// Health bars: camera-facing thin-instance quads, all in one draw call. Each damaged unit gets two quads: a dark
// full-width backing, then the bar itself, whose width follows hit points and whose colour goes from green (full)
// through yellow to red. Instances are drawn in order, so the bar lies on top of its backing. In bench mode every
// live unit gets a bar, damaged or not: the gate scene counts one bar per unit (render-spec section 1).
import type { Scene } from '@babylonjs/core/scene.js';
import { CreatePlane } from '@babylonjs/core/Meshes/Builders/planeBuilder.js';
import { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import { Color3 } from '@babylonjs/core/Maths/math.color.js';
import '@babylonjs/core/Meshes/thinInstanceMesh.js';
import { setInstanceCount } from '../units/instancing.ts';
import {
  KIND_INFANTRY_RIFLE,
  KIND_INFANTRY_ROCKET,
  KIND_VEHICLE_SCOUT,
  KIND_VEHICLE_TANK,
  KIND_VEHICLE_HARVESTER,
  KIND_COUNT,
} from '../types.ts';
import type { RenderContext, RenderPart, UnitFeed } from '../types.ts';

const FULL_HP = 255;
const BAR_THICKNESS = 0.16;
/** The backing is this much wider and taller than the full bar, so it frames it. */
const BACKING_BORDER = 0.06;
const BACKING_GREY = 0.08;
const QUADS_PER_BAR = 2;
const MATRIX_STRIDE = 16;
const COLOR_STRIDE = 4;
/**
 * Rendering group 1 is drawn after group 0 (terrain and units) with a cleared depth buffer,
 * so bars stay readable above hills and other units.
 */
const HEALTH_BAR_RENDERING_GROUP = 1;

/** Full bar width and height above the ground, in world units, by unit kind. */
const BAR_WIDTH_BY_KIND = new Float32Array(KIND_COUNT);
const BAR_LIFT_BY_KIND = new Float32Array(KIND_COUNT);
BAR_WIDTH_BY_KIND[KIND_INFANTRY_RIFLE] = 0.9;
BAR_WIDTH_BY_KIND[KIND_INFANTRY_ROCKET] = 0.9;
BAR_WIDTH_BY_KIND[KIND_VEHICLE_SCOUT] = 1.5;
BAR_WIDTH_BY_KIND[KIND_VEHICLE_TANK] = 1.9;
BAR_WIDTH_BY_KIND[KIND_VEHICLE_HARVESTER] = 1.7;
BAR_LIFT_BY_KIND[KIND_INFANTRY_RIFLE] = 1.4;
BAR_LIFT_BY_KIND[KIND_INFANTRY_ROCKET] = 1.4;
BAR_LIFT_BY_KIND[KIND_VEHICLE_SCOUT] = 1.5;
BAR_LIFT_BY_KIND[KIND_VEHICLE_TANK] = 1.7;
BAR_LIFT_BY_KIND[KIND_VEHICLE_HARVESTER] = 1.6;

function createBarMaterial(scene: Scene): StandardMaterial {
  const material = new StandardMaterial('health-bars', scene);
  // Unlit: the output is emissive white times the instance colour.
  material.disableLighting = true;
  material.emissiveColor = Color3.White();
  material.backFaceCulling = false;
  material.disableDepthWrite = true;
  return material;
}

/** A unit shows a health bar when it is alive and damaged; with `always`, every live unit shows one. */
export function hasHealthBar(hp: number, always: boolean): boolean {
  return hp > 0 && (always || hp < FULL_HP);
}

/** Camera axes in world space, read from the view matrix once per frame. */
type Billboard = {
  rightX: number; rightY: number; rightZ: number;
  upX: number; upY: number; upZ: number;
  forwardX: number; forwardY: number; forwardZ: number;
};

export function createHealthBars(ctx: RenderContext, feed: UnitFeed): RenderPart {
  const barOnEveryUnit = ctx.options.bench;
  const material = createBarMaterial(ctx.scene);
  const mesh = CreatePlane('health-bars', { size: 1 }, ctx.scene);
  mesh.material = material;
  mesh.isPickable = false;
  mesh.renderingGroupId = HEALTH_BAR_RENDERING_GROUP;
  // Instances spread over the whole map: skip culling against the template quad's bounds.
  mesh.doNotSyncBoundingInfo = true;
  mesh.alwaysSelectAsActiveMesh = true;

  const quadCapacity = feed.capacity * QUADS_PER_BAR;
  const matrices = new Float32Array(quadCapacity * MATRIX_STRIDE);
  const colors = new Float32Array(quadCapacity * COLOR_STRIDE);
  mesh.thinInstanceSetBuffer('matrix', matrices, MATRIX_STRIDE, false);
  mesh.thinInstanceSetBuffer('color', colors, COLOR_STRIDE, false);
  mesh.thinInstanceCount = 0;
  // A mesh with zero thin instances would be drawn as a plain quad.
  mesh.isVisible = false;

  const camera: Billboard = { rightX: 0, rightY: 0, rightZ: 0, upX: 0, upY: 0, upZ: 0, forwardX: 0, forwardY: 0, forwardZ: 0 };
  // Colours change only when hit points or the bar order change; upload them only then.
  let colorsChanged = false;

  function writeQuad(quad: number, x: number, y: number, z: number, width: number, height: number): void {
    const m = quad * MATRIX_STRIDE;
    matrices[m] = camera.rightX * width;
    matrices[m + 1] = camera.rightY * width;
    matrices[m + 2] = camera.rightZ * width;
    matrices[m + 3] = 0;
    matrices[m + 4] = camera.upX * height;
    matrices[m + 5] = camera.upY * height;
    matrices[m + 6] = camera.upZ * height;
    matrices[m + 7] = 0;
    matrices[m + 8] = camera.forwardX;
    matrices[m + 9] = camera.forwardY;
    matrices[m + 10] = camera.forwardZ;
    matrices[m + 11] = 0;
    matrices[m + 12] = x;
    matrices[m + 13] = y;
    matrices[m + 14] = z;
    matrices[m + 15] = 1;
  }

  function writeColor(quad: number, r: number, g: number, b: number): void {
    const c = quad * COLOR_STRIDE;
    // Compare at float32 precision, the precision the buffer stores.
    const red = Math.fround(r);
    const green = Math.fround(g);
    const blue = Math.fround(b);
    if (colors[c] === red && colors[c + 1] === green && colors[c + 2] === blue) return;
    colors[c] = red;
    colors[c + 1] = green;
    colors[c + 2] = blue;
    colors[c + 3] = 1;
    colorsChanged = true;
  }

  return {
    update(source: UnitFeed, alpha: number): void {
      // Columns of the view matrix are the camera axes in world space.
      const view = ctx.camera.getViewMatrix().m;
      camera.rightX = view[0]; camera.rightY = view[4]; camera.rightZ = view[8];
      camera.upX = view[1]; camera.upY = view[5]; camera.upZ = view[9];
      camera.forwardX = view[2]; camera.forwardY = view[6]; camera.forwardZ = view[10];

      let quads = 0;
      for (let i = 0; i < source.count; i++) {
        const hp = source.hp[i];
        if (!hasHealthBar(hp, barOnEveryUnit)) continue;
        const fraction = hp / FULL_HP;
        const kind = source.kind[i];
        const fullWidth = BAR_WIDTH_BY_KIND[kind];
        const width = fullWidth * fraction;
        // Keep the left end fixed: shift the centre left by half of the missing width.
        const shift = (width - fullWidth) * 0.5;
        const x = source.prevX[i] + (source.x[i] - source.prevX[i]) * alpha;
        const z = source.prevZ[i] + (source.z[i] - source.prevZ[i]) * alpha;
        const y = ctx.heightAt(x, z) + BAR_LIFT_BY_KIND[kind];

        writeQuad(quads, x, y, z, fullWidth + BACKING_BORDER, BAR_THICKNESS + BACKING_BORDER);
        writeColor(quads++, BACKING_GREY, BACKING_GREY, BACKING_GREY);
        writeQuad(quads, x + camera.rightX * shift, y + camera.rightY * shift, z + camera.rightZ * shift, width, BAR_THICKNESS);
        writeColor(quads++, Math.min(1, 2 * (1 - fraction)), Math.min(1, 2 * fraction), 0.08);
      }

      setInstanceCount(mesh, quads);
      if (quads === 0) return;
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
