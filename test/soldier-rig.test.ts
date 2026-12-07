// The soldier's clips and weapons, tools/lib/soldier-rig.mjs (docs/spike/asset-spec.md, sections 12.2 and 12.9): on a
// small skinned asset with Mixamo joint names, and on the downloaded soldier when it is on this machine: clip names,
// frame counts, key times, loops, quaternions, the weapon's joint, parts, counts, normals and winding; the report's
// right-hand distance against the drawn weapon; the same input gives the same numbers; every error.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { nodeWorldMatrices, parseGlb, type GltfAnimation, type GltfAsset } from '../src/assets/gltf/index.ts';
import { JOINT_PREFIX, SMALL_SOLDIER_JOINTS, smallSoldierBuilder, withoutJoint } from './helpers/small-soldier.ts';

type WeaponPart = { name: string; color: number[]; positions: number[]; normals: number[]; indices: number[] };
type Soldier = { animations: GltfAnimation[]; weapon: { joint: number; parts: WeaponPart[] }; report: string[] };
type SoldierRigModule = {
  SOLDIER_KINDS: string[];
  SOLDIER_FPS: number;
  buildSoldier(asset: GltfAsset, kind: string): Soldier;
};

// The rig is plain JavaScript under tools/; load it by URL so that the type-check skips it.
const RIG_URL = new URL('../tools/lib/soldier-rig.mjs', import.meta.url).href;
const { SOLDIER_KINDS, SOLDIER_FPS, buildSoldier } = (await import(RIG_URL)) as SoldierRigModule;

const ROOT = join(import.meta.dirname, '..');
const DOWNLOADED_SOLDIER = join(ROOT, 'assets', 'incoming', 'soldier-jtoastie', 'soldier.glb');

const CLIPS = [
  { name: 'idle', frames: 33 },
  { name: 'walk', frames: 14 },
  { name: 'fire', frames: 12 },
];
/** Per kind: the joint that carries the weapon, and its parts with their vertex and triangle counts. */
const WEAPONS: Record<string, { joint: string; parts: { name: string; vertices: number; triangles: number }[] }> = {
  rifle: {
    joint: 'RightHand',
    parts: [
      { name: 'Weapon_Gun', vertices: 96, triangles: 48 },
      { name: 'Weapon_Wood', vertices: 48, triangles: 24 },
    ],
  },
  rocket: {
    joint: 'Spine2',
    parts: [
      { name: 'Weapon_Tube', vertices: 48, triangles: 24 },
      { name: 'Weapon_Gun', vertices: 72, triangles: 36 },
    ],
  },
};
/** Key values are 32-bit floats; a loop's last key repeats its first one up to this difference. */
const LOOP_TOLERANCE = 1e-6;
const UNIT_TOLERANCE = 1e-6;
/** Vertices of one weapon box: six faces of four vertices. A part holds its boxes one after the other. */
const BOX_VERTICES = 24;
/** The report gives a hand's distance with three decimals. */
const REPORT_ROUNDING = 0.0005 + 1e-6;
const RIGHT_HAND_REPORT = /right hand (\d+\.\d{3})/;

const smallAsset = (options?: Parameters<typeof smallSoldierBuilder>[0]): GltfAsset => parseGlb(smallSoldierBuilder(options).toGlb());

function vector(values: readonly number[], index: number): number[] {
  return [values[index * 3], values[index * 3 + 1], values[index * 3 + 2]];
}

function checkClips(asset: GltfAsset, soldier: Soldier, kind: string): void {
  assert.deepEqual(
    soldier.animations.map((animation) => animation.name),
    CLIPS.map((clip) => clip.name),
  );
  soldier.animations.forEach((animation, index) => {
    const { frames } = CLIPS[index];
    const where = `${kind} ${animation.name}`;
    assert.equal(animation.duration, (frames - 1) / SOLDIER_FPS, where);
    const [hips, ...turns] = animation.channels;
    assert.deepEqual([asset.nodes[hips.node].name, hips.path], [`${JOINT_PREFIX}Hips`, 'translation'], `${where}: the first channel moves the hips`);
    assert.ok(turns.length > 0 && turns.every((channel) => channel.path === 'rotation'), `${where}: the other channels turn joints`);
    assert.equal(new Set(animation.channels.map((channel) => `${channel.node} ${channel.path}`)).size, animation.channels.length, `${where}: one channel per joint and path`);
    for (const channel of animation.channels) {
      const at = `${where} ${asset.nodes[channel.node].name} ${channel.path}`;
      assert.ok(asset.nodes[channel.node].name.startsWith(JOINT_PREFIX), `${at}: a joint`);
      assert.equal(channel.interpolation, 'LINEAR', at);
      assert.deepEqual(channel.times, Float32Array.from({ length: frames }, (_, frame) => frame / SOLDIER_FPS), `${at}: keys at frame / ${SOLDIER_FPS}`);
      const width = channel.path === 'rotation' ? 4 : 3;
      assert.equal(channel.values.length, frames * width, at);
      for (let i = 0; i < width; i++) {
        assert.ok(Math.abs(channel.values[i] - channel.values[(frames - 1) * width + i]) <= LOOP_TOLERANCE, `${at}: the last key repeats the first`);
      }
      if (channel.path !== 'rotation') continue;
      for (let key = 0; key < frames; key++) {
        const q = channel.values.subarray(key * 4, key * 4 + 4);
        assert.ok(Math.abs(Math.hypot(...q) - 1) <= UNIT_TOLERANCE, `${at} key ${key}: a unit quaternion`);
        if (key === 0) continue;
        const previous = channel.values.subarray((key - 1) * 4, key * 4);
        assert.ok(q.reduce((sum, value, i) => sum + value * previous[i], 0) >= 0, `${at} key ${key}: on the same side as the key before`);
      }
    }
  });
}

const dot = (a: readonly number[], b: readonly number[]): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a: readonly number[], b: readonly number[]): number[] => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

/** Column `column` (0 to 3) of the column-major matrix of `node` in `matrices`, as three numbers. */
function columnOf(matrices: Float32Array, node: number, column: number): number[] {
  return [0, 1, 2].map((row) => matrices[node * 16 + column * 4 + row]);
}

/** The point that the matrix of `node` takes to `point`, in that node's own axes. */
function intoNode(matrices: Float32Array, node: number, point: readonly number[]): number[] {
  const [a, b, c, origin] = [0, 1, 2, 3].map((column) => columnOf(matrices, node, column));
  const r = [0, 1, 2].map((axis) => point[axis] - origin[axis]);
  const det = dot(a, cross(b, c));
  return [dot(r, cross(b, c)) / det, dot(a, cross(r, c)) / det, dot(a, cross(b, r)) / det];
}

/** Where the matrix of `node` takes `local`, a point in that node's own axes. */
function fromNode(matrices: Float32Array, node: number, local: readonly number[]): number[] {
  const [a, b, c, origin] = [0, 1, 2, 3].map((column) => columnOf(matrices, node, column));
  return [0, 1, 2].map((axis) => origin[axis] + a[axis] * local[0] + b[axis] * local[1] + c[axis] * local[2]);
}

/**
 * Per clip, the largest distance of the right wrist from its place on the drawn weapon, measured on the baked clips:
 * the weapon is rigid to its joint, and the right hand is on it in the first frame of the first clip.
 */
function rightHandOffWeapon(asset: GltfAsset, soldier: Soldier): number[] {
  const animated: GltfAsset = { ...asset, animations: soldier.animations };
  const wrist = asset.nodes.findIndex((node) => node.name === `${JOINT_PREFIX}RightHand`);
  const { joint } = soldier.weapon;
  const first = nodeWorldMatrices(animated, { animation: 0, time: 0 });
  const place = intoNode(first, joint, columnOf(first, wrist, 3));
  return soldier.animations.map((animation, index) => {
    let worst = 0;
    for (let frame = 0; frame < CLIPS[index].frames; frame++) {
      const matrices = nodeWorldMatrices(animated, { animation: index, time: frame / SOLDIER_FPS });
      const offset = [0, 1, 2].map((axis) => columnOf(matrices, wrist, 3)[axis] - fromNode(matrices, joint, place)[axis]);
      worst = Math.max(worst, Math.hypot(...offset));
    }
    return worst;
  });
}

function checkReport(asset: GltfAsset, soldier: Soldier, kind: string): void {
  assert.equal(soldier.report.length, CLIPS.length);
  const measured = rightHandOffWeapon(asset, soldier);
  soldier.report.forEach((line, index) => {
    const where = `${kind} ${CLIPS[index].name}`;
    const reported = RIGHT_HAND_REPORT.exec(line);
    assert.ok(reported !== null, `${where}: the report line gives the right hand: ${line}`);
    assert.ok(
      Math.abs(Number(reported[1]) - measured[index]) <= REPORT_ROUNDING,
      `${where}: the report gives the right hand ${reported[1]} from the weapon; measured on the drawn weapon: ${measured[index]}`,
    );
  });
}

function checkWeapon(asset: GltfAsset, soldier: Soldier, kind: string): void {
  const expected = WEAPONS[kind];
  assert.equal(asset.nodes[soldier.weapon.joint].name, `${JOINT_PREFIX}${expected.joint}`);
  assert.deepEqual(
    soldier.weapon.parts.map((part) => ({ name: part.name, vertices: part.positions.length / 3, triangles: part.indices.length / 3 })),
    expected.parts,
  );
  for (const part of soldier.weapon.parts) {
    assert.equal(part.normals.length, part.positions.length, part.name);
    assert.equal(part.color.length, 3, part.name);
    for (let v = 0; v < part.normals.length / 3; v++) {
      assert.ok(Math.abs(Math.hypot(...vector(part.normals, v)) - 1) <= UNIT_TOLERANCE, `${part.name} vertex ${v}: a unit normal`);
    }
    // Counter-clockwise seen from outside: the triangle's own normal points along its vertices' normal.
    for (let t = 0; t < part.indices.length; t += 3) {
      const [a, b, c] = [0, 1, 2].map((corner) => vector(part.positions, part.indices[t + corner]));
      const u = [0, 1, 2].map((axis) => b[axis] - a[axis]);
      const w = [0, 1, 2].map((axis) => c[axis] - a[axis]);
      const face = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];
      for (let corner = 0; corner < 3; corner++) {
        const normal = vector(part.normals, part.indices[t + corner]);
        assert.ok(face.reduce((sum, value, axis) => sum + value * normal[axis], 0) > 0, `${part.name} triangle ${t / 3}: winding along its normals`);
      }
    }
    // Every normal points away from the centre of its box.
    assert.equal((part.positions.length / 3) % BOX_VERTICES, 0, `${part.name}: whole boxes`);
    for (let first = 0; first < part.positions.length / 3; first += BOX_VERTICES) {
      const corners = Array.from({ length: BOX_VERTICES }, (_, v) => vector(part.positions, first + v));
      const centre = [0, 1, 2].map((axis) => corners.reduce((sum, corner) => sum + corner[axis], 0) / BOX_VERTICES);
      corners.forEach((corner, v) => {
        const out = [0, 1, 2].map((axis) => corner[axis] - centre[axis]);
        assert.ok(dot(out, vector(part.normals, first + v)) > 0, `${part.name} vertex ${first + v}: the normal points out of its box`);
      });
    }
  }
}

function checkSoldier(asset: GltfAsset): void {
  assert.deepEqual(SOLDIER_KINDS, ['rifle', 'rocket']);
  for (const kind of SOLDIER_KINDS) {
    const soldier = buildSoldier(asset, kind);
    checkClips(asset, soldier, kind);
    checkWeapon(asset, soldier, kind);
    checkReport(asset, soldier, kind);
    assert.deepEqual(buildSoldier(asset, kind), soldier, `${kind}: the same input gives the same numbers`);
  }
}

test('buildSoldier on a small skeleton: clips, keys, loops, weapon parts and winding', () => {
  checkSoldier(smallAsset());
});

test(
  'buildSoldier on the downloaded soldier: clips, keys, loops, weapon parts and winding',
  { skip: existsSync(DOWNLOADED_SOLDIER) ? false : `the downloaded soldier is not on this machine (missing: ${DOWNLOADED_SOLDIER})` },
  () => {
    checkSoldier(parseGlb(new Uint8Array(readFileSync(DOWNLOADED_SOLDIER))));
  },
);

test('buildSoldier: an unknown kind is an error', () => {
  assert.throws(() => buildSoldier(smallAsset(), 'tank'), { message: 'soldier rig: unknown soldier kind "tank" (known: rifle, rocket)' });
});

test('buildSoldier: a skeleton without the root joint Hips is an error', () => {
  const joints = SMALL_SOLDIER_JOINTS.map((joint) => ({
    ...joint,
    name: joint.name === 'Hips' ? 'Pelvis' : joint.name,
    parent: joint.parent === 'Hips' ? 'Pelvis' : joint.parent,
  }));
  assert.throws(() => buildSoldier(smallAsset({ joints }), 'rifle'), {
    message: 'soldier rig: the skeleton must have the one root joint "mixamorig:Hips", found Pelvis',
  });
});

test('buildSoldier: a joint before its parent is an error', () => {
  const head = SMALL_SOLDIER_JOINTS.findIndex((joint) => joint.name === 'Head');
  const joints = [SMALL_SOLDIER_JOINTS[head], ...SMALL_SOLDIER_JOINTS.filter((_, index) => index !== head)];
  assert.throws(() => buildSoldier(smallAsset({ joints }), 'rifle'), { message: 'soldier rig: joint "mixamorig:Head" comes before its parent in the file' });
});

test('buildSoldier: a joint with a scale other than 1 is an error', () => {
  const builder = smallSoldierBuilder();
  const nodes = builder.json.nodes as Record<string, unknown>[];
  const leg = nodes.find((node) => node.name === `${JOINT_PREFIX}LeftLeg`) as Record<string, unknown>;
  leg.scale = [1, 1.5, 1];
  assert.throws(() => buildSoldier(parseGlb(builder.toGlb()), 'rifle'), {
    message: 'soldier rig: joint "mixamorig:LeftLeg" has the scale 1, 1.5, 1; joints must have scale 1',
  });
});

test('buildSoldier: a joint that a clip or a weapon names is missing', () => {
  // The idle clips turn the head.
  const noHead = smallAsset({ joints: withoutJoint(SMALL_SOLDIER_JOINTS, 'Head') });
  for (const kind of SOLDIER_KINDS) assert.throws(() => buildSoldier(noHead, kind), { message: 'soldier rig: the skeleton has no joint "mixamorig:Head"' });
  // The rifle is held in the right hand; the launcher is rigid to the chest.
  assert.throws(() => buildSoldier(smallAsset({ joints: withoutJoint(SMALL_SOLDIER_JOINTS, 'RightHand') }), 'rifle'), {
    message: 'soldier rig: the skeleton has no joint "mixamorig:RightHand"',
  });
  assert.throws(() => buildSoldier(smallAsset({ joints: withoutJoint(SMALL_SOLDIER_JOINTS, 'Spine2') }), 'rocket'), {
    message: 'soldier rig: the skeleton has no joint "mixamorig:Spine2"',
  });
});
