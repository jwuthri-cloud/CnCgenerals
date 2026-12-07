// Skins (joints and inverse bind matrices) and animations (node translation, rotation and scale).

import {
  BYTE,
  checkCount,
  checkFormat,
  describeAccessor,
  FLOAT,
  formats,
  readFloats,
  SHORT,
  UNSIGNED_BYTE,
  UNSIGNED_SHORT,
  type AccessorFormat,
  type AccessorInfo,
} from './accessor.ts';
import { addToTotal, list, warn, type ReadContext } from './context.ts';
import { GLTF_LIMITS } from './limits.ts';
import {
  fail,
  has,
  indexList,
  objectList,
  optionalIndex,
  optionalString,
  requiredIndex,
  requiredObject,
  requiredString,
  type JsonObject,
} from './json.ts';
import type { GltfAnimation, GltfChannel, GltfSkin } from './types.ts';

const MATRIX_FORMATS = formats('MAT4', [[FLOAT, false]]);
const TIME_FORMATS = formats('SCALAR', [[FLOAT, false]]);
const VEC3_FORMATS = formats('VEC3', [[FLOAT, false]]);
// Rotation keys may also be normalized integers (glTF 2.0 specification, section 3.11).
const ROTATION_FORMATS = formats('VEC4', [
  [FLOAT, false],
  [BYTE, true],
  [UNSIGNED_BYTE, true],
  [SHORT, true],
  [UNSIGNED_SHORT, true],
]);

const IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];

function readSkin(ctx: ReadContext, skin: JsonObject, index: number, joints: number[]): GltfSkin {
  const where = `skins[${index}]`;
  if (joints.length === 0) fail(`${where}.joints`, 'is empty');
  let inverseBindMatrices: Float32Array;
  if (has(skin, 'inverseBindMatrices')) {
    const accessor = requiredIndex(skin, 'inverseBindMatrices', where, list(ctx, 'accessors').length, 'accessors');
    const info = describeAccessor(ctx, accessor);
    checkFormat(info, 'inverseBindMatrices', MATRIX_FORMATS);
    checkCount(info, 'inverseBindMatrices', joints.length);
    inverseBindMatrices = readFloats(ctx, info);
  } else {
    inverseBindMatrices = new Float32Array(joints.length * 16);
    for (let j = 0; j < joints.length; j++) inverseBindMatrices.set(IDENTITY, j * 16);
  }
  return { name: optionalString(skin, 'name', where, ''), joints, inverseBindMatrices };
}

export function readSkins(ctx: ReadContext, nodeCount: number): GltfSkin[] {
  const skins = list(ctx, 'skins');
  const jointLists = skins.map((skin, i) => indexList(skin, 'joints', `skins[${i}]`, nodeCount, 'nodes'));
  // Joints are distinct within a skin, but many skins could still ask for many matrices.
  const totalJoints = jointLists.reduce((sum, joints) => sum + joints.length, 0);
  if (totalJoints > GLTF_LIMITS.maxNodes) {
    fail('skins', `list ${totalJoints} joints in total, more than the limit of ${GLTF_LIMITS.maxNodes}`);
  }
  return skins.map((skin, i) => readSkin(ctx, skin, i, jointLists[i]));
}

type Path = GltfChannel['path'];

function outputFormats(path: Path): readonly AccessorFormat[] {
  return path === 'rotation' ? ROTATION_FORMATS : VEC3_FORMATS;
}

function readTimes(ctx: ReadContext, info: AccessorInfo): Float32Array {
  const times = readFloats(ctx, info);
  if (times[0] < 0) fail(info.where, `(key times) starts at ${times[0]}, before 0`);
  for (let k = 1; k < times.length; k++) {
    if (!(times[k] > times[k - 1])) fail(info.where, `(key times) is not strictly increasing at key ${k}`);
  }
  return times;
}

/** Keeps the value of each CUBICSPLINE key: the middle of its (in-tangent, value, out-tangent) triple. */
function cubicSplineValues(values: Float32Array, keys: number, width: number): Float32Array {
  const out = new Float32Array(keys * width);
  for (let k = 0; k < keys; k++) out.set(values.subarray((3 * k + 1) * width, (3 * k + 2) * width), k * width);
  return out;
}

function readChannel(
  ctx: ReadContext,
  samplers: readonly JsonObject[],
  samplerIndex: number,
  node: number,
  path: Path,
  where: string,
): GltfChannel {
  const sampler = samplers[samplerIndex];
  const accessorCount = list(ctx, 'accessors').length;
  const interpolation = optionalString(sampler, 'interpolation', where, 'LINEAR');
  if (interpolation !== 'LINEAR' && interpolation !== 'STEP' && interpolation !== 'CUBICSPLINE') {
    fail(`${where}.interpolation`, `${JSON.stringify(interpolation)} is not LINEAR, STEP or CUBICSPLINE`);
  }
  const input = describeAccessor(ctx, requiredIndex(sampler, 'input', where, accessorCount, 'accessors'));
  checkFormat(input, 'key times', TIME_FORMATS);
  addToTotal(ctx, 'keys', input.count, GLTF_LIMITS.maxKeys, input.where);
  const output = describeAccessor(ctx, requiredIndex(sampler, 'output', where, accessorCount, 'accessors'));
  checkFormat(output, `${path} keys`, outputFormats(path));
  const cubic = interpolation === 'CUBICSPLINE';
  checkCount(output, `${path} keys`, cubic ? input.count * 3 : input.count);

  const times = readTimes(ctx, input);
  const values = readFloats(ctx, output);
  if (cubic) warn(ctx, 'CUBICSPLINE tangents dropped (keys are interpolated linearly)');
  return {
    node,
    path,
    interpolation: cubic ? 'LINEAR' : interpolation,
    times,
    values: cubic ? cubicSplineValues(values, input.count, output.components) : values,
  };
}

function readAnimation(ctx: ReadContext, animation: JsonObject, index: number, nodeCount: number): GltfAnimation {
  const where = `animations[${index}]`;
  const samplers = objectList(animation, 'samplers', where);
  const channels: GltfChannel[] = [];
  const targets = new Set<string>();
  objectList(animation, 'channels', where).forEach((channel, c) => {
    const channelWhere = `${where}.channels[${c}]`;
    const samplerIndex = requiredIndex(channel, 'sampler', channelWhere, samplers.length, 'samplers');
    const target = requiredObject(channel, 'target', channelWhere);
    const targetWhere = `${channelWhere}.target`;
    const path = requiredString(target, 'path', targetWhere);
    const node = optionalIndex(target, 'node', targetWhere, nodeCount, 'nodes');
    if (path === 'weights') {
      warn(ctx, 'morph target animation channels dropped');
      return;
    }
    if (path !== 'translation' && path !== 'rotation' && path !== 'scale') {
      fail(`${targetWhere}.path`, `${JSON.stringify(path)} is not translation, rotation, scale or weights`);
    }
    if (node < 0) {
      warn(ctx, 'animation channels without a target node dropped');
      return;
    }
    const key = `${node} ${path}`;
    if (targets.has(key)) fail(channelWhere, `animates the ${path} of node ${node} a second time`);
    targets.add(key);
    channels.push(readChannel(ctx, samplers, samplerIndex, node, path, `${where}.samplers[${samplerIndex}]`));
  });
  return {
    name: optionalString(animation, 'name', where, ''),
    duration: channels.reduce((max, channel) => Math.max(max, channel.times[channel.times.length - 1]), 0),
    channels,
  };
}

export function readAnimations(ctx: ReadContext, nodeCount: number): GltfAnimation[] {
  return list(ctx, 'animations').map((animation, i) => readAnimation(ctx, animation, i, nodeCount));
}
