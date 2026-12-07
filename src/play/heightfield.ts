// The drawn ground as a function (play-spec section 8, "Ground"): heights at the tile corners
// and bilinear interpolation between them.

import { HEIGHT_SCALE, type Heightfield, type MapRender } from './types.ts';

function checkMap(map: MapRender): void {
  if (!Number.isInteger(map.width) || !Number.isInteger(map.height) || map.width < 1 || map.height < 1) {
    throw new Error(`heightfield: map sides must be positive integers, got ${map.width} x ${map.height}`);
  }
  if (map.heights.length !== map.width * map.height) {
    throw new Error(`heightfield: expected ${map.width * map.height} tile heights, got ${map.heights.length}`);
  }
  if (!Number.isFinite(map.waterLevel)) throw new Error(`heightfield: waterLevel must be finite, got ${map.waterLevel}`);
}

/** Corner (cornerX, cornerY): the mean height of the 1, 2 or 4 tiles that touch it. */
function cornerHeight(map: MapRender, cornerX: number, cornerY: number): number {
  let sum = 0;
  let count = 0;
  for (let tileY = cornerY - 1; tileY <= cornerY; tileY++) {
    if (tileY < 0 || tileY >= map.height) continue;
    for (let tileX = cornerX - 1; tileX <= cornerX; tileX++) {
      if (tileX < 0 || tileX >= map.width) continue;
      sum += map.heights[tileY * map.width + tileX];
      count++;
    }
  }
  return (sum / count) * HEIGHT_SCALE;
}

export function createHeightfield(map: MapRender): Heightfield {
  checkMap(map);
  const { width, height } = map;
  const stride = width + 1;
  const corners = new Float32Array(stride * (height + 1));
  let maxHeight = 0;
  for (let cornerY = 0; cornerY <= height; cornerY++) {
    for (let cornerX = 0; cornerX <= width; cornerX++) {
      const corner = cornerY * stride + cornerX;
      corners[corner] = cornerHeight(map, cornerX, cornerY);
      // Read back the Float32 value, so that a flat map's box top equals its ground exactly.
      maxHeight = Math.max(maxHeight, corners[corner]);
    }
  }

  function heightAt(x: number, z: number): number {
    if (!Number.isFinite(x) || !Number.isFinite(z)) throw new Error(`heightfield: heightAt needs a finite point, got (${x}, ${z})`);
    const px = Math.min(Math.max(x, 0), width);
    const pz = Math.min(Math.max(z, 0), height);
    const tileX = Math.min(Math.floor(px), width - 1);
    const tileZ = Math.min(Math.floor(pz), height - 1);
    const fx = px - tileX;
    const fz = pz - tileZ;
    const base = tileZ * stride + tileX;
    const near = corners[base] + (corners[base + 1] - corners[base]) * fx;
    const far = corners[base + stride] + (corners[base + stride + 1] - corners[base + stride]) * fx;
    return near + (far - near) * fz;
  }

  return {
    width,
    height,
    corners,
    maxHeight,
    waterHeight: (map.waterLevel - 0.5) * HEIGHT_SCALE,
    heightAt,
  };
}
