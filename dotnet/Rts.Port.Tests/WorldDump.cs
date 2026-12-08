// The text form of a world's state, for comparing the C# port with the TypeScript simulation
// (docs/unity/port-conventions.md, section 9). It writes the same lines as dumpWorld in
// tools/port/world-dump.mjs: the same order, the same separators, numbers as decimal text, a line feed
// after every line. KEEP THE TWO FILES IN STEP: a change to one is a change to the other.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class WorldDump
    {
        /// One line per fact; every live entity on one line. Covers everything that HashWorld covers, plus the flow slot.
        public static string Dump(WorldState world)
        {
            WorldState state = WorldModule.ToState(world);
            StringBuilder text = new StringBuilder();
            Line(text, "tick " + N(state.tick));
            // JS: state.random >>> 0; the C# random state is a uint already.
            Line(text, "random " + N(state.random));
            Line(text, "highWater " + N(state.highWater));
            Line(text, "freeCount " + N(state.freeCount));
            Line(text, "free " + Join(state.freeStack, state.freeCount));
            Line(text, "pending " + N(state.pending.Count));
            foreach (Command command in state.pending)
            {
                string head = "p tick=" + N(command.tick) + " player=" + N(command.player) + " seq=" + N(command.seq) + " type=" + command.type;
                if (command.type == "build")
                {
                    Line(text, head + " typeIndex=" + N(command.typeIndex) + " tileX=" + N(command.tileX) + " tileY=" + N(command.tileY));
                }
                else if (command.type == "train")
                {
                    Line(text, head + " structure=" + N(command.structure) + " typeIndex=" + N(command.typeIndex));
                }
                else
                {
                    Line(text, head + " x=" + N(command.x) + " y=" + N(command.y) + " units=" + Join(command.units, command.units.Length));
                }
            }
            int players = state.playerCount;
            Line(
                text,
                "players credits=" + Join(state.credits, players) + " defeated=" + Join(state.defeated, players)
                    + " ownedStructure=" + Join(state.ownedStructure, players)
                    + " rejected=" + Join(state.rejected, players) + " liveStructures=" + Join(state.liveStructures, players));
            Line(text, "resources " + Join(state.resourceAmount, state.resourceCount));
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] != 1) continue;
                int slot = state.fieldSlot[i];
                int fieldGoal = slot == ConstantsModule.NO_FIELD ? ConstantsModule.NO_FIELD : state.flow.goalTiles[slot];
                StringBuilder queue = new StringBuilder();
                for (int k = 0; k < state.queueLength[i]; k++)
                {
                    if (k > 0) queue.Append(',');
                    queue.Append(N(state.queueType[i * ConstantsModule.QUEUE_LIMIT + k]));
                }
                StringBuilder entity = new StringBuilder();
                entity.Append("e ").Append(N(i));
                entity.Append(" type=").Append(N(state.typeIndex[i]));
                entity.Append(" owner=").Append(N(state.owner[i]));
                entity.Append(" x=").Append(N(state.x[i]));
                entity.Append(" y=").Append(N(state.y[i]));
                entity.Append(" facing=").Append(N(state.facing[i]));
                entity.Append(" hp=").Append(N(state.hp[i]));
                entity.Append(" state=").Append(N(state.state[i]));
                entity.Append(" order=").Append(N(state.order[i]));
                entity.Append(" goalX=").Append(N(state.goalX[i]));
                entity.Append(" goalY=").Append(N(state.goalY[i]));
                entity.Append(" arrive=").Append(N(state.arriveRadius[i]));
                entity.Append(" slot=").Append(N(slot));
                entity.Append(" fieldGoal=").Append(N(fieldGoal));
                entity.Append(" target=").Append(N(state.target[i]));
                entity.Append(" cooldown=").Append(N(state.cooldown[i]));
                entity.Append(" chaseBest=").Append(N(state.chaseBest[i]));
                entity.Append(" chaseStall=").Append(N(state.chaseStall[i]));
                entity.Append(" ignored=").Append(N(state.ignoredTarget[i]));
                entity.Append(" construction=").Append(N(state.constructionLeft[i]));
                entity.Append(" cargo=").Append(N(state.cargo[i]));
                entity.Append(" hstate=").Append(N(state.harvestState[i]));
                entity.Append(" htimer=").Append(N(state.harvestTimer[i]));
                entity.Append(" hnode=").Append(N(state.harvestNode[i]));
                entity.Append(" hdock=").Append(N(state.harvestDock[i]));
                entity.Append(" qlen=").Append(N(state.queueLength[i]));
                entity.Append(" qtimer=").Append(N(state.queueTimer[i]));
                entity.Append(" queue=").Append(queue.ToString());
                Line(text, entity.ToString());
            }
            Line(text, "hash " + N(HashModule.HashWorld(world)));
            return text.ToString();
        }

        private static void Line(StringBuilder text, string line)
        {
            text.Append(line).Append('\n');
        }

        /// A whole number as JavaScript prints it: decimal digits, a minus sign when negative.
        private static string N(long value)
        {
            return value.ToString(CultureInfo.InvariantCulture);
        }

        /// JS: Array.from(array.subarray(0, count)).join(',')
        private static string Join(int[] array, int count)
        {
            StringBuilder text = new StringBuilder();
            for (int i = 0; i < count; i++)
            {
                if (i > 0) text.Append(',');
                text.Append(N(array[i]));
            }
            return text.ToString();
        }

        private static string Join(byte[] array, int count)
        {
            StringBuilder text = new StringBuilder();
            for (int i = 0; i < count; i++)
            {
                if (i > 0) text.Append(',');
                text.Append(N(array[i]));
            }
            return text.ToString();
        }
    }
}
