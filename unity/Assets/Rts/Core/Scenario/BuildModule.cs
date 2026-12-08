// Port of src/scenario/build.ts (docs/unity/port-conventions.md).
// Two-army scenario builder. Pure data: it needs no simulation code at run time,
// so it can be built and inspected without a world.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using static Rts.Data.IndexModule;
using static Rts.Scenarios.MapModule;

namespace Rts.Scenarios
{
    public static class BuildModule
    {
        private const int DEFAULT_MAP_SIZE = 256;
        private const long MAX_SEED = 0xffffffff; // long: does not fit an int
        private const int GROUPS_PER_ARMY = 3;
        private const int MAX_UNITS_PER_SIDE = 4096; // two armies fill the simulation's default capacity of 8192 entities
        private const int MIN_START_AREA_TILES = 12; // wide enough for three distinct goal tiles
        private const int UNIT_SPACING = TILE + (TILE >> 1);
        private static readonly int[] PLAYER_TEAMS = { 0, 1 };
        // TS checks Object.keys(options) against this list; a C# class carries no other keys. Kept for parity.
        private static readonly string[] OPTION_KEYS = { "seed", "unitsPerSide", "mapSize" };

        // Repeating army composition: 4 rifles, 2 rocket infantry, 2 scouts, 2 tanks per 10 units.
        // TS: [...names].map(unitTypeIndex): the same calls in the same order.
        private static readonly int[] ARMY_MIX =
        {
            UnitTypeIndex("infantry_rifle"),
            UnitTypeIndex("infantry_rifle"),
            UnitTypeIndex("infantry_rocket"),
            UnitTypeIndex("vehicle_scout"),
            UnitTypeIndex("vehicle_tank"),
            UnitTypeIndex("infantry_rifle"),
            UnitTypeIndex("infantry_rifle"),
            UnitTypeIndex("infantry_rocket"),
            UnitTypeIndex("vehicle_scout"),
            UnitTypeIndex("vehicle_tank"),
        };

        public static Scenario BuildScenario(ScenarioOptions options)
        {
            ScenarioOptions validated = ValidateOptions(options);
            long seed = validated.seed;
            int unitsPerSide = validated.unitsPerSide;
            int mapSize = validated.mapSize.Value; // ValidateOptions fills the default
            int columns = GridColumns(unitsPerSide);
            int armyTiles = CeilDiv(columns * UNIT_SPACING, TILE);
            GeneratedMap generated = GenerateMap(seed, mapSize, Max(MIN_START_AREA_TILES, armyTiles));
            MapData map = generated.map;
            TileRect[] startAreas = generated.startAreas;

            int mapExtent = mapSize * TILE;
            Func<Point, Point> mirror = point => new Point { x = mapExtent - point.x, y = mapExtent - point.y };
            Point[] armyPositions = FormationPositions(startAreas[0], unitsPerSide, columns);
            Point[] goals = GoalPoints(startAreas[1]);

            List<ScenarioSpawn> spawns = new List<ScenarioSpawn>();
            List<Command> commands = new List<Command>();
            // TS: for (const player of PLAYER_TEAMS.keys())
            for (int player = 0; player < PLAYER_TEAMS.Length; player++)
            {
                // Player 1 is the point mirror of player 0, like the map.
                Func<Point, Point> place = player == 0 ? (Func<Point, Point>)(point => point) : mirror;
                int firstIndex = spawns.Count;
                for (int i = 0; i < armyPositions.Length; i++)
                {
                    Point position = place(armyPositions[i]);
                    spawns.Add(new ScenarioSpawn { typeIndex = ARMY_MIX[i % ARMY_MIX.Length], owner = player, x = position.x, y = position.y });
                }
                for (int group = 0; group < goals.Length; group++)
                {
                    Point goal = place(goals[group]);
                    // TS: groupMembers(group, unitsPerSide).map((i) => firstIndex + i)
                    int[] members = GroupMembers(group, unitsPerSide);
                    int[] units = new int[members.Length];
                    for (int k = 0; k < members.Length; k++) units[k] = firstIndex + members[k];
                    commands.Add(new Command { tick = 0, player = player, seq = group, type = "attackMove", units = units, x = goal.x, y = goal.y });
                }
            }

            // unitTypes and armorTable are shared by reference, as in the TS; playerTeams is a copy ([...PLAYER_TEAMS]).
            SimConfig config = new SimConfig { seed = seed, map = map, unitTypes = UNIT_TYPES, armorTable = ARMOR_TABLE, playerTeams = Copy(PLAYER_TEAMS) };
            return new Scenario { config = config, spawns = spawns, commands = commands };
        }

        /// TS: returns Required<ScenarioOptions>; C#: a new ScenarioOptions whose mapSize is set.
        private static ScenarioOptions ValidateOptions(ScenarioOptions options)
        {
            // TS: an unknown key of Object.keys(options) (not in OPTION_KEYS) throws. Impossible for a C# class.
            long seed = options.seed;
            int unitsPerSide = options.unitsPerSide;
            int mapSize = options.mapSize ?? DEFAULT_MAP_SIZE; // TS: the default applies on undefined only
            // TS: Number.isInteger is always true for a long or an int (conventions 5).
            if (seed < 0 || seed > MAX_SEED)
            {
                throw new SimException("scenario seed must be an unsigned 32-bit integer, got " + seed);
            }
            if (unitsPerSide < GROUPS_PER_ARMY || unitsPerSide > MAX_UNITS_PER_SIDE)
            {
                throw new SimException(
                    "unitsPerSide must be an integer in [" + GROUPS_PER_ARMY + ", " + MAX_UNITS_PER_SIDE + "], got " + unitsPerSide);
            }
            // generateMap checks the map size itself.
            return new ScenarioOptions { seed = seed, unitsPerSide = unitsPerSide, mapSize = mapSize };
        }

        private static int CeilDiv(int numerator, int denominator)
        {
            // Math.floor(a / b) = a / b: both sides are never negative.
            return (numerator + denominator - 1) / denominator;
        }

        // Smallest column count that makes a square-ish block.
        private static int GridColumns(int count)
        {
            int columns = 1;
            while (columns * columns < count) columns++;
            return columns;
        }

        // Row-major block from the area's top-left corner, one unit per spacing cell,
        // each unit at the cell center.
        private static Point[] FormationPositions(TileRect area, int count, int columns)
        {
            int originX = area.x * TILE + (UNIT_SPACING >> 1);
            int originY = area.y * TILE + (UNIT_SPACING >> 1);
            Point[] positions = new Point[count];
            for (int i = 0; i < count; i++)
            {
                // Math.floor(i / columns) = i / columns: i >= 0, columns >= 1.
                positions[i] = new Point { x = originX + (i % columns) * UNIT_SPACING, y = originY + (i / columns) * UNIT_SPACING };
            }
            return positions;
        }

        // Tile centers spread along the area's anti-diagonal, across the line of approach.
        private static Point[] GoalPoints(TileRect area)
        {
            int centerX = area.x + (area.width >> 1);
            int centerY = area.y + (area.height >> 1);
            int step = area.width / GROUPS_PER_ARMY; // Math.floor: width is never negative
            Point[] goals = new Point[GROUPS_PER_ARMY];
            for (int group = 0; group < GROUPS_PER_ARMY; group++)
            {
                int offset = (group - (GROUPS_PER_ARMY >> 1)) * step;
                goals[group] = new Point
                {
                    x = (centerX + offset) * TILE + (TILE >> 1),
                    y = (centerY - offset) * TILE + (TILE >> 1),
                };
            }
            return goals;
        }

        // Contiguous, near-equal slices of the army in spawn order (bands of rows in the block).
        private static int[] GroupMembers(int group, int count)
        {
            // Math.floor(a / b) = a / b: both sides are never negative.
            int start = (group * count) / GROUPS_PER_ARMY;
            int end = ((group + 1) * count) / GROUPS_PER_ARMY;
            int[] members = new int[end - start];
            for (int i = 0; i < members.Length; i++) members[i] = start + i;
            return members;
        }
    }

    public sealed class ScenarioOptions
    {
        public long seed; // unsigned 32-bit, checked in [0, 0xffffffff] (conventions 10.2)
        public int unitsPerSide; // 250 gives 500 units in total
        public int? mapSize; // tiles per side, default 256
    }

    public sealed class ScenarioSpawn
    {
        public int typeIndex;
        public int owner;
        public int x;
        public int y;
    }

    public sealed class Scenario
    {
        public SimConfig config;
        public List<ScenarioSpawn> spawns;
        // Command.units holds entity indices. In a fresh world the n-th spawn gets
        // index n; startScenario checks this.
        public List<Command> commands;
    }

    // TS: type Point (not exported).
    internal sealed class Point
    {
        public int x;
        public int y;
    }
}
