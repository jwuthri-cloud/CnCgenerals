// Fog layer of the minimap as RGBA pixels, one per tile (pure, tested in Node).

import { VISION_EXPLORED, VISION_UNSEEN, VISION_VISIBLE } from '../../play/types.ts';

/** Darkness (alpha of black) per vision state: unseen black, explored half dark, in view clear. */
const FOG_ALPHA_UNSEEN = 255;
const FOG_ALPHA_EXPLORED = 128;
const FOG_ALPHA_VISIBLE = 0;

/**
 * Writes the fog of `tiles` (row-major, row 0 = tileY 0) into `out` (RGBA, width * height pixels)
 * with row 0 of the picture at the top, that is at the largest tileY, so that +z points up.
 */
export function writeFogPixels(tiles: Uint8Array, width: number, height: number, out: Uint8ClampedArray): void {
  if (tiles.length !== width * height) throw new Error(`fog: ${tiles.length} tiles for a ${width} x ${height} map`);
  if (out.length !== width * height * 4) throw new Error(`fog: picture has ${out.length} bytes, needs ${width * height * 4}`);
  for (let tileY = 0; tileY < height; tileY++) {
    const pictureRow = height - 1 - tileY;
    for (let tileX = 0; tileX < width; tileX++) {
      const o = (pictureRow * width + tileX) * 4;
      out[o] = 0;
      out[o + 1] = 0;
      out[o + 2] = 0;
      out[o + 3] = fogAlpha(tiles[tileY * width + tileX]);
    }
  }
}

function fogAlpha(vision: number): number {
  switch (vision) {
    case VISION_UNSEEN: return FOG_ALPHA_UNSEEN;
    case VISION_EXPLORED: return FOG_ALPHA_EXPLORED;
    case VISION_VISIBLE: return FOG_ALPHA_VISIBLE;
    default: throw new Error(`fog: unknown vision value ${vision}`);
  }
}
