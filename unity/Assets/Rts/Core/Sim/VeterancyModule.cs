// Port of src/sim/veterancy.ts (docs/unity/port-conventions.md).
// Unit veterancy (milestone-1 section 3.4): XP from kills, Iraq shared lessons, Soviet hardening;
// levels and their bonuses live in the bonus channel (UpgradesModule.LevelOf).
using System;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.UpgradesModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class VeterancyModule
    {
        /// A live unit (not a structure) with a weapon: the only kind that gains XP.
        public static bool IsLiveArmedUnit(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            return state.alive[i] == 1 && state.hp[i] > 0 && state.types.hasWeapon[type] == 1 && state.types.isStructure[type] != 1;
        }

        /// Entity i gains `amount` XP (capped at INT32_MAX). On a promotion its health keeps its ratio to the
        /// new max HP, then heals PROMOTION_HEAL_PERCENT of the new max HP per level gained, up to the max.
        public static void GainXp(WorldState state, int i, int amount)
        {
            if (amount <= 0) return;
            int level = LevelOf(state, i);
            int before = EntityMaxHpOf(state, i);
            state.xp[i] = (int)Js.Min((long)INT32_MAX, (long)state.xp[i] + amount);
            int gained = LevelOf(state, i) - level;
            if (gained == 0) return;
            int after = EntityMaxHpOf(state, i);
            RescaleHealth(state, i, before, after);
            state.hp[i] = Js.Min(after, state.hp[i] + (int)((long)after * PROMOTION_HEAL_PERCENT * gained / 100));
        }

        /// XP for killing `victim`: its cost * (100 + 50 * its level) / 100; 0 while under construction.
        public static int KillXp(WorldState state, int victim)
        {
            if (state.constructionLeft[victim] > 0) return 0;
            int cost = state.types.buildCost[state.typeIndex[victim]];
            return (int)((long)cost * (100 + KILL_XP_LEVEL_PERCENT * LevelOf(state, victim)) / 100);
        }

        /// The killer (a live armed unit) gains the kill XP of `victim`. When its owner's faction shares
        /// lessons, every other own live armed unit within sharedXpRadius of the victim gains sharedXpPercent
        /// of it, rounded down, by ascending index; a shared gain is not shared again.
        public static void AwardKillXp(WorldState state, int killer, int victim)
        {
            int xp = KillXp(state, victim);
            GainXp(state, killer, xp);
            FactionDef faction = state.playerFaction[state.owner[killer]];
            if (faction.sharedXpPercent == 0) return;
            int share = (int)((long)xp * faction.sharedXpPercent / 100);
            long radiusSq = (long)faction.sharedXpRadius * faction.sharedXpRadius;
            for (int j = 0; j < state.highWater; j++)
            {
                if (j == killer || state.owner[j] != state.owner[killer] || !IsLiveArmedUnit(state, j)) continue;
                int dx = state.x[j] - state.x[victim];
                int dy = state.y[j] - state.y[victim];
                if ((long)dx * dx + (long)dy * dy <= radiusSq) GainXp(state, j, share);
            }
        }

        /// Hardening: a live armed unit whose faction hardens gains, for `damage` it took and survived,
        /// damage * cost * hardeningPercent / (100 * its max HP) XP, truncated.
        public static void Harden(WorldState state, int i, int damage)
        {
            int percent = state.playerFaction[state.owner[i]].hardeningPercent;
            if (percent == 0 || !IsLiveArmedUnit(state, i)) return;
            int cost = state.types.buildCost[state.typeIndex[i]];
            // damage < hp <= ~1e9, cost <= 1e6, percent <= 100: the product needs a long; the quotient fits an int.
            GainXp(state, i, (int)((long)damage * cost * percent / (100L * EntityMaxHpOf(state, i))));
        }
    }
}
