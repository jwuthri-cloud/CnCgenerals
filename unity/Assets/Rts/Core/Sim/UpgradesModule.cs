// Port of src/sim/upgrades.ts (docs/unity/port-conventions.md).
// Upgrades and the bonus channel (milestone-1 section 3.3). A researched upgrade adds its amount
// to the bonus of each type it names, for its player; every rule that reads a changed number
// reads it through the functions here. Percent bonuses add up in one channel:
// final = base * (100 + sum of bonus percents) / 100, truncated.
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

        private static int Slot(WorldState state, int player, int type)
        {
            return player * state.types.maxHp.Length + type;
        }

        public static int MaxHpOf(WorldState state, int player, int type)
        {
            return WithPercent(state.types.maxHp[type], state.bonusHp[Slot(state, player, type)]);
        }

        /// Weapon damage of entity i before armour.
        public static int DamageOf(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            return WithPercent(state.types.damage[type], state.bonusDamage[Slot(state, state.owner[i], type)]);
        }

        public static int SpeedOf(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            return WithPercent(state.types.speed[type], state.bonusSpeed[Slot(state, state.owner[i], type)]);
        }

        public static int RangeOf(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            return state.types.range[type] + state.bonusRange[Slot(state, state.owner[i], type)];
        }

        /// Sight of entity i; a structure with a weapon sees exactly its range (section 3.8), also after a range upgrade.
        public static int SightOf(WorldState state, int i)
        {
            int type = state.typeIndex[i];
            if (state.types.isStructure[type] == 1 && state.types.hasWeapon[type] == 1) return RangeOf(state, i);
            return state.types.sight[type] + state.bonusSight[Slot(state, state.owner[i], type)];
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
                    int before = MaxHpOf(state, player, type);
                    state.bonusHp[k] += amount;
                    RescaleHp(state, player, type, before, MaxHpOf(state, player, type));
                }
                else if (upgrade.stat == "damage") state.bonusDamage[k] += amount;
                else if (upgrade.stat == "speed") state.bonusSpeed[k] += amount;
                else if (upgrade.stat == "range") state.bonusRange[k] += amount;
                else if (upgrade.stat == "sight") state.bonusSight[k] += amount;
                else if (upgrade.stat == "power") state.bonusPower[k] += amount;
            }
        }

        private static void RescaleHp(WorldState state, int player, int type, int before, int after)
        {
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] != 1 || state.owner[i] != player || state.typeIndex[i] != type || state.hp[i] <= 0) continue;
                state.hp[i] = Js.Max(1, (int)((long)state.hp[i] * after / before));
            }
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

        /// Max hit points of entity i now, with its owner's upgrades.
        public static int EntityMaxHp(WorldState world, int i)
        {
            WorldState state = ToState(world);
            RequireInt(i, 0, state.capacity - 1, "entityMaxHp entity");
            return MaxHpOf(state, state.owner[i], state.typeIndex[i]);
        }
    }
}
