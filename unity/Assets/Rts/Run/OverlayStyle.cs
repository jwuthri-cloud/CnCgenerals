// Every number and colour of the overlay, with its source. Hand-written; no TypeScript twin.
// The TypeScript files are src/render/match/rings.ts, ghost.ts, markers.ts, structures.ts, structure-models.ts,
// src/render/overlay/health-bars.ts, src/render/match/feed.ts, src/render/fx/particles.ts and src/web/play-page.ts.
// A value marked "new" has no browser twin: the Unity build draws camera-facing quads where the browser draws
// particle systems (docs/unity/unity-layer.md, section 7.6). Colours are sRGB components in [0, 1].
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using Rts.Data;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    public static class OverlayStyle
    {
        // Batch size.
        public const int VERTEX_CAPACITY = 65536;
        public const int INDEX_CAPACITY = 196608; // 65536 triangles
        // Mesh bounds: the map box, this far beyond each side and below the lowest ground, and this far above the
        // highest ground.
        public const double BOUNDS_MARGIN = 8; // world units
        public const double BOUNDS_TOP = 64; // world units above Heightfield.maxHeight

        // rings.ts
        public const int MAX_SELECTION_MARKS = 256; // rings.ts:16
        public static readonly double[] SELECTION_COLOR = { 0.96, 0.92, 0.80 }; // new: the warm white of the glass HUD (the browser: 0.35, 1, 0.45)
        public const double RING_THICKNESS = 0.045; // new: a thin line (rings.ts:19 has 0.07; share of the diameter)
        public const double RING_LIFT = 0.08; // rings.ts:21
        public const double SQUARE_LINE = 0.028; // new: a thin line (rings.ts:23 has 0.05; share of the side)
        public const double SQUARE_LIFT = 0.04; // rings.ts:24
        // ghost.ts
        public static readonly double[] GHOST_OK = { 0.3, 0.95, 0.4 }; // ghost.ts:12
        public static readonly double[] GHOST_BLOCKED = { 1, 0.25, 0.2 }; // ghost.ts:13
        public static readonly double[] GHOST_PENDING = { 0.62, 0.64, 0.66 }; // ghost.ts:14
        public const double GHOST_ALPHA = 0.42; // ghost.ts:16
        public const double GHOST_LIFT = 0.04; // ghost.ts:18
        // markers.ts
        public const int MARKER_POOL = 16; // markers.ts:13
        public const double MARKER_LIFE_MS = 600; // markers.ts:14
        public const double MARKER_START_DIAMETER = 1.8; // markers.ts:15
        public const double MARKER_END_SCALE = 0.35; // markers.ts:17 (share of the start diameter at the end)
        public const double MARKER_LIFT = 0.1; // markers.ts:19
        public const double MARKER_THICKNESS = 0.06; // new: thinner (markers.ts:37 has 0.09; share of the diameter)
        public static readonly double[] MARKER_MOVE = { 0.97, 0.80, 0.45 }; // new: the HUD amber, lighter (markers.ts:24 is green)
        public static readonly double[] MARKER_ATTACK = { 1, 0.3, 0.22 }; // markers.ts:25
        public static readonly double[] MARKER_PATROL = { 0.4, 0.7, 1 }; // markers.ts: patrol
        public static readonly double[] MARKER_GUARD = { 0.36, 0.84, 0.88 }; // markers.ts: guard
        // health-bars.ts, feed.ts. The width and lift tables are Float32Array in the TypeScript: float constants,
        // read as double.
        public const int FULL_HP = 255; // health-bars.ts:21, feed.ts:29
        public const double UNIT_BAR_THICKNESS = 0.1; // new: a thin bar (health-bars.ts:22 has 0.16)
        public const double UNIT_BAR_BORDER = 0.05; // new (health-bars.ts:24 has 0.06)
        public const double BAR_BACKING_GREY = 0.05; // new: darker (health-bars.ts:25, structures.ts:54 have 0.08)
        // Veterancy marks (milestone-1 section 3.4, new in slice 7): one gold stripe per level, stacked at the left end of a
        // unit's bar place on a dark backing; a gold frame round them for PROMOTION_GLOW_TICKS after a promotion,
        // PROMOTION_GLOW_GROW wider and PROMOTION_GLOW_GROW / 3 taller than the backing at first, shrinking onto it.
        public static readonly double[] RANK_GOLD = { 0.98, 0.72, 0.12 };
        public const double RANK_STRIPE_WIDTH = 0.32; // world units
        public const double RANK_STRIPE_THICKNESS = 0.07;
        public const double RANK_STRIPE_STEP = 0.11; // centre to centre
        public const double RANK_GAP = 0.08; // between the stripes and the bar's left end
        public const double RANK_BACKING_BORDER = 0.05;
        public const int PROMOTION_GLOW_TICKS = 45; // 1.5 s
        public const double PROMOTION_GLOW_GROW = 0.3; // world units
        public const double BAR_BLUE = 0.08; // health-bars.ts:154, structures.ts:157
        public const float BAR_WIDTH_INFANTRY = 0.9f, BAR_WIDTH_SCOUT = 1.5f, BAR_WIDTH_TANK = 1.9f, BAR_WIDTH_HARVESTER = 1.7f; // health-bars.ts:38-42
        // Infantry 1.0, not the 1.4 of health-bars.ts: the Unity soldiers are 0.7 tiles tall (heightTiles), not 1.3,
        // so the bar keeps the same gap above the head.
        public const float BAR_LIFT_INFANTRY = 1.0f, BAR_LIFT_SCOUT = 1.5f, BAR_LIFT_TANK = 1.7f, BAR_LIFT_HARVESTER = 1.6f; // health-bars.ts:43-47
        /// new: the colour of a health bar by its fraction, as in the HUD (Hud.HealthColor): mint above 60 %, amber
        /// above 30 %, red below. The browser fades from green through yellow to red.
        public static double[] HealthColour(double fraction)
        {
            return fraction > 0.6 ? HEALTH_GOOD : fraction > 0.3 ? HEALTH_HURT : HEALTH_LOW;
        }
        private static readonly double[] HEALTH_GOOD = { 0.56, 0.85, 0.65 };
        private static readonly double[] HEALTH_HURT = { 0.94, 0.65, 0.23 };
        private static readonly double[] HEALTH_LOW = { 0.90, 0.28, 0.23 };
        // structures.ts
        public const double GROW_START = 0.15; // structures.ts:47
        public const double STRUCTURE_BAR_WIDTH_PER_TILE = 0.8; // structures.ts:51
        public const double STRUCTURE_BAR_THICKNESS = 0.13; // new: thinner (structures.ts:52 has 0.2)
        public const double STRUCTURE_BAR_BORDER = 0.05; // new (structures.ts:53 has 0.06)
        public const double STRUCTURE_BAR_LIFT = 0.5; // structures.ts:55
        public const double PROGRESS_BAR_DROP = 0.3; // structures.ts:57

        // The "ineffective" mark (docs/design/milestone-1.md, section 3.2), new: a dark square with a muted red bar, a
        // "no effect" sign, above a target that a weapon of 20% or less hits.
        public const double INEFFECTIVE_LIFT = 0.45; // above the unit's bar height, or above a structure's bar
        public const double INEFFECTIVE_SIZE = 0.34; // side of the backing square
        public const double INEFFECTIVE_BAR_WIDTH = 0.24;
        public const double INEFFECTIVE_BAR_HEIGHT = 0.07;
        public static readonly double[] INEFFECTIVE_COLOR = { 0.86, 0.33, 0.27 };
        public static readonly double[] PROGRESS_COLOR = { 0.94, 0.65, 0.23 }; // new: the HUD amber (structures.ts:58 is yellow)
        public static readonly double[] RESEARCH_COLOR = { 0.36, 0.78, 1.0 }; // new (slice 6): the research of an upgrade, cyan
        // particles.ts and play-page.ts (kept), and the look of the first version (new)
        public const int EFFECT_SLOTS = 8; // play-page.ts:53
        public const double RELOCATE_INTERVAL_MS = 250; // particles.ts:19
        public const double MUZZLE_DISTANCE = 0.9; // particles.ts:26
        public const double MUZZLE_HEIGHT = 0.9; // particles.ts:27
        public const double SMOKE_HEIGHT = 0.6; // particles.ts:31
        public const int EFFECT_POOL = 96; // new
        public const double FLASH_LIFE_MS = 290; // new: the mean of particles.ts:82-83
        public const double FLASH_START_SIZE = 0.45; // new: the mean of particles.ts:86
        public const double FLASH_END_SIZE = 2.0; // new
        public static readonly double[] FLASH_START_COLOR = { 1, 0.925, 0.425 }; // new: the mean of particles.ts:90-91, clamped
        public static readonly double[] FLASH_END_COLOR = { 0.5, 0.15, 0 }; // particles.ts:92
        public const double SMOKE_LIFE_MS = 2000; // new: the mean of particles.ts:105-106
        public const double SMOKE_START_SIZE = 0.65; // new: the mean of particles.ts:109
        public const double SMOKE_END_SIZE = 2.7; // new: the mean of particles.ts:110
        public static readonly double[] SMOKE_START_COLOR = { 0.485, 0.465, 0.44 }; // new: the mean of particles.ts:115-116
        public const double SMOKE_START_ALPHA = 0.475; // new: the mean of particles.ts:115-116
        public static readonly double[] SMOKE_END_COLOR = { 0.5, 0.5, 0.5 }; // particles.ts:117
        public const double SMOKE_RISE = 0.845; // new: world units per second (0.65 x 1.3)
        public const double SMOKE_HALF_GRAVITY_X = 0.125, SMOKE_HALF_GRAVITY_Y = 0.175, SMOKE_HALF_GRAVITY_Z = 0.05; // particles.ts:118, halved
        public const double DEATH_LIFE_MS = 700; // new
        public const double DEATH_HEIGHT = 0.6; // new
        public const double DEATH_START_SCALE = 0.6; // new: share of the entity's diameter or footprint
        public const double DEATH_END_SCALE = 1.6; // new
        public const double DEATH_SMOKE_SCALE = 0.6; // new: the smoke size factor is max(1, 0.6 x diameter)

        /// The top of a structure's built-in model above its base at full size, world units: the `height` of each
        /// model of src/render/match/structure-models.ts, by role: every faction's headquarters, infantry building
        /// (first of its build order), vehicle building (second), power structure and defence, tech building (as the vehicle
        /// building), income building (as the power structure), air building (as the headquarters or the factory),
        /// superweapon (as the headquarters) and Iraq Forward Post (as the power structure). The bars of a structure sit above it.
        /// Throws for any other id.
        public static double StructureModelHeight(string typeId)
        {
            foreach (FactionData faction in MatchDataModule.MATCH_FACTIONS)
            {
                UnitTypeDef[] types = MatchDataModule.MATCH_UNIT_TYPES;
                if (types[faction.startStructure].id == typeId) return 3.25; // structure-models.ts buildHeadquarters
                if (types[faction.buildOrder[0]].id == typeId) return 1.65; // buildBarracks
                if (types[faction.buildOrder[1]].id == typeId) return 2.15; // buildFactory
                if (faction.powerSource != -1 && types[faction.powerSource].structure != null && types[faction.powerSource].id == typeId) return 1.9; // buildPower
                if (faction.defence != -1 && types[faction.defence].id == typeId) return 0.9; // buildDefence
                if (types[faction.tech].id == typeId) return 2.15; // the tech building: buildFactory
                if (types[faction.income].id == typeId) return 1.9; // the income building: buildPower
                // The air building ends the build order (slice 8): 4 x 4 as the headquarters, 3 x 3 as the factory.
                UnitTypeDef air = types[faction.buildOrder[faction.buildOrder.Length - 1]];
                if (air.id == typeId) return air.structure.footprint == 4 ? 3.25 : 2.15;
                if (types[faction.superweapon].id == typeId) return 3.25; // the superweapon: buildHeadquarters
                // A 2 x 2 structure of the build order that trains nothing (the Iraq Forward Post): buildPower(2).
                foreach (int t in faction.buildOrder)
                {
                    StructureDef s = types[t].structure;
                    if (types[t].id == typeId && s.footprint == 2 && s.produces.Length == 0) return 1.9;
                }
            }
            throw new SimException("overlay style: no model height for the type id \"" + typeId + "\"");
        }
    }
}
