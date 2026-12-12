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
            ValidateUnitTypes(config.unitTypes, config.armorTable.Length, armorClasses);
            ValidatePlayerTeams(config.playerTeams);
            if (config.maxEntities.HasValue)
            {
                RequireInt(config.maxEntities.Value, 1, MAX_ENTITIES_LIMIT, "config.maxEntities");
            }
            if (config.resources != null) ValidateResources(config.resources, config.map);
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

        private static void ValidateUnitTypes(UnitTypeDef[] types, int damageTypes, int armorClasses)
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
            RequireInt(type.speed, 0, 0, label + ".speed (a structure does not move)");
            int radius = (footprint * FP_ONE) >> 1; // footprint <= 8: at most 4096
            RequireInt(type.radius, radius, radius, label + ".radius (footprint * 512 for a structure)");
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
