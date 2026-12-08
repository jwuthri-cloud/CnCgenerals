// Animation, canvas, font, immediate-mode GUI and scene types of UnityEngine that the Unity-side code uses.
// The types of the namespace UnityEngine.UI are in UnityEngine.UI.cs. Declarations for the CI compile check only.
namespace UnityEngine
{
    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/motion
    public class Motion : Object
    {
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/animationclip
    public sealed class AnimationClip : Motion
    {
        public bool legacy { get => throw null; set => throw null; }

        // .../unityengine/animationclip/sampleanimation
        public void SampleAnimation(GameObject go, float time) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/animation
    public sealed class Animation : Behaviour, System.Collections.IEnumerable
    {
        // .../unityengine/animation/playautomatically
        public bool playAutomatically { get => throw null; set => throw null; }

        // .../unityengine/animation/item
        public AnimationState this[string name] => throw null;

        // .../unityengine/animation/addclip (the two-argument overload)
        public void AddClip(AnimationClip clip, string newName) => throw null;
        // .../unityengine/animation/play (the PlayMode overload with a name; no default value on the page)
        public bool Play(string animation, PlayMode mode) => throw null;
        // .../unityengine/animation/crossfade
        public void CrossFade(string animation, float fadeLength, PlayMode mode) => throw null;
        // .../unityengine/animation/isplaying
        public bool IsPlaying(string name) => throw null;

        public System.Collections.IEnumerator GetEnumerator() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/animationstate
    // ("public sealed class AnimationState : TrackedReference"). The base TrackedReference is left out: the code
    // does not use it. The page lists no constructor.
    public sealed class AnimationState
    {
        private AnimationState() => throw null;

        // .../unityengine/animationstate/time, speed, wrapmode, length (length is read only)
        public float time { get => throw null; set => throw null; }
        public float speed { get => throw null; set => throw null; }
        public WrapMode wrapMode { get => throw null; set => throw null; }
        public float length => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/wrapmode
    public enum WrapMode
    {
        Loop,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/playmode
    public enum PlayMode
    {
        StopSameLayer,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/canvas
    // ("[RequireComponent(typeof(RectTransform))] public sealed class Canvas : Behaviour")
    // Members: .../canvas/rendermode, worldcamera, planedistance, vertexcoloralwaysgammaspace,
    // updaterecttransformforstandalone, forceupdatecanvases.
    public sealed class Canvas : Behaviour
    {
        public RenderMode renderMode { get => throw null; set => throw null; }
        public Camera worldCamera { get => throw null; set => throw null; }
        public float planeDistance { get => throw null; set => throw null; }
        public bool vertexColorAlwaysGammaSpace { get => throw null; set => throw null; }
        public StandaloneRenderResize updateRectTransformForStandalone { get => throw null; set => throw null; }

        public static void ForceUpdateCanvases() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendermode
    public enum RenderMode
    {
        ScreenSpaceCamera,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/standalonerenderresize
    public enum StandaloneRenderResize
    {
        Enabled,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/font ("public sealed class Font : Object")
    public sealed class Font : Object
    {
        // .../unityengine/font/createdynamicfontfromosfont (the overload with a list of names)
        public static Font CreateDynamicFontFromOSFont(string[] fontnames, int size) => throw null;
        // .../unityengine/font/getosinstalledfontnames
        public static string[] GetOSInstalledFontNames() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/fontstyle
    public enum FontStyle
    {
        Normal,
        Bold,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/textanchor
    public enum TextAnchor
    {
        UpperLeft,
        UpperCenter,
        UpperRight,
        MiddleLeft,
        MiddleCenter,
        MiddleRight,
        LowerLeft,
        LowerCenter,
        LowerRight,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/horizontalwrapmode
    public enum HorizontalWrapMode
    {
        Wrap,
        Overflow,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/verticalwrapmode
    public enum VerticalWrapMode
    {
        Overflow,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/guilayout
    public class GUILayout
    {
        // .../unityengine/guilayout/button
        public static bool Button(string text, params GUILayoutOption[] options) => throw null;
        // .../unityengine/guilayout/width
        public static GUILayoutOption Width(float width) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/guilayoutoption
    public sealed class GUILayoutOption
    {
        private GUILayoutOption() => throw null;
    }
}

namespace UnityEngine.SceneManagement
{
    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/scenemanagement/scene
    public struct Scene
    {
        // .../unityengine/scenemanagement/scene/getrootgameobjects
        public GameObject[] GetRootGameObjects() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/scenemanagement/scenemanager
    // Declared because UnityEditor.SceneManagement.EditorSceneManager derives from it.
    public class SceneManager
    {
    }
}
