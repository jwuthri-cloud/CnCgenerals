// Port of src/play/snapshot.ts (docs/unity/port-conventions.md).
// The world after a tick, as the page sees it (play-spec section 7): one row per live entity,
// in ascending entity index, in new typed arrays that can be transferred to the page.
// C#: the typed arrays are plain arrays (conventions 12.4), new ones for every snapshot, or those of a spare snapshot.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using Rts.Sim;
using static Rts.Sim.ConstantsModule;
using static Rts.Sim.InspectModule;
using static Rts.Sim.PowerModule;
using static Rts.Sim.CaptureModule;
using static Rts.Sim.ProductionModule;
using static Rts.Sim.VisionModule;
using static Rts.Play.ProtocolModule;

namespace Rts.Play
{
    public static class SnapshotModule
    {
        private const int NO_ROW = -1;

        public static Snapshot TakeSnapshot(Session session)
        {
            return TakeSnapshot(session, null);
        }

        /// C# only: TakeSnapshot that writes into the arrays of `spare`, an older snapshot that nobody reads any more,
        /// where their length fits (the Unity build's sim thread hands them back; play-worker.ts transfers its buffers
        /// instead). The result is a new Snapshot object with the same values as TakeSnapshot(session). memory,
        /// superweapons and strikes are always new: the HUD keeps an old snapshot's superweapons for its warnings.
        public static Snapshot TakeSnapshot(Session session, Snapshot spare)
        {
            WorldState world = session.world;
            int[] rowOf = Js.Filled(world.highWater, NO_ROW);
            int count = 0;
            for (int i = 0; i < world.highWater; i++)
            {
                if (world.alive[i] == 1) rowOf[i] = count++;
            }
            Snapshot snapshot = new Snapshot
            {
                tick = world.tick,
                over = session.over,
                count = count,
                id = Reuse(spare?.id, count),
                serial = Reuse(spare?.serial, count),
                typeIndex = Reuse(spare?.typeIndex, count),
                owner = Reuse(spare?.owner, count),
                state = Reuse(spare?.state, count),
                x = Reuse(spare?.x, count),
                y = Reuse(spare?.y, count),
                facing = Reuse(spare?.facing, count),
                hp = Reuse(spare?.hp, count),
                targetRow = Reuse(spare?.targetRow, count),
                constructionLeft = Reuse(spare?.constructionLeft, count),
                cargo = Reuse(spare?.cargo, count),
                queueLength = Reuse(spare?.queueLength, count),
                // WriteRow writes only the used entries of a row: a reused array is cleared first.
                queueTypes = Cleared(Reuse(spare?.queueTypes, count * QUEUE_LIMIT)), // count <= 65535 (the session checks the capacity): int
                queueTicksLeft = Reuse(spare?.queueTicksLeft, count),
                credits = CopyInto(spare?.credits, world.credits),
                rejected = CopyInto(spare?.rejected, world.rejected),
                defeated = CopyInto(spare?.defeated, world.defeated),
                resourceAmount = CopyInto(spare?.resourceAmount, world.resourceAmount),
                unitCosts = UnitCostsOf(session, spare?.unitCosts),
                upgrades = UpgradesOf(session, spare?.upgrades),
                maxHp = Reuse(spare?.maxHp, count),
                air = Reuse(spare?.air, count),
                freePads = Reuse(spare?.freePads, count),
                level = Reuse(spare?.level, count),
                rally = Reuse(spare?.rally, count * 2),
                // WritePath writes only the used steps of a row: a reused array is cleared first.
                path = Cleared(Reuse(spare?.path, count * PATH_FIELDS)),
                vision = Reuse(spare?.vision, world.credits.Length * world.config.map.width * world.config.map.height),
                memory = MemoryOf(session),
                power = PowerOf(session, spare?.power),
                points = PointsOf(session, spare?.points),
                superweapons = SuperweaponsOf(session),
                strikes = StrikesOf(session),
                ranks = RanksOf(session),
                powers = PowerStatesOf(session),
                boosts = BoostsOf(session),
                zones = ZonesOf(session),
            };
            if (world.config.superweapons == false) snapshot.superweaponsOff = true;
            for (int i = 0; i < world.highWater; i++)
            {
                int row = rowOf[i];
                if (row != NO_ROW) WriteRow(snapshot, session, i, row, rowOf);
            }
            WriteVision(world, snapshot.vision);
            return snapshot;
        }

        /// `old` when it has `length` entries (every entry is written again), else a new array.
        private static T[] Reuse<T>(T[] old, int length)
        {
            return old != null && old.Length == length ? old : new T[length];
        }

        private static byte[] Cleared(byte[] array)
        {
            Array.Clear(array, 0, array.Length);
            return array;
        }

        private static int[] Cleared(int[] array)
        {
            Array.Clear(array, 0, array.Length);
            return array;
        }

        /// Js.Copy(source), into `old` when its length fits.
        private static int[] CopyInto(int[] old, int[] source)
        {
            int[] copy = Reuse(old, source.Length);
            Array.Copy(source, copy, source.Length);
            return copy;
        }

        private static byte[] CopyInto(byte[] old, byte[] source)
        {
            byte[] copy = Reuse(old, source.Length);
            Array.Copy(source, copy, source.Length);
            return copy;
        }

        /// Every live superweapon structure, SUPERWEAPON_FIELDS numbers each (section 3.6: public).
        private static int[] SuperweaponsOf(Session session)
        {
            WorldState world = session.world;
            List<int> rows = new List<int>();
            for (int i = 0; i < world.highWater; i++)
            {
                if (world.alive[i] != 1 || world.config.unitTypes[world.typeIndex[i]].structure?.superweapon == null) continue;
                int charge = SuperweaponsModule.SuperweaponCharge(world, i);
                int building = world.constructionLeft[i];
                int paused = building == 0 && charge > 0 && GetPowerStatus(world, world.owner[i]).switchedOff == 1 ? 1 : 0;
                rows.Add(i);
                rows.Add(world.owner[i]);
                rows.Add(world.typeIndex[i]);
                rows.Add(charge);
                rows.Add(paused);
                rows.Add(building);
            }
            return rows.ToArray();
        }

        /// Merit, rank and command points of every player, RANK_FIELDS numbers each.
        private static int[] RanksOf(Session session)
        {
            WorldState world = session.world;
            int players = world.credits.Length;
            int[] list = new int[players * RANK_FIELDS];
            for (int p = 0; p < players; p++)
            {
                list[p * RANK_FIELDS] = world.merit[p];
                list[p * RANK_FIELDS + 1] = PowersModule.PlayerRank(world, p);
                list[p * RANK_FIELDS + 2] = PowersModule.CommandPoints(world, p);
            }
            return list;
        }

        /// Owned flag and cooldown of every player's every power, POWER_STATE_FIELDS numbers each.
        private static int[] PowerStatesOf(Session session)
        {
            WorldState world = session.world;
            int players = world.credits.Length;
            int count = world.config.powers == null ? 0 : world.config.powers.Length;
            int[] list = new int[players * count * POWER_STATE_FIELDS];
            for (int p = 0; p < players; p++)
            {
                for (int k = 0; k < count; k++)
                {
                    int at = (p * count + k) * POWER_STATE_FIELDS;
                    list[at] = PowersModule.OwnsPower(world, p, k) ? 1 : 0;
                    list[at + 1] = PowersModule.PowerCooldown(world, p, k);
                }
            }
            return list;
        }

        /// Ticks left of every player's boosts, BOOST_STATS numbers each.
        private static int[] BoostsOf(Session session)
        {
            WorldState world = session.world;
            int players = world.credits.Length;
            int[] list = new int[players * BOOST_STATS];
            if (world.config.powers == null || world.config.powers.Length == 0) return list;
            for (int p = 0; p < players; p++)
            {
                for (int b = 0; b < BOOST_STATS; b++) list[p * BOOST_STATS + b] = PowersModule.BoostTicksLeft(world, p, b);
            }
            return list;
        }

        /// The power effects at a point, ZONE_FIELDS numbers each, in cast order.
        private static int[] ZonesOf(Session session)
        {
            WorldState world = session.world;
            PowerZone[] zones = PowersModule.PowerZones(world);
            int[] list = new int[zones.Length * ZONE_FIELDS];
            for (int k = 0; k < zones.Length; k++)
            {
                PowerZone z = zones[k];
                int at = k * ZONE_FIELDS;
                list[at] = z.player;
                list[at + 1] = z.power;
                list[at + 2] = z.x;
                list[at + 3] = z.y;
                list[at + 4] = z.endTick - world.tick;
                list[at + 5] = world.tick - z.startTick;
            }
            return list;
        }

        /// The superweapon uses under way, STRIKE_FIELDS numbers each.
        private static int[] StrikesOf(Session session)
        {
            WorldState world = session.world;
            SuperweaponStrike[] strikes = SuperweaponsModule.SuperweaponStrikes(world);
            int[] list = new int[strikes.Length * STRIKE_FIELDS];
            for (int k = 0; k < strikes.Length; k++)
            {
                SuperweaponStrike s = strikes[k];
                int at = k * STRIKE_FIELDS;
                list[at] = s.player;
                list[at + 1] = s.typeIndex;
                list[at + 2] = s.x;
                list[at + 3] = s.y;
                list[at + 4] = s.nextTick - world.tick;
                list[at + 5] = s.shotsLeft;
            }
            return list;
        }

        /// The power of every player, POWER_FIELDS numbers each.
        private static int[] PowerOf(Session session, int[] spare)
        {
            WorldState world = session.world;
            int players = world.credits.Length;
            int[] power = Reuse(spare, players * POWER_FIELDS);
            for (int player = 0; player < players; player++)
            {
                PowerStatus s = GetPowerStatus(world, player);
                int at = player * POWER_FIELDS;
                power[at] = s.supply;
                power[at + 1] = s.demand;
                power[at + 2] = s.level;
                power[at + 3] = s.effective;
                power[at + 4] = s.graceLeft;
                power[at + 5] = s.speed;
                power[at + 6] = s.switchedOff;
            }
            return power;
        }

        /// Every capture point, POINT_FIELDS numbers each.
        private static int[] PointsOf(Session session, int[] spare)
        {
            WorldState world = session.world;
            int[] points = Reuse(spare, world.pointCount * POINT_FIELDS);
            for (int k = 0; k < world.pointCount; k++)
            {
                PointStatus s = GetPointStatus(world, k);
                int at = k * POINT_FIELDS;
                points[at] = s.kind;
                points[at + 1] = s.tileX;
                points[at + 2] = s.tileY;
                points[at + 3] = s.owner;
                points[at + 4] = s.progress;
                points[at + 5] = s.needed;
                points[at + 6] = s.captor;
            }
            return points;
        }

        /// The research state of every upgrade for every player, upgrades numbers per player.
        private static byte[] UpgradesOf(Session session, byte[] spare)
        {
            WorldState world = session.world;
            int players = world.credits.Length;
            int count = world.config.upgrades?.Length ?? 0;
            byte[] states = Reuse(spare, players * count);
            for (int p = 0; p < players; p++)
            {
                for (int u = 0; u < count; u++) states[p * count + u] = (byte)UpgradesModule.ResearchState(world, p, u);
            }
            return states;
        }

        /// What each type costs each player now, types numbers per player.
        private static int[] UnitCostsOf(Session session, int[] spare)
        {
            WorldState world = session.world;
            int players = world.credits.Length;
            int types = world.config.unitTypes.Length;
            int[] costs = Reuse(spare, players * types);
            for (int p = 0; p < players; p++)
            {
                // C#: TrainCost, the body of InspectModule.UnitCost without its checks (p and t are in range here), whose
                // labels would make two strings per call: players * types of them for every snapshot.
                for (int t = 0; t < types; t++) costs[p * types + t] = ProductionModule.TrainCost(world, p, t);
            }
            return costs;
        }

        /// The remembered structures of every player, MEMORY_FIELDS numbers each.
        private static int[] MemoryOf(Session session)
        {
            WorldState world = session.world;
            int players = world.credits.Length;
            int total = 0;
            for (int player = 0; player < players; player++) total += RememberedStructures(world, player).Count;
            int[] memory = new int[total * MEMORY_FIELDS];
            int at = 0;
            for (int player = 0; player < players; player++)
            {
                foreach (StructureMemory m in RememberedStructures(world, player))
                {
                    memory[at] = player;
                    memory[at + 1] = m.entity;
                    // Int32Array.set of a serial: below 2^31 in any match (one index used 2^31 times cannot happen).
                    memory[at + 2] = (int)m.serial;
                    memory[at + 3] = m.typeIndex;
                    memory[at + 4] = m.owner;
                    memory[at + 5] = m.x;
                    memory[at + 6] = m.y;
                    memory[at + 7] = m.hp;
                    memory[at + 8] = m.constructionLeft;
                    at += MEMORY_FIELDS;
                }
            }
            return memory;
        }

        /// Snapshot.path of entity i at row `row` (snapshot.ts writePath).
        private static void WritePath(int[] path, WorldState world, uint[] serial, int i, int row)
        {
            int at = row * PATH_FIELDS;
            int n = 0;
            void Add(int kind, int x, int y)
            {
                path[at + 1 + 3 * n] = kind;
                path[at + 2 + 3 * n] = x;
                path[at + 3 + 3 * n] = y;
                n += 1;
            }
            int order = world.order[i];
            if (order == ORDER_ATTACK)
            {
                int j = world.attackTarget[i];
                Add(order, world.x[j], world.y[j]);
            }
            else if (order == ORDER_HOLD)
            {
                Add(order, world.x[i], world.y[i]);
            }
            else if (order != ORDER_NONE)
            {
                Add(order == ORDER_MOVE && world.capturePoint[i] != NO_POINT ? PATH_CAPTURE : order, world.goalX[i], world.goalY[i]);
                if (order == ORDER_PATROL) Add(order, world.patrolX[i], world.patrolY[i]);
            }
            for (int k = i * WAYPOINT_LIMIT; k < i * WAYPOINT_LIMIT + world.wpCount[i]; k++)
            {
                int kind = world.wpOrder[k];
                int target = world.wpRef[k];
                if (kind != WAYPOINT_ATTACK) Add(kind == WAYPOINT_CAPTURE ? PATH_CAPTURE : kind, world.wpX[k], world.wpY[k]);
                // TS compares the serial with the Int32Array entry; serials stay far below 2^31.
                else if (world.alive[target] == 1 && unchecked((int)serial[target]) == world.wpX[k]) Add(ORDER_ATTACK, world.x[target], world.y[target]);
            }
            path[at] = n;
        }

        /// The narrowing stores are plain checked casts (play decision 26): the session refuses a world
        /// with more than 65535 entity indices and match data with more than 255 types; a queue holds at
        /// most QUEUE_LIMIT entries of a type index.
        private static void WriteRow(Snapshot snapshot, Session session, int i, int row, int[] rowOf)
        {
            WorldState world = session.world;
            snapshot.id[row] = (ushort)i;
            snapshot.serial[row] = session.serial[i];
            snapshot.typeIndex[row] = (byte)world.typeIndex[i];
            snapshot.owner[row] = world.owner[i];
            snapshot.state[row] = world.state[i];
            snapshot.x[row] = world.x[i];
            snapshot.y[row] = world.y[i];
            snapshot.facing[row] = world.facing[i];
            snapshot.hp[row] = world.hp[i];
            snapshot.maxHp[row] = UpgradesModule.EntityMaxHp(world, i);
            snapshot.air[row] = world.airState[i];
            // JS: a Uint8Array store wraps; free pads are 0..16.
            snapshot.freePads[row] = (byte)AirModule.FreePads(world, i);
            snapshot.level[row] = UpgradesModule.EntityLevel(world, i);
            snapshot.rally[row * 2] = world.rallyX[i];
            snapshot.rally[row * 2 + 1] = world.rallyY[i];
            WritePath(snapshot.path, world, session.serial, i, row);
            snapshot.targetRow[row] = TargetRowOf(world.tick, i, EntityTarget(world, i), rowOf);
            snapshot.constructionLeft[row] = world.constructionLeft[i];
            snapshot.cargo[row] = world.cargo[i];
            int length = ProductionQueueLength(world, i);
            snapshot.queueLength[row] = (byte)length;
            for (int slot = 0; slot < length; slot++)
            {
                snapshot.queueTypes[row * QUEUE_LIMIT + slot] = (byte)ProductionQueueEntry(world, i, slot);
            }
            snapshot.queueTicksLeft[row] = ProductionTicksLeft(world, i);
        }

        /// The simulation clears every target that points at a freed index, so a target is always a live row.
        private static int TargetRowOf(int tick, int entity, int target, int[] rowOf)
        {
            if (target == NO_ROW) return NO_ROW;
            int row = target < rowOf.Length ? rowOf[target] : NO_ROW;
            if (row == NO_ROW) throw new SimException("snapshot at tick " + tick + ": entity " + entity + " targets entity " + target + ", which is not alive");
            return row;
        }

        // TS snapshotBuffers(snapshot): the buffers of a snapshot, for the transfer list of postMessage.
        // Not ported (conventions 12.4): C# arrays have no transferable buffers, and no other thread takes them.
    }
}
