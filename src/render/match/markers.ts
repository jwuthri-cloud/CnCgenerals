// Order markers (contract: docs/spike/play-spec.md, section 11): a ring on the ground that shrinks and fades out in
// 0.6 s, green for a move, red for an attack, blue for a patrol, teal for a guard. A fixed pool of thin instances; the oldest marker gives way when
// the pool is full.
import { CreateTorus } from '@babylonjs/core/Meshes/Builders/torusBuilder.js';
import { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import { Material } from '@babylonjs/core/Materials/material.js';
import { Color3 } from '@babylonjs/core/Maths/math.color.js';
import '@babylonjs/core/Meshes/thinInstanceMesh.js';
import type { MarkerKind } from '../../play/types.ts';
import type { RenderContext } from '../types.ts';
import { setInstanceCount } from '../units/instancing.ts';

const POOL_SIZE = 16;
const LIFETIME_MS = 600;
const START_DIAMETER = 1.8;
/** Share of the start diameter left at the end of the lifetime. */
const END_SCALE = 0.35;
const FLATTEN = 0.3;
const LIFT = 0.1;
const MATRIX_STRIDE = 16;
const COLOR_STRIDE = 4;

const KIND_COLORS: Readonly<Record<MarkerKind, readonly [number, number, number]>> = {
  move: [0.35, 1, 0.45],
  attack: [1, 0.3, 0.22],
  patrol: [0.4, 0.7, 1],
  guard: [0.36, 0.84, 0.88],
};

export function createMarkers(
  ctx: RenderContext,
): { add(x: number, z: number, kind: MarkerKind): void; update(dtMs: number): void; dispose(): void } {
  const material = new StandardMaterial('order-markers', ctx.scene);
  material.disableLighting = true;
  material.emissiveColor = Color3.White();
  // The instance colour's alpha fades each marker out.
  material.transparencyMode = Material.MATERIAL_ALPHABLEND;
  material.disableDepthWrite = true;
  const mesh = CreateTorus('order-markers', { diameter: 1, thickness: 0.09, tessellation: 32 }, ctx.scene);
  mesh.material = material;
  mesh.isPickable = false;
  mesh.doNotSyncBoundingInfo = true;
  mesh.alwaysSelectAsActiveMesh = true;
  const matrices = new Float32Array(POOL_SIZE * MATRIX_STRIDE);
  const colors = new Float32Array(POOL_SIZE * COLOR_STRIDE);
  mesh.thinInstanceSetBuffer('matrix', matrices, MATRIX_STRIDE, false);
  mesh.thinInstanceSetBuffer('color', colors, COLOR_STRIDE, false);
  mesh.thinInstanceCount = 0;
  // A mesh with zero thin instances would be drawn once as a plain torus.
  mesh.isVisible = false;

  // The pool: position, kind and age per marker; a marker is alive while its age is below the lifetime.
  const markerX = new Float32Array(POOL_SIZE);
  const markerZ = new Float32Array(POOL_SIZE);
  const markerKind: MarkerKind[] = new Array<MarkerKind>(POOL_SIZE).fill('move');
  const ageMs = new Float32Array(POOL_SIZE).fill(LIFETIME_MS);
  let next = 0;

  return {
    add(x: number, z: number, kind: MarkerKind): void {
      if (!Number.isFinite(x) || !Number.isFinite(z)) throw new Error(`markers: invalid position (${x}, ${z})`);
      markerX[next] = x;
      markerZ[next] = z;
      markerKind[next] = kind;
      ageMs[next] = 0;
      next = (next + 1) % POOL_SIZE;
    },
    update(dtMs: number): void {
      let count = 0;
      for (let i = 0; i < POOL_SIZE; i++) {
        if (ageMs[i] >= LIFETIME_MS) continue;
        ageMs[i] += dtMs;
        const t = Math.min(1, ageMs[i] / LIFETIME_MS);
        const diameter = START_DIAMETER * (1 - (1 - END_SCALE) * t);
        const x = markerX[i];
        const z = markerZ[i];
        writeRing(matrices, count, diameter, x, ctx.heightAt(x, z) + LIFT, z);
        const color = KIND_COLORS[markerKind[i]];
        const c = count * COLOR_STRIDE;
        colors[c] = color[0];
        colors[c + 1] = color[1];
        colors[c + 2] = color[2];
        colors[c + 3] = 1 - t;
        count++;
      }
      setInstanceCount(mesh, count);
      if (count === 0) return;
      mesh.thinInstanceBufferUpdated('matrix');
      mesh.thinInstanceBufferUpdated('color');
    },
    dispose(): void {
      mesh.dispose();
      material.dispose();
    },
  };
}

function writeRing(out: Float32Array, instance: number, diameter: number, x: number, y: number, z: number): void {
  const m = instance * MATRIX_STRIDE;
  out.fill(0, m, m + MATRIX_STRIDE);
  out[m] = diameter;
  out[m + 5] = diameter * FLATTEN;
  out[m + 10] = diameter;
  out[m + 12] = x;
  out[m + 13] = y;
  out[m + 14] = z;
  out[m + 15] = 1;
}
