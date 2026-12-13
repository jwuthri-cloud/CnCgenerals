// Port of src/sim/inspect.ts (docs/unity/port-conventions.md).
// Read-only views of the private world state for the match page (play-spec section 5).
// Nothing here changes the world, so no rule and no hash depends on this file.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.ProductionModule;
using static Rts.Sim.ValidateModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class InspectModule
    {
        /// Why a build command with these arguments would be rejected if it ran now: the first failed
        /// check of match-spec section 4.4, or null. Arguments are checked like those of issueCommand.
        /// TS: BuildRefusal | null; the refusal is a string ("defeated", "not-buildable", "requires",
        /// "credits", "placement").
        public static string BuildRefusal(WorldState world, int player, int typeIndex, int tileX, int tileY)
        {
            WorldState state = ToState(world);
            RequirePlayer(state, player, "buildRefusal");
            RequireTypeIndex(state, typeIndex, "buildRefusal");
            RequireInt(tileX, 0, state.map.width - 1, "buildRefusal tileX");
            RequireInt(tileY, 0, state.map.height - 1, "buildRefusal tileY");
            return BuildCheck(state, player, typeIndex, tileX, tileY);
        }

        /// Why a train command with these arguments would be rejected if it ran now: the first failed
        /// check of match-spec section 4.5, or null. Arguments are checked like those of issueCommand.
        /// TS: TrainRefusal | null; the refusal is a string ("defeated", "structure", "not-produced",
        /// "researched", "researching", "requires", "credits", "queue-full", "unit-cap").
        public static string TrainRefusal(WorldState world, int player, int structure, int typeIndex)
        {
            WorldState state = ToState(world);
            RequirePlayer(state, player, "trainRefusal");
            RequireEntity(state, structure, "trainRefusal structure");
            RequireInt(typeIndex, 0, state.config.unitTypes.Length + state.upgradeCount - 1, "trainRefusal typeIndex");
            return TrainCheck(state, player, structure, typeIndex);
        }

        /// What `player` pays now to train `typeIndex` (its build cost less production learning).
        public static int UnitCost(WorldState world, int player, int typeIndex)
        {
            WorldState state = ToState(world);
            RequirePlayer(state, player, "unitCost");
            RequireTypeIndex(state, typeIndex, "unitCost");
            return TrainCost(state, player, typeIndex);
        }

        /// The entity index the entity aims at, or -1.
        public static int EntityTarget(WorldState world, int entity)
        {
            WorldState state = ToState(world);
            RequireEntity(state, entity, "entityTarget entity");
            return state.target[entity];
        }

        /// Type index of entry `slot` of the production queue of `structure`; slot 0 is in production.
        public static int ProductionQueueEntry(WorldState world, int structure, int slot)
        {
            WorldState state = ToState(world);
            RequireEntity(state, structure, "productionQueueEntry structure");
            int length = state.queueLength[structure];
            if (length == 0) throw new SimException("productionQueueEntry: the queue of entity " + structure + " is empty");
            RequireInt(slot, 0, length - 1, "productionQueueEntry slot");
            // structure <= 65534 and slot <= 4: the index <= 327,674 fits an int.
            return state.queueType[structure * QUEUE_LIMIT + slot];
        }

        /// Ticks left for the first queue entry; 0 when the queue is empty or the entry waits for a free exit tile.
        public static int ProductionTicksLeft(WorldState world, int structure)
        {
            WorldState state = ToState(world);
            RequireEntity(state, structure, "productionTicksLeft structure");
            return state.queueLength[structure] == 0 ? 0 : state.queueTimer[structure];
        }

        private static void RequirePlayer(WorldState state, int player, string label)
        {
            RequireInt(player, 0, state.playerCount - 1, label + " player");
        }

        private static void RequireTypeIndex(WorldState state, int typeIndex, string label)
        {
            RequireInt(typeIndex, 0, state.config.unitTypes.Length - 1, label + " typeIndex");
        }

        private static void RequireEntity(WorldState state, int entity, string label)
        {
            RequireInt(entity, 0, state.capacity - 1, label);
        }
    }
}
