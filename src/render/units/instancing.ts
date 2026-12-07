// Shared plumbing for unit parts drawn as thin instances: one mesh = one draw call for all units of a kind.
import '@babylonjs/core/Meshes/thinInstanceMesh.js';
import { Mesh } from '@babylonjs/core/Meshes/mesh.js';
import type { VertexData } from '@babylonjs/core/Meshes/mesh.vertexData.js';
import { Material } from '@babylonjs/core/Materials/material.js';
import { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import { Color3 } from '@babylonjs/core/Maths/math.color.js';
import { Vector3 } from '@babylonjs/core/Maths/math.vector.js';
import { BoundingInfo } from '@babylonjs/core/Culling/boundingInfo.js';
import type { Scene } from '@babylonjs/core/scene.js';
import { MAP_SIZE, type RenderContext } from '../types.ts';

export const MATRIX_STRIDE = 16;
export const COLOR_STRIDE = 4;

/** Thin-instance buffer kind of the per-instance colour (Babylon maps it to the instanceColor attribute). */
export const COLOR_KIND = 'color';

/**
 * Team colours by owner (player 0 blue, player 1 red), sRGB RGBA. StandardMaterial works in gamma space: with the
 * image-processing post-process it converts its output to linear itself, so colours are given unconverted.
 */
const TEAM_COLORS_HEX = ['#2f6fe4', '#d8433a'] as const;
const TEAM_COLORS = new Float32Array(TEAM_COLORS_HEX.length * COLOR_STRIDE);
TEAM_COLORS_HEX.forEach((hex, owner) => {
  const color = Color3.FromHexString(hex);
  TEAM_COLORS.set([color.r, color.g, color.b, 1], owner * COLOR_STRIDE);
});

/** Writes the owner's team colour; marks the buffer changed only when the instance had another colour. */
export function writeTeamColor(colors: InstanceBuffer, instance: number, owner: number): void {
  const out = colors.data;
  const source = owner * COLOR_STRIDE;
  const target = instance * COLOR_STRIDE;
  if (out[target] === TEAM_COLORS[source] && out[target + 1] === TEAM_COLORS[source + 1] && out[target + 2] === TEAM_COLORS[source + 2]) {
    return;
  }
  out[target] = TEAM_COLORS[source];
  out[target + 1] = TEAM_COLORS[source + 1];
  out[target + 2] = TEAM_COLORS[source + 2];
  out[target + 3] = 1;
  colors.changed = true;
}

/** Matte material for unit models. Colour comes from vertex colours, times the instance colour on team parts. */
export function createUnitMaterial(scene: Scene, name: string): StandardMaterial {
  const material = new StandardMaterial(name, scene);
  material.diffuseColor = Color3.White();
  material.specularColor = new Color3(0.12, 0.12, 0.12);
  material.specularPower = 24;
  return material;
}

/** One thin-instance buffer: its kind, its data, the floats per instance. */
export type InstanceBuffer = {
  readonly kind: string;
  readonly data: Float32Array;
  readonly stride: number;
  /** Set by the writer when data changed since the last upload; showInstances uploads the buffer and clears it. */
  changed: boolean;
};

export function createInstanceBuffer(kind: string, capacity: number, stride: number): InstanceBuffer {
  return { kind, data: new Float32Array(capacity * stride), stride, changed: false };
}

/**
 * A mesh drawn once per visible unit. Several meshes may share the same buffer arrays: the CPU writes them once,
 * and each mesh uploads them to its own GPU buffer.
 */
export type InstancedMesh = {
  readonly mesh: Mesh;
  readonly buffers: readonly InstanceBuffer[];
};

/** `castShadows`: false for see-through meshes (alpha blending), which receive shadows but cast none. */
export function createInstancedMesh(
  ctx: RenderContext,
  name: string,
  geometry: VertexData,
  material: StandardMaterial,
  buffers: readonly InstanceBuffer[],
  bounds: MapBounds,
  castShadows = true,
): InstancedMesh {
  const mesh = new Mesh(name, ctx.scene);
  geometry.applyToMesh(mesh);
  mesh.material = material;
  mesh.isPickable = false;
  // Units spread over the whole map: skip per-mesh frustum culling and keep a map-sized box so that the
  // cascaded shadow generator fits its depth range around every possible instance.
  mesh.doNotSyncBoundingInfo = true;
  mesh.alwaysSelectAsActiveMesh = true;
  for (const buffer of buffers) {
    mesh.thinInstanceSetBuffer(buffer.kind, buffer.data, buffer.stride, false);
  }
  mesh.setBoundingInfo(new BoundingInfo(bounds.minimum, bounds.maximum));
  mesh.freezeWorldMatrix();
  const instanced = { mesh, buffers };
  showInstances([instanced], 0);
  if (ctx.shadows !== null) {
    if (castShadows) ctx.shadows.addShadowCaster(mesh, false);
    mesh.receiveShadows = true;
  }
  return instanced;
}

/**
 * Sets how many thin instances of a mesh are drawn. A mesh with zero thin instances would be drawn once as a
 * plain mesh at the origin, so an empty mesh is hidden instead.
 *
 * Babylon decides whether a shader reads the per-instance colour when it prepares the attribute defines of a
 * mesh, and only for a mesh that has instances at that moment. A mesh that was prepared while empty (by
 * scene.whenReadyAsync, or because its first unit appears late in a match) would keep a shader without the
 * instance colour: its instances would show no team colour. So the defines are prepared again when the first
 * instance appears.
 */
export function setInstanceCount(mesh: Mesh, count: number): void {
  const wasEmpty = mesh.thinInstanceCount === 0;
  mesh.thinInstanceCount = count;
  mesh.isVisible = count > 0;
  if (wasEmpty && count > 0) mesh.material?.markAsDirty(Material.AttributesDirtyFlag);
}

/**
 * Draws the first `count` instances of each mesh, which may share buffers, and uploads every changed buffer to
 * each mesh that uses it. Babylon uploads only `count` instances of a matrix buffer, but whole arrays of the
 * other kinds, so those are uploaded only when they changed.
 */
export function showInstances(meshes: readonly InstancedMesh[], count: number): void {
  for (const { mesh, buffers } of meshes) {
    setInstanceCount(mesh, count);
    if (count === 0) {
      continue;
    }
    for (const buffer of buffers) {
      if (buffer.changed) mesh.thinInstanceBufferUpdated(buffer.kind);
    }
  }
  for (const { buffers } of meshes) {
    for (const buffer of buffers) buffer.changed = false;
  }
}

export function disposeInstancedMesh(ctx: RenderContext, instanced: InstancedMesh): void {
  ctx.shadows?.removeShadowCaster(instanced.mesh, false);
  instanced.mesh.dispose();
}

/** Margin around the map and above the terrain that covers every unit model. */
const BOUNDS_MARGIN = 4;
const HEIGHT_SAMPLE_STEP = 2;

/** Corners of a box that holds every unit placed anywhere on the map. */
export type MapBounds = { readonly minimum: Vector3; readonly maximum: Vector3 };

export function mapBounds(heightAt: (x: number, z: number) => number): MapBounds {
  let minHeight = Infinity;
  let maxHeight = -Infinity;
  for (let z = 0; z <= MAP_SIZE; z += HEIGHT_SAMPLE_STEP) {
    for (let x = 0; x <= MAP_SIZE; x += HEIGHT_SAMPLE_STEP) {
      const height = heightAt(x, z);
      minHeight = Math.min(minHeight, height);
      maxHeight = Math.max(maxHeight, height);
    }
  }
  return {
    minimum: new Vector3(-BOUNDS_MARGIN, minHeight - BOUNDS_MARGIN, -BOUNDS_MARGIN),
    maximum: new Vector3(MAP_SIZE + BOUNDS_MARGIN, maxHeight + BOUNDS_MARGIN, MAP_SIZE + BOUNDS_MARGIN),
  };
}

/** Hash of a unit slot to [0, 1): a stable per-unit phase without Math.random. */
export function slotPhase(slot: number): number {
  let h = Math.imul(slot + 1, 0x9e3779b1);
  h ^= h >>> 16;
  h = Math.imul(h, 0x85ebca6b);
  h ^= h >>> 13;
  return (h >>> 0) / 0x100000000;
}
