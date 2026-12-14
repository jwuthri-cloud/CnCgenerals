// Port of src/sim/step.ts (docs/unity/port-conventions.md).
// One simulation tick, in the order of match contract section 4.9 (power before construction,
// milestone-1 section 3.1; repairs after the deaths; capture points after the repairs, section
// 3.7; income buildings after the capture points, section 3.10; superweapons after combat,
// section 3.6; last: vision).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.AirModule;
using static Rts.Sim.CaptureModule;
using static Rts.Sim.CommandsModule;
using static Rts.Sim.CombatModule;
using static Rts.Sim.DeathsModule;
using static Rts.Sim.DefeatModule;
using static Rts.Sim.GroundModule;
using static Rts.Sim.HarvestersModule;
using static Rts.Sim.MovementModule;
using static Rts.Sim.PowerModule;
using static Rts.Sim.ProductionModule;
using static Rts.Sim.RepairModule;
using static Rts.Sim.SpatialModule;
using static Rts.Sim.TargetingModule;
using static Rts.Sim.VisionModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class StepModule
    {
        public static void Step(WorldState world)
        {
            WorldState state = ToState(world);
            // The arrays are never replaced, so reading them before RunCommands is safe.
            byte[] alive = state.alive;
            ushort[] typeIndex = state.typeIndex;
            byte[] owner = state.owner;
            int[] x = state.x;
            int[] y = state.y;
            RunCommands(state);
            UpdatePower(state);
            AdvanceStructures(state);
            ApplyGroundChange(state);
            AdvanceHarvesters(state);
            RebuildGrid(state.grid, alive, typeIndex, owner, x, y, state.highWater);
            RebuildGrid(state.acquisitionGrid, alive, typeIndex, owner, x, y, state.highWater);
            AcquireTargets(state);
            ResolveCombat(state);
            AdvanceAir(state);
            SuperweaponsModule.AdvanceSuperweapons(state);
            PowersModule.AdvancePowers(state);
            MoveUnits(state);
            RemoveDead(state);
            ApplyRepairs(state);
            AdvanceCapture(state);
            IncomeModule.PayIncome(state);
            ApplyDefeat(state);
            // Plain int: a checked build throws only after 2^31 - 1 ticks.
            state.tick += 1;
            UpdateVision(state);
        }
    }
}
