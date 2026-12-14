// Port of src/sim/powers.ts (docs/unity/port-conventions.md).
// Player rank and rank powers (milestone-1 section 3.4). A player earns merit, the cost of every
// enemy entity its forces destroy; merit gives ranks and each rank above the first one command
// point; a point buys one power of the player's faction, ready at once. A power's cooldown belongs
// to the player. Tick step 9, after the superweapons: strikes land, heals pulse, areas end and
// summoned units leave. The boosts live in the bonus channel (UpgradesModule.BoostOf).
using System;
using System.Collections.Generic;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.IntmathModule;
using static Rts.Sim.OrdersModule;
using static Rts.Sim.ProductionModule;
using static Rts.Sim.StructuresModule;
using static Rts.Sim.SymmetryModule;
using static Rts.Sim.TargetingModule;
using static Rts.Sim.UpgradesModule;
using static Rts.Sim.VeterancyModule;
using static Rts.Sim.VisionModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class PowersModule
    {
        /// Offsets of summoned units around their point, in SUMMON_SPACING steps; the k-th unit takes entry k modulo the list.
        private static readonly int[] SUMMON_OFFSETS = { 1, 0, -1, 0, 0, 1, 0, -1, 1, 1, -1, -1, 1, -1, -1, 1 };

        private static PowerDef PowerOf(WorldState state, int power)
        {
            return state.config.powers[power];
        }

        private static int Slot(WorldState state, int player, int power)
        {
            return player * state.powerCount + power;
        }

        private static bool IsEnemy(WorldState state, int a, int b)
        {
            return state.config.playerTeams[a] != state.config.playerTeams[b];
        }

        // ---- Rank ----

        /// The player's rank, 1 up: the highest rank whose merit threshold it has reached.
        public static int RankOf(WorldState state, int player)
        {
            int[] thresholds = state.rankMerit;
            int rank = 1;
            while (rank < thresholds.Length && state.merit[player] >= thresholds[rank]) rank += 1;
            return rank;
        }

        /// Command points not yet spent: one per rank above 1, less one per power bought.
        public static int PointsOf(WorldState state, int player)
        {
            int bought = 0;
            for (int k = 0; k < state.powerCount; k++) bought += state.powerOwned[Slot(state, player, k)];
            return RankOf(state, player) - 1 - bought;
        }

        /// Merit for destroying `victim`: its cost; nothing while it is under construction (as for XP).
        private static int MeritOf(WorldState state, int victim)
        {
            return state.constructionLeft[victim] > 0 ? 0 : state.types.buildCost[state.typeIndex[victim]];
        }

        private static void AddMerit(WorldState state, int player, int amount)
        {
            state.merit[player] = (int)Js.Min((long)INT32_MAX, (long)state.merit[player] + amount);
        }

        /// Death step: the owner of the entity that dealt the killing hit earns merit when it is an enemy of the victim's owner.
        public static void AwardMerit(WorldState state, int victim)
        {
            int killer = state.killer[victim];
            if (killer == NO_ENTITY || !IsEnemy(state, state.owner[killer], state.owner[victim])) return;
            AddMerit(state, state.owner[killer], MeritOf(state, victim));
        }

        /// A summoned unit whose time is up leaves the field: it dies without giving anything to anyone.
        public static bool IsLeaving(WorldState state, int i)
        {
            return state.leaveTick[i] != 0 && state.tick >= state.leaveTick[i];
        }

        // ---- Buy ----

        /// The first failed check of a buyPower command, or null.
        public static string BuyCheck(WorldState state, int player, int power)
        {
            if (state.defeated[player] == 1) return "defeated";
            PowerDef def = PowerOf(state, power);
            if (def.faction != state.playerFactionIndex[player]) return "faction";
            if (state.powerOwned[Slot(state, player, power)] == 1) return "owned";
            if (RankOf(state, player) < def.rank) return "rank";
            if (PointsOf(state, player) <= 0) return "points";
            return null;
        }

        /// Runs a buyPower command: the power is the player's, ready at once. A failed check counts in `rejected`.
        public static void ExecuteBuy(WorldState state, Command command)
        {
            if (BuyCheck(state, command.player, command.power) != null)
            {
                state.rejected[command.player] += 1;
                return;
            }
            state.powerOwned[Slot(state, command.player, command.power)] = 1;
            state.powerReady[Slot(state, command.player, command.power)] = state.tick;
        }

        // ---- Cast ----

        /// The point is one the player knows (section 3.4): its tile is seen now, or it lies on a remembered enemy structure.
        public static bool KnowsPoint(WorldState state, int player, int x, int y)
        {
            int tile = TileOf(state, x, y);
            if (TileSeenNow(state, player, tile)) return true;
            // The tile of the point lies in the footprint (TileOf settles a point on a tile boundary the same way on both halves of the map).
            int width = state.map.width;
            int tileX = tile % width;
            int tileY = tile / width;
            foreach (StructureMemory memory in state.memory[player])
            {
                int footprint = state.types.footprint[memory.typeIndex];
                int left = (memory.x - state.types.edgeRadius[memory.typeIndex]) >> FP_SHIFT;
                int top = (memory.y - state.types.edgeRadius[memory.typeIndex]) >> FP_SHIFT;
                if (tileX >= left && tileX < left + footprint && tileY >= top && tileY < top + footprint) return true;
            }
            return false;
        }

        /// The player's first complete structure of type `type` (lowest index), or NO_ENTITY.
        private static int AnchorOf(WorldState state, int player, int type)
        {
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.owner[i] == player && state.typeIndex[i] == type && IsCompleteStructure(state, i)) return i;
            }
            return NO_ENTITY;
        }

        /// An own live armed unit below the top level: Field Promotion can raise it.
        private static bool IsPromotable(WorldState state, int player, int i)
        {
            return IsCommandable(state, i, player) && IsLiveArmedUnit(state, i) && LevelOf(state, i) < VETERANCY_MAX_LEVEL && state.types.buildCost[state.typeIndex[i]] > 0;
        }

        /// The first failed check of a cast command, or null.
        public static string CastCheck(WorldState state, int player, int power, int x, int y, int[] units)
        {
            if (state.defeated[player] == 1) return "defeated";
            int k = Slot(state, player, power);
            if (state.powerOwned[k] != 1) return "not-owned";
            if (state.tick < state.powerReady[k]) return "cooldown";
            PowerDef def = PowerOf(state, power);
            if ((def.kind == POWER_SPAWN || def.kind == POWER_SCOUT) && AnchorOf(state, player, def.anchor) == NO_ENTITY) return "headquarters";
            if (def.aim == POWER_AIM_KNOWN && !KnowsPoint(state, player, x, y)) return "target";
            if (def.aim == POWER_AIM_UNITS)
            {
                bool any = false;
                foreach (int i in units) any = any || IsPromotable(state, player, i);
                if (!any) return "units";
            }
            return null;
        }

        /// Runs a cast command: the cooldown starts, then the effect. A failed check counts in `rejected`.
        public static void ExecuteCast(WorldState state, Command command)
        {
            int player = command.player;
            int power = command.power;
            int x = command.x;
            int y = command.y;
            int[] units = command.units;
            if (CastCheck(state, player, power, x, y, units) != null)
            {
                state.rejected[player] += 1;
                return;
            }
            PowerDef def = PowerOf(state, power);
            state.powerReady[Slot(state, player, power)] = state.tick + def.cooldownTicks;
            int tick = state.tick;
            switch (def.kind)
            {
                case POWER_CREDITS:
                    state.credits[player] = (int)Js.Min((long)INT32_MAX, (long)state.credits[player] + def.amount);
                    break;
                case POWER_STRIKE:
                    AddZone(state, player, power, x, y, tick + def.delayTicks, tick + def.delayTicks);
                    break;
                case POWER_BOOST:
                {
                    int b = player * BOOST_STATS + def.stat;
                    state.boostUntil[b] = tick + def.durationTicks;
                    state.boostAmount[b] = def.amount;
                    break;
                }
                case POWER_SPAWN:
                    SpawnAtAnchor(state, player, def);
                    break;
                case POWER_SCOUT:
                    Scout(state, player, def, x, y);
                    break;
                case POWER_AIR_COVER:
                    AirCover(state, player, def, x, y);
                    break;
                case POWER_JAM:
                    Jam(state, player, def, x, y);
                    AddZone(state, player, power, x, y, tick + def.durationTicks, tick + def.durationTicks);
                    break;
                case POWER_PROMOTE:
                    Promote(state, player, def, units);
                    break;
                case POWER_SMOKE:
                    AddZone(state, player, power, x, y, tick + def.durationTicks, tick + def.durationTicks);
                    break;
                case POWER_HEAL:
                    AddZone(state, player, power, x, y, tick + def.durationTicks, tick + HEAL_PULSE_TICKS);
                    break;
                default:
                    throw new SimException("executeCast: unknown power kind " + def.kind);
            }
        }

        private static void AddZone(WorldState state, int player, int power, int x, int y, int endTick, int nextTick)
        {
            state.zones.Add(new Zone { player = player, power = power, x = x, y = y, startTick = state.tick, endTick = endTick, nextTick = nextTick });
        }

        /// A new entity of `type` for the player at (x, y) when the player is under its unit cap and the world has room; else NO_ENTITY.
        private static int Summon(WorldState state, int player, int type, int x, int y)
        {
            int? cap = state.config.maxUnitsPerPlayer;
            if (cap.HasValue && UnitsAndQueuedEntries(state, player) >= cap.Value) return NO_ENTITY;
            if (!HasFreeIndex(state)) return NO_ENTITY;
            return AddEntity(state, type, player, x, y);
        }

        /// POWER_SPAWN: the units appear one by one on the exit tile of the anchor (the production rule), while there is room.
        private static void SpawnAtAnchor(WorldState state, int player, PowerDef def)
        {
            int anchor = AnchorOf(state, player, def.anchor);
            int width = state.ground.width;
            int half = 1 << (FP_SHIFT - 1);
            foreach (int type in def.units)
            {
                int tile = ExitTile(state, anchor);
                if (tile == NO_TILE) return;
                if (Summon(state, player, type, ((tile % width) << FP_SHIFT) + half, ((tile / width) << FP_SHIFT) + half) == NO_ENTITY) return;
            }
        }

        /// The k-th summoning point around (x, y), turned with the half of the map and kept inside it.
        private static int SummonX(WorldState state, int k, int x, int y)
        {
            int turn = IsFarPoint(x, y, state.map.width, state.map.height) ? -1 : 1;
            int dx = SUMMON_OFFSETS[(2 * k) % SUMMON_OFFSETS.Length] * SUMMON_SPACING * turn;
            return Js.Min((state.map.width << FP_SHIFT) - 1, Js.Max(0, x + dx));
        }

        private static int SummonY(WorldState state, int k, int x, int y)
        {
            int turn = IsFarPoint(x, y, state.map.width, state.map.height) ? -1 : 1;
            int dy = SUMMON_OFFSETS[(2 * k + 1) % SUMMON_OFFSETS.Length] * SUMMON_SPACING * turn;
            return Js.Min((state.map.height << FP_SHIFT) - 1, Js.Max(0, y + dy));
        }

        /// POWER_SCOUT: the units take off over the anchor and fly straight to the point; each leaves when
        /// it has had the time to get there (its distance over its speed, rounded up) and durationTicks more.
        private static void Scout(WorldState state, int player, PowerDef def, int x, int y)
        {
            int anchor = AnchorOf(state, player, def.anchor);
            for (int k = 0; k < def.units.Length; k++)
            {
                int i = Summon(state, player, def.units[k], SummonX(state, k, state.x[anchor], state.y[anchor]), SummonY(state, k, state.x[anchor], state.y[anchor]));
                if (i == NO_ENTITY) continue;
                int goalX = SummonX(state, k, x, y);
                int goalY = SummonY(state, k, x, y);
                FaceToward(state, i, goalX, goalY);
                AirOrder(state, i, ORDER_MOVE, goalX, goalY, 0);
                int speed = SpeedOf(state, i);
                int travel = (int)DivTrunc((long)Isqrt(DistSq(state.x[i], state.y[i], goalX, goalY)) + speed - 1, speed);
                state.leaveTick[i] = state.tick + travel + def.durationTicks;
            }
        }

        /// POWER_AIR_COVER: the units appear around the point with an attack-move to it, and leave after durationTicks.
        private static void AirCover(WorldState state, int player, PowerDef def, int x, int y)
        {
            for (int k = 0; k < def.units.Length; k++)
            {
                int i = Summon(state, player, def.units[k], SummonX(state, k, x, y), SummonY(state, k, x, y));
                if (i == NO_ENTITY) continue;
                FaceToward(state, i, x, y);
                AirOrder(state, i, ORDER_ATTACK_MOVE, x, y, SUMMON_SPACING);
                state.leaveTick[i] = state.tick + def.durationTicks;
            }
        }

        /// A summoned unit faces its point from the start (it may fight before it moves; facing turns with the map).
        private static void FaceToward(WorldState state, int i, int x, int y)
        {
            long dx = (long)x - state.x[i];
            long dy = (long)y - state.y[i];
            if (dx != 0 || dy != 0) state.facing[i] = (ushort)AngleOf(dx, dy);
        }

        /// POWER_JAM: every live enemy entity with a weapon within the radius (to a structure's edge) cannot fire until the jam ends.
        private static void Jam(WorldState state, int player, PowerDef def, int x, int y)
        {
            int until = state.tick + def.durationTicks;
            for (int j = 0; j < state.highWater; j++)
            {
                if (state.alive[j] != 1 || state.types.hasWeapon[state.typeIndex[j]] != 1 || !IsEnemy(state, player, state.owner[j])) continue;
                if (DistSq(state.x[j], state.y[j], x, y) <= ReachSq(state, def.radius, j)) state.jamUntil[j] = Js.Max(state.jamUntil[j], until);
            }
        }

        /// POWER_PROMOTE: in list order, the first `count` promotable units gain the XP to their next level.
        private static void Promote(WorldState state, int player, PowerDef def, int[] units)
        {
            int left = def.count;
            foreach (int i in units)
            {
                if (left == 0) return;
                if (!IsPromotable(state, player, i)) continue;
                int next = state.types.buildCost[state.typeIndex[i]] * VETERANCY_XP_MULTIPLES[LevelOf(state, i)];
                GainXp(state, i, next - state.xp[i]);
                left -= 1;
            }
        }

        // ---- Tick step ----

        /// Tick step 9. Each effect at a point, in cast order: a strike lands at its end tick; a heal pulses
        /// every HEAL_PULSE_TICKS up to its end tick; a jam or smoke area ends at its end tick. Then each
        /// summoned unit whose time is up leaves (its hit points drop to 0; the death step frees it).
        public static void AdvancePowers(WorldState state)
        {
            if (state.powerCount == 0) return;
            int kept = 0;
            for (int k = 0; k < state.zones.Count; k++)
            {
                Zone zone = state.zones[k];
                PowerDef def = PowerOf(state, zone.power);
                if (def.kind == POWER_STRIKE && zone.nextTick == state.tick) Strike(state, zone, def);
                if (def.kind == POWER_HEAL && zone.nextTick == state.tick)
                {
                    Heal(state, zone, def);
                    zone.nextTick += HEAL_PULSE_TICKS;
                }
                bool done = def.kind == POWER_HEAL ? zone.nextTick > zone.endTick : state.tick >= zone.endTick;
                if (!done) state.zones[kept++] = zone;
            }
            state.zones.RemoveRange(kept, state.zones.Count - kept);
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] == 1 && IsLeaving(state, i))
                {
                    state.hp[i] = 0;
                    state.killer[i] = NO_ENTITY;
                }
            }
        }

        /// POWER_STRIKE lands: every live enemy entity of an allowed armour class within the radius (to a
        /// structure's edge), by ascending index, takes the damage times the armour percent, truncated, at
        /// least 1 (a docked jet is inside its building). The caster earns the merit of what it destroys
        /// here (the strike has no killer entity).
        private static void Strike(WorldState state, Zone zone, PowerDef def)
        {
            for (int j = 0; j < state.highWater; j++)
            {
                if (state.alive[j] != 1 || state.hp[j] <= 0 || !IsEnemy(state, zone.player, state.owner[j]) || state.airState[j] == AIR_DOCKED) continue;
                if (((def.targets >> state.types.armorClass[state.typeIndex[j]]) & 1) == 0) continue;
                if (DistSq(state.x[j], state.y[j], zone.x, zone.y) > ReachSq(state, def.radius, j)) continue;
                int percent = state.armorPercent[def.damageType * state.armorClasses + state.types.armorClass[state.typeIndex[j]]];
                state.hp[j] -= (int)Js.Max(1L, DivTrunc((long)def.damage * percent, 100));
                state.lastCombatTick[j] = state.tick;
                if (state.hp[j] <= 0)
                {
                    state.killer[j] = NO_ENTITY;
                    AddMerit(state, zone.player, MeritOf(state, j));
                }
            }
        }

        /// One heal pulse: every own live unit (not a structure) within the radius regains its share of `amount` percent of its max HP.
        private static void Heal(WorldState state, Zone zone, PowerDef def)
        {
            int pulses = Js.Max(1, def.durationTicks / HEAL_PULSE_TICKS);
            long radiusSq = (long)def.radius * def.radius;
            for (int j = 0; j < state.highWater; j++)
            {
                if (state.alive[j] != 1 || state.hp[j] <= 0 || state.owner[j] != zone.player || state.types.isStructure[state.typeIndex[j]] == 1) continue;
                if (DistSq(state.x[j], state.y[j], zone.x, zone.y) > radiusSq) continue;
                int max = EntityMaxHpOf(state, j);
                state.hp[j] = Js.Min(max, state.hp[j] + (int)(((long)max * def.amount) / (100L * pulses)));
            }
        }

        // ---- Rules that read the powers ----

        /// Entity i is jammed now: it may not fire.
        public static bool IsJammed(WorldState state, int i)
        {
            return state.tick < state.jamUntil[i];
        }

        /// A smoke area hides entity j from shooter i: j lies within an active smoke of a player of j's
        /// team that is not i's team, and i stands outside that smoke.
        public static bool SmokeHides(WorldState state, int i, int j)
        {
            if (state.zones.Count == 0) return false;
            int[] teams = state.config.playerTeams;
            foreach (Zone zone in state.zones)
            {
                PowerDef def = PowerOf(state, zone.power);
                if (def.kind != POWER_SMOKE || state.tick >= zone.endTick) continue;
                if (teams[zone.player] != teams[state.owner[j]] || teams[zone.player] == teams[state.owner[i]]) continue;
                long radiusSq = (long)def.radius * def.radius;
                if (DistSq(state.x[j], state.y[j], zone.x, zone.y) <= radiusSq && DistSq(state.x[i], state.y[i], zone.x, zone.y) > radiusSq) return true;
            }
            return false;
        }

        /// The tile centre (cx, cy) lies within an active smoke of an enemy of `player`: the player cannot see it now.
        public static bool SmokedFor(WorldState state, int player, int cx, int cy)
        {
            int[] teams = state.config.playerTeams;
            foreach (Zone zone in state.zones)
            {
                PowerDef def = PowerOf(state, zone.power);
                if (def.kind != POWER_SMOKE || state.tick >= zone.endTick || teams[zone.player] == teams[player]) continue;
                if (DistSq(cx, cy, zone.x, zone.y) <= (long)def.radius * def.radius) return true;
            }
            return false;
        }

        /// Some smoke is active now (vision checks tiles only then).
        public static bool AnySmoke(WorldState state)
        {
            foreach (Zone zone in state.zones)
            {
                if (PowerOf(state, zone.power).kind == POWER_SMOKE && state.tick < zone.endTick) return true;
            }
            return false;
        }

        // ---- Queries ----

        private static void RequirePlayer(WorldState state, int player, string label)
        {
            ValidateModule.RequireInt(player, 0, state.playerCount - 1, label + " player");
        }

        private static void RequirePower(WorldState state, int power, string label)
        {
            ValidateModule.RequireInt(power, 0, state.powerCount - 1, label + " power");
        }

        /// The player's rank now, 1 up.
        public static int PlayerRank(WorldState world, int player)
        {
            WorldState state = ToState(world);
            RequirePlayer(state, player, "playerRank");
            return RankOf(state, player);
        }

        /// The player's command points not yet spent.
        public static int CommandPoints(WorldState world, int player)
        {
            WorldState state = ToState(world);
            RequirePlayer(state, player, "commandPoints");
            return PointsOf(state, player);
        }

        /// The player owns the power.
        public static bool OwnsPower(WorldState world, int player, int power)
        {
            WorldState state = ToState(world);
            RequirePlayer(state, player, "ownsPower");
            RequirePower(state, power, "ownsPower");
            return state.powerOwned[Slot(state, player, power)] == 1;
        }

        /// Ticks until the player may use the power again (0 = ready; 0 for a power it does not own).
        public static int PowerCooldown(WorldState world, int player, int power)
        {
            WorldState state = ToState(world);
            RequirePlayer(state, player, "powerCooldown");
            RequirePower(state, power, "powerCooldown");
            return Js.Max(0, state.powerReady[Slot(state, player, power)] - state.tick);
        }

        /// Ticks left of the player's boost of `stat` (a BOOST_* constant); 0 when it is off.
        public static int BoostTicksLeft(WorldState world, int player, int stat)
        {
            WorldState state = ToState(world);
            RequirePlayer(state, player, "boostTicksLeft");
            ValidateModule.RequireInt(stat, BOOST_SPEED, BOOST_STATS - 1, "boostTicksLeft stat");
            return Js.Max(0, state.boostUntil[player * BOOST_STATS + stat] - state.tick);
        }

        /// The effects at a point under way, in cast order: public to every player.
        public static PowerZone[] PowerZones(WorldState world)
        {
            WorldState state = ToState(world);
            PowerZone[] zones = new PowerZone[state.zones.Count];
            for (int k = 0; k < zones.Length; k++)
            {
                Zone z = state.zones[k];
                zones[k] = new PowerZone { player = z.player, power = z.power, x = z.x, y = z.y, startTick = z.startTick, endTick = z.endTick };
            }
            return zones;
        }

        /// Why a buyPower command would be rejected if it ran now, or null.
        public static string BuyRefusal(WorldState world, int player, int power)
        {
            WorldState state = ToState(world);
            RequirePlayer(state, player, "buyRefusal");
            RequirePower(state, power, "buyRefusal");
            return BuyCheck(state, player, power);
        }

        /// Why a cast command with these arguments would be rejected if it ran now, or null.
        public static string CastRefusal(WorldState world, int player, int power, int x, int y, int[] units)
        {
            WorldState state = ToState(world);
            RequirePlayer(state, player, "castRefusal");
            RequirePower(state, power, "castRefusal");
            ValidateModule.RequireInt(x, 0, (state.map.width << FP_SHIFT) - 1, "castRefusal x");
            ValidateModule.RequireInt(y, 0, (state.map.height << FP_SHIFT) - 1, "castRefusal y");
            for (int k = 0; k < units.Length; k++) ValidateModule.RequireInt(units[k], 0, state.capacity - 1, "castRefusal units[" + k + "]");
            return CastCheck(state, player, power, x, y, units);
        }
    }
}
