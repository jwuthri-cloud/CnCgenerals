// Animation, immediate-mode GUI and scene types of UnityEngine that the Unity-side code uses.
// Declarations for the CI compile check only.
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
        public System.Collections.IEnumerator GetEnumerator() => throw null;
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
