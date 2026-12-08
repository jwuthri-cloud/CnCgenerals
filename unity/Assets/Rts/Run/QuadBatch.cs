// The overlay mesh of one frame: triangles with a position and a colour per vertex, no texture.
// Hand-written; no TypeScript twin (the browser build draws a torus or a box per thin instance).
// The arrays have a fixed size, and the counts say how many values are in use (docs/unity/unity-layer.md,
// section 7.2, "Buffers for the engine"). The display driver copies the values in use into one Unity mesh.
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    public sealed class QuadBatch
    {
        /// The largest vertex capacity: a Unity mesh has 16-bit indices by default (indices 0 to 65535).
        public const int MAX_VERTICES = 65536;

        public readonly int vertexCapacity; // vertices
        public readonly int indexCapacity; // indices, three per triangle
        /// x, y, z per vertex in world units, Unity axes; length 3 * vertexCapacity.
        public readonly float[] positions;
        public int positionCount; // values in use: 3 * vertexCount
        /// r, g, b, a per vertex: r, g, b are linear-light bytes (VertexColor), a is straight alpha.
        public readonly byte[] colors;
        public int colorCount; // values in use: 4 * vertexCount
        /// Three per triangle, clockwise seen from the front (from above for a mark on the ground).
        public readonly int[] indices;
        public int indexCount; // values in use
        public int vertexCount; // vertices in use

        /// A box that holds every vertex this batch can get, Unity axes, world units: the mesh bounds, so that the
        /// mesh is never culled wrongly. A copy of the constructor's arrays.
        public readonly double[] boundsCenter; // x, y, z
        public readonly double[] boundsSize; // the full size along x, y, z (not the half)

        /// Throws when vertexCapacity is not in [3, MAX_VERTICES], when indexCapacity is not a positive multiple
        /// of 3, or when a bounds array does not hold 3 finite values, with every size above 0.
        public QuadBatch(int vertexCapacity, int indexCapacity, double[] boundsCenter, double[] boundsSize)
        {
            if (vertexCapacity < 3 || vertexCapacity > MAX_VERTICES)
            {
                throw new SimException("quad batch: vertex capacity must be in [3, " + MAX_VERTICES + "], got " + vertexCapacity);
            }
            if (indexCapacity < 3 || indexCapacity % 3 != 0)
            {
                throw new SimException("quad batch: index capacity must be a positive multiple of 3, got " + indexCapacity);
            }
            this.boundsCenter = CopyBounds(boundsCenter, "center", false);
            this.boundsSize = CopyBounds(boundsSize, "size", true);
            this.vertexCapacity = vertexCapacity;
            this.indexCapacity = indexCapacity;
            positions = new float[3 * vertexCapacity];
            colors = new byte[4 * vertexCapacity];
            indices = new int[indexCapacity];
        }

        private static double[] CopyBounds(double[] values, string name, bool positive)
        {
            if (values == null || values.Length != 3)
            {
                throw new SimException("quad batch: bounds " + name + " must hold 3 values");
            }
            double[] copy = new double[3];
            for (int i = 0; i < 3; i++)
            {
                double value = values[i];
                if (!IsFinite(value)) throw new SimException("quad batch: bounds " + name + " must be finite, got " + value);
                if (positive && !(value > 0)) throw new SimException("quad batch: bounds size must be above 0, got " + value);
                copy[i] = value;
            }
            return copy;
        }

        /// Sets the four counts to 0. Keeps the arrays.
        public void Clear()
        {
            positionCount = 0;
            colorCount = 0;
            indexCount = 0;
            vertexCount = 0;
        }

        /// Adds a vertex and returns its index. Stores (float)x, (float)y, (float)z. Throws when the batch is full
        /// and when a coordinate is not finite as a float (NaN, an infinity, or a value beyond the float range).
        public int AddVertex(double x, double y, double z, byte r, byte g, byte b, byte a)
        {
            if (vertexCount >= vertexCapacity) throw new SimException("quad batch: more than " + vertexCapacity + " vertices");
            float fx = (float)x;
            float fy = (float)y;
            float fz = (float)z;
            if (!IsFinite(fx) || !IsFinite(fy) || !IsFinite(fz))
            {
                throw new SimException("quad batch: vertex is not finite: (" + x + ", " + y + ", " + z + ")");
            }
            int p = positionCount;
            positions[p] = fx;
            positions[p + 1] = fy;
            positions[p + 2] = fz;
            positionCount = p + 3;
            int c = colorCount;
            colors[c] = r;
            colors[c + 1] = g;
            colors[c + 2] = b;
            colors[c + 3] = a;
            colorCount = c + 4;
            int index = vertexCount;
            vertexCount = index + 1;
            return index;
        }

        /// Adds one triangle (a, b, c), in that order. Throws when the index array is full or when an index is not
        /// a vertex in use (0 to vertexCount - 1).
        public void AddTriangle(int a, int b, int c)
        {
            if (indexCount + 3 > indexCapacity) throw new SimException("quad batch: more than " + indexCapacity + " indices");
            CheckIndex(a);
            CheckIndex(b);
            CheckIndex(c);
            int i = indexCount;
            indices[i] = a;
            indices[i + 1] = b;
            indices[i + 2] = c;
            indexCount = i + 3;
        }

        private void CheckIndex(int index)
        {
            if (index < 0 || index >= vertexCount)
            {
                throw new SimException("quad batch: index " + index + " is not a vertex (" + vertexCount + " in use)");
            }
        }
    }
}
