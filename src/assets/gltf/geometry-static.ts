// flattenStatic: static (unskinned) geometry in model space, merged by material, split into parts.
import type { GltfAsset, GltfNode, GltfPrimitive } from './types.ts';
import type { FlatPart, FlatPrimitive } from './geometry.ts';
import { determinant3, normalMatrix } from './math-mat4.ts';
import { allNodesOrder, restTrs, sceneOrder, writeWorldMatrices } from './geometry-nodes.ts';
import {
  BODY_PART,
  addFaceNormals,
  allocateMerged,
  checkFinitePositions,
  checkPlacedTotals,
  groupByMaterial,
  meshSummaries,
  normalizeNormals,
  skinnedMeshJoints,
  type MeshSummary,
} from './geometry-mesh.ts';

type StaticItem = { node: number; primitive: GltfPrimitive };

/**
 * Parts in this order: the body, then one part per name in `separate`, in that order. Output triangles follow
 * glTF's convention (counter-clockwise front faces, right-handed axes) even under a mirroring node transform.
 */
export function flattenStatic(asset: GltfAsset, separate: readonly string[]): FlatPart[] {
  const world = restWorldMatrices(asset);
  const order = sceneOrder(asset);
  const separatedNodes = findSeparatedNodes(asset, separate);
  const owner = partOwners(asset, order, separatedNodes);

  const placed = placedStaticMeshes(asset, order);
  checkPlacedTotals(placed.map(({ summary }) => summary));
  const itemsByPart: StaticItem[][] = [[], ...separate.map((): StaticItem[] => [])];
  for (const { node, summary } of placed) {
    for (const primitive of summary.mesh.primitives) itemsByPart[owner[node]].push({ node, primitive });
  }

  return itemsByPart.map((items, part) => {
    const pivot: [number, number, number] =
      part === 0 ? [0, 0, 0] : translationOf(world, separatedNodes[part - 1]);
    if (pivot.some((value) => !Number.isFinite(value))) {
      throw new Error(`separated node '${separate[part - 1]}' has an origin that is not finite (its transforms overflow)`);
    }
    return {
      name: part === 0 ? BODY_PART : separate[part - 1],
      pivot,
      primitives: groupByMaterial(items).map((group) => mergeStatic(asset, group.material, group.items, world, pivot)),
    };
  });
}

/** The scene nodes with an unskinned mesh, in scene order. Skinned nodes are left to flattenSkinned. */
function placedStaticMeshes(asset: GltfAsset, order: Int32Array): { node: number; summary: MeshSummary }[] {
  const summaryOf = meshSummaries(asset);
  const placed: { node: number; summary: MeshSummary }[] = [];
  for (const node of order) {
    const gltfNode = asset.nodes[node];
    if (gltfNode.mesh === -1) continue;
    const summary = summaryOf(gltfNode.mesh);
    if (gltfNode.skin === -1) placed.push({ node, summary });
    else skinnedMeshJoints(gltfNode, summary);
  }
  return placed;
}

function restWorldMatrices(asset: GltfAsset): Float64Array {
  const world = new Float64Array(asset.nodes.length * 16);
  writeWorldMatrices(asset, allNodesOrder(asset), restTrs(asset), new Float64Array(world.length), world);
  return world;
}

function findSeparatedNodes(asset: GltfAsset, separate: readonly string[]): number[] {
  return separate.map((name, k) => {
    if (name === BODY_PART) {
      throw new Error(`'${BODY_PART}' cannot be separated: it is the name of the part that holds the rest of the model`);
    }
    if (separate.indexOf(name) !== k) {
      throw new Error(`separated node name '${name}' is listed twice`);
    }
    const matches: number[] = [];
    asset.nodes.forEach((node: GltfNode, index) => {
      if (node.name === name) matches.push(index);
    });
    if (matches.length !== 1) {
      throw new Error(`separated node name '${name}' matches ${matches.length} nodes, expected exactly 1`);
    }
    return matches[0];
  });
}

/** Part index of every scene node: 0 for the body, k + 1 for the subtree of separatedNodes[k]. */
function partOwners(asset: GltfAsset, order: Int32Array, separatedNodes: readonly number[]): Int32Array {
  const owner = new Int32Array(asset.nodes.length).fill(-1);
  for (const node of order) {
    const parent = asset.nodes[node].parent;
    const inherited = parent === -1 ? 0 : owner[parent];
    const separatedIndex = separatedNodes.indexOf(node);
    if (separatedIndex === -1) {
      owner[node] = inherited;
      continue;
    }
    if (inherited !== 0) {
      throw new Error(
        `separated node '${asset.nodes[node].name}' is inside separated node '${asset.nodes[separatedNodes[inherited - 1]].name}'`,
      );
    }
    owner[node] = separatedIndex + 1;
  }
  separatedNodes.forEach((node) => {
    if (owner[node] === -1) {
      throw new Error(`separated node '${asset.nodes[node].name}' is not in the scene`);
    }
  });
  return owner;
}

function translationOf(world: Float64Array, node: number): [number, number, number] {
  return [world[node * 16 + 12], world[node * 16 + 13], world[node * 16 + 14]];
}

function mergeStatic(
  asset: GltfAsset,
  material: number,
  items: readonly StaticItem[],
  world: Float64Array,
  pivot: readonly [number, number, number],
): FlatPrimitive {
  const merged = allocateMerged(material, items.map((item) => item.primitive));
  const normalTransform = new Float64Array(9);
  let vertexBase = 0;
  let indexBase = 0;
  for (const { node, primitive } of items) {
    const m = node * 16;
    const vertexCount = primitive.positions.length / 3;
    writePositions(primitive.positions, world, m, pivot, merged.positions, vertexBase);
    checkFinitePositions(merged.positions, vertexBase, vertexBase + vertexCount, `node '${asset.nodes[node].name}' (index ${node})`);
    // A mirroring transform turns counter-clockwise triangles clockwise: swap two corners to keep them front-facing.
    const mirrored = determinant3(world, m) < 0;
    writeIndices(primitive.indices, vertexBase, mirrored, merged.indices, indexBase);
    if (primitive.normals !== null) {
      normalMatrix(normalTransform, world, m);
      writeNormals(primitive.normals, normalTransform, merged.normals, vertexBase);
    } else {
      addFaceNormals(merged.positions, merged.indices, indexBase, indexBase + primitive.indices.length, merged.normals);
    }
    normalizeNormals(merged.normals, vertexBase, vertexBase + vertexCount);
    vertexBase += vertexCount;
    indexBase += primitive.indices.length;
  }
  return merged;
}

function writePositions(
  source: Float32Array,
  world: Float64Array,
  m: number,
  pivot: readonly [number, number, number],
  out: Float32Array,
  vertexBase: number,
): void {
  for (let i = 0, o = vertexBase * 3; i < source.length; i += 3, o += 3) {
    const x = source[i];
    const y = source[i + 1];
    const z = source[i + 2];
    out[o] = world[m] * x + world[m + 4] * y + world[m + 8] * z + world[m + 12] - pivot[0];
    out[o + 1] = world[m + 1] * x + world[m + 5] * y + world[m + 9] * z + world[m + 13] - pivot[1];
    out[o + 2] = world[m + 2] * x + world[m + 6] * y + world[m + 10] * z + world[m + 14] - pivot[2];
  }
}

function writeIndices(source: Uint32Array, vertexBase: number, mirrored: boolean, out: Uint32Array, indexBase: number): void {
  const second = mirrored ? 2 : 1;
  const third = mirrored ? 1 : 2;
  for (let i = 0; i < source.length; i += 3) {
    out[indexBase + i] = source[i] + vertexBase;
    out[indexBase + i + 1] = source[i + second] + vertexBase;
    out[indexBase + i + 2] = source[i + third] + vertexBase;
  }
}

/** Normals through a 3x3 normal matrix (column-major); the caller renormalises. */
function writeNormals(source: Float32Array, n: Float64Array, out: Float32Array, vertexBase: number): void {
  for (let i = 0, o = vertexBase * 3; i < source.length; i += 3, o += 3) {
    const x = source[i];
    const y = source[i + 1];
    const z = source[i + 2];
    out[o] = n[0] * x + n[3] * y + n[6] * z;
    out[o + 1] = n[1] * x + n[4] * y + n[7] * z;
    out[o + 2] = n[2] * x + n[5] * y + n[8] * z;
  }
}
