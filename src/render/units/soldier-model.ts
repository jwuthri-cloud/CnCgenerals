// The soldier: low-poly body on a seven-bone skeleton, three looping clips, baked to vertex-animation data.
// The model faces +X, stands on y = 0 and is about 0.8 units tall (infantry.ts draws it scaled up).
import '@babylonjs/core/Animations/animatable.js';
import { Scene } from '@babylonjs/core/scene.js';
import { Skeleton } from '@babylonjs/core/Bones/skeleton.js';
import { Bone } from '@babylonjs/core/Bones/bone.js';
import { Animation } from '@babylonjs/core/Animations/animation.js';
import { AnimationRange } from '@babylonjs/core/Animations/animationRange.js';
import { TargetCamera } from '@babylonjs/core/Cameras/targetCamera.js';
import { VertexAnimationBaker } from '@babylonjs/core/BakedVertexAnimation/vertexAnimationBaker.js';
import { Matrix, Vector3 } from '@babylonjs/core/Maths/math.vector.js';
import type { VertexData } from '@babylonjs/core/Meshes/mesh.vertexData.js';
import { box, cylinder, mergeShapes, rigidToBone, type Placement, type Rgb, type Vec3 } from './shapes.ts';
import { clipCycleSeconds } from './baked-clips.ts';

const BONE_PELVIS = 0;
const BONE_TORSO = 1;
const BONE_HEAD = 2;
const BONE_ARM_LEFT = 3;
const BONE_ARM_RIGHT = 4;
const BONE_LEG_LEFT = 5;
const BONE_LEG_RIGHT = 6;

type BoneSpec = {
  readonly name: string;
  /** Index of the parent bone, -1 for the root. Parents come before their children. */
  readonly parent: number;
  /** Joint position relative to the parent joint. */
  readonly offset: Vec3;
};

const PELVIS_HEIGHT = 0.34;

const BONES: readonly BoneSpec[] = [
  { name: 'pelvis', parent: -1, offset: [0, PELVIS_HEIGHT, 0] },
  { name: 'torso', parent: BONE_PELVIS, offset: [0, 0.06, 0] },
  { name: 'head', parent: BONE_TORSO, offset: [0, 0.24, 0] },
  { name: 'arm-left', parent: BONE_TORSO, offset: [0, 0.2, 0.17] },
  { name: 'arm-right', parent: BONE_TORSO, offset: [0, 0.2, -0.17] },
  { name: 'leg-left', parent: BONE_PELVIS, offset: [0, 0, 0.07] },
  { name: 'leg-right', parent: BONE_PELVIS, offset: [0, 0, -0.07] },
];

export function createSoldierSkeleton(scene: Scene, name: string): Skeleton {
  const skeleton = new Skeleton(name, name, scene);
  BONES.forEach((spec, index) => {
    const parent = spec.parent < 0 ? null : skeleton.bones[spec.parent];
    if (parent === undefined) {
      throw new Error(`soldier bone ${spec.name}: parent ${spec.parent} is not defined before it`);
    }
    const [x, y, z] = spec.offset;
    new Bone(spec.name, skeleton, parent, Matrix.Translation(x, y, z), null, null, index);
  });
  return skeleton;
}

// ---------------------------------------------------------------------------------------------------------------
// Geometry: a team-coloured mesh and a neutral mesh per soldier kind, every shape rigid to one bone.

const TEAM_LIGHT: Rgb = [1, 1, 1];
const TEAM_MID: Rgb = [0.86, 0.86, 0.86];
const TEAM_SHADE: Rgb = [0.72, 0.72, 0.72];
/** Distance from the shoulder joint to the hand: the arm boxes below reach 0.23 under the joint. */
const ARM_LENGTH = 0.23;
/** The rifle sits between the right arm (z = -0.17) and the body's centre line. */
const RIFLE_SIDE = -0.06;
const SKIN: Rgb = [0.86, 0.66, 0.5];
const BOOT: Rgb = [0.12, 0.11, 0.1];
const GUN: Rgb = [0.14, 0.14, 0.15];
const LAUNCHER: Rgb = [0.27, 0.3, 0.22];

export type SoldierModel = {
  readonly team: VertexData;
  readonly neutral: VertexData;
};

/** Model-space position of a bone's joint in the rest pose. */
function jointPosition(bone: number): Vec3 {
  let x = 0;
  let y = 0;
  let z = 0;
  for (let b = bone; b >= 0; b = BONES[b].parent) {
    const [dx, dy, dz] = BONES[b].offset;
    x += dx;
    y += dy;
    z += dz;
  }
  return [x, y, z];
}

function boneBox(bone: number, size: Vec3, color: Rgb, placement: Placement): VertexData {
  return rigidToBone(box(size[0], size[1], size[2], color, placement), bone);
}

function teamBody(): VertexData[] {
  return [
    boneBox(BONE_PELVIS, [0.15, 0.1, 0.24], TEAM_SHADE, { at: [0, 0.37, 0] }),
    boneBox(BONE_TORSO, [0.18, 0.24, 0.28], TEAM_LIGHT, { at: [0, 0.52, 0] }),
    boneBox(BONE_HEAD, [0.17, 0.07, 0.17], TEAM_LIGHT, { at: [0, 0.78, 0] }),
    boneBox(BONE_ARM_LEFT, [0.09, 0.24, 0.09], TEAM_MID, { at: [0, 0.49, 0.17] }),
    boneBox(BONE_ARM_RIGHT, [0.09, 0.24, 0.09], TEAM_MID, { at: [0, 0.49, -0.17] }),
    boneBox(BONE_LEG_LEFT, [0.11, 0.28, 0.1], TEAM_SHADE, { at: [0, 0.2, 0.07] }),
    boneBox(BONE_LEG_RIGHT, [0.11, 0.28, 0.1], TEAM_SHADE, { at: [0, 0.2, -0.07] }),
  ];
}

function neutralBody(): VertexData[] {
  return [
    boneBox(BONE_HEAD, [0.13, 0.13, 0.13], SKIN, { at: [0, 0.7, 0] }),
    boneBox(BONE_LEG_LEFT, [0.15, 0.06, 0.11], BOOT, { at: [0.02, 0.03, 0.07] }),
    boneBox(BONE_LEG_RIGHT, [0.15, 0.06, 0.11], BOOT, { at: [0.02, 0.03, -0.07] }),
  ];
}

/**
 * The rifle is rigid to the right arm, so the fire clip lifts it to the shoulder. Shapes are placed in the rest
 * pose (arms hanging), so the rifle is modelled at the end of the hanging arm, turned by -RIFLE_LEVEL_ARM_ANGLE:
 * at that arm angle (the fire pose) it is level, and at ARM_HOLD it points slightly down (low ready).
 */
function rifle(): VertexData[] {
  const [, shoulderY] = jointPosition(BONE_ARM_RIGHT);
  const handY = shoulderY - ARM_LENGTH;
  const tilt = -RIFLE_LEVEL_ARM_ANGLE;
  // The grip hangs below the rifle's centre, along the rifle's own down axis.
  const gripDrop = 0.05;
  const rotate: Vec3 = [0, 0, tilt];
  return [
    boneBox(BONE_ARM_RIGHT, [0.46, 0.05, 0.05], GUN, { at: [0, handY, RIFLE_SIDE], rotate }),
    boneBox(BONE_ARM_RIGHT, [0.05, 0.08, 0.04], GUN, {
      at: [gripDrop * Math.sin(tilt), handY - gripDrop * Math.cos(tilt), RIFLE_SIDE],
      rotate,
    }),
  ];
}

export function buildRifleman(): SoldierModel {
  return {
    team: mergeShapes(teamBody()),
    neutral: mergeShapes([...neutralBody(), ...rifle()]),
  };
}

export function buildRocketSoldier(): SoldierModel {
  return {
    team: mergeShapes([...teamBody(), boneBox(BONE_TORSO, [0.1, 0.2, 0.2], TEAM_MID, { at: [-0.14, 0.54, 0] })]),
    neutral: mergeShapes([
      ...neutralBody(),
      rigidToBone(cylinder(0.1, 0.62, 8, 'x', LAUNCHER, { at: [0.04, 0.68, -0.15] }), BONE_TORSO),
      boneBox(BONE_TORSO, [0.06, 0.1, 0.04], GUN, { at: [0.12, 0.6, -0.15] }),
    ]),
  };
}

// ---------------------------------------------------------------------------------------------------------------
// Clips. Joint angles are rotations around Z: positive turns a hanging limb forward (+X).

type Pose = {
  bob: number;
  lean: number;
  headTurn: number;
  armLeft: number;
  armRight: number;
  legLeft: number;
  legRight: number;
};

export type Clip = {
  readonly name: string;
  /** First frame in the baked texture. */
  readonly start: number;
  /** Baked frames, both ends included. The last frame repeats the first so that the loop is seamless. */
  readonly frames: number;
};

type ClipDefinition = {
  readonly name: string;
  readonly frames: number;
  /** Writes the pose at `phase` in [0, 1]; phase 0 and 1 give the same pose. */
  pose(phase: number, out: Pose): void;
};

export const CLIP_FRAME_RATE = 30;

const ARM_HOLD = 1.15;
/** Arm angle of the fire pose (1.5 minus about half of the recoil kick), where the rifle is level. */
const RIFLE_LEVEL_ARM_ANGLE = 1.43;
const TURN = 2 * Math.PI;

const CLIP_DEFINITIONS: readonly ClipDefinition[] = [
  {
    name: 'idle',
    frames: 33,
    pose(phase, out) {
      const breath = Math.sin(TURN * phase);
      setPose(out, 0, 0.03 * breath, 0.12 * breath, ARM_HOLD + 0.04 * breath, ARM_HOLD + 0.04 * breath, 0, 0);
    },
  },
  {
    // Short and wide enough that the feet keep up with a marching rifleman (about 3 tiles per second).
    name: 'walk',
    frames: 14,
    pose(phase, out) {
      const stride = Math.sin(TURN * phase);
      const bob = 0.025 * Math.abs(Math.cos(TURN * phase));
      setPose(out, bob, -0.12, 0, ARM_HOLD - 0.08 * stride, ARM_HOLD + 0.08 * stride, 0.7 * stride, -0.7 * stride);
    },
  },
  {
    name: 'fire',
    frames: 12,
    pose(phase, out) {
      const kick = phase < 0.15 ? phase / 0.15 : Math.max(0, 1 - (phase - 0.15) / 0.6);
      const aim = 1.5 - 0.15 * kick;
      setPose(out, 0, 0.1 * kick, 0, aim, aim, 0.15, -0.15);
    },
  },
];

function setPose(
  out: Pose,
  bob: number,
  lean: number,
  headTurn: number,
  armLeft: number,
  armRight: number,
  legLeft: number,
  legRight: number,
): void {
  out.bob = bob;
  out.lean = lean;
  out.headTurn = headTurn;
  out.armLeft = armLeft;
  out.armRight = armRight;
  out.legLeft = legLeft;
  out.legRight = legRight;
}

function layOutClips(definitions: readonly ClipDefinition[]): Clip[] {
  let start = 0;
  return definitions.map(({ name, frames }) => {
    const clip = { name, start, frames };
    start += frames;
    return clip;
  });
}

/** Clips in baked order: idle, walk, fire. */
export const CLIPS: readonly Clip[] = layOutClips(CLIP_DEFINITIONS);
export const [CLIP_IDLE, CLIP_WALK, CLIP_FIRE] = CLIPS as [Clip, Clip, Clip];

/**
 * Seconds after which every clip is back at the same frame. The shader plays a clip of n frames in n / rate
 * seconds, so shifting the animation time by this period changes no frame; it keeps the time small for float32.
 */
export const CLIP_CYCLE_SECONDS = clipCycleSeconds(CLIPS, CLIP_FRAME_RATE);

/** Bone channels of the clips: which pose value drives which bone property. */
const CHANNELS: readonly { bone: number; property: 'position' | 'rotation'; value(pose: Pose): Vector3 }[] = [
  { bone: BONE_PELVIS, property: 'position', value: (pose) => new Vector3(0, PELVIS_HEIGHT + pose.bob, 0) },
  { bone: BONE_TORSO, property: 'rotation', value: (pose) => new Vector3(0, 0, pose.lean) },
  { bone: BONE_HEAD, property: 'rotation', value: (pose) => new Vector3(0, pose.headTurn, 0) },
  { bone: BONE_ARM_LEFT, property: 'rotation', value: (pose) => new Vector3(0, 0, pose.armLeft) },
  { bone: BONE_ARM_RIGHT, property: 'rotation', value: (pose) => new Vector3(0, 0, pose.armRight) },
  { bone: BONE_LEG_LEFT, property: 'rotation', value: (pose) => new Vector3(0, 0, pose.legLeft) },
  { bone: BONE_LEG_RIGHT, property: 'rotation', value: (pose) => new Vector3(0, 0, pose.legRight) },
];

/** Adds one key per baked frame for every channel. */
function addClipAnimations(skeleton: Skeleton): void {
  const keys = CHANNELS.map(() => [] as { frame: number; value: Vector3 }[]);
  const pose: Pose = { bob: 0, lean: 0, headTurn: 0, armLeft: 0, armRight: 0, legLeft: 0, legRight: 0 };
  CLIP_DEFINITIONS.forEach((definition, clipIndex) => {
    const clip = CLIPS[clipIndex];
    for (let frame = 0; frame < clip.frames; frame++) {
      definition.pose(frame / (clip.frames - 1), pose);
      CHANNELS.forEach((channel, channelIndex) => {
        keys[channelIndex].push({ frame: clip.start + frame, value: channel.value(pose) });
      });
    }
  });
  CHANNELS.forEach((channel, channelIndex) => {
    const animation = new Animation(
      `${BONES[channel.bone].name}-${channel.property}`,
      channel.property,
      CLIP_FRAME_RATE,
      Animation.ANIMATIONTYPE_VECTOR3,
      Animation.ANIMATIONLOOPMODE_CONSTANT,
    );
    animation.setKeys(keys[channelIndex]);
    skeleton.bones[channel.bone].animations.push(animation);
  });
}

/**
 * Bakes all clips into vertex-animation data: one row of bone matrices per frame, rows in CLIPS order.
 *
 * The baker steps the skeleton through scene animations and scene.render(), so it runs on a throwaway virtual
 * scene (not registered on the engine, nothing drawn) instead of rendering the game scene once per frame.
 */
export function bakeSoldierClips(scene: Scene): Float32Array {
  const bakeScene = new Scene(scene.getEngine(), { virtual: true });
  try {
    bakeScene.autoClear = false;
    bakeScene.autoClearDepthAndStencil = false;
    new TargetCamera('soldier-bake-camera', Vector3.Zero(), bakeScene);
    const skeleton = createSoldierSkeleton(bakeScene, 'soldier-bake');
    addClipAnimations(skeleton);
    const ranges = CLIPS.map((clip) => new AnimationRange(clip.name, clip.start, clip.start + clip.frames - 1));
    const data = new VertexAnimationBaker(bakeScene, skeleton).bakeVertexDataSync(ranges, false);
    if (!(data instanceof Float32Array)) {
      throw new Error('soldier bake: expected full-float vertex animation data');
    }
    return data;
  } finally {
    bakeScene.dispose();
  }
}
