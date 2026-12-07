// The two latest snapshots of the match and the interpolation between them (play-spec section 8).

import { TICKS_PER_SECOND } from '../sim/index.ts';
import { SPEEDS, type EntityRef, type Snapshot, type Speed } from './protocol.ts';
import type { GroundPoint, MatchView } from './types.ts';
import { toWorld } from './convert.ts';

function checkSpeed(speed: Speed): Speed {
  if (!SPEEDS.includes(speed)) throw new Error(`match view: unknown speed ${String(speed)}`);
  return speed;
}

/** Row of entity index `id` in a snapshot (rows are in ascending entity index), or -1. */
function findRow(snapshot: Snapshot, id: number): number {
  let low = 0;
  let high = snapshot.count - 1;
  while (low <= high) {
    const middle = (low + high) >> 1;
    const value = snapshot.id[middle];
    if (value === id) return middle;
    if (value < id) low = middle + 1;
    else high = middle - 1;
  }
  return -1;
}

export function createMatchView(initialSpeed: Speed): MatchView {
  let speed = checkSpeed(initialSpeed);
  let latest: Snapshot | null = null;
  let previous: Snapshot | null = null;
  let latestArrivalMs = 0;
  /**
   * The speed changed after the latest snapshot arrived. The pair was made at the old speed, so
   * the interval of the new speed would be wrong (at 'max' a pair can span hundreds of ticks):
   * the latest positions are drawn until the next snapshot.
   */
  let speedChangedSinceLatest = false;

  function requireLatest(): Snapshot {
    if (latest === null) throw new Error('match view: no snapshot yet');
    return latest;
  }

  function checkRow(snapshot: Snapshot, row: number): void {
    if (!Number.isInteger(row) || row < 0 || row >= snapshot.count) {
      throw new Error(`match view: row ${row} is outside the latest snapshot (${snapshot.count} rows)`);
    }
  }

  function previousRow(row: number): number {
    const current = requireLatest();
    checkRow(current, row);
    if (previous === null) return -1;
    const found = findRow(previous, current.id[row]);
    return found >= 0 && previous.serial[found] === current.serial[row] ? found : -1;
  }

  return {
    get latest() {
      return latest;
    },
    get previous() {
      return previous;
    },
    get speed() {
      return speed;
    },
    set speed(value: Speed) {
      if (checkSpeed(value) !== speed) speedChangedSinceLatest = true;
      speed = value;
    },
    push(snapshot, nowMs) {
      if (latest !== null && snapshot.tick <= latest.tick) {
        throw new Error(`match view: snapshot tick ${snapshot.tick} does not grow (latest tick ${latest.tick})`);
      }
      previous = latest;
      latest = snapshot;
      latestArrivalMs = nowMs;
      speedChangedSinceLatest = false;
    },
    alpha(nowMs) {
      if (latest === null || previous === null || speed === 'max' || speedChangedSinceLatest) return 1;
      const intervalMs = ((latest.tick - previous.tick) * 1000) / (TICKS_PER_SECOND * speed);
      return Math.min(Math.max((nowMs - latestArrivalMs) / intervalMs, 0), 1);
    },
    rowOf(ref: EntityRef) {
      if (latest === null) return -1;
      const row = findRow(latest, ref.id);
      return row >= 0 && latest.serial[row] === ref.serial ? row : -1;
    },
    previousRow,
    positionOf(row: number, alpha: number, out: GroundPoint) {
      const current = requireLatest();
      const before = previousRow(row);
      const x = current.x[row];
      const y = current.y[row];
      if (before < 0 || previous === null) {
        out.x = toWorld(x);
        out.z = toWorld(y);
      } else {
        out.x = toWorld(previous.x[before] + (x - previous.x[before]) * alpha);
        out.z = toWorld(previous.y[before] + (y - previous.y[before]) * alpha);
      }
      return out;
    },
  };
}
