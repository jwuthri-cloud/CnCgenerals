// Port of src/sim/upgrades.ts (docs/unity/port-conventions.md).
// Upgrades and the bonus channel (milestone-1 section 3.3). A researched upgrade adds its amount
// to the bonus of each type it names, for its player; every rule that reads a changed number
// reads it through the functions here. Percent bonuses add up in one channel:
// final = base * (100 + sum of bonus percents) / 100, truncated. A unit's veterancy level
// (section 3.4) adds its percents to the same channel, per entity.
using System;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.ValidateModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class UpgradesModule
    {
        /// Research of one upgrade by one player: none, queued in one of its tech buildings, or done.
        public const int RESEARCH_NONE = 0;
        public const int RESEARCH_QUEUED = 1;
        public const int RESEARCH_DONE = 2;

        /// TS: Math.trunc((base * (100 + percent)) / 100); long so the product cannot overflow.
        private static int WithPercent(int value, int percent)
        {
            return (int)((long)value * (100 + percent) / 100);
        }

        /// The player's boost of `stat` (a BOOST_* constant) now: its amount while a power's boost lasts,
        /// else 0 (rank powers, section 3.4). Speed and raid add percents to the bonus channel, reach adds
        /// fixed point to sight and weapon range.
        public static int BoostOf(WorldState state, int player, int stat)
        {
            int b = player * BOOST_STATS + stat;
            return state.tick < state.boostUntil[b] ? state.boostAmount[b] : 0;
        }

        /// Weapon damage of entity i before armour against a victim of type `victimType`: DamageOf, plus the
        /// owner's raid boost in the same channel when the victim is a harvester or a structure.
        public static int DamageAgainstOf(WorldState state, int i, int victimType)
        {
            int raid = state.types.isHarvester[victimType] == 1 || state.types.isStructure[victimType] == 1 ? BoostOf(state, state.owner[i], BOOST_RAID) : 0;
            if (raid == 0) return DamageOf(state, i);
            int type = state.typeIndex[i];
            return WithPercent(state.types.damage[type], state.bonusDamage[Slot(state, state.owner[i], type)] + VETERANCY_DAMAGE_PERCENT * LevelOf(state, i) + raid);
        }

        private static int Slot(WorldState state, int player, int type)
        {
            return player * state.types.maxHp.Length + type;
        }

        public static int MaxHpOf(WorldState state, int player, int type)
        {
            return WithPercent(state.types.maxHp[type], state.bonusHp[Slot(state, player, type)]);
        }

        /// Veterancy level 0 to 3 of entity i: the levels whose XP (a multiple of its own cost) it has. A type that costs nothing stays at 0.
        public static int LevelOf(WorldState state, int i)
        {
            int cost = state.types.buildCost[state.typeIndex[i]];
            if (cost == 0) return 0;
            int level = 0;
            // cost <= 1e6: cost * 6 fits an int.
            while (level < VETERANCY_MAX_LEVEL && state.xp[i] >= cost * VETERANCY_XP_MULTIPLES[level]) level += 1;
            return level;
        }

        /// Max hit points of entity i with its owner's upgrades and its veterancy level.
        public static int EntityMaxHpOf(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            return WithPercent(state.types.maxHp[type], state.bonusHp[Slot(state, state.owner[i], type)] + VETERANCY_HP_PERCENT * LevelOf(state, i));
        }

        /// Weapon damage of entity i before armour, with its owner's upgrades and its veterancy level.
        public static int DamageOf(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            return WithPercent(state.types.damage[type], state.bonusDamage[Slot(state, state.owner[i], type)] + VETERANCY_DAMAGE_PERCENT * LevelOf(state, i));
        }

        public static int SpeedOf(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            return WithPercent(state.types.speed[type], state.bonusSpeed[Slot(state, state.owner[i], type)] + BoostOf(state, state.owner[i], BOOST_SPEED));
        }

        public static int RangeOf(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            return state.types.range[type] + state.bonusRange[Slot(state, state.owner[i], type)] + BoostOf(state, state.owner[i], BOOST_REACH);
        }

        /// Sight of entity i; a structure with a weapon sees exactly its range (section 3.8), also after a range upgrade.
        public static int SightOf(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            if (state.types.isStructure[type] == 1 && state.types.hasWeapon[type] == 1) return RangeOf(state, i);
            return state.types.sight[type] + state.bonusSight[Slot(state, state.owner[i], type)] + BoostOf(state, state.owner[i], BOOST_REACH);
        }

        /// Supply (> 0) or demand (< 0) of entity i; a bonus changes only a type with power.
        public static int PowerOf(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            int value = state.types.power[type];
            return value == 0 ? 0 : value + state.bonusPower[Slot(state, state.owner[i], type)];
        }

        /// Credits a harvester delivery of `cargo` pays `player`.
        public static int DeliveryOf(WorldState state, int player, int cargo)
        {
            return cargo + (int)((long)cargo * state.bonusHarvest[player] / 100);
        }

        /// The field repair cap of `player` in percent of max hit points; 0 without field repair.
        public static int RepairCapOf(WorldState state, int player)
        {
            int value = state.playerFaction[player].fieldRepairCapPercent;
            return value == 0 ? 0 : Js.Min(100, value + state.bonusRepairCap[player]);
        }

        /// The research code of a queue entry for upgrade u: queue entries below the type count are units.
        public static int ResearchCode(WorldState state, int u)
        {
            return state.types.maxHp.Length + u;
        }

        /// Applies upgrade u for `player`; a max hit point change keeps each live unit's health ratio.
        public static void CompleteResearch(WorldState state, int player, int u)
        {
            UpgradeDef upgrade = state.config.upgrades[u];
            state.researched[player * state.upgradeCount + u] = 1;
            int amount = upgrade.amount;
            if (upgrade.stat == "harvest") state.bonusHarvest[player] += amount;
            else if (upgrade.stat == "repair_cap") state.bonusRepairCap[player] += amount;
            foreach (int type in upgrade.types)
            {
                int k = Slot(state, player, type);
                if (upgrade.stat == "max_hp")
                {
                    state.bonusHp[k] += amount;
                    RescaleHp(state, player, type, amount);
                }
                else if (upgrade.stat == "damage") state.bonusDamage[k] += amount;
                else if (upgrade.stat == "speed") state.bonusSpeed[k] += amount;
                else if (upgrade.stat == "range") state.bonusRange[k] += amount;
                else if (upgrade.stat == "sight") state.bonusSight[k] += amount;
                else if (upgrade.stat == "power") state.bonusPower[k] += amount;
            }
        }

        /// Keeps each live unit's health ratio after its max HP bonus grew by `added` percent (its veterancy included).
        private static void RescaleHp(WorldState state, int player, int type, int added)
        {
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] != 1 || state.owner[i] != player || state.typeIndex[i] != type || state.hp[i] <= 0) continue;
                int after = EntityMaxHpOf(state, i);
                int before = WithPercent(state.types.maxHp[type], state.bonusHp[Slot(state, player, type)] - added + VETERANCY_HP_PERCENT * LevelOf(state, i));
                RescaleHealth(state, i, before, after);
            }
        }

        /// hp * after / before, truncated, at least 1.
        public static void RescaleHealth(WorldState state, int i, int before, int after)
        {
            state.hp[i] = Js.Max(1, (int)((long)state.hp[i] * after / before));
        }

        /// RESEARCH_DONE, RESEARCH_QUEUED (an entry in a queue of one of the player's structures) or RESEARCH_NONE.
        public static int ResearchStateOf(WorldState state, int player, int u)
        {
            if (state.researched[player * state.upgradeCount + u] == 1) return RESEARCH_DONE;
            int code = ResearchCode(state, u);
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] != 1 || state.owner[i] != player) continue;
                for (int k = 0; k < state.queueLength[i]; k++)
                {
                    if (state.queueType[i * QUEUE_LIMIT + k] == code) return RESEARCH_QUEUED;
                }
            }
            return RESEARCH_NONE;
        }

        /// The research of upgrade `upgrade` by `player` as of the last tick.
        public static int ResearchState(WorldState world, int player, int upgrade)
        {
            WorldState state = ToState(world);
            RequireInt(player, 0, state.playerCount - 1, "researchState player");
            RequireInt(upgrade, 0, state.upgradeCount - 1, "researchState upgrade");
            return ResearchStateOf(state, player, upgrade);
        }

        /// Max hit points of entity i now, with its owner's upgrades and its veterancy.
        public static int EntityMaxHp(WorldState world, int i)
        {
            WorldState state = ToState(world);
            RequireInt(i, 0, state.capacity - 1, "entityMaxHp entity");
            return EntityMaxHpOf(state, i);
        }

        /// Veterancy level of entity i now: 0, or 1 to 3 (Seasoned, Proven, Ace).
        public static int EntityLevel(WorldState world, int i)
        {
            WorldState state = ToState(world);
            RequireInt(i, 0, state.capacity - 1, "entityLevel entity");
            return LevelOf(state, i);
        }
    }
}
