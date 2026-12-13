// Port of src/sim/production.ts (docs/unity/port-conventions.md).
// The build and train commands (match contract, sections 4.4 and 4.5) and the per-tick
// construction and production step.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.FlowfieldModule;
using static Rts.Sim.IntmathModule;
using static Rts.Sim.StructuresModule;
using static Rts.Sim.UpgradesModule;
using static Rts.Sim.ValidateModule;
using static Rts.Sim.WorldModule;
using static Rts.Sim.AirModule;

namespace Rts.Sim
{
    // BuildCommand and TrainCommand are the one class Command (TypesModule.cs, conventions 4.4).
    // BuildRefusal and TrainRefusal are a string, or null when every check passes.
    public static class ProductionModule
    {
        public static int ProductionQueueLength(WorldState world, int structure)
        {
            WorldState state = ToState(world);
            RequireInt(structure, 0, state.capacity - 1, "productionQueueLength structure");
            return state.queueLength[structure];
        }

        /// Runs a build command; a failed check drops it and counts it in `rejected`.
        public static void ExecuteBuild(WorldState state, Command command)
        {
            if (!TryBuild(state, command)) state.rejected[command.player] += 1;
        }

        /// Runs a train command; a failed check drops it and counts it in `rejected`.
        public static void ExecuteTrain(WorldState state, Command command)
        {
            if (!TryTrain(state, command)) state.rejected[command.player] += 1;
        }

        /// Runs a cancel command: entry `slot` of an own structure's queue leaves it and its paid cost
        /// comes back. Cancelling the entry in production starts the next one. An empty slot is rejected.
        public static void ExecuteCancel(WorldState state, Command command)
        {
            int player = command.player;
            int s = command.structure;
            int slot = command.slot;
            int length = state.queueLength[s];
            if (state.alive[s] != 1 || state.owner[s] != player || slot >= length)
            {
                state.rejected[player] += 1;
                return;
            }
            int first = s * QUEUE_LIMIT;
            state.credits[player] += state.queuePaid[first + slot];
            // JS: copyWithin(first + slot, first + slot + 1, first + length), a copy to the left.
            for (int k = first + slot; k < first + length - 1; k++)
            {
                state.queueType[k] = state.queueType[k + 1];
                state.queuePaid[k] = state.queuePaid[k + 1];
            }
            state.queueLength[s] = (byte)(length - 1);
            if (slot == 0) state.queueTimer[s] = length > 1 ? EntryTicks(state, state.queueType[first]) : 0;
        }

        /// The first failed check of section 4.4, in its order, or null when all pass. Shared by the
        /// build command and buildRefusal, so that the answer and the command cannot differ.
        public static string BuildCheck(WorldState state, int player, int typeIndex, int tileX, int tileY)
        {
            UnitTypeTable types = state.types;
            if (state.defeated[player] == 1) return "defeated";
            if (types.isStructure[typeIndex] != 1 || types.buildable[typeIndex] != 1 || !IsOwnFaction(state, player, typeIndex)) return "not-buildable";
            // Superweapons (section 3.6): none with the match option off, and at most one per player.
            if (types.superweapon[typeIndex] != null)
            {
                if (state.config.superweapons == false) return "not-buildable";
                if (SuperweaponsModule.OwnsSuperweapon(state, player)) return "limit";
            }
            if (!OwnsRequirements(state, player, typeIndex)) return "requires";
            if (state.credits[player] < types.buildCost[typeIndex]) return "credits";
            if (!IsPlaceable(state, player, typeIndex, tileX, tileY)) return "placement";
            return null;
        }

        /// The first failed check of section 4.5, in its order, or null when all pass. Shared by the
        /// train command and trainRefusal, so that the answer and the command cannot differ.
        public static string TrainCheck(WorldState state, int player, int structure, int typeIndex)
        {
            UnitTypeTable types = state.types;
            if (state.defeated[player] == 1) return "defeated";
            if (!IsCompleteStructure(state, structure) || state.owner[structure] != player) return "structure";
            int typeCount = types.buildCost.Length;
            if (typeIndex >= typeCount) return ResearchCheck(state, player, structure, typeIndex - typeCount);
            if (!Includes(types.produces[state.typeIndex[structure]], typeIndex) || types.buildable[typeIndex] != 1) return "not-produced";
            if (!OwnsRequirements(state, player, typeIndex)) return "requires";
            // A jet owns a pad of the building that trains it (milestone-1 section 3.5).
            if (types.isJet[typeIndex] == 1 && FreePadCount(state, structure) <= 0) return "pads-full";
            if (state.credits[player] < TrainCost(state, player, typeIndex)) return "credits";
            if (state.queueLength[structure] >= QUEUE_LIMIT) return "queue-full";
            int? cap = state.config.maxUnitsPerPlayer;
            if (cap != null && UnitsAndQueuedEntries(state, player) >= cap.Value) return "unit-cap";
            return null;
        }

        /// The checks of section 4.4; on success the cost is paid and construction starts.
        private static bool TryBuild(WorldState state, Command command)
        {
            int player = command.player;
            int typeIndex = command.typeIndex;
            int tileX = command.tileX;
            int tileY = command.tileY;
            if (BuildCheck(state, player, typeIndex, tileX, tileY) != null) return false;
            // Not a check of section 4.4: the structure must appear at once, so a full world rejects it.
            if (!HasFreeIndex(state)) return false;
            state.credits[player] -= state.types.buildCost[typeIndex];
            PlaceStructure(state, typeIndex, player, tileX, tileY, state.types.buildTicks[typeIndex]);
            return true;
        }

        /// Research of upgrade u (section 3.3), after the defeat and structure checks: the structure
        /// researches it, the player has not researched or queued it, can pay, and the queue has room.
        private static string ResearchCheck(WorldState state, int player, int structure, int u)
        {
            if (!Includes(state.types.researches[state.typeIndex[structure]], u)) return "not-produced";
            int research = ResearchStateOf(state, player, u);
            if (research != RESEARCH_NONE) return research == RESEARCH_QUEUED ? "researching" : "researched";
            if (state.credits[player] < state.config.upgrades[u].cost) return "credits";
            if (state.queueLength[structure] >= QUEUE_LIMIT) return "queue-full";
            return null;
        }

        /// Ticks of a queue entry: a unit's build ticks, or an upgrade's research ticks.
        private static int EntryTicks(WorldState state, int entry)
        {
            int typeCount = state.types.buildTicks.Length;
            return entry < typeCount ? state.types.buildTicks[entry] : state.config.upgrades[entry - typeCount].ticks;
        }

        /// The checks of section 4.5; on success the cost is paid and the entry joins the queue.
        private static bool TryTrain(WorldState state, Command command)
        {
            int player = command.player;
            int structure = command.structure;
            int typeIndex = command.typeIndex;
            if (TrainCheck(state, player, structure, typeIndex) != null) return false;
            int cost = TrainCost(state, player, typeIndex);
            state.credits[player] -= cost;
            int length = state.queueLength[structure];
            state.queuePaid[structure * QUEUE_LIMIT + length] = cost;
            // typeIndex <= 65534 (validated by the command), so the ushort store never wraps.
            state.queueType[structure * QUEUE_LIMIT + length] = (ushort)typeIndex;
            // length + 1 <= QUEUE_LIMIT.
            state.queueLength[structure] = (byte)(length + 1);
            if (length == 0) state.queueTimer[structure] = EntryTicks(state, typeIndex);
            return true;
        }

        /// A type without a faction, or any type for a player without one, is everyone's; else only its faction's players'.
        private static bool IsOwnFaction(WorldState state, int player, int typeIndex)
        {
            int faction = state.types.faction[typeIndex];
            int own = state.playerFactionIndex[player];
            return faction == NO_FACTION || own == NO_FACTION || faction == own;
        }

        /// What `player` pays to train `typeIndex`: the build cost, less production learning (section 2.1):
        /// learningPercent off for each learningEvery units of the type trained, at most learningMaxPercent off.
        public static int TrainCost(WorldState state, int player, int typeIndex)
        {
            int typeCount = state.types.buildCost.Length;
            if (typeIndex >= typeCount) return state.config.upgrades[typeIndex - typeCount].cost;
            int cost = state.types.buildCost[typeIndex];
            FactionDef faction = state.playerFaction[player];
            if (faction.learningEvery == 0) return cost;
            int trained = state.trained[player * state.types.buildCost.Length + typeIndex];
            // trained / learningEvery <= 2^31 and learningPercent <= 100: long product; the minimum is <= 100.
            int off = (int)Js.Min((long)faction.learningMaxPercent, (long)(trained / faction.learningEvery) * faction.learningPercent);
            // cost <= 1e6 and 100 - off <= 100: the product fits an int; both are >= 0, so C# / truncates like Math.trunc.
            return cost * (100 - off) / 100;
        }

        /// The player owns a complete structure of every type in build.requires of `typeIndex`.
        private static bool OwnsRequirements(WorldState state, int player, int typeIndex)
        {
            int[] required = state.types.requires[typeIndex];
            for (int k = 0; k < required.Length; k++)
            {
                if (!OwnsCompleteStructureOfType(state, player, required[k])) return false;
            }
            return true;
        }

        private static bool OwnsCompleteStructureOfType(WorldState state, int player, int typeIndex)
        {
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.typeIndex[i] == typeIndex && state.owner[i] == player && IsCompleteStructure(state, i)) return true;
            }
            return false;
        }

        /// Live entities of the player that are not structures, plus the entries in all its queues but research ones.
        public static int UnitsAndQueuedEntries(WorldState state, int player)
        {
            byte[] alive = state.alive;
            byte[] owner = state.owner;
            ushort[] typeIndex = state.typeIndex;
            UnitTypeTable types = state.types;
            byte[] queueLength = state.queueLength;
            int count = 0;
            for (int i = 0; i < state.highWater; i++)
            {
                if (alive[i] != 1 || owner[i] != player) continue;
                // A structure that researches queues only research, which is not a unit (section 3.3).
                if (types.isStructure[typeIndex[i]] != 1) count += 1;
                else if (types.researches[typeIndex[i]].Length == 0) count += queueLength[i];
            }
            return count;
        }

        /// Tick step 3: construction and production, by ascending entity index. A busy structure gains its
        /// owner's production speed percent (section 3.1) and builds one tick per 100 gained; an idle one
        /// starts again from 0.
        public static void AdvanceStructures(WorldState state)
        {
            if (!state.types.anyStructure) return;
            byte[] alive = state.alive;
            ushort[] typeIndex = state.typeIndex;
            UnitTypeTable types = state.types;
            int[] constructionLeft = state.constructionLeft;
            byte[] queueLength = state.queueLength;
            int[] buildProgress = state.buildProgress;
            // state.highWater is read on every pass: AdvanceQueue -> AddEntity can raise it.
            for (int i = 0; i < state.highWater; i++)
            {
                if (alive[i] != 1 || types.isStructure[typeIndex[i]] != 1) continue;
                if (constructionLeft[i] == 0 && queueLength[i] == 0)
                {
                    buildProgress[i] = 0;
                    continue;
                }
                // Both terms are below 1000, so % and / are the TS % and Math.trunc.
                int progress = buildProgress[i] + state.speedPercent[state.owner[i]];
                buildProgress[i] = progress % 100;
                for (int k = progress / 100; k > 0; k--)
                {
                    if (constructionLeft[i] > 0) AdvanceConstruction(state, i);
                    else if (queueLength[i] > 0) AdvanceQueue(state, i);
                }
            }
        }

        /// The first entry counts down; at 0 its unit appears on the exit tile, idle or on its way to the
        /// structure's rally point (a harvester goes to harvest instead), and the next entry starts. With no free exit tile, or no free entity index (a full world, which section 4.5
        /// does not define), the entry waits at 0 and tries again on the next tick.
        private static void AdvanceQueue(WorldState state, int s)
        {
            ushort[] queueType = state.queueType;
            int[] queueTimer = state.queueTimer;
            if (queueTimer[s] > 0) queueTimer[s] -= 1;
            if (queueTimer[s] > 0) return;
            int first = s * QUEUE_LIMIT;
            int owner = state.owner[s];
            int typeCount = state.types.buildCost.Length;
            if (queueType[first] >= typeCount)
            {
                // A research entry: the upgrade takes effect, no unit appears.
                CompleteResearch(state, owner, queueType[first] - typeCount);
            }
            else if (state.types.isJet[queueType[first]] == 1)
            {
                // A jet appears docked on the lowest free pad of its building (its train check kept one free).
                if (!HasFreeIndex(state)) return;
                int jet = AddEntity(state, queueType[first], owner, state.x[s], state.y[s]);
                if (!DockNewJet(state, jet, s)) throw new SimException("advanceQueue: no free pad for a jet of structure " + s);
                state.trained[owner * typeCount + queueType[first]] += 1;
            }
            else
            {
                if (!HasFreeIndex(state)) return;
                int tile = ExitTile(state, s);
                if (tile == NO_TILE) return;
                int width = state.ground.width;
                int half = FP_ONE >> 1;
                // tile is not NO_TILE here, so it is >= 0 and Math.floor(tile / width) is tile / width.
                int unit = AddEntity(state, queueType[first], owner, ((tile % width) << FP_SHIFT) + half, ((tile / width) << FP_SHIFT) + half);
                if (state.rallyX[s] != NO_RALLY && state.types.isHarvester[queueType[first]] != 1) MoveToRally(state, unit, s);
                state.trained[owner * typeCount + queueType[first]] += 1;
            }
            int length = state.queueLength[s] - 1;
            // JS: queueType.copyWithin(first, first + 1, first + 1 + length), a copy to the left.
            // The slot first + length keeps its stale value, as in the TypeScript.
            for (int k = 0; k < length; k++)
            {
                queueType[first + k] = queueType[first + 1 + k];
                state.queuePaid[first + k] = state.queuePaid[first + 1 + k];
            }
            state.queueLength[s] = (byte)length; // length is in [0, 4]
            queueTimer[s] = length > 0 ? EntryTicks(state, queueType[first]) : 0;
        }

        /// A move order of the new unit to the rally point of structure s, as a move command of a group of
        /// one gives it (CommandsModule): an impassable rally tile is replaced by the nearest passable one.
        private static void MoveToRally(WorldState state, int unit, int s)
        {
            int x = state.rallyX[s];
            int y = state.rallyY[s];
            int radius = state.types.radius[state.typeIndex[unit]];
            // A helicopter flies straight to the point, without a flow field (section 3.5).
            if (state.types.isAir[state.typeIndex[unit]] == 1)
            {
                SetOrder(state, unit, ORDER_MOVE, NO_FIELD, x, y, Js.Max(FP_ONE, Isqrt(2L * radius * radius)));
                return;
            }
            int width = state.map.width;
            int requestedTile = TileOf(state, x, y);
            int goalTile = ResolveGoalTile(state.ground, requestedTile);
            int half = FP_ONE >> 1;
            // goalTile >= 0: plain % and / (JS: Math.floor of a division of non-negative values).
            int goalX = goalTile == requestedTile ? x : ((goalTile % width) << FP_SHIFT) + half;
            int goalY = goalTile == requestedTile ? y : ((goalTile / width) << FP_SHIFT) + half;
            SetOrder(state, unit, ORDER_MOVE, AcquireField(state.flow, goalTile), goalX, goalY, Js.Max(FP_ONE, Isqrt(2L * radius * radius)));
        }

        /// Of the free tiles at Chebyshev distance 1 from the footprint, the one nearest to the centre
        /// of the map; then distance 2, then 3. NO_TILE when all three rings are blocked.
        public static int ExitTile(WorldState state, int s)
        {
            int centreX = (state.ground.width << FP_SHIFT) >> 1;
            int centreY = (state.ground.height << FP_SHIFT) >> 1;
            for (int ring = 1; ring <= EXIT_RING_LIMIT; ring++)
            {
                int tile = NearestRingTile(state, s, ring, centreX, centreY);
                if (tile != NO_TILE) return tile;
            }
            return NO_TILE;
        }
    }
}
