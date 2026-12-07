// A small skinned model with Mixamo joint names, for the tests of the soldier rig and the soldier conversion
// (docs/spike/asset-spec.md, section 12.9). Built with test/helpers/glb-writer.ts. Like the downloaded soldier, the
// mesh node has a turn and a scale of its own, and the inverse bind matrices take the mesh's vertices to model space:
// at rest, world(joint) x inverseBind(joint) is the mesh node's world matrix for every joint.
import { FLOAT, GltfBuilder, UNSIGNED_BYTE, UNSIGNED_SHORT } from './glb-writer.ts';

export const JOINT_PREFIX = 'mixamorig:';

/** A joint by short name ("Hips" for the node "mixamorig:Hips"), its parent, and its place at rest below the root node. */
export type JointSpec = { readonly name: string; readonly parent: string | null; readonly at: readonly [number, number, number] };

/** A T-pose about 1.6 units tall: x = the soldier's left, y = up, z = front. Parents come first. */
export const SMALL_SOLDIER_JOINTS: readonly JointSpec[] = [
  { name: 'Hips', parent: null, at: [0, 1, 0] },
  { name: 'Spine', parent: 'Hips', at: [0, 1.1, 0] },
  { name: 'Spine1', parent: 'Spine', at: [0, 1.2, 0] },
  { name: 'Spine2', parent: 'Spine1', at: [0, 1.3, 0] },
  { name: 'Neck', parent: 'Spine2', at: [0, 1.5, 0] },
  { name: 'Head', parent: 'Neck', at: [0, 1.6, 0] },
  { name: 'LeftArm', parent: 'Spine2', at: [0.18, 1.45, 0] },
  { name: 'LeftForeArm', parent: 'LeftArm', at: [0.45, 1.45, 0] },
  { name: 'LeftHand', parent: 'LeftForeArm', at: [0.7, 1.45, 0] },
  { name: 'RightArm', parent: 'Spine2', at: [-0.18, 1.45, 0] },
  { name: 'RightForeArm', parent: 'RightArm', at: [-0.45, 1.45, 0] },
  { name: 'RightHand', parent: 'RightForeArm', at: [-0.7, 1.45, 0] },
  { name: 'LeftUpLeg', parent: 'Hips', at: [0.1, 0.95, 0] },
  { name: 'LeftLeg', parent: 'LeftUpLeg', at: [0.1, 0.5, 0] },
  { name: 'RightUpLeg', parent: 'Hips', at: [-0.1, 0.95, 0] },
  { name: 'RightLeg', parent: 'RightUpLeg', at: [-0.1, 0.5, 0] },
];

/** The joint list without `name`; its children hang from its parent. */
export function withoutJoint(joints: readonly JointSpec[], name: string): JointSpec[] {
  const removed = joints.find((joint) => joint.name === name);
  if (removed === undefined) throw new Error(`small soldier: no joint "${name}"`);
  return joints.filter((joint) => joint !== removed).map((joint) => (joint.parent === name ? { ...joint, parent: removed.parent } : joint));
}

/** Translation of the root node, above the skeleton and the mesh node (the downloaded file has one too). */
const ROOT_OFFSET = [0.5, 0, -0.25];
const MESH_TRANSLATION = [0, 0.1, 0];
/** The mesh node turns by -90 degrees around x: (x, y, z) goes to (x, z, -y). */
const MESH_ROTATION = [-Math.SQRT1_2, 0, 0, Math.SQRT1_2];
const MESH_SCALE = 2;
/** The two materials and the joints whose vertices each one holds. */
const PANTS_JOINTS = new Set(['Hips', 'LeftUpLeg', 'LeftLeg', 'RightUpLeg', 'RightLeg']);
const MATERIALS = [
  { name: 'Jacket', pbrMetallicRoughness: { baseColorFactor: [0.5, 0.5, 0.25, 1], metallicFactor: 0.375, roughnessFactor: 0.875 } },
  { name: 'Pants', pbrMetallicRoughness: { baseColorFactor: [0.25, 0.25, 0.125, 1], metallicFactor: 0.5, roughnessFactor: 0.75 }, doubleSided: true },
];
/** Each joint carries one small triangle at its place: these corners are added to the joint's place at rest. */
const TRIANGLE_CORNERS = [
  [0, 0, 0],
  [0.05, 0, 0],
  [0, 0.05, 0],
];
/** A vertex weighs this much on its joint and the rest on the joint's parent. */
const OWN_WEIGHT = 0.75;
const MESH_NORMAL = [0, 1, 0];
/** The source's own animation: the hips turn a little around y. */
const SOURCE_CLIP = { name: 'mixamo.com', times: [0, 1], rotations: [0, 0, 0, 1, 0, Math.sin(0.1), 0, Math.cos(0.1)] };

const meshOrigin = (): number[] => ROOT_OFFSET.map((value, axis) => value + MESH_TRANSLATION[axis]);

/** From model space to the mesh's own space: the inverse of the mesh node's world matrix. */
function toMeshSpace(point: readonly number[]): number[] {
  const [x, y, z] = point.map((value, axis) => (value - meshOrigin()[axis]) / MESH_SCALE);
  return [x, -z, y];
}

/** The mesh node's world matrix with the joint's world translation taken off: the joint's inverse bind matrix. */
function inverseBind(at: readonly number[]): number[] {
  const origin = meshOrigin();
  // Columns: the images of x, y and z under the turn, times the scale; then the translation.
  return [MESH_SCALE, 0, 0, 0, 0, 0, -MESH_SCALE, 0, 0, MESH_SCALE, 0, 0, ...origin.map((value, axis) => value - ROOT_OFFSET[axis] - at[axis]), 1];
}

/**
 * The small soldier: node 0 "RootNode" with the children "Soldier" (node 1, the skinned mesh) and the joints from
 * node 2 on, in the order of `joints`; one skin over the joints that `skinJoints` names (default: all), two
 * primitives with positions, normals, texture coordinates, joints and weights, and one animation "mixamo.com". Tests
 * may edit `builder.json` before `toGlb()`.
 */
export function smallSoldierBuilder(options: { joints?: readonly JointSpec[]; skinJoints?: readonly string[] } = {}): GltfBuilder {
  const joints = options.joints ?? SMALL_SOLDIER_JOINTS;
  const skinJoints = options.skinJoints ?? joints.map((joint) => joint.name);
  const nodeOf = new Map(joints.map((joint, index) => [joint.name, index + 2]));
  const builder = new GltfBuilder();
  builder.json.scene = 0;
  builder.json.scenes = [{ nodes: [0] }];
  const hips = joints.filter((joint) => joint.parent === null).map((joint) => nodeOf.get(joint.name) as number);
  builder.add('nodes', { name: 'RootNode', translation: ROOT_OFFSET, children: [1, ...hips] });
  builder.add('nodes', { name: 'Soldier', translation: MESH_TRANSLATION, rotation: MESH_ROTATION, scale: [MESH_SCALE, MESH_SCALE, MESH_SCALE], mesh: 0, skin: 0 });
  for (const joint of joints) {
    const parent = joints.find((candidate) => candidate.name === joint.parent);
    const node: Record<string, unknown> = {
      name: `${JOINT_PREFIX}${joint.name}`,
      translation: joint.at.map((value, axis) => value - (parent?.at[axis] ?? 0)),
    };
    const children = joints.filter((child) => child.parent === joint.name).map((child) => nodeOf.get(child.name) as number);
    if (children.length > 0) node.children = children;
    builder.add('nodes', node);
  }

  const skinned = joints.filter((joint) => skinJoints.includes(joint.name));
  const numberOf = new Map(skinned.map((joint, index) => [joint.name, index]));
  builder.add('skins', {
    joints: skinned.map((joint) => nodeOf.get(joint.name)),
    inverseBindMatrices: builder.addAccessor({ type: 'MAT4', componentType: FLOAT, values: skinned.flatMap((joint) => inverseBind(joint.at)) }),
  });

  const primitives = MATERIALS.map((material, index) => {
    builder.add('materials', material);
    const held = skinned.filter((joint) => PANTS_JOINTS.has(joint.name) === (material.name === 'Pants'));
    const corners = held.flatMap((joint) => TRIANGLE_CORNERS.map((corner) => ({ joint, point: corner.map((value, axis) => ROOT_OFFSET[axis] + joint.at[axis] + value) })));
    const parentNumber = (joint: JointSpec): number | undefined => (joint.parent === null ? undefined : numberOf.get(joint.parent));
    return {
      attributes: {
        POSITION: builder.addAccessor({ type: 'VEC3', componentType: FLOAT, values: corners.flatMap(({ point }) => toMeshSpace(point)) }),
        NORMAL: builder.addAccessor({ type: 'VEC3', componentType: FLOAT, values: corners.flatMap(() => MESH_NORMAL) }),
        TEXCOORD_0: builder.addAccessor({ type: 'VEC2', componentType: FLOAT, values: corners.flatMap(() => [0, 0]) }),
        JOINTS_0: builder.addAccessor({
          type: 'VEC4',
          componentType: UNSIGNED_BYTE,
          values: corners.flatMap(({ joint }) => [numberOf.get(joint.name) as number, parentNumber(joint) ?? 0, 0, 0]),
        }),
        WEIGHTS_0: builder.addAccessor({
          type: 'VEC4',
          componentType: FLOAT,
          values: corners.flatMap(({ joint }) => (parentNumber(joint) === undefined ? [1, 0, 0, 0] : [OWN_WEIGHT, 1 - OWN_WEIGHT, 0, 0])),
        }),
      },
      indices: builder.addAccessor({ type: 'SCALAR', componentType: UNSIGNED_SHORT, values: corners.map((_, corner) => corner) }),
      material: index,
    };
  });
  builder.add('meshes', { name: 'Soldier', primitives });

  const hipsNode = nodeOf.get('Hips');
  if (hipsNode !== undefined) {
    builder.add('animations', {
      name: SOURCE_CLIP.name,
      samplers: [
        {
          input: builder.addAccessor({ type: 'SCALAR', componentType: FLOAT, values: SOURCE_CLIP.times }),
          output: builder.addAccessor({ type: 'VEC4', componentType: FLOAT, values: SOURCE_CLIP.rotations }),
        },
      ],
      channels: [{ sampler: 0, target: { node: hipsNode, path: 'rotation' } }],
    });
  }
  return builder;
}
