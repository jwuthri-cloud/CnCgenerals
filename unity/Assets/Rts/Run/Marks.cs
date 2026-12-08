// The items of the overlay of one frame, before they become triangles (OverlayGeometry).
// Hand-written; no TypeScript twin. A mark holds the numbers of one thin instance of the browser build: its
// position, its scale and its colour (src/render/match/rings.ts, ghost.ts, markers.ts, src/render/overlay/).
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    public enum MarkShape
    {
        Band = 0, // a flat ring (selection ring, order marker); each vertex follows the ground under it
        Frame = 1, // a flat square outline (selection square of a structure) at height y
        Plate = 2, // a flat filled square (placement ghost) at height y
        Billboard = 3, // a rectangle that faces the camera (bars, effects)
    }

    /// One overlay item. Reused from frame to frame by MarkList.
    public sealed class Mark
    {
        public MarkShape shape;
        /// The centre, world units. Band: y = HeightAt(x, z) + lift, the browser's value; the vertices use the
        /// ground under each of them.
        public double x, y, z;
        public double size; // Band: diameter of the band's centre line; Frame, Plate: side; Billboard: width
        public double height; // Billboard: height; 0 otherwise
        public double line; // Band: band width; Frame: line width (world units); 0 otherwise
        public double lift; // Band: height of each vertex above the ground under it; 0 otherwise
        public double shift; // Billboard: offset of the centre along the camera's right axis; 0 otherwise
        public double r, g, b; // sRGB components in [0, 1], as the TypeScript gives them
        public double a; // alpha in [0, 1]
    }

    /// The marks of one frame, in draw order. Grows by doubling and keeps its Mark objects.
    public sealed class MarkList
    {
        public Mark[] items; // items[0 .. count - 1] are in use
        public int count;

        /// Throws when initialCapacity is below 1.
        public MarkList(int initialCapacity)
        {
            if (initialCapacity < 1) throw new SimException("mark list: initial capacity must be at least 1, got " + initialCapacity);
            items = new Mark[initialCapacity];
        }

        /// Sets count to 0. Keeps the Mark objects for the next frame.
        public void Clear()
        {
            count = 0;
        }

        /// The next mark, with every field set to 0 and the shape set.
        public Mark Add(MarkShape shape)
        {
            if (count == items.Length)
            {
                Mark[] grown = new Mark[items.Length * 2];
                Array.Copy(items, grown, count);
                items = grown;
            }
            Mark mark = items[count];
            if (mark == null)
            {
                mark = new Mark();
                items[count] = mark;
            }
            mark.shape = shape;
            mark.x = 0;
            mark.y = 0;
            mark.z = 0;
            mark.size = 0;
            mark.height = 0;
            mark.line = 0;
            mark.lift = 0;
            mark.shift = 0;
            mark.r = 0;
            mark.g = 0;
            mark.b = 0;
            mark.a = 0;
            count++;
            return mark;
        }
    }
}
