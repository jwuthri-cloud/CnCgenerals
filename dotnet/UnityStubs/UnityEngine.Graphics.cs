// Renderers, meshes, materials, lights, cameras and textures of UnityEngine that the Unity-side code uses.
// Declarations for the CI compile check only.
using UnityEngine.Experimental.Rendering;

namespace UnityEngine
{
    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/renderer
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Graphics/GraphicsRenderers.bindings.cs
    public class Renderer : Component
    {
        public Material sharedMaterial { get => throw null; set => throw null; }
        public Material[] sharedMaterials { get => throw null; set => throw null; }
        // .../unityengine/renderer/shadowcastingmode, .../renderer/receiveshadows
        public UnityEngine.Rendering.ShadowCastingMode shadowCastingMode { get => throw null; set => throw null; }
        public bool receiveShadows { get => throw null; set => throw null; }

        public void GetPropertyBlock(MaterialPropertyBlock properties, int materialIndex) => throw null;
        public void SetPropertyBlock(MaterialPropertyBlock properties, int materialIndex) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/meshrenderer
    public class MeshRenderer : Renderer
    {
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/skinnedmeshrenderer
    public class SkinnedMeshRenderer : Renderer
    {
        public Mesh sharedMesh { get => throw null; set => throw null; }
        public Transform[] bones { get => throw null; set => throw null; }

        // .../unityengine/skinnedmeshrenderer/bakemesh
        public void BakeMesh(Mesh mesh, bool useScale) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/meshfilter
    public sealed class MeshFilter : Component
    {
        public Mesh sharedMesh { get => throw null; set => throw null; }
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/mesh
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Graphics/Mesh.cs
    public sealed class Mesh : Object
    {
        public Mesh() => throw null;

        // .../unityengine/mesh/indexformat, vertices, normals, uv, colors32, triangles
        public UnityEngine.Rendering.IndexFormat indexFormat { get => throw null; set => throw null; }
        public Vector3[] vertices { get => throw null; set => throw null; }
        public Vector3[] normals { get => throw null; set => throw null; }
        public Vector2[] uv { get => throw null; set => throw null; }
        public Color32[] colors32 { get => throw null; set => throw null; }
        public int[] triangles { get => throw null; set => throw null; }
        public BoneWeight[] boneWeights { get => throw null; set => throw null; }
        public int subMeshCount { get => throw null; set => throw null; }
        // .../unityengine/mesh/bounds
        public Bounds bounds { get => throw null; set => throw null; }

        public MeshTopology GetTopology(int submesh) => throw null;
        // .../unityengine/mesh/getindexcount
        public uint GetIndexCount(int submesh) => throw null;
        // .../unityengine/mesh/markdynamic
        public void MarkDynamic() => throw null;
        // .../unityengine/mesh/clear (no default value on the page)
        public void Clear(bool keepVertexLayout) => throw null;
        // .../unityengine/mesh/setvertices, setuvs, setcolors: the array overloads with a range. The pages show no
        // default value for flags.
        public void SetVertices(Vector3[] inVertices, int start, int length, UnityEngine.Rendering.MeshUpdateFlags flags) => throw null;
        public void SetUVs(int channel, Vector2[] uvs, int start, int length, UnityEngine.Rendering.MeshUpdateFlags flags) => throw null;
        public void SetColors(Color32[] inColors, int start, int length, UnityEngine.Rendering.MeshUpdateFlags flags) => throw null;
        // .../unityengine/mesh/setindices: the int[] overload with a range and no meshLod
        public void SetIndices(int[] indices, int indicesStart, int indicesLength, MeshTopology topology, int submesh, bool calculateBounds = true, int baseVertex = 0) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/meshtopology
    public enum MeshTopology
    {
        Triangles,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/boneweight
    // Members: .../boneweight/boneindex0 ("public int boneIndex0 { get; set; }"), .../boneweight/weight0 ("public float weight0 { get; set; }")
    public struct BoneWeight : System.IEquatable<BoneWeight>
    {
        public int boneIndex0 { get => throw null; set => throw null; }
        public int boneIndex1 { get => throw null; set => throw null; }
        public int boneIndex2 { get => throw null; set => throw null; }
        public int boneIndex3 { get => throw null; set => throw null; }
        public float weight0 { get => throw null; set => throw null; }
        public float weight1 { get => throw null; set => throw null; }
        public float weight2 { get => throw null; set => throw null; }
        public float weight3 { get => throw null; set => throw null; }

        public bool Equals(BoneWeight other) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/material
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Shaders/Material.bindings.cs
    public class Material : Object
    {
        public Material(Shader shader) => throw null;
        public Material(Material source) => throw null;

        public Shader shader { get => throw null; set => throw null; }
        // .../unityengine/material/renderqueue
        public int renderQueue { get => throw null; set => throw null; }
        // .../unityengine/material/maintexture
        public Texture mainTexture { get => throw null; set => throw null; }

        public bool HasProperty(string name) => throw null;
        // .../unityengine/material/setcolor
        public void SetColor(string name, Color value) => throw null;
        // .../unityengine/material/setfloat
        public void SetFloat(string name, float value) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/materialpropertyblock
    public sealed class MaterialPropertyBlock
    {
        public MaterialPropertyBlock() => throw null;

        public bool isEmpty => throw null;

        // .../unityengine/materialpropertyblock/setcolor
        public void SetColor(string name, Color value) => throw null;
        // .../unityengine/materialpropertyblock/hascolor
        public bool HasColor(string name) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/shader
    public sealed class Shader : Object
    {
        public static Shader Find(string name) => throw null;
        // .../unityengine/shader/getpropertycount, getpropertytype, getpropertyname
        public int GetPropertyCount() => throw null;
        public UnityEngine.Rendering.ShaderPropertyType GetPropertyType(int propertyIndex) => throw null;
        public string GetPropertyName(int propertyIndex) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/camera
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Camera/Camera.bindings.cs
    public sealed class Camera : Behaviour
    {
        public bool orthographic { get => throw null; set => throw null; }
        public float fieldOfView { get => throw null; set => throw null; }
        public float nearClipPlane { get => throw null; set => throw null; }
        public float farClipPlane { get => throw null; set => throw null; }
        public CameraClearFlags clearFlags { get => throw null; set => throw null; }
        public Color backgroundColor { get => throw null; set => throw null; }
        public bool allowDynamicResolution { get => throw null; set => throw null; }
        public RenderTexture targetTexture { get => throw null; set => throw null; }
        public float aspect { get => throw null; set => throw null; }
        // .../unityengine/camera/pixelwidth, .../camera/pixelheight
        public int pixelWidth => throw null;
        public int pixelHeight => throw null;

        public void ResetAspect() => throw null;
        // .../unityengine/camera/worldtoscreenpoint, .../camera/screenpointtoray (the overloads without eye)
        public Vector3 WorldToScreenPoint(Vector3 position) => throw null;
        public Ray ScreenPointToRay(Vector3 pos) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/cameraclearflags
    public enum CameraClearFlags
    {
        SolidColor,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/light
    // Members: .../light/type, .../light/color, .../light/intensity, .../light/shadows
    // ("public LightShadows shadows { get; set; }"), .../light/shadowstrength ("public float shadowStrength { get; set; }").
    public sealed class Light : Behaviour
    {
        public LightType type { get => throw null; set => throw null; }
        // .../light/range ("public float range { get; set; }")
        public float range { get => throw null; set => throw null; }
        public Color color { get => throw null; set => throw null; }
        public float intensity { get => throw null; set => throw null; }
        public LightShadows shadows { get => throw null; set => throw null; }
        public float shadowStrength { get => throw null; set => throw null; }
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/lighttype
    public enum LightType
    {
        Spot,
        Directional,
        Point,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/lightshadows
    public enum LightShadows
    {
        None,
        Hard,
        Soft,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendersettings
    // Members: .../rendersettings/ambientmode ("public static AmbientMode ambientMode { get; set; }"),
    // .../rendersettings/ambientequatorcolor ("public static Color ambientEquatorColor { get; set; }")
    public sealed class RenderSettings : Object
    {
        public static UnityEngine.Rendering.AmbientMode ambientMode { get => throw null; set => throw null; }
        public static Color ambientSkyColor { get => throw null; set => throw null; }
        public static Color ambientEquatorColor { get => throw null; set => throw null; }
        public static Color ambientGroundColor { get => throw null; set => throw null; }
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/qualitysettings
    public sealed class QualitySettings : Object
    {
        // .../qualitysettings/renderpipeline
        public static UnityEngine.Rendering.RenderPipelineAsset renderPipeline { get => throw null; set => throw null; }
        // .../qualitysettings/count
        public static int count => throw null;

        // .../qualitysettings/foreach (both overloads, so that overload resolution is the same as in Unity)
        public static void ForEach(System.Action callback) => throw null;
        public static void ForEach(System.Action<int, string> callback) => throw null;
        // .../qualitysettings/getrenderpipelineassetat
        public static UnityEngine.Rendering.RenderPipelineAsset GetRenderPipelineAssetAt(int index) => throw null;
        // .../qualitysettings/getqualitysettings
        public static Object GetQualitySettings() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/texture
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Graphics/Texture.bindings.cs
    public class Texture : Object
    {
        // .../unityengine/texture/graphicsformat
        public virtual GraphicsFormat graphicsFormat => throw null;
        // .../unityengine/texture/width ("public virtual int width { get; set; }"), .../texture/height
        public virtual int width { get => throw null; set => throw null; }
        public virtual int height { get => throw null; set => throw null; }
        // .../unityengine/texture/filtermode, wrapmode, anisolevel
        public FilterMode filterMode { get => throw null; set => throw null; }
        public TextureWrapMode wrapMode { get => throw null; set => throw null; }
        public int anisoLevel { get => throw null; set => throw null; }
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/filtermode
    public enum FilterMode
    {
        Bilinear,
        Trilinear,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/texturewrapmode
    public enum TextureWrapMode
    {
        Clamp,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/sprite ("public sealed class Sprite : Object")
    public sealed class Sprite : Object
    {
        // .../unityengine/sprite/create ("public static Sprite Create(Texture2D texture, Rect rect, Vector2 pivot,
        // float pixelsPerUnit, uint extrude, SpriteMeshType meshType, Vector4 border)")
        public static Sprite Create(Texture2D texture, Rect rect, Vector2 pivot, float pixelsPerUnit, uint extrude, SpriteMeshType meshType, Vector4 border) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/spritemeshtype
    public enum SpriteMeshType
    {
        FullRect,
        Tight,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/texture2d
    public sealed class Texture2D : Texture
    {
        // .../unityengine/texture2d/ctor ("linear: if false, it is in sRGB space")
        public Texture2D(int width, int height, TextureFormat textureFormat, bool mipChain, bool linear) => throw null;

        // .../unityengine/texture2d/setpixeldata (the array overload; the page gives no constraint on T)
        public void SetPixelData<T>(T[] data, int mipLevel, int sourceDataStartIndex = 0) => throw null;

        // .../unityengine/texture2d/readpixels
        public void ReadPixels(Rect source, int destX, int destY, bool recalculateMipMaps) => throw null;
        // .../unityengine/texture2d/apply
        public void Apply(bool updateMipmaps, bool makeNoLongerReadable) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/textureformat
    public enum TextureFormat
    {
        RGBA32,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendertexture
    public class RenderTexture : Texture
    {
        public RenderTexture(RenderTextureDescriptor desc) => throw null;
        // .../unityengine/rendertexture/ctor ("public RenderTexture(int width, int height, int depth, RenderTextureFormat format, RenderTextureReadWrite readWrite)")
        public RenderTexture(int width, int height, int depth, RenderTextureFormat format, RenderTextureReadWrite readWrite) => throw null;
        // .../rendertexture/usemipmap, .../rendertexture/autogeneratemips
        public bool useMipMap { get => throw null; set => throw null; }
        public bool autoGenerateMips { get => throw null; set => throw null; }

        // .../unityengine/rendertexture/active
        public static RenderTexture active { get => throw null; set => throw null; }
        // .../unityengine/rendertexture/graphicsformat; "new" in the source (Texture.bindings.cs)
        public new GraphicsFormat graphicsFormat { get => throw null; set => throw null; }
        // .../unityengine/rendertexture/width, .../rendertexture/height ("public override int width { get; set; }")
        public override int width { get => throw null; set => throw null; }
        public override int height { get => throw null; set => throw null; }

        // .../unityengine/rendertexture/create
        public bool Create() => throw null;
        public void Release() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendertexturedescriptor
    public struct RenderTextureDescriptor
    {
        // .../unityengine/rendertexturedescriptor/ctor
        public RenderTextureDescriptor(int width, int height, RenderTextureFormat colorFormat, int depthBufferBits, int mipCount, RenderTextureReadWrite readWrite) => throw null;

        // .../rendertexturedescriptor/graphicsformat, msaasamples, usemipmap
        public GraphicsFormat graphicsFormat { get => throw null; set => throw null; }
        public int msaaSamples { get => throw null; set => throw null; }
        public bool useMipMap { get => throw null; set => throw null; }
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendertextureformat
    public enum RenderTextureFormat
    {
        ARGB32,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendertexturereadwrite
    public enum RenderTextureReadWrite
    {
        Default,
        Linear,
        sRGB,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/imageconversion
    public static class ImageConversion
    {
        // .../unityengine/imageconversion/encodetopng
        public static byte[] EncodeToPNG(this Texture2D tex) => throw null;
    }
}
