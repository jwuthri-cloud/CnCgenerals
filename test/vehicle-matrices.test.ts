// writeVehicleMatrices (docs/spike/asset-spec.md, section 10.5): world matrices of a vehicle's hull and turret in
// Babylon's row-major layout, rows 0..2 = the model's X (front), Y (up) and Z (left) axes in world space, row 3 = position.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { writeVehicleMatrices } from '../src/render/units/vehicle-matrices.ts';

const EPSILON = 1e-6;
const flat = (): number => 0;

function assertClose(actual: ArrayLike<number>, expected: readonly number[], message = ''): void {
  assert.equal(actual.length, expected.length, message);
  for (let i = 0; i < expected.length; i++) {
    assert.ok(Math.abs(actual[i] - expected[i]) < EPSILON, `${message} [${i}]: ${actual[i]} is not ${expected[i]} (got ${Array.from(actual).join(', ')})`);
  }
}

function row(matrix: Float32Array, slot: number, index: number): number[] {
  const start = slot * 16 + index * 4;
  return Array.from(matrix.subarray(start, start + 3));
}

const dot = (a: readonly number[], b: readonly number[]): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

test('flat ground, facing 0: the hull is the identity rotation at its position', () => {
  const hull = new Float32Array(16);
  writeVehicleMatrices(flat, hull, null, [0, 0, 0], 0, 10, 20, 0, 0);
  assertClose(hull, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 10, 0, 20, 1]);
});

test('flat ground, facing PI / 2: the front points to +Z, the left side to -X; slots do not overlap', () => {
  const hull = new Float32Array(32).fill(7);
  writeVehicleMatrices(flat, hull, null, [0, 0, 0], 1, 3, 4, Math.PI / 2, 0);
  assertClose(hull.subarray(0, 16), new Array<number>(16).fill(7), 'slot 0 untouched');
  assertClose(hull.subarray(16), [0, 0, 1, 0, 0, 1, 0, 0, -1, 0, 0, 0, 3, 0, 4, 1]);
});

test('the turret origin is the pivot (forward, up, left) in the hull frame', () => {
  const hull = new Float32Array(16);
  const turret = new Float32Array(16);
  // Facing PI / 2: forward = +Z, up = +Y, left = -X.
  writeVehicleMatrices(() => 2, hull, turret, [0.5, 0.75, 0.25], 0, 10, 20, Math.PI / 2, Math.PI / 2);
  assertClose(row(turret, 0, 3), [10 - 0.25, 2 + 0.75, 20 + 0.5]);
});

test('the turret turns to the aim; the hull does not', () => {
  const hull = new Float32Array(16);
  const turret = new Float32Array(16);
  writeVehicleMatrices(flat, hull, turret, [0, 1, 0], 0, 0, 0, 0, Math.PI / 2);
  assertClose(row(hull, 0, 0), [1, 0, 0], 'hull front');
  // The turret's front points to +Z (aim PI / 2), its left side to -X, its up stays +Y.
  assertClose(row(turret, 0, 0), [0, 0, 1], 'turret front');
  assertClose(row(turret, 0, 1), [0, 1, 0], 'turret up');
  assertClose(row(turret, 0, 2), [-1, 0, 0], 'turret left');
  assertClose(row(turret, 0, 3), [0, 1, 0], 'turret origin');
});

test('on a slope the basis stays orthonormal and right-handed, and the up row is the terrain normal', () => {
  // Height rises 0.5 per tile along x and falls 0.25 per tile along z: the normal is (-0.5, 1, 0.25), normalised.
  const slope = (x: number, z: number): number => 0.5 * x - 0.25 * z;
  const hull = new Float32Array(16);
  const turret = new Float32Array(16);
  writeVehicleMatrices(slope, hull, turret, [0, 0, 0], 0, 4, 8, 0.7, 2.1);
  const length = Math.hypot(-0.5, 1, 0.25);
  for (const matrix of [hull, turret]) {
    const [forward, up, left] = [row(matrix, 0, 0), row(matrix, 0, 1), row(matrix, 0, 2)];
    assertClose(up, [-0.5 / length, 1 / length, 0.25 / length], 'up is the normal');
    for (const axis of [forward, up, left]) assert.ok(Math.abs(dot(axis, axis) - 1) < EPSILON, 'unit length');
    assert.ok(Math.abs(dot(forward, up)) < EPSILON && Math.abs(dot(forward, left)) < EPSILON && Math.abs(dot(up, left)) < EPSILON, 'orthogonal');
    // left = forward x up: a rotation, not a mirror, so the winding stays front-facing.
    const cross = [forward[1] * up[2] - forward[2] * up[1], forward[2] * up[0] - forward[0] * up[2], forward[0] * up[1] - forward[1] * up[0]];
    assertClose(left, cross, 'left = forward x up');
  }
  assertClose(row(hull, 0, 3), [4, slope(4, 8), 8], 'hull on the ground');
});

/** Uneven ground for the pinned cases: the slope differs at every point, and is exactly 0 along z at z = 0. */
const hilly = (x: number, z: number): number => 0.8 * Math.sin(0.3 * x) + 0.5 * Math.cos(0.2 * z) + 0.01 * x;

/**
 * Outputs of the vehicles.ts arithmetic as it was before section 10, for the three built-in shapes' pivots (forward,
 * up, and 0 sideways) on uneven ground. The feed holds positions and angles as float32, so the inputs are too. The
 * values were computed once with the old code; -0 is part of the result.
 */
const PINNED = [
  {
    pivot: [-0.05, 0.72, 0],
    unit: [41.3, 87.6, -1.2, 0.4],
    hull: [0.3626871705055237, -0.0013412019470706582, -0.93190997838974, 0, -0.23727191984653473, 0.9669104814529419, -0.09373470395803452, 0, 0.901199221611023, 0.2551124393939972, 0.35036778450012207, 0, 41.29999923706055, 0.3920871913433075, 87.5999984741211, 1],
    turret: [0.8902246356010437, 0.25504282116889954, 0.3774297833442688, 0, -0.23727191984653473, 0.9669104814529419, -0.09373470395803452, 0, -0.3888471722602844, -0.006108545232564211, 0.9212820529937744, 0, 41.11103057861328, 1.088329792022705, 87.5791015625, 1],
  },
  {
    pivot: [-0.15, 0.83, 0],
    unit: [0, 0, 2.9, -2.5],
    hull: [-0.9404979944229126, -0.23427900671958923, 0.24612368643283844, 0, -0.24171452224254608, 0.9703474044799805, -0, 0, -0.2388254851102829, -0.05949166789650917, -0.9692384004592896, 0, 0, 0.5, 0, 1],
    turret: [-0.7814832925796509, -0.19466827809810638, -0.5927799940109253, 0, -0.24171452224254608, 0.9703474044799805, -0, 0, 0.5752025246620178, 0.14328353106975555, -0.8053644299507141, 0, -0.05954835191369057, 1.3405301570892334, -0.036918554455041885, 1],
  },
  {
    pivot: [0.78, 0.3, 0],
    unit: [120.25, 7.5, 0.7, 0.7],
    hull: [0.7663293480873108, -0.06574233621358871, 0.6390752792358398, 0, 0.0027282508090138435, 0.995074450969696, 0.09909283369779587, 0, -0.6424421072006226, -0.07419418543577194, 0.7627341747283936, 0, 120.25, 0.4390053451061249, 7.5, 1],
    turret: [0.7663293480873108, -0.06574233621358871, 0.6390752792358398, 0, 0.0027282508090138435, 0.995074450969696, 0.09909283369779587, 0, -0.6424421072006226, -0.07419418543577194, 0.7627341747283936, 0, 120.84855651855469, 0.6862486600875854, 8.028206825256348, 1],
  },
] as const;

test('for a built-in shape (no sideways pivot) the matrices are bit-identical to the old vehicles.ts', () => {
  for (const { pivot, unit, hull: expectedHull, turret: expectedTurret } of PINNED) {
    const hull = new Float32Array(16);
    const turret = new Float32Array(16);
    const [x, z, facing, aim] = unit.map(Math.fround);
    writeVehicleMatrices(hilly, hull, turret, pivot, 0, x, z, facing, aim);
    for (const [name, actual, expected] of [['hull', hull, expectedHull], ['turret', turret, expectedTurret]] as const) {
      expected.forEach((value, i) => assert.ok(Object.is(actual[i], value), `pivot ${pivot.join(', ')}: ${name}[${i}] is ${actual[i]}, not ${value}`));
    }
  }
});
