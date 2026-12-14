// Port of src/data/match-data.ts (docs/unity/port-conventions.md).
// The match data (docs/design/milestone-1.md, section 5): the shared damage table of
// src/data/index.ts, the match constants, and the four faction files of src/data/factions/,
// which share one shape. Validation is strict: an unknown or missing key fails, and so does a
// type that no structure of its faction produces. The result is one list of unit types for the
// simulation (all factions, faction by faction, in file order), and per faction its mechanisms
// (as the simulation's FactionDef), its start types and the computer player's plan.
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
        private const int MAX_WEIGHT = 100;
        private const int MAX_TICKS = 100000;
        private const int MAX_POWER = 10000;
        private const int MAX_POWER_PERCENT = 1000;
        private const int MAX_DEFENCES = 20;

        private static readonly string[] DATA_KEYS = { "damageTypes", "armorClasses", "armorTable", "start", "superweapons", "ranks", "factions" };
        // Player rank (section 3.4): the merit each rank needs, rank 1 first (0); each rank above 1 gives one command point.
        private static readonly string[] RANK_KEYS = { "merit" };
        private const int MAX_RANK_COUNT = 16;
        private const int MAX_MERIT = 100_000_000;
        // Rank powers (section 3.4). Each kind, aim and boost stat in the order of the simulation's POWER_*, POWER_AIM_* and BOOST_* constants.
        private static readonly string[] POWER_KEYS = { "id", "name", "text", "rank", "cooldownTicks", "kind", "aim", "stat", "amount", "radius", "durationTicks", "delayTicks", "damage", "damageType", "targets", "units", "count" };
        private static readonly string[] POWER_KIND_NAMES = { "credits", "strike", "boost", "spawn", "scout", "air_cover", "jam", "promote", "smoke", "heal" };
        private static readonly string[] POWER_AIM_NAMES = { "none", "any", "known", "units" };
        private static readonly string[] BOOST_STAT_NAMES = { "speed", "reach", "production", "harvest", "raid", "survey" };
        // Per kind (in POWER_KIND_NAMES order): the fields it uses (others are 0, null or []), and its aims.
        private static readonly string[][] POWER_KIND_FIELDS =
        {
            new[] { "amount" },
            new[] { "radius", "delayTicks", "damage" },
            new[] { "stat", "amount", "durationTicks" },
            new[] { "units" },
            new[] { "units", "durationTicks" },
            new[] { "units", "durationTicks" },
            new[] { "radius", "durationTicks" },
            new[] { "count" },
            new[] { "radius", "durationTicks" },
            new[] { "amount", "radius", "durationTicks" },
        };
        private static readonly string[][] POWER_KIND_AIMS =
        {
            new[] { "none" },
            new[] { "known", "any" },
            new[] { "none" },
            new[] { "none" },
            new[] { "known", "any" },
            new[] { "known", "any" },
            new[] { "known", "any" },
            new[] { "units" },
            new[] { "known", "any" },
            new[] { "known", "any" },
        };
        private const int MAX_POWER_COUNT = 8;
        // Superweapons (section 3.6): the charge and warning shared by every faction, and each faction's effect.
        private static readonly string[] SUPERWEAPON_TIMING_KEYS = { "firstTicks", "rechargeTicks", "warningTicks" };
        private static readonly string[] SUPERWEAPON_KEYS = { "structure", "aim", "shots", "intervalTicks", "damage", "damageType", "targets", "radius", "spread", "units", "anchors" };
        private static readonly string[] SUPERWEAPON_AIMS = { "point", "unit", "reinforce" };
        private const int MAX_SHOTS = 1000;
        private static readonly string[] START_KEYS = { "credits", "maxUnitsPerPlayer", "harvesterCount" };
        private static readonly string[] FACTION_KEYS = { "id", "name", "mechanisms", "start", "types", "tech", "upgrades", "income", "superweapon", "powers", "ai" };
        private static readonly string[] UPGRADE_KEYS = { "id", "name", "text", "cost", "ticks", "stat", "amount", "applies", "to" };
        private static readonly string[] UPGRADE_STATS = { "max_hp", "damage", "speed", "range", "sight", "power", "harvest", "repair_cap" };
        // Which types an upgrade changes (section 3.3): named types, every unit, vehicles, vehicles and
        // aircraft, units of named armour classes, types whose weapon has a named damage type, or the player.
        private static readonly string[] UPGRADE_APPLIES = { "types", "units", "vehicles", "vehicles_and_aircraft", "armor_classes", "damage_types", "player" };
        private static readonly string[] INCOME_KEYS = { "structure", "credits", "perMinute", "cap", "bountyPercent", "onSeep" };
        private const string AIR_CLASS = "air";
        private const int MAX_UPGRADE_AMOUNT = 1000;
        private const int MAX_INCOME = 10000;
        private static readonly string[] MECHANISM_KEYS = { "dropOff", "productionLearning", "fieldRepair", "recoveryRefundPercent", "contractsPercent", "sharedLessons", "hardeningPercent", "power" };
        // The power model of a faction (section 2.1) and the keys of each (TS: POWER_MODEL_KEYS).
        private static readonly string[] POWER_MODELS = { "grace", "surplus", "none", "mobile" };
        private static readonly string[][] POWER_MODEL_KEYS =
        {
            new[] { "model", "graceTicks" },
            new[] { "model", "surplusPercent", "speedPercent" },
            new[] { "model" },
            new[] { "model", "unit", "supply", "parkTicks" },
        };
        private static readonly string[] LEARNING_KEYS = { "everyUnits", "percent", "maxPercent" };
        private static readonly string[] FIELD_REPAIR_KEYS = { "capPercent", "delayTicks", "percentPerSecond" };
        private static readonly string[] SHARED_LESSONS_KEYS = { "percent", "radius" };
        private static readonly string[] FACTION_START_KEYS = { "structure", "harvester" };
        private static readonly string[] TYPE_KEYS =
            { "id", "name", "armorClass", "maxHp", "radius", "speed", "sight", "weapon", "structure", "harvester", "repair", "air", "build" };
        private static readonly string[] WEAPON_KEYS = { "damage", "damageType", "targets", "range", "cooldownTicks", "minRange", "splash", "indirect" };
        private static readonly string[] BASE_WEAPON_KEYS = { "damage", "damageType", "targets", "range", "cooldownTicks" };
        private static readonly string[] STRUCTURE_KEYS = { "footprint", "dropOff", "survival", "produces", "power", "powered", "pads" };
        // An aircraft (section 3.5): a helicopter, or a jet with a clip, a rearm time and, for a bomb run, the bomb spacing.
        private static readonly string[] AIR_KEYS = { "kind", "clip", "rearmTicks", "runSpacing" };
        private static readonly string[] AIR_KINDS = { "helicopter", "jet" };
        private const int MAX_PADS = 16;
        private const int MAX_CLIP = 100;
        private static readonly string[] HARVESTER_KEYS = { "capacity", "gatherTicks" };
        private static readonly string[] REPAIR_KEYS = { "range", "hpPerSecond", "targets" };
        private static readonly string[] BUILD_KEYS = { "cost", "ticks", "requires" };
        private static readonly string[] AI_KEYS = { "buildOrder", "armyMix", "power", "defence", "defenceCount", "upgrades", "incomeCount", "powers" };
        private static readonly string[] DROP_OFF_RULES = { "listed", "any_structure" };
        private static readonly string[] REPAIR_TARGETS = { "all", "one" };
        private const string INFANTRY_CLASS = "infantry";
        private const string STRUCTURE_CLASS = "structure";

        // TS: the RAW_MATCH_DATA literal (with the four faction files), written as JSON text by
        // tools/port/write-raw-data.mjs (conventions sections 4.4 and 10.7).
        public static readonly JsonValue RAW_MATCH_DATA = JsonValue.Parse(RawDataGenerated.RAW_MATCH_DATA_JSON);

        private static bool IsNull(JsonValue value)
        {
            return value != null && value.kind == JsonKind.Null;
        }

        private static bool ExpectBoolean(JsonValue value, string path)
        {
            if (value == null || value.kind != JsonKind.Bool) throw Fail(path, "expected a boolean");
            return value.boolValue;
        }

        private static string ExpectText(JsonValue value, string path)
        {
            if (value == null || value.kind != JsonKind.String || value.stringValue.Length == 0 || value.stringValue.Trim() != value.stringValue)
            {
                throw Fail(path, "expected a non-empty trimmed text");
            }
            return value.stringValue;
        }

        /// A possibly empty list of distinct ids of `allowed`, turned into indices of `allowed`.
        private static int[] ExpectIdList(JsonValue value, string path, string[] allowed)
        {
            if (value == null || value.kind != JsonKind.Array)
            {
                throw Fail(path, "expected an array, got " + (IsNull(value) ? "null" : "another value"));
            }
            List<JsonValue> entries = value.items;
            int[] indices = new int[entries.Count];
            for (int i = 0; i < entries.Count; i++) indices[i] = ExpectNameIndex(entries[i], path + "[" + i + "]", allowed);
            for (int i = 0; i < indices.Length; i++)
            {
                if (IndexOf(indices, indices[i]) != i) throw Fail(path + "[" + i + "]", "duplicate id \"" + allowed[indices[i]] + "\"");
            }
            return indices;
        }

        /// The faction's power model; `unit` (mobile only) is the id of the type that supplies power while parked.
        private sealed class PowerModel
        {
            public string model;
            public string unit; // TS: string | null
            public int supply;
        }

        private static PowerModel ValidatePowerModel(JsonValue value, string path, FactionDef fields)
        {
            // TS: expectRecord(value, path, Object.keys(value ?? {})).model; a value that is not an object fails as in TS.
            if (value == null || value.kind != JsonKind.Object) ExpectRecord(value, path, new string[0]);
            string model = POWER_MODELS[ExpectNameIndex(value.Get("model"), path + ".model", POWER_MODELS)];
            JsonValue raw = ExpectRecord(value, path, POWER_MODEL_KEYS[IndexOf(POWER_MODELS, model)]);
            if (model == "grace") fields.powerGraceTicks = ExpectInteger(raw.Get("graceTicks"), path + ".graceTicks", 1, MAX_TICKS);
            if (model == "surplus")
            {
                fields.powerSurplusPercent = ExpectInteger(raw.Get("surplusPercent"), path + ".surplusPercent", 100, MAX_POWER_PERCENT);
                fields.powerSurplusSpeed = ExpectInteger(raw.Get("speedPercent"), path + ".speedPercent", 101, MAX_POWER_PERCENT);
            }
            if (model == "mobile") fields.powerParkTicks = ExpectInteger(raw.Get("parkTicks"), path + ".parkTicks", 1, MAX_TICKS);
            string unit = model == "mobile" ? ExpectName(raw.Get("unit"), path + ".unit") : null;
            int supply = model == "mobile" ? ExpectInteger(raw.Get("supply"), path + ".supply", 1, MAX_POWER) : 0;
            return new PowerModel { model = model, unit = unit, supply = supply };
        }

        private static FactionDef ValidateMechanisms(JsonValue value, string path, out bool anyStructureDropOff, out PowerModel power)
        {
            JsonValue raw = ExpectRecord(value, path, MECHANISM_KEYS);
            FactionDef powerFields = new FactionDef();
            power = ValidatePowerModel(raw.Get("power"), path + ".power", powerFields);
            int dropOff = ExpectNameIndex(raw.Get("dropOff"), path + ".dropOff", DROP_OFF_RULES);
            JsonValue learning = IsNull(raw.Get("productionLearning")) ? null : ExpectRecord(raw.Get("productionLearning"), path + ".productionLearning", LEARNING_KEYS);
            JsonValue repair = IsNull(raw.Get("fieldRepair")) ? null : ExpectRecord(raw.Get("fieldRepair"), path + ".fieldRepair", FIELD_REPAIR_KEYS);
            JsonValue lessons = IsNull(raw.Get("sharedLessons")) ? null : ExpectRecord(raw.Get("sharedLessons"), path + ".sharedLessons", SHARED_LESSONS_KEYS);
            // An object initializer runs in text order, the order of the TypeScript literal.
            FactionDef def = new FactionDef
            {
                learningEvery = learning == null ? 0 : ExpectInteger(learning.Get("everyUnits"), path + ".productionLearning.everyUnits", 1, MAX_UNITS_CAP),
                learningPercent = learning == null ? 0 : ExpectInteger(learning.Get("percent"), path + ".productionLearning.percent", 1, 100),
                learningMaxPercent = learning == null ? 0 : ExpectInteger(learning.Get("maxPercent"), path + ".productionLearning.maxPercent", 1, 100),
                fieldRepairCapPercent = repair == null ? 0 : ExpectInteger(repair.Get("capPercent"), path + ".fieldRepair.capPercent", 1, 100),
                fieldRepairDelayTicks = repair == null ? 0 : ExpectInteger(repair.Get("delayTicks"), path + ".fieldRepair.delayTicks", 0, MAX_TICKS),
                fieldRepairPercentPerSecond = repair == null ? 0 : ExpectInteger(repair.Get("percentPerSecond"), path + ".fieldRepair.percentPerSecond", 1, 100),
                refundPercent = ExpectInteger(raw.Get("recoveryRefundPercent"), path + ".recoveryRefundPercent", 0, 100),
                sharedXpPercent = lessons == null ? 0 : ExpectInteger(lessons.Get("percent"), path + ".sharedLessons.percent", 1, 100),
                sharedXpRadius = lessons == null ? 0 : ExpectInteger(lessons.Get("radius"), path + ".sharedLessons.radius", 1, MAX_DISTANCE),
                hardeningPercent = ExpectInteger(raw.Get("hardeningPercent"), path + ".hardeningPercent", 0, 100),
                powerGraceTicks = powerFields.powerGraceTicks,
                powerSurplusPercent = powerFields.powerSurplusPercent,
                powerSurplusSpeed = powerFields.powerSurplusSpeed,
                powerParkTicks = powerFields.powerParkTicks,
                contractsPercent = ExpectInteger(raw.Get("contractsPercent"), path + ".contractsPercent", 0, 100),
            };
            anyStructureDropOff = DROP_OFF_RULES[dropOff] == "any_structure";
            return def;
        }

        /// The shared weapon of src/data/index.ts plus minimum range, splash and indirect fire (section 3.2).
        private static WeaponDef ValidateFactionWeapon(JsonValue value, string path, TypeNames names)
        {
            if (IsNull(value)) return null;
            JsonValue raw = ExpectRecord(value, path, WEAPON_KEYS);
            JsonValue baseRecord = JsonValue.Object();
            foreach (string key in BASE_WEAPON_KEYS) baseRecord.Set(key, raw.Get(key));
            WeaponDef weapon = ValidateWeapon(baseRecord, path, names.damageTypes, names.armorClasses);
            weapon.minRange = ExpectInteger(raw.Get("minRange"), path + ".minRange", 0, weapon.range - 1);
            weapon.splash = ExpectInteger(raw.Get("splash"), path + ".splash", 0, MAX_RADIUS);
            weapon.indirect = ExpectBoolean(raw.Get("indirect"), path + ".indirect");
            return weapon;
        }

        private static RepairDef ValidateRepair(JsonValue value, string path)
        {
            if (IsNull(value)) return null;
            JsonValue raw = ExpectRecord(value, path, REPAIR_KEYS);
            return new RepairDef
            {
                range = ExpectInteger(raw.Get("range"), path + ".range", 1, MAX_DISTANCE),
                hpPerSecond = ExpectInteger(raw.Get("hpPerSecond"), path + ".hpPerSecond", 1, MAX_HP),
                single = REPAIR_TARGETS[ExpectNameIndex(raw.Get("targets"), path + ".targets", REPAIR_TARGETS)] == "one",
            };
        }

        private static StructureDef ValidateStructure(JsonValue value, string path, string[] typeIds, bool anyStructureDropOff)
        {
            if (IsNull(value)) return null;
            JsonValue raw = ExpectRecord(value, path, STRUCTURE_KEYS);
            // With the faction's 'any_structure' rule every structure is a drop-off, so the structure leaves it to the faction.
            if (anyStructureDropOff && !IsNull(raw.Get("dropOff"))) throw Fail(path + ".dropOff", "the faction makes every structure a drop-off; expected null");
            StructureDef structure = new StructureDef
            {
                footprint = ExpectInteger(raw.Get("footprint"), path + ".footprint", 1, MAX_FOOTPRINT),
                dropOff = anyStructureDropOff ? true : ExpectBoolean(raw.Get("dropOff"), path + ".dropOff"),
                produces = ExpectIdList(raw.Get("produces"), path + ".produces", typeIds),
                survival = ExpectBoolean(raw.Get("survival"), path + ".survival"),
                powered = ExpectBoolean(raw.Get("powered"), path + ".powered"),
            };
            int pads = ExpectInteger(raw.Get("pads"), path + ".pads", 0, MAX_PADS);
            if (pads > 0) structure.pads = pads;
            return structure;
        }

        /// A helicopter has no clip, rearm time or bomb run; a jet has a clip and a rearm time.
        private static AirDef ValidateAir(JsonValue value, string path)
        {
            if (IsNull(value)) return null;
            JsonValue raw = ExpectRecord(value, path, AIR_KEYS);
            bool jet = AIR_KINDS[ExpectNameIndex(raw.Get("kind"), path + ".kind", AIR_KINDS)] == "jet";
            int j = jet ? 1 : 0;
            return new AirDef
            {
                jet = jet,
                clip = ExpectInteger(raw.Get("clip"), path + ".clip", j, j * MAX_CLIP),
                rearmTicks = ExpectInteger(raw.Get("rearmTicks"), path + ".rearmTicks", j, j * MAX_TICKS),
                runSpacing = ExpectInteger(raw.Get("runSpacing"), path + ".runSpacing", 0, j * MAX_RADIUS),
            };
        }

        /// A structure's supply (> 0) or demand (< 0); read apart from the sim's StructureDef, which has no power key.
        private static int StructurePower(JsonValue value, string path)
        {
            return ExpectInteger(value.Get("power"), path + ".power", -MAX_POWER, MAX_POWER);
        }

        private static HarvesterDef ValidateHarvester(JsonValue value, string path)
        {
            if (IsNull(value)) return null;
            JsonValue raw = ExpectRecord(value, path, HARVESTER_KEYS);
            return new HarvesterDef
            {
                capacity = ExpectInteger(raw.Get("capacity"), path + ".capacity", 1, MAX_CAPACITY),
                gatherTicks = ExpectInteger(raw.Get("gatherTicks"), path + ".gatherTicks", 1, MAX_GATHER_TICKS),
            };
        }

        private static BuildDef ValidateBuild(JsonValue value, string path, string[] typeIds)
        {
            JsonValue raw = ExpectRecord(value, path, BUILD_KEYS);
            return new BuildDef
            {
                cost = ExpectInteger(raw.Get("cost"), path + ".cost", 0, MAX_COST),
                ticks = ExpectInteger(raw.Get("ticks"), path + ".ticks", 1, MAX_BUILD_TICKS),
                requires = ExpectIdList(raw.Get("requires"), path + ".requires", typeIds),
            };
        }

        /// One type of a faction; indices in `produces` and `requires` are local to the faction until shifted by the caller.
        private static UnitTypeDef ValidateType(JsonValue value, string path, TypeNames names, string[] typeIds, int faction, bool anyStructureDropOff, out string name)
        {
            JsonValue raw = ExpectRecord(value, path, TYPE_KEYS);
            StructureDef structure = ValidateStructure(raw.Get("structure"), path + ".structure", typeIds, anyStructureDropOff);
            HarvesterDef harvester = ValidateHarvester(raw.Get("harvester"), path + ".harvester");
            RepairDef repair = ValidateRepair(raw.Get("repair"), path + ".repair");
            AirDef air = ValidateAir(raw.Get("air"), path + ".air");
            WeaponDef weapon = ValidateFactionWeapon(raw.Get("weapon"), path + ".weapon", names);
            int armorClass = ExpectNameIndex(raw.Get("armorClass"), path + ".armorClass", names.armorClasses);
            bool isStructureClass = names.armorClasses[armorClass] == STRUCTURE_CLASS;
            if ((structure != null) != isStructureClass) throw Fail(path + ".armorClass", "a structure, and only a structure, has the armour class \"structure\"");
            bool isAirClass = names.armorClasses[armorClass] == AIR_CLASS;
            if ((air != null) != isAirClass) throw Fail(path + ".armorClass", "an aircraft, and only an aircraft, has the armour class \"air\"");
            if (air != null && air.runSpacing > 0 && (weapon == null || weapon.splash == 0)) throw Fail(path + ".air.runSpacing", "a bomb run needs a splash weapon");
            UnitTypeDef def = new UnitTypeDef
            {
                id = ExpectName(raw.Get("id"), path + ".id"),
                armorClass = armorClass,
                maxHp = ExpectInteger(raw.Get("maxHp"), path + ".maxHp", 1, MAX_HP),
                radius = ExpectRadius(raw.Get("radius"), path + ".radius", structure),
                speed = structure == null ? ExpectInteger(raw.Get("speed"), path + ".speed", 1, MAX_SPEED) : ExpectZero(raw.Get("speed"), path + ".speed"),
                sight = ExpectInteger(raw.Get("sight"), path + ".sight", 1, MAX_DISTANCE),
                weapon = weapon,
                faction = faction,
            };
            // A direct-fire weapon acquires within sight, so a longer range could never be used.
            if (weapon != null && weapon.indirect != true && weapon.range > def.sight)
            {
                throw Fail(path + ".weapon.range", "range " + weapon.range + " exceeds sight " + def.sight + "; only an indirect weapon may outrange its sight");
            }
            if (harvester != null && (structure != null || weapon != null || repair != null))
            {
                throw Fail(path + ".harvester", "a harvester is a unit without a weapon or a repair block");
            }
            if (repair != null && structure != null) throw Fail(path + ".repair", "a structure does not repair");
            if (structure != null)
            {
                int power = StructurePower(raw.Get("structure"), path + ".structure");
                if (power != 0) def.power = power;
                if (structure.powered == true && weapon == null) throw Fail(path + ".structure.powered", "only a structure with a weapon is powered");
                // A static defence sees exactly its weapon range (section 3.8).
                if (weapon != null && weapon.range != def.sight) throw Fail(path + ".sight", "a structure with a weapon sees exactly its range " + weapon.range);
                if (structure.powered != true) structure.powered = null;
            }
            // Aircraft are not vehicles: no repair unit, recovery or vehicle upgrade reaches them (section 3.3 names aircraft apart).
            if (structure == null && names.armorClasses[armorClass] != INFANTRY_CLASS && air == null) def.vehicle = true;
            if (repair != null) def.repair = repair;
            if (air != null) def.air = air;
            if (structure != null) def.structure = structure;
            if (harvester != null) def.harvester = harvester;
            def.build = ValidateBuild(raw.Get("build"), path + ".build", typeIds);
            name = ExpectText(raw.Get("name"), path + ".name");
            return def;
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

        private static int ExpectZero(JsonValue value, string path)
        {
            if (!(value != null && value.kind == JsonKind.Number && value.isInteger && value.intValue == 0))
            {
                throw Fail(path, "a structure needs speed 0");
            }
            return 0;
        }

        /// Local type references: produces names units, requires names structures; every unit is produced by
        /// a structure, but a summoned one (a scout or air cover power's unit), which no structure may produce.
        private static void CheckFactionReferences(UnitTypeDef[] types, string path, HashSet<int> summoned)
        {
            byte[] produced = new byte[types.Length];
            for (int i = 0; i < types.Length; i++)
            {
                if (types[i].structure != null)
                {
                    int[] produces = types[i].structure.produces;
                    for (int j = 0; j < produces.Length; j++)
                    {
                        int t = produces[j];
                        if (types[t].structure != null) throw Fail(path + ".types[" + i + "].structure.produces[" + j + "]", types[t].id + " is a structure");
                        // A jet owns a pad of the building that trains it (section 3.5).
                        if (types[t].air != null && types[t].air.jet && (types[i].structure.pads ?? 0) == 0)
                        {
                            throw Fail(path + ".types[" + i + "].structure.produces[" + j + "]", types[t].id + " is a jet; a structure with no pads cannot train it");
                        }
                        produced[t] = 1;
                    }
                }
                int[] requires = types[i].build.requires;
                for (int j = 0; j < requires.Length; j++)
                {
                    int t = requires[j];
                    if (types[t].structure == null) throw Fail(path + ".types[" + i + "].build.requires[" + j + "]", types[t].id + " is not a structure");
                }
            }
            for (int i = 0; i < types.Length; i++)
            {
                if (summoned.Contains(i))
                {
                    if (produced[i] == 1) throw Fail(path + ".types[" + i + "]", types[i].id + " is summoned by a power; no structure may produce it");
                }
                else if (types[i].structure == null && produced[i] == 0) throw Fail(path + ".types[" + i + "]", "no structure of the faction produces " + types[i].id + "; an unused type");
            }
        }

        /// A unit the army trains: not a structure, not a harvester, not a power unit (those come from the power rule).
        private static bool IsArmyType(UnitTypeDef type)
        {
            return type.structure == null && type.harvester == null && type.power == null;
        }

        /// The power model holds for the faction's types: a mobile unit gets its supply; 'none' allows no power at all.
        private static void ApplyPowerModel(PowerModel power, UnitTypeDef[] types, string[] typeIds, string path)
        {
            if (power.unit != null)
            {
                int t = ExpectNameIndex(JsonValue.String(power.unit), path + ".mechanisms.power.unit", typeIds);
                UnitTypeDef type = types[t];
                if (type.structure != null || type.harvester != null || type.weapon != null || type.repair != null)
                {
                    throw Fail(path + ".mechanisms.power.unit", typeIds[t] + " must be a unit without a weapon, a repair block or a harvester block");
                }
                type.power = power.supply;
            }
            if (power.model == "none")
            {
                for (int t = 0; t < types.Length; t++)
                {
                    if (types[t].power != null || (types[t].structure != null && types[t].structure.powered == true))
                    {
                        throw Fail(path + ".types[" + t + "]", "the faction has no power layer; expected no power");
                    }
                }
            }
        }

        /// TS: type RawUpgrade.
        private sealed class RawUpgrade
        {
            public UpgradeDef def;
            public string name;
            public string text;
        }

        /// The types (local indices) an upgrade's applies and to name.
        private static int[] UpgradeTypes(string applies, JsonValue to, string path, UnitTypeDef[] local, string[] typeIds, TypeNames names)
        {
            int air = IndexOf(names.armorClasses, AIR_CLASS);
            List<int> found = new List<int>();
            if (applies == "types") return ExpectIdList(to, path, typeIds);
            if (applies == "armor_classes")
            {
                int[] classes = ExpectIdList(to, path, names.armorClasses);
                for (int t = 0; t < local.Length; t++) if (local[t].structure == null && Includes(classes, local[t].armorClass)) found.Add(t);
                return found.ToArray();
            }
            if (applies == "damage_types")
            {
                int[] damageTypes = ExpectIdList(to, path, names.damageTypes);
                for (int t = 0; t < local.Length; t++) if (local[t].weapon != null && Includes(damageTypes, local[t].weapon.damageType)) found.Add(t);
                return found.ToArray();
            }
            if (ExpectIdList(to, path, new string[0]).Length != 0) throw Fail(path, "expected [] with applies \"" + applies + "\"");
            for (int t = 0; t < local.Length; t++)
            {
                bool isUnit = local[t].structure == null;
                bool vehicle = local[t].vehicle == true;
                if (applies == "units" ? isUnit : applies == "vehicles" ? vehicle : applies == "vehicles_and_aircraft" && (vehicle || (isUnit && local[t].armorClass == air))) found.Add(t);
            }
            return found.ToArray();
        }

        private static RawUpgrade ValidateUpgrade(JsonValue value, string path, string factionId, UnitTypeDef[] local, string[] typeIds, TypeNames names)
        {
            JsonValue raw = ExpectRecord(value, path, UPGRADE_KEYS);
            string id = ExpectName(raw.Get("id"), path + ".id");
            if (!id.StartsWith(factionId + "_", StringComparison.Ordinal)) throw Fail(path + ".id", "expected an id that starts with \"" + factionId + "_\"");
            string stat = UPGRADE_STATS[ExpectNameIndex(raw.Get("stat"), path + ".stat", UPGRADE_STATS)];
            string applies = UPGRADE_APPLIES[ExpectNameIndex(raw.Get("applies"), path + ".applies", UPGRADE_APPLIES)];
            bool playerStat = stat == "harvest" || stat == "repair_cap";
            if (playerStat != (applies == "player")) throw Fail(path + ".applies", "stat \"" + stat + "\" " + (playerStat ? "needs" : "cannot use") + " applies \"player\"");
            int[] types = UpgradeTypes(applies, raw.Get("to"), path + ".to", local, typeIds, names);
            if (!playerStat && types.Length == 0) throw Fail(path + ".to", "the upgrade changes no type of its faction");
            bool fixedPoint = stat == "range" || stat == "sight";
            UpgradeDef def = new UpgradeDef
            {
                id = id,
                cost = ExpectInteger(raw.Get("cost"), path + ".cost", 0, MAX_COST),
                ticks = ExpectInteger(raw.Get("ticks"), path + ".ticks", 1, MAX_BUILD_TICKS),
                stat = stat,
                amount = ExpectInteger(raw.Get("amount"), path + ".amount", 1, fixedPoint ? MAX_DISTANCE : MAX_UPGRADE_AMOUNT),
                types = types,
            };
            return new RawUpgrade { def = def, name = ExpectText(raw.Get("name"), path + ".name"), text = ExpectText(raw.Get("text"), path + ".text") };
        }

        private static int ValidateIncome(JsonValue value, string path, UnitTypeDef[] local, string[] typeIds)
        {
            JsonValue raw = ExpectRecord(value, path, INCOME_KEYS);
            int t = ExpectNameIndex(raw.Get("structure"), path + ".structure", typeIds);
            StructureDef structure = local[t].structure;
            if (structure == null || structure.survival != false) throw Fail(path + ".structure", typeIds[t] + " must be a structure that does not count for survival");
            int credits = ExpectInteger(raw.Get("credits"), path + ".credits", 1, MAX_INCOME);
            IncomeDef income = new IncomeDef
            {
                credits = credits,
                perMinute = ExpectInteger(raw.Get("perMinute"), path + ".perMinute", 0, MAX_INCOME),
                cap = ExpectInteger(raw.Get("cap"), path + ".cap", credits, MAX_INCOME),
                bountyPercent = ExpectInteger(raw.Get("bountyPercent"), path + ".bountyPercent", 0, 100),
                onSeep = ExpectBoolean(raw.Get("onSeep"), path + ".onSeep"),
            };
            if ((income.perMinute == 0) != (income.cap == credits)) throw Fail(path + ".cap", "a pay that grows needs a cap above credits, and only such a pay");
            structure.income = income;
            return t;
        }

        /// The faction's superweapon: a structure of the faction that counts for survival, trains nothing and
        /// needs the tech building. Point and unit aims hit; a reinforce names units of the faction (repeats
        /// allowed, in the order they appear) and the own structures it may target.
        private static int ValidateSuperweapon(JsonValue value, string path, UnitTypeDef[] local, string[] typeIds, int tech, TypeNames names, SuperweaponTiming timing)
        {
            JsonValue raw = ExpectRecord(value, path, SUPERWEAPON_KEYS);
            int t = ExpectNameIndex(raw.Get("structure"), path + ".structure", typeIds);
            StructureDef structure = local[t].structure;
            if (structure == null || structure.survival != true || structure.produces.Length != 0)
            {
                throw Fail(path + ".structure", typeIds[t] + " must be a structure that counts for survival and trains nothing");
            }
            if (local[t].build == null || !Includes(local[t].build.requires, tech)) throw Fail(path + ".structure", typeIds[t] + " must require the tech building " + typeIds[tech]);
            int aim = ExpectNameIndex(raw.Get("aim"), path + ".aim", SUPERWEAPON_AIMS);
            bool reinforce = SUPERWEAPON_AIMS[aim] == "reinforce";
            JsonValue rawUnits = raw.Get("units");
            if (rawUnits == null || rawUnits.kind != JsonKind.Array) throw Fail(path + ".units", "expected an array");
            int[] units = new int[rawUnits.items.Count];
            for (int k = 0; k < units.Length; k++)
            {
                units[k] = ExpectNameIndex(rawUnits.items[k], path + ".units[" + k + "]", typeIds);
                if (local[units[k]].structure != null) throw Fail(path + ".units[" + k + "]", typeIds[units[k]] + " is a structure");
            }
            int[] anchors = ExpectIdList(raw.Get("anchors"), path + ".anchors", typeIds);
            for (int k = 0; k < anchors.Length; k++)
            {
                if (local[anchors[k]].structure == null) throw Fail(path + ".anchors[" + k + "]", typeIds[anchors[k]] + " is not a structure");
            }
            if (reinforce != (units.Length > 0) || reinforce != (anchors.Length > 0)) throw Fail(path + ".units", "a reinforce, and only a reinforce, names units and anchors");
            int shots = ExpectInteger(raw.Get("shots"), path + ".shots", reinforce ? 0 : 1, reinforce ? 0 : MAX_SHOTS);
            SuperweaponDef def = new SuperweaponDef
            {
                firstTicks = timing.firstTicks,
                rechargeTicks = timing.rechargeTicks,
                warningTicks = timing.warningTicks,
                aim = aim,
                shots = shots,
                intervalTicks = ExpectInteger(raw.Get("intervalTicks"), path + ".intervalTicks", reinforce || shots == 1 ? 0 : 1, reinforce || shots == 1 ? 0 : MAX_TICKS),
                damage = ExpectInteger(raw.Get("damage"), path + ".damage", reinforce ? 0 : 1, reinforce ? 0 : MAX_HP),
                damageType = reinforce ? ExpectNull(raw.Get("damageType"), path + ".damageType") : ExpectNameIndex(raw.Get("damageType"), path + ".damageType", names.damageTypes),
                targets = reinforce ? ExpectNull(raw.Get("targets"), path + ".targets") : TargetMask(raw.Get("targets"), path + ".targets", names.armorClasses),
                radius = ExpectInteger(raw.Get("radius"), path + ".radius", 0, reinforce ? 0 : MAX_DISTANCE),
                spread = ExpectInteger(raw.Get("spread"), path + ".spread", SUPERWEAPON_AIMS[aim] == "unit" ? 1 : 0, reinforce ? 0 : MAX_DISTANCE),
                units = units,
                anchors = anchors,
            };
            // A unit aim hits units only, never a structure.
            if (SUPERWEAPON_AIMS[aim] == "unit") def.targets &= ~(1 << IndexOf(names.armorClasses, STRUCTURE_CLASS));
            structure.superweapon = def;
            return t;
        }

        private static int ExpectNull(JsonValue value, string path)
        {
            if (!IsNull(value)) throw Fail(path, "expected null for a reinforce");
            return 0;
        }

        private sealed class RawPower
        {
            public PowerDef def;
            public string name;
            public string text;
        }

        /// One rank power (section 3.4). Times in ticks, distances fixed point. A kind uses its own fields;
        /// the others are 0, null or []. Spawned and scout units start from the faction's start structure
        /// (`anchor`); scout and air cover units are helicopters that no structure trains (summoned).
        private static RawPower ValidatePower(JsonValue value, string path, string factionId, int faction, UnitTypeDef[] local, string[] typeIds, TypeNames names, int anchor)
        {
            JsonValue raw = ExpectRecord(value, path, POWER_KEYS);
            string id = ExpectName(raw.Get("id"), path + ".id");
            if (!id.StartsWith(factionId + "_", StringComparison.Ordinal)) throw Fail(path + ".id", "expected an id that starts with \"" + factionId + "_\"");
            int kind = ExpectNameIndex(raw.Get("kind"), path + ".kind", POWER_KIND_NAMES);
            string kindName = POWER_KIND_NAMES[kind];
            string[] fields = POWER_KIND_FIELDS[kind];
            bool Uses(string field) => Array.IndexOf(fields, field) >= 0;
            int aim = ExpectNameIndex(raw.Get("aim"), path + ".aim", POWER_AIM_NAMES);
            string aimName = POWER_AIM_NAMES[aim];
            if (Array.IndexOf(POWER_KIND_AIMS[kind], aimName) < 0) throw Fail(path + ".aim", "a " + kindName + " power aims at " + string.Join(" or ", POWER_KIND_AIMS[kind]));
            int stat = Uses("stat") ? ExpectNameIndex(raw.Get("stat"), path + ".stat", BOOST_STAT_NAMES) : ExpectNullValue(raw.Get("stat"), path + ".stat");
            bool fixedPoint = kindName == "boost" && BOOST_STAT_NAMES[stat] == "reach";
            bool damage = Uses("damage");
            JsonValue rawUnits = raw.Get("units");
            if (rawUnits == null || rawUnits.kind != JsonKind.Array) throw Fail(path + ".units", "expected an array");
            int[] units = new int[rawUnits.items.Count];
            for (int k = 0; k < units.Length; k++)
            {
                int t = ExpectNameIndex(rawUnits.items[k], path + ".units[" + k + "]", typeIds);
                if (local[t].structure != null) throw Fail(path + ".units[" + k + "]", typeIds[t] + " is a structure");
                if ((kindName == "scout" || kindName == "air_cover") && (local[t].air == null || local[t].air.jet)) throw Fail(path + ".units[" + k + "]", typeIds[t] + " must be a helicopter");
                units[k] = t;
            }
            if (Uses("units") != (units.Length > 0)) throw Fail(path + ".units", Uses("units") ? "expected at least one unit" : "a " + kindName + " power names no units");
            PowerDef def = new PowerDef
            {
                id = id,
                faction = faction,
                rank = ExpectInteger(raw.Get("rank"), path + ".rank", 1, MAX_RANK_COUNT),
                cooldownTicks = ExpectInteger(raw.Get("cooldownTicks"), path + ".cooldownTicks", 1, MAX_TICKS),
                kind = kind,
                aim = aim,
                stat = Uses("stat") ? stat : 0,
                amount = Uses("amount") ? ExpectInteger(raw.Get("amount"), path + ".amount", 1, fixedPoint ? MAX_DISTANCE : MAX_START_CREDITS) : ExpectZeroValue(raw.Get("amount"), path + ".amount"),
                radius = Uses("radius") ? ExpectInteger(raw.Get("radius"), path + ".radius", 1, MAX_DISTANCE) : ExpectZeroValue(raw.Get("radius"), path + ".radius"),
                durationTicks = Uses("durationTicks") ? ExpectInteger(raw.Get("durationTicks"), path + ".durationTicks", 1, MAX_TICKS) : ExpectZeroValue(raw.Get("durationTicks"), path + ".durationTicks"),
                delayTicks = Uses("delayTicks") ? ExpectInteger(raw.Get("delayTicks"), path + ".delayTicks", 0, MAX_TICKS) : ExpectZeroValue(raw.Get("delayTicks"), path + ".delayTicks"),
                damage = damage ? ExpectInteger(raw.Get("damage"), path + ".damage", 1, MAX_HP) : ExpectZeroValue(raw.Get("damage"), path + ".damage"),
                damageType = damage ? ExpectNameIndex(raw.Get("damageType"), path + ".damageType", names.damageTypes) : ExpectNullValue(raw.Get("damageType"), path + ".damageType"),
                targets = damage ? TargetMask(raw.Get("targets"), path + ".targets", names.armorClasses) : ExpectNullValue(raw.Get("targets"), path + ".targets"),
                units = units,
                count = Uses("count") ? ExpectInteger(raw.Get("count"), path + ".count", 1, MAX_UNITS_CAP) : ExpectZeroValue(raw.Get("count"), path + ".count"),
                anchor = kindName == "spawn" || kindName == "scout" ? anchor : -1,
            };
            return new RawPower { def = def, name = ExpectText(raw.Get("name"), path + ".name"), text = ExpectText(raw.Get("text"), path + ".text") };
        }

        private static int ExpectNullValue(JsonValue value, string path)
        {
            if (!IsNull(value)) throw Fail(path, "this power kind does not use it; expected null");
            return 0;
        }

        private static int ExpectZeroValue(JsonValue value, string path)
        {
            if (value == null || value.kind != JsonKind.Number || !value.isInteger || value.intValue != 0) throw Fail(path, "this power kind does not use it; expected 0");
            return 0;
        }

        /// The units of the faction's scout and air cover powers (local indices): summoned, never trained.
        private static HashSet<int> SummonedTypes(JsonValue value, string path, string[] typeIds)
        {
            HashSet<int> summoned = new HashSet<int>();
            if (value == null || value.kind != JsonKind.Array) return summoned;
            for (int k = 0; k < value.items.Count; k++)
            {
                JsonValue raw = value.items[k];
                if (raw == null || raw.kind != JsonKind.Object) continue;
                JsonValue kind = raw.Get("kind");
                JsonValue units = raw.Get("units");
                if (kind == null || kind.kind != JsonKind.String || (kind.stringValue != "scout" && kind.stringValue != "air_cover") || units == null || units.kind != JsonKind.Array) continue;
                for (int u = 0; u < units.items.Count; u++) summoned.Add(ExpectNameIndex(units.items[u], path + "[" + k + "].units[" + u + "]", typeIds));
            }
            return summoned;
        }

        /// Rank 1 at 0 merit, each next rank higher; at most MAX_RANK_COUNT ranks.
        private static int[] ValidateRanks(JsonValue value)
        {
            JsonValue raw = ExpectRecord(value, "ranks", RANK_KEYS);
            List<JsonValue> merit = ExpectNonEmptyArray(raw.Get("merit"), "ranks.merit");
            if (merit.Count > MAX_RANK_COUNT) throw Fail("ranks.merit", "at most " + MAX_RANK_COUNT + " ranks");
            int[] values = new int[merit.Count];
            for (int k = 0; k < values.Length; k++) values[k] = ExpectInteger(merit[k], "ranks.merit[" + k + "]", k == 0 ? 0 : values[k - 1] + 1, k == 0 ? 0 : MAX_MERIT);
            return values;
        }

        private static SuperweaponTiming ValidateTiming(JsonValue value)
        {
            JsonValue raw = ExpectRecord(value, "superweapons", SUPERWEAPON_TIMING_KEYS);
            return new SuperweaponTiming
            {
                firstTicks = ExpectInteger(raw.Get("firstTicks"), "superweapons.firstTicks", 1, MAX_TICKS),
                rechargeTicks = ExpectInteger(raw.Get("rechargeTicks"), "superweapons.rechargeTicks", 1, MAX_TICKS),
                warningTicks = ExpectInteger(raw.Get("warningTicks"), "superweapons.warningTicks", 1, MAX_TICKS),
            };
        }

        private static FactionData ValidateFaction(JsonValue value, string path, TypeNames names, int offset, int faction, List<string> usedIds,
            List<UnitTypeDef> unitTypes, List<string> typeNames, out int[] localWeight, int upgradeOffset, List<RawUpgrade> allUpgrades, SuperweaponTiming timing,
            int powerOffset, List<RawPower> allPowers)
        {
            JsonValue raw = ExpectRecord(value, path, FACTION_KEYS);
            string id = ExpectName(raw.Get("id"), path + ".id");
            string name = ExpectText(raw.Get("name"), path + ".name");
            bool anyStructureDropOff;
            PowerModel power;
            FactionDef mechanisms = ValidateMechanisms(raw.Get("mechanisms"), path + ".mechanisms", out anyStructureDropOff, out power);
            List<JsonValue> entries = ExpectNonEmptyArray(raw.Get("types"), path + ".types");
            string[] typeIds = new string[entries.Count];
            for (int i = 0; i < entries.Count; i++)
            {
                typeIds[i] = ExpectName(ExpectRecord(entries[i], path + ".types[" + i + "]", TYPE_KEYS).Get("id"), path + ".types[" + i + "].id");
            }
            for (int i = 0; i < typeIds.Length; i++)
            {
                if (!typeIds[i].StartsWith(id + "_", StringComparison.Ordinal))
                {
                    throw Fail(path + ".types[" + i + "].id", "expected an id that starts with \"" + id + "_\", got \"" + typeIds[i] + "\"");
                }
                if (usedIds.Contains(typeIds[i])) throw Fail(path + ".types[" + i + "].id", "duplicate id \"" + typeIds[i] + "\"");
                usedIds.Add(typeIds[i]);
            }
            UnitTypeDef[] local = new UnitTypeDef[entries.Count];
            string[] localNames = new string[entries.Count];
            for (int i = 0; i < entries.Count; i++) local[i] = ValidateType(entries[i], path + ".types[" + i + "]", names, typeIds, faction, anyStructureDropOff, out localNames[i]);
            HashSet<int> summoned = SummonedTypes(raw.Get("powers"), path + ".powers", typeIds);
            CheckFactionReferences(local, path, summoned);
            ApplyPowerModel(power, local, typeIds, path);
            int tech = ExpectNameIndex(raw.Get("tech"), path + ".tech", typeIds);
            if (local[tech].structure == null || local[tech].structure.survival != true || local[tech].structure.produces.Length != 0)
            {
                throw Fail(path + ".tech", typeIds[tech] + " must be a structure that counts for survival and trains nothing");
            }
            List<JsonValue> upgradeEntries = ExpectNonEmptyArray(raw.Get("upgrades"), path + ".upgrades");
            RawUpgrade[] upgrades = new RawUpgrade[upgradeEntries.Count];
            for (int u = 0; u < upgrades.Length; u++) upgrades[u] = ValidateUpgrade(upgradeEntries[u], path + ".upgrades[" + u + "]", id, local, typeIds, names);
            string[] upgradeIds = new string[upgrades.Length];
            for (int u = 0; u < upgrades.Length; u++)
            {
                upgradeIds[u] = upgrades[u].def.id;
                if (usedIds.Contains(upgradeIds[u])) throw Fail(path + ".upgrades[" + u + "].id", "duplicate id \"" + upgradeIds[u] + "\"");
                usedIds.Add(upgradeIds[u]);
            }
            int[] researches = new int[upgrades.Length];
            for (int u = 0; u < upgrades.Length; u++) researches[u] = upgradeOffset + u;
            local[tech].structure.researches = researches;
            int income = ValidateIncome(raw.Get("income"), path + ".income", local, typeIds);
            int superweapon = ValidateSuperweapon(raw.Get("superweapon"), path + ".superweapon", local, typeIds, tech, names, timing);

            JsonValue start = ExpectRecord(raw.Get("start"), path + ".start", FACTION_START_KEYS);
            int startStructure = ExpectNameIndex(start.Get("structure"), path + ".start.structure", typeIds);
            int startHarvester = ExpectNameIndex(start.Get("harvester"), path + ".start.harvester", typeIds);
            StructureDef hq = local[startStructure].structure;
            if (hq == null || !hq.dropOff || !Includes(hq.produces, startHarvester))
            {
                throw Fail(path + ".start.structure", typeIds[startStructure] + " must be a drop-off structure that trains the start harvester");
            }
            if (local[startHarvester].harvester == null) throw Fail(path + ".start.harvester", typeIds[startHarvester] + " is not a harvester");

            List<JsonValue> powerEntries = ExpectNonEmptyArray(raw.Get("powers"), path + ".powers");
            if (powerEntries.Count > MAX_POWER_COUNT) throw Fail(path + ".powers", "at most " + MAX_POWER_COUNT + " powers");
            RawPower[] powers = new RawPower[powerEntries.Count];
            for (int k = 0; k < powers.Length; k++) powers[k] = ValidatePower(powerEntries[k], path + ".powers[" + k + "]", id, faction, local, typeIds, names, startStructure);
            string[] powerIds = new string[powers.Length];
            for (int k = 0; k < powers.Length; k++)
            {
                powerIds[k] = powers[k].def.id;
                if (usedIds.Contains(powerIds[k])) throw Fail(path + ".powers[" + k + "].id", "duplicate id \"" + powerIds[k] + "\"");
                usedIds.Add(powerIds[k]);
            }

            JsonValue ai = ExpectRecord(raw.Get("ai"), path + ".ai", AI_KEYS);
            int[] buildOrder = ExpectIdList(ai.Get("buildOrder"), path + ".ai.buildOrder", typeIds);
            for (int k = 0; k < buildOrder.Length; k++)
            {
                int t = buildOrder[k];
                if (local[t].structure == null || t == startStructure) throw Fail(path + ".ai.buildOrder[" + k + "]", typeIds[t] + " is not a structure to build");
            }
            List<string> armyIds = new List<string>();
            for (int t = 0; t < local.Length; t++)
            {
                if (IsArmyType(local[t]) && !summoned.Contains(t)) armyIds.Add(typeIds[t]);
            }
            JsonValue mix = ExpectRecord(ai.Get("armyMix"), path + ".ai.armyMix", armyIds.ToArray());
            localWeight = new int[local.Length];
            for (int t = 0; t < local.Length; t++)
            {
                localWeight[t] = IsArmyType(local[t]) && !summoned.Contains(t) ? ExpectInteger(mix.Get(typeIds[t]), path + ".ai.armyMix." + typeIds[t], 0, MAX_WEIGHT) : 0;
            }
            int powerSource = IsNull(ai.Get("power")) ? -1 : ExpectNameIndex(ai.Get("power"), path + ".ai.power", typeIds);
            if ((powerSource == -1) != (power.model == "none")) throw Fail(path + ".ai.power", "a faction with a power layer names its power source, and only such a faction");
            if (powerSource != -1 && !((local[powerSource].power ?? 0) > 0 && local[powerSource].build != null))
            {
                throw Fail(path + ".ai.power", typeIds[powerSource] + " does not supply power");
            }
            int defence = IsNull(ai.Get("defence")) ? -1 : ExpectNameIndex(ai.Get("defence"), path + ".ai.defence", typeIds);
            if (defence != -1 && (local[defence].structure == null || local[defence].weapon == null))
            {
                throw Fail(path + ".ai.defence", typeIds[defence] + " is not a structure with a weapon");
            }
            int defenceCount = ExpectInteger(ai.Get("defenceCount"), path + ".ai.defenceCount", defence == -1 ? 0 : 1, defence == -1 ? 0 : MAX_DEFENCES);
            int[] upgradeOrder = ExpectIdList(ai.Get("upgrades"), path + ".ai.upgrades", upgradeIds);
            for (int k = 0; k < upgradeOrder.Length; k++) upgradeOrder[k] += upgradeOffset;
            int incomeCount = ExpectInteger(ai.Get("incomeCount"), path + ".ai.incomeCount", 0, MAX_DEFENCES);
            int[] powerOrder = ExpectIdList(ai.Get("powers"), path + ".ai.powers", powerIds);
            for (int k = 0; k < powerOrder.Length; k++) powerOrder[k] += powerOffset;

            // Shift the local indices to indices of the whole type list.
            int[] types = new int[local.Length];
            for (int t = 0; t < local.Length; t++)
            {
                UnitTypeDef type = local[t];
                if (type.structure != null)
                {
                    for (int k = 0; k < type.structure.produces.Length; k++) type.structure.produces[k] += offset;
                }
                for (int k = 0; k < type.build.requires.Length; k++) type.build.requires[k] += offset;
                types[t] = t + offset;
                unitTypes.Add(type);
                typeNames.Add(localNames[t]);
            }
            for (int k = 0; k < buildOrder.Length; k++) buildOrder[k] += offset;
            foreach (RawUpgrade upgrade in upgrades)
            {
                for (int k = 0; k < upgrade.def.types.Length; k++) upgrade.def.types[k] += offset;
                allUpgrades.Add(upgrade);
            }
            SuperweaponDef sw = local[superweapon].structure.superweapon;
            for (int k = 0; k < sw.units.Length; k++) sw.units[k] += offset;
            for (int k = 0; k < sw.anchors.Length; k++) sw.anchors[k] += offset;
            foreach (RawPower rawPower in powers)
            {
                for (int k = 0; k < rawPower.def.units.Length; k++) rawPower.def.units[k] += offset;
                if (rawPower.def.anchor != -1) rawPower.def.anchor += offset;
                allPowers.Add(rawPower);
            }
            int[] factionPowers = new int[powers.Length];
            for (int k = 0; k < powers.Length; k++) factionPowers[k] = powerOffset + k;
            int[] factionUpgrades = new int[upgrades.Length];
            for (int u = 0; u < upgrades.Length; u++) factionUpgrades[u] = upgradeOffset + u;
            return new FactionData
            {
                id = id,
                name = name,
                mechanisms = mechanisms,
                startStructure = startStructure + offset,
                startHarvester = startHarvester + offset,
                types = types,
                buildOrder = buildOrder,
                powerSource = powerSource == -1 ? -1 : powerSource + offset,
                defence = defence == -1 ? -1 : defence + offset,
                defenceCount = defenceCount,
                tech = tech + offset,
                upgrades = factionUpgrades,
                income = income + offset,
                incomeCount = incomeCount,
                upgradeOrder = upgradeOrder,
                superweapon = superweapon + offset,
                powers = factionPowers,
                powerOrder = powerOrder,
            };
        }

        private static MatchStart ValidateStart(JsonValue value)
        {
            JsonValue start = ExpectRecord(value, "start", START_KEYS);
            int maxUnitsPerPlayer = ExpectInteger(start.Get("maxUnitsPerPlayer"), "start.maxUnitsPerPlayer", 1, MAX_UNITS_CAP);
            return new MatchStart
            {
                credits = ExpectInteger(start.Get("credits"), "start.credits", 0, MAX_START_CREDITS),
                maxUnitsPerPlayer = maxUnitsPerPlayer,
                harvesterCount = ExpectInteger(start.Get("harvesterCount"), "start.harvesterCount", 0, maxUnitsPerPlayer),
            };
        }

        public static MatchData ValidateMatchData(JsonValue raw)
        {
            JsonValue data = ExpectRecord(raw, "root", DATA_KEYS);
            string[] damageTypes = ExpectUniqueNames(data.Get("damageTypes"), "damageTypes");
            string[] armorClasses = ExpectUniqueNames(data.Get("armorClasses"), "armorClasses");
            int[][] armorTable = ValidateArmorTable(data.Get("armorTable"), damageTypes, armorClasses);
            if (!Includes(armorClasses, INFANTRY_CLASS) || !Includes(armorClasses, STRUCTURE_CLASS))
            {
                throw Fail("armorClasses", "expected the classes \"" + INFANTRY_CLASS + "\" and \"" + STRUCTURE_CLASS + "\"");
            }
            MatchStart start = ValidateStart(data.Get("start"));
            SuperweaponTiming superweaponTiming = ValidateTiming(data.Get("superweapons"));
            int[] rankMerit = ValidateRanks(data.Get("ranks"));
            TypeNames names = new TypeNames { damageTypes = damageTypes, armorClasses = armorClasses };
            List<string> usedIds = new List<string>();
            List<string> factionIds = new List<string>();
            List<UnitTypeDef> unitTypes = new List<UnitTypeDef>();
            List<string> typeNames = new List<string>();
            List<RawUpgrade> upgrades = new List<RawUpgrade>();
            List<RawPower> powers = new List<RawPower>();
            List<JsonValue> entries = ExpectNonEmptyArray(data.Get("factions"), "factions");
            FactionData[] factions = new FactionData[entries.Count];
            int[][] localWeights = new int[entries.Count][];
            for (int f = 0; f < entries.Count; f++)
            {
                int firstPower = powers.Count;
                factions[f] = ValidateFaction(entries[f], "factions[" + f + "]", names, unitTypes.Count, f, usedIds, unitTypes, typeNames, out localWeights[f], upgrades.Count, upgrades, superweaponTiming, powers.Count, powers);
                for (int k = firstPower; k < powers.Count; k++)
                {
                    if (powers[k].def.rank > rankMerit.Length) throw Fail("factions[" + f + "].powers[" + (k - firstPower) + "].rank", "there are " + rankMerit.Length + " ranks");
                }
                if (factionIds.Contains(factions[f].id)) throw Fail("factions[" + f + "].id", "duplicate faction id \"" + factions[f].id + "\"");
                factionIds.Add(factions[f].id);
            }
            for (int f = 0; f < factions.Length; f++)
            {
                int[] armyWeight = new int[unitTypes.Count];
                for (int t = 0; t < localWeights[f].Length; t++) armyWeight[factions[f].types[t]] = localWeights[f][t];
                factions[f].armyWeight = armyWeight;
            }
            return new MatchData
            {
                damageTypes = damageTypes,
                armorClasses = armorClasses,
                armorTable = armorTable,
                unitTypes = unitTypes.ToArray(),
                start = start,
                superweaponTiming = superweaponTiming,
                rankMerit = rankMerit,
                factions = factions,
                typeNames = typeNames.ToArray(),
                upgrades = UpgradeField(upgrades),
                upgradeNames = UpgradeTextField(upgrades, false),
                upgradeTexts = UpgradeTextField(upgrades, true),
                powers = PowerField(powers),
                powerNames = PowerTextField(powers, false),
                powerTexts = PowerTextField(powers, true),
            };
        }

        private static PowerDef[] PowerField(List<RawPower> powers)
        {
            PowerDef[] defs = new PowerDef[powers.Count];
            for (int k = 0; k < defs.Length; k++) defs[k] = powers[k].def;
            return defs;
        }

        private static string[] PowerTextField(List<RawPower> powers, bool text)
        {
            string[] values = new string[powers.Count];
            for (int k = 0; k < values.Length; k++) values[k] = text ? powers[k].text : powers[k].name;
            return values;
        }

        private static UpgradeDef[] UpgradeField(List<RawUpgrade> upgrades)
        {
            UpgradeDef[] defs = new UpgradeDef[upgrades.Count];
            for (int u = 0; u < defs.Length; u++) defs[u] = upgrades[u].def;
            return defs;
        }

        private static string[] UpgradeTextField(List<RawUpgrade> upgrades, bool text)
        {
            string[] values = new string[upgrades.Count];
            for (int u = 0; u < values.Length; u++) values[u] = text ? upgrades[u].text : upgrades[u].name;
            return values;
        }

        // Must stay textually AFTER the key arrays and RAW_MATCH_DATA: C# runs static initializers in text order.
        public static readonly MatchData MATCH_DATA = ValidateMatchData(RAW_MATCH_DATA);
        public static readonly UnitTypeDef[] MATCH_UNIT_TYPES = MATCH_DATA.unitTypes;
        public static readonly int[][] MATCH_ARMOR_TABLE = MATCH_DATA.armorTable;
        public static readonly MatchStart MATCH_START = MATCH_DATA.start;
        public static readonly FactionData[] MATCH_FACTIONS = MATCH_DATA.factions;
        public static readonly string[] MATCH_TYPE_NAMES = MATCH_DATA.typeNames;
        public static readonly UpgradeDef[] MATCH_UPGRADES = MATCH_DATA.upgrades;
        public static readonly PowerDef[] MATCH_POWERS = MATCH_DATA.powers;
        /// The faction ids in data order: "usa", "china", "soviet", "iraq".
        public static readonly string[] FACTION_IDS = FactionIds();
        /// The faction of every player when a match names none.
        public const string DEFAULT_FACTION = "usa";

        private static string[] FactionIds()
        {
            string[] ids = new string[MATCH_FACTIONS.Length];
            for (int f = 0; f < ids.Length; f++) ids[f] = MATCH_FACTIONS[f].id;
            return ids;
        }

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

        public static int FactionIndex(string id)
        {
            int index = IndexOf(FACTION_IDS, id);
            if (index < 0) throw new SimException("unknown faction id \"" + id + "\"; expected one of " + string.Join(", ", FACTION_IDS));
            return index;
        }
    }

    /// Match constants: the same for every faction (section 4).
    public sealed class MatchStart
    {
        public int credits;
        public int maxUnitsPerPlayer;
        public int harvesterCount; // start harvesters of the player's faction next to its start structure
    }

    /// One faction, validated. Type fields are type indices of MatchData.unitTypes. Callers only read it.
    public sealed class FactionData
    {
        public string id;
        public string name;
        public FactionDef mechanisms;
        public int startStructure;
        public int startHarvester;
        /// The faction's types, ascending.
        public int[] types;
        /// The computer player's plan: structures to build in order, and a training weight per type index (0 = never).
        public int[] buildOrder;
        public int[] armyWeight;
        /// What the computer player adds for power (section 3.8, rule 4): a structure or a unit with supply; -1 without a power layer.
        public int powerSource;
        /// The defence it builds once its build order is complete, and how many; -1 and 0 for none.
        public int defence;
        public int defenceCount;
        /// The tech building, which researches every upgrade of the faction (section 3.3).
        public int tech;
        /// The faction's upgrades, as indices of MatchData.upgrades, in file order.
        public int[] upgrades;
        /// The income building (section 3.10); the computer player builds up to incomeCount of them.
        public int income;
        public int incomeCount;
        /// The upgrades the computer player researches, in order (indices of MatchData.upgrades).
        public int[] upgradeOrder;
        /// The superweapon structure (section 3.6); the computer player builds it after its income buildings.
        public int superweapon;
        /// The faction's rank powers (section 3.4), as indices of MatchData.powers, in file order.
        public int[] powers;
        /// The powers the computer player buys, in order (indices of MatchData.powers).
        public int[] powerOrder;
    }

    /// The charge and warning of every superweapon, in ticks (section 3.6).
    public sealed class SuperweaponTiming
    {
        public int firstTicks;
        public int rechargeTicks;
        public int warningTicks;
    }

    /// TS: MatchData = UnitData & { start, factions, typeNames }. Its own sealed class with the fields of UnitData
    /// (conventions section 10.8); it does not inherit.
    public sealed class MatchData
    {
        public string[] damageTypes;
        public string[] armorClasses;
        public int[][] armorTable; // [damageType][armorClass] -> percent
        public UnitTypeDef[] unitTypes;
        public MatchStart start;
        public SuperweaponTiming superweaponTiming;
        /// Merit needed per rank, rank 1 first (section 3.4).
        public int[] rankMerit;
        public FactionData[] factions;
        /// The name shown for each type, by type index.
        public string[] typeNames;
        /// Every faction's upgrades, faction by faction, and the name and exact effect text of each.
        public UpgradeDef[] upgrades;
        public string[] upgradeNames;
        public string[] upgradeTexts;
        /// Every faction's rank powers, faction by faction, and the name and effect text of each.
        public PowerDef[] powers;
        public string[] powerNames;
        public string[] powerTexts;
    }

    /// TS: type Names (not exported).
    internal sealed class TypeNames
    {
        public string[] damageTypes;
        public string[] armorClasses;
    }
}
