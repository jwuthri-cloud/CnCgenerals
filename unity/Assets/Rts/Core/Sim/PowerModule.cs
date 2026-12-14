// Port of src/sim/power.ts (docs/unity/port-conventions.md).
// The power grid (milestone-1 section 3.1): supply and demand per player, the clamped penalty
// and its switch-offs. Tick step 2, before construction and production.
using System;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.UpgradesModule;
using static Rts.Sim.ValidateModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    /// The power of one player, as the HUD shows it.
    public sealed class PowerStatus
    {
        public int supply;
        public int demand;
        /// POWER_NORMAL, POWER_SHORT or POWER_BLACKOUT, from supply and demand alone.
        public int level;
        /// The level that has effect: POWER_NORMAL while a grace timer runs.
        public int effective;
        /// Ticks of grace left before a deficit has effect; 0 without a deficit or once the grace ran out.
        public int graceLeft;
        /// Production speed percent (100, 75, 60, or the surplus speed).
        public int speed;
        /// 1 = powered defences, the minimap and the superweapon countdown are off.
        public int switchedOff;
    }

    public static class PowerModule
    {
        /// The level of supply against demand; 0 and 0 is normal.
        public static int PowerLevel(int supply, int demand)
        {
            if (supply >= demand) return POWER_NORMAL;
            return supply * 2 >= demand ? POWER_SHORT : POWER_BLACKOUT;
        }

        /// Sums each player's supply and demand: complete structures, and units with power that are not
        /// moving and have stood still for their faction's powerParkTicks. A deficit counts its ticks; it
        /// has effect once they pass the faction's grace. With effect, the speed is 75 (short) or 60
        /// (blackout) and the switch-offs are on; without, the speed is 100, or the faction's surplus
        /// speed when supply > 0 and supply is at least its surplus percent of demand.
        public static void UpdatePower(WorldState state)
        {
            if (!state.types.anyPower) return;
            byte[] alive = state.alive;
            ushort[] typeIndex = state.typeIndex;
            byte[] owner = state.owner;
            UnitTypeTable types = state.types;
            int[] constructionLeft = state.constructionLeft;
            int[] powerSupply = state.powerSupply;
            int[] powerDemand = state.powerDemand;
            int tick = state.tick;
            Array.Clear(powerSupply, 0, powerSupply.Length);
            Array.Clear(powerDemand, 0, powerDemand.Length);
            for (int i = 0; i < state.highWater; i++)
            {
                if (alive[i] != 1) continue;
                int type = typeIndex[i];
                int power = PowerOf(state, i);
                if (power == 0) continue;
                int p = owner[i];
                if (types.isStructure[type] == 1)
                {
                    if (constructionLeft[i] > 0) continue;
                    if (power > 0) powerSupply[p] += power;
                    else powerDemand[p] -= power;
                    continue;
                }
                if (state.state[i] == STATE_MOVING) state.stillSince[i] = tick;
                else if (tick - state.stillSince[i] >= state.playerFaction[p].powerParkTicks) powerSupply[p] += power;
            }
            for (int p = 0; p < state.playerCount; p++)
            {
                FactionDef faction = state.playerFaction[p];
                int level = PowerLevel(powerSupply[p], powerDemand[p]);
                state.powerDeficitTicks[p] = level == POWER_NORMAL ? 0 : state.powerDeficitTicks[p] + 1;
                int effective = state.powerDeficitTicks[p] > faction.powerGraceTicks ? level : POWER_NORMAL;
                state.switchedOff[p] = (byte)(effective == POWER_NORMAL ? 0 : 1);
                // A production boost (rank powers, section 3.4) adds its percent of this speed.
                int speed = SpeedOf(effective, powerSupply[p], powerDemand[p], faction.powerSurplusPercent, faction.powerSurplusSpeed);
                state.speedPercent[p] = speed + (int)(((long)speed * UpgradesModule.BoostOf(state, p, BOOST_PRODUCTION)) / 100);
            }
        }

        private static int SpeedOf(int effective, int supply, int demand, int surplusPercent, int surplusSpeed)
        {
            if (effective == POWER_SHORT) return SPEED_SHORT;
            if (effective == POWER_BLACKOUT) return SPEED_BLACKOUT;
            // supply and demand are sums of at most 65535 values of at most MAX_POWER: long products.
            if (surplusSpeed > 0 && supply > 0 && (long)supply * 100 >= (long)demand * surplusPercent) return surplusSpeed;
            return SPEED_NORMAL;
        }

        /// The power of `player` as of the last tick.
        public static PowerStatus GetPowerStatus(WorldState world, int player)
        {
            WorldState state = ToState(world);
            RequireInt(player, 0, state.playerCount - 1, "powerStatus player");
            int supply = state.powerSupply[player];
            int demand = state.powerDemand[player];
            int level = PowerLevel(supply, demand);
            int grace = state.playerFaction[player].powerGraceTicks;
            int deficit = state.powerDeficitTicks[player];
            return new PowerStatus
            {
                supply = supply,
                demand = demand,
                level = level,
                effective = state.switchedOff[player] == 1 ? level : POWER_NORMAL,
                graceLeft = level != POWER_NORMAL && deficit <= grace ? grace - deficit + 1 : 0,
                speed = state.speedPercent[player],
                switchedOff = state.switchedOff[player],
            };
        }

        /// The entity is a powered structure whose owner's power is off: it does not fire.
        public static bool IsPoweredDown(WorldState state, int i)
        {
            return state.types.powered[state.typeIndex[i]] == 1 && state.switchedOff[state.owner[i]] == 1;
        }

        /// The superweapon countdown of `player` runs (section 3.6): a hook for slice 10, true while its
        /// power is on.
        public static bool SuperweaponCountdownRuns(WorldState world, int player)
        {
            WorldState state = ToState(world);
            RequireInt(player, 0, state.playerCount - 1, "superweaponCountdownRuns player");
            return state.switchedOff[player] == 0;
        }
    }
}
