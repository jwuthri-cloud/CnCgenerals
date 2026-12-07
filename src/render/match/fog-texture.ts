// Fog-of-war mask of the match: one texel per tile from Sight.tiles, uploaded at most 10 times per second
// (contract: docs/spike/play-spec.md, section 11). Texel values: 0 unseen, 128 explored, 255 in view.
// Row order: data row r is tileY r, uploaded with invertY = false, so v = z / height as on the ground mesh
// (map-terrain.ts); texel (tileX, tileY) covers u in [tileX, tileX + 1) / width, the tile's own area.
import type { BaseTexture } from '@babylonjs/core/Materials/Textures/baseTexture.js';
import { RawTexture } from '@babylonjs/core/Materials/Textures/rawTexture.js';
import { Texture } from '@babylonjs/core/Materials/Textures/texture.js';
import { Constants } from '@babylonjs/core/Engines/constants.js';
import '@babylonjs/core/Engines/Extensions/engine.rawTexture.js';
import { VISION_EXPLORED, VISION_UNSEEN, VISION_VISIBLE, type Sight } from '../../play/types.ts';
import type { RenderContext } from '../types.ts';

const UPDATE_INTERVAL_MS = 100;

/** Mask value per vision state, indexed by VISION_UNSEEN, VISION_EXPLORED, VISION_VISIBLE. */
const MASK_VALUES = new Uint8Array(3);
MASK_VALUES[VISION_UNSEEN] = 0;
MASK_VALUES[VISION_EXPLORED] = 128;
MASK_VALUES[VISION_VISIBLE] = 255;

export function createFogTexture(
  ctx: RenderContext,
  sight: Sight,
  map: { width: number; height: number },
): { readonly texture: BaseTexture; update(dtMs: number): void; dispose(): void } {
  const tileCount = map.width * map.height;
  if (sight.tiles.length !== tileCount) {
    throw new Error(`createFogTexture: the sight has ${sight.tiles.length} tiles, the map ${map.width} x ${map.height}`);
  }
  const mask = new Uint8Array(tileCount);
  copyTiles(sight.tiles, mask);
  const texture = RawTexture.CreateRTexture(
    mask,
    map.width,
    map.height,
    ctx.scene,
    false,
    false,
    Texture.BILINEAR_SAMPLINGMODE,
    Constants.TEXTURETYPE_UNSIGNED_BYTE,
  );
  texture.name = 'match-fog';
  texture.wrapU = Texture.CLAMP_ADDRESSMODE;
  texture.wrapV = Texture.CLAMP_ADDRESSMODE;

  let sinceUploadMs = 0;
  return {
    texture,
    update(dtMs: number): void {
      sinceUploadMs += dtMs;
      if (sinceUploadMs < UPDATE_INTERVAL_MS) return;
      sinceUploadMs = 0;
      if (copyTiles(sight.tiles, mask)) texture.update(mask);
    },
    dispose(): void {
      texture.dispose();
    },
  };
}

/** Writes the mask values of the tiles; returns whether any texel changed. */
function copyTiles(tiles: Uint8Array, mask: Uint8Array): boolean {
  let changed = false;
  for (let tile = 0; tile < tiles.length; tile++) {
    const value = MASK_VALUES[tiles[tile]];
    if (value === undefined) throw new Error(`fog texture: tile ${tile} has vision state ${tiles[tile]}`);
    if (mask[tile] !== value) {
      mask[tile] = value;
      changed = true;
    }
  }
  return changed;
}
