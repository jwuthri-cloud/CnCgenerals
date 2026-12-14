// The effects of the rank powers (milestone-1 section 3.4) in a match. Visual only: nothing here reaches the
// simulation. Everything is read from the snapshots and drawn into the match's FxView, so an effect in the viewer's
// fog is hidden like any other effect there; the public markers (Rts.Run.PowerMarks) still show.
// - Strike (Marked Strike): when its marker goes (it landed), a blast as wide as its reach and three impacts in it.
// - Jam (Signal Jam): blue sparks that flicker over the area while it lasts.
// - Smoke (Smoke Screen): grey puffs that keep the area under a cloud while it lasts.
// - Heal (Field Workshop): a mint ring of light from the centre each second, and green motes that rise.
// - Arrival (Survey Kite, Militia Call-up, Air Cover, Armoured Reserve...): a ring of light and a flash under each unit
//   that a summoning power of its owner brought in the last 2 s.
// Promotion (Field Promotion) needs nothing here: the veterancy marks show their gold frame (Rts.Run.HealthBars).
// Credits and boosts show on the HUD (Rts.Run HudPowers.cs). The emission follows the game ticks, so it stops while
// the match is paused.
using System.Collections.Generic;
using Rts.Data;
using Rts.Play;
using Rts.Sim;
using UnityEngine;

namespace Rts.Game
{
    public sealed class PowerViews
    {
        private const int ARRIVAL_TICKS = 2 * ConstantsModule.TICKS_PER_SECOND;
        private static readonly Color JAM = new Color(0.45f, 0.7f, 1f, 1f);
        private static readonly Color HEAL = new Color(0.55f, 0.95f, 0.65f, 0.8f);

        private int lastTick = -1;
        private int[] lastPowers;
        private readonly Dictionary<string, PowerMarker> strikes = new Dictionary<string, PowerMarker>();
        private readonly Dictionary<string, PowerMarker> nextStrikes = new Dictionary<string, PowerMarker>();
        private readonly HashSet<long> seen = new HashSet<long>();
        private readonly HashSet<long> nextSeen = new HashSet<long>();
        /// Per player and summoned type index: the tick of the last cast that summons it.
        private readonly Dictionary<long, int> summons = new Dictionary<long, int>();

        public void Apply(Snapshot snapshot, FxView fx, Heightfield ground)
        {
            if (snapshot == null || fx == null || ground == null) return;
            int ticks = lastTick < 0 ? 0 : Mathf.Clamp(snapshot.tick - lastTick, 0, 10);
            if (snapshot.tick < lastTick) Reset();
            lastTick = snapshot.tick;
            List<PowerMarker> markers = HudModelModule.PowerMarkers(snapshot);

            // Strikes that landed: their marker is gone.
            nextStrikes.Clear();
            foreach (PowerMarker m in markers)
            {
                if (m.kind == "strike") nextStrikes[m.owner + ":" + m.power + ":" + m.x + ":" + m.z + ":" + (snapshot.tick - m.age)] = m;
            }
            foreach (KeyValuePair<string, PowerMarker> old in strikes)
            {
                if (!nextStrikes.ContainsKey(old.Key)) Land(old.Value, fx, ground);
            }
            strikes.Clear();
            foreach (KeyValuePair<string, PowerMarker> next in nextStrikes) strikes[next.Key] = next.Value;

            // The areas, per game tick.
            for (int t = 0; t < ticks; t++)
            {
                foreach (PowerMarker m in markers)
                {
                    if (m.kind == "jam") Jam(m, fx, ground);
                    else if (m.kind == "smoke") SmokeArea(m, fx, ground);
                    else if (m.kind == "heal") Heal(m, snapshot.tick - ticks + t + 1 - (snapshot.tick - m.age), fx, ground);
                }
            }

            Casts(snapshot);
            Arrivals(snapshot, fx, ground);
        }

        private void Reset()
        {
            lastPowers = null;
            strikes.Clear();
            seen.Clear();
            summons.Clear();
        }

        private static Vector3 At(Heightfield ground, double x, double z, float lift)
        {
            return new Vector3((float)x, (float)ground.HeightAt(x, z) + lift, (float)z);
        }

        /// A point in the disc of the marker, on the ground.
        private static Vector3 InArea(PowerMarker m, FxView fx, Heightfield ground, float lift)
        {
            float a = fx.Random01() * 2f * Mathf.PI;
            float r = Mathf.Sqrt(fx.Random01()) * (float)m.radius;
            return At(ground, m.x + r * Mathf.Cos(a), m.z + r * Mathf.Sin(a), lift);
        }

        private static void Land(PowerMarker m, FxView fx, Heightfield ground)
        {
            fx.Blast(At(ground, m.x, m.z, 0f), Mathf.Max(1f, (float)m.radius));
            for (int i = 0; i < 3; i++) fx.Hit(InArea(m, fx, ground, 0.1f), 1f);
        }

        private static void Jam(PowerMarker m, FxView fx, Heightfield ground)
        {
            // About 9 sparks a second for a 6-tile area.
            if (fx.Random01() > 0.05f * (float)m.radius) return;
            Vector3 at = InArea(m, fx, ground, 0.6f + fx.Random01() * 1.2f);
            fx.Glow(at, Vector3.zero, 0.15f + 0.15f * fx.Random01(), 0.5f, 0.15f, JAM, new Color(0.2f, 0.4f, 1f, 0f), FxView.STAR);
            if (fx.Random01() < 0.3f) fx.Glow(at, Random.insideUnitSphere * 4f, 0.25f, 0.12f, 0.04f, Color.white, new Color(0.4f, 0.6f, 1f, 0f), FxView.STREAK);
        }

        private static void SmokeArea(PowerMarker m, FxView fx, Heightfield ground)
        {
            // Enough puffs of 6 s to keep the area covered: about one a tick for a 4-tile area.
            float rate = 0.06f * (float)(m.radius * m.radius);
            int count = (int)rate + (fx.Random01() < rate - (int)rate ? 1 : 0);
            for (int i = 0; i < count; i++)
            {
                Vector3 at = InArea(m, fx, ground, 0.4f);
                float grey = 0.62f + 0.12f * fx.Random01();
                Vector3 drift = new Vector3(fx.Random01() - 0.5f, 0.25f + 0.2f * fx.Random01(), fx.Random01() - 0.5f) * 0.6f;
                fx.Smoke(at, drift, 5f + 2f * fx.Random01(), 1.6f, 3.4f, new Color(grey, grey, grey, 0.7f), new Color(grey, grey, grey, 0f), -0.02f, 0.4f);
            }
        }

        /// sinceCast: game ticks since the cast.
        private static void Heal(PowerMarker m, int sinceCast, FxView fx, Heightfield ground)
        {
            if (sinceCast % ConstantsModule.TICKS_PER_SECOND == 0)
            {
                fx.Ring(At(ground, m.x, m.z, 0.05f), 0.3f, 2f * (float)m.radius, 0.9f, HEAL);
            }
            if (fx.Random01() < 0.35f)
            {
                fx.Glow(InArea(m, fx, ground, 0.2f), Vector3.up * (1.2f + fx.Random01()), 1.1f, 0.35f, 0.1f, HEAL, new Color(0.3f, 1f, 0.5f, 0f), FxView.DISC);
            }
        }

        /// A cooldown that went up is a cast; a cast of a summoning power marks its types for the arrival flash.
        private void Casts(Snapshot snapshot)
        {
            int[] powers = snapshot.powers;
            if (powers == null) return;
            PowerDef[] defs = MatchDataModule.MATCH_POWERS;
            if (lastPowers != null && lastPowers.Length == powers.Length)
            {
                for (int k = 0; k < powers.Length; k += ProtocolModule.POWER_STATE_FIELDS)
                {
                    if (powers[k + 1] <= lastPowers[k + 1]) continue;
                    int index = k / ProtocolModule.POWER_STATE_FIELDS;
                    int player = index / defs.Length;
                    PowerDef def = defs[index % defs.Length];
                    if (def.units == null) continue;
                    foreach (int type in def.units) summons[((long)player << 32) | (uint)type] = snapshot.tick;
                }
            }
            lastPowers = (int[])powers.Clone();
        }

        private void Arrivals(Snapshot snapshot, FxView fx, Heightfield ground)
        {
            bool primed = seen.Count > 0;
            nextSeen.Clear();
            for (int row = 0; row < snapshot.count; row++)
            {
                long key = ((long)snapshot.id[row] << 32) | snapshot.serial[row];
                nextSeen.Add(key);
                if (!primed || seen.Contains(key)) continue;
                int cast;
                if (!summons.TryGetValue(((long)snapshot.owner[row] << 32) | (uint)snapshot.typeIndex[row], out cast)) continue;
                if (snapshot.tick - cast > ARRIVAL_TICKS) continue;
                double x = ConvertModule.ToWorld(snapshot.x[row]), z = ConvertModule.ToWorld(snapshot.y[row]);
                Vector3 at = At(ground, x, z, 0.05f);
                fx.Ring(at, 0.3f, 3f, 0.6f, new Color(1f, 0.8f, 0.45f, 0.7f));
                fx.Glow(at + Vector3.up * 0.8f, Vector3.zero, 0.35f, 1.6f, 2.4f, new Color(1f, 0.9f, 0.7f, 0.8f), new Color(1f, 0.6f, 0.2f, 0f), FxView.DISC);
            }
            seen.Clear();
            foreach (long key in nextSeen) seen.Add(key);
        }
    }
}
