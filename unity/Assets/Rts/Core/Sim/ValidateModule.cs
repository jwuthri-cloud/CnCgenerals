// Port of src/sim/validate.ts (docs/unity/port-conventions.md).
// Input validation for createWorld. Invalid input throws; nothing is repaired.
//
// The typeof / Array.isArray / instanceof checks of the TypeScript have no C# twin for typed fields:
// a check on an object or an array becomes a null check; a check on a number or a boolean drops,
// because an int, a long or a bool always has that type. Behaviour differs only for malformed input.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;

namespace Rts.Sim
{
    public static class ValidateModule
    {
        // Shadows ConstantsModule.INT32_MAX (same value): a member of the class wins over using static.
        private const int INT32_MAX = 2147483647;
        // long: does not fit an int.
        private const long UINT32_MAX = 4294967295;

        // TS: requireInt(value: unknown, ...). Two overloads: the int one serves every typed int field and
        // returns int, the long one serves SimConfig.seed. Number.isInteger is always true for an int or a long.
        public static int RequireInt(int value, long min, long max, string label)
        {
            if (value < min || value > max)
            {
                throw new SimException(label + " must be an integer in [" + min + ", " + max + "], got " + value);
            }
            return value;
        }

        public static long RequireInt(long value, long min, long max, string label)
        {
            if (value < min || value > max)
            {
                throw new SimException(label + " must be an integer in [" + min + ", " + max + "], got " + value);
            }
            return value;
        }

        public static void ValidateConfig(SimConfig config)
        {
            if (config == null) throw new SimException("config must be an object");
            RequireInt(config.seed, 0, UINT32_MAX, "config.seed");
            ValidateMap(config.map);
            int armorClasses = ValidateArmorTable(config.armorTable);
            int factionCount = ValidateFactions(config);
            ValidateUnitTypes(config.unitTypes, config.armorTable.Length, armorClasses, factionCount);
            ValidatePlayerTeams(config.playerTeams);
            if (config.playerFactions != null) ValidatePlayerFactions(config.playerFactions, config.playerTeams.Length, factionCount);
            if (config.maxEntities.HasValue)
            {
                RequireInt(config.maxEntities.Value, 1, MAX_ENTITIES_LIMIT, "config.maxEntities");
            }
            if (config.resources != null) ValidateResources(config.resources, config.map);
            if (config.capturePoints != null) ValidateCapturePoints(config.capturePoints, config.map);
            // Without upgrades in the config, a structure's researches name nothing that can be researched.
            if (config.upgrades != null)
            {
                ValidateUpgrades(config.upgrades, config.unitTypes);
                ValidateResearches(config.unitTypes, config.upgrades.Length);
            }
            if (config.oilSeeps != null) ValidateSeeps(config.oilSeeps, config.map);
            if (config.powers != null) ValidatePowers(config.powers, config.unitTypes, config.armorTable.Length, armorClasses, factionCount);
            if (config.rankMerit != null) ValidateRankMerit(config.rankMerit);
            // config.superweapons is a bool? in C#: the TS type check has no twin.
            if (config.startCredits.HasValue) RequireInt(config.startCredits.Value, 0, MAX_START_CREDITS, "config.startCredits");
            if (config.maxUnitsPerPlayer.HasValue)
            {
                RequireInt(config.maxUnitsPerPlayer.Value, 1, MAX_ENTITIES_LIMIT, "config.maxUnitsPerPlayer");
            }
        }

        private static void ValidateMap(MapData map)
        {
            if (map == null) throw new SimException("config.map must be an object");
            RequireInt(map.width, 1, MAX_MAP_SIDE, "config.map.width");
            RequireInt(map.height, 1, MAX_MAP_SIDE, "config.map.height");
            // TS: !(map.passable instanceof Uint8Array)
            if (map.passable == null) throw new SimException("config.map.passable must be a Uint8Array");
            int tiles = map.width * map.height; // <= 4096 * 4096 = 2^24
            if (map.passable.Length != tiles)
            {
                throw new SimException("config.map.passable has length " + map.passable.Length + ", expected " + tiles);
            }
            int passableCount = 0;
            for (int i = 0; i < tiles; i++)
            {
                int value = map.passable[i];
                if (value > 1) throw new SimException("config.map.passable[" + i + "] must be 0 or 1, got " + value);
                passableCount += value;
            }
            if (passableCount == 0) throw new SimException("config.map has no passable tile");
        }

        private const int MAX_ARMOR_CLASSES = 30;

        /// Returns the number of armor classes (columns).
        private static int ValidateArmorTable(int[][] table)
        {
            if (table == null || table.Length == 0)
            {
                throw new SimException("config.armorTable must be a non-empty array of rows");
            }
            // At most 30 armor classes: a weapon's target mask holds one bit per class.
            if (table[0] == null || table[0].Length == 0 || table[0].Length > MAX_ARMOR_CLASSES)
            {
                throw new SimException("config.armorTable[0] must be an array of 1 to " + MAX_ARMOR_CLASSES + " percent values");
            }
            int columns = table[0].Length;
            for (int row = 0; row < table.Length; row++)
            {
                if (table[row] == null || table[row].Length != columns)
                {
                    throw new SimException("config.armorTable[" + row + "] must have " + columns + " entries");
                }
                for (int col = 0; col < columns; col++)
                {
                    RequireInt(table[row][col], 0, 100000, "config.armorTable[" + row + "][" + col + "]");
                }
            }
            return columns;
        }

        private static void ValidateUnitTypes(UnitTypeDef[] types, int damageTypes, int armorClasses, int factionCount)
        {
            if (types == null || types.Length == 0 || types.Length > 65535)
            {
                throw new SimException("config.unitTypes must be an array of 1 to 65535 unit types");
            }
            for (int i = 0; i < types.Length; i++)
            {
                UnitTypeDef type = types[i];
                string label = "config.unitTypes[" + i + "]";
                if (type == null) throw new SimException(label + " must be an object");
                if (type.id == null || type.id.Length == 0) throw new SimException(label + ".id must be a non-empty string");
                for (int j = 0; j < i; j++)
                {
                    // C# string == is an ordinal compare, like === in JavaScript.
                    if (types[j].id == type.id) throw new SimException(label + ".id \"" + type.id + "\" is not unique");
                }
                RequireInt(type.armorClass, 0, armorClasses - 1, label + ".armorClass");
                RequireInt(type.maxHp, 1, INT32_MAX, label + ".maxHp");
                RequireInt(type.radius, 1, MAX_RADIUS, label + ".radius");
                RequireInt(type.sight, 0, MAX_MAP_SIDE << 10, label + ".sight");
                // TS: an undefined weapon (not null) reaches validateWeapon and throws; C# has only null.
                if (type.weapon != null) ValidateWeapon(type.weapon, damageTypes, armorClasses, label + ".weapon");
                // Without factions in the config a type's faction restricts nothing, so it only needs to be a faction index.
                if (type.faction != null) RequireInt(type.faction.Value, 0, factionCount > 0 ? factionCount - 1 : MAX_PLAYERS - 1, label + ".faction");
                // TS: typeof type.vehicle !== 'boolean' throws. A C# bool? is always a boolean: no check.
                // A unit only supplies power (a parked generator); a structure supplies or demands it.
                if (type.power != null) RequireInt(type.power.Value, type.structure == null ? 0 : -MAX_POWER, MAX_POWER, label + ".power");
                if (type.repair != null) ValidateRepair(type, type.repair, label);
                if (type.air != null) ValidateAir(type, type.air, label);
                if (type.structure != null)
                {
                    ValidateStructure(type, type.structure, label);
                }
                else
                {
                    RequireInt(type.speed, 1, MAX_SPEED, label + ".speed");
                }
                if (type.harvester != null) ValidateHarvester(type, type.harvester, label);
                if (type.build != null) ValidateBuild(type.build, label + ".build");
            }
            // Cross-references need the structure flag of every type.
            for (int i = 0; i < types.Length; i++)
            {
                StructureDef structure = types[i].structure;
                BuildDef build = types[i].build;
                if (structure != null) ValidateProduces(types, structure.produces, "config.unitTypes[" + i + "].structure.produces");
                if (build != null) ValidateRequires(types, build.requires, "config.unitTypes[" + i + "].build.requires");
                SuperweaponDef superweapon = structure?.superweapon;
                if (superweapon != null) ValidateSuperweapon(types, superweapon, damageTypes, armorClasses, "config.unitTypes[" + i + "].structure.superweapon");
            }
        }

        /// Charge and warning times at least 1; aim 0 to 2. A reinforce names units (types without a
        /// structure block) and anchor structures, at least one each, and fires once. Another aim names
        /// neither, fires 1 to 1000 shots (interval at least 1 when more than one) with a damage type and
        /// a target mask, and spreads or blasts within the map's reach.
        private static void ValidateSuperweapon(UnitTypeDef[] types, SuperweaponDef sw, int damageTypes, int armorClasses, string label)
        {
            RequireObject(sw, label);
            RequireInt(sw.firstTicks, 1, (long)MAX_BUILD_TICKS * 100, label + ".firstTicks");
            RequireInt(sw.rechargeTicks, 1, (long)MAX_BUILD_TICKS * 100, label + ".rechargeTicks");
            RequireInt(sw.warningTicks, 1, MAX_BUILD_TICKS, label + ".warningTicks");
            int aim = RequireInt(sw.aim, 0, SW_AIM_REINFORCE, label + ".aim");
            int[] units = RequireIndexList(sw.units, label + ".units");
            int[] anchors = RequireIndexList(sw.anchors, label + ".anchors");
            bool reinforce = aim == SW_AIM_REINFORCE;
            if (reinforce != (units.Length > 0) || reinforce != (anchors.Length > 0))
            {
                throw new SimException(label + ": a reinforce, and only a reinforce, names units and anchors");
            }
            for (int k = 0; k < units.Length; k++)
            {
                int t = RequireInt(units[k], 0, types.Length - 1, label + ".units[" + k + "]");
                if (types[t].structure != null) throw new SimException(label + ".units[" + k + "]: type " + t + " is a structure");
            }
            for (int k = 0; k < anchors.Length; k++)
            {
                int t = RequireInt(anchors[k], 0, types.Length - 1, label + ".anchors[" + k + "]");
                if (types[t].structure == null) throw new SimException(label + ".anchors[" + k + "]: type " + t + " is not a structure");
            }
            RequireInt(sw.shots, reinforce ? 0 : 1, reinforce ? 0 : 1000, label + ".shots");
            RequireInt(sw.intervalTicks, reinforce || sw.shots == 1 ? 0 : 1, MAX_BUILD_TICKS, label + ".intervalTicks");
            RequireInt(sw.damage, 0, reinforce ? 0 : 1000000, label + ".damage");
            RequireInt(sw.damageType, 0, damageTypes - 1, label + ".damageType");
            RequireInt(sw.targets, reinforce ? 0 : 1, reinforce ? 0 : (1L << armorClasses) - 1, label + ".targets");
            RequireInt(sw.radius, 0, MAX_MAP_SIDE << 10, label + ".radius");
            RequireInt(sw.spread, 0, MAX_MAP_SIDE << 10, label + ".spread");
        }

        /// Merit thresholds: 1 to MAX_RANKS ranks, rank 1 at 0, each next one higher.
        private static void ValidateRankMerit(int[] merit)
        {
            if (merit.Length == 0 || merit.Length > MAX_RANKS) throw new SimException("config.rankMerit must list 1 to " + MAX_RANKS + " thresholds");
            for (int k = 0; k < merit.Length; k++) RequireInt(merit[k], k == 0 ? 0 : (long)merit[k - 1] + 1, k == 0 ? 0 : INT32_MAX, "config.rankMerit[" + k + "]");
        }

        /// The fields each power kind uses (PowerDef), by kind (POWER_CREDITS first); every other number is 0.
        private static readonly string[][] POWER_FIELDS =
        {
            new[] { "amount" },
            new[] { "radius", "delayTicks", "damage" },
            new[] { "amount", "durationTicks" },
            new[] { "units", "anchor" },
            new[] { "units", "anchor", "durationTicks" },
            new[] { "units", "durationTicks" },
            new[] { "radius", "durationTicks" },
            new[] { "count" },
            new[] { "radius", "durationTicks" },
            new[] { "amount", "radius", "durationTicks" },
        };

        /// The aim of each kind, by kind; POWER_AIM_KNOWN also allows POWER_AIM_ANY.
        private static readonly int[] POWER_AIMS =
        {
            POWER_AIM_NONE, POWER_AIM_KNOWN, POWER_AIM_NONE, POWER_AIM_NONE, POWER_AIM_KNOWN,
            POWER_AIM_KNOWN, POWER_AIM_KNOWN, POWER_AIM_UNITS, POWER_AIM_KNOWN, POWER_AIM_KNOWN,
        };

        /// At most MAX_POWERS powers, each of a faction of the config. Each kind uses its own fields; the
        /// others are 0 (or empty, or -1 for the anchor), so a power does exactly what its kind says.
        private static void ValidatePowers(PowerDef[] powers, UnitTypeDef[] types, int damageTypes, int armorClasses, int factionCount)
        {
            if (powers.Length > MAX_POWERS) throw new SimException("config.powers must be an array of at most " + MAX_POWERS + " powers");
            if (powers.Length > 0 && factionCount == 0) throw new SimException("config.powers needs config.factions");
            int distance = MAX_MAP_SIDE << 10;
            for (int k = 0; k < powers.Length; k++)
            {
                PowerDef power = powers[k];
                string label = "config.powers[" + k + "]";
                RequireObject(power, label);
                if (power.id == null || power.id.Length == 0) throw new SimException(label + ".id must be a non-empty string");
                RequireInt(power.faction, 0, factionCount - 1, label + ".faction");
                RequireInt(power.rank, 1, MAX_RANKS, label + ".rank");
                RequireInt(power.cooldownTicks, 1, MAX_BUILD_TICKS * 100, label + ".cooldownTicks");
                int kind = RequireInt(power.kind, 0, POWER_KINDS - 1, label + ".kind");
                string[] fields = POWER_FIELDS[kind];
                bool Uses(string field) => Array.IndexOf(fields, field) >= 0;
                int aim = POWER_AIMS[kind];
                RequireInt(power.aim, aim == POWER_AIM_KNOWN ? POWER_AIM_ANY : aim, aim, label + ".aim");
                RequireInt(power.stat, 0, kind == POWER_BOOST ? BOOST_STATS - 1 : 0, label + ".stat");
                RequireInt(power.amount, Uses("amount") ? 1 : 0, Uses("amount") ? (kind == POWER_BOOST && power.stat == BOOST_REACH ? distance : MAX_START_CREDITS) : 0, label + ".amount");
                RequireInt(power.radius, Uses("radius") ? 1 : 0, Uses("radius") ? distance : 0, label + ".radius");
                RequireInt(power.durationTicks, Uses("durationTicks") ? 1 : 0, Uses("durationTicks") ? MAX_BUILD_TICKS : 0, label + ".durationTicks");
                RequireInt(power.delayTicks, 0, Uses("delayTicks") ? MAX_BUILD_TICKS : 0, label + ".delayTicks");
                RequireInt(power.damage, Uses("damage") ? 1 : 0, Uses("damage") ? 1000000 : 0, label + ".damage");
                RequireInt(power.damageType, 0, Uses("damage") ? damageTypes - 1 : 0, label + ".damageType");
                RequireInt(power.targets, Uses("damage") ? 1 : 0, Uses("damage") ? (1L << armorClasses) - 1 : 0, label + ".targets");
                RequireInt(power.count, Uses("count") ? 1 : 0, Uses("count") ? MAX_ENTITIES_LIMIT : 0, label + ".count");
                int[] units = RequireIndexList(power.units, label + ".units");
                if (Uses("units") != (units.Length > 0)) throw new SimException(label + ".units: " + (Uses("units") ? "expected at least one type" : "this kind names no units"));
                for (int u = 0; u < units.Length; u++)
                {
                    int t = RequireInt(units[u], 0, types.Length - 1, label + ".units[" + u + "]");
                    if (types[t].structure != null) throw new SimException(label + ".units[" + u + "]: type " + t + " is a structure");
                    if ((kind == POWER_SCOUT || kind == POWER_AIR_COVER) && (types[t].air == null || types[t].air.jet)) throw new SimException(label + ".units[" + u + "]: type " + t + " must be a helicopter");
                }
                if (Uses("anchor"))
                {
                    int t = RequireInt(power.anchor, 0, types.Length - 1, label + ".anchor");
                    if (types[t].structure == null) throw new SimException(label + ".anchor: type " + t + " is not a structure");
                }
                else RequireInt(power.anchor, -1, -1, label + ".anchor");
            }
        }

        private static void RequireObject(object value, string label)
        {
            if (value == null) throw new SimException(label + " must be an object");
        }

        private static int[] RequireIndexList(int[] value, string label)
        {
            if (value == null) throw new SimException(label + " must be an array of type indices");
            return value;
        }

        /// A structure: footprint 1 to MAX_FOOTPRINT tiles, speed 0, radius of half the footprint side.
        private static void ValidateStructure(UnitTypeDef type, StructureDef structure, string label)
        {
            RequireObject(structure, label + ".structure");
            int footprint = RequireInt(structure.footprint, 1, MAX_FOOTPRINT, label + ".structure.footprint");
            // TS: typeof structure.dropOff !== 'boolean' throws. A C# bool field is always a boolean: no check.
            // The same for structure.survival and structure.powered (bool?).
            if (structure.powered == true && type.weapon == null) throw new SimException(label + ".structure.powered needs a weapon");
            if (structure.income != null) ValidateIncome(structure.income, label + ".structure.income");
            if (structure.pads != null) RequireInt(structure.pads.Value, 0, MAX_PADS, label + ".structure.pads");
            RequireInt(type.speed, 0, 0, label + ".speed (a structure does not move)");
            int radius = (footprint * FP_ONE) >> 1; // footprint <= 8: at most 4096
            RequireInt(type.radius, radius, radius, label + ".radius (footprint * 512 for a structure)");
        }

        /// An aircraft (section 3.5) is a unit. A helicopter has no clip, rearm time or run; a jet has a clip
        /// of 1 to MAX_CLIP and a rearm time; a run needs a jet with a splash weapon.
        private static void ValidateAir(UnitTypeDef type, AirDef air, string label)
        {
            RequireObject(air, label + ".air");
            if (type.structure != null || type.harvester != null) throw new SimException(label + ".air: an aircraft is a unit, not a structure or a harvester");
            // TS: typeof air.jet !== 'boolean' throws. A C# bool is always a boolean: no check.
            int jet = air.jet ? 1 : 0;
            RequireInt(air.clip, jet, jet * MAX_CLIP, label + ".air.clip");
            RequireInt(air.rearmTicks, jet, jet * MAX_BUILD_TICKS, label + ".air.rearmTicks");
            RequireInt(air.runSpacing, 0, jet * MAX_RADIUS, label + ".air.runSpacing");
            if (air.runSpacing > 0 && (type.weapon == null || (type.weapon.splash ?? 0) == 0))
            {
                throw new SimException(label + ".air.runSpacing: a bomb run needs a splash weapon");
            }
        }

        private static void ValidateIncome(IncomeDef income, string label)
        {
            RequireObject(income, label);
            int credits = RequireInt(income.credits, 1, MAX_BUILD_COST, label + ".credits");
            RequireInt(income.perMinute, 0, MAX_BUILD_COST, label + ".perMinute");
            RequireInt(income.cap, credits, MAX_BUILD_COST, label + ".cap");
            RequireInt(income.bountyPercent, 0, 100, label + ".bountyPercent");
            // TS: typeof income.onSeep !== 'boolean' throws. A C# bool is always a boolean: no check.
        }

        private static readonly string[] UPGRADE_STATS = { "max_hp", "damage", "speed", "range", "sight", "power", "harvest", "repair_cap" };

        /// At most MAX_UPGRADES upgrades. A per-type stat names distinct types, at least one: max_hp and
        /// speed only units, damage and range only types with a weapon, power only types with power. A
        /// player stat (harvest, repair_cap) names none.
        private static void ValidateUpgrades(UpgradeDef[] upgrades, UnitTypeDef[] types)
        {
            if (upgrades.Length > MAX_UPGRADES) throw new SimException("config.upgrades must be an array of at most " + MAX_UPGRADES + " upgrades");
            for (int u = 0; u < upgrades.Length; u++)
            {
                UpgradeDef upgrade = upgrades[u];
                string label = "config.upgrades[" + u + "]";
                RequireObject(upgrade, label);
                if (upgrade.id == null || upgrade.id.Length == 0) throw new SimException(label + ".id must be a non-empty string");
                RequireInt(upgrade.cost, 0, MAX_BUILD_COST, label + ".cost");
                RequireInt(upgrade.ticks, 1, MAX_BUILD_TICKS, label + ".ticks");
                if (IndexOf(UPGRADE_STATS, upgrade.stat) < 0) throw new SimException(label + ".stat must be one of " + string.Join(", ", UPGRADE_STATS));
                RequireInt(upgrade.amount, 1, upgrade.stat == "range" || upgrade.stat == "sight" ? MAX_MAP_SIDE << 10 : MAX_UPGRADE_AMOUNT, label + ".amount");
                int[] list = RequireIndexList(upgrade.types, label + ".types");
                bool playerStat = upgrade.stat == "harvest" || upgrade.stat == "repair_cap";
                if (playerStat != (list.Length == 0)) throw new SimException(label + ".types: " + (playerStat ? "a player stat names no type" : "expected at least one type"));
                for (int k = 0; k < list.Length; k++)
                {
                    int t = RequireInt(list[k], 0, types.Length - 1, label + ".types[" + k + "]");
                    if (IndexOf(list, list[k]) != k) throw new SimException(label + ".types lists type " + t + " twice");
                    UnitTypeDef type = types[t];
                    bool fits =
                        upgrade.stat == "max_hp" || upgrade.stat == "speed"
                            ? type.structure == null
                            : upgrade.stat == "damage" || upgrade.stat == "range"
                                ? type.weapon != null
                                : upgrade.stat == "power"
                                    ? (type.power ?? 0) != 0
                                    : true;
                    if (!fits) throw new SimException(label + ".types[" + k + "]: type " + t + " has no " + upgrade.stat + " that the upgrade can change");
                }
            }
        }

        /// A structure's researches name distinct upgrades.
        private static void ValidateResearches(UnitTypeDef[] types, int upgradeCount)
        {
            for (int t = 0; t < types.Length; t++)
            {
                int[] researches = types[t].structure?.researches;
                if (researches == null) continue;
                string label = "config.unitTypes[" + t + "].structure.researches";
                for (int k = 0; k < researches.Length; k++)
                {
                    RequireInt(researches[k], 0, upgradeCount - 1, label + "[" + k + "]");
                    if (IndexOf(researches, researches[k]) != k) throw new SimException(label + " lists upgrade " + researches[k] + " twice");
                }
            }
        }

        /// At most MAX_OIL_SEEPS seeps on tiles of the map, one per tile.
        private static void ValidateSeeps(SeepTile[] seeps, MapData map)
        {
            if (seeps.Length > MAX_OIL_SEEPS) throw new SimException("config.oilSeeps must be an array of at most " + MAX_OIL_SEEPS + " seeps");
            byte[] used = new byte[map.width * map.height];
            for (int k = 0; k < seeps.Length; k++)
            {
                string label = "config.oilSeeps[" + k + "]";
                RequireObject(seeps[k], label);
                int tileX = RequireInt(seeps[k].tileX, 0, map.width - 1, label + ".tileX");
                int tileY = RequireInt(seeps[k].tileY, 0, map.height - 1, label + ".tileY");
                int tile = tileY * map.width + tileX;
                if (used[tile] == 1) throw new SimException(label + " shares the tile (" + tileX + ", " + tileY + ") with another seep");
                used[tile] = 1;
            }
        }

        private static void ValidateHarvester(UnitTypeDef type, HarvesterDef harvester, string label)
        {
            RequireObject(harvester, label + ".harvester");
            if (type.weapon != null) throw new SimException(label + ": a harvester has no weapon");
            if (type.structure != null) throw new SimException(label + ": a harvester is not a structure");
            RequireInt(harvester.capacity, 1, MAX_HARVEST_CAPACITY, label + ".harvester.capacity");
            RequireInt(harvester.gatherTicks, 1, MAX_GATHER_TICKS, label + ".harvester.gatherTicks");
        }

        private static void ValidateBuild(BuildDef build, string label)
        {
            RequireObject(build, label);
            RequireInt(build.cost, 0, MAX_BUILD_COST, label + ".cost");
            RequireInt(build.ticks, 1, MAX_BUILD_TICKS, label + ".ticks");
            RequireIndexList(build.requires, label + ".requires");
        }

        /// Indices of types that are not structures and have a build block, each listed once.
        private static void ValidateProduces(UnitTypeDef[] types, int[] produces, string label)
        {
            int[] list = RequireIndexList(produces, label);
            // TS: list.forEach((value, k) => ...)
            for (int k = 0; k < list.Length; k++)
            {
                int value = list[k];
                int index = RequireInt(value, 0, types.Length - 1, label + "[" + k + "]");
                if (types[index].structure != null) throw new SimException(label + "[" + k + "]: type " + index + " is a structure");
                if (types[index].build == null) throw new SimException(label + "[" + k + "]: type " + index + " has no build block");
                if (IndexOf(list, value) != k) throw new SimException(label + " lists type " + index + " twice");
            }
        }

        /// Indices of structure types, each listed once.
        private static void ValidateRequires(UnitTypeDef[] types, int[] requires, string label)
        {
            int[] list = RequireIndexList(requires, label);
            // TS: list.forEach((value, k) => ...)
            for (int k = 0; k < list.Length; k++)
            {
                int value = list[k];
                int index = RequireInt(value, 0, types.Length - 1, label + "[" + k + "]");
                if (types[index].structure == null) throw new SimException(label + "[" + k + "]: type " + index + " is not a structure");
                if (IndexOf(list, value) != k) throw new SimException(label + " lists type " + index + " twice");
            }
        }

        /// At most MAX_RESOURCE_NODES nodes, on passable tiles of the map, amount at least 1, one per tile.
        /// At most MAX_CAPTURE_POINTS points of a known kind, on passable tiles of the map, one per tile.
        private static void ValidateCapturePoints(CapturePoint[] points, MapData map)
        {
            if (points.Length > MAX_CAPTURE_POINTS)
            {
                throw new SimException("config.capturePoints must be an array of at most " + MAX_CAPTURE_POINTS + " points");
            }
            byte[] used = new byte[map.width * map.height];
            for (int k = 0; k < points.Length; k++)
            {
                CapturePoint point = points[k];
                string label = "config.capturePoints[" + k + "]";
                RequireObject(point, label);
                RequireInt(point.kind, 0, POINT_KINDS - 1, label + ".kind");
                int tileX = RequireInt(point.tileX, 0, map.width - 1, label + ".tileX");
                int tileY = RequireInt(point.tileY, 0, map.height - 1, label + ".tileY");
                int tile = tileY * map.width + tileX;
                if (map.passable[tile] != 1) throw new SimException(label + " is on the impassable tile (" + tileX + ", " + tileY + ")");
                if (used[tile] == 1) throw new SimException(label + " shares the tile (" + tileX + ", " + tileY + ") with another point");
                used[tile] = 1;
            }
        }

        private static void ValidateResources(ResourceNode[] resources, MapData map)
        {
            if (resources == null || resources.Length > MAX_RESOURCE_NODES)
            {
                throw new SimException("config.resources must be an array of at most " + MAX_RESOURCE_NODES + " nodes");
            }
            byte[] used = new byte[map.width * map.height]; // TS: Uint8Array; <= 2^24 tiles
            // TS: resources.forEach((node, n) => ...)
            for (int n = 0; n < resources.Length; n++)
            {
                ResourceNode node = resources[n];
                string label = "config.resources[" + n + "]";
                RequireObject(node, label);
                int tileX = RequireInt(node.tileX, 0, map.width - 1, label + ".tileX");
                int tileY = RequireInt(node.tileY, 0, map.height - 1, label + ".tileY");
                RequireInt(node.amount, 1, MAX_RESOURCE_AMOUNT, label + ".amount");
                int tile = tileY * map.width + tileX; // < 2^24
                if (map.passable[tile] != 1) throw new SimException(label + " is on the impassable tile (" + tileX + ", " + tileY + ")");
                if (used[tile] == 1) throw new SimException(label + " shares the tile (" + tileX + ", " + tileY + ") with another node");
                used[tile] = 1;
            }
        }

        private static void ValidateWeapon(WeaponDef weapon, int damageTypes, int armorClasses, string label)
        {
            if (weapon == null) throw new SimException(label + " must be an object or null");
            RequireInt(weapon.damage, 0, 1000000, label + ".damage");
            RequireInt(weapon.damageType, 0, damageTypes - 1, label + ".damageType");
            RequireInt(weapon.targets, 1, (1 << armorClasses) - 1, label + ".targets");
            RequireInt(weapon.range, 1, MAX_MAP_SIDE << 10, label + ".range");
            RequireInt(weapon.cooldownTicks, 1, 65535, label + ".cooldownTicks");
            if (weapon.minRange != null) RequireInt(weapon.minRange.Value, 0, weapon.range, label + ".minRange");
            if (weapon.splash != null) RequireInt(weapon.splash.Value, 0, MAX_RADIUS, label + ".splash");
            // TS: typeof weapon.indirect !== 'boolean' throws. A C# bool? is always a boolean: no check.
        }

        /// A unit (not a structure) without a weapon; range and hit points per second at least 1.
        private static void ValidateRepair(UnitTypeDef type, RepairDef repair, string label)
        {
            RequireObject(repair, label + ".repair");
            if (type.structure != null) throw new SimException(label + ": a structure does not repair");
            RequireInt(repair.range, 1, MAX_MAP_SIDE << 10, label + ".repair.range");
            RequireInt(repair.hpPerSecond, 1, 1000000, label + ".repair.hpPerSecond");
            // TS: typeof repair.single !== 'boolean' throws. A C# bool is always a boolean: no check.
        }

        /// Factions and player factions come together; every mechanism value is a non-negative integer, percents at most 100. Returns the count.
        private static int ValidateFactions(SimConfig config)
        {
            if ((config.factions == null) != (config.playerFactions == null))
            {
                throw new SimException("config.factions and config.playerFactions must be given together");
            }
            if (config.factions == null) return 0;
            if (config.factions.Length == 0 || config.factions.Length > MAX_PLAYERS)
            {
                throw new SimException("config.factions must list 1 to " + MAX_PLAYERS + " factions");
            }
            for (int f = 0; f < config.factions.Length; f++)
            {
                FactionDef faction = config.factions[f];
                string label = "config.factions[" + f + "]";
                RequireObject(faction, label);
                // The order and bounds of FACTION_KEYS in validate.ts.
                RequireInt(faction.learningEvery, 0, INT32_MAX, label + ".learningEvery");
                RequireInt(faction.learningPercent, 0, 100, label + ".learningPercent");
                RequireInt(faction.learningMaxPercent, 0, 100, label + ".learningMaxPercent");
                RequireInt(faction.fieldRepairCapPercent, 0, 100, label + ".fieldRepairCapPercent");
                RequireInt(faction.fieldRepairDelayTicks, 0, INT32_MAX, label + ".fieldRepairDelayTicks");
                RequireInt(faction.fieldRepairPercentPerSecond, 0, 100, label + ".fieldRepairPercentPerSecond");
                RequireInt(faction.refundPercent, 0, 100, label + ".refundPercent");
                RequireInt(faction.sharedXpPercent, 0, 100, label + ".sharedXpPercent");
                RequireInt(faction.sharedXpRadius, 0, MAX_MAP_SIDE << 10, label + ".sharedXpRadius");
                RequireInt(faction.hardeningPercent, 0, 100, label + ".hardeningPercent");
                RequireInt(faction.powerGraceTicks, 0, INT32_MAX, label + ".powerGraceTicks");
                RequireInt(faction.powerSurplusPercent, 0, 1000, label + ".powerSurplusPercent");
                RequireInt(faction.powerSurplusSpeed, 0, 1000, label + ".powerSurplusSpeed");
                RequireInt(faction.powerParkTicks, 0, INT32_MAX, label + ".powerParkTicks");
                RequireInt(faction.contractsPercent, 0, 100, label + ".contractsPercent");
            }
            return config.factions.Length;
        }

        private static void ValidatePlayerFactions(int[] playerFactions, int players, int factionCount)
        {
            if (playerFactions.Length != players)
            {
                throw new SimException("config.playerFactions must list one faction per player (" + players + ")");
            }
            for (int p = 0; p < playerFactions.Length; p++) RequireInt(playerFactions[p], 0, factionCount - 1, "config.playerFactions[" + p + "]");
        }

        private static void ValidatePlayerTeams(int[] teams)
        {
            if (teams == null || teams.Length == 0 || teams.Length > MAX_PLAYERS)
            {
                throw new SimException("config.playerTeams must list 1 to " + MAX_PLAYERS + " players");
            }
            for (int i = 0; i < teams.Length; i++) RequireInt(teams[i], 0, 255, "config.playerTeams[" + i + "]");
        }
    }
}
