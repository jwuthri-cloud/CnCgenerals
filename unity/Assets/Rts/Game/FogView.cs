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
        private byte[] hazed;
        private bool shown;
        private bool disposed;

        /// Makes the fog sheet under parent: the ground mesh lifted by TerrainData, with one texel per tile.
        /// Uploads the texels of fog once.
        /// `shape` (may be null): the sheet follows the crags of MapShape, so a raised ridge stays under the fog.
        public FogView(Transform parent, Rts.Run.TerrainData data, FogTexture fog, MapShape shape)
        {
            if (parent == null) throw new System.InvalidOperationException("FogView: the parent transform is null. MatchBoot must give the match root.");
            if (data == null) throw new System.InvalidOperationException("FogView: the terrain data is null. The fog sheet needs FrameOutput.terrain.");
            if (fog == null) throw new System.InvalidOperationException("FogView: the fog texture is null. MatchBoot makes the view only when FrameOutput.fog is set.");
            try
            {
                // The soft-edged fog shader when the look assets have it, else the plain Sprites material.
                material = LookMaterials.TryMake(LookMaterials.FOG_SOFT);
                if (material != null) material.renderQueue = MatchMaterials.RENDER_QUEUES[MatchMaterials.FOG];
                else material = MatchResources.CopyMaterial(MatchMaterials.FOG);
                // The texels carry their own haze colour and strength (see Upload), so the tint is plain white.
                material.SetColor("_Color", Color.white);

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
                Vector3[] vertices = WorldViewParts.ToVector3(data.fogPositions, data.vertexCount, "FogView", "fogPositions");
                if (shape != null)
                {
                    for (int v = 0; v < vertices.Length; v++) vertices[v].y += shape.LiftAt(vertices[v].x, vertices[v].z);
                    // A city's river is drawn higher (MapShape.waterY): the fog stays over it.
                    if (shape.city != null)
                    {
                        for (int v = 0; v < vertices.Length; v++) vertices[v].y = Mathf.Max(vertices[v].y, shape.waterY + (float)Rts.Run.TerrainData.FOG_LIFT);
                    }
                }
                mesh.vertices = vertices;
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
            // The look: not black but a light cool haze. Ground out of sight but explored stays clearly readable, only
            // dimmed and paler; unexplored ground is darker under a blue-grey veil. The sim's alphas: 0, 172, 248.
            if (hazed == null || hazed.Length != fog.pixels.Length) hazed = new byte[fog.pixels.Length];
            for (int i = 0; i < hazed.Length; i += 4)
            {
                int a = fog.pixels[i + 3];
                // Darkness 0..1 of the sim's alpha, mapped to the haze: explored about 0.2, unexplored about 0.42.
                float t = a / 255f;
                float alpha = t < 0.68f ? t * 0.295f : 0.2f + (t - 0.68f) / 0.3f * 0.22f;
                float mix = Mathf.Clamp01((t - 0.6f) / 0.38f);
                // The texture is linear data, so the sRGB haze colours are stored as linear values.
                hazed[i] = Linear(Mathf.Lerp(96f, 30f, mix));
                hazed[i + 1] = Linear(Mathf.Lerp(104f, 36f, mix));
                hazed[i + 2] = Linear(Mathf.Lerp(118f, 50f, mix));
                hazed[i + 3] = (byte)Mathf.Clamp(alpha * 255f, 0f, 255f);
            }
            texture.SetPixelData(hazed, 0, 0);
            texture.Apply(false, false);
            uploadedRevision = fog.revision;
        }

        private static byte Linear(float srgb)
        {
            return (byte)Mathf.Clamp(Mathf.GammaToLinearSpace(srgb / 255f) * 255f, 0f, 255f);
        }

        private void SetShown(bool value)
        {
            if (shown == value) return;
            fogObject.SetActive(value);
            shown = value;
        }
    }
}
