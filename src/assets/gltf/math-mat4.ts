// Small matrix and quaternion helpers for the glTF geometry code. Matrices are 4x4, column-major
// (element (row r, column c) at offset + c * 4 + r), stored at an offset inside a larger typed array so
// that callers can keep one array per pose and avoid allocations in loops.

export type Numbers = Float32Array | Float64Array;

/** Number of slots per node in a TRS buffer: translation (3), rotation quaternion x, y, z, w (4), scale (3). */
export const TRS_STRIDE = 10;

/**
 * Writes translation * rotation * scale to `out` at `o` from a TRS slot at `t`.
 * The quaternion is normalised first (glTF requires unit quaternions; this removes rounding drift).
 */
export function composeTrs(out: Numbers, o: number, trs: Numbers, t: number): void {
  const tx = trs[t];
  const ty = trs[t + 1];
  const tz = trs[t + 2];
  let x = trs[t + 3];
  let y = trs[t + 4];
  let z = trs[t + 5];
  let w = trs[t + 6];
  const sx = trs[t + 7];
  const sy = trs[t + 8];
  const sz = trs[t + 9];
  const length = Math.hypot(x, y, z, w);
  if (!(length > 0) || !Number.isFinite(length)) {
    throw new Error(`rotation quaternion (${x}, ${y}, ${z}, ${w}) cannot be normalised`);
  }
  x /= length;
  y /= length;
  z /= length;
  w /= length;
  out[o] = (1 - 2 * (y * y + z * z)) * sx;
  out[o + 1] = 2 * (x * y + z * w) * sx;
  out[o + 2] = 2 * (x * z - y * w) * sx;
  out[o + 3] = 0;
  out[o + 4] = 2 * (x * y - z * w) * sy;
  out[o + 5] = (1 - 2 * (x * x + z * z)) * sy;
  out[o + 6] = 2 * (y * z + x * w) * sy;
  out[o + 7] = 0;
  out[o + 8] = 2 * (x * z + y * w) * sz;
  out[o + 9] = 2 * (y * z - x * w) * sz;
  out[o + 10] = (1 - 2 * (x * x + y * y)) * sz;
  out[o + 11] = 0;
  out[o + 12] = tx;
  out[o + 13] = ty;
  out[o + 14] = tz;
  out[o + 15] = 1;
}

/** out = a * b. `out` must not overlap the ranges of `a` or `b`. */
export function multiplyMat4(out: Numbers, o: number, a: Numbers, ao: number, b: Numbers, bo: number): void {
  for (let c = 0; c < 4; c++) {
    const b0 = b[bo + c * 4];
    const b1 = b[bo + c * 4 + 1];
    const b2 = b[bo + c * 4 + 2];
    const b3 = b[bo + c * 4 + 3];
    for (let r = 0; r < 4; r++) {
      out[o + c * 4 + r] = a[ao + r] * b0 + a[ao + 4 + r] * b1 + a[ao + 8 + r] * b2 + a[ao + 12 + r] * b3;
    }
  }
}

/** Copies the 4x4 identity to `out` at `o`. */
export function setIdentity(out: Numbers, o: number): void {
  for (let i = 0; i < 16; i++) out[o + i] = i % 5 === 0 ? 1 : 0;
}

/** Determinant of the upper-left 3x3 of the matrix at `o`. */
export function determinant3(m: Numbers, o: number): number {
  return (
    m[o] * (m[o + 5] * m[o + 10] - m[o + 6] * m[o + 9]) -
    m[o + 4] * (m[o + 1] * m[o + 10] - m[o + 2] * m[o + 9]) +
    m[o + 8] * (m[o + 1] * m[o + 6] - m[o + 2] * m[o + 5])
  );
}

/**
 * Writes the normal matrix of the matrix at `o` to `out` (9 numbers, column-major 3x3): the inverse transpose of
 * the upper 3x3 up to a positive factor. Its columns are the cross products of the matrix columns
 * (c1 x c2, c2 x c0, c0 x c1), which equal det * inverse transpose; multiplying by the sign of det keeps the
 * direction. Callers renormalise. Unlike a real inverse this stays defined for a singular matrix.
 */
export function normalMatrix(out: Float64Array, m: Numbers, o: number): void {
  const ax = m[o], ay = m[o + 1], az = m[o + 2];
  const bx = m[o + 4], by = m[o + 5], bz = m[o + 6];
  const cx = m[o + 8], cy = m[o + 9], cz = m[o + 10];
  const sign = determinant3(m, o) < 0 ? -1 : 1;
  out[0] = sign * (by * cz - bz * cy);
  out[1] = sign * (bz * cx - bx * cz);
  out[2] = sign * (bx * cy - by * cx);
  out[3] = sign * (cy * az - cz * ay);
  out[4] = sign * (cz * ax - cx * az);
  out[5] = sign * (cx * ay - cy * ax);
  out[6] = sign * (ay * bz - az * by);
  out[7] = sign * (az * bx - ax * bz);
  out[8] = sign * (ax * by - ay * bx);
}

/**
 * Normalised spherical interpolation from quaternion a to b at fraction u, along the shorter arc.
 * Writes x, y, z, w to `out` at `o`.
 */
export function slerpShortest(out: Numbers, o: number, a: Numbers, ao: number, b: Numbers, bo: number, u: number): void {
  const ax = a[ao], ay = a[ao + 1], az = a[ao + 2], aw = a[ao + 3];
  let bx = b[bo], by = b[bo + 1], bz = b[bo + 2], bw = b[bo + 3];
  let cos = ax * bx + ay * by + az * bz + aw * bw;
  // q and -q are the same rotation: flip b so that the path is the short one.
  if (cos < 0) {
    cos = -cos;
    bx = -bx;
    by = -by;
    bz = -bz;
    bw = -bw;
  }
  let wa: number;
  let wb: number;
  // Nearly equal keys: sin(angle) is close to 0, so a linear blend (normalised below) is exact enough.
  if (cos > 0.9995) {
    wa = 1 - u;
    wb = u;
  } else {
    const angle = Math.acos(cos);
    const sin = Math.sin(angle);
    wa = Math.sin((1 - u) * angle) / sin;
    wb = Math.sin(u * angle) / sin;
  }
  const x = wa * ax + wb * bx;
  const y = wa * ay + wb * by;
  const z = wa * az + wb * bz;
  const w = wa * aw + wb * bw;
  const length = Math.hypot(x, y, z, w);
  if (!(length > 0)) {
    throw new Error('rotation keys cannot be interpolated (zero-length quaternion)');
  }
  out[o] = x / length;
  out[o + 1] = y / length;
  out[o + 2] = z / length;
  out[o + 3] = w / length;
}
