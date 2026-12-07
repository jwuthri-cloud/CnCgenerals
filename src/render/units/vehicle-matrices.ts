// World matrices of a vehicle's hull and turret (docs/spike/asset-spec.md, section 10.5). Plain arithmetic, no engine
// imports: the match's vehicles and the asset sheet place their copies with it. Models face +X; the sim angle
// convention is 0 = +X, PI / 2 = +Z.

/** Floats per matrix: MATRIX_STRIDE of instancing.ts, repeated so that this file imports no engine module. */
const MATRIX_STRIDE = 16;

/** Half distance between the terrain height samples that tilt a hull. */
const TILT_SAMPLE = 0.5;

/**
 * Writes the world matrices of one vehicle into slot `slot` (16 floats each, Babylon's row-major layout).
 * Hull: at (x, heightAt(x, z), z), tilted to the terrain slope, its front (+X of the model) towards `facing`.
 * Turret (when `turret` is not null): its origin at the hull's `pivot` (model space: forward, up, left = +Z of the model), turned to `aim`.
 * Angles in radians: 0 points to +X, PI / 2 to +Z.
 *
 * Babylon matrices are row-major with row vectors: rows 0..2 are the model X, Y, Z axes in world space, row 3 the
 * position. Allocates nothing: it runs for every vehicle in every frame.
 */
export function writeVehicleMatrices(
  heightAt: (x: number, z: number) => number,
  hull: Float32Array,
  turret: Float32Array | null,
  pivot: readonly [number, number, number],
  slot: number,
  x: number,
  z: number,
  facing: number,
  aim: number,
): void {
  const y = heightAt(x, z);
  const slopeX = (heightAt(x + TILT_SAMPLE, z) - heightAt(x - TILT_SAMPLE, z)) / (2 * TILT_SAMPLE);
  const slopeZ = (heightAt(x, z + TILT_SAMPLE) - heightAt(x, z - TILT_SAMPLE)) / (2 * TILT_SAMPLE);
  const upLength = Math.sqrt(slopeX * slopeX + 1 + slopeZ * slopeZ);
  const ux = -slopeX / upLength;
  const uy = 1 / upLength;
  const uz = -slopeZ / upLength;

  // Forward: the facing direction projected onto the terrain plane.
  const cosFacing = Math.cos(facing);
  const sinFacing = Math.sin(facing);
  const along = cosFacing * ux + sinFacing * uz;
  let fx = cosFacing - along * ux;
  let fy = -along * uy;
  let fz = sinFacing - along * uz;
  const forwardLength = Math.sqrt(fx * fx + fy * fy + fz * fz);
  fx /= forwardLength;
  fy /= forwardLength;
  fz /= forwardLength;

  // Side = forward x up keeps the basis a proper rotation (no mirrored winding). It is the model's +Z (left).
  const sx = fy * uz - fz * uy;
  const sy = fz * ux - fx * uz;
  const sz = fx * uy - fy * ux;

  const offset = slot * MATRIX_STRIDE;
  writeRows(hull, offset, fx, fy, fz, ux, uy, uz, sx, sy, sz, x, y, z);
  if (turret === null) return;

  const turn = aim - facing;
  const cosTurn = Math.cos(turn);
  const sinTurn = Math.sin(turn);
  const pivotForward = pivot[0];
  const pivotUp = pivot[1];
  const pivotLeft = pivot[2];
  writeRows(
    turret,
    offset,
    cosTurn * fx + sinTurn * sx,
    cosTurn * fy + sinTurn * sy,
    cosTurn * fz + sinTurn * sz,
    ux,
    uy,
    uz,
    cosTurn * sx - sinTurn * fx,
    cosTurn * sy - sinTurn * fy,
    cosTurn * sz - sinTurn * fz,
    x + pivotForward * fx + pivotUp * ux + pivotLeft * sx,
    y + pivotForward * fy + pivotUp * uy + pivotLeft * sy,
    z + pivotForward * fz + pivotUp * uz + pivotLeft * sz,
  );
}

function writeRows(
  out: Float32Array,
  offset: number,
  ax: number,
  ay: number,
  az: number,
  bx: number,
  by: number,
  bz: number,
  cx: number,
  cy: number,
  cz: number,
  px: number,
  py: number,
  pz: number,
): void {
  out[offset] = ax;
  out[offset + 1] = ay;
  out[offset + 2] = az;
  out[offset + 3] = 0;
  out[offset + 4] = bx;
  out[offset + 5] = by;
  out[offset + 6] = bz;
  out[offset + 7] = 0;
  out[offset + 8] = cx;
  out[offset + 9] = cy;
  out[offset + 10] = cz;
  out[offset + 11] = 0;
  out[offset + 12] = px;
  out[offset + 13] = py;
  out[offset + 14] = pz;
  out[offset + 15] = 1;
}
