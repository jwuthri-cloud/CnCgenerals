// Port of src/data/match-data.ts (docs/unity/port-conventions.md).
// Type definitions of the match (docs/spike/match-spec.md, section 5): one set of
// types for both players, with structures, a harvester and build blocks.
// The raw data names other types by id; validation turns ids into type indices
// and returns the shape the simulation takes. The numbers are spike placeholders.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
// Do NOT add using static Rts.Sim.ConstantsModule: it has other MAX_RADIUS (16384) and MAX_SPEED (512).
using static Rts.Data.IndexModule;

namespace Rts.Data
{
    public static class MatchDataModule
    {
        private const int HALF_TILE = TILE >> 1;

        private const int MAX_FOOTPRINT = 8;
        private const int MAX_COST = 1000000;
        private const int MAX_BUILD_TICKS = 100000;
        private const int MAX_CAPACITY = 1000000;
        private const int MAX_GATHER_TICKS = 100000;
        private const int MAX_START_CREDITS = 1000000000;
        private const int MAX_UNITS_CAP = 10000;

        private static readonly string[] DATA_KEYS = { "damageTypes", "armorClasses", "armorTable", "unitTypes", "start" };
        private static readonly string[] UNIT_KEYS =
        {
            "id",
            "armorClass",
            "maxHp",
            "radius",
            "speed",
            "sight",
            "weapon",
            "structure",
            "harvester",
            "build",
        };
        private static readonly string[] STRUCTURE_KEYS = { "footprint", "dropOff", "produces" };
        private static readonly string[] HARVESTER_KEYS = { "capacity", "gatherTicks" };
        private static readonly string[] BUILD_KEYS = { "cost", "ticks", "requires" };
        private static readonly string[] START_KEYS = { "credits", "maxUnitsPerPlayer", "structure", "harvester", "harvesterCount" };

        // TS combatUnit: not ported (conventions section 10.7). A combat unit of src/data/index.ts with its
        // values unchanged, ready for a build block; the generator has already applied it to the text below.

        // TS: the RAW_MATCH_DATA literal, written as JSON text by tools/port/write-raw-data.mjs
        // (conventions sections 4.4 and 10.7).
        public static readonly JsonValue RAW_MATCH_DATA = JsonValue.Parse(RawDataGenerated.RAW_MATCH_DATA_JSON);

        private static bool ExpectBoolean(JsonValue value, string path)
        {
            if (value == null || value.kind != JsonKind.Bool) throw Fail(path, "expected a boolean");
            return value.boolValue;
        }

        /// A possibly empty list of distinct type ids, turned into type indices.
        private static int[] ExpectTypeIdList(JsonValue value, string path, string[] typeIds)
        {
            if (value == null || value.kind != JsonKind.Array)
            {
                throw Fail(path, "expected an array, got " + (value != null && value.kind == JsonKind.Null ? "null" : "another value"));
            }
            List<JsonValue> entries = value.items;
            int[] indices = new int[entries.Count];
            for (int i = 0; i < entries.Count; i++)
            {
                indices[i] = ExpectNameIndex(entries[i], path + "[" + i + "]", typeIds);
            }
            for (int i = 0; i < indices.Length; i++)
            {
                int index = indices[i];
                if (IndexOf(indices, index) != i) throw Fail(path + "[" + i + "]", "duplicate id \"" + typeIds[index] + "\"");
            }
            return indices;
        }

        private static StructureDef ValidateStructure(JsonValue value, string path, string[] typeIds)
        {
            if (value != null && value.kind == JsonKind.Null) return null;
            JsonValue structure = ExpectRecord(value, path, STRUCTURE_KEYS);
            return new StructureDef
            {
                footprint = ExpectInteger(structure.Get("footprint"), path + ".footprint", 1, MAX_FOOTPRINT),
                dropOff = ExpectBoolean(structure.Get("dropOff"), path + ".dropOff"),
                produces = ExpectTypeIdList(structure.Get("produces"), path + ".produces", typeIds),
            };
        }

        private static HarvesterDef ValidateHarvester(JsonValue value, string path)
        {
            if (value != null && value.kind == JsonKind.Null) return null;
            JsonValue harvester = ExpectRecord(value, path, HARVESTER_KEYS);
            return new HarvesterDef
            {
                capacity = ExpectInteger(harvester.Get("capacity"), path + ".capacity", 1, MAX_CAPACITY),
                gatherTicks = ExpectInteger(harvester.Get("gatherTicks"), path + ".gatherTicks", 1, MAX_GATHER_TICKS),
            };
        }

        private static BuildDef ValidateBuild(JsonValue value, string path, string[] typeIds)
        {
            if (value != null && value.kind == JsonKind.Null) return null;
            JsonValue build = ExpectRecord(value, path, BUILD_KEYS);
            return new BuildDef
            {
                cost = ExpectInteger(build.Get("cost"), path + ".cost", 0, MAX_COST),
                ticks = ExpectInteger(build.Get("ticks"), path + ".ticks", 1, MAX_BUILD_TICKS),
                requires = ExpectTypeIdList(build.Get("requires"), path + ".requires", typeIds),
            };
        }

        /// A structure's radius is half its footprint side, so that range to its edge works.
        private static int ExpectRadius(JsonValue value, string path, StructureDef structure)
        {
            if (structure == null) return ExpectInteger(value, path, 1, MAX_RADIUS);
            int radius = structure.footprint * HALF_TILE; // footprint <= 8: at most 4096
            // TS: value !== radius (strict equality of an unknown value with a number).
            if (!(value != null && value.kind == JsonKind.Number && value.isInteger && value.intValue == radius))
            {
                throw Fail(path, "a structure with footprint " + structure.footprint + " needs radius " + radius);
            }
            return radius;
        }

        private static int ExpectSpeed(JsonValue value, string path, StructureDef structure)
        {
            if (structure == null) return ExpectInteger(value, path, 1, MAX_SPEED);
            // TS: value !== 0
            if (!(value != null && value.kind == JsonKind.Number && value.isInteger && value.intValue == 0))
            {
                throw Fail(path, "a structure needs speed 0");
            }
            return 0;
        }

        private static UnitTypeDef ValidateMatchUnitType(JsonValue value, string path, TypeNames names)
        {
            JsonValue unit = ExpectRecord(value, path, UNIT_KEYS);
            StructureDef structure = ValidateStructure(unit.Get("structure"), path + ".structure", names.typeIds);
            HarvesterDef harvester = ValidateHarvester(unit.Get("harvester"), path + ".harvester");
            BuildDef build = ValidateBuild(unit.Get("build"), path + ".build", names.typeIds);
            // An object initializer runs in text order, the order of the TypeScript literal.
            UnitTypeDef unitType = new UnitTypeDef
            {
                id = ExpectName(unit.Get("id"), path + ".id"),
                armorClass = ExpectNameIndex(unit.Get("armorClass"), path + ".armorClass", names.armorClasses),
                maxHp = ExpectInteger(unit.Get("maxHp"), path + ".maxHp", 1, MAX_HP),
                radius = ExpectRadius(unit.Get("radius"), path + ".radius", structure),
                speed = ExpectSpeed(unit.Get("speed"), path + ".speed", structure),
                sight = ExpectInteger(unit.Get("sight"), path + ".sight", 1, MAX_DISTANCE),
                weapon = ValidateWeapon(unit.Get("weapon"), path + ".weapon", names.damageTypes, names.armorClasses),
            };
            if (unitType.weapon != null && unitType.weapon.range > unitType.sight)
            {
                throw Fail(path + ".weapon.range", "range " + unitType.weapon.range + " exceeds sight " + unitType.sight);
            }
            if (harvester != null)
            {
                if (structure != null) throw Fail(path + ".harvester", "a structure cannot be a harvester");
                if (unitType.weapon != null) throw Fail(path + ".harvester", "a harvester cannot have a weapon");
            }
            // The simulation treats a missing optional block and an absent field alike.
            if (structure != null) unitType.structure = structure;
            if (harvester != null) unitType.harvester = harvester;
            if (build != null) unitType.build = build;
            return unitType;
        }

        /// Ids of the unit types, read before full validation so that types can name each other.
        private static string[] ReadTypeIds(List<JsonValue> entries)
        {
            string[] ids = new string[entries.Count];
            for (int i = 0; i < entries.Count; i++)
            {
                ids[i] = ExpectName(ExpectRecord(entries[i], "unitTypes[" + i + "]", UNIT_KEYS).Get("id"), "unitTypes[" + i + "].id");
            }
            for (int i = 0; i < ids.Length; i++)
            {
                string id = ids[i];
                if (IndexOf(ids, id) != i) throw Fail("unitTypes[" + i + "].id", "duplicate id \"" + id + "\"");
            }
            return ids;
        }

        private static void CheckTypeReferences(UnitTypeDef[] unitTypes)
        {
            for (int i = 0; i < unitTypes.Length; i++)
            {
                UnitTypeDef unitType = unitTypes[i];
                if (unitType.structure != null)
                {
                    int[] produces = unitType.structure.produces;
                    for (int j = 0; j < produces.Length; j++)
                    {
                        int target = produces[j];
                        string path = "unitTypes[" + i + "].structure.produces[" + j + "]";
                        if (unitTypes[target].structure != null) throw Fail(path, unitTypes[target].id + " is a structure");
                        if (unitTypes[target].build == null) throw Fail(path, unitTypes[target].id + " has no build block");
                    }
                }
                if (unitType.build != null)
                {
                    int[] requires = unitType.build.requires;
                    for (int j = 0; j < requires.Length; j++)
                    {
                        int target = requires[j];
                        if (unitTypes[target].structure == null)
                        {
                            throw Fail("unitTypes[" + i + "].build.requires[" + j + "]", unitTypes[target].id + " is not a structure");
                        }
                    }
                }
            }
        }

        private static MatchStart ValidateStart(JsonValue value, UnitTypeDef[] unitTypes)
        {
            JsonValue start = ExpectRecord(value, "start", START_KEYS);
            string[] typeIds = new string[unitTypes.Length];
            for (int i = 0; i < unitTypes.Length; i++) typeIds[i] = unitTypes[i].id;
            int maxUnitsPerPlayer = ExpectInteger(start.Get("maxUnitsPerPlayer"), "start.maxUnitsPerPlayer", 1, MAX_UNITS_CAP);
            // An object initializer runs in text order, the order of the TypeScript literal.
            MatchStart result = new MatchStart
            {
                credits = ExpectInteger(start.Get("credits"), "start.credits", 0, MAX_START_CREDITS),
                maxUnitsPerPlayer = maxUnitsPerPlayer,
                structure = ExpectNameIndex(start.Get("structure"), "start.structure", typeIds),
                harvester = ExpectNameIndex(start.Get("harvester"), "start.harvester", typeIds),
                harvesterCount = ExpectInteger(start.Get("harvesterCount"), "start.harvesterCount", 0, maxUnitsPerPlayer),
            };
            if (unitTypes[result.structure].structure == null)
            {
                throw Fail("start.structure", typeIds[result.structure] + " is not a structure");
            }
            if (unitTypes[result.harvester].harvester == null)
            {
                throw Fail("start.harvester", typeIds[result.harvester] + " is not a harvester");
            }
            return result;
        }

        public static MatchData ValidateMatchData(JsonValue raw)
        {
            JsonValue data = ExpectRecord(raw, "root", DATA_KEYS);
            string[] damageTypes = ExpectUniqueNames(data.Get("damageTypes"), "damageTypes");
            string[] armorClasses = ExpectUniqueNames(data.Get("armorClasses"), "armorClasses");
            int[][] armorTable = ValidateArmorTable(data.Get("armorTable"), damageTypes, armorClasses);
            List<JsonValue> entries = ExpectNonEmptyArray(data.Get("unitTypes"), "unitTypes");
            TypeNames names = new TypeNames { damageTypes = damageTypes, armorClasses = armorClasses, typeIds = ReadTypeIds(entries) };
            UnitTypeDef[] unitTypes = new UnitTypeDef[entries.Count];
            for (int i = 0; i < entries.Count; i++)
            {
                unitTypes[i] = ValidateMatchUnitType(entries[i], "unitTypes[" + i + "]", names);
            }
            CheckTypeReferences(unitTypes);
            MatchStart start = ValidateStart(data.Get("start"), unitTypes);
            return new MatchData { damageTypes = damageTypes, armorClasses = armorClasses, armorTable = armorTable, unitTypes = unitTypes, start = start };
        }

        // Must stay textually AFTER the key arrays and RAW_MATCH_DATA: C# runs static initializers in text order.
        public static readonly MatchData MATCH_DATA = ValidateMatchData(RAW_MATCH_DATA);
        public static readonly UnitTypeDef[] MATCH_UNIT_TYPES = MATCH_DATA.unitTypes;
        public static readonly int[][] MATCH_ARMOR_TABLE = MATCH_DATA.armorTable;
        public static readonly MatchStart MATCH_START = MATCH_DATA.start;

        public static int MatchTypeIndex(string id)
        {
            int index = -1;
            for (int i = 0; i < MATCH_UNIT_TYPES.Length; i++)
            {
                if (MATCH_UNIT_TYPES[i].id == id)
                {
                    index = i;
                    break;
                }
            }
            if (index < 0) throw new SimException("unknown match type id \"" + id + "\"");
            return index;
        }
    }

    /// How each player starts a match. Type fields are type indices.
    public sealed class MatchStart
    {
        public int credits;
        public int maxUnitsPerPlayer;
        public int structure; // one complete structure of this type at the player's start tile
        public int harvester; // harvesterCount units of this type next to it
        public int harvesterCount;
    }

    /// TS: MatchData = UnitData & { start: MatchStart }. Its own sealed class with the fields of UnitData
    /// (conventions section 10.8); it does not inherit.
    public sealed class MatchData
    {
        public string[] damageTypes;
        public string[] armorClasses;
        public int[][] armorTable; // [damageType][armorClass] -> percent
        public UnitTypeDef[] unitTypes;
        public MatchStart start;
    }

    /// TS: type TypeNames (not exported).
    internal sealed class TypeNames
    {
        public string[] damageTypes;
        public string[] armorClasses;
        public string[] typeIds;
    }
}
