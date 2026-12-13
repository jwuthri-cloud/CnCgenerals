// Order markers as marks: a ring on the ground that shrinks and fades out in 600 ms, amber for a move, red for an
// attack, blue for a patrol, teal for a guard. Hand-written from the rules of src/render/match/markers.ts (add, update); the Babylon.js calls of that
// file have no twin here. A fixed pool of 16 markers; the oldest marker gives way when the pool is full.
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    public sealed class OrderMarkers
    {
        // The pool: position, kind and age per marker; a marker is alive while its age is below the lifetime.
        // markerX, markerZ and ageMs are Float32Array in the TypeScript (markers.ts:51-54): every store rounds to
        // float, and every read is a double before any arithmetic.
        private readonly float[] markerX = new float[OverlayStyle.MARKER_POOL];
        private readonly float[] markerZ = new float[OverlayStyle.MARKER_POOL];
        private readonly string[] markerKind = new string[OverlayStyle.MARKER_POOL];
        private readonly float[] ageMs = new float[OverlayStyle.MARKER_POOL];
        private int next;

        /// Every slot starts free: age MARKER_LIFE_MS, kind "move" (markers.ts:53-54).
        public OrderMarkers()
        {
            for (int i = 0; i < OverlayStyle.MARKER_POOL; i++)
            {
                markerKind[i] = "move";
                ageMs[i] = (float)OverlayStyle.MARKER_LIFE_MS;
            }
        }

        /// markers.ts add (markers.ts:58-65), the target of ControllerDeps.marker. x, z: world units; kind "move",
        /// "attack", "patrol" or "guard". Throws for a non-finite x or z, and for another kind (the browser fails later, in update).
        /// Stores (float)x, (float)z and age 0 in slot next; then next = (next + 1) % MARKER_POOL.
        public void Add(double x, double z, string kind)
        {
            if (!IsFinite(x) || !IsFinite(z)) throw new SimException("markers: invalid position (" + x + ", " + z + ")");
            if (kind != "move" && kind != "attack" && kind != "patrol" && kind != "guard") throw new SimException("markers: unknown kind \"" + kind + "\"");
            markerX[next] = (float)x;
            markerZ[next] = (float)z;
            markerKind[next] = kind;
            ageMs[next] = 0;
            next = (next + 1) % OverlayStyle.MARKER_POOL;
        }

        /// markers.ts update (markers.ts:66-88) for slots 0 to MARKER_POOL - 1 in order. A live slot (age below
        /// MARKER_LIFE_MS) ages by dtMs (float store) and adds one Band: t = min(1, age / MARKER_LIFE_MS);
        /// size = MARKER_START_DIAMETER x (1 - (1 - MARKER_END_SCALE) x t); line = MARKER_THICKNESS x size
        /// (markers.ts:37); lift = MARKER_LIFT; y = HeightAt(x, z) + MARKER_LIFT; colour by kind; alpha = (float)(1 - t).
        /// A marker that passes the lifetime in this update is still drawn once, with alpha 0.
        /// dtMs: milliseconds since the last frame; throws when it is not finite or below 0.
        public void Update(double dtMs, Heightfield ground, MarkList out_)
        {
            if (!IsFinite(dtMs) || dtMs < 0) throw new SimException("markers: dtMs must be finite and >= 0, got " + dtMs);
            for (int i = 0; i < OverlayStyle.MARKER_POOL; i++)
            {
                if (ageMs[i] >= OverlayStyle.MARKER_LIFE_MS) continue;
                ageMs[i] = (float)((double)ageMs[i] + dtMs);
                double t = Min(1, (double)ageMs[i] / OverlayStyle.MARKER_LIFE_MS);
                double diameter = OverlayStyle.MARKER_START_DIAMETER * (1 - (1 - OverlayStyle.MARKER_END_SCALE) * t);
                double x = markerX[i];
                double z = markerZ[i];
                double y = ground.HeightAt(x, z) + OverlayStyle.MARKER_LIFT;
                string kind = markerKind[i];
                double[] color = kind == "attack" ? OverlayStyle.MARKER_ATTACK : kind == "patrol" ? OverlayStyle.MARKER_PATROL : kind == "guard" ? OverlayStyle.MARKER_GUARD : OverlayStyle.MARKER_MOVE;
                Mark mark = out_.Add(MarkShape.Band);
                mark.x = x;
                mark.y = y;
                mark.z = z;
                mark.size = diameter;
                mark.line = OverlayStyle.MARKER_THICKNESS * diameter;
                mark.lift = OverlayStyle.MARKER_LIFT;
                mark.r = color[0];
                mark.g = color[1];
                mark.b = color[2];
                // The TypeScript stores the alpha in a Float32Array colour buffer (markers.ts:81).
                mark.a = (float)(1 - t);
            }
        }
    }
}
