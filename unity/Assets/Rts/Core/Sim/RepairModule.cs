// Port of src/sim/repair.ts (docs/unity/port-conventions.md).
// Repairs (tick step 10, after the deaths): repair units and field repair (milestone-1 section 2.1).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.UpgradesModule;

namespace Rts.Sim
{
    public static class RepairModule
    {
        /// Once per second (tick a multiple of 30), by ascending index:
        /// - a repair unit (Repair Truck, Recovery Crew) heals own live vehicles within its range (centre
        ///   to centre, not itself) by hpPerSecond, up to max hit points: every such vehicle, or with
        ///   `single` only the nearest damaged one (ties to the lower index);
        /// - then a unit whose player's faction has field repair, and that has neither fired nor been hit
        ///   for fieldRepairDelayTicks, heals fieldRepairPercentPerSecond of its max hit points (at least 1)
        ///   up to fieldRepairCapPercent of them.
        public static void ApplyRepairs(WorldState state)
        {
            // tick >= 0: C# % equals JS %.
            if (state.tick % TICKS_PER_SECOND != 0) return;
            UnitTypeTable types = state.types;
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] == 1 && types.repairRange[state.typeIndex[i]] > 0) RepairAround(state, i);
            }
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] == 1 && types.isStructure[state.typeIndex[i]] != 1) FieldRepair(state, i);
            }
        }

        private static void RepairAround(WorldState state, int r)
        {
            UnitTypeTable types = state.types;
            int type = state.typeIndex[r];
            long rangeSq = (long)types.repairRange[type] * types.repairRange[type];
            int amount = types.repairHp[type];
            bool single = types.repairSingle[type] == 1;
            int best = NO_ENTITY;
            long bestDistSq = 0L;
            for (int j = 0; j < state.highWater; j++)
            {
                if (j == r || state.alive[j] != 1 || state.owner[j] != state.owner[r] || types.isVehicle[state.typeIndex[j]] != 1) continue;
                int maxHp = MaxHpOf(state, state.owner[j], state.typeIndex[j]);
                if (state.hp[j] <= 0 || state.hp[j] >= maxHp) continue;
                int dx = state.x[j] - state.x[r];
                int dy = state.y[j] - state.y[r];
                long d = (long)dx * dx + (long)dy * dy;
                if (d > rangeSq) continue;
                if (!single) Heal(state, j, amount, maxHp);
                else if (best == NO_ENTITY || d < bestDistSq)
                {
                    best = j;
                    bestDistSq = d;
                }
            }
            if (best != NO_ENTITY) Heal(state, best, amount, MaxHpOf(state, state.owner[best], state.typeIndex[best]));
        }

        private static void FieldRepair(WorldState state, int i)
        {
            FactionDef faction = state.playerFaction[state.owner[i]];
            int capPercent = RepairCapOf(state, state.owner[i]);
            if (capPercent == 0 || state.tick - state.lastCombatTick[i] < faction.fieldRepairDelayTicks) return;
            int maxHp = MaxHpOf(state, state.owner[i], state.typeIndex[i]);
            // maxHp <= 2^31 - 1 and percent <= 100: long products; the quotients fit an int.
            int cap = (int)((long)maxHp * capPercent / 100);
            if (state.hp[i] >= cap) return;
            Heal(state, i, (int)Js.Max(1L, (long)maxHp * faction.fieldRepairPercentPerSecond / 100), cap);
        }

        private static void Heal(WorldState state, int i, int amount, int limit)
        {
            state.hp[i] = (int)Js.Min((long)limit, (long)state.hp[i] + amount);
        }
    }
}
