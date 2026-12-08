// Types of the Universal Render Pipeline package (com.unity.render-pipelines.universal 17.3, the version of
// Unity 6.3) that the Unity-side code uses. Declarations for the CI compile check only.
namespace UnityEngine.Rendering.Universal
{
    // https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.3/api/UnityEngine.Rendering.Universal.UniversalRenderPipelineAsset.html
    // The interfaces of the real class (ISerializationCallbackReceiver and four pipeline interfaces) are left out:
    // the code does not use them.
    public class UniversalRenderPipelineAsset : RenderPipelineAsset<UniversalRenderPipeline>
    {
        public static readonly string packagePath;

        public static UniversalRenderPipelineAsset Create(ScriptableRendererData rendererData = null) => throw null;

        public float renderScale { get => throw null; set => throw null; }
        public UpscalingFilterSelection upscalingFilter { get => throw null; set => throw null; }
        public float shadowDistance { get => throw null; set => throw null; }
        public int shadowCascadeCount { get => throw null; set => throw null; }
    }

    // https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.3/api/UnityEngine.Rendering.Universal.UniversalRenderPipeline.html
    // Declared because UniversalRenderPipelineAsset derives from RenderPipelineAsset<UniversalRenderPipeline>.
    public sealed class UniversalRenderPipeline : RenderPipeline
    {
        private UniversalRenderPipeline() => throw null;
    }

    // https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.3/api/UnityEngine.Rendering.Universal.ScriptableRendererData.html
    public abstract class ScriptableRendererData : ScriptableObject
    {
    }

    // https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.3/api/UnityEngine.Rendering.Universal.UniversalRendererData.html
    public class UniversalRendererData : ScriptableRendererData
    {
        // A field, not a property.
        public PostProcessData postProcessData;
    }

    // https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.3/api/UnityEngine.Rendering.Universal.PostProcessData.html
    public class PostProcessData : ScriptableObject
    {
    }

    // https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.3/api/UnityEngine.Rendering.Universal.UpscalingFilterSelection.html
    public enum UpscalingFilterSelection
    {
        Linear,
    }
}
