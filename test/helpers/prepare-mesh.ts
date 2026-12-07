// Prepares a mesh's material on Babylon.js's NullEngine as a frame would, for tests of shader defines and attributes.
import type { Mesh } from '@babylonjs/core/Meshes/mesh.js';

type PreparedShader = { defines: Record<string, unknown>; attributes: string[]; vertex: string; fragment: string };

/** Frames to wait for a shader: NullEngine loads the shader text asynchronously, and compiles nothing. */
export const MAX_SHADER_FRAMES = 50;

/**
 * Prepares the material of the mesh as frames would, until its shader is ready (Babylon keeps drawing with the
 * previous shader while a new one loads); returns the defines and the attributes and text of that shader.
 */
export async function prepareMesh(mesh: Mesh): Promise<PreparedShader> {
  const subMesh = mesh.subMeshes[0];
  const material = mesh.material;
  if (material === null) throw new Error(`${mesh.name} has no material`);
  for (let frame = 0; frame < MAX_SHADER_FRAMES; frame++) {
    mesh.getScene().incrementRenderId();
    if (material.isReadyForSubMesh(mesh, subMesh, mesh.hasThinInstances)) {
      const defines = subMesh.materialDefines as unknown as Record<string, unknown> | null;
      const effect = subMesh.effect;
      if (defines === null || effect === null) throw new Error(`${mesh.name}: ready without defines or shader`);
      return { defines, attributes: effect.getAttributesNames(), vertex: effect.vertexSourceCode, fragment: effect.fragmentSourceCode };
    }
    await new Promise((resolve) => setTimeout(resolve, 1));
  }
  throw new Error(`${mesh.name}: the shader is not ready after ${MAX_SHADER_FRAMES} frames`);
}
