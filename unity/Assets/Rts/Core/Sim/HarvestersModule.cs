// Port of src/sim/harvesters.ts (docs/unity/port-conventions.md).
// Harvesters (match contract, section 4.7): the automatic gather cycle, tick step 4.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.UpgradesModule;
using static Rts.Sim.FlowfieldModule;
using static Rts.Sim.IntmathModule;
using static Rts.Sim.StructuresModule;
using static Rts.Sim.SymmetryModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class HarvestersModule
    {
        private const int HALF_TILE = FP_ONE >> 1; // 512

        /// Runs the cycle of every harvester, by ascending entity index.
        public static void AdvanceHarvesters(WorldState state)
        {
            if (!state.types.anyHarvester) return;
            byte[] alive = state.alive;
            ushort[] typeIndex = state.typeIndex;
            UnitTypeTable types = state.types;
            byte[] order = state.order;
            byte[] harvestState = state.harvestState;
            for (int i = 0; i < state.highWater; i++)
            {
                if (alive[i] != 1 || types.isHarvester[typeIndex[i]] != 1) continue;
                bool orderEnded = order[i] == ORDER_NONE;
                switch ((int)harvestState[i])
                {
                    case HARVEST_SEEK:
                        Seek(state, i);
                        break;
                    case HARVEST_SEEK_WAIT:
                        if (IsRetryTick(state, i)) Seek(state, i);
                        break;
                    case HARVEST_TO_NODE:
                        if (orderEnded) ArriveAtNode(state, i);
                        break;
                    case HARVEST_GATHER:
                        Gather(state, i);
                        break;
                    case HARVEST_RETURN_WAIT:
                        if (IsRetryTick(state, i)) StartReturn(state, i);
                        break;
                    case HARVEST_TO_DOCK:
                        if (orderEnded) ArriveAtDock(state, i);
                        break;
                    case HARVEST_COMMANDED:
                        if (orderEnded) Seek(state, i);
                        break;
                    default:
                        throw new SimException("harvester " + i + " has an unknown state " + harvestState[i]);
                }
            }
        }

        /// A player's command replaces the automatic order; the harvester seeks again when it ends.
        public static void TakeHarvesterCommand(WorldState state, int i)
        {
            state.harvestState[i] = (byte)HARVEST_COMMANDED;
            state.harvestTimer[i] = 0;
            state.harvestNode[i] = NO_NODE;
            state.harvestDock[i] = NO_ENTITY;
        }

        private static bool IsRetryTick(WorldState state, int i)
        {
            // long: JS adds exactly; an int sum could pass 2^31 when tick comes near INT32_MAX.
            // Both sides are non-negative, so % gives the JS result.
            return ((long)i + state.tick) % HARVEST_RETRY_INTERVAL == 0;
        }

        private static int CapacityOf(WorldState state, int i)
        {
            return state.types.harvestCapacity[state.typeIndex[i]];
        }

        /// Seek: a full harvester returns; else it moves to the nearest node with credits, or waits.
        private static void Seek(WorldState state, int i)
        {
            if (state.cargo[i] >= CapacityOf(state, i))
            {
                StartReturn(state, i);
                return;
            }
            int node = NearestNode(state, i);
            if (node == NO_NODE)
            {
                state.harvestState[i] = (byte)HARVEST_SEEK_WAIT;
                return;
            }
            state.harvestNode[i] = node;
            state.harvestState[i] = (byte)HARVEST_TO_NODE;
            MoveTo(state, i, TileCentre(state.resourceTileX[node]), TileCentre(state.resourceTileY[node]));
        }

        /// To node, after the move ended: gather when close to a node that still has credits, else seek.
        private static void ArriveAtNode(WorldState state, int i)
        {
            int node = state.harvestNode[i];
            long d = DistSq(state.x[i], state.y[i], TileCentre(state.resourceTileX[node]), TileCentre(state.resourceTileY[node]));
            if (d <= HARVEST_REACH * HARVEST_REACH && state.resourceAmount[node] > 0)
            {
                state.harvestState[i] = (byte)HARVEST_GATHER;
                state.harvestTimer[i] = state.types.gatherTicks[state.typeIndex[i]];
                return;
            }
            state.harvestNode[i] = NO_NODE;
            Seek(state, i);
        }

        /// Gather: when the timer reaches 0, take what fits from the node, then return or seek.
        private static void Gather(WorldState state, int i)
        {
            // A harvest boost (rank powers, section 3.4) of N percent counts the timer down 1 + N / 100 ticks per tick.
            state.harvestTimer[i] -= 1 + UpgradesModule.BoostOf(state, state.owner[i], BOOST_HARVEST) / 100;
            if (state.harvestTimer[i] > 0) return;
            int node = state.harvestNode[i];
            int taken = Min(CapacityOf(state, i) - state.cargo[i], state.resourceAmount[node]);
            state.resourceAmount[node] -= taken;
            state.cargo[i] += taken;
            state.harvestNode[i] = NO_NODE;
            if (state.cargo[i] > 0) StartReturn(state, i);
            else Seek(state, i);
        }

        /// Return: move to the dock tile of the nearest complete drop-off of the owner, or wait.
        private static void StartReturn(WorldState state, int i)
        {
            int dropOff = NearestDropOff(state, i);
            // The ternary keeps NearestRingTile from running with NO_ENTITY.
            int dock = dropOff == NO_ENTITY ? NO_TILE : NearestRingTile(state, dropOff, 1, state.x[i], state.y[i]);
            if (dock == NO_TILE)
            {
                state.harvestState[i] = (byte)HARVEST_RETURN_WAIT;
                return;
            }
            int width = state.ground.width;
            state.harvestDock[i] = dropOff;
            state.harvestState[i] = (byte)HARVEST_TO_DOCK;
            // dock is not NO_TILE here, so it is >= 0 and Math.floor(dock / width) is dock / width.
            MoveTo(state, i, TileCentre(dock % width), TileCentre(dock / width));
        }

        /// Return, after the move ended: unload when close to a drop-off that is still complete; then seek.
        /// "Close" is `radius + HARVEST_REACH` per axis from the structure's centre (a square, not a
        /// circle): a move that ends within one tile of any dock tile always lands inside it, also near
        /// a corner of a large footprint, where a circle of that radius would miss the dock tile itself.
        private static void ArriveAtDock(WorldState state, int i)
        {
            int dropOff = state.harvestDock[i];
            if (dropOff != NO_ENTITY && IsOwnDropOff(state, i, dropOff))
            {
                int reach = state.types.radius[state.typeIndex[dropOff]] + HARVEST_REACH;
                if (Abs(state.x[i] - state.x[dropOff]) <= reach && Abs(state.y[i] - state.y[dropOff]) <= reach)
                {
                    int player = state.owner[i];
                    // Credits are 32-bit: they stop at the largest value instead of wrapping.
                    // long: credits + cargo can pass 2^31; the cast after the clamp is exact.
                    state.credits[player] = (int)Min((long)ConstantsModule.INT32_MAX,(long)state.credits[player] + DeliveryOf(state, player, state.cargo[i]));
                    state.cargo[i] = 0;
                }
            }
            state.harvestDock[i] = NO_ENTITY;
            Seek(state, i);
        }

        private static bool IsOwnDropOff(WorldState state, int i, int s)
        {
            return IsCompleteStructure(state, s) && state.types.isDropOff[state.typeIndex[s]] == 1 && state.owner[s] == state.owner[i];
        }

        /// Nearest node with credits left, from the harvester to the node's tile centre. Ties go to the
        /// node on the lower tile index when the harvester is on the near half of the map and on the
        /// higher one on the far half (isFarPoint); node list order plays no part.
        private static int NearestNode(WorldState state, int i)
        {
            int[] resourceTileX = state.resourceTileX;
            int[] resourceTileY = state.resourceTileY;
            int[] resourceAmount = state.resourceAmount;
            int width = state.map.width;
            int height = state.map.height;
            bool farHalf = IsFarPoint(state.x[i], state.y[i], width, height);
            int best = NO_NODE;
            long bestDistSq = 0L; // long: a distSq result (up to ~2^45)
            int bestTile = 0;
            for (int n = 0; n < state.resourceCount; n++)
            {
                if (resourceAmount[n] <= 0) continue;
                long d = DistSq(state.x[i], state.y[i], TileCentre(resourceTileX[n]), TileCentre(resourceTileY[n]));
                int tile = resourceTileY[n] * width + resourceTileX[n];
                if (best == NO_NODE || d < bestDistSq || (d == bestDistSq && (farHalf ? tile > bestTile : tile < bestTile)))
                {
                    best = n;
                    bestDistSq = d;
                    bestTile = tile;
                }
            }
            return best;
        }

        /// Nearest complete drop-off structure of the harvester's owner (centre distance); ties to the lower index.
        private static int NearestDropOff(WorldState state, int i)
        {
            int best = NO_ENTITY;
            long bestDistSq = 0L; // long: a distSq result
            for (int s = 0; s < state.highWater; s++)
            {
                if (!IsOwnDropOff(state, i, s)) continue;
                long d = DistSq(state.x[i], state.y[i], state.x[s], state.y[s]);
                if (best == NO_ENTITY || d < bestDistSq)
                {
                    best = s;
                    bestDistSq = d;
                }
            }
            return best;
        }

        /// Fixed-point centre of a tile column or row.
        private static int TileCentre(int tile)
        {
            return (tile << FP_SHIFT) + HALF_TILE;
        }

        /// Orders a move to (x, y), the centre of a tile that is not blocked, with an arrival radius of 1 tile.
        private static void MoveTo(WorldState state, int i, int x, int y)
        {
            int slot = AcquireField(state.flow, TileOf(state, x, y));
            SetOrder(state, i, ORDER_MOVE, slot, x, y, HARVEST_ARRIVE_RADIUS);
        }
    }
}
