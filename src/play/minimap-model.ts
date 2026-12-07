// The minimap's geometry and base picture (play-spec section 10). +x is to the right and +z is up,
// as seen from the default camera.

import type { GroundPoint, MapRender } from './types.ts';

/** size: side of the square in pixels. */
export type MinimapLayout = { size: number; mapWidth: number; mapHeight: number };

type Rgb = readonly [number, number, number];

const WATER: Rgb = [38, 78, 138];
const IMPASSABLE: Rgb = [58, 58, 62];
const GRASS: Rgb = [84, 124, 66];
const DIRT: Rgb = [132, 106, 74];
const ROCK: Rgb = [120, 118, 112];
/** The highest ground is this much lighter than the lowest. */
const HEIGHT_LIGHTEN = 0.25;
const MAX_TILE_HEIGHT = 255;

function checkLayout(layout: MinimapLayout): void {
  for (const value of [layout.size, layout.mapWidth, layout.mapHeight]) {
    if (!Number.isFinite(value) || value <= 0) {
      throw new Error(`minimap: size and map sides must be positive, got ${layout.size}, ${layout.mapWidth} x ${layout.mapHeight}`);
    }
  }
}

export function worldToMinimap(layout: MinimapLayout, x: number, z: number): [number, number] {
  checkLayout(layout);
  return [(x / layout.mapWidth) * layout.size, (1 - z / layout.mapHeight) * layout.size];
}

/** The world point under a minimap pixel, clamped to the map. */
export function minimapToWorld(layout: MinimapLayout, px: number, py: number): GroundPoint {
  checkLayout(layout);
  if (!Number.isFinite(px) || !Number.isFinite(py)) throw new Error(`minimap: pixel must be finite, got (${px}, ${py})`);
  const x = (px / layout.size) * layout.mapWidth;
  const z = (1 - py / layout.size) * layout.mapHeight;
  return {
    x: Math.min(Math.max(x, 0), layout.mapWidth),
    z: Math.min(Math.max(z, 0), layout.mapHeight),
  };
}

function groundColour(map: MapRender, tile: number): Rgb {
  const grass = map.blend[tile * 4];
  const dirt = map.blend[tile * 4 + 1];
  const rock = map.blend[tile * 4 + 2];
  const total = grass + dirt + rock;
  if (total === 0) throw new Error(`minimap: the blend weights of tile ${tile} are all 0`);
  const lighten = 1 + (HEIGHT_LIGHTEN * map.heights[tile]) / MAX_TILE_HEIGHT;
  const channel = (c: number): number => ((GRASS[c] * grass + DIRT[c] * dirt + ROCK[c] * rock) / total) * lighten;
  return [channel(0), channel(1), channel(2)];
}

function tileColour(map: MapRender, tile: number): Rgb {
  if (map.heights[tile] < map.waterLevel) return WATER;
  if (map.passable[tile] !== 1) return IMPASSABLE;
  return groundColour(map, tile);
}

/** RGBA, one pixel per tile; row 0 of the picture is the top row of the map (the largest tileY). */
export function minimapBase(map: MapRender): Uint8ClampedArray {
  const tiles = map.width * map.height;
  if (map.heights.length !== tiles || map.passable.length !== tiles || map.blend.length !== tiles * 4) {
    throw new Error(`minimap: the map arrays do not match its size ${map.width} x ${map.height}`);
  }
  const pixels = new Uint8ClampedArray(tiles * 4);
  for (let tileY = 0; tileY < map.height; tileY++) {
    const pictureRow = map.height - 1 - tileY;
    for (let tileX = 0; tileX < map.width; tileX++) {
      const colour = tileColour(map, tileY * map.width + tileX);
      const pixel = (pictureRow * map.width + tileX) * 4;
      pixels[pixel] = colour[0];
      pixels[pixel + 1] = colour[1];
      pixels[pixel + 2] = colour[2];
      pixels[pixel + 3] = 255;
    }
  }
  return pixels;
}
