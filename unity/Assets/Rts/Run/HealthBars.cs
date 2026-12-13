// The bars over units and structures, as marks of the overlay (docs/unity/unity-layer.md, section 7.4, part "overlay").
// Hand-written from src/render/overlay/health-bars.ts (unit bars), the hit point byte and positions of
// src/render/match/feed.ts, the bar rules of src/render/match/structures.ts and src/render/match/bar-quads.ts.
// Each bar is two billboards: a dark backing, then the bar itself with its left end fixed.
using System;
using System.Collections.Generic;
using Rts.Play;
using Rts.Sim;
using static Rts.Play.JsNumber;
using static Rts.Sim.ConstantsModule;
using static Rts.Run.FootprintModule;

namespace Rts.Run
{
    /// health-bars.ts (units) and the bars of structures.ts. Billboards: backing, then bar.
    public sealed class HealthBars
    {
        private readonly UnitTypeDef[] unitTypes;
        /// Per type index: the top of the structure's model above its base at full size (world units); 0 for a unit type.
        private readonly double[] modelHeights;
        /// Per type index: the full bar width of a unit type (health-bars.ts:36-42); 0 for a structure type.
        private readonly double[] barWidths;
        /// Per type index: the height of a unit's bar above the ground (health-bars.ts:43-47); 0 for a structure type.
        private readonly double[] barLifts;
        private readonly FootprintGround footprintGround = new FootprintGround();
        /// The delegate ground.HeightAt for FootprintGround_, made again only when another ground comes in.
        private Heightfield heightAtGround;
        private Func<double, double, double> heightAt;
        /// Per row of the latest snapshot: hit by a weapon of INEFFECTIVE_PERCENT or less. Reused from frame to frame.
        private bool[] ineffective = new bool[0];

        /// True when the entity of `row` is one of `always` (null: none).
        private static bool Always(Snapshot latest, int row, EntityRef[] always)
        {
            if (always == null) return false;
            for (int i = 0; i < always.Length; i++)
            {
                if (always[i].id == latest.id[row] && always[i].serial == latest.serial[row]) return true;
            }
            return false;
        }

        /// Throws for a unit type (structure == null) whose id has no bar size, and when modelHeights.Length !=
        /// unitTypes.Length or a structure type has modelHeights[t] <= 0 or not finite.
        /// modelHeights: per type index, the top of the drawn model above its base at full size, world units; 0 for a unit type.
        public HealthBars(UnitTypeDef[] unitTypes, double[] modelHeights)
        {
            if (unitTypes == null) throw new SimException("health bars: unitTypes is null");
            if (modelHeights == null) throw new SimException("health bars: modelHeights is null");
            if (modelHeights.Length != unitTypes.Length)
            {
                throw new SimException("health bars: " + modelHeights.Length + " model heights for " + unitTypes.Length + " unit types");
            }
            this.unitTypes = unitTypes;
            this.modelHeights = new double[unitTypes.Length];
            barWidths = new double[unitTypes.Length];
            barLifts = new double[unitTypes.Length];
            for (int t = 0; t < unitTypes.Length; t++)
            {
                UnitTypeDef type = unitTypes[t];
                if (type == null) throw new SimException("health bars: unit type " + t + " is null");
                if (type.structure != null)
                {
                    double height = modelHeights[t];
                    if (!IsFinite(height) || height <= 0)
                    {
                        throw new SimException("health bars: structure type \"" + type.id + "\" needs a model height > 0, got " + height);
                    }
                    this.modelHeights[t] = height;
                    continue;
                }
                // feed.ts kindOfTypeId: the drawn kind by role; health-bars.ts:36-47: its bar sizes (Float32Array values).
                switch (MatchFeed.KindOfTypeId(type.id))
                {
                    case MatchFeed.KIND_INFANTRY_RIFLE:
                    case MatchFeed.KIND_INFANTRY_ROCKET:
                        barWidths[t] = OverlayStyle.BAR_WIDTH_INFANTRY;
                        barLifts[t] = OverlayStyle.BAR_LIFT_INFANTRY;
                        break;
                    case MatchFeed.KIND_VEHICLE_SCOUT:
                        barWidths[t] = OverlayStyle.BAR_WIDTH_SCOUT;
                        barLifts[t] = OverlayStyle.BAR_LIFT_SCOUT;
                        break;
                    case MatchFeed.KIND_VEHICLE_TANK:
                        barWidths[t] = OverlayStyle.BAR_WIDTH_TANK;
                        barLifts[t] = OverlayStyle.BAR_LIFT_TANK;
                        break;
                    case MatchFeed.KIND_VEHICLE_HARVESTER:
                        barWidths[t] = OverlayStyle.BAR_WIDTH_HARVESTER;
                        barLifts[t] = OverlayStyle.BAR_LIFT_HARVESTER;
                        break;
                    default:
                        throw new SimException("health bars: unit type \"" + type.id + "\" has no bar size");
                }
            }
        }

        /// Bars of the drawn, damaged units of view.latest, in row order. Nothing when view.latest is null.
        /// alpha: the blend factor of the frame (MatchView.Alpha), in [0, 1].
        public void Units(MatchView view, Sight sight, double alpha, Heightfield ground, MarkList out_, EntityRef[] always = null)
        {
            if (view == null || sight == null || ground == null || out_ == null) throw new SimException("health bars: Units needs a view, a sight, a ground and a mark list");
            Snapshot latest = view.latest;
            if (latest == null) return;
            if (sight.drawn.Length != latest.count)
            {
                throw new SimException("health bars: the sight has " + sight.drawn.Length + " rows, the latest snapshot " + latest.count + ": update the sight first");
            }
            Snapshot previous = view.previous;
            // feed.ts:84-106, then health-bars.ts:138-155 for each feed entry.
            for (int row = 0; row < latest.count; row++)
            {
                int typeIndex = TypeIndexOf(latest, row);
                if (unitTypes[typeIndex].structure != null || sight.drawn[row] != 1) continue;
                int hpByte = HpByte(latest.hp[row], HudModelModule.MaxHpOf(latest, row, unitTypes[typeIndex]));
                // health-bars.ts:60-62 hasHealthBar(hp, always): a damaged unit, or one of `always` (the selection).
                if (!(hpByte > 0 && (hpByte < OverlayStyle.FULL_HP || Always(latest, row, always)))) continue;
                double x = FeedCoordinate(latest.x[row]);
                double z = FeedCoordinate(latest.y[row]);
                int previousRow = view.PreviousRow(row);
                double prevX = previous != null && previousRow >= 0 ? FeedCoordinate(previous.x[previousRow]) : x;
                double prevZ = previous != null && previousRow >= 0 ? FeedCoordinate(previous.y[previousRow]) : z;
                double fraction = (double)hpByte / OverlayStyle.FULL_HP;
                double fullWidth = barWidths[typeIndex];
                double width = fullWidth * fraction;
                // Keep the left end fixed: shift the centre left by half of the missing width.
                double shift = (width - fullWidth) * 0.5;
                double barX = prevX + (x - prevX) * alpha;
                double barZ = prevZ + (z - prevZ) * alpha;
                // An aircraft's bar rides at its flight height (AirPose; the drawn height eases, the bar's does not).
                double y = ground.HeightAt(barX, barZ) + barLifts[typeIndex] + AirPose.TargetHeight(unitTypes[typeIndex], latest.air != null ? latest.air[row] : 0);
                AddQuad(out_, barX, y, barZ, 0, fullWidth + OverlayStyle.UNIT_BAR_BORDER, OverlayStyle.UNIT_BAR_THICKNESS + OverlayStyle.UNIT_BAR_BORDER,
                    OverlayStyle.BAR_BACKING_GREY, OverlayStyle.BAR_BACKING_GREY, OverlayStyle.BAR_BACKING_GREY);
                double[] colour = OverlayStyle.HealthColour(fraction);
                AddQuad(out_, barX, y, barZ, shift, width, OverlayStyle.UNIT_BAR_THICKNESS, colour[0], colour[1], colour[2]);
            }
        }

        /// Per entity id: the tick of its last promotion seen, and the id's serial then (new in slice 7).
        private readonly Dictionary<int, (uint serial, int tick)> promoted = new Dictionary<int, (uint serial, int tick)>();

        /// Veterancy marks of the drawn units of view.latest at level 1 to 3, in row order: one gold stripe per level at
        /// the left end of the unit's bar place, on a dark backing; a gold frame round them shortly after a promotion
        /// (a level above the previous snapshot's). Nothing when view.latest is null or has no levels.
        public void Ranks(MatchView view, Sight sight, double alpha, Heightfield ground, MarkList out_)
        {
            if (view == null || sight == null || ground == null || out_ == null) throw new SimException("health bars: Ranks needs a view, a sight, a ground and a mark list");
            Snapshot latest = view.latest;
            if (latest == null || latest.level == null) return;
            if (sight.drawn.Length != latest.count)
            {
                throw new SimException("health bars: the sight has " + sight.drawn.Length + " rows, the latest snapshot " + latest.count + ": update the sight first");
            }
            Snapshot previous = view.previous;
            for (int row = 0; row < latest.count; row++)
            {
                int level = HudModelModule.LevelAt(latest, row);
                int typeIndex = TypeIndexOf(latest, row);
                if (level <= 0 || unitTypes[typeIndex].structure != null || sight.drawn[row] != 1) continue;
                int previousRow = view.PreviousRow(row);
                int id = latest.id[row];
                if (previous != null && previousRow >= 0 && HudModelModule.LevelAt(previous, previousRow) < level)
                {
                    promoted[id] = (latest.serial[row], latest.tick);
                }
                double x = FeedCoordinate(latest.x[row]);
                double z = FeedCoordinate(latest.y[row]);
                double prevX = previous != null && previousRow >= 0 ? FeedCoordinate(previous.x[previousRow]) : x;
                double prevZ = previous != null && previousRow >= 0 ? FeedCoordinate(previous.y[previousRow]) : z;
                double markX = prevX + (x - prevX) * alpha;
                double markZ = prevZ + (z - prevZ) * alpha;
                double shift = -(barWidths[typeIndex] + OverlayStyle.RANK_STRIPE_WIDTH) * 0.5 - OverlayStyle.RANK_GAP;
                double baseY = ground.HeightAt(markX, markZ) + barLifts[typeIndex];
                double stackHeight = (level - 1) * OverlayStyle.RANK_STRIPE_STEP + OverlayStyle.RANK_STRIPE_THICKNESS;
                double centreY = baseY + (stackHeight - OverlayStyle.RANK_STRIPE_THICKNESS) * 0.5;
                double backing = OverlayStyle.RANK_STRIPE_WIDTH + OverlayStyle.RANK_BACKING_BORDER;
                if (promoted.TryGetValue(id, out (uint serial, int tick) at) && at.serial == latest.serial[row])
                {
                    int age = latest.tick - at.tick;
                    if (age < OverlayStyle.PROMOTION_GLOW_TICKS)
                    {
                        double grow = OverlayStyle.PROMOTION_GLOW_GROW * (1 - (double)age / OverlayStyle.PROMOTION_GLOW_TICKS);
                        double[] gold = OverlayStyle.RANK_GOLD;
                        AddQuad(out_, markX, centreY, markZ, shift, backing + grow, stackHeight + OverlayStyle.RANK_BACKING_BORDER + grow / 3, gold[0], gold[1], gold[2]);
                    }
                }
                AddQuad(out_, markX, centreY, markZ, shift, backing, stackHeight + OverlayStyle.RANK_BACKING_BORDER,
                    OverlayStyle.BAR_BACKING_GREY, OverlayStyle.BAR_BACKING_GREY, OverlayStyle.BAR_BACKING_GREY);
                for (int k = 0; k < level; k++)
                {
                    double[] gold = OverlayStyle.RANK_GOLD;
                    AddQuad(out_, markX, baseY + k * OverlayStyle.RANK_STRIPE_STEP, markZ, shift, OverlayStyle.RANK_STRIPE_WIDTH, OverlayStyle.RANK_STRIPE_THICKNESS, gold[0], gold[1], gold[2]);
                }
            }
        }

        /// Bars of sight.structures, in list order (hit points, then progress). With `latest` (new in slice 6), a
        /// structure in view that researches an upgrade shows the research progress in the progress bar's place, cyan.
        public void Structures(List<SeenStructure> structures, Heightfield ground, MarkList out_, Snapshot latest = null)
        {
            if (structures == null || ground == null || out_ == null) throw new SimException("health bars: Structures needs a list, a ground and a mark list");
            Func<double, double, double> groundHeight = HeightAtOf(ground);
            // structures.ts:131-161 (drawStructure), the bar part.
            foreach (SeenStructure structure in structures)
            {
                int typeIndex = structure.typeIndex;
                if (typeIndex < 0 || typeIndex >= unitTypes.Length || unitTypes[typeIndex].structure == null)
                {
                    throw new SimException("health bars: type index " + typeIndex + " is not a structure type");
                }
                UnitTypeDef type = unitTypes[typeIndex];
                int footprint = type.structure.footprint;
                double centerX = structure.tileX + footprint / 2.0;
                double centerZ = structure.tileY + footprint / 2.0;
                FootprintGround_(groundHeight, structure.tileX, structure.tileY, footprint, footprintGround);
                double top = footprintGround.max + SLAB_RISE;
                bool building = structure.constructionLeft > 0;
                double progress = building ? ConstructionProgress(structure, type) : 0;
                // structures.ts:148: a structure grows from GROW_START to its full height while it is built.
                double grow = building ? OverlayStyle.GROW_START + (1 - OverlayStyle.GROW_START) * progress : 1;
                double barY = top + modelHeights[typeIndex] * grow + OverlayStyle.STRUCTURE_BAR_LIFT;
                double barWidth = footprint * OverlayStyle.STRUCTURE_BAR_WIDTH_PER_TILE;
                if (structure.hp < type.maxHp || building)
                {
                    double fraction = Min(1, Max(0, (double)structure.hp / type.maxHp));
                    double[] health = OverlayStyle.HealthColour(fraction);
                    AddStructureBar(out_, centerX, barY, centerZ, barWidth, fraction, health[0], health[1], health[2]);
                }
                if (building)
                {
                    double[] colour = OverlayStyle.PROGRESS_COLOR;
                    AddStructureBar(out_, centerX, barY - OverlayStyle.PROGRESS_BAR_DROP, centerZ, barWidth, progress, colour[0], colour[1], colour[2]);
                }
                double research = building ? -1 : ResearchProgress(structure, latest);
                if (research >= 0)
                {
                    double[] colour = OverlayStyle.RESEARCH_COLOR;
                    AddStructureBar(out_, centerX, barY - OverlayStyle.PROGRESS_BAR_DROP, centerZ, barWidth, research, colour[0], colour[1], colour[2]);
                }
            }
        }

        /// The "ineffective" mark (docs/design/milestone-1.md, section 3.2): one mark above each drawn target that an
        /// attacking unit hits for INEFFECTIVE_PERCENT or less (armorTable[damageType][armorClass]), in target row order.
        public void Ineffective(MatchView view, Sight sight, double alpha, Heightfield ground, int[][] armorTable, MarkList out_)
        {
            if (view == null || sight == null || ground == null || armorTable == null || out_ == null) throw new SimException("health bars: Ineffective needs a view, a sight, a ground, an armor table and a mark list");
            Snapshot latest = view.latest;
            if (latest == null) return;
            if (ineffective.Length < latest.count) ineffective = new bool[latest.count];
            for (int row = 0; row < latest.count; row++) ineffective[row] = false;
            for (int row = 0; row < latest.count; row++)
            {
                int target = latest.targetRow[row];
                if (latest.state[row] != STATE_ATTACKING || target < 0) continue;
                WeaponDef weapon = unitTypes[TypeIndexOf(latest, row)].weapon;
                if (weapon == null) continue;
                int percent = armorTable[weapon.damageType][unitTypes[TypeIndexOf(latest, target)].armorClass];
                if (percent <= Rts.Data.IndexModule.INEFFECTIVE_PERCENT) ineffective[target] = true;
            }
            Snapshot previous = view.previous;
            for (int row = 0; row < latest.count; row++)
            {
                if (!ineffective[row] || sight.drawn[row] != 1) continue;
                int typeIndex = TypeIndexOf(latest, row);
                double x = FeedCoordinate(latest.x[row]);
                double z = FeedCoordinate(latest.y[row]);
                double y;
                if (unitTypes[typeIndex].structure != null)
                {
                    y = ground.HeightAt(x, z) + modelHeights[typeIndex] + OverlayStyle.STRUCTURE_BAR_LIFT + OverlayStyle.INEFFECTIVE_LIFT;
                }
                else
                {
                    int previousRow = view.PreviousRow(row);
                    if (previous != null && previousRow >= 0)
                    {
                        double prevX = FeedCoordinate(previous.x[previousRow]);
                        double prevZ = FeedCoordinate(previous.y[previousRow]);
                        x = prevX + (x - prevX) * alpha;
                        z = prevZ + (z - prevZ) * alpha;
                    }
                    y = ground.HeightAt(x, z) + barLifts[typeIndex] + OverlayStyle.INEFFECTIVE_LIFT;
                }
                double size = OverlayStyle.INEFFECTIVE_SIZE;
                AddQuad(out_, x, y, z, 0, size, size, OverlayStyle.BAR_BACKING_GREY, OverlayStyle.BAR_BACKING_GREY, OverlayStyle.BAR_BACKING_GREY);
                double[] colour = OverlayStyle.INEFFECTIVE_COLOR;
                AddQuad(out_, x, y, z, 0, OverlayStyle.INEFFECTIVE_BAR_WIDTH, OverlayStyle.INEFFECTIVE_BAR_HEIGHT, colour[0], colour[1], colour[2]);
            }
        }

        /// structures.ts:326-330 constructionProgress, for constructionLeft > 0: 0..1. Throws for a type without a build time.
        /// The drawn top of each structure type (0 = keep the table height). Units are not touched.
        public void SetModelTops(float[] tops)
        {
            for (int t = 0; t < tops.Length && t < modelHeights.Length; t++)
            {
                if (tops[t] > 0f && unitTypes[t].structure != null) modelHeights[t] = tops[t];
            }
        }

        /// The progress of the research in the structure's queue (its first entry is types + u), 0 to 1; -1 when it
        /// researches nothing, is not in view, or there is no snapshot.
        private double ResearchProgress(SeenStructure structure, Snapshot latest)
        {
            if (latest == null || !structure.current || structure.row < 0 || structure.row >= latest.count) return -1;
            if (latest.queueLength[structure.row] == 0) return -1;
            int u = latest.queueTypes[structure.row * QUEUE_LIMIT] - unitTypes.Length;
            if (u < 0) return -1;
            int ticks = Rts.Data.MatchDataModule.MATCH_DATA.upgrades[u].ticks;
            return Min(1, Max(0, 1 - (double)latest.queueTicksLeft[structure.row] / ticks));
        }

        private static double ConstructionProgress(SeenStructure structure, UnitTypeDef type)
        {
            int buildTicks = type.build == null ? 0 : type.build.ticks;
            if (buildTicks == 0)
            {
                throw new SimException("health bars: type index " + structure.typeIndex + " is under construction but has no build time");
            }
            return Min(1, Max(0, 1 - (double)structure.constructionLeft / buildTicks));
        }

        /// structures.ts:165-170 addBar: a dark backing, then the bar itself with its left end fixed.
        private static void AddStructureBar(MarkList out_, double x, double y, double z, double fullWidth, double fraction, double r, double g, double b)
        {
            AddQuad(out_, x, y, z, 0, fullWidth + OverlayStyle.STRUCTURE_BAR_BORDER, OverlayStyle.STRUCTURE_BAR_THICKNESS + OverlayStyle.STRUCTURE_BAR_BORDER,
                OverlayStyle.BAR_BACKING_GREY, OverlayStyle.BAR_BACKING_GREY, OverlayStyle.BAR_BACKING_GREY);
            double width = fullWidth * fraction;
            AddQuad(out_, x, y, z, (width - fullWidth) / 2, width, OverlayStyle.STRUCTURE_BAR_THICKNESS, r, g, b);
        }

        /// One camera-facing quad (bar-quads.ts:61-89, health-bars.ts:95-127), opaque.
        private static void AddQuad(MarkList out_, double x, double y, double z, double shift, double width, double height, double r, double g, double b)
        {
            Mark mark = out_.Add(MarkShape.Billboard);
            mark.x = x;
            mark.y = y;
            mark.z = z;
            mark.size = width;
            mark.height = height;
            mark.shift = shift;
            // The colour buffer of the browser build is a Float32Array: every colour is stored as a float.
            mark.r = (float)r;
            mark.g = (float)g;
            mark.b = (float)b;
            mark.a = 1;
        }

        /// feed.ts:96: max(1, round(255 hp / maxHp)), a real division with JavaScript rounding.
        private static int HpByte(int hp, int maxHp)
        {
            double value = Max(1, Round(((double)OverlayStyle.FULL_HP * hp) / maxHp));
            // feed.hp is a Uint8Array. Only hp > maxHp (or maxHp 0) gives a value it cannot hold; the simulation makes neither.
            if (!(value <= 255)) throw new SimException("health bars: hit points " + hp + " of at most " + maxHp + " do not fit in a byte");
            return (int)value;
        }

        /// feed.ts:89-101: a fixed-point coordinate in world units, stored in a Float32Array by the feed.
        private static double FeedCoordinate(int fixedPoint)
        {
            return (float)(fixedPoint / (double)FP_ONE);
        }

        private int TypeIndexOf(Snapshot latest, int row)
        {
            int typeIndex = latest.typeIndex[row];
            if (typeIndex >= unitTypes.Length) throw new SimException("health bars: row " + row + " has unknown type index " + typeIndex);
            return typeIndex;
        }

        private Func<double, double, double> HeightAtOf(Heightfield ground)
        {
            if (!ReferenceEquals(ground, heightAtGround))
            {
                heightAt = ground.HeightAt;
                heightAtGround = ground;
            }
            return heightAt;
        }
    }
}
