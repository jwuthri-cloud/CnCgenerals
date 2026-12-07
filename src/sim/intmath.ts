// Integer helpers. Every result is an exact integer; no floating-point value is stored.

// isqrt corrects the Newton estimate with exact products, which needs (r + 1)^2 < 2^53.
const ISQRT_MAX_INPUT = 4503599627370496; // 2^52
const TWO_POW_32 = 4294967296;

/** Floor of the square root of an integer in [0, 2^52]. */
export function isqrt(n: number): number {
  if (!Number.isInteger(n) || n < 0 || n > ISQRT_MAX_INPUT) {
    throw new Error(`isqrt: input must be an integer in [0, 2^52], got ${n}`);
  }
  if (n < 2) return n;
  let x = initialRootGuess(n);
  for (;;) {
    const next = Math.floor((x + Math.floor(n / x)) / 2);
    if (next >= x) break;
    x = next;
  }
  // Float division can be off by one near 2^52; fix with exact integer products.
  while (x * x > n) x -= 1;
  while ((x + 1) * (x + 1) <= n) x += 1;
  return x;
}

/**
 * Floor of the square root of an integer in [0, 2^31), without input checks, for hot paths
 * whose input is bounded by construction. Integer Newton steps from a power of two that is
 * at least the root decrease to the floor of the root.
 */
export function isqrtSmall(n: number): number {
  if (n < 2) return n;
  let x = 1 << ((33 - Math.clz32(n)) >> 1);
  for (;;) {
    const next = (x + Math.trunc(n / x)) >> 1;
    if (next >= x) return x;
    x = next;
  }
}

/** A power of two that is at least the square root of n, for n >= 2. */
function initialRootGuess(n: number): number {
  const bits = n < TWO_POW_32 ? 32 - Math.clz32(n) : 64 - Math.clz32(Math.floor(n / TWO_POW_32));
  const halfBits = (bits + 1) >> 1;
  return halfBits <= 30 ? 1 << halfBits : (1 << (halfBits - 16)) * 65536;
}

/** Integer division rounded toward zero. Exact for |a| <= 2^52. */
export function divTrunc(a: number, b: number): number {
  if (b === 0) throw new Error('divTrunc: division by zero');
  return Math.trunc(a / b);
}

/** Squared distance between two fixed-point points. */
export function distSq(ax: number, ay: number, bx: number, by: number): number {
  const dx = ax - bx;
  const dy = ay - by;
  return dx * dx + dy * dy;
}

// ATAN_TABLE[k] is the arctangent of the ratio k:256, in angle units (1024 per full circle),
// rounded. Generated offline, because the simulation may use only integer math.
const ATAN_TABLE: readonly number[] = [
  0, 1, 1, 2, 3, 3, 4, 4, 5, 6, 6, 7, 8, 8, 9, 10,
  10, 11, 11, 12, 13, 13, 14, 15, 15, 16, 16, 17, 18, 18, 19, 20,
  20, 21, 22, 22, 23, 23, 24, 25, 25, 26, 27, 27, 28, 28, 29, 30,
  30, 31, 31, 32, 33, 33, 34, 34, 35, 36, 36, 37, 38, 38, 39, 39,
  40, 41, 41, 42, 42, 43, 44, 44, 45, 45, 46, 46, 47, 48, 48, 49,
  49, 50, 51, 51, 52, 52, 53, 53, 54, 55, 55, 56, 56, 57, 57, 58,
  58, 59, 60, 60, 61, 61, 62, 62, 63, 63, 64, 65, 65, 66, 66, 67,
  67, 68, 68, 69, 69, 70, 70, 71, 71, 72, 72, 73, 74, 74, 75, 75,
  76, 76, 77, 77, 78, 78, 79, 79, 80, 80, 81, 81, 82, 82, 83, 83,
  84, 84, 84, 85, 85, 86, 86, 87, 87, 88, 88, 89, 89, 90, 90, 91,
  91, 91, 92, 92, 93, 93, 94, 94, 95, 95, 96, 96, 96, 97, 97, 98,
  98, 99, 99, 99, 100, 100, 101, 101, 102, 102, 102, 103, 103, 104, 104, 104,
  105, 105, 106, 106, 106, 107, 107, 108, 108, 108, 109, 109, 110, 110, 110, 111,
  111, 112, 112, 112, 113, 113, 113, 114, 114, 115, 115, 115, 116, 116, 116, 117,
  117, 118, 118, 118, 119, 119, 119, 120, 120, 120, 121, 121, 121, 122, 122, 122,
  123, 123, 123, 124, 124, 124, 125, 125, 125, 126, 126, 126, 127, 127, 127, 128,
  128,
];

/**
 * Angle of the vector (dx, dy) in [0, 1023]: 0 points to +x, 256 to +y.
 * Accuracy is about one angle unit. Components must be at most 2^43 in magnitude.
 */
export function angleOf(dx: number, dy: number): number {
  if (dx === 0 && dy === 0) throw new Error('angleOf: zero vector has no angle');
  const ax = Math.abs(dx);
  const ay = Math.abs(dy);
  // Angle in the first quadrant, from the octant ratio min/max in [0, 1] mapped to 0..256.
  const quadrantAngle = ax >= ay ? ATAN_TABLE[ratioIndex(ay, ax)] : 256 - ATAN_TABLE[ratioIndex(ax, ay)];
  if (dx >= 0) return dy >= 0 ? quadrantAngle : (1024 - quadrantAngle) & 1023;
  return dy >= 0 ? 512 - quadrantAngle : 512 + quadrantAngle;
}

/** small * 256 divided by large, rounded to nearest; requires 0 <= small <= large and large > 0. */
function ratioIndex(small: number, large: number): number {
  return Math.floor((small * 512 + large) / (large * 2));
}
