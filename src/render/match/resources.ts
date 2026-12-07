// Resource nodes (contract: docs/spike/play-spec.md, section 11): a small pile of crystals on each node the viewer
// has explored, smaller as its credits fall, gone at 0. A node shows the amount it had when it was last in view.
import { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import { Color3 } from '@babylonjs/core/Maths/math.color.js';
import type { VertexData } from '@babylonjs/core/Meshes/mesh.vertexData.js';
import type { ResourceNode } from '../../sim/index.ts';
import type { Sight } from '../../play/types.ts';
import type { RenderContext } from '../types.ts';
import { box, mergeShapes, type Rgb } from '../units/shapes.ts';
import {
  MATRIX_STRIDE,
  createInstanceBuffer,
  createInstancedMesh,
  disposeInstancedMesh,
  mapBounds,
  showInstances,
  slotPhase,
  type InstancedMesh,
} from '../units/instancing.ts';

const CRYSTAL_LIGHT: Rgb = [0.55, 0.95, 0.85];
const CRYSTAL_MID: Rgb = [0.3, 0.78, 0.72];
const CRYSTAL_DEEP: Rgb = [0.2, 0.6, 0.62];
/** A faint glow keeps the crystals readable in the darkened fog. */
const CRYSTAL_GLOW = new Color3(0.12, 0.24, 0.22);
/** Scale of a pile with almost nothing left; a full pile has scale 1. */
const MIN_SCALE = 0.35;

/** Five leaning crystals on a tile, about 0.9 tiles across. */
function buildCrystalPile(): VertexData {
  return mergeShapes([
    box(0.22, 0.7, 0.22, CRYSTAL_LIGHT, { at: [0, 0.32, 0], rotate: [0.1, 0.4, 0.08] }),
    box(0.18, 0.5, 0.18, CRYSTAL_MID, { at: [0.24, 0.2, 0.1], rotate: [0.2, 0.9, -0.35] }),
    box(0.18, 0.46, 0.18, CRYSTAL_MID, { at: [-0.22, 0.18, 0.14], rotate: [-0.25, 0.2, 0.3] }),
    box(0.16, 0.4, 0.16, CRYSTAL_DEEP, { at: [0.06, 0.15, -0.24], rotate: [-0.35, 1.2, 0.1] }),
    box(0.14, 0.32, 0.14, CRYSTAL_LIGHT, { at: [-0.12, 0.12, -0.18], rotate: [0.3, 0.6, 0.25] }),
  ]);
}

export function createResourceNodes(
  ctx: RenderContext,
  nodes: readonly ResourceNode[],
): { update(amounts: Int32Array, sight: Sight): void; dispose(): void } {
  const material = new StandardMaterial('crystal-material', ctx.scene);
  material.diffuseColor = Color3.White();
  material.specularColor = new Color3(0.5, 0.5, 0.5);
  material.specularPower = 48;
  material.emissiveColor = CRYSTAL_GLOW;
  // At least one slot: a map may have no nodes, and a thin-instance buffer may not be empty.
  const matrices = createInstanceBuffer('matrix', Math.max(1, nodes.length), MATRIX_STRIDE);
  const pile: InstancedMesh = createInstancedMesh(
    ctx,
    'crystal-piles',
    buildCrystalPile(),
    material,
    [matrices],
    mapBounds((x, z) => ctx.heightAt(x, z)),
  );
  const piles = [pile];
  /** Has the node's tile been in view, and how much it held then. */
  const explored = new Uint8Array(nodes.length);
  const seenAmount = new Int32Array(nodes.length);

  return {
    update(amounts: Int32Array, sight: Sight): void {
      if (amounts.length !== nodes.length) throw new Error(`resource nodes: ${amounts.length} amounts for ${nodes.length} nodes`);
      let count = 0;
      for (let i = 0; i < nodes.length; i++) {
        const x = nodes[i].tileX + 0.5;
        const z = nodes[i].tileY + 0.5;
        if (sight.isVisible(x, z)) {
          explored[i] = 1;
          seenAmount[i] = amounts[i];
        }
        if (explored[i] === 0 || seenAmount[i] <= 0) continue;
        const scale = MIN_SCALE + (1 - MIN_SCALE) * Math.min(1, seenAmount[i] / nodes[i].amount);
        writePile(matrices.data, count++, x, ctx.heightAt(x, z), z, scale, slotPhase(i) * 2 * Math.PI);
      }
      matrices.changed = true;
      showInstances(piles, count);
    },
    dispose(): void {
      disposeInstancedMesh(ctx, pile);
      material.dispose();
    },
  };
}

/** Uniform scale and a turn around Y; rows 0..2 are the model axes, row 3 the position. */
function writePile(out: Float32Array, instance: number, x: number, y: number, z: number, scale: number, turn: number): void {
  const m = instance * MATRIX_STRIDE;
  const cos = Math.cos(turn) * scale;
  const sin = Math.sin(turn) * scale;
  out.fill(0, m, m + MATRIX_STRIDE);
  out[m] = cos;
  out[m + 2] = -sin;
  out[m + 5] = scale;
  out[m + 8] = sin;
  out[m + 10] = cos;
  out[m + 12] = x;
  out[m + 13] = y;
  out[m + 14] = z;
  out[m + 15] = 1;
}
