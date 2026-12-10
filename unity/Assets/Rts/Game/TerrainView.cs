// The ground and the water of the match (docs/unity/unity-layer.md, section 7, part "ground").
// The view copies Rts.Run.TerrainData into two meshes, one colour texture and two material copies.
// It holds no rule: every value comes from Rts.Run.
using Rts.Run;
using UnityEngine;
using UnityEngine.Rendering;

namespace Rts.Game
{
    public sealed class TerrainView
    {
        private readonly GameObject groundObject;
        private readonly GameObject waterObject;
        private readonly Mesh groundMesh;
        private readonly Mesh waterMesh;
        private readonly Texture2D colorTexture;
        private Material groundMaterial;
        private readonly Texture2D blendTexture;
        private readonly Material waterMaterial;
        private readonly Texture2D[] detailTextures;
        private readonly Texture2D waveTexture;
        private bool disposed;

        /// Makes the ground and the water under parent. The buffers are in world units, so both objects
        /// sit at the origin of parent with no turn and no scale. TerrainData never changes, so there is no Apply.
        public TerrainView(Transform parent, Rts.Run.TerrainData data, Rts.Play.MapRender map)
        {
            if (parent == null) throw new System.InvalidOperationException("TerrainView: the parent transform is null. MatchBoot must give the match root.");
            if (data == null) throw new System.InvalidOperationException("TerrainView: the terrain data is null. MatchBoot makes the view only when FrameOutput.terrain is set.");
            try
            {
                groundMaterial = MatchResources.CopyMaterial(MatchMaterials.GROUND);
                // A muted, darker ground, so that units and effects stand out.
                groundMaterial.SetColor("_BaseColor", new Color(0.74f, 0.74f, 0.7f));
                waterMaterial = MatchResources.CopyMaterial(MatchMaterials.WATER);

                // Mip chain on, sRGB colour data. Apply(true, true) makes the mips and frees the CPU copy:
                // the texture never changes.
                colorTexture = new Texture2D(data.colorWidth, data.colorHeight, TextureFormat.RGBA32, true, false);
                colorTexture.filterMode = FilterMode.Trilinear;
                colorTexture.wrapMode = TextureWrapMode.Clamp;
                colorTexture.anisoLevel = data.colorAnisoLevel;
                WorldViewParts.CheckTexels(data.colorPixels, data.colorWidth, data.colorHeight, "TerrainView", "Rts.Run.TerrainData.colorPixels");
                colorTexture.SetPixelData(data.colorPixels, 0, 0);
                colorTexture.Apply(true, true);
                groundMaterial.mainTexture = colorTexture;

                // The ground can pass 65,535 vertices, so its index format is 32-bit. The format is set
                // before the triangles, because a change of the format clears the index buffer.
                groundMesh = new Mesh();
                groundMesh.indexFormat = IndexFormat.UInt32;
                groundMesh.vertices = WorldViewParts.ToVector3(data.positions, data.vertexCount, "TerrainView", "positions");
                groundMesh.normals = WorldViewParts.ToVector3(data.normals, data.vertexCount, "TerrainView", "normals");
                groundMesh.uv = WorldViewParts.ToVector2(data.uvs, data.vertexCount, "TerrainView", "uvs");
                groundMesh.triangles = data.indices;
                // Tangents for the detail bump map: uv runs along +x and +z, so the tangent is +x and w = -1 gives +z.
                Vector4[] tangents = new Vector4[data.vertexCount];
                float mapWidth = 0, mapHeight = 0;
                for (int v = 0; v < data.vertexCount; v++)
                {
                    tangents[v] = new Vector4(1, 0, 0, -1);
                    mapWidth = System.Math.Max(mapWidth, data.positions[3 * v]);
                    mapHeight = System.Math.Max(mapHeight, data.positions[3 * v + 2]);
                }
                groundMesh.tangents = tangents;
                // The textured ground when LookAssets made it, else the detail grain on the map colours.
                Material splat = map != null ? LookMaterials.LoadGround() : null;
                if (splat != null)
                {
                    WorldViewParts.DestroyIfAlive(groundMaterial);
                    groundMaterial = splat;
                    blendTexture = BlendTexture(map);
                    groundMaterial.SetTexture("_BlendMap", blendTexture);
                    groundMaterial.SetColor("_BaseColor", new Color(0.82f, 0.82f, 0.8f));
                }
                else
                {
                    detailTextures = GroundDetail.Apply(groundMaterial, mapWidth, mapHeight);
                }

                int waterVertices = data.waterPositions.Length / 3;
                waterMesh = new Mesh();
                waterMesh.vertices = WorldViewParts.ToVector3(data.waterPositions, waterVertices, "TerrainView", "waterPositions");
                waterMesh.normals = WorldViewParts.ToVector3(data.waterNormals, waterVertices, "TerrainView", "waterNormals");
                waterMesh.uv = WorldViewParts.ToVector2(data.waterUvs, waterVertices, "TerrainView", "waterUvs");
                waterMesh.triangles = data.waterIndices;
                Vector4[] waterTangents = new Vector4[waterVertices];
                for (int v = 0; v < waterVertices; v++) waterTangents[v] = new Vector4(1, 0, 0, -1);
                waterMesh.tangents = waterTangents;
                // Waves: a bump map that Animate scrolls, a glossy surface and a deeper colour.
                waveTexture = GroundDetail.NormalTexture(37, 2.5f);
                waterMaterial.EnableKeyword("_NORMALMAP");
                waterMaterial.SetTexture("_BumpMap", waveTexture);
                waterMaterial.SetFloat("_BumpScale", 0.55f);
                waterMaterial.SetFloat("_Smoothness", 0.93f);
                waterMaterial.SetColor("_BaseColor", new Color(0.14f, 0.42f, 0.55f));
                waterMaterial.SetTextureScale("_BaseMap", new Vector2(mapWidth / 7f, mapHeight / 7f));

                groundObject = WorldViewParts.MakeMeshObject(parent, MatchMaterials.NAMES[MatchMaterials.GROUND], groundMesh, groundMaterial, true);
                waterObject = WorldViewParts.MakeMeshObject(parent, MatchMaterials.NAMES[MatchMaterials.WATER], waterMesh, waterMaterial, true);
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        /// Destroys the two objects, the two meshes, the colour texture and the two material copies.
        /// The blend weights of the map, one texel per tile (row 0 of the data is the bottom row: tile row 0, v = 0).
        private static Texture2D BlendTexture(Rts.Play.MapRender map)
        {
            Texture2D texture = new Texture2D(map.width, map.height, TextureFormat.RGBA32, false, true);
            texture.SetPixelData(map.blend, 0, 0);
            texture.filterMode = FilterMode.Bilinear;
            texture.wrapMode = TextureWrapMode.Clamp;
            texture.Apply(false, true);
            return texture;
        }

        /// Scrolls the waves; `seconds` is any running clock.
        public void Animate(double seconds)
        {
            if (disposed || waterMaterial == null) return;
            float t = (float)(seconds % 1000.0);
            waterMaterial.SetTextureOffset("_BaseMap", new Vector2(t * 0.011f, t * 0.007f));
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            WorldViewParts.DestroyIfAlive(groundObject);
            WorldViewParts.DestroyIfAlive(waterObject);
            WorldViewParts.DestroyIfAlive(groundMesh);
            WorldViewParts.DestroyIfAlive(waterMesh);
            WorldViewParts.DestroyIfAlive(colorTexture);
            WorldViewParts.DestroyIfAlive(groundMaterial);
            WorldViewParts.DestroyIfAlive(waterMaterial);
            WorldViewParts.DestroyIfAlive(waveTexture);
            WorldViewParts.DestroyIfAlive(blendTexture);
            if (detailTextures != null) foreach (Texture2D t in detailTextures) WorldViewParts.DestroyIfAlive(t);
        }
    }

    /// Parts shared by the world views of this folder: Rts.Run buffers into Unity arrays, a mesh object,
    /// and the destruction of what a view made.
    internal static class WorldViewParts
    {
        internal static Vector3[] ToVector3(float[] values, int vertexCount, string view, string name)
        {
            CheckLength(values, 3, vertexCount, view, name);
            Vector3[] result = new Vector3[vertexCount];
            for (int v = 0; v < vertexCount; v++)
            {
                result[v] = new Vector3(values[3 * v], values[3 * v + 1], values[3 * v + 2]);
            }
            return result;
        }

        internal static Vector2[] ToVector2(float[] values, int vertexCount, string view, string name)
        {
            CheckLength(values, 2, vertexCount, view, name);
            Vector2[] result = new Vector2[vertexCount];
            for (int v = 0; v < vertexCount; v++)
            {
                result[v] = new Vector2(values[2 * v], values[2 * v + 1]);
            }
            return result;
        }

        internal static Color32[] ToColor32(byte[] values, int vertexCount, string view, string name)
        {
            if (values == null || values.Length != 4 * vertexCount)
            {
                throw new System.InvalidOperationException(view + ": the buffer " + name + " must hold 4 values for each of " + vertexCount
                    + " vertices, got " + (values == null ? "null" : values.Length.ToString()) + ". Check Rts.Run.TerrainData.");
            }
            Color32[] result = new Color32[vertexCount];
            for (int v = 0; v < vertexCount; v++)
            {
                result[v] = new Color32(values[4 * v], values[4 * v + 1], values[4 * v + 2], values[4 * v + 3]);
            }
            return result;
        }

        /// Checks that a texture buffer holds 4 bytes (r, g, b, a) for each texel, before SetPixelData reads it.
        internal static void CheckTexels(byte[] pixels, int width, int height, string view, string source)
        {
            if (pixels == null || pixels.Length != 4 * width * height)
            {
                throw new System.InvalidOperationException(view + ": the buffer " + source + " must hold 4 bytes for each of " + width + " x " + height
                    + " texels, got " + (pixels == null ? "null" : pixels.Length.ToString()) + ".");
            }
        }

        /// A child of parent at its origin, with a MeshFilter and a MeshRenderer that casts no shadow.
        internal static GameObject MakeMeshObject(Transform parent, string name, Mesh mesh, Material material, bool receiveShadows)
        {
            GameObject made = new GameObject(name);
            made.transform.SetParent(parent, false);
            MeshFilter filter = made.AddComponent<MeshFilter>();
            filter.sharedMesh = mesh;
            MeshRenderer renderer = made.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = material;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            renderer.receiveShadows = receiveShadows;
            return made;
        }

        /// Destroys a Unity object that exists and is not destroyed yet (the scene may have destroyed it first).
        internal static void DestroyIfAlive(Object target)
        {
            if (target != null) Object.Destroy(target);
        }

        private static void CheckLength(float[] values, int perVertex, int vertexCount, string view, string name)
        {
            if (values == null || values.Length != perVertex * vertexCount)
            {
                throw new System.InvalidOperationException(view + ": the buffer " + name + " must hold " + perVertex + " values for each of " + vertexCount
                    + " vertices, got " + (values == null ? "null" : values.Length.ToString()) + ". Check Rts.Run.TerrainData.");
            }
        }
    }
}
