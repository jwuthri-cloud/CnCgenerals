// Node transforms: checks a rotation quaternion, and splits a node matrix into translation, rotation
// and scale.

import { fail } from './json.ts';
import type { Quat, Vec3 } from './types.ts';

// Files store numbers as 32-bit floats, often with few digits; these tolerances accept that rounding.
const UNIT_TOLERANCE = 1e-3;
const SHEAR_TOLERANCE = 1e-3;
const AFFINE_TOLERANCE = 1e-6;
const MIN_SCALE = 1e-12;

export type Trs = { translation: Vec3; rotation: Quat; scale: Vec3 };

/** A rotation quaternion from the file, scaled to length 1. Throws when it is far from unit length. */
export function unitQuaternion(q: readonly number[], where: string): Quat {
  const length = Math.hypot(q[0], q[1], q[2], q[3]);
  if (Math.abs(length - 1) > UNIT_TOLERANCE) fail(where, `must be a unit quaternion, its length is ${length}`);
  return [q[0] / length, q[1] / length, q[2] / length, q[3] / length];
}

function dot(a: Vec3, b: Vec3): number {
  return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

function cross(a: Vec3, b: Vec3): Vec3 {
  return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
}

/** The quaternion of a rotation matrix given by its three column axes (Shepperd's method). */
function quaternionFromAxes(x: Vec3, y: Vec3, z: Vec3): Quat {
  const [m00, m10, m20] = x;
  const [m01, m11, m21] = y;
  const [m02, m12, m22] = z;
  const trace = m00 + m11 + m22;
  let q: Quat;
  if (trace > 0) {
    const s = 2 * Math.sqrt(trace + 1);
    q = [(m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s, s / 4];
  } else if (m00 > m11 && m00 > m22) {
    const s = 2 * Math.sqrt(1 + m00 - m11 - m22);
    q = [s / 4, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s];
  } else if (m11 > m22) {
    const s = 2 * Math.sqrt(1 + m11 - m00 - m22);
    q = [(m01 + m10) / s, s / 4, (m12 + m21) / s, (m02 - m20) / s];
  } else {
    const s = 2 * Math.sqrt(1 + m22 - m00 - m11);
    q = [(m02 + m20) / s, (m12 + m21) / s, s / 4, (m10 - m01) / s];
  }
  // One sign for the same rotation, so that results are stable: w >= 0.
  const sign = q[3] < 0 ? -1 : 1;
  const length = Math.hypot(q[0], q[1], q[2], q[3]) * sign;
  return [q[0] / length, q[1] / length, q[2] / length, q[3] / length];
}

/**
 * Splits a column-major 4x4 matrix into translation, rotation and scale. Throws on a projective
 * matrix, a zero scale, or shear. A mirroring matrix (negative determinant) gets a negative x scale.
 */
export function decomposeMatrix(m: readonly number[], where: string): Trs {
  if (
    Math.abs(m[3]) > AFFINE_TOLERANCE ||
    Math.abs(m[7]) > AFFINE_TOLERANCE ||
    Math.abs(m[11]) > AFFINE_TOLERANCE ||
    Math.abs(m[15] - 1) > AFFINE_TOLERANCE
  ) {
    fail(where, 'is not an affine transform (its last row must be 0, 0, 0, 1)');
  }
  const columns: Vec3[] = [
    [m[0], m[1], m[2]],
    [m[4], m[5], m[6]],
    [m[8], m[9], m[10]],
  ];
  const scale = columns.map((column) => Math.hypot(column[0], column[1], column[2])) as Vec3;
  if (scale.some((s) => s < MIN_SCALE)) fail(where, 'has a zero scale and cannot be decomposed');
  const axes = columns.map((column, i) => column.map((v) => v / scale[i]) as Vec3);
  if (
    Math.abs(dot(axes[0], axes[1])) > SHEAR_TOLERANCE ||
    Math.abs(dot(axes[0], axes[2])) > SHEAR_TOLERANCE ||
    Math.abs(dot(axes[1], axes[2])) > SHEAR_TOLERANCE
  ) {
    fail(where, 'has shear, which a node transform cannot express');
  }
  if (dot(axes[0], cross(axes[1], axes[2])) < 0) {
    scale[0] = -scale[0];
    axes[0] = [-axes[0][0], -axes[0][1], -axes[0][2]];
  }
  return {
    translation: [m[12], m[13], m[14]],
    rotation: quaternionFromAxes(axes[0], axes[1], axes[2]),
    scale,
  };
}
