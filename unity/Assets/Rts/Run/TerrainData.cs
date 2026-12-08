// What the display driver needs to draw the ground of one map: the ground mesh, its colour texture, the water quad and
// the fog mesh. Written by hand. It holds the rules of src/render/match/map-terrain.ts (createMapTerrain,
// buildGroundMesh, buildWaterMesh) and src/render/match/ground-geometry.ts, with the winding that Unity needs.
// The material values (colours, smoothness, render queues) are in MatchMaterials, not here.
//
// Winding: the TypeScript winds every triangle counter-clockwise seen from above, which is Babylon.js's front.
// Unity's front is clockwise. Both engines are left-handed with y up, so the positions stay the same and only the
// 2nd and 3rd index of every triangle swap.
using System;
using Rts.Sim;
using Rts.Play;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    /// Built once; never changes. Every array has exactly the length in use.
    public sealed class TerrainData
    {
        /// How far the fog mesh lies above the ground and the water, in world units, straight up.
        public const double FOG_LIFT = 0.1;

        /// Throws SimException: MapTerrainModule.CheckGround (the map and the ground differ in size) and
        /// GroundGeometryModule.GroundGeometry_.
        public static TerrainData Build(MapRender map, Heightfield ground)
        {
            // map-terrain.ts createMapTerrain: the check comes first.
            MapTerrainModule.CheckGround(map, ground);

            // map-terrain.ts buildGroundMesh: the arrays of groundGeometry, with Unity's winding.
            GroundGeometry geometry = GroundGeometryModule.GroundGeometry_(ground);
            int vertexCount = geometry.positions.Length / 3;
            int[] indices = new int[geometry.indices.Length];
            for (int k = 0; k < indices.Length; k += 3)
            {
                indices[k] = (int)geometry.indices[k];
                indices[k + 1] = (int)geometry.indices[k + 2];
                indices[k + 2] = (int)geometry.indices[k + 1];
            }

            // map-terrain.ts bakeColorTexture.
            byte[] colorPixels = MapTerrainModule.BakeColorTexture(map, ground);

            // map-terrain.ts buildWaterMesh: one flat quad over the whole map at the water height. The ground above the
            // water hides it by depth. The engine keeps vertex data as floats.
            float waterY = (float)ground.waterHeight;
            float right = ground.width;
            float far = ground.height;
            float[] waterPositions = { 0, waterY, 0, right, waterY, 0, right, waterY, far, 0, waterY, far };
            float[] waterNormals = { 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0 };
            // The TS quad has no texture coordinates; these keep every attribute of a Unity mesh filled.
            float[] waterUvs = { 0, 0, 1, 0, 1, 1, 0, 1 };
            // TS { 0, 1, 2, 0, 2, 3 } with the 2nd and 3rd index of each triangle swapped.
            int[] waterIndices = { 0, 2, 1, 0, 3, 2 };

            // The fog mesh: the ground raised straight up by FOG_LIFT, and never below the water surface plus FOG_LIFT,
            // so that it darkens the water too (fog-plugin.ts darkens the ground and the water). The x and z of each
            // vertex stay those of the ground, so the fog texel under each point is exact. Computed in double.
            float[] positions = geometry.positions;
            float[] fogPositions = new float[positions.Length];
            for (int v = 0; v < vertexCount; v++)
            {
                fogPositions[v * 3] = positions[v * 3];
                fogPositions[v * 3 + 1] = (float)(Max(positions[v * 3 + 1], ground.waterHeight) + FOG_LIFT);
                fogPositions[v * 3 + 2] = positions[v * 3 + 2];
            }
            // White: Sprites/Default multiplies the texture by the vertex colour. 255 is the same in sRGB and linear.
            byte[] fogColors = Js.FilledBytes(vertexCount * 4, 255);

            return new TerrainData(vertexCount, positions, geometry.normals, geometry.uvs, indices,
                                   map.width * MapTerrainModule.TEXELS_PER_TILE, map.height * MapTerrainModule.TEXELS_PER_TILE,
                                   colorPixels, MapTerrainModule.COLOR_ANISOTROPY,
                                   waterPositions, waterNormals, waterUvs, waterIndices, fogPositions, fogColors);
        }

        // ---- ground mesh (vertexCount = (width + 1) * (height + 1) + width * height)
        public readonly int vertexCount;
        /// x, y, z per vertex, world units: GroundGeometry.positions (the same array).
        public readonly float[] positions;
        /// Unit normals, x, y, z per vertex: GroundGeometry.normals.
        public readonly float[] normals;
        /// u, v per vertex: u = x / width, v = z / height. GroundGeometry.uvs. The fog mesh uses them too.
        public readonly float[] uvs;
        /// 12 per tile, clockwise seen from above (Unity's front): GroundGeometry.indices with the 2nd and 3rd index
        /// of every triangle swapped. The fog mesh uses them too.
        public readonly int[] indices;

        // ---- colour texture of the ground
        /// Texels: map.width * 4.
        public readonly int colorWidth;
        /// Texels: map.height * 4.
        public readonly int colorHeight;
        /// r, g, b, a per texel, sRGB, alpha 255. Row r = texel row r from z = 0 (texture row 0 = v 0). Mipmaps,
        /// trilinear filtering and clamp on u and v, as map-terrain.ts.
        public readonly byte[] colorPixels;
        /// The anisotropic filtering level of the colour texture: 8.
        public readonly int colorAnisoLevel;

        // ---- water quad (4 vertices, 2 triangles)
        /// (0, h, 0), (W, h, 0), (W, h, H), (0, h, H) with h = (float)ground.waterHeight.
        public readonly float[] waterPositions;
        /// (0, 1, 0) four times.
        public readonly float[] waterNormals;
        /// (0, 0), (1, 0), (1, 1), (0, 1).
        public readonly float[] waterUvs;
        /// { 0, 2, 1, 0, 3, 2 }: clockwise seen from above.
        public readonly int[] waterIndices;

        // ---- fog mesh (vertex count, uvs and indices of the ground)
        /// x, y, z per vertex: (x, max(y, waterHeight) + FOG_LIFT, z) of the ground vertex.
        public readonly float[] fogPositions;
        /// r, g, b, a per vertex: 255 each.
        public readonly byte[] fogColors;

        private TerrainData(int vertexCount, float[] positions, float[] normals, float[] uvs, int[] indices,
                            int colorWidth, int colorHeight, byte[] colorPixels, int colorAnisoLevel,
                            float[] waterPositions, float[] waterNormals, float[] waterUvs, int[] waterIndices,
                            float[] fogPositions, byte[] fogColors)
        {
            this.vertexCount = vertexCount;
            this.positions = positions;
            this.normals = normals;
            this.uvs = uvs;
            this.indices = indices;
            this.colorWidth = colorWidth;
            this.colorHeight = colorHeight;
            this.colorPixels = colorPixels;
            this.colorAnisoLevel = colorAnisoLevel;
            this.waterPositions = waterPositions;
            this.waterNormals = waterNormals;
            this.waterUvs = waterUvs;
            this.waterIndices = waterIndices;
            this.fogPositions = fogPositions;
            this.fogColors = fogColors;
        }
    }
}
