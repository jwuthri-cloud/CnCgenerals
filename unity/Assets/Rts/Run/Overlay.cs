// The overlay part of the match (docs/unity/unity-layer.md, section 7.4, part "overlay"): everything drawn over the world
// with vertex colours, in one batch. Hand-written. The draw order and the inputs follow the draw step of
// src/web/play-page.ts: the ghost and the selection rings come from the controller (ghostOf, selectionRings), the order
// markers from ControllerDeps.marker, the effects and the bars from the view and the sight.
using System;
using System.Collections.Generic;
using Rts.Play;
using Rts.Sim;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    /// What the overlay needs each frame.
    public sealed class OverlayInput
    {
        public MatchView view;
        public Sight sight;
        public Controller controller;   // null in watch mode: no ring, no ghost
        public double alpha;            // MatchView.Alpha of this frame, [0, 1]
        public double stepMs;           // milliseconds since the last frame (MatchApp's step), >= 0
        public CameraPose camera;       // after this frame's camera step
        public int hoverRow = -1;       // MatchApp.HoverRow: the entity under the pointer gets a faint ring; -1 none
        public bool hoverHostile;       // the hovered entity is not the viewer's: the ring is red
        public GroundPoint aim;         // power mode: the ground point under the pointer (MatchApp.AimPoint); null none
    }

    /// The overlay part. MatchApp makes one, wires AddMarker into ControllerDeps.marker, calls OnSnapshot after each
    /// snapshot and Build once per frame. batch is the output; marks is the frame's list (kept for the tests).
    public sealed class Overlay
    {
        /// Marks the list holds at first; it grows by doubling.
        private const int INITIAL_MARKS = 256;

        public readonly QuadBatch batch;   // FrameOutput.overlay
        public readonly MarkList marks;

        private readonly UnitTypeDef[] unitTypes;
        private readonly Heightfield ground;
        private readonly HealthBars healthBars;
        private readonly BattleEffects effects;
        private readonly MarkList hiddenMarks = new MarkList(INITIAL_MARKS);
        private readonly OrderMarkers orderMarkers;
        private readonly StrikeMarks strikeMarks = new StrikeMarks();
        private readonly PowerMarks powerMarks = new PowerMarks();

        /// modelHeights from OverlayStyle.StructureModelHeight for structure types, 0 for units. Bounds: x in
        /// [-BOUNDS_MARGIN, ground.width + BOUNDS_MARGIN], z likewise with ground.height, y in
        /// [-BOUNDS_MARGIN, ground.maxHeight + BOUNDS_TOP].
        public Overlay(UnitTypeDef[] unitTypes, Heightfield ground)
        {
            if (unitTypes == null) throw new SimException("overlay: unitTypes is null");
            if (ground == null) throw new SimException("overlay: ground is null");
            double[] modelHeights = new double[unitTypes.Length];
            for (int t = 0; t < unitTypes.Length; t++)
            {
                UnitTypeDef type = unitTypes[t];
                if (type == null) throw new SimException("overlay: unit type " + t + " is null");
                modelHeights[t] = type.structure == null ? 0 : OverlayStyle.StructureModelHeight(type.id);
            }
            this.unitTypes = unitTypes;
            this.ground = ground;
            healthBars = new HealthBars(unitTypes, modelHeights);
            effects = new BattleEffects(unitTypes);
            orderMarkers = new OrderMarkers();
            double margin = OverlayStyle.BOUNDS_MARGIN;
            double top = ground.maxHeight + OverlayStyle.BOUNDS_TOP;
            double[] boundsCenter = { ground.width / 2.0, (top - margin) / 2, ground.height / 2.0 };
            double[] boundsSize = { ground.width + 2 * margin, top + margin, ground.height + 2 * margin };
            batch = new QuadBatch(OverlayStyle.VERTEX_CAPACITY, OverlayStyle.INDEX_CAPACITY, boundsCenter, boundsSize);
            marks = new MarkList(INITIAL_MARKS);
        }

        /// ControllerDeps.marker (x, z world units; kind "move" or "attack"). play-page.ts:358.
        public void AddMarker(double x, double z, string kind)
        {
            orderMarkers.Add(x, z, kind);
        }

        /// False: the billboards of BattleEffects are not drawn (the display driver draws its own effects). The deaths
        /// are still recorded.
        public bool drawEffects = true;

        public void SetStructureTops(float[] tops) { healthBars.SetModelTops(tops); }

        /// EntityViews.unitRadius: the hover ring goes around the drawn model.
        public void SetUnitRadii(float[] radii) { unitRadii = radii; }
        private float[] unitRadii;

        /// BattleEffects.deaths: every death that the viewer saw, oldest first.
        public List<DeathEvent> deaths { get { return effects.deaths; } }

        /// Forwards to BattleEffects.OnSnapshot. Call once per pushed snapshot, after the sight update.
        public void OnSnapshot(MatchView view, Sight sight)
        {
            effects.OnSnapshot(view, sight);
        }

        /// Clears marks and batch, then adds marks in draw order: 1 ghost, 2 selection rings and squares and the rally
        /// marks of a selected structure, 3 order
        /// markers and superweapon markers, 4 effects, 5 structure bars, 6 unit bars, 7 "ineffective" marks; then OverlayGeometry.Append. Throws on a bad input; the
        /// batch may then be partly filled.
        public void Build(OverlayInput input)
        {
            if (input == null) throw new SimException("overlay: Build needs an input");
            if (input.view == null || input.sight == null || input.camera == null)
            {
                throw new SimException("overlay: the input needs a view, a sight and a camera pose");
            }
            if (!IsFinite(input.alpha) || input.alpha < 0 || input.alpha > 1)
            {
                throw new SimException("overlay: alpha must be in [0, 1], got " + input.alpha);
            }
            marks.Clear();
            batch.Clear();
            Controller controller = input.controller;
            if (controller != null)
            {
                SelectionMarks.GhostFrame(SelectionMarks.GhostOf(controller.mode), ground, marks);
                SelectionMarks.BuildRange(controller.mode, input.view.latest, MatchConfig.HUMAN_PLAYER, unitTypes, ground, marks);
                List<RingItem> rings = HudModelModule.SelectionRings(input.view, controller.selection, unitTypes, input.alpha);
                SelectionMarks.Rings(rings, ground, marks);
                SelectionMarks.Rally(controller, input.view, ground, marks);
                SelectionMarks.Paths(controller, input.view, ground, marks);
                HoverRing(input);
            }
            orderMarkers.Update(input.stepMs, ground, marks);
            // The public 3 s markers of superweapon uses (slice 10).
            strikeMarks.Update(input.stepMs, input.view.latest, ground, marks);
            // The rank powers (slice 9): the aim circle and the public markers.
            powerMarks.Update(input.stepMs, input.view.latest, input.aim, controller != null && controller.mode.kind == "power" ? controller.mode.radius : 0, ground, marks);
            effects.Update(input.stepMs, input.view, input.sight, ground, drawEffects ? marks : hiddenMarks);
            hiddenMarks.Clear();
            healthBars.Structures(input.sight.structures, ground, marks, input.view.latest);
            healthBars.Units(input.view, input.sight, input.alpha, ground, marks, controller != null ? controller.selection : null);
            healthBars.Ranks(input.view, input.sight, input.alpha, ground, marks);
            healthBars.Ineffective(input.view, input.sight, input.alpha, ground, Rts.Data.MatchDataModule.MATCH_ARMOR_TABLE, marks);
            OverlayGeometry.Append(batch, marks, ground, input.camera);
        }

        private readonly List<RingItem> hoverItems = new List<RingItem>(1);
        private readonly GroundPoint hoverPosition = new GroundPoint();
        public static readonly double[] HOVER_HOSTILE_COLOR = { 0.94, 0.33, 0.27 };
        public const double HOVER_ALPHA = 0.7;
        /// HudModelModule.RING_SCALE (private there) times 1.35: wider than the selection ring.
        private const double HOVER_RING_SCALE = 2.6 * 1.35;
        /// The ring's diameter is at least this many times the drawn model's half length, so that it shows around
        /// a vehicle whose body hides the selection ring.
        private const double HOVER_AROUND_MODEL = 2.3;
        /// The hover line is this many times the selection ring's (a share of the diameter).
        private const double HOVER_LINE = 1.6;

        private double DrawnRadius(int typeIndex)
        {
            return unitRadii != null && typeIndex < unitRadii.Length ? unitRadii[typeIndex] : 0;
        }

        /// The hover ring: the selection ring of the hovered entity, fainter, red for an entity not the viewer's.
        private void HoverRing(OverlayInput input)
        {
            Snapshot snapshot = input.view.latest;
            int row = input.hoverRow;
            if (row < 0 || snapshot == null || row >= snapshot.count) return;
            UnitTypeDef type = unitTypes[snapshot.typeIndex[row]];
            input.view.PositionOf(row, input.alpha, hoverPosition);
            hoverItems.Clear();
            hoverItems.Add(type.structure == null
                ? new RingItem { x = hoverPosition.x, z = hoverPosition.z, size = Math.Max((HOVER_RING_SCALE * type.radius) / ConstantsModule.FP_ONE, HOVER_AROUND_MODEL * DrawnRadius(snapshot.typeIndex[row])), square = false }
                : new RingItem { x = hoverPosition.x, z = hoverPosition.z, size = type.structure.footprint, square = true });
            int first = marks.count;
            SelectionMarks.Rings(hoverItems, ground, marks);
            double[] color = input.hoverHostile ? HOVER_HOSTILE_COLOR : OverlayStyle.SELECTION_COLOR;
            for (int i = first; i < marks.count; i++)
            {
                marks.items[i].r = color[0];
                marks.items[i].g = color[1];
                marks.items[i].b = color[2];
                marks.items[i].a = HOVER_ALPHA;
                if (type.structure == null) marks.items[i].line *= HOVER_LINE;
            }
        }
    }
}
