// Port of src/data/index.ts (docs/unity/port-conventions.md).
// Unit types and the armor table for the spike, with strict validation.
// The raw data uses names (damage types, armor classes); validation turns them
// into the index-based shape that the simulation expects (UnitTypeDef).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;

namespace Rts.Data
{
    public static class IndexModule
    {
        // Fixed-point units per tile. Equals FP_ONE in src/sim; kept here so that the
        // data loads without the simulation. startScenario checks that both agree.
        public const int TILE = 1024;
        private const int HALF_TILE = TILE >> 1;

        // TS: /^[a-z][a-z0-9_]*$/ (a RegExp). Kept as text for the error message; the test is the
        // private helper IsName (a char loop): no regular expressions (conventions 10.10).
        private const string NAME_PATTERN = "/^[a-z][a-z0-9_]*$/";
        /// The only percent values of the armour table (docs/design/milestone-1.md, section 3.2).
        public static readonly int[] ARMOR_PERCENTS = { 0, 20, 50, 100, 175 };
        /// At or below this percent a hit is "ineffective": the overlay marks the target, the card says "weak against".
        public const int INEFFECTIVE_PERCENT = 20;
        /// The armour class that only weapons with the flag 'air' or 'both' can hit.
        public const string AIR_CLASS = "air";
        /// A weapon's target flag: G, A or GA (section 3.2).
        public static readonly string[] TARGET_FLAGS = { "ground", "air", "both" };
        public const int MAX_HP = 1_000_000;
        private const int MAX_DAMAGE = 1_000_000;
        public const int MAX_RADIUS = 2 * TILE;
        public const int MAX_SPEED = TILE; // more than one tile per tick would skip over tiles
        public const int MAX_DISTANCE = 32 * TILE; // sight and weapon range
        private const int MAX_COOLDOWN_TICKS = 1800; // one minute at 30 ticks per second

        private static readonly string[] DATA_KEYS = { "damageTypes", "armorClasses", "armorTable", "unitTypes" };
        private static readonly string[] UNIT_KEYS = { "id", "armorClass", "maxHp", "radius", "speed", "sight", "weapon" };
        private static readonly string[] WEAPON_KEYS = { "damage", "damageType", "targets", "range", "cooldownTicks" };

        // The shared damage table of milestone 1 (docs/design/milestone-1.md, section 3.2): one damage
        // type and one target flag per weapon, one armour class per target. Faction data reuses it.
        // TS: an object literal. The port tool writes it as JSON text (conventions 4.4 and 10.7).
        public static readonly JsonValue RAW_UNIT_DATA = JsonValue.Parse(RawDataGenerated.RAW_UNIT_DATA_JSON);

        // TS: type RawRecord = Record<string, unknown>: no class; a JsonValue of kind Object.

        // TS: typeof value; a C# null is a missing member (TS undefined).
        private static string Describe(JsonValue value)
        {
            if (value == null) return "undefined";
            if (value.kind == JsonKind.Null) return "null";
            if (value.kind == JsonKind.Array) return "an array";
            if (value.kind == JsonKind.String) return "\"" + value.stringValue + "\"";
            if (value.kind == JsonKind.Number) return value.numberText;
            if (value.kind == JsonKind.Bool) return "boolean";
            return "object";
        }

        /// TS: a `never` function. The caller writes `throw Fail(...)` (conventions 4.4).
        public static SimException Fail(string path, string message)
        {
            return new SimException("invalid unit data at " + path + ": " + message);
        }

        public static JsonValue ExpectRecord(JsonValue value, string path, string[] keys)
        {
            if (!(value != null && value.kind == JsonKind.Object))
            {
                throw Fail(path, "expected an object, got " + Describe(value));
            }
            JsonValue record = value;
            // TS: Object.keys(record); JsonValue.keys holds the keys in the order of the text.
            foreach (string key in record.keys)
            {
                if (!Includes(keys, key)) throw Fail(path, "unknown key \"" + key + "\"");
            }
            foreach (string key in keys)
            {
                if (!record.Has(key)) throw Fail(path, "missing key \"" + key + "\"");
            }
            return record;
        }

        public static List<JsonValue> ExpectNonEmptyArray(JsonValue value, string path)
        {
            if (!(value != null && value.kind == JsonKind.Array)) throw Fail(path, "expected an array, got " + Describe(value));
            if (value.items.Count == 0) throw Fail(path, "expected at least one entry");
            return value.items;
        }

        public static int ExpectInteger(JsonValue value, string path, int min, int max)
        {
            // TS: typeof value === 'number' && Number.isSafeInteger(value).
            if (!(value != null && value.kind == JsonKind.Number && value.isInteger))
            {
                throw Fail(path, "expected an integer, got " + Describe(value));
            }
            if (value.intValue < min || value.intValue > max)
            {
                throw Fail(path, "expected a value in [" + min + ", " + max + "], got " + value.intValue);
            }
            // Safe: min <= intValue <= max, and max is an int.
            return (int)value.intValue;
        }

        public static string ExpectName(JsonValue value, string path)
        {
            if (!(value != null && value.kind == JsonKind.String && IsName(value.stringValue)))
            {
                throw Fail(path, "expected a lowercase name matching " + NAME_PATTERN + ", got " + Describe(value));
            }
            return value.stringValue;
        }

        /// TS: NAME_PATTERN.test(value) with /^[a-z][a-z0-9_]*$/. A char loop: in .NET a `$` also
        /// matches before a final line break, in JavaScript it does not.
        private static bool IsName(string value)
        {
            if (value.Length < 1) return false;
            char first = value[0];
            if (first < 'a' || first > 'z') return false;
            for (int i = 1; i < value.Length; i++)
            {
                char c = value[i];
                bool ok = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_';
                if (!ok) return false;
            }
            return true;
        }

        public static string[] ExpectUniqueNames(JsonValue value, string path)
        {
            List<JsonValue> entries = ExpectNonEmptyArray(value, path);
            string[] names = new string[entries.Count];
            for (int i = 0; i < entries.Count; i++)
            {
                names[i] = ExpectName(entries[i], path + "[" + i + "]");
            }
            for (int i = 0; i < names.Length; i++)
            {
                if (IndexOf(names, names[i]) != i) throw Fail(path + "[" + i + "]", "duplicate name \"" + names[i] + "\"");
            }
            return names;
        }

        public static int ExpectNameIndex(JsonValue value, string path, string[] names)
        {
            string name = ExpectName(value, path);
            int index = IndexOf(names, name);
            if (index < 0) throw Fail(path, "unknown name \"" + name + "\"; expected one of " + string.Join(", ", names));
            return index;
        }

        public static int[][] ValidateArmorTable(JsonValue value, string[] damageTypes, string[] armorClasses)
        {
            JsonValue table = ExpectRecord(value, "armorTable", damageTypes);
            int[][] result = new int[damageTypes.Length][];
            for (int d = 0; d < damageTypes.Length; d++)
            {
                string damageType = damageTypes[d];
                string rowPath = "armorTable." + damageType;
                JsonValue row = ExpectRecord(table.Get(damageType), rowPath, armorClasses);
                int[] percents = new int[armorClasses.Length];
                for (int a = 0; a < armorClasses.Length; a++)
                {
                    string armorClass = armorClasses[a];
                    string path = rowPath + "." + armorClass;
                    JsonValue percent = row.Get(armorClass);
                    // TS: typeof percent === 'number' && ARMOR_PERCENTS.includes(percent).
                    if (!(percent != null && percent.kind == JsonKind.Number && percent.isInteger && IsArmorPercent(percent.intValue)))
                    {
                        throw Fail(path, "expected one of " + string.Join(", ", ARMOR_PERCENTS) + ", got " + Describe(percent));
                    }
                    percents[a] = (int)percent.intValue;
                }
                result[d] = percents;
            }
            return result;
        }

        private static bool IsArmorPercent(long value)
        {
            foreach (int allowed in ARMOR_PERCENTS) if (value == allowed) return true;
            return false;
        }

        /// The armour classes a target flag may hit, as a bit mask (bit a = class a): 'air' only the air
        /// class, 'ground' every other class, 'both' all of them.
        public static int TargetMask(JsonValue value, string path, string[] armorClasses)
        {
            int flag = ExpectNameIndex(value, path, TARGET_FLAGS);
            int air = IndexOf(armorClasses, AIR_CLASS);
            if (air < 0) throw Fail(path, "the armour classes have no \"" + AIR_CLASS + "\"");
            int all = (1 << armorClasses.Length) - 1;
            return flag == 0 ? all & ~(1 << air) : flag == 1 ? 1 << air : all;
        }

        /// Returns null for a JSON null (TS: WeaponDef | null).
        public static WeaponDef ValidateWeapon(JsonValue value, string path, string[] damageTypes, string[] armorClasses)
        {
            if (value != null && value.kind == JsonKind.Null) return null;
            JsonValue weapon = ExpectRecord(value, path, WEAPON_KEYS);
            // The fields are checked in the order of the TS literal: it decides which error comes first.
            int damage = ExpectInteger(weapon.Get("damage"), path + ".damage", 1, MAX_DAMAGE);
            int damageType = ExpectNameIndex(weapon.Get("damageType"), path + ".damageType", damageTypes);
            int targets = TargetMask(weapon.Get("targets"), path + ".targets", armorClasses);
            int range = ExpectInteger(weapon.Get("range"), path + ".range", 1, MAX_DISTANCE);
            int cooldownTicks = ExpectInteger(weapon.Get("cooldownTicks"), path + ".cooldownTicks", 1, MAX_COOLDOWN_TICKS);
            return new WeaponDef { damage = damage, damageType = damageType, targets = targets, range = range, cooldownTicks = cooldownTicks };
        }

        private static UnitTypeDef ValidateUnitType(JsonValue value, string path, string[] damageTypes, string[] armorClasses)
        {
            JsonValue unit = ExpectRecord(value, path, UNIT_KEYS);
            // The fields are checked in the order of the TS literal: it decides which error comes first.
            string id = ExpectName(unit.Get("id"), path + ".id");
            int armorClass = ExpectNameIndex(unit.Get("armorClass"), path + ".armorClass", armorClasses);
            int maxHp = ExpectInteger(unit.Get("maxHp"), path + ".maxHp", 1, MAX_HP);
            int radius = ExpectInteger(unit.Get("radius"), path + ".radius", 1, MAX_RADIUS);
            int speed = ExpectInteger(unit.Get("speed"), path + ".speed", 1, MAX_SPEED);
            int sight = ExpectInteger(unit.Get("sight"), path + ".sight", 1, MAX_DISTANCE);
            WeaponDef weapon = ValidateWeapon(unit.Get("weapon"), path + ".weapon", damageTypes, armorClasses);
            UnitTypeDef unitType = new UnitTypeDef
            {
                id = id,
                armorClass = armorClass,
                maxHp = maxHp,
                radius = radius,
                speed = speed,
                sight = sight,
                weapon = weapon,
            };
            // Sight is also the acquire range, so a longer weapon range could never be used.
            if (unitType.weapon != null && unitType.weapon.range > unitType.sight)
            {
                throw Fail(path + ".weapon.range", "range " + unitType.weapon.range + " exceeds sight " + unitType.sight);
            }
            return unitType;
        }

        public static UnitData ValidateUnitData(JsonValue raw)
        {
            JsonValue data = ExpectRecord(raw, "root", DATA_KEYS);
            string[] damageTypes = ExpectUniqueNames(data.Get("damageTypes"), "damageTypes");
            string[] armorClasses = ExpectUniqueNames(data.Get("armorClasses"), "armorClasses");
            int[][] armorTable = ValidateArmorTable(data.Get("armorTable"), damageTypes, armorClasses);
            List<JsonValue> entries = ExpectNonEmptyArray(data.Get("unitTypes"), "unitTypes");
            UnitTypeDef[] unitTypes = new UnitTypeDef[entries.Count];
            for (int i = 0; i < entries.Count; i++)
            {
                unitTypes[i] = ValidateUnitType(entries[i], "unitTypes[" + i + "]", damageTypes, armorClasses);
            }
            for (int i = 0; i < unitTypes.Length; i++)
            {
                // TS: unitTypes.findIndex((other) => other.id === unitType.id)
                int found = -1;
                for (int j = 0; j < unitTypes.Length; j++)
                {
                    if (unitTypes[j].id == unitTypes[i].id)
                    {
                        found = j;
                        break;
                    }
                }
                if (found != i) throw Fail("unitTypes[" + i + "].id", "duplicate id \"" + unitTypes[i].id + "\"");
            }
            return new UnitData { damageTypes = damageTypes, armorClasses = armorClasses, armorTable = armorTable, unitTypes = unitTypes };
        }

        // C# runs static field initializers in text order: these must stay below the key arrays and RAW_UNIT_DATA.
        public static readonly UnitData UNIT_DATA = ValidateUnitData(RAW_UNIT_DATA);
        public static readonly string[] DAMAGE_TYPES = UNIT_DATA.damageTypes;
        public static readonly string[] ARMOR_CLASSES = UNIT_DATA.armorClasses;
        public static readonly int[][] ARMOR_TABLE = UNIT_DATA.armorTable;
        public static readonly UnitTypeDef[] UNIT_TYPES = UNIT_DATA.unitTypes;

        public static int UnitTypeIndex(string id)
        {
            int index = -1;
            for (int i = 0; i < UNIT_TYPES.Length; i++)
            {
                if (UNIT_TYPES[i].id == id)
                {
                    index = i;
                    break;
                }
            }
            if (index < 0) throw new SimException("unknown unit type id \"" + id + "\"");
            return index;
        }
    }

    public sealed class UnitData
    {
        public string[] damageTypes;
        public string[] armorClasses;
        public int[][] armorTable; // [damageType][armorClass] -> percent
        public UnitTypeDef[] unitTypes;
    }
}
