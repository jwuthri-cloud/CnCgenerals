// The node tree and the default scene.

import { list, warn, type ReadContext } from './context.ts';
import {
  fail,
  has,
  indexList,
  optionalArray,
  optionalIndex,
  optionalNumbers,
  optionalString,
  type JsonObject,
} from './json.ts';
import { decomposeMatrix, unitQuaternion, type Trs } from './transform.ts';
import type { GltfMesh, GltfNode, GltfSkin } from './types.ts';

const TRS_KEYS = ['translation', 'rotation', 'scale'];

function readTransform(node: JsonObject, where: string): Trs {
  if (has(node, 'matrix')) {
    if (TRS_KEYS.some((key) => has(node, key))) fail(where, 'has both a matrix and translation, rotation or scale');
    return decomposeMatrix(optionalNumbers(node, 'matrix', where, new Array<number>(16).fill(0)), `${where}.matrix`);
  }
  return {
    translation: optionalNumbers(node, 'translation', where, [0, 0, 0]) as Trs['translation'],
    rotation: unitQuaternion(optionalNumbers(node, 'rotation', where, [0, 0, 0, 1]), `${where}.rotation`),
    scale: optionalNumbers(node, 'scale', where, [1, 1, 1]) as Trs['scale'],
  };
}

function readNode(ctx: ReadContext, node: JsonObject, index: number, counts: { nodes: number; meshes: number; skins: number }): GltfNode {
  const where = `nodes[${index}]`;
  if (has(node, 'camera')) warn(ctx, 'cameras dropped');
  if (optionalArray(node, 'weights', where).length > 0) warn(ctx, 'morph targets dropped');
  const mesh = optionalIndex(node, 'mesh', where, counts.meshes, 'meshes');
  const skin = optionalIndex(node, 'skin', where, counts.skins, 'skins');
  if (skin >= 0 && mesh < 0) fail(where, 'has a skin but no mesh');
  return {
    name: optionalString(node, 'name', where, ''),
    parent: -1,
    children: indexList(node, 'children', where, counts.nodes, 'nodes'),
    ...readTransform(node, where),
    mesh,
    skin,
  };
}

/** Sets `parent` of every node. Throws when a node has two parents or the tree has a cycle. */
function linkParents(nodes: GltfNode[]): void {
  nodes.forEach((node, index) => {
    for (const child of node.children) {
      if (child === index) fail(`nodes[${index}]`, 'is its own child (a cycle in the node tree)');
      const other = nodes[child].parent;
      if (other !== -1) fail(`nodes[${child}]`, `has two parents: nodes ${other} and ${index}`);
      nodes[child].parent = index;
    }
  });
  // With one parent per node, a node that cannot be reached from a root lies on or below a cycle.
  const reached = new Uint8Array(nodes.length);
  const stack = nodes.flatMap((node, index) => (node.parent === -1 ? [index] : []));
  for (let index = stack.pop(); index !== undefined; index = stack.pop()) {
    reached[index] = 1;
    stack.push(...nodes[index].children);
  }
  const unreached = reached.indexOf(0);
  if (unreached >= 0) fail(`nodes[${unreached}]`, 'is part of a cycle in the node tree');
}

/** The largest JOINTS_0 value of a mesh and the primitive that holds it; `unjointed` is a primitive without JOINTS_0, or -1. */
type MeshJoints = { largest: number; primitive: number; unjointed: number };

function meshJoints(mesh: GltfMesh): MeshJoints {
  const result: MeshJoints = { largest: -1, primitive: -1, unjointed: -1 };
  mesh.primitives.forEach((prim, p) => {
    if (prim.joints === null) {
      if (result.unjointed < 0) result.unjointed = p;
      return;
    }
    for (const joint of prim.joints) {
      if (joint > result.largest) {
        result.largest = joint;
        result.primitive = p;
      }
    }
  });
  return result;
}

/**
 * Throws unless every primitive of a skinned node has joints, each within the skin's joint list. Each mesh is
 * scanned once, however many nodes use it: the cost stays within the vertex limit.
 */
function checkSkinnedMeshes(nodes: readonly GltfNode[], meshes: readonly GltfMesh[], skins: readonly GltfSkin[]): void {
  const scanned = new Map<number, MeshJoints>();
  nodes.forEach((node, index) => {
    if (node.skin < 0) return;
    let joints = scanned.get(node.mesh);
    if (joints === undefined) {
      joints = meshJoints(meshes[node.mesh]);
      scanned.set(node.mesh, joints);
    }
    if (joints.unjointed >= 0) fail(`meshes[${node.mesh}].primitives[${joints.unjointed}]`, `has no JOINTS_0, but nodes[${index}] skins it`);
    const jointCount = skins[node.skin].joints.length;
    if (joints.largest >= jointCount) {
      fail(
        `meshes[${node.mesh}].primitives[${joints.primitive}]`,
        `(JOINTS_0) value ${joints.largest} is past the ${jointCount} joints of skins[${node.skin}]`,
      );
    }
  });
}

function sceneRoots(ctx: ReadContext, nodes: readonly GltfNode[]): number[] {
  const scenes = list(ctx, 'scenes');
  if (scenes.length === 0) {
    if (nodes.length > 0) warn(ctx, 'the file has no scene; all root nodes are shown');
    return nodes.flatMap((node, index) => (node.parent === -1 ? [index] : []));
  }
  const sceneIndex = Math.max(0, optionalIndex(ctx.doc, 'scene', '', scenes.length, 'scenes'));
  if (scenes.length > 1) warn(ctx, 'scenes other than the default scene dropped');
  const where = `scenes[${sceneIndex}]`;
  const roots = indexList(scenes[sceneIndex], 'nodes', where, nodes.length, 'nodes');
  for (const root of roots) {
    if (nodes[root].parent !== -1) fail(`${where}.nodes`, `lists node ${root}, which is not a root`);
  }
  return roots;
}

export type NodeTree = { nodes: GltfNode[]; roots: number[] };

export function readNodeTree(
  ctx: ReadContext,
  meshes: readonly GltfMesh[],
  skins: readonly GltfSkin[],
): NodeTree {
  const nodeList = list(ctx, 'nodes');
  const counts = { nodes: nodeList.length, meshes: meshes.length, skins: skins.length };
  const nodes = nodeList.map((node, i) => readNode(ctx, node, i, counts));
  linkParents(nodes);
  checkSkinnedMeshes(nodes, meshes, skins);
  return { nodes, roots: sceneRoots(ctx, nodes) };
}
