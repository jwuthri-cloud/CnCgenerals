// Port of src/play/view.ts (docs/unity/port-conventions.md).
// The two latest snapshots of the match and the interpolation between them (play-spec section 8).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;
using static Rts.Sim.ConstantsModule;
using static Rts.Play.ProtocolModule;
using static Rts.Play.ConvertModule;

namespace Rts.Play
{
    public static class ViewModule
    {
        /// TS Speed is an int in C#: 1, 2, 4, 8 or SPEED_MAX (ProtocolModule). internal: the MatchView setter calls it.
        internal static int CheckSpeed(int speed)
        {
            if (!Includes(SPEEDS, speed)) throw new SimException("match view: unknown speed " + speed);
            return speed;
        }

        /// Row of entity index `id` in a snapshot (rows are in ascending entity index), or -1.
        internal static int FindRow(Snapshot snapshot, int id)
        {
            int low = 0;
            int high = snapshot.count - 1;
            while (low <= high)
            {
                int middle = (low + high) >> 1;
                int value = snapshot.id[middle];
                if (value == id) return middle;
                if (value < id) low = middle + 1;
                else high = middle - 1;
            }
            return -1;
        }

        public static MatchView CreateMatchView(int initialSpeed)
        {
            return new MatchView(CheckSpeed(initialSpeed));
        }
    }

    /// The two latest snapshots of the match and the interpolation between them (TS: type MatchView of
    /// src/play/types.ts, made by createMatchView). TS: the object literal of createMatchView; its closures
    /// become methods, the captured state becomes fields.
    public sealed class MatchView
    {
        /// TS: getter over `let latest`; null before the first Push. The same object that Push received.
        public Snapshot latest { get; private set; }
        /// TS: getter over `let previous`; null until the second Push.
        public Snapshot previous { get; private set; }

        /// TS: get speed / set speed(value). 1, 2, 4, 8 or ProtocolModule.SPEED_MAX. The setter throws
        /// "unknown speed" (ViewModule.CheckSpeed) before it changes anything.
        public int speed
        {
            get { return speedValue; }
            set
            {
                if (ViewModule.CheckSpeed(value) != speedValue) speedChangedSinceLatest = true;
                speedValue = value;
            }
        }

        private int speedValue;         // TS: let speed
        private double latestArrivalMs; // ms (nowMs of the latest Push); 0 at first
        /// The speed changed after the latest snapshot arrived. The pair was made at the old speed, so
        /// the interval of the new speed would be wrong (at 'max' a pair can span hundreds of ticks):
        /// the latest positions are drawn until the next snapshot.
        private bool speedChangedSinceLatest;

        /// speed: already checked by CreateMatchView.
        internal MatchView(int speed)
        {
            speedValue = speed;
            latest = null;
            previous = null;
            latestArrivalMs = 0;
            speedChangedSinceLatest = false;
        }

        private Snapshot RequireLatest()
        {
            if (latest == null) throw new SimException("match view: no snapshot yet");
            return latest;
        }

        /// JS: Number.isInteger is always true for an int; only the range check is left.
        private void CheckRow(Snapshot snapshot, int row)
        {
            if (row < 0 || row >= snapshot.count)
            {
                throw new SimException("match view: row " + row + " is outside the latest snapshot (" + snapshot.count + " rows)");
            }
        }

        /// Row in `previous` of the entity at `row` of `latest`, or -1 when it is new.
        public int PreviousRow(int row)
        {
            Snapshot current = RequireLatest();
            CheckRow(current, row);
            if (previous == null) return -1;
            int found = ViewModule.FindRow(previous, current.id[row]);
            return found >= 0 && previous.serial[found] == current.serial[row] ? found : -1;
        }

        /// Takes a new snapshot; `nowMs` is its arrival time.
        public void Push(Snapshot snapshot, double nowMs)
        {
            if (latest != null && snapshot.tick <= latest.tick)
            {
                throw new SimException("match view: snapshot tick " + snapshot.tick + " does not grow (latest tick " + latest.tick + ")");
            }
            previous = latest;
            latest = snapshot;
            latestArrivalMs = nowMs;
            speedChangedSinceLatest = false;
        }

        /// Factor in [0, 1] between `previous` and `latest` at `nowMs`.
        public double Alpha(double nowMs)
        {
            // TS: speed === 'max'
            if (latest == null || previous == null || speedValue == SPEED_MAX || speedChangedSinceLatest) return 1.0;
            // A real division of two integer products: the left side is cast to double.
            double intervalMs = ((double)(latest.tick - previous.tick) * 1000) / (TICKS_PER_SECOND * speedValue);
            return Min(Max((nowMs - latestArrivalMs) / intervalMs, 0.0), 1.0);
        }

        /// Row of an entity in `latest`, or -1 when it is gone (dead, or its index now has another serial).
        public int RowOf(EntityRef ref_) // ref_: TS `ref` (C# keyword)
        {
            if (latest == null) return -1;
            int row = ViewModule.FindRow(latest, ref_.id);
            return row >= 0 && latest.serial[row] == ref_.serial ? row : -1;
        }

        /// World position of the entity at `row` of `latest`, interpolated from `previous` by `alpha`; writes and returns out_.
        public GroundPoint PositionOf(int row, double alpha, GroundPoint out_) // out_: TS `out` (C# keyword)
        {
            Snapshot current = RequireLatest();
            int before = PreviousRow(row);
            int x = current.x[row];
            int y = current.y[row];
            if (before < 0 || previous == null)
            {
                out_.x = ToWorld(x);
                out_.z = ToWorld(y);
            }
            else
            {
                // JS: the difference of two int32 values is exact in a double; so is (double)x - prev.
                out_.x = ToWorld(previous.x[before] + ((double)x - previous.x[before]) * alpha);
                out_.z = ToWorld(previous.y[before] + ((double)y - previous.y[before]) * alpha);
            }
            return out_;
        }
    }
}
