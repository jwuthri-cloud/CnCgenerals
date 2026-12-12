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
        private Material waterMaterial;
        /// True when the water is Rts/Water, which animates itself from the shader clock.
        private readonly bool shaderWater;
        private readonly Texture2D[] detailTextures;
        private readonly Texture2D waveTexture;
        private readonly Texture2D maskTexture;
        private readonly Texture2D heightTexture;
        private readonly GameObject skirtObject;
        private readonly Mesh skirtMesh;
        private bool disposed;

        /// Makes the ground and the water under parent. The buffers are in world units, so both objects
        /// sit at the origin of parent with no turn and no scale. TerrainData never changes, so there is no Apply.
        /// `shape` (may be null) adds the look of MapShape: crags on the ridges, the land past the edge, the roads.
        public TerrainView(Transform parent, Rts.Run.TerrainData data, Rts.Play.MapRender map, MapShape shape)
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
                Vector3[] groundVertices = WorldViewParts.ToVector3(data.positions, data.vertexCount, "TerrainView", "positions");
                Vector3[] groundNormals = WorldViewParts.ToVector3(data.normals, data.vertexCount, "TerrainView", "normals");
                bool[] lifted = shape != null ? Lift(shape, groundVertices) : null;
                groundMesh.vertices = groundVertices;
                groundMesh.normals = groundNormals;
                groundMesh.uv = WorldViewParts.ToVector2(data.uvs, data.vertexCount, "TerrainView", "uvs");
                groundMesh.triangles = data.indices;
                if (lifted != null)
                {
                    // New normals where the crags changed the surface; Rts.Run's normals everywhere else.
                    groundMesh.RecalculateNormals();
                    Vector3[] recalculated = groundMesh.normals;
                    for (int v = 0; v < groundNormals.Length; v++) if (!lifted[v]) recalculated[v] = groundNormals[v];
                    groundMesh.normals = recalculated;
                }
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
                Material splat = map == null ? null
                    : (shape != null && shape.city != null ? CityLook.LoadGround() : null) ?? LookMaterials.LoadGround();
                if (splat != null)
                {
                    WorldViewParts.DestroyIfAlive(groundMaterial);
                    groundMaterial = splat;
                    blendTexture = shape != null && shape.city != null ? CityBlend(shape) : BlendTexture(map);
                    groundMaterial.SetTexture("_BlendMap", blendTexture);
                    groundMaterial.SetColor("_BaseColor", new Color(0.82f, 0.82f, 0.8f));
                    if (shape != null)
                    {
                        maskTexture = shape.BuildMask();
                        groundMaterial.SetTexture("_LookMask", maskTexture);
                        // The shore sand follows the simulation's water level, not a city's raised river.
                        groundMaterial.SetFloat("_WaterY", (float)shape.ground.waterHeight);
                        groundMaterial.SetVector("_MapSize", new Vector4(shape.width, shape.height, 0, 0));
                    }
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
                waveTexture.wrapMode = TextureWrapMode.Repeat;
                Material water = shape != null ? LookMaterials.TryMake(LookMaterials.WATER) : null;
                if (water != null)
                {
                    // The depth-aware water: the corner heights of the ground in a float texture.
                    WorldViewParts.DestroyIfAlive(waterMaterial);
                    waterMaterial = water;
                    // The corners as drawn (a city lowers its river banks), so the depth matches the ground mesh.
                    float[] corners = (float[])shape.ground.corners.Clone();
                    for (int cz = 0; cz <= shape.height; cz++)
                        for (int cx = 0; cx <= shape.width; cx++) corners[cz * (shape.width + 1) + cx] += shape.CornerLift(cx, cz);
                    heightTexture = new Texture2D(shape.width + 1, shape.height + 1, TextureFormat.RFloat, false, true);
                    heightTexture.filterMode = FilterMode.Bilinear;
                    heightTexture.wrapMode = TextureWrapMode.Clamp;
                    heightTexture.SetPixelData(corners, 0, 0);
                    heightTexture.Apply(false, true);
                    waterMaterial.SetTexture("_HeightMap", heightTexture);
                    waterMaterial.SetTexture("_WaveMap", waveTexture);
                    waterMaterial.SetVector("_MapSize", new Vector4(shape.width, shape.height, 0, 0));
                    waterMaterial.SetFloat("_WaterY", shape.waterY);
                    shaderWater = true;
                }
                else
                {
                    waterMaterial.EnableKeyword("_NORMALMAP");
                    waterMaterial.SetTexture("_BumpMap", waveTexture);
                    waterMaterial.SetFloat("_BumpScale", 0.55f);
                    waterMaterial.SetFloat("_Smoothness", 0.93f);
                    waterMaterial.SetColor("_BaseColor", new Color(0.14f, 0.42f, 0.55f));
                    waterMaterial.SetTextureScale("_BaseMap", new Vector2(mapWidth / 7f, mapHeight / 7f));
                }

                groundObject = WorldViewParts.MakeMeshObject(parent, MatchMaterials.NAMES[MatchMaterials.GROUND], groundMesh, groundMaterial, true);
                waterObject = WorldViewParts.MakeMeshObject(parent, MatchMaterials.NAMES[MatchMaterials.WATER], waterMesh, waterMaterial, true);
                if (shape != null)
                {
                    // The water runs on under the skirt, so a lake at the edge does not stop at a wall.
                    float side = MapShape.SKIRT;
                    // A city's river is drawn higher than the simulation's water level (MapShape.waterY).
                    waterObject.transform.localPosition = new Vector3(-side, shape.waterY - (float)shape.ground.waterHeight, -side);
                    waterObject.transform.localScale = new Vector3((mapWidth + 2 * side) / mapWidth, 1, (mapHeight + 2 * side) / mapHeight);
                    skirtMesh = Skirt(shape);
                    skirtObject = WorldViewParts.MakeMeshObject(parent, "Skirt", skirtMesh, groundMaterial, true);
                }
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        /// Raises the ground vertices inside the ridges by MapShape's crags. Returns which vertices moved or touch a
        /// moved corner (their normals change); vertices on tiles that units can enter never move.
        private static bool[] Lift(MapShape shape, Vector3[] vertices)
        {
            int w = shape.width, h = shape.height, columns = w + 1, cornerCount = columns * (h + 1);
            bool[] near = new bool[vertices.Length];
            for (int z = 0; z <= h; z++)
            {
                for (int x = 0; x <= w; x++)
                {
                    float up = shape.CornerLift(x, z);
                    if (up == 0) continue; // a city lowers its blocks (MapShape.CityLift): negative
                    vertices[z * columns + x].y += up;
                    for (int oz = -1; oz <= 1; oz++)
                        for (int ox = -1; ox <= 1; ox++)
                        {
                            int nx = x + ox, nz = z + oz;
                            if (nx < 0 || nz < 0 || nx > w || nz > h) continue;
                            near[nz * columns + nx] = true;
                            if (nx < w && nz < h) near[cornerCount + nz * w + nx] = true;
                            if (nx > 0 && nz > 0) near[cornerCount + (nz - 1) * w + nx - 1] = true;
                            if (nx > 0 && nz < h) near[cornerCount + nz * w + nx - 1] = true;
                            if (nx < w && nz > 0) near[cornerCount + (nz - 1) * w + nx] = true;
                        }
                }
            }
            for (int z = 0; z < h; z++)
                for (int x = 0; x < w; x++)
                    vertices[cornerCount + z * w + x].y += shape.LiftAt(x + 0.5f, z + 0.5f);
            return near;
        }

        /// The land past the map edge: a grid of 1-unit cells from -SKIRT to the map size + SKIRT, with the map's own
        /// cells left out. Its inner border meets the ground mesh's border exactly (same corners, same heights).
        private static Mesh Skirt(MapShape shape)
        {
            int s = MapShape.SKIRT, w = shape.width, h = shape.height;
            int cols = w + 2 * s + 1, rows = h + 2 * s + 1;
            Vector3[] vertices = new Vector3[cols * rows];
            Vector3[] normals = new Vector3[cols * rows];
            Vector2[] uvs = new Vector2[cols * rows];
            Vector4[] tangents = new Vector4[cols * rows];
            for (int r = 0; r < rows; r++)
            {
                for (int c = 0; c < cols; c++)
                {
                    float x = c - s, z = r - s;
                    int v = r * cols + c;
                    vertices[v] = new Vector3(x, shape.Height(x, z), z);
                    uvs[v] = new Vector2(x / w, z / h);
                    tangents[v] = new Vector4(1, 0, 0, -1);
                }
            }
            // Normals from the neighbouring grid heights (one unit apart).
            for (int r = 0; r < rows; r++)
            {
                for (int c = 0; c < cols; c++)
                {
                    float dx = vertices[r * cols + Mathf.Min(c + 1, cols - 1)].y - vertices[r * cols + Mathf.Max(c - 1, 0)].y;
                    float dz = vertices[Mathf.Min(r + 1, rows - 1) * cols + c].y - vertices[Mathf.Max(r - 1, 0) * cols + c].y;
                    normals[r * cols + c] = new Vector3(-dx * 0.5f, 1, -dz * 0.5f).normalized;
                }
            }
            System.Collections.Generic.List<int> indices = new System.Collections.Generic.List<int>();
            for (int r = 0; r < rows - 1; r++)
            {
                for (int c = 0; c < cols - 1; c++)
                {
                    int x = c - s, z = r - s;
                    if (x >= 0 && z >= 0 && x < w && z < h) continue;
                    int v00 = r * cols + c, v10 = v00 + 1, v01 = v00 + cols, v11 = v01 + 1;
                    // Clockwise seen from above: Unity's front.
                    indices.Add(v00); indices.Add(v01); indices.Add(v11);
                    indices.Add(v00); indices.Add(v11); indices.Add(v10);
                }
            }
            Mesh mesh = new Mesh();
            mesh.indexFormat = IndexFormat.UInt32;
            mesh.vertices = vertices;
            mesh.normals = normals;
            mesh.uv = uvs;
            mesh.tangents = tangents;
            mesh.SetTriangles(indices, 0);
            return mesh;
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

        /// The ground of a city from its plan (red grass, green paving, blue stone): streets, bridges and squares are
        /// paved; gardens are lawn crossed by paved paths every 8 tiles; open ground near the river or a landmark
        /// (the island squares, Étoile, Concorde, the Eiffel Tower's esplanade) is paved; blocks are stone.
        private static Texture2D CityBlend(MapShape shape)
        {
            CityLayout city = shape.city;
            int w = shape.width, h = shape.height;
            byte[] pixels = new byte[w * h * 4];
            bool[] nearLandmark = new bool[w * h];
            foreach (CityLayout.Box box in city.landmarks)
                for (int y = box.y - 6; y < box.y + box.h + 6; y++)
                    for (int x = box.x - 6; x < box.x + box.w + 6; x++)
                        if (x >= 0 && y >= 0 && x < w && y < h) nearLandmark[y * w + x] = true;
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    char c = city.At(x, y);
                    int r = 0, g = 0, b = 0;
                    if (c == CityLayout.BLOCK) b = 255;
                    else if (c == CityLayout.OPEN)
                    {
                        bool paved = nearLandmark[y * w + x] || NearWater(city, x, y, 3) || x % 8 == 4 || y % 8 == 4;
                        if (paved) { g = 200; r = 55; } else { r = 235; g = 20; }
                    }
                    else { g = 225; b = 30; }
                    int i = (y * w + x) * 4;
                    pixels[i] = (byte)r; pixels[i + 1] = (byte)g; pixels[i + 2] = (byte)(255 - r - g > b ? b : 255 - r - g); pixels[i + 3] = 255;
                }
            Texture2D texture = new Texture2D(w, h, TextureFormat.RGBA32, false, true);
            texture.SetPixelData(pixels, 0, 0);
            texture.filterMode = FilterMode.Bilinear;
            texture.wrapMode = TextureWrapMode.Clamp;
            texture.Apply(false, true);
            return texture;
        }

        private static bool NearWater(CityLayout city, int x, int y, int range)
        {
            for (int dy = -range; dy <= range; dy++)
                for (int dx = -range; dx <= range; dx++)
                    if (city.At(x + dx, y + dy) == CityLayout.WATER) return true;
            return false;
        }

        /// Scrolls the waves; `seconds` is any running clock.
        public void Animate(double seconds)
        {
            if (disposed || waterMaterial == null || shaderWater) return;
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
            WorldViewParts.DestroyIfAlive(maskTexture);
            WorldViewParts.DestroyIfAlive(heightTexture);
            WorldViewParts.DestroyIfAlive(skirtObject);
            WorldViewParts.DestroyIfAlive(skirtMesh);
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
