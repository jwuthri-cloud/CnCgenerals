// Per-instance colours of thin-instance meshes (team colours, bar colours) on Babylon.js's NullEngine.
// Babylon sets the INSTANCESCOLOR define of a material only while the mesh has instances. On the match page
// most meshes are empty when the scene is first prepared (no barracks, no tank, no damaged unit yet), so a mesh
// that gets its first instance later must have its defines prepared again; else it is drawn without its colour.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { NullEngine } from '@babylonjs/core/Engines/nullEngine.js';
import { Scene } from '@babylonjs/core/scene.js';
import { ArcRotateCamera } from '@babylonjs/core/Cameras/arcRotateCamera.js';
import { Vector3 } from '@babylonjs/core/Maths/math.vector.js';
import { CreateBoxVertexData } from '@babylonjs/core/Meshes/Builders/boxBuilder.js';
import type { Mesh } from '@babylonjs/core/Meshes/mesh.js';
import type { RenderContext } from '../src/render/types.ts';
import {
  COLOR_KIND,
  COLOR_STRIDE,
  MATRIX_STRIDE,
  createInstanceBuffer,
  createInstancedMesh,
  createUnitMaterial,
  mapBounds,
  setInstanceCount,
  showInstances,
  writeTeamColor,
} from '../src/render/units/instancing.ts';

function context(): RenderContext {
  const engine = new NullEngine();
  const scene = new Scene(engine);
  const camera = new ArcRotateCamera('camera', 0, 1, 40, new Vector3(64, 0, 64), scene);
  return { engine, scene, camera, sun: null as never, shadows: null, options: null as never, heightAt: () => 0 };
}

/** Prepares the material of the mesh as a frame would, and returns whether its shader reads the instance colour. */
function readsInstanceColor(mesh: Mesh): boolean {
  const subMesh = mesh.subMeshes[0];
  const material = mesh.material;
  if (material === null) throw new Error('mesh has no material');
  mesh.getScene().incrementRenderId();
  material.isReadyForSubMesh(mesh, subMesh, mesh.hasThinInstances);
  const defines = subMesh.materialDefines as unknown as Record<string, unknown> | null;
  if (defines === null) throw new Error('material prepared no defines');
  return defines.INSTANCESCOLOR === true;
}

function identity(out: Float32Array): void {
  out.fill(0);
  out[0] = out[5] = out[10] = out[15] = 1;
}

test('a mesh that was prepared while empty reads its instance colour once it has an instance', () => {
  const ctx = context();
  const matrices = createInstanceBuffer('matrix', 4, MATRIX_STRIDE);
  const colors = createInstanceBuffer(COLOR_KIND, 4, COLOR_STRIDE);
  const instanced = createInstancedMesh(
    ctx,
    'late-unit',
    CreateBoxVertexData({ size: 1 }),
    createUnitMaterial(ctx.scene, 'unit'),
    [matrices, colors],
    mapBounds(() => 0),
  );

  // The scene is prepared before the first unit of this kind exists (scene.whenReadyAsync on the match page).
  assert.equal(readsInstanceColor(instanced.mesh), false, 'no instance: the shader has no instance colour');

  identity(matrices.data);
  matrices.changed = true;
  writeTeamColor(colors, 0, 1);
  showInstances([instanced], 1);
  assert.equal(instanced.mesh.isVisible, true);
  assert.equal(readsInstanceColor(instanced.mesh), true, 'the first instance must bring the instance colour');

  // Empty again and back: still coloured.
  showInstances([instanced], 0);
  assert.equal(instanced.mesh.isVisible, false);
  showInstances([instanced], 2);
  assert.equal(readsInstanceColor(instanced.mesh), true);
});

test('setInstanceCount hides an empty mesh and shows a filled one', () => {
  const ctx = context();
  const matrices = createInstanceBuffer('matrix', 2, MATRIX_STRIDE);
  const instanced = createInstancedMesh(
    ctx,
    'plain',
    CreateBoxVertexData({ size: 1 }),
    createUnitMaterial(ctx.scene, 'plain'),
    [matrices],
    mapBounds(() => 0),
  );
  setInstanceCount(instanced.mesh, 0);
  assert.equal(instanced.mesh.isVisible, false);
  assert.equal(instanced.mesh.thinInstanceCount, 0);
  setInstanceCount(instanced.mesh, 2);
  assert.equal(instanced.mesh.isVisible, true);
  assert.equal(instanced.mesh.thinInstanceCount, 2);
});
