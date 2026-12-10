// The fog of war on the map (docs/unity/unity-layer.md, section 7, part "ground").
// The view copies the fog mesh of Rts.Run.TerrainData and the texels of Rts.Run.FogTexture into Unity.
// It holds no rule: FogTexture decides when the texels change, and the view uploads them when they did.
using Rts.Run;
using UnityEngine;
using UnityEngine.Rendering;

namespace Rts.Game
{
    public sealed class FogView
    {
        private readonly GameObject fogObject;
        private readonly Mesh mesh;
        private readonly Texture2D texture;
        private readonly Material material;
        private readonly int width;
        private readonly int height;
        private int uploadedRevision;
        private bool shown;
        private bool disposed;

        /// Makes the fog sheet under parent: the ground mesh lifted by TerrainData, with one texel per tile.
        /// Uploads the texels of fog once.
        public FogView(Transform parent, Rts.Run.TerrainData data, FogTexture fog)
        {
            if (parent == null) throw new System.InvalidOperationException("FogView: the parent transform is null. MatchBoot must give the match root.");
            if (data == null) throw new System.InvalidOperationException("FogView: the terrain data is null. The fog sheet needs FrameOutput.terrain.");
            if (fog == null) throw new System.InvalidOperationException("FogView: the fog texture is null. MatchBoot makes the view only when FrameOutput.fog is set.");
            try
            {
                material = MatchResources.CopyMaterial(MatchMaterials.FOG);
                // Unexplored ground stays visible, dark: the fog covers at most about 70 % (the sim's texels go to 97 %).
                material.SetColor("_Color", new Color(1f, 1f, 1f, 0.72f));

                // No mipmaps; linear data, because the texels are a mask and not a colour. Apply(false, false)
                // keeps the texture readable, so that later uploads work.
                width = fog.width;
                height = fog.height;
                texture = new Texture2D(width, height, TextureFormat.RGBA32, false, true);
                texture.filterMode = FilterMode.Bilinear;
                texture.wrapMode = TextureWrapMode.Clamp;
                Upload(fog);
                material.mainTexture = texture;

                // 32-bit indices, as the ground mesh: the format is set before the triangles.
                mesh = new Mesh();
                mesh.indexFormat = IndexFormat.UInt32;
                mesh.vertices = WorldViewParts.ToVector3(data.fogPositions, data.vertexCount, "FogView", "fogPositions");
                mesh.uv = WorldViewParts.ToVector2(data.uvs, data.vertexCount, "FogView", "uvs");
                mesh.colors32 = WorldViewParts.ToColor32(data.fogColors, data.vertexCount, "FogView", "fogColors");
                mesh.triangles = data.indices;

                fogObject = WorldViewParts.MakeMeshObject(parent, MatchMaterials.NAMES[MatchMaterials.FOG], mesh, material, false);
                shown = true;
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        /// Once per frame. Uploads the texels when fog.revision differs from the revision uploaded last.
        /// A null fog hides the sheet; a later fog shows it again.
        public void Apply(FogTexture fog)
        {
            if (disposed) throw new System.InvalidOperationException("FogView: Apply after Dispose. MatchBoot must make a new view for a new match.");
            if (fog == null)
            {
                SetShown(false);
                return;
            }
            if (fog.width != width || fog.height != height)
            {
                throw new System.InvalidOperationException("FogView: the fog texture is " + fog.width + " x " + fog.height + " texels, but the view was made for "
                    + width + " x " + height + ". MatchBoot must make a new view for a new match.");
            }
            if (fog.revision != uploadedRevision) Upload(fog);
            SetShown(true);
        }

        /// Destroys the object, the mesh, the texture and the material copy.
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            WorldViewParts.DestroyIfAlive(fogObject);
            WorldViewParts.DestroyIfAlive(mesh);
            WorldViewParts.DestroyIfAlive(texture);
            WorldViewParts.DestroyIfAlive(material);
        }

        private void Upload(FogTexture fog)
        {
            WorldViewParts.CheckTexels(fog.pixels, width, height, "FogView", "Rts.Run.FogTexture.pixels");
            texture.SetPixelData(fog.pixels, 0, 0);
            texture.Apply(false, false);
            uploadedRevision = fog.revision;
        }

        private void SetShown(bool value)
        {
            if (shown == value) return;
            fogObject.SetActive(value);
            shown = value;
        }
    }
}
