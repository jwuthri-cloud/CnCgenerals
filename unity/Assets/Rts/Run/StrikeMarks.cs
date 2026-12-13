// The public warning markers of superweapon uses as marks (milestone-1 section 3.6: every player sees them). During
// the 3 s warning: a red ring as wide as the reach of the effect, pulsing, and an inner ring that shrinks to the centre
// as the time runs out. Once the effect has started (the swarm and the shells go on for seconds), an amber ring.
// Hand-written; the rules (reach, seconds, started) come from Rts.Play.HudModelModule.StrikeMarkers.
using System;
using System.Collections.Generic;
using Rts.Play;
using Rts.Sim;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    public sealed class StrikeMarks
    {
        public const double LIFT = 0.06;
        public const double LINE = 0.18; // world units
        public const double PULSE_HZ = 2;
        public static readonly double[] WARNING = { 0.93, 0.25, 0.16 };
        public static readonly double[] ACTIVE = { 0.95, 0.62, 0.2 };
        private double clockMs;

        /// Adds the marks of every use under way in the snapshot. dtMs: milliseconds since the last frame.
        public void Update(double dtMs, Snapshot latest, Heightfield ground, MarkList out_)
        {
            if (!IsFinite(dtMs) || dtMs < 0) throw new SimException("strike marks: dtMs must be finite and >= 0, got " + dtMs);
            clockMs += dtMs;
            if (latest == null) return;
            foreach (StrikeMarker marker in HudModelModule.StrikeMarkers(latest))
            {
                double y = ground.HeightAt(marker.x, marker.z) + LIFT;
                double pulse = 0.5 + 0.5 * Sin(clockMs / 1000 * PULSE_HZ * 2 * PI);
                double[] colour = marker.started ? ACTIVE : WARNING;
                Ring(out_, marker.x, y, marker.z, 2 * marker.radius, colour, marker.started ? 0.55 : 0.55 + 0.45 * pulse);
                if (marker.started) continue;
                // The countdown: the inner ring's share of the outer one is the share of the warning left.
                double share = Max(0.05, Min(1, marker.seconds / 3.0));
                Ring(out_, marker.x, y, marker.z, 2 * marker.radius * share, colour, 0.8);
            }
        }

        private static void Ring(MarkList out_, double x, double y, double z, double diameter, double[] colour, double alpha)
        {
            Mark mark = out_.Add(MarkShape.Band);
            mark.x = x;
            mark.y = y;
            mark.z = z;
            mark.size = diameter;
            mark.line = LINE;
            mark.lift = LIFT;
            mark.r = colour[0];
            mark.g = colour[1];
            mark.b = colour[2];
            mark.a = (float)alpha;
        }
    }
}
