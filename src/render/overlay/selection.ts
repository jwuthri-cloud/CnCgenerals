// Box selection: drag with the left mouse button on the overlay element; on release, the
// player's units whose projected screen position lies inside the box are selected.
// Selected units get a flat ring under them, drawn as thin instances in one draw call.
import type { Scene } from '@babylonjs/core/scene.js';
import { CreateTorus } from '@babylonjs/core/Meshes/Builders/torusBuilder.js';
import { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import { Color3 } from '@babylonjs/core/Maths/math.color.js';
import { Matrix } from '@babylonjs/core/Maths/math.vector.js';
import '@babylonjs/core/Meshes/thinInstanceMesh.js';
import {
  KIND_INFANTRY_RIFLE,
  KIND_INFANTRY_ROCKET,
  KIND_VEHICLE_SCOUT,
  KIND_VEHICLE_TANK,
  KIND_VEHICLE_HARVESTER,
  KIND_COUNT,
} from '../types.ts';
import type { RenderContext, RenderPart, UnitFeed } from '../types.ts';

/** The local player: only these units can be selected. */
const SELECTING_PLAYER = 0;
const LEFT_BUTTON = 0;
/** A drag smaller than this (in CSS pixels) is a click; it selects inside a small square instead. */
const CLICK_SIZE_PX = 4;
const CLICK_HALF_SIZE_PX = 8;
/** Height above the ground of the point that is projected to the screen (about mid-body). */
const PICK_POINT_LIFT = 0.6;
const RING_LIFT = 0.08;
const RING_FLATTEN = 0.25;

/** Ring diameter in world units by unit kind. */
const RING_DIAMETER_BY_KIND = new Float32Array(KIND_COUNT);
RING_DIAMETER_BY_KIND[KIND_INFANTRY_RIFLE] = 1.3;
RING_DIAMETER_BY_KIND[KIND_INFANTRY_ROCKET] = 1.3;
RING_DIAMETER_BY_KIND[KIND_VEHICLE_SCOUT] = 2.2;
RING_DIAMETER_BY_KIND[KIND_VEHICLE_TANK] = 2.8;
RING_DIAMETER_BY_KIND[KIND_VEHICLE_HARVESTER] = 2.6;

function createRingMaterial(scene: Scene): StandardMaterial {
  const material = new StandardMaterial('selection-rings', scene);
  material.disableLighting = true;
  material.emissiveColor = new Color3(0.35, 1, 0.45);
  return material;
}

function createDragBox(): HTMLDivElement {
  const box = document.createElement('div');
  box.className = 'selection-box';
  // Fixed positioning uses the pointer's client coordinates directly, whatever the overlay layout.
  Object.assign(box.style, {
    position: 'fixed',
    display: 'none',
    border: '1px solid rgba(110, 255, 140, 0.9)',
    background: 'rgba(110, 255, 140, 0.12)',
    boxShadow: '0 0 6px rgba(110, 255, 140, 0.5)',
    pointerEvents: 'none',
    boxSizing: 'border-box',
  });
  return box;
}

function requireCanvas(ctx: RenderContext): HTMLCanvasElement {
  const canvas = ctx.engine.getRenderingCanvas();
  if (!canvas) throw new Error('createSelection needs an engine with a rendering canvas');
  return canvas;
}

export function createSelection(
  ctx: RenderContext,
  feed: UnitFeed,
  overlay: HTMLElement,
): RenderPart & { readonly selected: ReadonlySet<number> } {
  const canvas = requireCanvas(ctx);

  const selected = new Set<number>();
  // Mirror of `selected` that the per-frame loop can read without iterating the set.
  const isSelected = new Uint8Array(feed.capacity);
  const viewProjection = new Matrix();
  let lastAlpha = 0;

  const material = createRingMaterial(ctx.scene);
  const rings = CreateTorus('selection-rings', { diameter: 1, thickness: 0.1, tessellation: 32 }, ctx.scene);
  rings.material = material;
  rings.isPickable = false;
  rings.doNotSyncBoundingInfo = true;
  rings.alwaysSelectAsActiveMesh = true;
  const matrices = new Float32Array(feed.capacity * 16);
  rings.thinInstanceSetBuffer('matrix', matrices, 16, false);
  rings.thinInstanceCount = 0;
  // A mesh with zero thin instances would be drawn as a plain torus.
  rings.isVisible = false;

  const box = createDragBox();
  overlay.appendChild(box);
  let dragPointer = -1;
  let startX = 0;
  let startY = 0;

  function clearSelection(): void {
    selected.clear();
    isSelected.fill(0);
  }

  function selectInside(left: number, top: number, right: number, bottom: number): void {
    clearSelection();
    const rect = canvas.getBoundingClientRect();
    const m = ctx.camera.getViewMatrix().multiplyToRef(ctx.camera.getProjectionMatrix(), viewProjection).m;
    for (let i = 0; i < feed.count; i++) {
      if (feed.owner[i] !== SELECTING_PLAYER) continue;
      const x = feed.prevX[i] + (feed.x[i] - feed.prevX[i]) * lastAlpha;
      const z = feed.prevZ[i] + (feed.z[i] - feed.prevZ[i]) * lastAlpha;
      const y = ctx.heightAt(x, z) + PICK_POINT_LIFT;
      const clipW = x * m[3] + y * m[7] + z * m[11] + m[15];
      if (clipW <= 0) continue;
      const ndcX = (x * m[0] + y * m[4] + z * m[8] + m[12]) / clipW;
      const ndcY = (x * m[1] + y * m[5] + z * m[9] + m[13]) / clipW;
      const screenX = rect.left + (ndcX * 0.5 + 0.5) * rect.width;
      const screenY = rect.top + (0.5 - ndcY * 0.5) * rect.height;
      if (screenX < left || screenX > right || screenY < top || screenY > bottom) continue;
      selected.add(i);
      isSelected[i] = 1;
    }
  }

  function showBox(currentX: number, currentY: number): void {
    box.style.left = `${Math.min(startX, currentX)}px`;
    box.style.top = `${Math.min(startY, currentY)}px`;
    box.style.width = `${Math.abs(currentX - startX)}px`;
    box.style.height = `${Math.abs(currentY - startY)}px`;
    box.style.display = 'block';
  }

  function endDrag(): void {
    dragPointer = -1;
    box.style.display = 'none';
  }

  function onPointerDown(event: PointerEvent): void {
    // Only drags that start on the overlay itself, not on HUD controls inside it.
    if (event.button !== LEFT_BUTTON || event.target !== overlay) return;
    dragPointer = event.pointerId;
    startX = event.clientX;
    startY = event.clientY;
    overlay.setPointerCapture(event.pointerId);
  }

  function onPointerMove(event: PointerEvent): void {
    if (event.pointerId !== dragPointer) return;
    showBox(event.clientX, event.clientY);
  }

  function onPointerUp(event: PointerEvent): void {
    if (event.pointerId !== dragPointer) return;
    endDrag();
    const endX = event.clientX;
    const endY = event.clientY;
    if (Math.abs(endX - startX) < CLICK_SIZE_PX && Math.abs(endY - startY) < CLICK_SIZE_PX) {
      selectInside(endX - CLICK_HALF_SIZE_PX, endY - CLICK_HALF_SIZE_PX, endX + CLICK_HALF_SIZE_PX, endY + CLICK_HALF_SIZE_PX);
    } else {
      selectInside(Math.min(startX, endX), Math.min(startY, endY), Math.max(startX, endX), Math.max(startY, endY));
    }
  }

  function onPointerCancel(event: PointerEvent): void {
    if (event.pointerId === dragPointer) endDrag();
  }

  overlay.addEventListener('pointerdown', onPointerDown);
  overlay.addEventListener('pointermove', onPointerMove);
  overlay.addEventListener('pointerup', onPointerUp);
  overlay.addEventListener('pointercancel', onPointerCancel);

  /** Drops slots that died or now belong to another player. */
  function pruneSelection(source: UnitFeed): void {
    if (selected.size === 0) return;
    for (let i = 0; i < source.capacity; i++) {
      if (isSelected[i] === 0) continue;
      if (i < source.count && source.owner[i] === SELECTING_PLAYER) continue;
      isSelected[i] = 0;
      selected.delete(i);
    }
  }

  return {
    selected,
    update(source: UnitFeed, alpha: number): void {
      lastAlpha = alpha;
      pruneSelection(source);
      let count = 0;
      if (selected.size > 0) {
        for (let i = 0; i < source.count; i++) {
          if (isSelected[i] === 0) continue;
          const diameter = RING_DIAMETER_BY_KIND[source.kind[i]];
          const x = source.prevX[i] + (source.x[i] - source.prevX[i]) * alpha;
          const z = source.prevZ[i] + (source.z[i] - source.prevZ[i]) * alpha;
          const o = count * 16;
          matrices.fill(0, o, o + 16);
          matrices[o] = diameter;
          matrices[o + 5] = diameter * RING_FLATTEN;
          matrices[o + 10] = diameter;
          matrices[o + 12] = x;
          matrices[o + 13] = ctx.heightAt(x, z) + RING_LIFT;
          matrices[o + 14] = z;
          matrices[o + 15] = 1;
          count++;
        }
      }
      rings.thinInstanceCount = count;
      rings.isVisible = count > 0;
      if (count > 0) rings.thinInstanceBufferUpdated('matrix');
    },
    dispose(): void {
      overlay.removeEventListener('pointerdown', onPointerDown);
      overlay.removeEventListener('pointermove', onPointerMove);
      overlay.removeEventListener('pointerup', onPointerUp);
      overlay.removeEventListener('pointercancel', onPointerCancel);
      box.remove();
      rings.dispose();
      material.dispose();
    },
  };
}
