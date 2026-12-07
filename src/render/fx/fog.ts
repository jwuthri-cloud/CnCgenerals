// Fog of war: a 128 x 128 single-channel vision mask for one player, rebuilt on the CPU at 10 Hz.
//
// Texture layout: texel (column, row) covers map x in [2 * column, 2 * column + 2) and
// map z in [2 * row, 2 * row + 2). Row 0 is uploaded first (invertY = false), so the
// texture coordinates of a map position are u = x / MAP_SIZE, v = z / MAP_SIZE.
// Texel value 255 = in vision, 0 = hidden; the disc edge ramps down over RIM_TEXELS texels, centred on the
// vision radius, so that linear filtering gives a soft border and the half-lit visibility threshold lies on the
// nominal radius.
import type { BaseTexture } from '@babylonjs/core/Materials/Textures/baseTexture.js';
import { RawTexture } from '@babylonjs/core/Materials/Textures/rawTexture.js';
import { Texture } from '@babylonjs/core/Materials/Textures/texture.js';
import { Constants } from '@babylonjs/core/Engines/constants.js';
import '@babylonjs/core/Engines/Extensions/engine.rawTexture.js';
import {
  KIND_INFANTRY_RIFLE,
  KIND_INFANTRY_ROCKET,
  KIND_VEHICLE_SCOUT,
  KIND_VEHICLE_TANK,
  KIND_VEHICLE_HARVESTER,
  KIND_COUNT,
  MAP_SIZE,
} from '../types.ts';
import type { RenderContext, RenderPart, UnitFeed } from '../types.ts';

const MASK_SIZE = 128;
const TILES_PER_TEXEL = MAP_SIZE / MASK_SIZE;
const UPDATE_INTERVAL_MS = 100;
const FULL_VISION = 255;
/** Width of the soft disc edge, in texels. */
const RIM_TEXELS = 2.5;
/** A texel counts as visible when it is at least half lit. */
const VISIBLE_THRESHOLD = 128;

/** Vision radius in map tiles, indexed by unit kind. */
const VISION_RADIUS_BY_KIND: readonly number[] = buildVisionRadii();

function buildVisionRadii(): number[] {
  const radii = new Array<number>(KIND_COUNT);
  radii[KIND_INFANTRY_RIFLE] = 8;
  radii[KIND_INFANTRY_ROCKET] = 8;
  radii[KIND_VEHICLE_SCOUT] = 12;
  radii[KIND_VEHICLE_TANK] = 10;
  radii[KIND_VEHICLE_HARVESTER] = 5;
  return radii;
}

/** Texel offsets and their vision values for one disc, precomputed once per kind. */
type DiscStamp = {
  readonly dx: Int16Array;
  readonly dz: Int16Array;
  readonly value: Uint8Array;
};

function buildDiscStamp(radiusTiles: number): DiscStamp {
  const radius = radiusTiles / TILES_PER_TEXEL;
  const reach = Math.ceil(radius + RIM_TEXELS / 2);
  const dx: number[] = [];
  const dz: number[] = [];
  const value: number[] = [];
  for (let z = -reach; z <= reach; z++) {
    for (let x = -reach; x <= reach; x++) {
      // A falloff several texels wide: with a one-texel rim, bilinear filtering shows the texel staircase.
      const coverage = Math.min(1, (radius - Math.hypot(x, z)) / RIM_TEXELS + 0.5);
      if (coverage <= 0) continue;
      dx.push(x);
      dz.push(z);
      value.push(Math.round(coverage * FULL_VISION));
    }
  }
  return { dx: Int16Array.from(dx), dz: Int16Array.from(dz), value: Uint8Array.from(value) };
}

export function createFogOfWar(
  ctx: RenderContext,
  feed: UnitFeed,
  viewer: number,
): RenderPart & { readonly texture: BaseTexture; isVisible(x: number, z: number): boolean } {
  const stamps = VISION_RADIUS_BY_KIND.map(buildDiscStamp);
  const mask = new Uint8Array(MASK_SIZE * MASK_SIZE);
  const texture = RawTexture.CreateRTexture(
    mask,
    MASK_SIZE,
    MASK_SIZE,
    ctx.scene,
    false,
    false,
    Texture.BILINEAR_SAMPLINGMODE,
    Constants.TEXTURETYPE_UNSIGNED_BYTE,
  );
  texture.name = 'fog-of-war';
  texture.wrapU = Texture.CLAMP_ADDRESSMODE;
  texture.wrapV = Texture.CLAMP_ADDRESSMODE;

  let sinceUpdateMs = 0;

  function rebuildMask(source: UnitFeed): void {
    mask.fill(0);
    for (let i = 0; i < source.count; i++) {
      if (source.owner[i] !== viewer) continue;
      const stamp = stamps[source.kind[i]];
      const centerX = Math.floor(source.x[i] / TILES_PER_TEXEL);
      const centerZ = Math.floor(source.z[i] / TILES_PER_TEXEL);
      for (let k = 0; k < stamp.value.length; k++) {
        const tx = centerX + stamp.dx[k];
        const tz = centerZ + stamp.dz[k];
        if (tx < 0 || tz < 0 || tx >= MASK_SIZE || tz >= MASK_SIZE) continue;
        const index = tz * MASK_SIZE + tx;
        if (mask[index] < stamp.value[k]) mask[index] = stamp.value[k];
      }
    }
    texture.update(mask);
  }

  rebuildMask(feed);

  return {
    texture,
    isVisible(x: number, z: number): boolean {
      const tx = Math.floor(x / TILES_PER_TEXEL);
      const tz = Math.floor(z / TILES_PER_TEXEL);
      if (tx < 0 || tz < 0 || tx >= MASK_SIZE || tz >= MASK_SIZE) return false;
      return mask[tz * MASK_SIZE + tx] >= VISIBLE_THRESHOLD;
    },
    update(source: UnitFeed, _alpha: number, dtMs: number): void {
      sinceUpdateMs += dtMs;
      if (sinceUpdateMs < UPDATE_INTERVAL_MS) return;
      sinceUpdateMs %= UPDATE_INTERVAL_MS;
      rebuildMask(source);
    },
    dispose(): void {
      texture.dispose();
    },
  };
}
