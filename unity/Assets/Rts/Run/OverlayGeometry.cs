// Turns the marks of one frame into the triangles of the overlay mesh. Hand-written; no TypeScript twin: the browser
// build draws a torus or a box per thin instance, the Unity build draws flat bands and quads with vertex colours.
// Winding: every triangle is clockwise seen from the front (docs/unity/unity-layer.md, section 7.2). For a mark on the
// ground the front is the top: seen from above, x points right and z points up.
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    public static class OverlayGeometry
    {
        /// Segments of a band: the tessellation of the browser's torus (rings.ts:66, markers.ts:37).
        public const int BAND_SEGMENTS = 32;

        /// Appends marks[0 .. count - 1] to the batch, in list order. Colours: VertexColor.LinearByte of r, g, b and
        /// VertexColor.AlphaByte of a, the same on every vertex of a mark.
        /// Band: 2 x 32 vertices, inner then outer per angle 2 PI k / 32 (k = 0..31), radii size / 2 - line / 2 and
        ///       size / 2 + line / 2; each vertex at ground.HeightAt(vx, vz) + lift. Triangles per segment k, with
        ///       k1 = (k + 1) % 32: (inner k, inner k1, outer k1), (inner k, outer k1, outer k).
        /// Frame: 4 quads at height y around (x, z), with s = size and L = line: the two sides along x cover x in
        ///       [-s/2, s/2] and z in [-s/2, -s/2 + L] or [s/2 - L, s/2]; the two sides along z cover x in
        ///       [-s/2, -s/2 + L] or [s/2 - L, s/2] and z in [-s/2 + L, s/2 - L].
        /// Plate: 1 quad at height y, x and z in centre -+ size / 2.
        /// Billboard: centre c = (x, y, z) + right x shift; corners c -+ right x size / 2 -+ up x height / 2, with right
        ///       and up the camera's axes (camera.rightX..Z, camera.upX..Z).
        /// A quad with corners a = (x0, z0), b = (x0, z1), c = (x1, z1), d = (x1, z0), where x0 < x1 and z0 < z1 (for a
        /// billboard: a = bottom left, b = top left, c = top right, d = bottom right), gives the triangles (a, b, c)
        /// and (a, c, d).
        /// Throws for an unknown shape, for a billboard without a camera pose, and when the batch is full.
        public static void Append(QuadBatch batch, MarkList marks, Heightfield ground, CameraPose camera)
        {
            for (int i = 0; i < marks.count; i++)
            {
                Mark mark = marks.items[i];
                byte r = VertexColor.LinearByte(mark.r);
                byte g = VertexColor.LinearByte(mark.g);
                byte b = VertexColor.LinearByte(mark.b);
                byte a = VertexColor.AlphaByte(mark.a);
                switch (mark.shape)
                {
                    case MarkShape.Band:
                        AppendBand(batch, mark, ground, r, g, b, a);
                        break;
                    case MarkShape.Frame:
                        AppendFrame(batch, mark, r, g, b, a);
                        break;
                    case MarkShape.Plate:
                        AppendPlate(batch, mark, r, g, b, a);
                        break;
                    case MarkShape.Billboard:
                        if (camera == null) throw new SimException("overlay geometry: a billboard needs the camera pose");
                        AppendBillboard(batch, mark, camera, r, g, b, a);
                        break;
                    default:
                        throw new SimException("overlay geometry: unknown mark shape " + (int)mark.shape);
                }
            }
        }

        private static void AppendBand(QuadBatch batch, Mark mark, Heightfield ground, byte r, byte g, byte b, byte a)
        {
            double innerRadius = mark.size / 2 - mark.line / 2;
            double outerRadius = mark.size / 2 + mark.line / 2;
            int first = batch.vertexCount;
            for (int k = 0; k < BAND_SEGMENTS; k++)
            {
                double angle = (2 * PI * k) / BAND_SEGMENTS;
                double cos = Cos(angle);
                double sin = Sin(angle);
                double innerX = mark.x + innerRadius * cos;
                double innerZ = mark.z + innerRadius * sin;
                double outerX = mark.x + outerRadius * cos;
                double outerZ = mark.z + outerRadius * sin;
                batch.AddVertex(innerX, ground.HeightAt(innerX, innerZ) + mark.lift, innerZ, r, g, b, a);
                batch.AddVertex(outerX, ground.HeightAt(outerX, outerZ) + mark.lift, outerZ, r, g, b, a);
            }
            for (int k = 0; k < BAND_SEGMENTS; k++)
            {
                int k1 = (k + 1) % BAND_SEGMENTS;
                int innerK = first + 2 * k;
                int outerK = innerK + 1;
                int innerK1 = first + 2 * k1;
                int outerK1 = innerK1 + 1;
                batch.AddTriangle(innerK, innerK1, outerK1);
                batch.AddTriangle(innerK1, outerK1, outerK);
            }
        }

        private static void AppendFrame(QuadBatch batch, Mark mark, byte r, byte g, byte b, byte a)
        {
            double half = mark.size / 2;
            double left = mark.x - half;
            double right = mark.x + half;
            double near = mark.z - half;
            double far = mark.z + half;
            double line = mark.line;
            // The two sides along x, full length.
            AddFlatQuad(batch, left, right, near, near + line, mark.y, r, g, b, a);
            AddFlatQuad(batch, left, right, far - line, far, mark.y, r, g, b, a);
            // The two sides along z, between them.
            AddFlatQuad(batch, left, left + line, near + line, far - line, mark.y, r, g, b, a);
            AddFlatQuad(batch, right - line, right, near + line, far - line, mark.y, r, g, b, a);
        }

        private static void AppendPlate(QuadBatch batch, Mark mark, byte r, byte g, byte b, byte a)
        {
            double half = mark.size / 2;
            AddFlatQuad(batch, mark.x - half, mark.x + half, mark.z - half, mark.z + half, mark.y, r, g, b, a);
        }

        private static void AppendBillboard(QuadBatch batch, Mark mark, CameraPose camera, byte r, byte g, byte b, byte a)
        {
            double centreX = mark.x + camera.rightX * mark.shift;
            double centreY = mark.y + camera.rightY * mark.shift;
            double centreZ = mark.z + camera.rightZ * mark.shift;
            double halfWidth = mark.size / 2;
            double halfHeight = mark.height / 2;
            double acrossX = camera.rightX * halfWidth;
            double acrossY = camera.rightY * halfWidth;
            double acrossZ = camera.rightZ * halfWidth;
            double upX = camera.upX * halfHeight;
            double upY = camera.upY * halfHeight;
            double upZ = camera.upZ * halfHeight;
            int bottomLeft = batch.AddVertex(centreX - acrossX - upX, centreY - acrossY - upY, centreZ - acrossZ - upZ, r, g, b, a);
            int topLeft = batch.AddVertex(centreX - acrossX + upX, centreY - acrossY + upY, centreZ - acrossZ + upZ, r, g, b, a);
            int topRight = batch.AddVertex(centreX + acrossX + upX, centreY + acrossY + upY, centreZ + acrossZ + upZ, r, g, b, a);
            int bottomRight = batch.AddVertex(centreX + acrossX - upX, centreY + acrossY - upY, centreZ + acrossZ - upZ, r, g, b, a);
            batch.AddTriangle(bottomLeft, topLeft, topRight);
            batch.AddTriangle(bottomLeft, topRight, bottomRight);
        }

        /// A flat quad at height y over x in [x0, x1] and z in [z0, z1].
        private static void AddFlatQuad(QuadBatch batch, double x0, double x1, double z0, double z1, double y, byte r, byte g, byte b, byte a)
        {
            int cornerA = batch.AddVertex(x0, y, z0, r, g, b, a);
            int cornerB = batch.AddVertex(x0, y, z1, r, g, b, a);
            int cornerC = batch.AddVertex(x1, y, z1, r, g, b, a);
            int cornerD = batch.AddVertex(x1, y, z0, r, g, b, a);
            batch.AddTriangle(cornerA, cornerB, cornerC);
            batch.AddTriangle(cornerA, cornerC, cornerD);
        }
    }
}
