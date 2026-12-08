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
