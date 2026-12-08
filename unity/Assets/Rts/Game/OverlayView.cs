// The overlays of the match: selection rings, the placement ghost, order markers, health bars and effects
// (docs/unity/unity-layer.md, section 7, part "overlay"). Rts.Run fills one QuadBatch each frame; the view
// copies it into one dynamic mesh. It holds no rule: the batch has every position, colour and triangle.
using Rts.Run;
using UnityEngine;
using UnityEngine.Rendering;

namespace Rts.Game
{
    public sealed class OverlayView
    {
        private readonly GameObject overlayObject;
        private readonly Mesh mesh;
        private readonly Material material;
        private readonly Vector3[] vertices;
        private readonly Color32[] colors;
        // Zeros, never written: the shader samples its default texture with them.
        private readonly Vector2[] uvs;
        private readonly Bounds bounds;
        private bool disposed;

        /// Makes the overlay object under parent with one dynamic mesh sized for batch, and a copy of the
        /// overlay material (its render queue is set by MatchResources.CopyMaterial).
        public OverlayView(Transform parent, QuadBatch batch)
        {
            if (parent == null) throw new System.InvalidOperationException("OverlayView: the parent transform is null. MatchBoot must give the match root.");
            if (batch == null) throw new System.InvalidOperationException("OverlayView: the batch is null. MatchBoot makes the view only when FrameOutput.overlay is set.");
            try
            {
                material = MatchResources.CopyMaterial(MatchMaterials.OVERLAY);

                // MarkDynamic before the first upload (its page).
                mesh = new Mesh();
                mesh.MarkDynamic();
                vertices = new Vector3[batch.vertexCapacity];
                colors = new Color32[batch.vertexCapacity];
                uvs = new Vector2[batch.vertexCapacity];
                // The box holds every vertex the batch can get, so the mesh is never culled wrongly.
                bounds = new Bounds(
                    new Vector3((float)batch.boundsCenter[0], (float)batch.boundsCenter[1], (float)batch.boundsCenter[2]),
                    new Vector3((float)batch.boundsSize[0], (float)batch.boundsSize[1], (float)batch.boundsSize[2]));

                overlayObject = WorldViewParts.MakeMeshObject(parent, MatchMaterials.NAMES[MatchMaterials.OVERLAY], mesh, material, false);
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        /// Once per frame, after MatchApp.Frame: copies the batch into the mesh. A null batch empties the mesh.
        public void Apply(QuadBatch batch)
        {
            if (disposed) throw new System.InvalidOperationException("OverlayView: Apply after Dispose. MatchBoot must make a new view for a new match.");
            // Clear first, so that old indices never point past the new vertex count (the Mesh page).
            mesh.Clear(true);
            if (batch != null)
            {
                if (batch.vertexCount > vertices.Length)
                {
                    throw new System.InvalidOperationException("OverlayView: the batch has " + batch.vertexCount + " vertices, but the view holds "
                        + vertices.Length + ". MatchBoot must make the view with the batch of FrameOutput.overlay.");
                }
                int n = batch.vertexCount;
                float[] p = batch.positions;
                byte[] c = batch.colors;
                for (int i = 0; i < n; i++)
                {
                    vertices[i] = new Vector3(p[3 * i], p[3 * i + 1], p[3 * i + 2]);
                    colors[i] = new Color32(c[4 * i], c[4 * i + 1], c[4 * i + 2], c[4 * i + 3]);
                }
                // An empty slice is not passed to the Set calls.
                if (n > 0)
                {
                    mesh.SetVertices(vertices, 0, n, MeshUpdateFlags.DontRecalculateBounds);
                    mesh.SetUVs(0, uvs, 0, n, MeshUpdateFlags.DontRecalculateBounds);
                    mesh.SetColors(colors, 0, n, MeshUpdateFlags.DontRecalculateBounds);
                    mesh.SetIndices(batch.indices, 0, batch.indexCount, MeshTopology.Triangles, 0, false, 0);
                }
            }
            // Set each frame: the page of Clear does not say what it does to the bounds.
            mesh.bounds = bounds;
        }

        /// Destroys the object, the mesh and the material copy.
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            WorldViewParts.DestroyIfAlive(overlayObject);
            WorldViewParts.DestroyIfAlive(mesh);
            WorldViewParts.DestroyIfAlive(material);
        }
    }
}
