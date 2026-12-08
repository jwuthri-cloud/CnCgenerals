// Port of src/scenario/index.ts (docs/unity/port-conventions.md).
// The re-exports of index.ts (buildScenario, Scenario, ScenarioOptions, ScenarioSpawn) have no C# twin:
// callers use BuildModule.BuildScenario and the classes of BuildModule.cs (conventions 2).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using static Rts.Sim.WorldModule;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.CommandsModule;
using static Rts.Data.IndexModule;

namespace Rts.Scenarios
{
    public static class IndexModule
    {
        public static WorldState StartScenario(Scenario scenario)
        {
            // Two constants: the compiler sees the branch as unreachable (warning CS0162). Kept as in the TS.
            if (TILE != FP_ONE)
            {
                throw new SimException("data tile size " + TILE + " does not match the simulation's FP_ONE " + FP_ONE);
            }
            WorldState world = CreateWorld(scenario.config);
            for (int expectedIndex = 0; expectedIndex < scenario.spawns.Count; expectedIndex++)
            {
                ScenarioSpawn spawn = scenario.spawns[expectedIndex];
                int index = SpawnUnit(world, spawn.typeIndex, spawn.owner, spawn.x, spawn.y);
                // Commands refer to units by entity index, computed before the world existed.
                if (index != expectedIndex)
                {
                    throw new SimException(
                        "spawn " + expectedIndex + " got entity index " + index + "; scenario commands assume index " + expectedIndex);
                }
            }
            // IssueCommand schedules a copy and does not change the list. Called with its class name (conventions 10.13).
            foreach (Command command in scenario.commands) CommandsModule.IssueCommand(world, command);
            return world;
        }
    }
}
