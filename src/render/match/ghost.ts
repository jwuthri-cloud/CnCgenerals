// The footprint shown while the player places a structure (contract: docs/spike/play-spec.md, section 11): a flat,
// see-through square over the footprint tiles at the level the structure's slab would have; green when the worker
// said it can be built there, red when not, grey while the answer is pending.
import { CreateBox } from '@babylonjs/core/Meshes/Builders/boxBuilder.js';
import { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import { Color3 } from '@babylonjs/core/Maths/math.color.js';
import type { GhostState } from '../../play/types.ts';
import type { RenderContext } from '../types.ts';
import { SLAB_RISE, footprintGround } from './footprint.ts';

const STATE_COLORS: Readonly<Record<GhostState['state'], Color3>> = {
  ok: new Color3(0.3, 0.95, 0.4),
  blocked: new Color3(1, 0.25, 0.2),
  pending: new Color3(0.62, 0.64, 0.66),
};
const GHOST_ALPHA = 0.42;
const THICKNESS = 0.05;
const LIFT = 0.04;
/**
 * Drawn after the scene's main group, whose depth Babylon.js clears before the next group: the
 * water surface over a pool and the model of a structure on the site would otherwise hide the
 * ghost exactly where it turns red.
 */
const GHOST_RENDERING_GROUP = 1;

export function createGhost(ctx: RenderContext): { update(ghost: GhostState | null): void; dispose(): void } {
  const material = new StandardMaterial('placement-ghost', ctx.scene);
  material.disableLighting = true;
  material.emissiveColor = STATE_COLORS.pending.clone();
  material.alpha = GHOST_ALPHA;
  material.disableDepthWrite = true;
  const mesh = CreateBox('placement-ghost', { size: 1 }, ctx.scene);
  mesh.material = material;
  mesh.isPickable = false;
  mesh.isVisible = false;
  mesh.renderingGroupId = GHOST_RENDERING_GROUP;
  const ground = { min: 0, max: 0 };

  return {
    update(ghost: GhostState | null): void {
      if (ghost === null) {
        mesh.isVisible = false;
        return;
      }
      const { tileX, tileY, footprint } = ghost;
      if (!Number.isInteger(footprint) || footprint < 1) throw new Error(`ghost: footprint must be a positive integer, got ${footprint}`);
      footprintGround(ctx.heightAt, tileX, tileY, footprint, ground);
      mesh.scaling.set(footprint, THICKNESS, footprint);
      mesh.position.set(tileX + footprint / 2, ground.max + SLAB_RISE + LIFT, tileY + footprint / 2);
      material.emissiveColor.copyFrom(STATE_COLORS[ghost.state]);
      mesh.isVisible = true;
    },
    dispose(): void {
      mesh.dispose();
      material.dispose();
    },
  };
}
