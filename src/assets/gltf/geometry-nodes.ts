// Node tree walks and world matrices.
import type { GltfAsset, GltfNode } from './types.ts';
import { TRS_STRIDE, composeTrs, multiplyMat4 } from './math-mat4.ts';

/**
 * Every node, parents before children: a depth-first walk from each node without a parent, in node order.
 * Throws when the parent links and child lists disagree or a node cannot be reached (a cycle).
 */
export function allNodesOrder(asset: GltfAsset): Int32Array {
  const roots: number[] = [];
  asset.nodes.forEach((node, index) => {
    if (node.parent === -1) roots.push(index);
  });
  const order = walk(asset, roots);
  if (order.length !== asset.nodes.length) {
    throw new Error(`${asset.nodes.length - order.length} node(s) cannot be reached from a root (cycle in the node tree)`);
  }
  return order;
}

/** The nodes of the default scene, parents before children, in the stable depth-first order of `asset.roots`. */
export function sceneOrder(asset: GltfAsset): Int32Array {
  for (const root of asset.roots) {
    if (nodeAt(asset, root).parent !== -1) {
      throw new Error(`scene root node ${root} has a parent`);
    }
  }
  return walk(asset, asset.roots);
}

function walk(asset: GltfAsset, roots: readonly number[]): Int32Array {
  const visited = new Uint8Array(asset.nodes.length);
  const order: number[] = [];
  const stack: number[] = [];
  for (const root of roots) {
    stack.push(root);
    while (stack.length > 0) {
      const index = stack.pop() as number;
      const node = nodeAt(asset, index);
      if (visited[index] === 1) {
        throw new Error(`node ${index} is reached twice in the node tree`);
      }
      visited[index] = 1;
      order.push(index);
      for (let c = node.children.length - 1; c >= 0; c--) {
        const child = node.children[c];
        if (nodeAt(asset, child).parent !== index) {
          throw new Error(`node ${child} is a child of node ${index} but names ${asset.nodes[child].parent} as parent`);
        }
        stack.push(child);
      }
    }
  }
  return Int32Array.from(order);
}

export function nodeAt(asset: GltfAsset, index: number): GltfNode {
  const node = Number.isInteger(index) ? asset.nodes[index] : undefined;
  if (node === undefined) {
    throw new Error(`node index ${index} is out of range (${asset.nodes.length} nodes)`);
  }
  return node;
}

/** The rest-pose local transform of every node, TRS_STRIDE numbers per node. */
export function restTrs(asset: GltfAsset): Float64Array {
  const trs = new Float64Array(asset.nodes.length * TRS_STRIDE);
  writeRestTrs(asset, trs);
  return trs;
}

export function writeRestTrs(asset: GltfAsset, trs: Float64Array): void {
  asset.nodes.forEach((node, index) => {
    const t = index * TRS_STRIDE;
    trs.set(node.translation, t);
    trs.set(node.rotation, t + 3);
    trs.set(node.scale, t + 7);
  });
}

/**
 * World matrix of every node (16 per node) from local transforms: world = parent world * local.
 * `order` must list parents before children (see allNodesOrder); `local` is scratch space of the same size.
 */
export function writeWorldMatrices(
  asset: GltfAsset,
  order: Int32Array,
  trs: Float64Array,
  local: Float64Array,
  world: Float64Array,
): void {
  for (const index of order) {
    const o = index * 16;
    const parent = asset.nodes[index].parent;
    if (parent === -1) {
      composeTrs(world, o, trs, index * TRS_STRIDE);
    } else {
      composeTrs(local, o, trs, index * TRS_STRIDE);
      multiplyMat4(world, o, world, parent * 16, local, o);
    }
  }
}
