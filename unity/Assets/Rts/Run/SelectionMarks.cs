// Selection rings and squares, and the placement ghost, as marks. Hand-written from the rules of
// src/render/match/rings.ts (update), src/render/match/ghost.ts (update) and the function ghostOf of
// src/web/play-page.ts; the Babylon.js calls of those files have no twin here.
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using static Rts.Play.JsNumber;
using static Rts.Run.FootprintModule;

namespace Rts.Run
{
    public static class SelectionMarks
    {
        /// rings.ts update: per item in order, a Band for a unit or a Frame for a structure, coloured SELECTION_COLOR
        /// with alpha 1. Throws for more than MAX_SELECTION_MARKS items (rings.ts:75).
        /// Band: centre (x, HeightAt(x, z) + RING_LIFT, z) (rings.ts:84); size = item.size;
        ///       line = RING_THICKNESS x size (the torus thickness, rings.ts:19,66); lift = RING_LIFT.
        /// Frame: half = size / 2; centre y = FootprintGround_(HeightAt, x - half, z - half, size).max + SLAB_RISE
        ///       + SQUARE_LIFT (rings.ts:80-82); size = item.size; line = SQUARE_LINE x size (rings.ts:23,32-46).
        ///       Throws when item.size is not an integer: the footprint loop counts whole tiles.
        public static void Rings(List<RingItem> items, Heightfield ground, MarkList out_)
        {
            if (items.Count > OverlayStyle.MAX_SELECTION_MARKS)
            {
                throw new SimException("rings: " + items.Count + " marks, at most " + OverlayStyle.MAX_SELECTION_MARKS);
            }
            FootprintGround footprint = new FootprintGround();
            double[] color = OverlayStyle.SELECTION_COLOR;
            foreach (RingItem item in items)
            {
                Mark mark;
                if (item.square)
                {
                    if (!IsInteger(item.size)) throw new SimException("rings: the square of a structure needs a whole side, got " + item.size);
                    double half = item.size / 2;
                    FootprintGround_(ground.HeightAt, item.x - half, item.z - half, (int)item.size, footprint);
                    mark = out_.Add(MarkShape.Frame);
                    mark.y = footprint.max + SLAB_RISE + OverlayStyle.SQUARE_LIFT;
                    mark.line = OverlayStyle.SQUARE_LINE * item.size;
                }
                else
                {
                    mark = out_.Add(MarkShape.Band);
                    mark.y = ground.HeightAt(item.x, item.z) + OverlayStyle.RING_LIFT;
                    mark.line = OverlayStyle.RING_THICKNESS * item.size;
                    mark.lift = OverlayStyle.RING_LIFT;
                }
                mark.x = item.x;
                mark.z = item.z;
                mark.size = item.size;
                mark.r = color[0];
                mark.g = color[1];
                mark.b = color[2];
                mark.a = 1;
            }
        }

        // The rally marks (new; the browser build draws none): a dotted line on the ground, a ring and a flag.
        private const double RALLY_DOT = 0.16;        // side of a dot of the line
        private const double RALLY_DOT_STEP = 0.55;   // distance between dots
        private const double RALLY_LIFT = 0.1;        // dots above the ground
        private const double RALLY_RING = 0.9;        // ring diameter at the point
        private const double RALLY_POLE_WIDTH = 0.07;
        private const double RALLY_POLE_HEIGHT = 1.5;
        private const double RALLY_CLOTH_WIDTH = 0.55;
        private const double RALLY_CLOTH_HEIGHT = 0.34;

        /// The rally point of the selected structure: a dotted line on the ground from the structure's centre to the
        /// point, a ring at the point and a flag (pole and cloth) on it, in the order-marker colour. Nothing unless the
        /// selection is one structure whose snapshot row has a rally point (Snapshot.rally).
        public static void Rally(Controller controller, MatchView view, Heightfield ground, MarkList out_)
        {
            Snapshot snapshot = view.latest;
            if (snapshot == null || snapshot.rally == null) return;
            if (controller.selectionKind != "structure" || controller.selection.Length != 1) return;
            int row = view.RowOf(controller.selection[0]);
            if (row < 0 || snapshot.rally[row * 2] == ConstantsModule.NO_RALLY) return;
            double fromX = ConvertModule.ToWorld(snapshot.x[row]);
            double fromZ = ConvertModule.ToWorld(snapshot.y[row]);
            double x = ConvertModule.ToWorld(snapshot.rally[row * 2]);
            double z = ConvertModule.ToWorld(snapshot.rally[row * 2 + 1]);
            double[] color = OverlayStyle.MARKER_MOVE;
            double length = Sqrt((x - fromX) * (x - fromX) + (z - fromZ) * (z - fromZ));
            // ponytail: flat dots, not a ribbon; fine on the gentle slopes of the maps.
            int dots = (int)(length / RALLY_DOT_STEP);
            for (int k = 1; k < dots; k++)
            {
                double t = k * RALLY_DOT_STEP / length;
                double dotX = fromX + (x - fromX) * t;
                double dotZ = fromZ + (z - fromZ) * t;
                Mark dot = out_.Add(MarkShape.Plate);
                SetMark(dot, dotX, ground.HeightAt(dotX, dotZ) + RALLY_LIFT, dotZ, RALLY_DOT, color, 0.85);
            }
            double groundY = ground.HeightAt(x, z);
            Mark ring = out_.Add(MarkShape.Band);
            SetMark(ring, x, groundY + OverlayStyle.RING_LIFT, z, RALLY_RING, color, 1);
            ring.line = OverlayStyle.RING_THICKNESS * RALLY_RING;
            ring.lift = OverlayStyle.RING_LIFT;
            Mark pole = out_.Add(MarkShape.Billboard);
            SetMark(pole, x, groundY + RALLY_POLE_HEIGHT / 2, z, RALLY_POLE_WIDTH, OverlayStyle.SELECTION_COLOR, 1);
            pole.height = RALLY_POLE_HEIGHT;
            Mark cloth = out_.Add(MarkShape.Billboard);
            SetMark(cloth, x, groundY + RALLY_POLE_HEIGHT - RALLY_CLOTH_HEIGHT / 2, z, RALLY_CLOTH_WIDTH, color, 1);
            cloth.height = RALLY_CLOTH_HEIGHT;
            cloth.shift = (RALLY_CLOTH_WIDTH + RALLY_POLE_WIDTH) / 2;
        }

        // The order paths (new): what each selected unit will do, from Snapshot.path.
        private const double PATH_DOT = 0.12;
        private const double PATH_DOT_STEP = 0.45;
        private const double PATH_RING = 0.7;

        /// The colour of a path step: amber for a move or a capture, red for an attack, an attack-move or attack
        /// ground, blue for a patrol, teal for a guard, the selection colour for hold.
        private static double[] PathColor(int kind)
        {
            switch (kind)
            {
                case ConstantsModule.ORDER_ATTACK_MOVE:
                case ConstantsModule.ORDER_ATTACK:
                case ConstantsModule.ORDER_GROUND: return OverlayStyle.MARKER_ATTACK;
                case ConstantsModule.ORDER_PATROL: return OverlayStyle.MARKER_PATROL;
                case ConstantsModule.ORDER_GUARD: return OverlayStyle.MARKER_GUARD;
                case ConstantsModule.ORDER_HOLD: return OverlayStyle.SELECTION_COLOR;
                default: return OverlayStyle.MARKER_MOVE;
            }
        }

        /// The orders of the selected units (Snapshot.path): from each unit a dotted line through its current and
        /// queued steps, each step's colour, and a ring at each step. A patrol's line goes back to its start.
        /// Nothing without a unit selection or path data.
        public static void Paths(Controller controller, MatchView view, Heightfield ground, MarkList out_)
        {
            Snapshot snapshot = view.latest;
            if (snapshot == null || snapshot.path == null || controller.selectionKind != "units") return;
            foreach (EntityRef selected in controller.selection)
            {
                int row = view.RowOf(selected);
                if (row < 0) continue;
                int at = row * ProtocolModule.PATH_FIELDS;
                double fromX = ConvertModule.ToWorld(snapshot.x[row]);
                double fromZ = ConvertModule.ToWorld(snapshot.y[row]);
                for (int k = 0; k < snapshot.path[at]; k++)
                {
                    int kind = snapshot.path[at + 1 + 3 * k];
                    double x = ConvertModule.ToWorld(snapshot.path[at + 2 + 3 * k]);
                    double z = ConvertModule.ToWorld(snapshot.path[at + 3 + 3 * k]);
                    double[] color = PathColor(kind);
                    DottedLine(fromX, fromZ, x, z, color, ground, out_);
                    Mark ring = out_.Add(MarkShape.Band);
                    SetMark(ring, x, ground.HeightAt(x, z) + OverlayStyle.RING_LIFT, z, PATH_RING, color, 0.9);
                    ring.line = OverlayStyle.RING_THICKNESS * PATH_RING * 1.5;
                    ring.lift = OverlayStyle.RING_LIFT;
                    fromX = x;
                    fromZ = z;
                }
            }
        }

        private static void DottedLine(double fromX, double fromZ, double x, double z, double[] color, Heightfield ground, MarkList out_)
        {
            double length = Sqrt((x - fromX) * (x - fromX) + (z - fromZ) * (z - fromZ));
            int dots = (int)(length / PATH_DOT_STEP);
            for (int k = 1; k < dots; k++)
            {
                double t = k * PATH_DOT_STEP / length;
                double dotX = fromX + (x - fromX) * t;
                double dotZ = fromZ + (z - fromZ) * t;
                Mark dot = out_.Add(MarkShape.Plate);
                SetMark(dot, dotX, ground.HeightAt(dotX, dotZ) + RALLY_LIFT, dotZ, PATH_DOT, color, 0.8);
            }
        }

        private static void SetMark(Mark mark, double x, double y, double z, double size, double[] color, double a)
        {
            mark.x = x;
            mark.y = y;
            mark.z = z;
            mark.size = size;
            mark.r = color[0];
            mark.g = color[1];
            mark.b = color[2];
            mark.a = a;
        }

        /// play-page.ts ghostOf (play-page.ts:134-138): null unless mode.kind is "place" and mode.tile is not null.
        /// The state is "ok" when the refusal is null, "pending" when it is "pending", else "blocked".
        /// The only ghostOf of the Unity build.
        public static GhostState GhostOf(Mode mode)
        {
            if (mode.kind != "place" || mode.tile == null) return null;
            string state = mode.refusal == null ? "ok" : mode.refusal == "pending" ? "pending" : "blocked";
            return new GhostState { tileX = mode.tile.x, tileY = mode.tile.y, footprint = mode.footprint, state = state };
        }

        /// ghost.ts update. null adds nothing. Else one Plate (ghost.ts:45-50): centre x = tileX + footprint / 2,
        /// z = tileY + footprint / 2, y = FootprintGround_(HeightAt, tileX, tileY, footprint).max + SLAB_RISE
        /// + GHOST_LIFT; size = footprint; colour by state; alpha GHOST_ALPHA. The browser's box is 0.05 thick
        /// (ghost.ts:17); the plate is flat at the box's centre height.
        /// The Unity match draws GhostFrame instead; this port stays for the parity tests.
        /// Throws for a footprint below 1 (ghost.ts:46) and for a state other than "ok", "blocked" and "pending";
        /// out_ is then unchanged.
        public static void Ghost(GhostState ghost, Heightfield ground, MarkList out_)
        {
            if (ghost == null) return;
            int footprint = ghost.footprint;
            if (footprint < 1) throw new SimException("ghost: footprint must be a positive integer, got " + footprint);
            double[] color = GhostColor(ghost.state);
            FootprintGround level = FootprintGround_(ground.HeightAt, ghost.tileX, ghost.tileY, footprint, new FootprintGround());
            Mark mark = out_.Add(MarkShape.Plate);
            mark.x = ghost.tileX + footprint / 2.0;
            mark.y = level.max + SLAB_RISE + OverlayStyle.GHOST_LIFT;
            mark.z = ghost.tileY + footprint / 2.0;
            mark.size = footprint;
            mark.r = color[0];
            mark.g = color[1];
            mark.b = color[2];
            mark.a = OverlayStyle.GHOST_ALPHA;
        }

        /// new: the Unity match's ghost mark. Ghost's place and colour, but the outline of the footprint (a Frame,
        /// line SQUARE_LINE x footprint, alpha 1) instead of the filled plate: the display driver draws a see-through
        /// copy of the building (Rts.Game.PlacementView), and the frame shows the tiles it takes.
        public static void GhostFrame(GhostState ghost, Heightfield ground, MarkList out_)
        {
            int first = out_.count;
            Ghost(ghost, ground, out_);
            if (out_.count == first) return;
            Mark mark = out_.items[first];
            mark.shape = MarkShape.Frame;
            mark.line = OverlayStyle.SQUARE_LINE * mark.size;
            mark.a = 1;
        }

        // The build range (new): a dotted line on the ground around the own complete structures while placing.
        private const double RANGE_DOT = 0.3;
        private const double RANGE_DOT_STEP = 0.9;
        private const double RANGE_LIFT = 0.12;
        private static readonly double[] RANGE_COLOR = { 0.85, 0.95, 0.9 };
        private static readonly List<double> rangeX = new List<double>(), rangeZ = new List<double>();

        /// In place mode, the edge of the area where the new building's centre may go: dots on the circles of
        /// radius BUILD_RANGE around the centres of `player`'s complete structures, but not inside another circle,
        /// so the line is the outline of their union.
        public static void BuildRange(Mode mode, Snapshot snapshot, int player, UnitTypeDef[] types, Heightfield ground, MarkList out_)
        {
            if (mode.kind != "place" || snapshot == null) return;
            double radius = (double)ConstantsModule.BUILD_RANGE / ConstantsModule.FP_ONE;
            rangeX.Clear();
            rangeZ.Clear();
            for (int row = 0; row < snapshot.count; row++)
            {
                if (!PlayFeel.IsRangeSource(snapshot, row, player, types)) continue;
                rangeX.Add(ConvertModule.ToWorld(snapshot.x[row]));
                rangeZ.Add(ConvertModule.ToWorld(snapshot.y[row]));
            }
            int dots = (int)Ceil(2 * PI * radius / RANGE_DOT_STEP);
            double inside = (radius - 0.05) * (radius - 0.05);
            for (int c = 0; c < rangeX.Count; c++)
            {
                for (int k = 0; k < dots; k++)
                {
                    double angle = 2 * PI * k / dots;
                    double x = rangeX[c] + radius * Cos(angle), z = rangeZ[c] + radius * Sin(angle);
                    if (x < 0 || z < 0 || x > ground.width || z > ground.height) continue;
                    bool covered = false;
                    for (int o = 0; o < rangeX.Count && !covered; o++)
                    {
                        double dx = x - rangeX[o], dz = z - rangeZ[o];
                        covered = o != c && dx * dx + dz * dz < inside;
                    }
                    if (covered) continue;
                    Mark dot = out_.Add(MarkShape.Plate);
                    SetMark(dot, x, ground.HeightAt(x, z) + RANGE_LIFT, z, RANGE_DOT, RANGE_COLOR, 0.55);
                }
            }
        }

        /// ghost.ts STATE_COLORS (ghost.ts:11-15).
        private static double[] GhostColor(string state)
        {
            switch (state)
            {
                case "ok": return OverlayStyle.GHOST_OK;
                case "blocked": return OverlayStyle.GHOST_BLOCKED;
                case "pending": return OverlayStyle.GHOST_PENDING;
                default: throw new SimException("ghost: unknown state \"" + state + "\"");
            }
        }
    }
}
