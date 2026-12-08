// Port of src/sim/ground.ts (docs/unity/port-conventions.md).
// Blocked tiles (match contract, section 4.1): the map's impassable tiles plus the tiles that
// live structures cover. state.ground.passable holds the result (1 = units may enter).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.FlowfieldModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class GroundModule
    {
        /// Side of the square footprint of structure `i`, in tiles.
        public static int FootprintOf(WorldState state, int i)
        {
            return state.types.footprint[state.typeIndex[i]];
        }

        /// Left tile column of the footprint of structure `i`, whose position is the footprint centre.
        public static int FootprintTileX(WorldState state, int i)
        {
            return (state.x[i] - ((FootprintOf(state, i) << FP_SHIFT) >> 1)) >> FP_SHIFT;
        }

        /// Top tile row of the footprint of structure `i`.
        public static int FootprintTileY(WorldState state, int i)
        {
            return (state.y[i] - ((FootprintOf(state, i) << FP_SHIFT) >> 1)) >> FP_SHIFT;
        }

        /// Blocks (covered = true) or frees the footprint of structure `i` and marks the ground as changed.
        public static void SetFootprintBlocked(WorldState state, int i, bool covered)
        {
            MapData ground = state.ground;
            MapData map = state.map;
            int side = FootprintOf(state, i);
            int tileX0 = FootprintTileX(state, i);
            int tileY0 = FootprintTileY(state, i);
            for (int ty = tileY0; ty < tileY0 + side; ty++)
            {
                for (int tx = tileX0; tx < tileX0 + side; tx++)
                {
                    int tile = ty * map.width + tx;
                    // A footprint only ever covers passable map tiles, so freeing restores the map value.
                    ground.passable[tile] = covered ? (byte)0 : map.passable[tile];
                }
            }
            UpdateStepMask(state.flow, ground, tileX0, tileY0, tileX0 + side - 1, tileY0 + side - 1);
            state.groundChanged = true;
        }

        /// Section 4.1, after the blocked tiles changed: clears every order whose goal tile is now
        /// blocked (the unit becomes idle), then rebuilds every flow field that an order still uses.
        public static void ApplyGroundChange(WorldState state)
        {
            if (!state.groundChanged) return;
            state.groundChanged = false;
            byte[] alive = state.alive;
            int[] fieldSlot = state.fieldSlot;
            FlowCache flow = state.flow;
            MapData ground = state.ground;
            for (int i = 0; i < state.highWater; i++)
            {
                if (alive[i] != 1 || fieldSlot[i] == NO_FIELD) continue;
                if (ground.passable[flow.goalTiles[fieldSlot[i]]] != 1) ClearOrder(state, i);
            }
            RebuildFieldsInUse(flow);
        }
    }
}
