// Sampling animation channels into node transforms.
import type { GltfAnimation, GltfAsset, GltfChannel } from './types.ts';
import { TRS_STRIDE, slerpShortest } from './math-mat4.ts';
import { nodeAt } from './geometry-nodes.ts';

const PATH_OFFSET = { translation: 0, rotation: 3, scale: 7 } as const;
const PATH_WIDTH = { translation: 3, rotation: 4, scale: 3 } as const;

export function animationAt(asset: GltfAsset, index: number): GltfAnimation {
  const animation = Number.isInteger(index) ? asset.animations[index] : undefined;
  if (animation === undefined) {
    throw new Error(`animation index ${index} is out of range (${asset.animations.length} animations)`);
  }
  return animation;
}

/** Throws unless every channel of the animation can be sampled safely. */
export function checkAnimation(asset: GltfAsset, animation: GltfAnimation): void {
  for (const channel of animation.channels) {
    nodeAt(asset, channel.node);
    const width = PATH_WIDTH[channel.path];
    if (width === undefined) {
      throw new Error(`animation '${animation.name}' has a channel with unknown path '${String(channel.path)}'`);
    }
    if (channel.interpolation !== 'LINEAR' && channel.interpolation !== 'STEP') {
      throw new Error(`animation '${animation.name}' has a channel with unknown interpolation '${String(channel.interpolation)}'`);
    }
    if (channel.times.length === 0) {
      throw new Error(`animation '${animation.name}' has a channel without keys`);
    }
    if (channel.values.length !== channel.times.length * width) {
      throw new Error(
        `animation '${animation.name}' has a ${channel.path} channel with ${channel.times.length} keys but ${channel.values.length} values`,
      );
    }
    for (let k = 0; k < channel.times.length; k++) {
      if (!Number.isFinite(channel.times[k]) || (k > 0 && !(channel.times[k] >= channel.times[k - 1]))) {
        throw new Error(`animation '${animation.name}' has key times that are not finite and ascending`);
      }
    }
  }
}

/**
 * Overwrites the animated parts of `trs` (TRS_STRIDE per node, already holding the rest pose) with the values of
 * every channel at `time`. The animation must have passed checkAnimation.
 */
export function applyAnimation(animation: GltfAnimation, time: number, trs: Float64Array): void {
  if (!Number.isFinite(time)) {
    throw new Error(`animation time ${time} is not a finite number`);
  }
  for (const channel of animation.channels) {
    sampleChannel(channel, time, trs, channel.node * TRS_STRIDE + PATH_OFFSET[channel.path]);
  }
}

function sampleChannel(channel: GltfChannel, time: number, out: Float64Array, o: number): void {
  const { times, values } = channel;
  const width = PATH_WIDTH[channel.path];
  const last = times.length - 1;
  if (time <= times[0]) {
    copyKey(values, 0, width, out, o);
    return;
  }
  if (time >= times[last]) {
    copyKey(values, last, width, out, o);
    return;
  }
  const key = keyBefore(times, time);
  if (channel.interpolation === 'STEP') {
    copyKey(values, key, width, out, o);
    return;
  }
  // times[key] <= time < times[key + 1], so the span is positive.
  const u = (time - times[key]) / (times[key + 1] - times[key]);
  if (channel.path === 'rotation') {
    slerpShortest(out, o, values, key * 4, values, key * 4 + 4, u);
    return;
  }
  for (let i = 0; i < width; i++) {
    const a = values[key * width + i];
    const b = values[key * width + width + i];
    out[o + i] = a + (b - a) * u;
  }
}

/** Largest key index k with times[k] <= time, for times[0] < time < times[last]. */
function keyBefore(times: Float32Array, time: number): number {
  let low = 0;
  let high = times.length - 1;
  while (high - low > 1) {
    const middle = (low + high) >> 1;
    if (times[middle] <= time) low = middle;
    else high = middle;
  }
  return low;
}

function copyKey(values: Float32Array, key: number, width: number, out: Float64Array, o: number): void {
  for (let i = 0; i < width; i++) out[o + i] = values[key * width + i];
}
