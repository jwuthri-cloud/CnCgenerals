// The project's own animation clips and weapons for a soldier model on a skeleton with Mixamo joint names
// (docs/spike/asset-spec.md, section 12.2). The downloaded soldier has no weapon and only a standing clip that the
// project does not ship; this module gives it a rifle or a rocket launcher made of boxes, and the clips idle, walk and
// fire. A clip says where the weapon is; the arms are then solved so that the hands hold it.
//
// Axes of the rest pose (a T-pose): x = the soldier's left, y = up, z = front. A turn is a pair [axis, degrees] and
// follows the right-hand rule: a hanging limb goes forward with ['x', -a], a knee bends back with ['x', +k], the
// spine leans forward with ['x', +a], the body turns to its left with ['y', +a].
//
// Pure functions on plain data: the same asset gives the same numbers on every machine.
import { nodeWorldMatrices } from '../../src/assets/gltf/geometry.ts';

/** The kinds of soldier this module arms. */
export const SOLDIER_KINDS = ['rifle', 'rocket'];

/** Keys per second of every clip. A clip of n frames has its keys at 0, 1/30, ..., (n - 1)/30 seconds. */
export const SOLDIER_FPS = 30;

const JOINT_PREFIX = 'mixamorig:';
const DEGREES = Math.PI / 180;
const TURN = 2 * Math.PI;

// ---------------------------------------------------------------------------------------------------------------
// Vectors (three numbers) and quaternions (x, y, z, w).

const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const subtract = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const times = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const lengthOf = (a) => Math.hypot(a[0], a[1], a[2]);

function unit(a, what) {
  const length = lengthOf(a);
  if (!(length > 1e-9)) throw new Error(`soldier rig: ${what} has no direction`);
  return times(a, 1 / length);
}

const NO_TURN = [0, 0, 0, 1];

function multiply(a, b) {
  return [
    a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
    a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
    a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
  ];
}

const inverse = (q) => [-q[0], -q[1], -q[2], q[3]];

function normalized(q) {
  const length = Math.hypot(q[0], q[1], q[2], q[3]);
  return [q[0] / length, q[1] / length, q[2] / length, q[3] / length];
}

function aroundAxis(axis, degrees) {
  const half = (degrees * DEGREES) / 2;
  const sine = Math.sin(half);
  if (axis !== 'x' && axis !== 'y' && axis !== 'z') throw new Error(`soldier rig: unknown axis "${axis}"`);
  return [axis === 'x' ? sine : 0, axis === 'y' ? sine : 0, axis === 'z' ? sine : 0, Math.cos(half)];
}

/** One turn from a list of [axis, degrees] pairs, applied in list order. */
function turnOf(list) {
  return list.reduce((turn, [axis, degrees]) => multiply(aroundAxis(axis, degrees), turn), NO_TURN);
}

function rotate(q, v) {
  const u = [q[0], q[1], q[2]];
  const t = times(cross(u, v), 2);
  return add(add(v, times(t, q[3])), cross(u, t));
}

/** The shortest turn that takes the unit vector `from` to the unit vector `to`. */
function shortestTurn(from, to) {
  const cosine = dot(from, to);
  if (cosine < -0.999999) {
    // Opposite directions: half a circle around any axis at right angles to `from`.
    const axis = unit(cross(Math.abs(from[0]) < 0.9 ? [1, 0, 0] : [0, 1, 0], from), 'a turn axis');
    return [axis[0], axis[1], axis[2], 0];
  }
  const axis = cross(from, to);
  return normalized([axis[0], axis[1], axis[2], 1 + cosine]);
}

/** The rotation of a column-major 4 x 4 matrix without scale, 16 numbers from `offset`. */
function rotationOf(matrix, offset) {
  const m00 = matrix[offset], m10 = matrix[offset + 1], m20 = matrix[offset + 2];
  const m01 = matrix[offset + 4], m11 = matrix[offset + 5], m21 = matrix[offset + 6];
  const m02 = matrix[offset + 8], m12 = matrix[offset + 9], m22 = matrix[offset + 10];
  const trace = m00 + m11 + m22;
  if (trace > 0) {
    const s = Math.sqrt(trace + 1) * 2;
    return [(m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s, s / 4];
  }
  if (m00 > m11 && m00 > m22) {
    const s = Math.sqrt(1 + m00 - m11 - m22) * 2;
    return [s / 4, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s];
  }
  if (m11 > m22) {
    const s = Math.sqrt(1 + m11 - m00 - m22) * 2;
    return [(m01 + m10) / s, s / 4, (m12 + m21) / s, (m02 - m20) / s];
  }
  const s = Math.sqrt(1 + m22 - m00 - m11) * 2;
  return [(m02 + m20) / s, (m12 + m21) / s, s / 4, (m10 - m01) / s];
}

// ---------------------------------------------------------------------------------------------------------------
// The rig: the joints of the asset by short name ("RightHand" for the node "mixamorig:RightHand").

const ARMS = {
  right: { shoulder: 'RightArm', elbow: 'RightForeArm', wrist: 'RightHand' },
  left: { shoulder: 'LeftArm', elbow: 'LeftForeArm', wrist: 'LeftHand' },
};

/** Largest difference from 1 that a joint's scale may have: the solver treats joints as rigid. */
const SCALE_TOLERANCE = 1e-4;

/**
 * Rest position and rest rotation of every joint in model space, its parent joint, and its local rotation.
 * Throws when the skeleton is not one this module can pose.
 */
function createRig(asset) {
  const rest = nodeWorldMatrices(asset);
  const joints = new Map();
  asset.nodes.forEach((node, index) => {
    if (!node.name.startsWith(JOINT_PREFIX)) return;
    const name = node.name.slice(JOINT_PREFIX.length);
    if (joints.has(name)) throw new Error(`soldier rig: two joints are named "${node.name}"`);
    if (node.scale.some((value) => Math.abs(value - 1) > SCALE_TOLERANCE)) {
      throw new Error(`soldier rig: joint "${node.name}" has the scale ${node.scale.join(', ')}; joints must have scale 1`);
    }
    const parentNode = node.parent >= 0 ? asset.nodes[node.parent] : null;
    const parent = parentNode !== null && parentNode.name.startsWith(JOINT_PREFIX) ? parentNode.name.slice(JOINT_PREFIX.length) : null;
    // The solver places joints in file order, so a parent must come first.
    if (parent !== null && !joints.has(parent)) throw new Error(`soldier rig: joint "${node.name}" comes before its parent in the file`);
    joints.set(name, {
      index,
      parent,
      position: [rest[index * 16 + 12], rest[index * 16 + 13], rest[index * 16 + 14]],
      rotation: rotationOf(rest, index * 16),
      local: node.rotation,
    });
  });
  const roots = [...joints].filter(([, joint]) => joint.parent === null).map(([name]) => name);
  if (roots.length !== 1 || roots[0] !== 'Hips') {
    throw new Error(`soldier rig: the skeleton must have the one root joint "${JOINT_PREFIX}Hips", found ${roots.length === 0 ? 'no joints' : roots.join(', ')}`);
  }
  return { joints };
}

function jointOf(rig, name) {
  const joint = rig.joints.get(name);
  if (joint === undefined) throw new Error(`soldier rig: the skeleton has no joint "${JOINT_PREFIX}${name}"`);
  return joint;
}

// ---------------------------------------------------------------------------------------------------------------
// Weapons: boxes in the weapon's own axes (+z = muzzle, +y = up). The origin of the rifle is its grip; the origin of
// the launcher is the point that lies on the shoulder. `hands` says where each wrist is on the weapon, where the
// elbow points (`pole`, a direction in model axes), and the hand's fixed turn against the weapon.

const GUN_METAL = { name: 'Weapon_Gun', color: [0.012, 0.012, 0.014] };
const WOOD = { name: 'Weapon_Wood', color: [0.09, 0.045, 0.02] };
const TUBE_GREEN = { name: 'Weapon_Tube', color: [0.07, 0.09, 0.04] };

/** A box: centre, size and material; `tilt` turns it around its own x axis through its centre, in degrees. */
const box = (center, size, material, tilt = 0) => ({ center, size, material, tilt });

const WEAPONS = {
  rifle: {
    joint: 'RightHand',
    hands: {
      right: { wrist: [0, -0.03, -0.07], pole: [-0.6, -1, -0.5], hand: [['y', 85], ['x', -20]] },
      left: { wrist: [0.03, -0.035, 0.27], pole: [0.5, -1, 0.1], hand: [['y', -70], ['x', -10]] },
    },
    boxes: [
      box([0, 0.06, 0.1], [0.055, 0.1, 0.4], GUN_METAL), // receiver
      box([0, 0.075, 0.46], [0.03, 0.03, 0.34], GUN_METAL), // barrel
      box([0, 0.055, 0.36], [0.05, 0.07, 0.16], WOOD), // handguard
      box([0, 0.035, -0.2], [0.045, 0.1, 0.22], WOOD), // stock
      box([0, -0.06, 0.16], [0.04, 0.16, 0.07], GUN_METAL, -12), // magazine
      box([0, -0.045, 0], [0.035, 0.11, 0.045], GUN_METAL, 14), // grip
    ],
  },
  rocket: {
    joint: 'Spine2',
    hands: {
      right: { wrist: [0.02, -0.2, 0.3], pole: [-0.7, -1, 0.1], hand: [['y', 85], ['x', -60]] },
    },
    boxes: [
      box([0, 0, 0.12], [0.13, 0.13, 1.05], TUBE_GREEN), // tube
      box([0, 0, -0.46], [0.19, 0.19, 0.12], TUBE_GREEN), // rear flare
      box([0, 0, 0.66], [0.16, 0.16, 0.08], GUN_METAL), // muzzle ring
      box([0, -0.12, 0.3], [0.04, 0.14, 0.05], GUN_METAL), // grip
      box([0, 0.1, 0.22], [0.03, 0.07, 0.1], GUN_METAL), // sight
    ],
  },
};

/** The six faces of a box as corner numbers (bit 0 = +x, bit 1 = +y, bit 2 = +z), counter-clockwise from outside. */
const BOX_FACES = [
  { corners: [0, 4, 6, 2], normal: [-1, 0, 0] },
  { corners: [1, 3, 7, 5], normal: [1, 0, 0] },
  { corners: [0, 1, 5, 4], normal: [0, -1, 0] },
  { corners: [2, 6, 7, 3], normal: [0, 1, 0] },
  { corners: [0, 2, 3, 1], normal: [0, 0, -1] },
  { corners: [4, 5, 7, 6], normal: [0, 0, 1] },
];

/** The 24 vertices (four per face, so that faces stay flat) and 12 triangles of one box, in the weapon's axes. */
function boxGeometry({ center, size, tilt }) {
  const tiltTurn = aroundAxis('x', tilt);
  const positions = [];
  const normals = [];
  const indices = [];
  for (const face of BOX_FACES) {
    const first = positions.length;
    for (const corner of face.corners) {
      const offset = [0, 1, 2].map((axis) => (((corner >> axis) & 1) === 1 ? 0.5 : -0.5) * size[axis]);
      positions.push(add(center, rotate(tiltTurn, offset)));
      normals.push(rotate(tiltTurn, face.normal));
    }
    indices.push(first, first + 1, first + 2, first, first + 2, first + 3);
  }
  return { positions, normals, indices };
}

// ---------------------------------------------------------------------------------------------------------------
// Clips. A clip gives, for a phase from 0 to 1 (phase 0 and phase 1 are the same pose), the offset of the hips, the
// turns of the joints that it sets, and where the weapon is (`origin` in model space and its `turns`).

const wave = (phase) => Math.sin(TURN * phase);

/** The recoil: rises during the first 15% of the clip, then falls back to zero. */
const kickAt = (phase) => (phase < 0.15 ? phase / 0.15 : Math.max(0, 1 - (phase - 0.15) / 0.6));

/** How far the hips come up at each step of the walk. */
const WALK_BOB = 0.03;
const walkBobAt = (phase) => WALK_BOB * Math.abs(Math.cos(TURN * phase));

/** The walk of both soldiers: a leg bends its knee while it comes forward and is straight while it pushes back. */
function setWalkingLegs(turns, phase) {
  const stride = 30 * wave(phase);
  const kneeLeft = 46 * Math.max(0, Math.cos(TURN * phase));
  const kneeRight = 46 * Math.max(0, -Math.cos(TURN * phase));
  turns.LeftUpLeg = [['x', -stride - 0.35 * kneeLeft]];
  turns.LeftLeg = [['x', kneeLeft]];
  turns.RightUpLeg = [['x', stride - 0.35 * kneeRight]];
  turns.RightLeg = [['x', kneeRight]];
}

/** The legs of a soldier who stands firm to fire: left foot forward, right foot back with a bent knee. */
const FIRING_LEGS = { LeftUpLeg: [['x', -15]], RightUpLeg: [['x', 11]], RightLeg: [['x', 9]] };

/** The chest turns the left shoulder forward so that the left hand reaches the rifle; the neck turns the head back. */
const BLADE = -18;
/** The rifle at low ready: muzzle down by this many degrees, the grip this far below and in front of the shoulder. */
const READY = { down: 38, drop: 0.33, forward: 0.2 };
/** The rifle at the shoulder, level. */
const AIMED = { drop: 0.1, forward: 0.36 };

/** The rifle, given from the right shoulder joint of the rest pose. */
function rifleAt(rig, down, drop, forward) {
  const shoulder = jointOf(rig, 'RightArm').position;
  return { origin: [shoulder[0] + 0.03, shoulder[1] - drop, shoulder[2] + forward], turns: [['x', down]] };
}

/**
 * The launcher lies level on the right shoulder and moves with the hips. Its geometry is rigid to the chest, so a
 * clip of the rocket soldier must not turn the spine, and must not turn the launcher: the hand would leave it.
 */
function launcherAt(rig, hips) {
  const shoulder = jointOf(rig, 'RightArm').position;
  return { origin: [shoulder[0] - 0.02, shoulder[1] + 0.13 + hips[1], shoulder[2] + hips[2]], turns: [] };
}

/** The rocket soldier's left arm hangs; `swing` moves it forward, in degrees. */
const hangingLeftArm = (swing, bend) => ({ LeftArm: [['z', -76], ['x', -6 - swing]], LeftForeArm: [['y', -bend]] });

const CLIPS = {
  rifle: [
    {
      name: 'idle',
      frames: 33,
      pose(rig, phase) {
        const breath = wave(phase);
        return {
          hips: [0, -0.004 * (1 + breath), 0],
          turns: { Spine1: [['x', 2 + 1.2 * breath]], Spine2: [['y', BLADE]], Neck: [['y', -BLADE]], Head: [['y', 9 * breath]] },
          weapon: rifleAt(rig, READY.down + 2 * breath, READY.drop, READY.forward),
        };
      },
    },
    {
      // Short and wide, so that the feet keep up with a soldier who marches about three tiles per second.
      name: 'walk',
      frames: 14,
      pose(rig, phase) {
        const turns = { Spine: [['x', 7]], Spine2: [['y', BLADE - 4 * wave(phase)]], Neck: [['y', -BLADE]] };
        setWalkingLegs(turns, phase);
        const bob = walkBobAt(phase);
        return {
          hips: [0, bob - WALK_BOB, 0],
          turns,
          weapon: rifleAt(rig, READY.down, READY.drop + WALK_BOB - bob, READY.forward + 0.03),
        };
      },
    },
    {
      name: 'fire',
      frames: 12,
      pose(rig, phase) {
        const kick = kickAt(phase);
        return {
          hips: [0, 0.015, -0.012 * kick],
          turns: { ...FIRING_LEGS, Spine: [['x', 6 - 5 * kick]], Spine2: [['y', BLADE]], Neck: [['y', -BLADE], ['x', 6]] },
          weapon: rifleAt(rig, -3 * kick, AIMED.drop, AIMED.forward - 0.025 * kick),
        };
      },
    },
  ],
  rocket: [
    {
      name: 'idle',
      frames: 33,
      pose(rig, phase) {
        const breath = wave(phase);
        const hips = [0, -0.004 * (1 + breath), 0];
        return { hips, turns: { ...hangingLeftArm(0, 18), Head: [['y', 8 * breath]] }, weapon: launcherAt(rig, hips) };
      },
    },
    {
      name: 'walk',
      frames: 14,
      pose(rig, phase) {
        const turns = hangingLeftArm(24 * wave(phase), 24);
        setWalkingLegs(turns, phase);
        const hips = [0, walkBobAt(phase) - WALK_BOB, 0];
        return { hips, turns, weapon: launcherAt(rig, hips) };
      },
    },
    {
      name: 'fire',
      frames: 12,
      pose(rig, phase) {
        const kick = kickAt(phase);
        const hips = [0, 0.009, -0.05 * kick];
        const turns = { ...FIRING_LEGS, LeftArm: [['z', -70], ['x', 14]], LeftForeArm: [['y', -30]] };
        return { hips, turns, weapon: launcherAt(rig, hips) };
      },
    },
  ],
};

// ---------------------------------------------------------------------------------------------------------------
// The solver.

/**
 * Solves one pose. A joint's turn is given in the axes of the rest pose, as if its parents were at rest; the turns of
 * its parents then carry it. Returns, per joint by name: `world`, the turn of the whole joint against the rest pose;
 * `position`, where the joint is; and `local`, the local rotation of every joint that is not at rest.
 */
function solvePose(rig, kind, pose) {
  const turn = new Map(Object.entries(pose.turns).map(([name, list]) => [name, turnOf(list)]));
  for (const name of turn.keys()) jointOf(rig, name);
  const world = new Map();
  const position = new Map();

  const place = (name) => {
    const joint = jointOf(rig, name);
    const own = turn.get(name) ?? NO_TURN;
    if (joint.parent === null) {
      world.set(name, own);
      position.set(name, add(joint.position, pose.hips));
      return;
    }
    const parentWorld = world.get(joint.parent);
    world.set(name, multiply(parentWorld, own));
    position.set(name, add(position.get(joint.parent), rotate(parentWorld, subtract(joint.position, jointOf(rig, joint.parent).position))));
  };
  const placeAll = () => {
    for (const name of rig.joints.keys()) place(name);
  };
  /** Sets the turn of a joint so that the whole joint is turned by `value` against the rest pose. */
  const setWorld = (name, value) => {
    turn.set(name, multiply(inverse(world.get(jointOf(rig, name).parent)), value));
    place(name);
  };
  /** Two-bone reach: the wrist goes to `target`, or as near as the arm is long; the elbow points towards `pole`. */
  const reach = (arm, target, pole) => {
    const { shoulder, elbow, wrist } = ARMS[arm];
    const shoulderRest = jointOf(rig, shoulder).position;
    const elbowRest = jointOf(rig, elbow).position;
    const wristRest = jointOf(rig, wrist).position;
    const upper = lengthOf(subtract(elbowRest, shoulderRest));
    const lower = lengthOf(subtract(wristRest, elbowRest));
    const shoulderAt = position.get(shoulder);
    const along = unit(subtract(target, shoulderAt), `the reach of the ${arm} arm`);
    // An arm that is fully straight has no elbow direction, so it stays a little bent.
    const span = Math.min(lengthOf(subtract(target, shoulderAt)), 0.999 * (upper + lower));
    const toElbow = (upper * upper - lower * lower + span * span) / (2 * span);
    const out = Math.sqrt(Math.max(0, upper * upper - toElbow * toElbow));
    const side = unit(subtract(pole, times(along, dot(pole, along))), `the elbow direction of the ${arm} arm`);
    const elbowAt = add(shoulderAt, add(times(along, toElbow), times(side, out)));
    const wristAt = add(shoulderAt, times(along, span));
    setWorld(shoulder, shortestTurn(unit(subtract(elbowRest, shoulderRest), 'an upper arm'), unit(subtract(elbowAt, shoulderAt), 'an upper arm')));
    place(elbow);
    setWorld(elbow, shortestTurn(unit(subtract(wristRest, elbowRest), 'a forearm'), unit(subtract(wristAt, elbowAt), 'a forearm')));
  };

  placeAll();
  const aim = turnOf(pose.weapon.turns);
  for (const [arm, hold] of Object.entries(WEAPONS[kind].hands)) {
    reach(arm, add(pose.weapon.origin, rotate(aim, hold.wrist)), hold.pole);
    // The hand keeps one fixed turn against the weapon, so a weapon that is rigid to the hand does not slip.
    setWorld(ARMS[arm].wrist, multiply(aim, turnOf(hold.hand)));
  }
  placeAll();

  const local = new Map();
  for (const [name, value] of turn) {
    const joint = jointOf(rig, name);
    local.set(name, normalized(multiply(joint.local, multiply(inverse(joint.rotation), multiply(value, joint.rotation)))));
  }
  return { world, position, local };
}

function clipsOf(kind) {
  if (!SOLDIER_KINDS.includes(kind)) throw new Error(`soldier rig: unknown soldier kind "${kind}" (known: ${SOLDIER_KINDS.join(', ')})`);
  return CLIPS[kind];
}

/**
 * The animation of one clip: a translation channel for the hips and a rotation channel for every joint it turns. The
 * report line gives, per hand, how far the wrist stays from its place on the drawn weapon (`drawn`, of drawnWeapon).
 */
function animationOf(asset, rig, kind, clip, drawn, report) {
  const hips = jointOf(rig, 'Hips');
  const hipsRest = asset.nodes[hips.index].translation;
  const keyTimes = Float32Array.from({ length: clip.frames }, (_, frame) => frame / SOLDIER_FPS);
  const hipsKeys = [];
  const keysByJoint = new Map();
  const worstMiss = {};
  for (let frame = 0; frame < clip.frames; frame++) {
    const pose = clip.pose(rig, frame / (clip.frames - 1));
    const solved = solvePose(rig, kind, pose);
    hipsKeys.push(add(hipsRest, pose.hips));
    for (const [name, rotation] of solved.local) {
      if (!keysByJoint.has(name)) keysByJoint.set(name, []);
      keysByJoint.get(name)[frame] = rotation;
    }
    // The drawn weapon is rigid to its joint: a place on it moves exactly as that joint moves.
    const jointAt = solved.position.get(drawn.jointName);
    const jointTurn = solved.world.get(drawn.jointName);
    for (const [arm, place] of drawn.handPlaces) {
      const placeAt = add(jointAt, rotate(jointTurn, subtract(place, drawn.joint.position)));
      const distance = lengthOf(subtract(solved.position.get(ARMS[arm].wrist), placeAt));
      worstMiss[arm] = Math.max(worstMiss[arm] ?? 0, distance);
    }
  }
  const channels = [{ node: hips.index, path: 'translation', interpolation: 'LINEAR', times: keyTimes, values: Float32Array.from(hipsKeys.flat()) }];
  for (const [name, keys] of keysByJoint) {
    for (let frame = 0; frame < clip.frames; frame++) {
      if (keys[frame] === undefined) throw new Error(`soldier rig: clip "${clip.name}" of the ${kind} soldier sets joint "${name}" in some frames only`);
      // q and -q are the same rotation; neighbouring keys stay on the same side so that a blend takes the short way.
      if (frame > 0 && keys[frame].reduce((sum, value, i) => sum + value * keys[frame - 1][i], 0) < 0) keys[frame] = keys[frame].map((value) => -value);
    }
    channels.push({ node: jointOf(rig, name).index, path: 'rotation', interpolation: 'LINEAR', times: keyTimes, values: Float32Array.from(keys.flat()) });
  }
  const misses = Object.entries(worstMiss).map(([arm, distance]) => `${arm} hand ${distance.toFixed(3)}`).join(', ');
  report.push(`${clip.name}: ${clip.frames} frames, ${channels.length} channels; furthest from its place on the drawn weapon: ${misses}`);
  return { name: clip.name, duration: (clip.frames - 1) / SOLDIER_FPS, channels };
}

/**
 * Where the weapon is drawn: it is put where the first frame of the first clip holds it, and then carried back with its
 * joint to the rest pose. Returns the joint (`jointName`, `joint`), `toRest` and `directionToRest`, which take a
 * point and a direction in the weapon's axes to model space for the rest pose, and `handPlaces`, the place of each
 * wrist on the drawn weapon in that space, as [arm, place] pairs.
 */
function drawnWeapon(rig, kind) {
  const weapon = WEAPONS[kind];
  const pose = clipsOf(kind)[0].pose(rig, 0);
  const solved = solvePose(rig, kind, pose);
  const joint = jointOf(rig, weapon.joint);
  const aim = turnOf(pose.weapon.turns);
  const back = inverse(solved.world.get(weapon.joint));
  const jointAt = solved.position.get(weapon.joint);
  const toRest = (point) => add(joint.position, rotate(back, subtract(add(pose.weapon.origin, rotate(aim, point)), jointAt)));
  const directionToRest = (direction) => rotate(back, rotate(aim, direction));
  const handPlaces = Object.entries(weapon.hands).map(([arm, hold]) => [arm, toRest(hold.wrist)]);
  return { jointName: weapon.joint, joint, toRest, directionToRest, handPlaces };
}

/** The weapon's boxes, one part per material, with points and directions taken from the weapon's axes by `place` and `turn`. */
function weaponGeometry(kind, place, turn) {
  const parts = [];
  for (const boxSpec of WEAPONS[kind].boxes) {
    let part = parts.find((candidate) => candidate.name === boxSpec.material.name);
    if (part === undefined) {
      part = { name: boxSpec.material.name, color: [...boxSpec.material.color], positions: [], normals: [], indices: [] };
      parts.push(part);
    }
    const geometry = boxGeometry(boxSpec);
    const first = part.positions.length / 3;
    for (const point of geometry.positions) part.positions.push(...place(point));
    for (const normal of geometry.normals) part.normals.push(...turn(normal));
    for (const index of geometry.indices) part.indices.push(first + index);
  }
  return parts;
}

/** The weapon as geometry that is rigid to one joint, in model space for the rest pose. */
function weaponOf(kind, drawn) {
  return { joint: drawn.joint.index, parts: weaponGeometry(kind, drawn.toRest, drawn.directionToRest) };
}

/**
 * The weapon of `kind` ("rifle" or "rocket") for a skeleton that this module does not pose (asset-spec section 15.2):
 * its boxes turned by `turns` (a list of [axis, degrees] in the weapon's axes, applied in list order) and moved to
 * `origin`. Returns the parts in the shape of buildSoldier's `weapon.parts`.
 */
export function weaponParts(kind, origin, turns) {
  if (!SOLDIER_KINDS.includes(kind)) throw new Error(`soldier rig: unknown soldier kind "${kind}" (known: ${SOLDIER_KINDS.join(', ')})`);
  const aim = turnOf(turns);
  return weaponGeometry(kind, (point) => add(origin, rotate(aim, point)), (direction) => rotate(aim, direction));
}

/**
 * Clips and weapon of a soldier of `kind` ("rifle" or "rocket") for the skeleton of `asset`, a parsed glTF file whose
 * joints are named "mixamorig:<Name>".
 *
 * Returns:
 * - `animations`: the clips idle, walk and fire in that order, in the shape of the reader's GltfAnimation (keys at
 *   SOLDIER_FPS; the last key of a clip repeats the first, so a clip loops);
 * - `weapon`: `joint`, the node index of the joint that carries the weapon, and `parts`, one per material: `name`,
 *   `color` (linear RGB), `positions` and unit `normals` (three numbers per vertex, in model space for the rest
 *   pose) and `indices` (counter-clockwise triangles);
 * - `report`: one line per clip for the tool's output.
 */
export function buildSoldier(asset, kind) {
  const clips = clipsOf(kind);
  const rig = createRig(asset);
  const drawn = drawnWeapon(rig, kind);
  const report = [];
  const animations = clips.map((clip) => animationOf(asset, rig, kind, clip, drawn, report));
  return { animations, weapon: weaponOf(kind, drawn), report };
}
