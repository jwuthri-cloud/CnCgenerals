// Port of src/render/match/ground-geometry.ts (docs/unity/port-conventions.md).
// Geometry of the match ground (play-spec section 11 "Terrain"), as plain arrays: no engine, so it can be tested.
//
// Heightfield.HeightAt interpolates the four corners of a tile bilinearly; units, rings, markers, picking and the
// camera use it. Two flat triangles per tile would differ from that surface inside the tile by up to
// |h00 + h11 - h10 - h01| / 4. Each tile is therefore a fan of four triangles around a centre vertex at the
// bilinear value of the centre (the mean of the corners). The mesh then equals HeightAt at every corner, along
// every tile edge and at every tile centre, and differs from it inside a tile by at most a sixteenth of that sum.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;
using Rts.Play;

namespace Rts.Run
{
    public static class GroundGeometryModule
    {
        /// TS: groundGeometry. Renamed with "_" because the type GroundGeometry would hide it.
        /// TS takes Pick<Heightfield, 'width' | 'height' | 'corners'>; C# takes the Heightfield.
        /// Throws SimException when ground.corners.Length != (width + 1) * (height + 1).
        public static GroundGeometry GroundGeometry_(Heightfield ground)
        {
            int width = ground.width;
            int height = ground.height;
            float[] corners = ground.corners;
            int columns = width + 1;
            int cornerCount = columns * (height + 1);
            if (corners.Length != cornerCount)
            {
                throw new SimException("groundGeometry: expected " + cornerCount + " corner heights, got " + corners.Length);
            }
            int vertexCount = cornerCount + width * height;
            float[] positions = new float[vertexCount * 3];
            float[] normals = new float[vertexCount * 3];
            float[] uvs = new float[vertexCount * 2];

            // Corner normals from central differences of the corner heights.
            for (int z = 0; z <= height; z++)
            {
                for (int x = 0; x <= width; x++)
                {
                    int x0 = Max(0, x - 1);
                    int x1 = Min(width, x + 1);
                    int z0 = Max(0, z - 1);
                    int z1 = Min(height, z + 1);
                    // JS reads a Float32Array element as a double: widen before the subtraction.
                    double slopeX = ((double)corners[z * columns + x1] - corners[z * columns + x0]) / (x1 - x0);
                    double slopeZ = ((double)corners[z1 * columns + x] - corners[z0 * columns + x]) / (z1 - z0);
                    SetVertex(positions, normals, uvs, width, height, z * columns + x, x, corners[z * columns + x], z, slopeX, slopeZ);
                }
            }

            uint[] indices = new uint[width * height * 12];
            int k = 0;
            for (int z = 0; z < height; z++)
            {
                for (int x = 0; x < width; x++)
                {
                    int v00 = z * columns + x;
                    int v10 = v00 + 1;
                    int v01 = v00 + columns;
                    int v11 = v01 + 1;
                    double h00 = corners[v00];
                    double h10 = corners[v10];
                    double h01 = corners[v01];
                    double h11 = corners[v11];
                    int centre = cornerCount + z * width + x;
                    // The bilinear surface at the centre: its value is the mean, its slopes the mean edge slopes.
                    SetVertex(positions, normals, uvs, width, height, centre, x + 0.5, (h00 + h10 + h01 + h11) / 4, z + 0.5,
                              (h10 + h11 - h00 - h01) / 2, (h01 + h11 - h00 - h10) / 2);
                    // TS: indices.set([v00, v10, centre, v10, v11, centre, v11, v01, centre, v01, v00, centre], k).
                    indices[k] = (uint)v00;
                    indices[k + 1] = (uint)v10;
                    indices[k + 2] = (uint)centre;
                    indices[k + 3] = (uint)v10;
                    indices[k + 4] = (uint)v11;
                    indices[k + 5] = (uint)centre;
                    indices[k + 6] = (uint)v11;
                    indices[k + 7] = (uint)v01;
                    indices[k + 8] = (uint)centre;
                    indices[k + 9] = (uint)v01;
                    indices[k + 10] = (uint)v00;
                    indices[k + 11] = (uint)centre;
                    k += 12;
                }
            }
            return new GroundGeometry { positions = positions, normals = normals, uvs = uvs, indices = indices };
        }

        /// TS: the closure setVertex of groundGeometry. Computes in double and stores each value as a float
        /// (TS Float32Array). uv = (x / width, z / height): real division.
        private static void SetVertex(float[] positions, float[] normals, float[] uvs, int width, int height,
                                      int v, double x, double y, double z, double slopeX, double slopeZ)
        {
            positions[v * 3] = (float)x;
            positions[v * 3 + 1] = (float)y;
            positions[v * 3 + 2] = (float)z;
            double inverseLength = 1 / Sqrt(slopeX * slopeX + 1 + slopeZ * slopeZ);
            normals[v * 3] = (float)(-slopeX * inverseLength);
            normals[v * 3 + 1] = (float)inverseLength;
            normals[v * 3 + 2] = (float)(-slopeZ * inverseLength);
            uvs[v * 2] = (float)(x / width);
            uvs[v * 2 + 1] = (float)(z / height);
        }
    }

    /// TS: GroundGeometry. Babylon order and winding (counter-clockwise from above). Unity uses TerrainData.indices.
    public sealed class GroundGeometry
    {
        /// xyz per vertex: the (width + 1) * (height + 1) corners, row-major, then the width * height tile centres.
        public float[] positions;
        /// Unit normals, xyz per vertex.
        public float[] normals;
        /// u = x / width, v = z / height.
        public float[] uvs;
        /// TS Uint32Array: four triangles per tile, wound so that their front faces point up in Babylon's
        /// left-handed system.
        public uint[] indices;
    }
}
