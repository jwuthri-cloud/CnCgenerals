// The marks of the rank powers (milestone-1 section 3.4), hand-written. The aim: in power mode, an amber ring as wide
// as the power's reach at the ground point under the pointer. The public markers of Rts.Play.HudModelModule.PowerMarkers,
// seen by every player: a strike before it lands as the superweapon marker (a pulsing red ring and an inner ring that
// shrinks to the centre as the delay runs out); a jam area as a flickering blue ring; a smoke area as a grey ring; a heal
// area as a mint ring with a pulse that grows out from the centre each second. Each area ring fades in its last second.
using System;
using Rts.Play;
using Rts.Sim;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    public sealed class PowerMarks
    {
        public static readonly double[] AIM = { 0.97, 0.72, 0.3 };
        public static readonly double[] STRIKE = StrikeMarks.WARNING;
        public static readonly double[] JAM = { 0.45, 0.7, 1.0 };
        public static readonly double[] SMOKE = { 0.72, 0.74, 0.76 };
        public static readonly double[] HEAL = { 0.56, 0.85, 0.65 };
        private double clockMs;

        /// aim: the ground point under the pointer in power mode, else null; aimRadius in world units.
        public void Update(double dtMs, Snapshot latest, GroundPoint aim, double aimRadius, Heightfield ground, MarkList out_)
        {
            if (!IsFinite(dtMs) || dtMs < 0) throw new SimException("power marks: dtMs must be finite and >= 0, got " + dtMs);
            clockMs += dtMs;
            double pulse = 0.5 + 0.5 * Sin(clockMs / 1000 * StrikeMarks.PULSE_HZ * 2 * PI);
            if (aim != null)
            {
                double y = ground.HeightAt(aim.x, aim.z) + StrikeMarks.LIFT;
                Ring(out_, aim.x, y, aim.z, 2 * aimRadius, AIM, 0.6 + 0.3 * pulse);
                Ring(out_, aim.x, y, aim.z, 0.6, AIM, 0.9);
            }
            if (latest == null) return;
            foreach (PowerMarker m in HudModelModule.PowerMarkers(latest))
            {
                double y = ground.HeightAt(m.x, m.z) + StrikeMarks.LIFT;
                double d = 2 * m.radius;
                int left = m.length - m.age;
                double fade = Min(1, left / (double)ConstantsModule.TICKS_PER_SECOND);
                switch (m.kind)
                {
                    case "strike":
                        Ring(out_, m.x, y, m.z, d, STRIKE, 0.55 + 0.45 * pulse);
                        Ring(out_, m.x, y, m.z, d * Max(0.05, Min(1, left / (double)Js.Max(1, m.length))), STRIKE, 0.8);
                        break;
                    case "jam":
                        Ring(out_, m.x, y, m.z, d, JAM, fade * (0.45 + 0.35 * pulse));
                        break;
                    case "smoke":
                        Ring(out_, m.x, y, m.z, d, SMOKE, fade * 0.55);
                        break;
                    case "heal":
                        Ring(out_, m.x, y, m.z, d, HEAL, fade * 0.6);
                        double grow = (m.age % ConstantsModule.TICKS_PER_SECOND) / (double)ConstantsModule.TICKS_PER_SECOND;
                        Ring(out_, m.x, y, m.z, d * Max(0.05, grow), HEAL, fade * 0.7 * (1 - grow));
                        break;
                    default: throw new SimException("power marks: unknown marker kind " + m.kind);
                }
            }
        }

        private static void Ring(MarkList out_, double x, double y, double z, double diameter, double[] colour, double alpha)
        {
            Mark mark = out_.Add(MarkShape.Band);
            mark.x = x;
            mark.y = y;
            mark.z = z;
            mark.size = diameter;
            mark.line = StrikeMarks.LINE;
            mark.lift = StrikeMarks.LIFT;
            mark.r = colour[0];
            mark.g = colour[1];
            mark.b = colour[2];
            mark.a = (float)alpha;
        }
    }
}
