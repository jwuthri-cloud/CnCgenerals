// Port of src/ai/roles.ts (docs/unity/port-conventions.md).
// Roles of the unit types, found from their definitions (structure, harvester, build,
// produces, weapon, repair), never from their ids; the player's own start types, build order
// and army mix come from its faction's data (milestone-1 section 3.8, rule 3).
// TS: FactionPlan, a structural type that the faction data meets; C# takes the faction data
// itself (Rts.Data.FactionData), which has the seven fields of FactionPlan.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using Rts.Data;

namespace Rts.Ai
{
    public static class RolesModule
    {
        public static Roles FindRoles(UnitTypeDef[] types, FactionData plan)
        {
            int typeCount = types.Length;
            byte[] isStructure = new byte[typeCount];
            byte[] isCombat = new byte[typeCount];
            byte[] isInfantry = new byte[typeCount];
            int[] footprint = new int[typeCount];
            // TS: Int32Array.from(types, (def) => def.speed).
            int[] speed = new int[typeCount];
            for (int t = 0; t < typeCount; t++) speed[t] = types[t].speed;
            byte[] isDropOff = new byte[typeCount];
            int[] cost = new int[typeCount];
            for (int t = 0; t < typeCount; t++)
            {
                UnitTypeDef def = types[t];
                if (def.structure != null)
                {
                    isStructure[t] = 1;
                    footprint[t] = def.structure.footprint;
                    isDropOff[t] = (byte)(def.structure.dropOff ? 1 : 0);
                }
                else if (def.harvester == null && (def.weapon != null || def.repair != null))
                {
                    isCombat[t] = 1;
                    if (def.vehicle != true) isInfantry[t] = 1;
                }
                cost[t] = def.build != null ? def.build.cost : 0;
            }
            // TS: types.map((def) => def.build?.requires ?? []). The def's array is shared, as in TS.
            int[][] requires = new int[types.Length][];
            for (int t = 0; t < types.Length; t++)
            {
                UnitTypeDef def = types[t];
                requires[t] = def.build != null ? def.build.requires : new int[0];
            }
            int harvesterType = plan.startHarvester;
            int headquartersType = plan.startStructure;
            if (!IsType(types, harvesterType) || types[harvesterType].harvester == null || types[harvesterType].build == null)
            {
                throw new SimException("computer player: the faction plan names no trainable harvester");
            }
            if (!IsType(types, headquartersType) || types[headquartersType].structure == null || !types[headquartersType].structure.dropOff
                || types[headquartersType].build == null)
            {
                throw new SimException("computer player: the faction plan names no buildable drop-off headquarters");
            }
            if (plan.armyWeight.Length != typeCount) throw new SimException("computer player: " + plan.armyWeight.Length + " army weights for " + typeCount + " types");

            // TS: types.map((def) => (def.structure?.produces ?? []).filter(...)).
            int[][] trainsCombat = new int[types.Length][];
            for (int t = 0; t < types.Length; t++)
            {
                UnitTypeDef def = types[t];
                List<int> trains = new List<int>();
                if (def.structure != null)
                {
                    foreach (int p in def.structure.produces)
                    {
                        if (isCombat[p] == 1 && types[p].build != null && plan.armyWeight[p] > 0) trains.Add(p);
                    }
                }
                trainsCombat[t] = trains.ToArray();
            }
            byte[] trainsHarvester = new byte[typeCount];
            for (int t = 0; t < typeCount; t++)
            {
                if (types[t].structure != null && Includes(types[t].structure.produces, harvesterType)) trainsHarvester[t] = 1;
            }
            int[] buildOrder = Js.Copy(plan.buildOrder);
            if (buildOrder.Length == 0) throw new SimException("computer player: the faction plan builds no structure");
            foreach (int t in buildOrder)
            {
                if (!IsType(types, t) || types[t].structure == null || types[t].build == null)
                {
                    throw new SimException("computer player: build order type " + t + " is not a buildable structure");
                }
            }
            int[] power = new int[typeCount];
            for (int t = 0; t < typeCount; t++) power[t] = types[t].power ?? 0;
            if (plan.powerSource != -1 && !(power[plan.powerSource] > 0 && types[plan.powerSource].build != null))
            {
                throw new SimException("computer player: power source type " + plan.powerSource + " does not supply power");
            }
            if (plan.defence != -1 && (!IsType(types, plan.defence) || types[plan.defence].structure == null || types[plan.defence].build == null))
            {
                throw new SimException("computer player: defence type " + plan.defence + " is not a buildable structure");
            }
            if (!IsType(types, plan.income) || types[plan.income].structure?.income == null || types[plan.income].build == null)
            {
                throw new SimException("computer player: income type " + plan.income + " is not a buildable income building");
            }
            if (!IsType(types, plan.tech) || types[plan.tech].structure == null || !Includes(buildOrder, plan.tech))
            {
                throw new SimException("computer player: tech type " + plan.tech + " is not a structure of the build order");
            }
            if (plan.superweapon != -1 && (!IsType(types, plan.superweapon) || types[plan.superweapon].structure?.superweapon == null || types[plan.superweapon].build == null))
            {
                throw new SimException("computer player: superweapon type " + plan.superweapon + " is not a buildable superweapon");
            }
            byte[] trainsPower = new byte[typeCount];
            for (int t = 0; t < typeCount; t++)
            {
                if (plan.powerSource != -1 && types[t].structure != null && Includes(types[t].structure.produces, plan.powerSource)) trainsPower[t] = 1;
            }
            int powerMargin = 0;
            foreach (int t in buildOrder) powerMargin = Js.Max(powerMargin, -power[t]);
            if (plan.defence != -1) powerMargin = Js.Max(powerMargin, -power[plan.defence]);
            int[] category = Filled(typeCount, -1);
            for (int k = buildOrder.Length - 1; k >= 0; k--)
            {
                foreach (int t in trainsCombat[buildOrder[k]]) category[t] = k;
            }
            return new Roles
            {
                typeCount = typeCount,
                isStructure = isStructure,
                isCombat = isCombat,
                isInfantry = isInfantry,
                footprint = footprint,
                speed = speed,
                isDropOff = isDropOff,
                cost = cost,
                requires = requires,
                trainsCombat = trainsCombat,
                trainsHarvester = trainsHarvester,
                harvesterType = harvesterType,
                headquartersType = headquartersType,
                buildOrder = buildOrder,
                armyWeight = plan.armyWeight,
                category = category,
                power = power,
                powerSource = plan.powerSource,
                trainsPower = trainsPower,
                powerMargin = powerMargin,
                defence = plan.defence,
                defenceCount = plan.defenceCount,
                tech = plan.tech,
                upgradeOrder = plan.upgradeOrder,
                income = plan.income,
                incomeCount = plan.incomeCount,
                onSeep = OnSeep(types),
                clip = ClipOf(types),
                superweapon = plan.superweapon,
            };
        }

        /// TS: Int32Array.from(types, (def) => (def.air?.jet === true ? def.air.clip : 0)).
        private static int[] ClipOf(UnitTypeDef[] types)
        {
            int[] clip = new int[types.Length];
            for (int t = 0; t < types.Length; t++) clip[t] = types[t].air != null && types[t].air.jet ? types[t].air.clip : 0;
            return clip;
        }

        /// TS: Uint8Array.from(types, (def) => (def.structure?.income?.onSeep === true ? 1 : 0)).
        private static byte[] OnSeep(UnitTypeDef[] types)
        {
            byte[] onSeep = new byte[types.Length];
            for (int t = 0; t < types.Length; t++) onSeep[t] = (byte)(types[t].structure?.income?.onSeep == true ? 1 : 0);
            return onSeep;
        }

        /// TS: types[t]?.x: an index outside the list reads undefined.
        private static bool IsType(UnitTypeDef[] types, int t)
        {
            return t >= 0 && t < types.Length;
        }
    }

    public sealed class Roles
    {
        public int typeCount;
        public byte[] isStructure;
        /// A unit (not a structure, not a harvester) of the army: with a weapon or a repair block.
        public byte[] isCombat;
        /// A combat unit that is not a vehicle: it may capture points (milestone-1 section 3.7).
        public byte[] isInfantry;
        public int[] footprint; // tiles; 0 for a unit
        public int[] speed; // fixed point per tick
        public byte[] isDropOff;
        public int[] cost; // build cost; 0 without a build block
        public int[][] requires;
        /// Per structure type: the trainable combat types it produces.
        public int[][] trainsCombat;
        /// Per structure type: 1 when it produces the harvester type.
        public byte[] trainsHarvester;
        public int harvesterType;
        /// The drop-off structure that trains harvesters; rebuilt when lost.
        public int headquartersType;
        /// Structures to build, in the faction's order.
        public int[] buildOrder;
        /// Per type: the faction's army weight.
        public int[] armyWeight;
        /// Per combat type: the position in buildOrder of its first producer; -1 for other types.
        public int[] category;
        /// Supply (> 0) or demand (< 0) per type.
        public int[] power;
        /// A structure or unit with supply that the player adds for power (rule 4); -1 without a power layer.
        public int powerSource;
        /// Per structure type: 1 when it produces the power source (a unit).
        public byte[] trainsPower;
        /// The largest demand of a structure the player builds: the margin of rule 4 ("one consumer").
        public int powerMargin;
        /// The defence built once the build order is complete, and how many; -1 and 0 for none.
        public int defence;
        public int defenceCount;
        /// The tech building (in the build order) and the upgrades it researches, in the order to research them.
        public int tech;
        public int[] upgradeOrder;
        /// The income building, built up to incomeCount times once the build order is complete.
        public int income;
        public int incomeCount;
        /// 1 for a structure that stands on an oil seep.
        public byte[] onSeep;
        /// Per type: a jet's clip (section 3.5); 0 for every other type.
        public int[] clip;
        /// The superweapon structure (section 3.6), built after the income buildings; -1 for none.
        public int superweapon;
    }
}
