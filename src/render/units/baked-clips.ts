// Clips of a baked vertex animation, shared by the built-in soldier (infantry.ts) and by skinned models
// (docs/spike/asset-spec.md, section 12.6): the per-copy clip settings that Babylon.js's bakedVertexAnimation shader
// include reads, and the animation time of a BakedVertexAnimationManager.
//
// The shader plays a clip of n frames in n / fps seconds. In the first loop (time below n / fps) it walks all n
// frames; after that it walks n - 1 frames, because the last frame repeats the first. So the time starts one period
// in, where every clip is past its first loop, and stays in [period, 2 x period): shifting it by one period changes no
// frame, and it stays small for 32-bit floats.
import type { BakedVertexAnimationManager } from '@babylonjs/core/BakedVertexAnimation/bakedVertexAnimationManager.js';
import type { InstanceBuffer } from './instancing.ts';

/** Thin-instance buffer kind of the per-copy clip settings (Babylon.js's instanced baked-animation settings). */
export const CLIP_SETTINGS_KIND = 'bakedVertexAnimationSettingsInstanced';
/** Floats per copy: first frame, last frame, frame offset, frames per second. */
export const CLIP_SETTINGS_STRIDE = 4;

/** Where a clip lies in the baked frames. */
export type ClipFrames = {
  /** First frame of the clip in the baked texture. */
  readonly start: number;
  /** Frames, both ends included. The last frame repeats the first, so that the loop is seamless. */
  readonly frames: number;
};

/**
 * Writes the clip settings of copy `instance`: first frame, last frame, frame offset = phase x (frames - 1), frames per
 * second. `phase` in [0, 1) spreads copies over the loop. Marks the buffer changed only when the copy had other settings.
 */
export function writeClipSettings(settings: InstanceBuffer, instance: number, clip: ClipFrames, phase: number, fps: number): void {
  const out = settings.data;
  const offset = instance * CLIP_SETTINGS_STRIDE;
  const first = clip.start;
  const last = clip.start + clip.frames - 1;
  // After the first loop the shader loops over frames - 1 frames; spread the copies over that range.
  const frameOffset = Math.fround(phase * (clip.frames - 1));
  if (out[offset] === first && out[offset + 1] === last && out[offset + 2] === frameOffset && out[offset + 3] === fps) return;
  out[offset] = first;
  out[offset + 1] = last;
  out[offset + 2] = frameOffset;
  out[offset + 3] = fps;
  settings.changed = true;
}

function greatestCommonDivisor(a: number, b: number): number {
  return b === 0 ? a : greatestCommonDivisor(b, a % b);
}

/** Seconds after which every clip is back at the same frame: the least common multiple of the frame counts, over fps. */
export function clipCycleSeconds(clips: readonly ClipFrames[], fps: number): number {
  return clips.reduce((period, clip) => (period * clip.frames) / greatestCommonDivisor(period, clip.frames), 1) / fps;
}

/** Moves the manager's time by `dtMs` milliseconds and keeps it in [period, 2 x period). */
export function advanceClipTime(manager: BakedVertexAnimationManager, dtMs: number, period: number): void {
  if (!Number.isFinite(dtMs) || dtMs < 0) throw new Error(`baked clips: the time step must be a finite number of milliseconds at or above 0, got ${dtMs}`);
  let time = manager.time + dtMs / 1000;
  if (time >= 2 * period) time -= period;
  // A step longer than one period: fold the rest in.
  if (time >= 2 * period) time = period + ((time - period) % period);
  manager.time = time;
}
