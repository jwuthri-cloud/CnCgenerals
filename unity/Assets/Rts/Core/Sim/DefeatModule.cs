// Port of src/sim/defeat.ts (docs/unity/port-conventions.md).
// Defeat and the end of the match (match contract, section 4.8).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.DeathsModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class DefeatModule
    {
        private const int NO_TEAM = -1;
        private const int SEVERAL_TEAMS = -2;

        /// Tick step 10: a player that has owned a structure that counts for survival and has no live one
        /// left is defeated, and its remaining units and structures are removed (milestone-1 section 3.9:
        /// defences, income buildings and forward posts do not count). A player that never owned a
        /// counting structure is never defeated.
        public static void ApplyDefeat(WorldState state)
        {
            if (!state.types.anyStructure) return;
            byte[] ownedStructure = state.ownedStructure;
            byte[] defeated = state.defeated;
            int[] liveStructures = state.liveStructures;
            bool anyDefeated = false;
            for (int p = 0; p < state.playerCount; p++)
            {
                if (ownedStructure[p] == 1 && defeated[p] == 0 && liveStructures[p] == 0)
                {
                    defeated[p] = 1;
                    anyDefeated = true;
                }
            }
            if (!anyDefeated) return;
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] == 1 && defeated[state.owner[i]] == 1) FreeEntity(state, i);
            }
            ClearDanglingReferences(state);
        }

        /// At least one player is defeated and at most one team still has an undefeated player.
        /// TS parameter type World is WorldState in C# (conventions 4.1).
        public static bool IsMatchOver(WorldState world)
        {
            WorldState state = ToState(world);
            // JS: state.defeated.includes(1) on a Uint8Array.
            return Js.Includes(state.defeated, 1) && UndefeatedTeam(state) != SEVERAL_TEAMS;
        }

        /// The team id when the match is over and exactly one team has an undefeated player; otherwise -1.
        public static int WinnerTeam(WorldState world)
        {
            WorldState state = ToState(world);
            if (!Js.Includes(state.defeated, 1)) return NO_TEAM;
            int team = UndefeatedTeam(state);
            return team == SEVERAL_TEAMS ? NO_TEAM : team;
        }

        /// The team of all undefeated players; NO_TEAM when every player is defeated, SEVERAL_TEAMS when they differ.
        private static int UndefeatedTeam(WorldState state)
        {
            int[] teams = state.config.playerTeams;
            int team = NO_TEAM;
            for (int p = 0; p < state.playerCount; p++)
            {
                if (state.defeated[p] == 1) continue;
                if (team == NO_TEAM) team = teams[p];
                else if (teams[p] != team) return SEVERAL_TEAMS;
            }
            return team;
        }
    }
}
