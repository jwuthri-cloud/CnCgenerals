// Port of src/sim/deaths.ts (docs/unity/port-conventions.md).
// Deaths (tick step 9): remove entities whose hit points reached 0.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.GroundModule;
using static Rts.Sim.IntmathModule;
using static Rts.Sim.WorldModule;
using static Rts.Sim.AirModule;

namespace Rts.Sim
{
    public static class DeathsModule
    {
        /// Frees dead entities in ascending index order, so the highest index that died this tick is
        /// the next one reused. Before it goes, each dead entity pays its killer's XP and its owner's
        /// recovery refund (AwardDeath). Then clears every reference to a freed index, so that a later spawn
        /// into that index is never mistaken for the old entity. When a structure died, its tiles are
        /// free again and flow fields and orders follow at once (section 4.1). The jets docked on an air
        /// building that dies die with it; a jet whose building died loses its pad (milestone-1 section 3.5).
        public static void RemoveDead(WorldState state)
        {
            byte[] alive = state.alive;
            int[] hp = state.hp;
            KillDockedJets(state);
            bool anyDied = false;
            for (int i = 0; i < state.highWater; i++)
            {
                if (alive[i] != 1 || hp[i] > 0) continue;
                AwardDeath(state, i);
                FreeEntity(state, i);
                anyDied = true;
            }
            if (!anyDied) return;
            ClearDanglingReferences(state);
            ClearLostHomes(state);
            ApplyGroundChange(state);
        }

        /// Milestone-1 section 3.4: the unit that dealt the killing hit, if it is a unit with a weapon and
        /// still alive, gains XP equal to the victim's cost (0 for a structure under construction or a type
        /// without a build block). When its owner's faction shares lessons, every other own unit with a
        /// weapon within sharedXpRadius of the victim gains sharedXpPercent of it, rounded down, by
        /// ascending index. A destroyed vehicle returns refundPercent of its cost to its owner (section 2.1).
        private static void AwardDeath(WorldState state, int victim)
        {
            UnitTypeTable types = state.types;
            int victimType = state.typeIndex[victim];
            int cost = types.buildCost[victimType];
            int refund = state.playerFaction[state.owner[victim]].refundPercent;
            if (refund > 0 && types.isVehicle[victimType] == 1 && types.isStructure[victimType] != 1)
            {
                int player = state.owner[victim];
                // cost <= 1e6 and refund <= 100: the product fits an int; the sum may pass 2^31, so long.
                state.credits[player] = (int)Js.Min((long)INT32_MAX, (long)state.credits[player] + DivTrunc((long)cost * refund, 100));
            }
            int killer = state.killer[victim];
            // Trade Bazaar share (section 3.10): the killer's owner gets its bounty percent of an enemy unit's cost.
            if (killer != NO_ENTITY && types.isStructure[victimType] != 1 && IsEnemy(state, state.owner[killer], state.owner[victim]))
            {
                int share0 = IncomeModule.BountyPercent(state, state.owner[killer]);
                if (share0 > 0)
                {
                    int p = state.owner[killer];
                    state.credits[p] = (int)Js.Min((long)INT32_MAX, (long)state.credits[p] + DivTrunc((long)cost * share0, 100));
                }
            }
            if (killer == NO_ENTITY || !IsLiveArmedUnit(state, killer)) return;
            int xp = state.constructionLeft[victim] > 0 ? 0 : cost;
            state.xp[killer] = (int)Js.Min((long)INT32_MAX, (long)state.xp[killer] + xp);
            FactionDef faction = state.playerFaction[state.owner[killer]];
            if (faction.sharedXpPercent == 0) return;
            int share = (int)DivTrunc((long)xp * faction.sharedXpPercent, 100);
            long radiusSq = (long)faction.sharedXpRadius * faction.sharedXpRadius;
            for (int j = 0; j < state.highWater; j++)
            {
                if (j == killer || state.alive[j] != 1 || state.hp[j] <= 0 || state.owner[j] != state.owner[killer] || !IsLiveArmedUnit(state, j)) continue;
                int dx = state.x[j] - state.x[victim];
                int dy = state.y[j] - state.y[victim];
                if ((long)dx * dx + (long)dy * dy <= radiusSq) state.xp[j] = (int)Js.Min((long)INT32_MAX, (long)state.xp[j] + share);
            }
        }

        private static bool IsEnemy(WorldState state, int a, int b)
        {
            return state.config.playerTeams[a] != state.config.playerTeams[b];
        }

        private static bool IsLiveArmedUnit(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            return state.alive[i] == 1 && state.hp[i] > 0 && state.types.hasWeapon[type] == 1 && state.types.isStructure[type] != 1;
        }

        /// Removes entity `i` from the world. A structure frees its tiles and loses its production
        /// queue without refund. Call ClearDanglingReferences after the last removal of a step.
        public static void FreeEntity(WorldState state, int i)
        {
            if (state.types.isStructure[state.typeIndex[i]] == 1)
            {
                SetFootprintBlocked(state, i, false);
                if (state.types.survival[state.typeIndex[i]] == 1) state.liveStructures[state.owner[i]] -= 1;
                state.constructionLeft[i] = 0;
                state.queueLength[i] = 0;
                state.queueTimer[i] = 0;
            }
            ClearOrder(state, i);
            state.alive[i] = 0;
            SetTarget(state, i, NO_ENTITY);
            state.ignoredTarget[i] = NO_ENTITY;
            state.state[i] = (byte)STATE_IDLE;
            state.cargo[i] = 0;
            state.harvestState[i] = (byte)HARVEST_NONE;
            state.harvestTimer[i] = 0;
            state.harvestNode[i] = NO_NODE;
            state.harvestDock[i] = NO_ENTITY;
            state.killer[i] = NO_ENTITY;
            state.airState[i] = (byte)AIR_NONE;
            state.home[i] = NO_ENTITY;
            state.pad[i] = NO_PAD;
            state.running[i] = 0;
            state.freeStack[state.freeCount] = i;
            state.freeCount += 1;
        }

        /// Clears targets, ignored targets and harvester drop-offs that point at a freed index.
        public static void ClearDanglingReferences(WorldState state)
        {
            byte[] alive = state.alive;
            int[] target = state.target;
            int[] ignoredTarget = state.ignoredTarget;
            int[] harvestDock = state.harvestDock;
            for (int i = 0; i < state.highWater; i++)
            {
                if (alive[i] != 1) continue;
                if (target[i] != NO_ENTITY && alive[target[i]] != 1) SetTarget(state, i, NO_ENTITY);
                if (ignoredTarget[i] != NO_ENTITY && alive[ignoredTarget[i]] != 1) ignoredTarget[i] = NO_ENTITY;
                if (harvestDock[i] != NO_ENTITY && alive[harvestDock[i]] != 1) harvestDock[i] = NO_ENTITY;
            }
        }
    }
}
