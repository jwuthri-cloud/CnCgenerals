// Port of src/ai/powers.ts (docs/unity/port-conventions.md).
// Rank powers of the computer player (milestone-1 section 3.4). It buys the powers of its plan in
// order as command points come, and uses each one when it is ready and worth it. Aimed powers pick
// their point by a grid search over what the player knows (units it sees now, structures it sees
// or remembers, section 3.8 rule 1); a point the player does not know is never chosen.
using System;
using System.Collections.Generic;
using static Rts.Sim.ConstantsModule;
using Rts.Sim;

namespace Rts.Ai
{
    /// What the brain tells the power rules about this think (TS: PowerContext).
    public sealed class PowerContext
    {
        public WorldState world;
        public int player;
        public int[] order;
        public WorldScan scan;
        public bool attacking;
        /// Centre of the enemy start, the scout's goal.
        public int enemyX;
        public int enemyY;
    }

    public static class PowersModule
    {
        // The grid of the search: candidate points are the centres of the cells that hold a known enemy.
        // An odd number of tiles, so a cell's centre is a tile's centre, never a tile boundary.
        private const int GRID_CELL = 3 * FP_ONE;
        // Least worth (summed cost of what a point reaches) for each aimed power to be used.
        private const int STRIKE_MIN_SCORE = 900;
        private const int JAM_MIN_SCORE = 1500;
        private const int AIR_COVER_MIN_SCORE = 1200;
        // A jam or smoke helps a fight: an own combat unit must be within this distance of the point beyond the radius.
        private const int FIGHT_REACH = 4 * FP_ONE;
        // A heal is worth it once the own units in reach miss this many hit points together.
        private const int HEAL_MIN_MISSING = 600;
        // Production boost: worth it with this many entries in the queues.
        private const int RUSH_MIN_QUEUED = 3;
        // Harvest boost: worth it with this many harvesters.
        private const int DOUBLE_SHIFT_MIN_HARVESTERS = 3;
        // Field Promotion waits for this many promotable units.
        private const int PROMOTE_MIN_UNITS = 3;
        private const int MAX_LEVEL = 3;

        private static readonly int[] NO_UNITS = new int[0];

        /// A cast's point and units (TS: type Cast).
        private sealed class Cast
        {
            public int x;
            public int y;
            public int[] units;
        }

        /// One think: buy the next power of the order, then use every owned power that is ready and worth it, in power order.
        /// `emit` receives each command without its seq (the brain numbers it).
        public static void UsePowers(PowerContext context, Action<Command> emit)
        {
            WorldState world = context.world;
            int player = context.player;
            PowerDef[] powers = world.config.powers;
            if (powers == null || powers.Length == 0) return;
            int tick = world.tick;
            if (Sim.PowersModule.CommandPoints(world, player) > 0)
            {
                foreach (int power in context.order)
                {
                    if (Sim.PowersModule.OwnsPower(world, player, power)) continue;
                    if (Sim.PowersModule.BuyRefusal(world, player, power) == null) emit(new Command { tick = tick, player = player, type = "buyPower", power = power });
                    break;
                }
            }
            for (int power = 0; power < powers.Length; power++)
            {
                if (!Sim.PowersModule.OwnsPower(world, player, power) || Sim.PowersModule.PowerCooldown(world, player, power) > 0) continue;
                Cast cast = PlanCast(context, power, powers[power]);
                if (cast == null) continue;
                if (Sim.PowersModule.CastRefusal(world, player, power, cast.x, cast.y, cast.units) != null) continue;
                emit(new Command { tick = tick, player = player, type = "cast", power = power, x = cast.x, y = cast.y, units = cast.units });
            }
        }

        /// Where and on what to use the power now, or null when it is not worth it.
        private static Cast PlanCast(PowerContext context, int power, PowerDef def)
        {
            WorldScan scan = context.scan;
            switch (def.kind)
            {
                case POWER_STRIKE:
                    return BestEnemyPoint(context, power, def.radius, STRIKE_MIN_SCORE, false);
                case POWER_JAM:
                    return BestEnemyPoint(context, power, def.radius, JAM_MIN_SCORE, true);
                case POWER_AIR_COVER:
                    return BestEnemyPoint(context, power, FIGHT_REACH, AIR_COVER_MIN_SCORE, false);
                case POWER_SCOUT:
                    return new Cast { x = context.enemyX, y = context.enemyY, units = NO_UNITS };
                case POWER_SMOKE:
                    return context.attacking && scan.enemyCombatCount > 0 && scan.combatCount > 0 ? ArmyPoint(context, power) : null;
                case POWER_HEAL:
                    return HealPoint(context, power, def.radius);
                case POWER_PROMOTE:
                    return Promotion(context, def.count);
                case POWER_BOOST:
                    return BoostWorthIt(context, def.stat) ? new Cast { x = 0, y = 0, units = NO_UNITS } : null;
                default:
                    // Credits and spawns are worth it whenever they are ready.
                    return new Cast { x = 0, y = 0, units = NO_UNITS };
            }
        }

        private static bool BoostWorthIt(PowerContext context, int stat)
        {
            WorldScan scan = context.scan;
            if (stat == BOOST_SPEED || stat == BOOST_RAID) return context.attacking;
            if (stat == BOOST_REACH) return scan.enemyCombatCount > 0 && scan.combatCount > 0;
            if (stat == BOOST_PRODUCTION) return scan.queued >= RUSH_MIN_QUEUED;
            if (stat == BOOST_HARVEST) return scan.harvesters >= DOUBLE_SHIFT_MIN_HARVESTERS;
            return true; // survey
        }

        /// The known enemies (TS: the anonymous { x, y, cost, edge } of knownEnemies).
        private sealed class Known
        {
            public List<int> x = new List<int>();
            public List<int> y = new List<int>();
            public List<int> cost = new List<int>();
            public List<int> edge = new List<int>();
        }

        /// The known enemies: units seen now, structures seen now or remembered (where last seen); with `armedOnly` only those with a weapon.
        private static Known KnownEnemies(PowerContext context, bool armedOnly)
        {
            WorldState world = context.world;
            int player = context.player;
            UnitTypeDef[] types = world.config.unitTypes;
            int[] teams = world.config.playerTeams;
            Known output = new Known();
            for (int i = 0; i < world.highWater; i++)
            {
                if (world.alive[i] != 1 || teams[world.owner[i]] == teams[player]) continue;
                UnitTypeDef type = types[world.typeIndex[i]];
                if (type.structure != null || (armedOnly && type.weapon == null) || !VisionModule.SeesEntity(world, player, i)) continue;
                output.x.Add(world.x[i]);
                output.y.Add(world.y[i]);
                output.cost.Add(type.build != null ? type.build.cost : 0);
                output.edge.Add(0);
            }
            foreach (StructureMemory m in context.scan.enemyStructures)
            {
                UnitTypeDef type = types[m.typeIndex];
                if (armedOnly && type.weapon == null) continue;
                output.x.Add(m.x);
                output.y.Add(m.y);
                output.cost.Add(type.build != null ? type.build.cost : 0);
                output.edge.Add(type.radius);
            }
            return output;
        }

        /// The grid search: each cell of GRID_CELL that holds a known enemy gives its centre as a candidate (cells
        /// from the near corner on the near half of the map, from the far corner on the far half);
        /// a candidate scores the summed cost of the known enemies within `radius` of it (to a structure's
        /// edge). The best candidate that the player may target (CastRefusal) and that reaches minScore
        /// wins; ties go to the first. With `nearFight`, an own combat unit must be near the point.
        private static Cast BestEnemyPoint(PowerContext context, int power, int radius, int minScore, bool nearFight)
        {
            WorldState world = context.world;
            int player = context.player;
            Known known = KnownEnemies(context, power >= 0 && world.config.powers[power].kind == POWER_JAM);
            int width = world.config.map.width << FP_SHIFT;
            int height = world.config.map.height << FP_SHIFT;
            // The cells are laid from the near corner on the near half and from the far corner on the far half,
            // so the half turn of what the player knows gives the half turn of the candidates.
            List<int> triedX = new List<int>();
            List<int> triedY = new List<int>();
            int bestX = 0;
            int bestY = 0;
            long bestScore = 0;
            for (int k = 0; k < known.x.Count; k++)
            {
                bool far = SymmetryModule.IsFarPoint(known.x[k], known.y[k], world.config.map.width, world.config.map.height);
                int cx = far ? width - CellCentre(width - known.x[k], width) : CellCentre(known.x[k], width);
                int cy = far ? height - CellCentre(height - known.y[k], height) : CellCentre(known.y[k], height);
                bool seen = false;
                for (int t = 0; t < triedX.Count && !seen; t++) seen = triedX[t] == cx && triedY[t] == cy;
                if (seen) continue;
                triedX.Add(cx);
                triedY.Add(cy);
                long score = 0;
                for (int e = 0; e < known.x.Count; e++)
                {
                    long r = (long)radius + known.edge[e];
                    long dx = known.x[e] - cx;
                    long dy = known.y[e] - cy;
                    if (dx * dx + dy * dy <= r * r) score += known.cost[e];
                }
                if (score < minScore || score <= bestScore) continue;
                if (nearFight && !OwnCombatNear(context, cx, cy, radius + FIGHT_REACH)) continue;
                if (Sim.PowersModule.CastRefusal(world, player, power, cx, cy, NO_UNITS) != null) continue;
                bestX = cx;
                bestY = cy;
                bestScore = score;
            }
            return bestScore == 0 ? null : new Cast { x = bestX, y = bestY, units = NO_UNITS };
        }

        /// The centre of the GRID_CELL cell that holds coordinate p, kept inside an axis of `length`.
        private static int CellCentre(int p, int length)
        {
            return Js.Min(length - 1, (p / GRID_CELL) * GRID_CELL + (GRID_CELL >> 1));
        }

        private static bool OwnCombatNear(PowerContext context, int x, int y, int reach)
        {
            WorldState world = context.world;
            WorldScan scan = context.scan;
            for (int k = 0; k < scan.combatCount; k++)
            {
                int i = scan.combat[k];
                long dx = world.x[i] - x;
                long dy = world.y[i] - y;
                if (dx * dx + dy * dy <= (long)reach * reach) return true;
            }
            return false;
        }

        /// The mean position of the own combat units (as the brain's staging mean), when the player may aim there.
        private static Cast ArmyPoint(PowerContext context, int power)
        {
            WorldState world = context.world;
            WorldScan scan = context.scan;
            // Rounded toward the map centre, so the half turn of an army gives the half turn of its point.
            long cx = (world.config.map.width * FP_ONE) >> 1;
            long cy = (world.config.map.height * FP_ONE) >> 1;
            int x = (int)(cx + (scan.armySumX - scan.combatCount * cx) / scan.combatCount);
            int y = (int)(cy + (scan.armySumY - scan.combatCount * cy) / scan.combatCount);
            return Sim.PowersModule.CastRefusal(world, context.player, power, x, y, NO_UNITS) == null ? new Cast { x = x, y = y, units = NO_UNITS } : null;
        }

        /// The own damaged combat unit around which the own units within the radius miss the most hit points (at least HEAL_MIN_MISSING).
        private static Cast HealPoint(PowerContext context, int power, int radius)
        {
            WorldState world = context.world;
            WorldScan scan = context.scan;
            int best = -1;
            long bestMissing = HEAL_MIN_MISSING - 1;
            for (int k = 0; k < scan.combatCount; k++)
            {
                int c = scan.combat[k];
                if (world.hp[c] >= UpgradesModule.EntityMaxHp(world, c)) continue;
                long missing = 0;
                for (int m = 0; m < scan.combatCount; m++)
                {
                    int i = scan.combat[m];
                    long dx = world.x[i] - world.x[c];
                    long dy = world.y[i] - world.y[c];
                    if (dx * dx + dy * dy <= (long)radius * radius) missing += UpgradesModule.EntityMaxHp(world, i) - world.hp[i];
                }
                if (missing > bestMissing && Sim.PowersModule.CastRefusal(world, context.player, power, world.x[c], world.y[c], NO_UNITS) == null)
                {
                    best = c;
                    bestMissing = missing;
                }
            }
            return best == -1 ? null : new Cast { x = world.x[best], y = world.y[best], units = NO_UNITS };
        }

        /// The `count` most costly own combat units below the top level (ties to the lower index), once there are PROMOTE_MIN_UNITS.
        private static Cast Promotion(PowerContext context, int count)
        {
            WorldState world = context.world;
            WorldScan scan = context.scan;
            UnitTypeDef[] types = world.config.unitTypes;
            List<int> units = new List<int>();
            for (int k = 0; k < scan.combatCount; k++)
            {
                int i = scan.combat[k];
                if (UpgradesModule.EntityLevel(world, i) < MAX_LEVEL && types[world.typeIndex[i]].weapon != null) units.Add(i);
            }
            if (units.Count < PROMOTE_MIN_UNITS) return null;
            int Cost(int i) => types[world.typeIndex[i]].build != null ? types[world.typeIndex[i]].build.cost : 0;
            units.Sort((a, b) => Cost(b) != Cost(a) ? Cost(b) - Cost(a) : a - b);
            return new Cast { x = 0, y = 0, units = units.GetRange(0, Js.Min(count, units.Count)).ToArray() };
        }
    }
}
