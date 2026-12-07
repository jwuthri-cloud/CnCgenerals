// Selection marks of the match (contract: docs/spike/play-spec.md, section 11): green rings under units and green
// square outlines around structures, just above the ground, as thin instances (one draw call per shape).
import { Mesh } from '@babylonjs/core/Meshes/mesh.js';
import { CreateTorus } from '@babylonjs/core/Meshes/Builders/torusBuilder.js';
import type { VertexData } from '@babylonjs/core/Meshes/mesh.vertexData.js';
import { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import { Color3 } from '@babylonjs/core/Maths/math.color.js';
import { Matrix } from '@babylonjs/core/Maths/math.vector.js';
import { CreateBoxVertexData } from '@babylonjs/core/Meshes/Builders/boxBuilder.js';
import '@babylonjs/core/Meshes/thinInstanceMesh.js';
import type { RingItem } from '../../play/types.ts';
import type { RenderContext } from '../types.ts';
import { SLAB_RISE, footprintGround } from './footprint.ts';

/** Most marks drawn at once: the selection holds at most the player's units (80 in the match data). */
const CAPACITY = 256;
const MATRIX_STRIDE = 16;
const RING_COLOR = new Color3(0.35, 1, 0.45);
const RING_THICKNESS = 0.07;
const RING_FLATTEN = 0.3;
const RING_LIFT = 0.08;
/** Line width of a square outline as a share of its side. */
const SQUARE_LINE = 0.05;
const SQUARE_LIFT = 0.04;
/**
 * Unit rings are drawn after the scene with a cleared depth buffer: a ring of 2.6 x the unit's radius is smaller
 * than a vehicle model, which would hide it. Square outlines lie around a footprint and need no such help.
 */
const RING_RENDERING_GROUP = 1;

/** A square frame of side 1 around the origin, one line width wide, lying flat. */
function squareFrameGeometry(): VertexData {
  const half = 0.5 - SQUARE_LINE / 2;
  const sides = [
    { width: 1, depth: SQUARE_LINE, x: 0, z: -half },
    { width: 1, depth: SQUARE_LINE, x: 0, z: half },
    { width: SQUARE_LINE, depth: 1 - 2 * SQUARE_LINE, x: -half, z: 0 },
    { width: SQUARE_LINE, depth: 1 - 2 * SQUARE_LINE, x: half, z: 0 },
  ].map(({ width, depth, x, z }) => {
    const side = CreateBoxVertexData({ width, height: SQUARE_LINE, depth });
    side.transform(Matrix.Translation(x, 0, z));
    return side;
  });
  const [first, ...rest] = sides;
  return first.merge(rest, true);
}

function createMarkMesh(mesh: Mesh, material: StandardMaterial, matrices: Float32Array): Mesh {
  mesh.material = material;
  mesh.isPickable = false;
  mesh.doNotSyncBoundingInfo = true;
  mesh.alwaysSelectAsActiveMesh = true;
  mesh.thinInstanceSetBuffer('matrix', matrices, MATRIX_STRIDE, false);
  mesh.thinInstanceCount = 0;
  // A mesh with zero thin instances would be drawn once as a plain mesh.
  mesh.isVisible = false;
  return mesh;
}

export function createRings(ctx: RenderContext): { update(items: readonly RingItem[]): void; dispose(): void } {
  const material = new StandardMaterial('match-rings', ctx.scene);
  material.disableLighting = true;
  material.emissiveColor = RING_COLOR;
  const ringMatrices = new Float32Array(CAPACITY * MATRIX_STRIDE);
  const squareMatrices = new Float32Array(CAPACITY * MATRIX_STRIDE);
  const rings = createMarkMesh(CreateTorus('match-rings', { diameter: 1, thickness: RING_THICKNESS, tessellation: 32 }, ctx.scene), material, ringMatrices);
  rings.renderingGroupId = RING_RENDERING_GROUP;
  const squareMesh = new Mesh('match-squares', ctx.scene);
  squareFrameGeometry().applyToMesh(squareMesh);
  const squares = createMarkMesh(squareMesh, material, squareMatrices);
  const ground = { min: 0, max: 0 };

  return {
    update(items: readonly RingItem[]): void {
      if (items.length > CAPACITY) throw new Error(`rings: ${items.length} marks, at most ${CAPACITY}`);
      let ringCount = 0;
      let squareCount = 0;
      for (const item of items) {
        if (item.square) {
          const half = item.size / 2;
          footprintGround(ctx.heightAt, item.x - half, item.z - half, item.size, ground);
          writeFlat(squareMatrices, squareCount++, item.size, item.size, item.x, ground.max + SLAB_RISE + SQUARE_LIFT, item.z);
        } else {
          writeFlat(ringMatrices, ringCount++, item.size, item.size * RING_FLATTEN, item.x, ctx.heightAt(item.x, item.z) + RING_LIFT, item.z);
        }
      }
      show(rings, ringCount);
      show(squares, squareCount);
    },
    dispose(): void {
      rings.dispose();
      squares.dispose();
      material.dispose();
    },
  };
}

function show(mesh: Mesh, count: number): void {
  mesh.thinInstanceCount = count;
  mesh.isVisible = count > 0;
  if (count > 0) mesh.thinInstanceBufferUpdated('matrix');
}

/** Scale `size` across, `height` up, then move to (x, y, z). */
function writeFlat(out: Float32Array, instance: number, size: number, height: number, x: number, y: number, z: number): void {
  const m = instance * MATRIX_STRIDE;
  out.fill(0, m, m + MATRIX_STRIDE);
  out[m] = size;
  out[m + 5] = height;
  out[m + 10] = size;
  out[m + 12] = x;
  out[m + 13] = y;
  out[m + 14] = z;
  out[m + 15] = 1;
}
