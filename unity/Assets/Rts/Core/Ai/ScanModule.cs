// Port of src/ai/scan.ts (docs/unity/port-conventions.md).
// One pass over the entity arrays per think. The result is reused by every rule of that think.
// Enemies are read only through the player's own vision (milestone-1 section 3.8, rule 1):
// units seen now, structures seen now or remembered.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.InspectModule;
using static Rts.Sim.ProductionModule;
using static Rts.Sim.VisionModule;

namespace Rts.Ai
{
    public static class ScanModule
    {
        private const int NONE = -1;

        // A moving harvester that stays within STUCK_DISTANCE on both axes for STUCK_THINKS thinks in
        // a row is stuck: two harvesters that meet exactly head-on push each other back for good.
        private const int STUCK_DISTANCE = FP_ONE >> 2;
        private const int STUCK_THINKS = 20;
        // Enemy combat units seen within this many ticks count as known for the superiority rule.
        private const int SIGHTING_TICKS = 120 * TICKS_PER_SECOND;

        public static WorldScan CreateScan(int capacity, int typeCount)
        {
            return new WorldScan
            {
                combat = new int[capacity],
                combatCount = 0,
                idle = new int[capacity],
                idleCount = 0,
                armySumX = 0,
                armySumY = 0,
                units = 0,
                harvesters = 0,
                cargo = 0,
                queued = 0,
                queuedHarvesters = 0,
                structures = new int[capacity],
                structureCount = 0,
                queueLength = new int[capacity],
                liveOfType = new int[typeCount],
                completeOfType = new int[typeCount],
                readySupply = 0,
                plannedDemand = 0,
                pendingPower = 0,
                anchor = NONE,
                enemyStructures = new List<StructureMemory>(),
                enemyStructureHp = 0,
                enemyCombat = new int[capacity],
                enemyCombatCount = 0,
                enemyCombatKnown = 0,
                sightedTick = Filled(capacity, NONE),
                resourcesLeft = 0,
                stuck = new int[capacity],
                stuckCount = 0,
                watchX = new int[capacity],
                watchY = new int[capacity],
                watchTick = Filled(capacity, NONE),
                stillThinks = new int[capacity],
                previousTick = NONE,
            };
        }

        public static void ScanWorld(WorldState world, int player, Roles roles, WorldScan scan)
        {
            ResetScan(scan);
            int[] teams = world.config.playerTeams;
            int myTeam = teams[player];
            byte[] alive = world.alive;
            byte[] owner = world.owner;
            ushort[] typeIndex = world.typeIndex;
            for (int i = 0; i < world.highWater; i++)
            {
                if (alive[i] != 1) continue;
                int type = typeIndex[i];
                if (owner[i] == player) AddOwn(world, roles, scan, i, type);
                else if (teams[owner[i]] != myTeam) AddEnemyUnit(world, player, roles, scan, i, type);
                else scan.sightedTick[i] = NONE;
            }
            scan.enemyStructures = RememberedStructures(world, player);
            foreach (StructureMemory memory in scan.enemyStructures) scan.enemyStructureHp += memory.hp; // long: hp up to INT32_MAX each
            CountKnownEnemyCombat(world, scan);
            // Up to MAX_RESOURCE_NODES * MAX_RESOURCE_AMOUNT (~4.1e12): long.
            long resourcesLeft = 0;
            for (int n = 0; n < world.resourceCount; n++) resourcesLeft += world.resourceAmount[n];
            scan.resourcesLeft = resourcesLeft;
            scan.previousTick = world.tick;
        }

        private static void ResetScan(WorldScan scan)
        {
            scan.combatCount = 0;
            scan.idleCount = 0;
            scan.armySumX = 0;
            scan.armySumY = 0;
            scan.units = 0;
            scan.harvesters = 0;
            scan.cargo = 0;
            scan.queued = 0;
            scan.queuedHarvesters = 0;
            scan.structureCount = 0;
            Array.Clear(scan.liveOfType, 0, scan.liveOfType.Length);
            Array.Clear(scan.completeOfType, 0, scan.completeOfType.Length);
            scan.readySupply = 0;
            scan.plannedDemand = 0;
            scan.pendingPower = 0;
            scan.anchor = NONE;
            scan.enemyStructureHp = 0;
            scan.enemyCombatCount = 0;
            scan.enemyCombatKnown = 0;
            scan.stuckCount = 0;
        }

        private static void AddOwn(WorldState world, Roles roles, WorldScan scan, int i, int type)
        {
            scan.sightedTick[i] = NONE;
            if (roles.isStructure[type] == 1)
            {
                AddOwnStructure(world, roles, scan, i, type);
                return;
            }
            scan.units += 1;
            if (roles.power[type] > 0) scan.readySupply += roles.power[type];
            if (type == roles.harvesterType)
            {
                scan.harvesters += 1;
                scan.cargo += world.cargo[i]; // long: a sum of up to 1e9 per harvester
                WatchHarvester(world, scan, i);
            }
            else if (roles.isCombat[type] == 1 && !IsRearming(world, roles, i, type))
            {
                scan.combat[scan.combatCount++] = i;
                scan.armySumX += world.x[i]; // long: up to 65535 positions below 2^22
                scan.armySumY += world.y[i];
                if (world.state[i] == STATE_IDLE) scan.idle[scan.idleCount++] = i;
            }
        }

        /// A jet on its way home, or on its pad with a clip that is not full: not in the army until it is ready (section 3.5).
        private static bool IsRearming(WorldState world, Roles roles, int i, int type)
        {
            if (roles.clip[type] == 0) return false;
            return world.airState[i] == AIR_RETURNING || (world.airState[i] == AIR_DOCKED && world.ammo[i] < roles.clip[type]);
        }

        private static void AddOwnStructure(WorldState world, Roles roles, WorldScan scan, int i, int type)
        {
            scan.structures[scan.structureCount++] = i;
            scan.liveOfType[type] += 1;
            int power = roles.power[type];
            if (power < 0) scan.plannedDemand -= power;
            else if (power > 0 && world.constructionLeft[i] != 0) scan.pendingPower += 1;
            else if (power > 0) scan.readySupply += power;
            int length = ProductionQueueLength(world, i);
            scan.queueLength[i] = length;
            // The tech building queues research, which is not a unit.
            if (type != roles.tech) scan.queued += length;
            if (roles.trainsHarvester[type] == 1) scan.queuedHarvesters += length;
            if (roles.trainsPower[type] == 1)
            {
                for (int k = 0; k < length; k++)
                {
                    if (roles.power[ProductionQueueEntry(world, i, k)] > 0) scan.pendingPower += 1;
                }
            }
            if (world.constructionLeft[i] != 0) return;
            scan.completeOfType[type] += 1;
            bool isHeadquarters = type == roles.headquartersType;
            if (scan.anchor == NONE || (isHeadquarters && world.typeIndex[scan.anchor] != roles.headquartersType))
            {
                scan.anchor = i;
            }
        }

        /// An enemy unit seen now; structures come from the player's memory instead.
        private static void AddEnemyUnit(WorldState world, int player, Roles roles, WorldScan scan, int i, int type)
        {
            if (roles.isStructure[type] == 1 || !SeesEntity(world, player, i)) return;
            if (roles.isCombat[type] != 1)
            {
                scan.sightedTick[i] = NONE;
                return;
            }
            scan.enemyCombat[scan.enemyCombatCount++] = i;
            scan.sightedTick[i] = world.tick;
        }

        /// Enemy combat units seen within SIGHTING_TICKS. A unit that died unseen still counts until
        /// its sighting is that old: the player cannot know it died.
        private static void CountKnownEnemyCombat(WorldState world, WorldScan scan)
        {
            for (int i = 0; i < world.highWater; i++)
            {
                int tick = scan.sightedTick[i];
                if (tick != NONE && world.tick - tick <= SIGHTING_TICKS) scan.enemyCombatKnown += 1;
            }
        }

        /// Counts the thinks in a row in which moving harvester `i` stayed in place. A harvester
        /// that was not seen moving at the previous think starts again from 0, so a reused entity
        /// index never inherits a count.
        private static void WatchHarvester(WorldState world, WorldScan scan, int i)
        {
            int[] watchX = scan.watchX;
            int[] watchY = scan.watchY;
            int[] watchTick = scan.watchTick;
            int[] stillThinks = scan.stillThinks;
            if (world.state[i] != STATE_MOVING)
            {
                watchTick[i] = NONE;
                return;
            }
            bool seenBefore = watchTick[i] == scan.previousTick && scan.previousTick != NONE;
            bool still = seenBefore && Abs(world.x[i] - watchX[i]) <= STUCK_DISTANCE && Abs(world.y[i] - watchY[i]) <= STUCK_DISTANCE;
            watchTick[i] = world.tick;
            if (!still)
            {
                watchX[i] = world.x[i];
                watchY[i] = world.y[i];
                stillThinks[i] = 0;
                return;
            }
            stillThinks[i] += 1;
            if (stillThinks[i] < STUCK_THINKS) return;
            stillThinks[i] = 0;
            scan.stuck[scan.stuckCount++] = i;
        }
    }

    public sealed class WorldScan
    {
        /// Own combat units by ascending index, and the idle ones among them.
        public int[] combat;
        public int combatCount;
        public int[] idle;
        public int idleCount;
        public long armySumX; // sum of up to 65535 positions < 2^22: up to 2^38
        public long armySumY;
        /// Own live units that are not structures, harvesters included.
        public int units;
        public int harvesters;
        public long cargo; // sum of per-harvester cargo (each up to 1e9): can pass 2^31
        /// Entries in all own production queues, and those of structures that train harvesters.
        public int queued;
        public int queuedHarvesters;
        /// Own live structures (complete or not) by ascending index, with their queue lengths.
        public int[] structures;
        public int structureCount;
        public int[] queueLength; // per entity, valid for own structures
        public int[] liveOfType; // per type
        public int[] completeOfType; // per type
        /// Power for rule 4: the supply of complete own structures and of own units with power (parked
        /// or not), the demand of every own live structure (complete or not), and the power sources on
        /// their way (structures with supply under construction, queued units with supply).
        public int readySupply;
        public int plannedDemand;
        public int pendingPower;
        /// The first complete own headquarters, else the first complete own structure, else NONE.
        public int anchor;
        /// The enemy structures the player knows of (seen now or remembered), and their last known hit points.
        /// The list of VisionModule.RememberedStructures: read only.
        public List<StructureMemory> enemyStructures;
        public long enemyStructureHp; // sum of hp (each up to INT32_MAX): can pass 2^31
        /// Enemy combat units seen now, by ascending index.
        public int[] enemyCombat;
        public int enemyCombatCount;
        /// Enemy combat units seen within SIGHTING_TICKS, as far as the player knows them alive.
        public int enemyCombatKnown;
        /// Per entity, kept across thinks: the tick an enemy combat unit was last seen there, or NONE.
        public int[] sightedTick;
        /// Credits left in all resource nodes of the map.
        public long resourcesLeft; // up to 4096 nodes * 1e9
        /// Own harvesters found stuck by this think.
        public int[] stuck;
        public int stuckCount;
        /// Per entity, kept across thinks: where a moving own harvester was last seen, at which think, for how many thinks.
        public int[] watchX;
        public int[] watchY;
        public int[] watchTick;
        public int[] stillThinks;
        /// The tick of the previous scan; NONE before the first.
        public int previousTick;
    }
}
