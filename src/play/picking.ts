// The ground point under a ray (play-spec section 8, "Ground"): march through the box of the map
// in short steps, then refine the step that crossed the ground by halving it.

import type { GroundPoint, Heightfield } from './types.ts';

type Vector = readonly [number, number, number];

/** Longest march step in world units. */
const MAX_STEP = 0.25;
const REFINE_HALVINGS = 8;
/** A point this close above the ground counts as on it, so that rounding cannot skip a flat top face. */
const ON_GROUND_TOLERANCE = 1e-9;

function checkVector(vector: Vector, name: string): void {
  if (vector.length !== 3 || !vector.every(Number.isFinite)) {
    throw new Error(`pickGround: ${name} must be three finite numbers, got [${vector.join(', ')}]`);
  }
}

/** The part [enter, exit] of the ray (t >= 0) inside the box, or null when it misses the box. */
function clipToBox(origin: Vector, direction: Vector, boxMax: Vector): { enter: number; exit: number } | null {
  let enter = 0;
  let exit = Infinity;
  for (let axis = 0; axis < 3; axis++) {
    const start = origin[axis];
    const step = direction[axis];
    if (step === 0) {
      if (start < 0 || start > boxMax[axis]) return null;
      continue;
    }
    const first = (0 - start) / step;
    const second = (boxMax[axis] - start) / step;
    enter = Math.max(enter, Math.min(first, second));
    exit = Math.min(exit, Math.max(first, second));
  }
  return enter <= exit ? { enter, exit } : null;
}

export function pickGround(origin: Vector, direction: Vector, ground: Heightfield): GroundPoint | null {
  checkVector(origin, 'origin');
  checkVector(direction, 'direction');
  const length = Math.hypot(direction[0], direction[1], direction[2]);
  if (length === 0) throw new Error('pickGround: direction must not be zero');
  const span = clipToBox(origin, direction, [ground.width, ground.maxHeight, ground.height]);
  if (span === null) return null;

  const isBelow = (t: number): boolean =>
    origin[1] + direction[1] * t <= ground.heightAt(origin[0] + direction[0] * t, origin[2] + direction[2] * t) + ON_GROUND_TOLERANCE;
  // Rounding can put a point on the box face a hair outside the map.
  const pointAt = (t: number): GroundPoint => ({
    x: Math.min(Math.max(origin[0] + direction[0] * t, 0), ground.width),
    z: Math.min(Math.max(origin[2] + direction[2] * t, 0), ground.height),
  });

  if (isBelow(span.enter)) return pointAt(span.enter);
  const stepT = MAX_STEP / length;
  let above = span.enter;
  while (above < span.exit) {
    const next = Math.min(above + stepT, span.exit);
    if (isBelow(next)) return pointAt(refine(isBelow, above, next));
    above = next;
  }
  return null;
}

/** Halves the bracket [above, below] a fixed number of times; returns the end that is on or below the ground. */
function refine(isBelow: (t: number) => boolean, above: number, below: number): number {
  let low = above;
  let high = below;
  for (let i = 0; i < REFINE_HALVINGS; i++) {
    const middle = (low + high) / 2;
    if (isBelow(middle)) high = middle;
    else low = middle;
  }
  return high;
}
