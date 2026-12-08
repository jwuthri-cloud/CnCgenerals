// Port of src/sim/deaths.ts (docs/unity/port-conventions.md).
// Deaths (tick step 9): remove entities whose hit points reached 0.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.GroundModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class DeathsModule
    {
        /// Frees dead entities in ascending index order, so the highest index that died this tick is
        /// the next one reused. Then clears every reference to a freed index, so that a later spawn
        /// into that index is never mistaken for the old entity. When a structure died, its tiles are
        /// free again and flow fields and orders follow at once (section 4.1).
        public static void RemoveDead(WorldState state)
        {
            byte[] alive = state.alive;
            int[] hp = state.hp;
            bool anyDied = false;
            for (int i = 0; i < state.highWater; i++)
            {
                if (alive[i] != 1 || hp[i] > 0) continue;
                FreeEntity(state, i);
                anyDied = true;
            }
            if (!anyDied) return;
            ClearDanglingReferences(state);
            ApplyGroundChange(state);
        }

        /// Removes entity `i` from the world. A structure frees its tiles and loses its production
        /// queue without refund. Call ClearDanglingReferences after the last removal of a step.
        public static void FreeEntity(WorldState state, int i)
        {
            if (state.types.isStructure[state.typeIndex[i]] == 1)
            {
                SetFootprintBlocked(state, i, false);
                state.liveStructures[state.owner[i]] -= 1;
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
