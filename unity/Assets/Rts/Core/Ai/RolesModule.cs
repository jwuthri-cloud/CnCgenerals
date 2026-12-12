// Port of src/ai/roles.ts (docs/unity/port-conventions.md).
// Roles of the unit types, found from their definitions (structure, harvester, build,
// produces, weapon), never from their ids.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;

namespace Rts.Ai
{
    public static class RolesModule
    {
        public static Roles FindRoles(UnitTypeDef[] types)
        {
            int typeCount = types.Length;
            byte[] isStructure = new byte[typeCount];
            byte[] isCombat = new byte[typeCount];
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
                else if (def.harvester == null && def.weapon != null)
                {
                    isCombat[t] = 1;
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
            // TS: types.findIndex(...): the first match, else -1.
            int harvesterType = -1;
            for (int t = 0; t < types.Length; t++)
            {
                UnitTypeDef def = types[t];
                if (def.harvester != null && def.build != null)
                {
                    harvesterType = t;
                    break;
                }
            }
            if (harvesterType < 0) throw new SimException("computer player: the unit types have no trainable harvester");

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
                        if (isCombat[p] == 1 && types[p].build != null) trains.Add(p);
                    }
                }
                trainsCombat[t] = trains.ToArray();
            }
            byte[] trainsHarvester = new byte[typeCount];
            for (int t = 0; t < typeCount; t++)
            {
                if (types[t].structure != null && Includes(types[t].structure.produces, harvesterType)) trainsHarvester[t] = 1;
            }
            // TS: types.findIndex((def, t) => ...): the first match, else -1.
            int headquartersType = -1;
            for (int t = 0; t < types.Length; t++)
            {
                UnitTypeDef def = types[t];
                if (def.structure != null && def.structure.dropOff && trainsHarvester[t] == 1 && def.build != null)
                {
                    headquartersType = t;
                    break;
                }
            }
            if (headquartersType < 0)
            {
                throw new SimException("computer player: no buildable drop-off structure trains the harvester type");
            }

            int[] depth = RequirementDepths(types);
            List<int> buildOrder = new List<int>();
            for (int t = 0; t < typeCount; t++)
            {
                if (t != headquartersType && types[t].build != null && trainsCombat[t].Length > 0) buildOrder.Add(t);
            }
            if (buildOrder.Count == 0) throw new SimException("computer player: no buildable structure trains combat units");
            // TS: buildOrder.sort((a, b) => depth[a] - depth[b] || a - b)
            StableSort(buildOrder, (a, b) => depth[a] != depth[b] ? Compare(depth[a], depth[b]) : Compare(a, b));

            int[] category = Filled(typeCount, -1);
            for (int k = buildOrder.Count - 1; k >= 0; k--)
            {
                foreach (int t in trainsCombat[buildOrder[k]]) category[t] = k;
            }
            return new Roles
            {
                typeCount = typeCount,
                isStructure = isStructure,
                isCombat = isCombat,
                footprint = footprint,
                speed = speed,
                isDropOff = isDropOff,
                cost = cost,
                requires = requires,
                trainsCombat = trainsCombat,
                trainsHarvester = trainsHarvester,
                harvesterType = harvesterType,
                headquartersType = headquartersType,
                buildOrder = buildOrder.ToArray(),
                category = category,
            };
        }

        /// Length of the longest prerequisite chain of each type; throws on a cycle.
        private static int[] RequirementDepths(UnitTypeDef[] types)
        {
            const int UNKNOWN = -1;
            const int VISITING = -2;
            int[] depth = Filled(types.Length, UNKNOWN);
            int Visit(int t)
            {
                if (depth[t] == VISITING) throw new SimException("computer player: the build requirements of type " + types[t].id + " form a cycle");
                if (depth[t] != UNKNOWN) return depth[t];
                depth[t] = VISITING;
                int longest = 0;
                if (types[t].build != null)
                {
                    foreach (int r in types[t].build.requires) longest = Max(longest, Visit(r) + 1);
                }
                depth[t] = longest;
                return longest;
            }
            for (int t = 0; t < types.Length; t++) Visit(t);
            return depth;
        }
    }

    public sealed class Roles
    {
        public int typeCount;
        public byte[] isStructure;
        /// A unit (not a structure, not a harvester) with a weapon.
        public byte[] isCombat;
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
        /// Structures that train combat units, by prerequisite depth then type index.
        public int[] buildOrder;
        /// Per combat type: the position in buildOrder of its first producer; -1 for other types.
        public int[] category;
    }
}
