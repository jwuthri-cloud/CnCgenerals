// UnityEngine.Rendering and UnityEngine.Experimental.Rendering types that the Unity-side code uses.
// Declarations for the CI compile check only.
namespace UnityEngine.Rendering
{
    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendering/graphicssettings
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Graphics/GraphicsSettings.bindings.cs
    public sealed class GraphicsSettings : Object
    {
        public static RenderPipelineAsset defaultRenderPipeline { get => throw null; set => throw null; }
        public static RenderPipelineAsset currentRenderPipeline => throw null;

        public static Object GetGraphicsSettings() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendering/renderpipelineasset
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/RenderPipeline/RenderPipelineAsset.cs
    public abstract class RenderPipelineAsset : ScriptableObject
    {
        public virtual Material defaultMaterial => null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendering/renderpipelineasset1
    // Declared because UniversalRenderPipelineAsset derives from it.
    public abstract class RenderPipelineAsset<TRenderPipeline> : RenderPipelineAsset
        where TRenderPipeline : RenderPipeline
    {
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendering/renderpipeline
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/RenderPipeline/RenderPipeline.cs
    public abstract class RenderPipeline
    {
        // .../rendering/renderpipeline/supportsrenderrequest
        public static bool SupportsRenderRequest<RequestData>(Camera camera, RequestData data) => throw null;
        // .../rendering/renderpipeline/submitrenderrequest
        public static void SubmitRenderRequest<RequestData>(Camera camera, RequestData data) => throw null;

        // .../rendering/renderpipeline/standardrequest ("public class RenderPipeline.StandardRequest"): fields
        // destination, face, mipLevel and slice, no constructor listed. Only the field that the code uses is declared.
        public class StandardRequest
        {
            public RenderTexture destination = null;
        }
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendering/shaderpropertytype
    public enum ShaderPropertyType
    {
        Color,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendering/ambientmode
    public enum AmbientMode
    {
        Trilight,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendering/graphicsdevicetype
    public enum GraphicsDeviceType
    {
        Null,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendering/indexformat
    public enum IndexFormat
    {
        UInt32,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendering/meshupdateflags
    [System.Flags]
    public enum MeshUpdateFlags
    {
        DontRecalculateBounds,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendering/shadowcastingmode
    public enum ShadowCastingMode
    {
        Off,
    }
}

namespace UnityEngine.Experimental.Rendering
{
    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/experimental/rendering/graphicsformat
    public enum GraphicsFormat
    {
        R8G8B8A8_SRGB,
    }
}
