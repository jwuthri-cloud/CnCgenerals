// Port of src/sim/income.ts (docs/unity/port-conventions.md).
// Income buildings (milestone-1 section 3.10). Tick step 15, after the capture points: every
// INCOME_TICKS each complete income building pays its owner, by ascending index. The pay grows by
// perMinute for each full minute since completion (stillSince of a structure is its completion
// tick), up to its cap; the owner's contracts bonus comes on top, as for a Pump Station.
using System;
using static Rts.Sim.ConstantsModule;

namespace Rts.Sim
{
    public static class IncomeModule
    {
        public static void PayIncome(WorldState state)
        {
            if (!state.types.anyIncome || state.tick % INCOME_TICKS != 0) return;
            for (int i = 0; i < state.highWater; i++)
            {
                int type = state.typeIndex[i];
                if (state.alive[i] != 1 || state.types.incomeCredits[type] == 0 || state.constructionLeft[i] > 0) continue;
                int p = state.owner[i];
                state.credits[p] = (int)Js.Min((long)INT32_MAX, (long)state.credits[p] + IncomePayment(state, i));
            }
        }

        /// What income building i pays its owner at its next payment.
        public static int IncomePayment(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            int minutes = (state.tick - state.stillSince[i]) / INCOME_MINUTE_TICKS;
            int pay = (int)Js.Min((long)state.types.incomeCap[type], state.types.incomeCredits[type] + (long)minutes * state.types.incomePerMinute[type]);
            return pay + (int)((long)pay * state.playerFaction[state.owner[i]].contractsPercent / 100);
        }

        /// The bounty percent of `player`: the largest of its complete income buildings' (shares do not stack).
        public static int BountyPercent(WorldState state, int player)
        {
            if (!state.types.anyIncome) return 0;
            int best = 0;
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] != 1 || state.owner[i] != player || state.constructionLeft[i] > 0) continue;
                best = Js.Max(best, state.types.incomeBounty[state.typeIndex[i]]);
            }
            return best;
        }
    }
}
