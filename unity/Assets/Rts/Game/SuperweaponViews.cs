// The superweapon effects of a match (milestone-1 section 3.6). Each use that the simulation starts plays the
// animation of SuperweaponFx on the superweapon's own model, at the target. The simulation's effect starts 3 s after
// the order, and so does the animation's 3 s marker: the animation's time follows the simulation's ticks (its marker
// time plus the game time since the order), so its impacts come with the simulation's shots at any game speed and it
// stops while the match is paused. Visual only: the animation's impact points are its own seeded points
// near the target, its projectiles are the grey stand-ins of SuperweaponFx (no projectile model is loaded in a
// match), and the Reserve Depot's battle group is the simulation's own units, so the animation has no convoy.
// The particles are FxView's, so a strike that lands in the viewer's fog is hidden like any other effect there (the
// public 3 s marker of Rts.Run.StrikeMarks still shows).
using System;
using System.Collections.Generic;
using Rts.Data;
using Rts.Play;
using Rts.Run;
using Rts.Sim;
using UnityEngine;

namespace Rts.Game
{
    public sealed class SuperweaponViews : IDisposable
    {
        private const float STEP = 0.1f; // SuperweaponFx.Advance clamps a step to 0.1 s
        private static readonly string[] KIND_TYPES = { "usa_glide_strike_silo", "china_swarm_launcher", "soviet_siege_cannon", "iraq_reserve_depot" };

        private readonly List<SuperweaponFx> playing = new List<SuperweaponFx>();
        private readonly List<int> orderTicks = new List<int>();
        private readonly List<int> kinds = new List<int>();
        private readonly HashSet<string> started = new HashSet<string>();

        /// Starts the animation of every new use of the snapshot, then moves every animation on to the snapshot's tick.
        /// dt is not used: the game time drives the animations.
        public void Apply(Snapshot snapshot, EntityViews views, FxView fx, Heightfield ground, float dt)
        {
            if (snapshot == null) return;
            if (snapshot.strikes != null && views != null && fx != null && ground != null) StartNew(snapshot, views, fx, ground);
            for (int i = playing.Count - 1; i >= 0; i--)
            {
                SuperweaponFx one = playing[i];
                bool done;
                try
                {
                    WindTo(one, AnimationTime(kinds[i], orderTicks[i], snapshot.tick));
                    done = one.time > one.duration;
                }
                catch (Exception error)
                {
                    // The superweapon's model went away (destroyed, or out of the views): the animation stops.
                    Debug.LogWarning("SuperweaponViews: an animation stopped. " + error.Message);
                    done = true;
                }
                if (!done) continue;
                try { one.Dispose(); } catch (Exception) { }
                playing.RemoveAt(i);
                orderTicks.RemoveAt(i);
                kinds.RemoveAt(i);
            }
        }

        /// The animation time at a tick: its marker time at the order, plus the game time since.
        private static float AnimationTime(int kind, int orderTick, int tick)
        {
            return SuperweaponFx.MARKER_STARTS[kind] + (tick - orderTick) / (float)ConstantsModule.TICKS_PER_SECOND;
        }

        private static void WindTo(SuperweaponFx one, float time)
        {
            while (one.time + STEP <= time) one.Advance(STEP);
            if (time > one.time) one.Advance(time - one.time);
        }

        private void StartNew(Snapshot snapshot, EntityViews views, FxView fx, Heightfield ground)
        {
            int[] list = snapshot.strikes;
            for (int k = 0; k < list.Length; k += ProtocolModule.STRIKE_FIELDS)
            {
                int owner = list[k], typeIndex = list[k + 1], x = list[k + 2], y = list[k + 3], ticks = list[k + 4], shotsLeft = list[k + 5];
                SuperweaponDef sw = MatchDataModule.MATCH_UNIT_TYPES[typeIndex].structure.superweapon;
                // The tick of the order: the first shot comes warningTicks after it, each later one intervalTicks apart.
                int shotsDone = (sw.aim == ConstantsModule.SW_AIM_REINFORCE ? 1 : sw.shots) - shotsLeft;
                int orderTick = snapshot.tick + ticks - sw.warningTicks - shotsDone * sw.intervalTicks;
                string key = owner + ":" + x + ":" + y + ":" + orderTick;
                if (!started.Add(key)) continue;
                int kind = Array.IndexOf(KIND_TYPES, MatchDataModule.MATCH_UNIT_TYPES[typeIndex].id);
                Transform building = SourceRoot(snapshot, owner, typeIndex, views);
                if (kind < 0 || building == null) continue;
                Vector3 target = new Vector3(x / (float)ConstantsModule.FP_ONE, 0f, y / (float)ConstantsModule.FP_ONE);
                SuperweaponFx one = new SuperweaponFx((SuperweaponKind)kind, building, target, ground, fx, orderTick * 31 + owner, null, null);
                // The part before the order (the launch) is skipped without its particles.
                fx.muted = true;
                try { WindTo(one, AnimationTime(kind, orderTick, snapshot.tick)); }
                finally { fx.muted = false; }
                playing.Add(one);
                orderTicks.Add(orderTick);
                kinds.Add(kind);
            }
        }

        /// The drawn model of the owner's superweapon of that type (one per player), or null.
        private static Transform SourceRoot(Snapshot snapshot, int owner, int typeIndex, EntityViews views)
        {
            int[] s = snapshot.superweapons;
            if (s == null) return null;
            for (int k = 0; k < s.Length; k += ProtocolModule.SUPERWEAPON_FIELDS)
            {
                if (s[k + 1] != owner || s[k + 2] != typeIndex) continue;
                for (int row = 0; row < snapshot.count; row++)
                {
                    if (snapshot.id[row] == s[k]) return views.RootOf(MatchFeed.KeyOf(s[k], snapshot.serial[row]));
                }
            }
            return null;
        }

        public void Dispose()
        {
            foreach (SuperweaponFx one in playing)
            {
                try { one.Dispose(); } catch (Exception) { }
            }
            playing.Clear();
            orderTicks.Clear();
            kinds.Clear();
        }
    }
}
