// Port of src/ai/index.ts (docs/unity/port-conventions.md).
// Public entry of the scripted computer player (docs/spike/match-spec.md, section 7).
// The re-exports of index.ts (THINK_INTERVAL, createAiBrain, AiBrain, AiProfile, Doctrine,
// IssueCommand) get no C# twin: callers use BrainModule and the types of BrainModule.cs.
// The type AiPlayer is declared once, in Rts.Matches (conventions section 10.1).
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Ai.BrainModule;
using Rts.Sim;
using Rts.Matches; // AiPlayer, AiOptions (conventions section 10.1)

namespace Rts.Ai
{
    public static class IndexModule
    {
        /// A computer player that issues its commands to the world with issueCommand.
        public static AiPlayer CreateAiPlayer(AiOptions options)
        {
            AiBrain brain = CreateAiBrain(options);
            // Inside namespace Rts.Ai the simple name IssueCommand is the delegate type of
            // BrainModule.cs, so the simulation's function is named with its class.
            return new AiPlayer
            {
                player = brain.player,
                Think = world => brain.Think(world, CommandsModule.IssueCommand),
            };
        }
    }
}
