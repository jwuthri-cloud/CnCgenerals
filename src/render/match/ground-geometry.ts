// Geometry of the match ground (play-spec section 11 "Terrain"), as plain arrays: no Babylon.js, so it can be
// tested in Node.
//
// Heightfield.heightAt interpolates the four corners of a tile bilinearly; units, rings, markers, picking and the
// camera use it. Two flat triangles per tile would differ from that surface inside the tile by up to
// |h00 + h11 - h10 - h01| / 4. Each tile is therefore a fan of four triangles around a centre vertex at the
// bilinear value of the centre (the mean of the corners). The mesh then equals heightAt at every corner, along
// every tile edge and at every tile centre, and differs from it inside a tile by at most a sixteenth of that sum.

import type { Heightfield } from '../../play/types.ts';

export type GroundGeometry = {
  /** xyz per vertex: the (width + 1) * (height + 1) corners, row-major, then the width * height tile centres. */
  positions: Float32Array;
  normals: Float32Array;
  /** u = x / width, v = z / height. */
  uvs: Float32Array;
  /** Four triangles per tile, wound so that their front faces point up in Babylon's left-handed system. */
  indices: Uint32Array;
};

export function groundGeometry(ground: Pick<Heightfield, 'width' | 'height' | 'corners'>): GroundGeometry {
  const { width, height, corners } = ground;
  const columns = width + 1;
  const cornerCount = columns * (height + 1);
  if (corners.length !== cornerCount) throw new Error(`groundGeometry: expected ${cornerCount} corner heights, got ${corners.length}`);
  const vertexCount = cornerCount + width * height;
  const positions = new Float32Array(vertexCount * 3);
  const normals = new Float32Array(vertexCount * 3);
  const uvs = new Float32Array(vertexCount * 2);

  const setVertex = (v: number, x: number, y: number, z: number, slopeX: number, slopeZ: number): void => {
    positions.set([x, y, z], v * 3);
    const inverseLength = 1 / Math.sqrt(slopeX * slopeX + 1 + slopeZ * slopeZ);
    normals.set([-slopeX * inverseLength, inverseLength, -slopeZ * inverseLength], v * 3);
    uvs.set([x / width, z / height], v * 2);
  };

  // Corner normals from central differences of the corner heights.
  for (let z = 0; z <= height; z++) {
    for (let x = 0; x <= width; x++) {
      const x0 = Math.max(0, x - 1);
      const x1 = Math.min(width, x + 1);
      const z0 = Math.max(0, z - 1);
      const z1 = Math.min(height, z + 1);
      const slopeX = (corners[z * columns + x1] - corners[z * columns + x0]) / (x1 - x0);
      const slopeZ = (corners[z1 * columns + x] - corners[z0 * columns + x]) / (z1 - z0);
      setVertex(z * columns + x, x, corners[z * columns + x], z, slopeX, slopeZ);
    }
  }

  const indices = new Uint32Array(width * height * 12);
  let k = 0;
  for (let z = 0; z < height; z++) {
    for (let x = 0; x < width; x++) {
      const v00 = z * columns + x;
      const v10 = v00 + 1;
      const v01 = v00 + columns;
      const v11 = v01 + 1;
      const h00 = corners[v00];
      const h10 = corners[v10];
      const h01 = corners[v01];
      const h11 = corners[v11];
      const centre = cornerCount + z * width + x;
      // The bilinear surface at the centre: its value is the mean, its slopes the mean edge slopes.
      setVertex(centre, x + 0.5, (h00 + h10 + h01 + h11) / 4, z + 0.5, (h10 + h11 - h00 - h01) / 2, (h01 + h11 - h00 - h10) / 2);
      indices.set([v00, v10, centre, v10, v11, centre, v11, v01, centre, v01, v00, centre], k);
      k += 12;
    }
  }
  return { positions, normals, uvs, indices };
}
