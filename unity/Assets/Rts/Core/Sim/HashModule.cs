// Port of src/sim/hash.ts (docs/unity/port-conventions.md).
// World hash: FNV-1a (32-bit) over the bytes of every value that can change future ticks.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.CommandsModule;
using static Rts.Sim.WorldModule;

namespace Rts.Sim
{
    public static class HashModule
    {
        private const uint FNV_OFFSET_BASIS = 0x811c9dc5; // > int.MaxValue: must be uint
        private const uint FNV_PRIME = 0x01000193;

        /// Mixes the four bytes of a 32-bit integer (low byte first) into the hash.
        /// `value` is a long so that a negative int (-1), the uint random state and any command
        /// seq pass without a cast; Js.ToUint32 gives the bits of JS ToInt32 / ToUint32 for any
        /// value in [-2^31, 2^32). JS: Math.imul on the FNV state; uint * uint wraps the same way.
        private static uint MixWord(uint hash, long value)
        {
            uint v = Js.ToUint32(value);
            uint h = unchecked((hash ^ (v & 0xffu)) * FNV_PRIME);
            h = unchecked((h ^ ((v >> 8) & 0xffu)) * FNV_PRIME);
            h = unchecked((h ^ ((v >> 16) & 0xffu)) * FNV_PRIME);
            return unchecked((h ^ (v >> 24)) * FNV_PRIME);
        }

        /// Covers the tick, the random state, the entity allocator (high-water mark and free stack),
        /// the pending commands, and for each live entity by ascending index: index, type, owner,
        /// position, facing, hit points, state, order, goal, arrival radius, flow field goal tile,
        /// target, cooldown, chase progress and ignored target. The flow cache content is not hashed: a field is a pure function of
        /// the blocked tiles and its goal tile.
        ///
        /// In a world that uses a match feature (section 4.10), the match state follows: per player
        /// the credits, defeat, has-owned-a-structure and rejected counters; the node amounts; and per
        /// live entity the construction time left, cargo, harvester state, timer, node and drop-off,
        /// the production queue with its timer, XP, build progress, still-since tick and last combat tick;
        /// the power deficit ticks per player; and the units trained per player
        /// and type (production learning). A world without match features hashes as before.
        public static uint HashWorld(WorldState world)
        {
            WorldState state = ToState(world);
            uint h = FNV_OFFSET_BASIS;
            h = MixWord(h, state.tick);
            h = MixWord(h, state.random);
            h = MixWord(h, state.highWater);
            h = MixWord(h, state.freeCount);
            for (int k = 0; k < state.freeCount; k++) h = MixWord(h, state.freeStack[k]);
            h = MixPending(h, state);
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] == 1) h = MixEntity(h, state, i);
            }
            if (state.matchRules) h = MixMatchState(h, state);
            // JS: h >>> 0; h is already a uint.
            return h;
        }

        private static uint MixMatchState(uint hash, WorldState state)
        {
            uint h = hash;
            for (int p = 0; p < state.playerCount; p++)
            {
                h = MixWord(h, state.credits[p]);
                h = MixWord(h, state.defeated[p]);
                h = MixWord(h, state.ownedStructure[p]);
                h = MixWord(h, state.rejected[p]);
                h = MixWord(h, state.powerDeficitTicks[p]);
            }
            for (int k = 0; k < state.trained.Length; k++) h = MixWord(h, state.trained[k]);
            for (int k = 0; k < state.researched.Length; k++) h = MixWord(h, state.researched[k]);
            for (int n = 0; n < state.resourceCount; n++) h = MixWord(h, state.resourceAmount[n]);
            for (int k = 0; k < state.pointCount; k++)
            {
                h = MixWord(h, state.pointOwner[k]);
                h = MixWord(h, state.pointProgress[k]);
                h = MixWord(h, state.pointCaptor[k]);
                h = MixWord(h, state.pointCaptorHp[k]);
                h = MixWord(h, state.pointClaimed[k]);
            }
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] == 1) h = MixEntityMatchState(h, state, i);
            }
            if (state.types.anySuperweapon)
            {
                for (int i = 0; i < state.highWater; i++)
                {
                    if (state.alive[i] == 1) h = MixWord(h, state.swCharge[i]);
                }
                h = MixWord(h, state.strikes.Count);
                foreach (Strike s in state.strikes)
                {
                    h = MixWord(h, s.player);
                    h = MixWord(h, s.source);
                    h = MixWord(h, s.typeIndex);
                    h = MixWord(h, s.x);
                    h = MixWord(h, s.y);
                    h = MixWord(h, s.anchor);
                    h = MixWord(h, s.nextTick);
                    h = MixWord(h, s.shotsLeft);
                }
            }
            if (state.powerCount > 0) h = MixPowers(h, state);
            return h;
        }

        /// Rank powers (PowersModule): per player its merit; the bought flags and ready ticks; the boosts; per live entity its jam and leave ticks; the effects at a point.
        private static uint MixPowers(uint hash, WorldState state)
        {
            uint h = hash;
            for (int p = 0; p < state.playerCount; p++) h = MixWord(h, state.merit[p]);
            for (int k = 0; k < state.powerOwned.Length; k++)
            {
                h = MixWord(h, state.powerOwned[k]);
                h = MixWord(h, state.powerReady[k]);
            }
            for (int k = 0; k < state.boostUntil.Length; k++)
            {
                h = MixWord(h, state.boostUntil[k]);
                h = MixWord(h, state.boostAmount[k]);
            }
            for (int i = 0; i < state.highWater; i++)
            {
                if (state.alive[i] != 1) continue;
                h = MixWord(h, state.jamUntil[i]);
                h = MixWord(h, state.leaveTick[i]);
            }
            h = MixWord(h, state.zones.Count);
            foreach (Zone z in state.zones)
            {
                h = MixWord(h, z.player);
                h = MixWord(h, z.power);
                h = MixWord(h, z.x);
                h = MixWord(h, z.y);
                h = MixWord(h, z.startTick);
                h = MixWord(h, z.endTick);
                h = MixWord(h, z.nextTick);
            }
            return h;
        }

        private static uint MixEntityMatchState(uint hash, WorldState state, int i)
        {
            uint h = MixWord(hash, i);
            h = MixWord(h, state.constructionLeft[i]);
            h = MixWord(h, state.cargo[i]);
            h = MixWord(h, state.harvestState[i]);
            h = MixWord(h, state.harvestTimer[i]);
            h = MixWord(h, state.harvestNode[i]);
            h = MixWord(h, state.harvestDock[i]);
            int length = state.queueLength[i];
            h = MixWord(h, length);
            h = MixWord(h, state.queueTimer[i]);
            // i <= 65534: i * QUEUE_LIMIT + k <= 327,674 fits an int.
            for (int k = 0; k < length; k++) h = MixWord(h, state.queueType[i * QUEUE_LIMIT + k]);
            h = MixWord(h, state.xp[i]);
            h = MixWord(h, state.buildProgress[i]);
            h = MixWord(h, state.stillSince[i]);
            if (state.pointCount > 0) h = MixWord(h, state.capturePoint[i]);
            if (state.types.anyAir)
            {
                h = MixWord(h, state.airState[i]);
                h = MixWord(h, state.ammo[i]);
                h = MixWord(h, state.home[i]);
                h = MixWord(h, state.pad[i]);
                h = MixWord(h, state.rearmTimer[i]);
                h = MixWord(h, state.running[i]);
                h = MixWord(h, state.runStepX[i]);
                h = MixWord(h, state.runStepY[i]);
            }
            // Only a set rally point is hashed, so a match without rally commands keeps its hashes.
            if (state.rallyX[i] != NO_RALLY)
            {
                h = MixWord(h, state.rallyX[i]);
                h = MixWord(h, state.rallyY[i]);
            }
            return MixWord(h, state.lastCombatTick[i]);
        }

        private static uint MixPending(uint hash, WorldState state)
        {
            uint h = MixWord(hash, state.pending.Count);
            foreach (Command command in state.pending)
            {
                h = MixWord(h, command.tick);
                h = MixWord(h, command.player);
                h = MixWord(h, command.seq);
                h = MixWord(h, CommandTypeCode(command.type));
                if (command.type == "build")
                {
                    h = MixWord(h, command.typeIndex);
                    h = MixWord(h, command.tileX);
                    h = MixWord(h, command.tileY);
                }
                else if (command.type == "train")
                {
                    h = MixWord(h, command.structure);
                    h = MixWord(h, command.typeIndex);
                }
                else if (command.type == "cancel")
                {
                    h = MixWord(h, command.structure);
                    h = MixWord(h, command.slot);
                }
                else if (command.type == "rally" || command.type == "fire")
                {
                    h = MixWord(h, command.structure);
                    h = MixWord(h, command.x);
                    h = MixWord(h, command.y);
                }
                else if (command.type == "capture")
                {
                    h = MixWord(h, command.point);
                    h = MixWord(h, command.units.Length);
                    foreach (int unit in command.units) h = MixWord(h, unit);
                }
                else if (command.type == "attack")
                {
                    h = MixWord(h, command.target);
                    h = MixUnits(h, command.units);
                }
                else if (command.type == "hold")
                {
                    h = MixUnits(h, command.units);
                }
                else if (command.type == "buyPower")
                {
                    h = MixWord(h, command.power);
                }
                else if (command.type == "cast")
                {
                    h = MixWord(h, command.power);
                    h = MixWord(h, command.x);
                    h = MixWord(h, command.y);
                    h = MixUnits(h, command.units);
                }
                else if (command.type == "waypoint")
                {
                    h = MixWord(h, command.order);
                    h = MixWord(h, command.x);
                    h = MixWord(h, command.y);
                    h = MixWord(h, command.target);
                    h = MixUnits(h, command.units);
                }
                else
                {
                    h = MixWord(h, command.x);
                    h = MixWord(h, command.y);
                    h = MixWord(h, command.units.Length);
                    foreach (int unit in command.units) h = MixWord(h, unit);
                }
            }
            return h;
        }

        private static uint MixUnits(uint hash, int[] units)
        {
            uint h = MixWord(hash, units.Length);
            foreach (int unit in units) h = MixWord(h, unit);
            return h;
        }

        /// Only set order state is hashed (an attack target, a patrol's other end, queued orders), so that a
        /// world without those orders hashes as before.
        private static uint MixOrderState(uint hash, WorldState state, int i)
        {
            uint h = hash;
            if (state.attackTarget[i] != NO_ENTITY) h = MixWord(h, state.attackTarget[i]);
            if (state.order[i] == ORDER_PATROL)
            {
                h = MixWord(h, state.patrolX[i]);
                h = MixWord(h, state.patrolY[i]);
            }
            int count = state.wpCount[i];
            if (count > 0)
            {
                h = MixWord(h, count);
                for (int k = i * WAYPOINT_LIMIT; k < i * WAYPOINT_LIMIT + count; k++)
                {
                    h = MixWord(h, state.wpOrder[k]);
                    h = MixWord(h, state.wpX[k]);
                    h = MixWord(h, state.wpY[k]);
                    h = MixWord(h, state.wpRef[k]);
                }
            }
            return h;
        }

        private static uint MixEntity(uint hash, WorldState state, int i)
        {
            int slot = state.fieldSlot[i];
            uint h = MixWord(hash, i);
            h = MixWord(h, state.typeIndex[i]);
            h = MixWord(h, state.owner[i]);
            h = MixWord(h, state.x[i]);
            h = MixWord(h, state.y[i]);
            h = MixWord(h, state.facing[i]);
            h = MixWord(h, state.hp[i]);
            h = MixWord(h, state.state[i]);
            h = MixWord(h, state.order[i]);
            h = MixWord(h, state.goalX[i]);
            h = MixWord(h, state.goalY[i]);
            h = MixWord(h, state.arriveRadius[i]);
            h = MixWord(h, slot == NO_FIELD ? NO_FIELD : state.flow.goalTiles[slot]);
            h = MixWord(h, state.target[i]);
            h = MixWord(h, state.cooldown[i]);
            h = MixWord(h, state.chaseBest[i]);
            h = MixWord(h, state.chaseStall[i]);
            h = MixWord(h, state.ignoredTarget[i]);
            return MixOrderState(h, state, i);
        }
    }
}
