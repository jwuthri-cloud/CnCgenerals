// Port of src/sim/world.ts (docs/unity/port-conventions.md).
// World state: public structure-of-arrays fields plus the private fields of the simulation.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.FlowfieldModule;
using static Rts.Sim.RandomModule;
using static Rts.Sim.SpatialModule;
using static Rts.Sim.SymmetryModule;
using static Rts.Sim.ValidateModule;

namespace Rts.Sim
{
    public static class WorldModule
    {
        // WORLD_BRAND (unique symbol): no C# twin (conventions 4.1). ToState only checks for null.
        // NO_TYPES: one shared empty list, used for every type without a build or structure block.
        private static readonly int[] NO_TYPES = new int[0];
        public const int NO_FACTION = -1;
        /// The mechanisms of a player without a faction: all off.
        private static readonly FactionDef NO_MECHANISMS = new FactionDef();

        /// Validates the config and builds a world on a copy of it, so that later changes to
        /// the caller's objects cannot reach the simulation.
        public static WorldState CreateWorld(SimConfig config)
        {
            ValidateConfig(config);
            SimConfig own = CopyConfig(config);
            int capacity = own.maxEntities ?? DEFAULT_MAX_ENTITIES;
            MapData map = CopyMap(own.map);
            MapData ground = CopyMap(own.map);
            int players = own.playerTeams.Length;
            UnitTypeTable types = BuildTypeTable(own.unitTypes);
            ResourceNode[] resources = own.resources ?? new ResourceNode[0];
            CapturePoint[] points = own.capturePoints ?? new CapturePoint[0];
            UpgradeDef[] upgrades = own.upgrades ?? new UpgradeDef[0];
            PowerDef[] powers = own.powers ?? new PowerDef[0];
            SeepTile[] seeps = own.oilSeeps ?? new SeepTile[0];
            int typeSlots = players * own.unitTypes.Length;
            int startCredits = own.startCredits ?? 0;
            FactionDef[] factions = own.factions ?? new FactionDef[0];
            int[] playerFactionIndex = new int[players];
            for (int p = 0; p < players; p++) playerFactionIndex[p] = own.playerFactions != null ? own.playerFactions[p] : NO_FACTION;
            FactionDef[] playerFaction = new FactionDef[players];
            for (int p = 0; p < players; p++) playerFaction[p] = playerFactionIndex[p] == NO_FACTION ? NO_MECHANISMS : factions[playerFactionIndex[p]];
            // TS: Int32Array.from(resources, (node) => node.tileX) and its twins, and
            // Int32Array.from(own.armorTable.flat()). They are written here, before the object
            // initializer, because C# has no loop inside an initializer; they are pure copies that
            // cannot throw, so the order of side effects does not change.
            int[] resourceTileX = new int[resources.Length];
            for (int n = 0; n < resources.Length; n++) resourceTileX[n] = resources[n].tileX;
            int[] resourceTileY = new int[resources.Length];
            for (int n = 0; n < resources.Length; n++) resourceTileY[n] = resources[n].tileY;
            int[] resourceAmount = new int[resources.Length];
            for (int n = 0; n < resources.Length; n++) resourceAmount[n] = resources[n].amount;
            int[] pointKind = new int[points.Length];
            int[] pointTileX = new int[points.Length];
            int[] pointTileY = new int[points.Length];
            for (int k = 0; k < points.Length; k++)
            {
                pointKind[k] = points[k].kind;
                pointTileX[k] = points[k].tileX;
                pointTileY[k] = points[k].tileY;
            }
            int armorCells = 0;
            for (int row = 0; row < own.armorTable.Length; row++) armorCells += own.armorTable[row].Length;
            int[] armorPercent = new int[armorCells];
            int cell = 0;
            for (int row = 0; row < own.armorTable.Length; row++)
            {
                int[] values = own.armorTable[row];
                for (int col = 0; col < values.Length; col++)
                {
                    armorPercent[cell] = values[col];
                    cell += 1;
                }
            }
            // C# evaluates the members of an object initializer in textual order, like the TS literal.
            WorldState state = new WorldState
            {
                config = own,
                tick = 0,
                capacity = capacity,
                highWater = 0,
                alive = new byte[capacity],
                typeIndex = new ushort[capacity],
                owner = new byte[capacity],
                x = new int[capacity],
                y = new int[capacity],
                facing = new ushort[capacity],
                hp = new int[capacity],
                state = new byte[capacity],
                credits = Js.Filled(players, startCredits),
                defeated = new byte[players],
                rejected = new int[players],
                constructionLeft = new int[capacity],
                cargo = new int[capacity],
                resourceCount = resources.Length,
                resourceTileX = resourceTileX,
                resourceTileY = resourceTileY,
                resourceAmount = resourceAmount,
                xp = new int[capacity],
                powerSupply = new int[players],
                powerDemand = new int[players],
                powerDeficitTicks = new int[players],
                pointCount = points.Length,
                pointOwner = Js.Filled(points.Length, NEUTRAL),
                pointProgress = new int[points.Length],
                pointCaptor = Js.Filled(points.Length, NO_ENTITY),
                capturePoint = Js.Filled(capacity, NO_POINT),
                airState = new byte[capacity],
                ammo = new int[capacity],
                home = Js.Filled(capacity, NO_ENTITY),
                pad = Js.Filled(capacity, NO_PAD),
                rallyX = Js.Filled(capacity, NO_RALLY),
                rallyY = new int[capacity],
                attackTarget = Js.Filled(capacity, NO_ENTITY),
                patrolX = new int[capacity],
                patrolY = new int[capacity],
                wpCount = new byte[capacity],
                wpOrder = new byte[capacity * WAYPOINT_LIMIT],
                wpX = new int[capacity * WAYPOINT_LIMIT],
                wpY = new int[capacity * WAYPOINT_LIMIT],
                wpRef = new int[capacity * WAYPOINT_LIMIT],
                merit = new int[players],
                map = map,
                ground = ground,
                groundChanged = false,
                types = types,
                armorPercent = armorPercent,
                armorClasses = own.armorTable[0].Length,
                playerCount = players,
                matchRules =
                    types.anyStructure ||
                    types.anyHarvester ||
                    types.anyPower ||
                    types.anyAir ||
                    resources.Length > 0 ||
                    points.Length > 0 ||
                    startCredits > 0 ||
                    factions.Length > 0 ||
                    upgrades.Length > 0 ||
                    powers.Length > 0,
                order = new byte[capacity],
                goalX = new int[capacity],
                goalY = new int[capacity],
                arriveRadius = new int[capacity],
                fieldSlot = Js.Filled(capacity, NO_FIELD),
                target = Js.Filled(capacity, NO_ENTITY),
                cooldown = new int[capacity],
                chaseBest = Js.Filled(capacity, NO_CHASE),
                chaseStall = new int[capacity],
                ignoredTarget = Js.Filled(capacity, NO_ENTITY),
                // capacity <= 65535, so capacity * QUEUE_LIMIT <= 327,675: int.
                queueType = new ushort[capacity * QUEUE_LIMIT],
                queueLength = new byte[capacity],
                queuePaid = new int[capacity * QUEUE_LIMIT],
                queueTimer = new int[capacity],
                harvestState = new byte[capacity],
                harvestTimer = new int[capacity],
                harvestNode = Js.Filled(capacity, NO_NODE),
                harvestDock = Js.Filled(capacity, NO_ENTITY),
                buildProgress = new int[capacity],
                stillSince = new int[capacity],
                lastCombatTick = new int[capacity],
                killer = Js.Filled(capacity, NO_ENTITY),
                rearmTimer = new int[capacity],
                running = new byte[capacity],
                runStepX = new int[capacity],
                runStepY = new int[capacity],
                playerFaction = playerFaction,
                playerFactionIndex = playerFactionIndex,
                // players <= 255 and types <= 65535: below 2^24.
                trained = new int[players * own.unitTypes.Length],
                switchedOff = new byte[players],
                speedPercent = Js.Filled(players, SPEED_NORMAL),
                ownedStructure = new byte[players],
                liveStructures = new int[players],
                nodeAtTile = NodeTileIndex(map, resources),
                upgradeCount = upgrades.Length,
                researched = new byte[players * upgrades.Length],
                bonusHp = new int[typeSlots],
                bonusDamage = new int[typeSlots],
                bonusSpeed = new int[typeSlots],
                bonusRange = new int[typeSlots],
                bonusSight = new int[typeSlots],
                bonusPower = new int[typeSlots],
                bonusHarvest = new int[players],
                bonusRepairCap = new int[players],
                seepAtTile = SeepTileIndex(map, seeps),
                swCharge = new int[capacity],
                strikes = new List<Strike>(),
                powerCount = powers.Length,
                powerOwned = new byte[players * powers.Length],
                powerReady = new int[players * powers.Length],
                boostUntil = new int[players * BOOST_STATS],
                boostAmount = new int[players * BOOST_STATS],
                jamUntil = new int[capacity],
                leaveTick = new int[capacity],
                zones = new List<Zone>(),
                rankMerit = own.rankMerit ?? new[] { 0 },
                pointKind = pointKind,
                pointTileX = pointTileX,
                pointTileY = pointTileY,
                pointClaimed = new byte[points.Length],
                pointCaptorHp = new int[points.Length],
                freeStack = new int[capacity],
                freeCount = 0,
                random = SeedRandom(own.seed),
                pending = new List<Command>(),
                // skipType of the separation grid is the same array object as types.isStructure.
                grid = CreateGrid(map.width, map.height, SEPARATION_CELL_TILES_SHIFT, new byte[players], types.isStructure, capacity),
                acquisitionGrid = CreateGrid(
                    map.width,
                    map.height,
                    ACQUISITION_CELL_TILES_SHIFT,
                    TeamLayers(own.playerTeams),
                    new byte[own.unitTypes.Length],
                    capacity),
                flow = CreateFlowCache(ground),
                engagement = new byte[capacity],
                deltaX = new int[capacity],
                deltaY = new int[capacity],
                pushX = new int[capacity],
                pushY = new int[capacity],
                commandMark = new byte[capacity],
                serial = new uint[capacity],
                // players * width * height: at most 255 * 4096 * 4096 would pass 2^31, but validateConfig
                // and the match keep the product far below it; a checked build throws if it does not.
                seenTick = Js.Filled(players * map.width * map.height, NEVER_SEEN),
                memory = NewMemoryLists(players),
            };
            return state;
        }

        /// TS: own.playerTeams.map(() => []).
        private static List<StructureMemory>[] NewMemoryLists(int players)
        {
            List<StructureMemory>[] lists = new List<StructureMemory>[players];
            for (int p = 0; p < players; p++) lists[p] = new List<StructureMemory>();
            return lists;
        }

        /// A deep copy of a validated config; the map gets its own passable array.
        /// TS freezes the copy; C# has no twin of Object.freeze (conventions 4.1).
        private static SimConfig CopyConfig(SimConfig config)
        {
            // The copies are made in the order of the TS literal: map, unit types, armor table, teams.
            MapData mapCopy = CopyMap(config.map);
            UnitTypeDef[] unitTypes = new UnitTypeDef[config.unitTypes.Length];
            for (int t = 0; t < config.unitTypes.Length; t++) unitTypes[t] = CopyUnitType(config.unitTypes[t]);
            int[][] armorTable = new int[config.armorTable.Length][];
            for (int row = 0; row < config.armorTable.Length; row++) armorTable[row] = Js.Copy(config.armorTable[row]);
            SimConfig copy = new SimConfig
            {
                seed = config.seed,
                map = mapCopy,
                unitTypes = unitTypes,
                armorTable = armorTable,
                playerTeams = Js.Copy(config.playerTeams),
            };
            if (config.maxEntities != null) copy.maxEntities = config.maxEntities;
            if (config.resources != null)
            {
                ResourceNode[] resources = new ResourceNode[config.resources.Length];
                for (int n = 0; n < config.resources.Length; n++) resources[n] = CopyResourceNode(config.resources[n]);
                copy.resources = resources;
            }
            if (config.startCredits != null) copy.startCredits = config.startCredits;
            if (config.maxUnitsPerPlayer != null) copy.maxUnitsPerPlayer = config.maxUnitsPerPlayer;
            if (config.factions != null)
            {
                FactionDef[] factions = new FactionDef[config.factions.Length];
                for (int f = 0; f < factions.Length; f++) factions[f] = CopyFaction(config.factions[f]);
                copy.factions = factions;
            }
            if (config.playerFactions != null) copy.playerFactions = Js.Copy(config.playerFactions);
            if (config.capturePoints != null)
            {
                CapturePoint[] points = new CapturePoint[config.capturePoints.Length];
                for (int k = 0; k < points.Length; k++)
                {
                    CapturePoint point = config.capturePoints[k];
                    points[k] = new CapturePoint { kind = point.kind, tileX = point.tileX, tileY = point.tileY };
                }
                copy.capturePoints = points;
            }
            if (config.upgrades != null)
            {
                UpgradeDef[] upgrades = new UpgradeDef[config.upgrades.Length];
                for (int u = 0; u < upgrades.Length; u++)
                {
                    UpgradeDef def = config.upgrades[u];
                    upgrades[u] = new UpgradeDef { id = def.id, cost = def.cost, ticks = def.ticks, stat = def.stat, amount = def.amount, types = Js.Copy(def.types) };
                }
                copy.upgrades = upgrades;
            }
            if (config.oilSeeps != null)
            {
                SeepTile[] seeps = new SeepTile[config.oilSeeps.Length];
                for (int k = 0; k < seeps.Length; k++) seeps[k] = new SeepTile { tileX = config.oilSeeps[k].tileX, tileY = config.oilSeeps[k].tileY };
                copy.oilSeeps = seeps;
            }
            if (config.superweapons != null) copy.superweapons = config.superweapons;
            if (config.powers != null)
            {
                PowerDef[] powers = new PowerDef[config.powers.Length];
                for (int k = 0; k < powers.Length; k++) powers[k] = CopyPower(config.powers[k]);
                copy.powers = powers;
            }
            if (config.rankMerit != null) copy.rankMerit = Js.Copy(config.rankMerit);
            return copy;
        }

        private static PowerDef CopyPower(PowerDef def)
        {
            return new PowerDef
            {
                id = def.id,
                faction = def.faction,
                rank = def.rank,
                cooldownTicks = def.cooldownTicks,
                kind = def.kind,
                aim = def.aim,
                stat = def.stat,
                amount = def.amount,
                radius = def.radius,
                durationTicks = def.durationTicks,
                delayTicks = def.delayTicks,
                damage = def.damage,
                damageType = def.damageType,
                targets = def.targets,
                units = Js.Copy(def.units),
                count = def.count,
                anchor = def.anchor,
            };
        }

        /// A map object with its own passable array.
        private static MapData CopyMap(MapData map)
        {
            return new MapData { width = map.width, height = map.height, passable = Js.Copy(map.passable) };
        }

        private static UnitTypeDef CopyUnitType(UnitTypeDef def)
        {
            WeaponDef weapon = def.weapon;
            WeaponDef weaponCopy =
                weapon == null
                    ? null
                    : new WeaponDef
                    {
                        damage = weapon.damage,
                        damageType = weapon.damageType,
                        targets = weapon.targets,
                        range = weapon.range,
                        cooldownTicks = weapon.cooldownTicks,
                        minRange = weapon.minRange,
                        splash = weapon.splash,
                        indirect = weapon.indirect,
                    };
            UnitTypeDef copy = new UnitTypeDef
            {
                id = def.id,
                armorClass = def.armorClass,
                maxHp = def.maxHp,
                radius = def.radius,
                speed = def.speed,
                sight = def.sight,
                weapon = weaponCopy,
            };
            if (def.faction != null) copy.faction = def.faction;
            if (def.vehicle != null) copy.vehicle = def.vehicle;
            if (def.power != null) copy.power = def.power;
            if (def.repair != null) copy.repair = new RepairDef { range = def.repair.range, hpPerSecond = def.repair.hpPerSecond, single = def.repair.single };
            if (def.air != null) copy.air = new AirDef { jet = def.air.jet, clip = def.air.clip, rearmTicks = def.air.rearmTicks, runSpacing = def.air.runSpacing };
            if (def.structure != null) copy.structure = CopyStructure(def.structure);
            if (def.harvester != null) copy.harvester = CopyHarvester(def.harvester);
            if (def.build != null) copy.build = CopyBuild(def.build);
            return copy;
        }

        private static StructureDef CopyStructure(StructureDef def)
        {
            StructureDef copy = new StructureDef { footprint = def.footprint, dropOff = def.dropOff, produces = Js.Copy(def.produces), survival = def.survival, powered = def.powered };
            if (def.income != null)
            {
                copy.income = new IncomeDef
                {
                    credits = def.income.credits,
                    perMinute = def.income.perMinute,
                    cap = def.income.cap,
                    bountyPercent = def.income.bountyPercent,
                    onSeep = def.income.onSeep,
                };
            }
            if (def.researches != null) copy.researches = Js.Copy(def.researches);
            if (def.pads != null) copy.pads = def.pads;
            if (def.superweapon != null)
            {
                SuperweaponDef sw = def.superweapon;
                copy.superweapon = new SuperweaponDef
                {
                    firstTicks = sw.firstTicks,
                    rechargeTicks = sw.rechargeTicks,
                    warningTicks = sw.warningTicks,
                    aim = sw.aim,
                    shots = sw.shots,
                    intervalTicks = sw.intervalTicks,
                    damage = sw.damage,
                    damageType = sw.damageType,
                    targets = sw.targets,
                    radius = sw.radius,
                    spread = sw.spread,
                    units = Js.Copy(sw.units),
                    anchors = Js.Copy(sw.anchors),
                };
            }
            return copy;
        }

        private static FactionDef CopyFaction(FactionDef f)
        {
            return new FactionDef
            {
                learningEvery = f.learningEvery,
                learningPercent = f.learningPercent,
                learningMaxPercent = f.learningMaxPercent,
                fieldRepairCapPercent = f.fieldRepairCapPercent,
                fieldRepairDelayTicks = f.fieldRepairDelayTicks,
                fieldRepairPercentPerSecond = f.fieldRepairPercentPerSecond,
                refundPercent = f.refundPercent,
                sharedXpPercent = f.sharedXpPercent,
                sharedXpRadius = f.sharedXpRadius,
                hardeningPercent = f.hardeningPercent,
                powerGraceTicks = f.powerGraceTicks,
                powerSurplusPercent = f.powerSurplusPercent,
                powerSurplusSpeed = f.powerSurplusSpeed,
                powerParkTicks = f.powerParkTicks,
                contractsPercent = f.contractsPercent,
            };
        }

        private static HarvesterDef CopyHarvester(HarvesterDef def)
        {
            return new HarvesterDef { capacity = def.capacity, gatherTicks = def.gatherTicks };
        }

        private static BuildDef CopyBuild(BuildDef def)
        {
            return new BuildDef { cost = def.cost, ticks = def.ticks, requires = Js.Copy(def.requires) };
        }

        private static ResourceNode CopyResourceNode(ResourceNode node)
        {
            return new ResourceNode { tileX = node.tileX, tileY = node.tileY, amount = node.amount };
        }

        private static byte[] SeepTileIndex(MapData map, SeepTile[] seeps)
        {
            byte[] index = new byte[map.width * map.height];
            foreach (SeepTile seep in seeps) index[seep.tileY * map.width + seep.tileX] = 1;
            return index;
        }

        private static int[] NodeTileIndex(MapData map, ResourceNode[] resources)
        {
            // width, height <= MAX_MAP_SIDE 4096: the product <= 16,777,216 fits an int.
            int[] index = Js.Filled(map.width * map.height, NO_NODE);
            for (int n = 0; n < resources.Length; n++)
            {
                ResourceNode node = resources[n];
                index[node.tileY * map.width + node.tileX] = n;
            }
            return index;
        }

        /// Layer per player for the acquisition grid: the rank of the player's team id among all team ids.
        private static byte[] TeamLayers(int[] playerTeams)
        {
            // JS comparator a - b: Js.Compare.
            List<int> sorted = Js.Sorted<int>(playerTeams, (a, b) => Js.Compare(a, b));
            List<int> teamIds = new List<int>();
            for (int k = 0; k < sorted.Count; k++)
            {
                if (k == 0 || sorted[k] != sorted[k - 1]) teamIds.Add(sorted[k]);
            }
            byte[] layers = new byte[playerTeams.Length];
            // The rank is 0..254 and never -1: every team id of playerTeams is in teamIds.
            for (int p = 0; p < playerTeams.Length; p++) layers[p] = (byte)Js.IndexOf(teamIds, playerTeams[p]);
            return layers;
        }

        private static UnitTypeTable BuildTypeTable(UnitTypeDef[] types)
        {
            int count = types.Length;
            UnitTypeTable table = new UnitTypeTable
            {
                armorClass = new int[count],
                maxHp = new int[count],
                radius = new int[count],
                speed = new int[count],
                sight = new int[count],
                hasWeapon = new byte[count],
                damage = new int[count],
                damageType = new int[count],
                targets = new int[count],
                range = new int[count],
                cooldownTicks = new int[count],
                minRange = new int[count],
                splash = new int[count],
                indirect = new byte[count],
                faction = Js.Filled(count, NO_FACTION),
                isVehicle = new byte[count],
                repairRange = new int[count],
                repairHp = new int[count],
                repairSingle = new byte[count],
                survival = new byte[count],
                power = new int[count],
                powered = new byte[count],
                isStructure = new byte[count],
                footprint = new int[count],
                isDropOff = new byte[count],
                edgeRadius = new int[count],
                isHarvester = new byte[count],
                harvestCapacity = new int[count],
                gatherTicks = new int[count],
                buildable = new byte[count],
                buildCost = new int[count],
                buildTicks = new int[count],
                incomeCredits = new int[count],
                incomePerMinute = new int[count],
                incomeCap = new int[count],
                incomeBounty = new int[count],
                onSeep = new byte[count],
                isAir = new byte[count],
                isJet = new byte[count],
                clip = new int[count],
                rearmTicks = new int[count],
                runSpacing = new int[count],
                pads = new int[count],
            };
            int maxRadius = 0;
            int maxEdgeRadius = 0;
            for (int t = 0; t < count; t++)
            {
                UnitTypeDef def = types[t];
                table.armorClass[t] = def.armorClass;
                table.maxHp[t] = def.maxHp;
                table.radius[t] = def.radius;
                table.speed[t] = def.speed;
                table.sight[t] = def.sight;
                if (def.weapon != null)
                {
                    table.hasWeapon[t] = 1;
                    table.damage[t] = def.weapon.damage;
                    table.damageType[t] = def.weapon.damageType;
                    table.targets[t] = def.weapon.targets;
                    table.range[t] = def.weapon.range;
                    table.cooldownTicks[t] = def.weapon.cooldownTicks;
                    table.minRange[t] = def.weapon.minRange ?? 0;
                    table.splash[t] = def.weapon.splash ?? 0;
                    table.indirect[t] = (byte)(def.weapon.indirect == true ? 1 : 0);
                }
                if (def.faction != null) table.faction[t] = def.faction.Value;
                if (def.vehicle == true) table.isVehicle[t] = 1;
                table.power[t] = def.power ?? 0;
                if (def.repair != null)
                {
                    table.repairRange[t] = def.repair.range;
                    table.repairHp[t] = def.repair.hpPerSecond;
                    table.repairSingle[t] = (byte)(def.repair.single ? 1 : 0);
                }
                if (def.structure != null)
                {
                    table.isStructure[t] = 1;
                    table.footprint[t] = def.structure.footprint;
                    table.isDropOff[t] = (byte)(def.structure.dropOff ? 1 : 0);
                    table.pads[t] = def.structure.pads ?? 0;
                    table.survival[t] = (byte)(def.structure.survival == false ? 0 : 1);
                    table.powered[t] = (byte)(def.structure.powered == true ? 1 : 0);
                    table.edgeRadius[t] = def.radius;
                    maxEdgeRadius = Js.Max(maxEdgeRadius, def.radius);
                    IncomeDef income = def.structure.income;
                    if (income != null)
                    {
                        table.incomeCredits[t] = income.credits;
                        table.incomePerMinute[t] = income.perMinute;
                        table.incomeCap[t] = income.cap;
                        table.incomeBounty[t] = income.bountyPercent;
                        table.onSeep[t] = (byte)(income.onSeep ? 1 : 0);
                    }
                }
                else
                {
                    maxRadius = Js.Max(maxRadius, def.radius);
                }
                if (def.air != null)
                {
                    table.isAir[t] = 1;
                    table.isJet[t] = (byte)(def.air.jet ? 1 : 0);
                    table.clip[t] = def.air.clip;
                    table.rearmTicks[t] = def.air.rearmTicks;
                    table.runSpacing[t] = def.air.runSpacing;
                }
                if (def.harvester != null)
                {
                    table.isHarvester[t] = 1;
                    table.harvestCapacity[t] = def.harvester.capacity;
                    table.gatherTicks[t] = def.harvester.gatherTicks;
                }
                if (def.build != null)
                {
                    table.buildable[t] = 1;
                    table.buildCost[t] = def.build.cost;
                    table.buildTicks[t] = def.build.ticks;
                }
            }
            // TS: { ...table, maxRadius, ... } makes a new object with the same arrays; C# fills the same object.
            table.maxRadius = maxRadius;
            table.maxEdgeRadius = maxEdgeRadius;
            int[][] requires = new int[count][];
            for (int t = 0; t < count; t++) requires[t] = types[t].build?.requires ?? NO_TYPES;
            table.requires = requires;
            int[][] produces = new int[count][];
            for (int t = 0; t < count; t++) produces[t] = types[t].structure?.produces ?? NO_TYPES;
            table.produces = produces;
            table.anyStructure = Js.Includes(table.isStructure, 1);
            table.anyHarvester = Js.Includes(table.isHarvester, 1);
            // TS: table.power.some((p) => p !== 0).
            bool anyPower = false;
            for (int t = 0; t < count; t++) if (table.power[t] != 0) anyPower = true;
            table.anyPower = anyPower;
            bool anyIncome = false;
            for (int t = 0; t < count; t++) if (types[t].structure?.income != null) anyIncome = true;
            table.anyIncome = anyIncome;
            int[][] researches = new int[count][];
            for (int t = 0; t < count; t++) researches[t] = types[t].structure?.researches ?? NO_TYPES;
            table.researches = researches;
            table.anyAir = Js.Includes(table.isAir, 1);
            SuperweaponDef[] superweapon = new SuperweaponDef[count];
            bool anySuperweapon = false;
            for (int t = 0; t < count; t++)
            {
                superweapon[t] = types[t].structure?.superweapon;
                if (superweapon[t] != null) anySuperweapon = true;
            }
            table.superweapon = superweapon;
            table.anySuperweapon = anySuperweapon;
            return table;
        }

        /// The private state behind a World. Throws if there is no world.
        /// TS also checks the brand symbol; it has no C# twin (conventions 4.1).
        public static WorldState ToState(WorldState world)
        {
            if (world == null)
            {
                throw new SimException("world must be created by createWorld");
            }
            return world;
        }

        /// The tile that holds the point (x, y); a point on a tile boundary is resolved by axisTile.
        public static int TileOf(WorldState state, int x, int y)
        {
            int width = state.map.width;
            int height = state.map.height;
            // Row <= 4095 times width <= 4096: below 2^24.
            return AxisTile(y, height, x, width) * width + AxisTile(x, width, y, height);
        }

        public static int SpawnUnit(WorldState world, int typeIndex, int owner, int x, int y)
        {
            WorldState state = ToState(world);
            UnitTypeDef[] unitTypes = state.config.unitTypes;
            int[] playerTeams = state.config.playerTeams;
            MapData map = state.map;
            RequireInt(typeIndex, 0, unitTypes.Length - 1, "spawnUnit typeIndex");
            RequireInt(owner, 0, playerTeams.Length - 1, "spawnUnit owner");
            // width, height <= 4096: (side << FP_SHIFT) - 1 <= 4,194,303.
            RequireInt(x, 0, (map.width << FP_SHIFT) - 1, "spawnUnit x");
            RequireInt(y, 0, (map.height << FP_SHIFT) - 1, "spawnUnit y");
            if (state.types.isStructure[typeIndex] == 1)
            {
                throw new SimException("spawnUnit: type " + typeIndex + " (" + unitTypes[typeIndex].id + ") is a structure; use spawnStructure");
            }
            if (state.ground.passable[TileOf(state, x, y)] != 1)
            {
                throw new SimException("spawnUnit: tile at (" + x + ", " + y + ") is blocked");
            }
            RequireFreeIndex(state, "spawnUnit");
            return AddEntity(state, typeIndex, owner, x, y);
        }

        public static void RequireFreeIndex(WorldState state, string label)
        {
            if (!HasFreeIndex(state)) throw new SimException(label + ": world is full (capacity " + state.capacity + ")");
        }

        /// Creates an entity on a free index with every field reset; the caller has checked the input and the free index.
        public static int AddEntity(WorldState state, int typeIndex, int owner, int x, int y)
        {
            int index = TakeFreeIndex(state);
            // JS: a Uint32Array wraps at 2^32; the checked build would throw there. That needs 2^32 births of one index.
            state.serial[index] += 1;
            state.alive[index] = 1;
            // typeIndex 0..65534 and owner 0..254 are checked by the callers: no wrap.
            state.typeIndex[index] = (ushort)typeIndex;
            state.owner[index] = (byte)owner;
            state.x[index] = x;
            state.y[index] = y;
            state.facing[index] = 0;
            // Max hit points with the owner's upgrades (UpgradesModule.MaxHpOf).
            state.hp[index] = (state.types.maxHp[typeIndex] * (100 + state.bonusHp[owner * state.types.maxHp.Length + typeIndex])) / 100;
            state.state[index] = (byte)STATE_IDLE;
            state.order[index] = (byte)ORDER_NONE;
            state.goalX[index] = 0;
            state.goalY[index] = 0;
            state.arriveRadius[index] = 0;
            state.fieldSlot[index] = NO_FIELD;
            state.target[index] = NO_ENTITY;
            state.cooldown[index] = 0;
            state.chaseBest[index] = NO_CHASE;
            state.chaseStall[index] = 0;
            state.ignoredTarget[index] = NO_ENTITY;
            state.constructionLeft[index] = 0;
            state.cargo[index] = 0;
            state.queueLength[index] = 0;
            state.queueTimer[index] = 0;
            state.harvestState[index] = (byte)(state.types.isHarvester[typeIndex] == 1 ? HARVEST_SEEK : HARVEST_NONE);
            state.harvestTimer[index] = 0;
            state.harvestNode[index] = NO_NODE;
            state.harvestDock[index] = NO_ENTITY;
            state.xp[index] = 0;
            state.buildProgress[index] = 0;
            state.stillSince[index] = state.tick;
            state.lastCombatTick[index] = state.tick;
            state.killer[index] = NO_ENTITY;
            state.capturePoint[index] = NO_POINT;
            bool jet = state.types.isJet[typeIndex] == 1;
            state.airState[index] = (byte)(jet ? AIR_FLYING : AIR_NONE);
            state.ammo[index] = state.types.clip[typeIndex];
            state.home[index] = NO_ENTITY;
            state.pad[index] = NO_PAD;
            state.rearmTimer[index] = 0;
            state.running[index] = 0;
            state.runStepX[index] = 0;
            state.runStepY[index] = 0;
            state.swCharge[index] = 0;
            state.jamUntil[index] = 0;
            state.leaveTick[index] = 0;
            state.rallyX[index] = NO_RALLY;
            state.rallyY[index] = 0;
            state.attackTarget[index] = NO_ENTITY;
            state.patrolX[index] = 0;
            state.patrolY[index] = 0;
            state.wpCount[index] = 0;
            return index;
        }

        /// An entity index is free for addEntity.
        public static bool HasFreeIndex(WorldState state)
        {
            return state.freeCount > 0 || state.highWater < state.capacity;
        }

        private static int TakeFreeIndex(WorldState state)
        {
            if (state.freeCount > 0)
            {
                state.freeCount -= 1;
                return state.freeStack[state.freeCount];
            }
            RequireFreeIndex(state, "addEntity");
            state.highWater += 1;
            return state.highWater - 1;
        }

        public static int CountAlive(WorldState world, int owner)
        {
            WorldState state = ToState(world);
            RequireInt(owner, 0, state.config.playerTeams.Length - 1, "countAlive owner");
            int count = 0;
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] == 1 && state.owner[i] == owner) count += 1;
            }
            return count;
        }

        /// The entity is alive and of a structure type.
        public static bool IsStructure(WorldState state, int i)
        {
            return state.alive[i] == 1 && state.types.isStructure[state.typeIndex[i]] == 1;
        }

        /// Replaces the order of entity `i` with one that follows the flow field in `slot`.
        public static void SetOrder(WorldState state, int i, int order, int slot, int goalX, int goalY, int arriveRadius)
        {
            ClearOrder(state, i);
            // An aircraft's order has no flow field (it flies straight, section 3.5).
            if (slot != NO_FIELD) AddFieldRef(state.flow, slot);
            // order is an ORDER_* code (at most 7): no wrap.
            state.order[i] = (byte)order;
            state.fieldSlot[i] = slot;
            state.goalX[i] = goalX;
            state.goalY[i] = goalY;
            state.arriveRadius[i] = arriveRadius;
        }

        public static void ClearOrder(WorldState state, int i)
        {
            if (state.fieldSlot[i] != NO_FIELD) ReleaseFieldRef(state.flow, state.fieldSlot[i]);
            state.order[i] = (byte)ORDER_NONE;
            state.attackTarget[i] = NO_ENTITY;
            state.fieldSlot[i] = NO_FIELD;
            state.goalX[i] = 0;
            state.goalY[i] = 0;
            state.arriveRadius[i] = 0;
        }

        /// Sets the target of entity `i` and restarts the chase bookkeeping when the target changes.
        public static void SetTarget(WorldState state, int i, int target)
        {
            if (state.target[i] == target) return;
            state.target[i] = target;
            state.chaseBest[i] = NO_CHASE;
            state.chaseStall[i] = 0;
        }
    }

    /// Unit type properties unpacked into typed arrays, index = type index.
    /// TS: private type UnitTypeTable; public in C# because WorldState.types is public.
    public sealed class UnitTypeTable
    {
        public int[] armorClass;
        public int[] maxHp;
        public int[] radius;
        public int[] speed;
        public int[] sight;
        public byte[] hasWeapon;
        public int[] damage;
        public int[] damageType;
        public int[] targets; // armor class bit mask
        public int[] range;
        public int[] cooldownTicks;
        public int[] minRange;
        public int[] splash;
        public byte[] indirect;
        /// Faction index of the type, or NO_FACTION.
        public int[] faction;
        public byte[] isVehicle;
        public int[] repairRange; // 0 = not a repair unit
        public int[] repairHp;
        public byte[] repairSingle;
        public byte[] survival; // a structure that counts for survival (section 3.9)
        public int[] power; // supply (> 0) or demand (< 0), section 3.1
        public byte[] powered; // a structure whose weapon needs its owner's power on
        /// Largest radius of a type that is not a structure: the reach of separation.
        public int maxRadius;
        public byte[] isStructure;
        public int[] footprint; // tiles; 0 for a type that is not a structure
        public byte[] isDropOff;
        /// Added to range and sight when the type is the target: its radius for a structure, else 0.
        public int[] edgeRadius;
        public int maxEdgeRadius;
        public byte[] isHarvester;
        public int[] harvestCapacity;
        public int[] gatherTicks;
        public byte[] buildable; // the type has a build block
        public int[] buildCost;
        public int[] buildTicks;
        public int[][] requires;
        public int[][] produces;
        public bool anyStructure;
        public bool anyHarvester;
        public bool anyPower;
        // Income buildings (section 3.10); 0 for other types.
        public int[] incomeCredits;
        public int[] incomePerMinute;
        public int[] incomeCap;
        public int[] incomeBounty;
        public byte[] onSeep;
        public bool anyIncome;
        /// Per structure type: the upgrades it researches.
        public int[][] researches;
        // Aircraft (section 3.5); 0 for other types.
        public byte[] isAir;
        public byte[] isJet;
        public int[] clip;
        public int[] rearmTicks;
        public int[] runSpacing;
        public int[] pads; // per structure type: jet pads
        public bool anyAir;
        /// Per type: its superweapon (section 3.6), or null.
        public SuperweaponDef[] superweapon;
        public bool anySuperweapon;
    }

    /// A superweapon use under way (SuperweaponsModule); the public view is SuperweaponStrike.
    public sealed class Strike
    {
        public int player;
        public int source;
        public int typeIndex;
        public int x;
        public int y;
        public int anchor;
        public int nextTick;
        public int shotsLeft;
    }

    /// A power effect at a point (PowersModule); the public view is PowerZone. A heal's next pulse is nextTick.
    public sealed class Zone
    {
        public int player;
        public int power;
        public int x;
        public int y;
        public int startTick;
        public int endTick;
        public int nextTick;
    }

    /// TS: World (public) and WorldState (private) are one class in C# (conventions 4.1).
    /// The brand symbol has no twin. Fields are plain public fields (no readonly) so that
    /// CreateWorld can use an object initializer in the order of the TypeScript literal.
    public sealed class WorldState
    {
        // ---- World (types.ts) ----
        public SimConfig config;
        public int tick;
        public int capacity;
        public int highWater; // indices >= highWater were never used
        // structure of arrays, index = entity index
        public byte[] alive;
        public ushort[] typeIndex;
        public byte[] owner;
        public int[] x;
        public int[] y;
        public ushort[] facing;
        public int[] hp;
        public byte[] state; // one of the STATE_* constants
        // Match state (docs/spike/match-spec.md, section 3).
        public int[] credits; // per player
        public byte[] defeated; // per player; 1 = defeated
        public int[] rejected; // per player; build and train commands that failed their checks
        public int[] constructionLeft; // per entity; ticks until a structure is complete, 0 = complete or not a structure
        public int[] cargo; // per entity; credits a harvester carries
        public int resourceCount;
        public int[] resourceTileX; // per resource node
        public int[] resourceTileY;
        public int[] resourceAmount; // credits left; 0 = empty
        public int[] xp; // per entity; experience from kills (milestone-1 section 3.4)
        // Power (milestone-1 section 3.1, power.ts), per player, as of the last power step.
        public int[] powerSupply;
        public int[] powerDemand;
        public int[] powerDeficitTicks; // ticks in a row with supply below demand; 0 when normal
        // Capture points (milestone-1 section 3.7, capture.ts), per point in config order.
        public int pointCount;
        public int[] pointOwner; // player, or NEUTRAL (-1)
        public int[] pointProgress; // capture ticks so far of the current captor
        public int[] pointCaptor; // entity index of the unit capturing it now, or NO_ENTITY
        public int[] capturePoint; // per entity: the point it is ordered to capture, or NO_POINT (-1)
        // Jets (milestone-1 section 3.5, AirModule), per entity; AIR_NONE (0), NO_ENTITY and NO_PAD for other entities.
        public byte[] airState; // AIR_FLYING, AIR_RETURNING or AIR_DOCKED
        public int[] ammo; // shots (or bombs) left in the clip
        public int[] home; // the air building whose pad the jet owns, or NO_ENTITY
        public int[] pad; // the pad of `home` it owns, or NO_PAD (-1)
        // Rally points: per structure, fixed point; rallyX is NO_RALLY (-1) when it has none.
        public int[] rallyX;
        public int[] rallyY;
        // Unit orders (read by the play layer to draw them): order (ORDER_*), goalX and goalY are below.
        /// The entity an attack order chases, or NO_ENTITY (-1).
        public int[] attackTarget;
        /// A patrol's other end, fixed point.
        public int[] patrolX;
        public int[] patrolY;
        /// Queued orders after the current one: wpCount per entity; entry k of entity i at i * WAYPOINT_LIMIT + k:
        /// wpOrder (WAYPOINT_*), wpX, wpY (the point; for an attack wpX is the target's serial), wpRef (move:
        /// arrival radius; attack: target entity; capture: point).
        public byte[] wpCount;
        public byte[] wpOrder;
        public int[] wpX;
        public int[] wpY;
        public int[] wpRef;
        // Rank powers (milestone-1 section 3.4, PowersModule).
        public int[] merit; // per player: the cost of every enemy entity its forces destroyed
        // ---- private part (world.ts) ----
        /// A private copy of config.map. config.map.passable can still be written from outside;
        /// the blocked-tile state (ground) is restored from this copy, which nothing outside the
        /// simulation can reach.
        public MapData map;
        /// The map with the blocked tiles of section 4.1: passable[t] is 1 when the map tile is
        /// passable and no live structure covers it. Movement, spawning, goal tiles and flow fields read it.
        public MapData ground;
        /// The blocked tiles changed since flow fields and orders were last updated (section 4.1).
        public bool groundChanged;
        public UnitTypeTable types;
        /// Armor table percent of damage type d against armor class a at d * armorClasses + a.
        public int[] armorPercent;
        public int armorClasses;
        public int playerCount;
        /// The world uses a match feature (section 4.10): a structure or harvester type, resources,
        /// start credits, or a build or train command. Only then is the match state hashed.
        public bool matchRules;
        // Private per-entity fields.
        public byte[] order; // ORDER_*
        public int[] goalX;
        public int[] goalY;
        /// Distance to the goal at which the order counts as done.
        public int[] arriveRadius;
        /// Flow cache slot of the order, or NO_FIELD.
        public int[] fieldSlot;
        public int[] target; // entity index or NO_ENTITY
        public int[] cooldown; // ticks until the weapon may fire
        /// While chasing: the smallest distance to the target so far; NO_CHASE otherwise.
        public int[] chaseBest;
        /// While chasing: ticks since chaseBest last fell.
        public int[] chaseStall;
        /// A target the unit gave up chasing (see CHASE_PATIENCE_TICKS), or NO_ENTITY.
        public int[] ignoredTarget;
        /// Production queue of entity i: type indices at queueType[i * QUEUE_LIMIT ..].
        public ushort[] queueType;
        public byte[] queueLength;
        /// Credits paid for each queue entry, refunded in full on cancel; not hashed (credits are).
        public int[] queuePaid;
        /// Ticks left for the first queue entry; 0 while it waits for a free exit tile.
        public int[] queueTimer;
        public byte[] harvestState; // HARVEST_*
        public int[] harvestTimer; // gather ticks left
        public int[] harvestNode; // node of the trip, or NO_NODE
        public int[] harvestDock; // drop-off structure of the trip, or NO_ENTITY
        /// Build ticks owed, in percent: a structure gains its owner's speed percent per tick and builds one tick per 100.
        public int[] buildProgress;
        /// The last power step at which the unit was moving (a unit with power supplies once parked).
        public int[] stillSince;
        /// The last tick the entity fired or was hit (field repair waits for calm).
        public int[] lastCombatTick;
        /// Per-tick scratch: the entity whose hit brought this one to 0 hit points this tick, or NO_ENTITY.
        public int[] killer;
        // Jets (AirModule): ticks on the pad toward the next round, 1 while on a bomb run, and the run's step per bomb.
        public int[] rearmTimer;
        public byte[] running;
        public int[] runStepX;
        public int[] runStepY;
        // Private per-player fields.
        /// Faction mechanisms of each player (all 0 without factions).
        public FactionDef[] playerFaction;
        /// Faction index of each player, or NO_FACTION.
        public int[] playerFactionIndex;
        /// Units of each type trained by each player, at player * typeCount + type (production learning).
        public int[] trained;
        /// Per player, set by the power step: 1 = powered defences and the other switch-offs of section 3.1 are off.
        public byte[] switchedOff;
        /// Per player, set by the power step: production speed percent (section 3.1).
        public int[] speedPercent;
        /// 1 once the player has owned a structure (section 4.8).
        public byte[] ownedStructure;
        /// Live structures, complete or under construction.
        public int[] liveStructures;
        /// Per tile: the resource node on it, or NO_NODE.
        public int[] nodeAtTile;
        // Upgrades (upgrades.ts): per player and upgrade, 1 once researched; the bonus channel per
        // player and type (at player * typeCount + type) and per player; all follow from researched.
        public int upgradeCount;
        public byte[] researched;
        public int[] bonusHp; // percent
        public int[] bonusDamage; // percent
        public int[] bonusSpeed; // percent
        public int[] bonusRange; // fixed point
        public int[] bonusSight; // fixed point
        public int[] bonusPower; // supply
        public int[] bonusHarvest; // per player, percent
        public int[] bonusRepairCap; // per player, percent points
        /// Per tile: 1 on an oil seep.
        public byte[] seepAtTile;
        // Superweapons (SuperweaponsModule): per entity, ticks of charge left (0 = ready); the uses under way, in firing order.
        public int[] swCharge;
        public List<Strike> strikes;
        // Rank powers (PowersModule): per player and power (at player * powerCount + power) 1 once bought and
        // the tick from which it may be used again; per player and BOOST_* stat (at player * BOOST_STATS + stat)
        // the tick at which a boost ends and its amount; per entity the tick until which it cannot fire
        // (a jam) and the tick at which a summoned unit leaves (0 = never); the effects at a point under way.
        public int powerCount;
        public byte[] powerOwned;
        public int[] powerReady;
        public int[] boostUntil;
        public int[] boostAmount;
        public int[] jamUntil;
        public int[] leaveTick;
        public List<Zone> zones;
        /// Merit needed per rank (config.rankMerit, default [0]).
        public int[] rankMerit;
        // Private per-point fields (capture.ts).
        public int[] pointKind;
        public int[] pointTileX;
        public int[] pointTileY;
        /// 1 once the point's first-capture bonus is paid.
        public byte[] pointClaimed;
        /// The captor's hit points at the end of the last capture step: a drop is damage.
        public int[] pointCaptorHp;
        // Free entity indices; spawning pops the most recently freed one.
        public int[] freeStack;
        public int freeCount;
        public uint random; // random state, unsigned 32-bit (random.ts: >>> 0)
        /// Commands not yet run, sorted by (tick, player, seq) descending: the next one is last.
        public List<Command> pending;
        /// Grid of live entities that are not structures, for separation.
        public SpatialGrid grid;
        /// Grid with one layer per team, so that target acquisition reads only enemies.
        public SpatialGrid acquisitionGrid;
        public FlowCache flow;
        // Per-tick scratch, fully rewritten every tick before it is read.
        public byte[] engagement; // ENGAGE_*
        public int[] deltaX;
        public int[] deltaY;
        public int[] pushX;
        public int[] pushY;
        /// Scratch for duplicate checks in issueCommand; all zero between calls.
        public byte[] commandMark;
        // Vision (vision.ts). Not hashed: no rule of the simulation reads it.
        /// Per entity index: how many entities have used the index (the play layer's entity serial).
        public uint[] serial;
        /// Per player and tile, at player * width * height + tile: the last tick the tile was seen, or NEVER_SEEN.
        public int[] seenTick;
        /// Per player: the enemy structures it knows of, as last seen (VisionModule).
        public List<StructureMemory>[] memory;
    }
}
