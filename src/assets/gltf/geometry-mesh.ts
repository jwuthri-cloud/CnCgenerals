// Shared mesh helpers: input checks, computed normals and merging primitives by material.
import type { GltfAsset, GltfMesh, GltfNode, GltfPrimitive } from './types.ts';
import type { FlatPrimitive } from './geometry.ts';
import { GLTF_LIMITS } from './limits.ts';

/** Name of the part that holds everything not separated. Its pivot is the model origin, (0, 0, 0). */
export const BODY_PART = 'body';

export function meshAt(asset: GltfAsset, index: number): GltfMesh {
  const mesh = Number.isInteger(index) ? asset.meshes[index] : undefined;
  if (mesh === undefined) {
    throw new Error(`mesh index ${index} is out of range (${asset.meshes.length} meshes)`);
  }
  return mesh;
}

/** A mesh after all its primitives were checked: what one placement of it adds to the flattened model. */
export type MeshSummary = {
  mesh: GltfMesh;
  vertices: number;
  triangles: number;
  /** The largest joint index of the mesh, -1 without joints; null when a primitive has no joints or weights. */
  largestJoint: number | null;
};

/**
 * Summaries of the meshes, each computed (and its primitives checked) on first use. A mesh that many nodes place is
 * scanned once, so the cost of the checks stays within the reader's vertex limit.
 */
export function meshSummaries(asset: GltfAsset): (index: number) => MeshSummary {
  const summaries = new Map<number, MeshSummary>();
  return (index) => {
    let summary = summaries.get(index);
    if (summary === undefined) {
      summary = summarizeMesh(asset, meshAt(asset, index));
      summaries.set(index, summary);
    }
    return summary;
  };
}

function summarizeMesh(asset: GltfAsset, mesh: GltfMesh): MeshSummary {
  const summary: MeshSummary = { mesh, vertices: 0, triangles: 0, largestJoint: -1 };
  mesh.primitives.forEach((primitive, p) => {
    summary.vertices += checkPrimitive(asset, primitive, `mesh '${mesh.name}' primitive ${p}`);
    summary.triangles += primitive.indices.length / 3;
    if (primitive.joints === null || primitive.weights === null) {
      summary.largestJoint = null;
    } else if (summary.largestJoint !== null) {
      for (const joint of primitive.joints) summary.largestJoint = Math.max(summary.largestJoint, joint);
    }
  });
  return summary;
}

/**
 * The largest joint index of a skinned node's mesh. Throws unless the mesh can be skinned: glTF requires JOINTS_0
 * and WEIGHTS_0 on every primitive of a skinned node, so a primitive without them is an error, not static geometry.
 */
export function skinnedMeshJoints(node: GltfNode, summary: MeshSummary): number {
  if (summary.largestJoint === null) {
    throw new Error(`node '${node.name}' has a skin but one of its primitives has no joints or weights`);
  }
  return summary.largestJoint;
}

/**
 * Throws when the placed meshes pass the reader's limits. The reader counts each mesh once; a mesh that many nodes
 * place is copied once per node here, so the copies are counted again before anything is allocated.
 */
export function checkPlacedTotals(placed: readonly MeshSummary[]): void {
  let vertices = 0;
  let triangles = 0;
  for (const summary of placed) {
    vertices += summary.vertices;
    triangles += summary.triangles;
  }
  if (vertices > GLTF_LIMITS.maxVertices) {
    throw new Error(`the meshes placed by the nodes have ${vertices} vertices, more than the limit of ${GLTF_LIMITS.maxVertices}`);
  }
  if (triangles > GLTF_LIMITS.maxTriangles) {
    throw new Error(`the meshes placed by the nodes have ${triangles} triangles, more than the limit of ${GLTF_LIMITS.maxTriangles}`);
  }
}

/** Throws unless the positions of vertices [first, end) are finite: a large node transform can overflow them. */
export function checkFinitePositions(positions: Float32Array, first: number, end: number, label: string): void {
  for (let i = first * 3; i < end * 3; i++) {
    if (!Number.isFinite(positions[i])) {
      throw new Error(`${label}: vertex ${Math.floor(i / 3) - first} is not finite after its transforms (the numbers overflow)`);
    }
  }
}

/** Throws unless every attribute has one entry per vertex and every index points at a vertex. */
export function checkPrimitive(asset: GltfAsset, primitive: GltfPrimitive, label: string): number {
  const vertexCount = primitive.positions.length / 3;
  if (!Number.isInteger(vertexCount)) {
    throw new Error(`${label}: position count ${primitive.positions.length} is not a multiple of 3`);
  }
  checkLength(label, 'normals', primitive.normals, vertexCount * 3);
  checkLength(label, 'uvs', primitive.uvs, vertexCount * 2);
  checkLength(label, 'colors', primitive.colors, vertexCount * 4);
  checkLength(label, 'joints', primitive.joints, vertexCount * 4);
  checkLength(label, 'weights', primitive.weights, vertexCount * 4);
  if (primitive.indices.length % 3 !== 0) {
    throw new Error(`${label}: index count ${primitive.indices.length} is not a multiple of 3`);
  }
  for (const index of primitive.indices) {
    if (index >= vertexCount) {
      throw new Error(`${label}: index ${index} points past the ${vertexCount} vertices`);
    }
  }
  if (primitive.material !== -1 && (!Number.isInteger(primitive.material) || asset.materials[primitive.material] === undefined)) {
    throw new Error(`${label}: material index ${primitive.material} is out of range (${asset.materials.length} materials)`);
  }
  return vertexCount;
}

function checkLength(label: string, name: string, values: ArrayLike<number> | null, expected: number): void {
  if (values !== null && values.length !== expected) {
    throw new Error(`${label}: ${name} has ${values.length} numbers, expected ${expected}`);
  }
}

/**
 * Adds the face normal of every triangle in indices[start, end) to its three vertices. The face normal is
 * (b - a) x (c - a): its length is twice the triangle's area, so the sum is area-weighted. With glTF's
 * counter-clockwise front faces it points out of the front.
 */
export function addFaceNormals(
  positions: Float32Array,
  indices: Uint32Array,
  start: number,
  end: number,
  normals: Float32Array,
): void {
  for (let i = start; i < end; i += 3) {
    const a = indices[i] * 3;
    const b = indices[i + 1] * 3;
    const c = indices[i + 2] * 3;
    const e1x = positions[b] - positions[a];
    const e1y = positions[b + 1] - positions[a + 1];
    const e1z = positions[b + 2] - positions[a + 2];
    const e2x = positions[c] - positions[a];
    const e2y = positions[c + 1] - positions[a + 1];
    const e2z = positions[c + 2] - positions[a + 2];
    const nx = e1y * e2z - e1z * e2y;
    const ny = e1z * e2x - e1x * e2z;
    const nz = e1x * e2y - e1y * e2x;
    addTo(normals, a, nx, ny, nz);
    addTo(normals, b, nx, ny, nz);
    addTo(normals, c, nx, ny, nz);
  }
}

function addTo(values: Float32Array, o: number, x: number, y: number, z: number): void {
  values[o] += x;
  values[o + 1] += y;
  values[o + 2] += z;
}

/**
 * Scales the normals of vertices [first, end) to unit length. A zero normal stays zero: it belongs to a vertex
 * that no triangle with area uses (or that a zero scale collapsed), so it is never lit visibly.
 */
export function normalizeNormals(normals: Float32Array, first: number, end: number): void {
  for (let v = first * 3; v < end * 3; v += 3) {
    const length = Math.hypot(normals[v], normals[v + 1], normals[v + 2]);
    if (length > 0) {
      normals[v] /= length;
      normals[v + 1] /= length;
      normals[v + 2] /= length;
    }
  }
}

/** Area-weighted vertex normals of one primitive, from its own positions and triangles. */
export function computedNormals(primitive: GltfPrimitive): Float32Array {
  const normals = new Float32Array(primitive.positions.length);
  addFaceNormals(primitive.positions, primitive.indices, 0, primitive.indices.length, normals);
  normalizeNormals(normals, 0, primitive.positions.length / 3);
  return normals;
}

/** Groups items by material in ascending material order (-1, the default material, first); stable within a group. */
export function groupByMaterial<T extends { primitive: GltfPrimitive }>(items: readonly T[]): { material: number; items: T[] }[] {
  const groups = new Map<number, T[]>();
  for (const item of items) {
    const group = groups.get(item.primitive.material);
    if (group === undefined) groups.set(item.primitive.material, [item]);
    else group.push(item);
  }
  return [...groups.keys()].sort((a, b) => a - b).map((material) => ({ material, items: groups.get(material) as T[] }));
}

/**
 * Allocates a merged primitive for the given source primitives and copies uvs and colours. A source without
 * colours gets white (glTF's meaning of "no COLOR_0"); a source without uvs gets (0, 0), which only matters
 * when its material has a texture, and then the file itself is incomplete.
 */
export function allocateMerged(material: number, sources: readonly GltfPrimitive[]): FlatPrimitive {
  let vertexCount = 0;
  let indexCount = 0;
  let anyUvs = false;
  let anyColors = false;
  for (const source of sources) {
    vertexCount += source.positions.length / 3;
    indexCount += source.indices.length;
    anyUvs ||= source.uvs !== null;
    anyColors ||= source.colors !== null;
  }
  const merged: FlatPrimitive = {
    material,
    positions: new Float32Array(vertexCount * 3),
    normals: new Float32Array(vertexCount * 3),
    uvs: anyUvs ? new Float32Array(vertexCount * 2) : null,
    colors: anyColors ? new Float32Array(vertexCount * 4) : null,
    indices: new Uint32Array(indexCount),
  };
  let base = 0;
  for (const source of sources) {
    const count = source.positions.length / 3;
    if (merged.uvs !== null && source.uvs !== null) merged.uvs.set(source.uvs, base * 2);
    if (merged.colors !== null) {
      if (source.colors !== null) merged.colors.set(source.colors, base * 4);
      else merged.colors.fill(1, base * 4, (base + count) * 4);
    }
    base += count;
  }
  return merged;
}
