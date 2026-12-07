// The eight flow directions. Direction d points at angle d * 128 (section 3: 0 is +x, 256 is +y).

export const DIRECTION_COUNT = 8;
export const NO_PATH = 255;
export const ANGLE_PER_DIRECTION = 128;

export const DIR_DX: readonly number[] = [1, 1, 0, -1, -1, -1, 0, 1];
export const DIR_DY: readonly number[] = [0, 1, 1, 1, 0, -1, -1, -1];

export const DIR_COST: readonly number[] = [10, 14, 10, 14, 10, 14, 10, 14];

// 1024 times the cosine of 45 degrees, rounded: the length of each axis component of a diagonal unit vector.
const DIAGONAL_COMPONENT = 724;

export function isDiagonal(direction: number): boolean {
  return (direction & 1) === 1;
}

/** Length of each non-zero axis component when moving `distance` along `direction`. */
export function axisStep(direction: number, distance: number): number {
  return isDiagonal(direction) ? (distance * DIAGONAL_COMPONENT) >> 10 : distance;
}
