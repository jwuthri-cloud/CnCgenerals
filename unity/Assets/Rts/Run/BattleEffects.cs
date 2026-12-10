// Shot flashes, smoke and death bursts as camera-facing marks of the overlay (docs/unity/unity-layer.md, sections 7.4
// and 7.6). Hand-written. The schedule is that of src/render/fx/particles.ts: 8 slots (src/web/play-page.ts:53), even
// slots flash, odd slots smoke, a scan of the attackers and a relocation of each slot every 250 ms. The aim is aimOf of
// src/render/match/feed.ts. The look (one quad per flash or puff, sizes, colours, lives) and the death bursts are new:
// the first version has no particle system. No random source: the same snapshots and steps give the same marks.
using System;
using System.Collections.Generic;
using Rts.Play;
using Rts.Sim;
using static Rts.Play.JsNumber;
using static Rts.Sim.ConstantsModule;

namespace Rts.Run
{
    /// One death that the viewer saw (BattleEffects.OnSnapshot), for the effects of the view layer.
    public sealed class DeathEvent
    {
        public double x;        // world units
        public double z;
        public double size;     // the unit's diameter or the structure's footprint, world units
        public bool structure;
    }

    /// Shot flashes, smoke and death bursts as camera-facing quads. No random source: the same snapshots and steps
    /// give the same marks.
    public sealed class BattleEffects
    {
        private const int NO_EFFECT = 0;
        private const int FLASH = 1;
        private const int SMOKE = 2;
        private const int DEATH = 3;
        /// feed.ts:30.
        private const double RADIANS_PER_FACING = (2 * PI) / 1024;
        private const double MS_PER_SECOND = 1000;

        private readonly UnitTypeDef[] unitTypes;

        // The slots (particles.ts:35-42, 133-144).
        private readonly bool[] slotIsFlash = new bool[OverlayStyle.EFFECT_SLOTS];
        private readonly double[] untilRelocateMs = new double[OverlayStyle.EFFECT_SLOTS];
        /// The entity a slot follows, valid when slotHasTarget is true. particles.ts keeps a feed index instead,
        /// which can point to another unit once the feed changes.
        private readonly EntityRef[] slotTargets = new EntityRef[OverlayStyle.EFFECT_SLOTS];
        private readonly bool[] slotHasTarget = new bool[OverlayStyle.EFFECT_SLOTS];

        // The attackers of the last scan (particles.ts:128-131): the first attackerCount entries are in use.
        private readonly List<EntityRef> attackers = new List<EntityRef>();
        private int attackerCount;
        /// particles.ts:130: 0, so the first update scans.
        private double untilScanMs;
        private int nextAttacker;

        // The effect pool: a new effect takes slot nextEffect, the oldest gives way.
        private readonly int[] effectKind = new int[OverlayStyle.EFFECT_POOL];
        private readonly double[] effectX = new double[OverlayStyle.EFFECT_POOL];      // world units
        private readonly double[] effectZ = new double[OverlayStyle.EFFECT_POOL];      // world units
        /// Height of the start point above the ground under (x, z), world units.
        private readonly double[] effectLift = new double[OverlayStyle.EFFECT_POOL];
        /// Size factor: 1 for a shot; the entity's diameter or footprint for a death; max(1, 0.6 x that) for its puff.
        private readonly double[] effectScale = new double[OverlayStyle.EFFECT_POOL];
        private readonly double[] effectAgeMs = new double[OverlayStyle.EFFECT_POOL];
        private readonly double[] effectLifeMs = new double[OverlayStyle.EFFECT_POOL];
        private int nextEffect;

        private readonly EntityRef scratch = new EntityRef();

        /// Every death of this match that the viewer saw, oldest first. It only grows: a reader keeps its own index.
        public readonly List<DeathEvent> deaths = new List<DeathEvent>();

        public BattleEffects(UnitTypeDef[] unitTypes)
        {
            if (unitTypes == null) throw new SimException("battle effects: unitTypes is null");
            for (int t = 0; t < unitTypes.Length; t++)
            {
                if (unitTypes[t] == null) throw new SimException("battle effects: unit type " + t + " is null");
            }
            this.unitTypes = unitTypes;
            for (int i = 0; i < OverlayStyle.EFFECT_SLOTS; i++)
            {
                // particles.ts:137, 143: even slots flash; relocations are staggered over one interval.
                slotIsFlash[i] = i % 2 == 0;
                untilRelocateMs[i] = ((double)i / OverlayStyle.EFFECT_SLOTS) * OverlayStyle.RELOCATE_INTERVAL_MS;
                slotTargets[i] = new EntityRef();
            }
        }

        /// Call after each MatchView.Push and Sight.Update: finds the entities of view.previous that are gone from
        /// view.latest and starts a death burst and a puff for each one the viewer could see. Nothing when previous is null.
        public void OnSnapshot(MatchView view, Sight sight)
        {
            if (view == null || sight == null) throw new SimException("battle effects: OnSnapshot needs a view and a sight");
            Snapshot previous = view.previous;
            if (previous == null) return;
            for (int row = 0; row < previous.count; row++)
            {
                // The simulation removes entities only when they die (src/sim/deaths.ts), so a gone entity died.
                scratch.id = previous.id[row];
                scratch.serial = previous.serial[row];
                if (view.RowOf(scratch) >= 0) continue;
                double x = previous.x[row] / (double)FP_ONE;
                double z = previous.y[row] / (double)FP_ONE;
                if (sight.viewer != null && !sight.IsVisible(x, z)) continue;
                int typeIndex = previous.typeIndex[row];
                if (typeIndex >= unitTypes.Length) throw new SimException("battle effects: row " + row + " has unknown type index " + typeIndex);
                UnitTypeDef type = unitTypes[typeIndex];
                // The diameter of a unit, the footprint of a structure (world units).
                double size = type.structure == null ? (2.0 * type.radius) / FP_ONE : type.structure.footprint;
                deaths.Add(new DeathEvent { x = x, z = z, size = size, structure = type.structure != null });
                Start(DEATH, x, z, OverlayStyle.DEATH_HEIGHT, size, OverlayStyle.DEATH_LIFE_MS);
                Start(SMOKE, x, z, OverlayStyle.SMOKE_HEIGHT, Max(1, OverlayStyle.DEATH_SMOKE_SCALE * size), OverlayStyle.SMOKE_LIFE_MS);
            }
        }

        /// Advances the schedule by dtMs (scan, slot relocation, new flashes and puffs), ages every effect by dtMs,
        /// and adds one Billboard per live effect, in pool order (slot 0 .. EFFECT_POOL - 1).
        public void Update(double dtMs, MatchView view, Sight sight, Heightfield ground, MarkList out_)
        {
            if (view == null || sight == null || ground == null || out_ == null) throw new SimException("battle effects: Update needs a view, a sight, a ground and a mark list");
            if (!IsFinite(dtMs) || dtMs < 0) throw new SimException("battle effects: dtMs must be finite and >= 0, got " + dtMs);
            Snapshot latest = view.latest;
            if (latest != null && sight.drawn.Length != latest.count)
            {
                throw new SimException("battle effects: the sight has " + sight.drawn.Length + " rows, the latest snapshot " + latest.count + ": update the sight first");
            }
            // particles.ts:190-203.
            untilScanMs -= dtMs;
            if (untilScanMs <= 0)
            {
                untilScanMs = OverlayStyle.RELOCATE_INTERVAL_MS;
                ScanAttackers(latest, sight);
            }
            for (int i = 0; i < OverlayStyle.EFFECT_SLOTS; i++)
            {
                untilRelocateMs[i] -= dtMs;
                if (untilRelocateMs[i] > 0) continue;
                untilRelocateMs[i] = OverlayStyle.RELOCATE_INTERVAL_MS;
                Relocate(i, view, sight);
            }
            for (int e = 0; e < OverlayStyle.EFFECT_POOL; e++)
            {
                if (effectKind[e] == NO_EFFECT) continue;
                effectAgeMs[e] += dtMs;
                if (effectAgeMs[e] >= effectLifeMs[e]) effectKind[e] = NO_EFFECT;
            }
            for (int e = 0; e < OverlayStyle.EFFECT_POOL; e++)
            {
                if (effectKind[e] != NO_EFFECT) AddMark(e, ground, out_);
            }
        }

        /// feed.ts aimOf on the latest snapshot: radians, 0 = +x, PI / 2 = +z. From the unit to its target; the facing
        /// when it has no target or stands on it. x, z: the unit's position in world units; facing: radians.
        public static double AimOf(Snapshot latest, int row, double x, double z, double facing)
        {
            if (latest == null) throw new SimException("battle effects: AimOf needs a snapshot");
            if (row < 0 || row >= latest.count) throw new SimException("battle effects: row " + row + " is outside the snapshot (" + latest.count + " rows)");
            int target = latest.targetRow[row];
            if (target < 0) return facing;
            if (target >= latest.count) throw new SimException("battle effects: row " + row + " has target row " + target + " outside the snapshot (" + latest.count + " rows)");
            double dx = latest.x[target] / (double)FP_ONE - x;
            double dz = latest.y[target] / (double)FP_ONE - z;
            return dx == 0 && dz == 0 ? facing : Atan2(dz, dx);
        }

        /// particles.ts:146-151: the drawn units that attack, in row order (feed.ts:84-87 gives the drawn units).
        private void ScanAttackers(Snapshot latest, Sight sight)
        {
            attackerCount = 0;
            if (latest == null) return;
            for (int row = 0; row < latest.count; row++)
            {
                if (!IsAttackingRow(latest, sight, row)) continue;
                if (attackerCount == attackers.Count) attackers.Add(new EntityRef());
                EntityRef attacker = attackers[attackerCount];
                attacker.id = latest.id[row];
                attacker.serial = latest.serial[row];
                attackerCount++;
            }
        }

        /// particles.ts:153-157: the next attacker in turn, copied into `into`; false when there is none.
        private bool TakeNextAttacker(EntityRef into)
        {
            if (attackerCount == 0) return false;
            nextAttacker = (nextAttacker + 1) % attackerCount;
            EntityRef attacker = attackers[nextAttacker];
            into.id = attacker.id;
            into.serial = attacker.serial;
            return true;
        }

        /// particles.ts:159-161 isAttacking: the row of the entity in the latest snapshot when it is a drawn unit that
        /// attacks; -1 otherwise.
        private int AttackingRow(MatchView view, Sight sight, EntityRef target)
        {
            int row = view.RowOf(target);
            return row >= 0 && IsAttackingRow(view.latest, sight, row) ? row : -1;
        }

        private bool IsAttackingRow(Snapshot latest, Sight sight, int row)
        {
            int typeIndex = latest.typeIndex[row];
            if (typeIndex >= unitTypes.Length) throw new SimException("battle effects: row " + row + " has unknown type index " + typeIndex);
            return unitTypes[typeIndex].structure == null && sight.drawn[row] == 1 && latest.state[row] == STATE_ATTACKING;
        }

        /// particles.ts:163-187 relocate: a flash slot takes the next attacker each time; a smoke slot keeps its unit while
        /// it attacks. A slot whose unit no longer attacks makes nothing.
        private void Relocate(int slot, MatchView view, Sight sight)
        {
            EntityRef target = slotTargets[slot];
            int row = slotHasTarget[slot] ? AttackingRow(view, sight, target) : -1;
            if (slotIsFlash[slot] || row < 0)
            {
                slotHasTarget[slot] = TakeNextAttacker(target);
                row = slotHasTarget[slot] ? AttackingRow(view, sight, target) : -1;
            }
            // The attacker list is up to one interval old, so a unit may have stopped attacking since.
            if (row < 0)
            {
                slotHasTarget[slot] = false;
                return;
            }
            Snapshot latest = view.latest;
            double worldX = latest.x[row] / (double)FP_ONE;
            double worldZ = latest.y[row] / (double)FP_ONE;
            // feed.ts:97-98: the feed stores the position in a Float32Array.
            double x = (float)worldX;
            double z = (float)worldZ;
            if (slotIsFlash[slot])
            {
                // feed.ts:92, 103: the aim from the unrounded position, stored in a Float32Array.
                double facing = latest.facing[row] * RADIANS_PER_FACING;
                double aim = (float)AimOf(latest, row, worldX, worldZ, facing);
                double muzzleX = x + Cos(aim) * OverlayStyle.MUZZLE_DISTANCE;
                double muzzleZ = z + Sin(aim) * OverlayStyle.MUZZLE_DISTANCE;
                Start(FLASH, muzzleX, muzzleZ, OverlayStyle.MUZZLE_HEIGHT, 1, OverlayStyle.FLASH_LIFE_MS);
            }
            else
            {
                Start(SMOKE, x, z, OverlayStyle.SMOKE_HEIGHT, 1, OverlayStyle.SMOKE_LIFE_MS);
            }
        }

        /// A new effect at age 0 in the next pool slot. Update ages it in the same call.
        private void Start(int kind, double x, double z, double lift, double scale, double lifeMs)
        {
            int e = nextEffect;
            nextEffect = (nextEffect + 1) % OverlayStyle.EFFECT_POOL;
            effectKind[e] = kind;
            effectX[e] = x;
            effectZ[e] = z;
            effectLift[e] = lift;
            effectScale[e] = scale;
            effectAgeMs[e] = 0;
            effectLifeMs[e] = lifeMs;
        }

        /// One square billboard for a live effect. t = age / life runs from 0 to 1.
        private void AddMark(int e, Heightfield ground, MarkList out_)
        {
            double t = effectAgeMs[e] / effectLifeMs[e];
            double x = effectX[e];
            double z = effectZ[e];
            double y = ground.HeightAt(x, z) + effectLift[e];
            double size;
            double[] from;
            double[] to;
            double alpha;
            switch (effectKind[e])
            {
                case FLASH:
                    size = effectScale[e] * Lerp(OverlayStyle.FLASH_START_SIZE, OverlayStyle.FLASH_END_SIZE, t);
                    from = OverlayStyle.FLASH_START_COLOR;
                    to = OverlayStyle.FLASH_END_COLOR;
                    alpha = 1 - t;
                    break;
                case DEATH:
                    size = effectScale[e] * Lerp(OverlayStyle.DEATH_START_SCALE, OverlayStyle.DEATH_END_SCALE, t);
                    from = OverlayStyle.FLASH_START_COLOR;
                    to = OverlayStyle.FLASH_END_COLOR;
                    alpha = 1 - t;
                    break;
                case SMOKE:
                    // A rise at the mean speed and half the gravity of the browser's smoke, s in seconds of age.
                    double s = effectAgeMs[e] / MS_PER_SECOND;
                    x += OverlayStyle.SMOKE_HALF_GRAVITY_X * s * s;
                    y += OverlayStyle.SMOKE_RISE * s + OverlayStyle.SMOKE_HALF_GRAVITY_Y * s * s;
                    z += OverlayStyle.SMOKE_HALF_GRAVITY_Z * s * s;
                    size = effectScale[e] * Lerp(OverlayStyle.SMOKE_START_SIZE, OverlayStyle.SMOKE_END_SIZE, t);
                    from = OverlayStyle.SMOKE_START_COLOR;
                    to = OverlayStyle.SMOKE_END_COLOR;
                    alpha = OverlayStyle.SMOKE_START_ALPHA * (1 - t);
                    break;
                default:
                    throw new SimException("battle effects: effect " + e + " has unknown kind " + effectKind[e]);
            }
            Mark mark = out_.Add(MarkShape.Billboard);
            mark.x = x;
            mark.y = y;
            mark.z = z;
            mark.size = size;
            mark.height = size;
            mark.r = Lerp(from[0], to[0], t);
            mark.g = Lerp(from[1], to[1], t);
            mark.b = Lerp(from[2], to[2], t);
            mark.a = alpha;
        }

        private static double Lerp(double from, double to, double t)
        {
            return from + (to - from) * t;
        }
    }
}
