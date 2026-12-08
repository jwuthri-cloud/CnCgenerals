// Hand-written declarations of the Unity 6.3 (6000.3) API that the Unity-side code uses, for the CI compile
// check only (docs/unity/unity-layer.md, section 1). Only the shapes matter: every body throws or returns a
// default. Each type names the page that its declaration was checked against. A member that the code does not
// use is left out. Do not change a declaration to make code compile: fix the code, or fix the declaration
// after reading its page again.
using System;

namespace UnityEngine
{
    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/object
    // Source of the operators and of the one-argument DestroyImmediate (6000.3 branch):
    // https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Scripting/UnityEngineObject.bindings.cs
    public class Object
    {
        public string name { get => throw null; set => throw null; }

        // .../unityengine/object/destroyimmediate
        public static void DestroyImmediate(Object obj, bool allowDestroyingAssets) => throw null;
        // Not on the page; declared in the source with [ExcludeFromDocs]. The page's own example calls it.
        public static void DestroyImmediate(Object obj) => throw null;

        // .../unityengine/object/instantiate (overload 13)
        public static T Instantiate<T>(T original, Transform parent, bool worldPositionStays) where T : Object => throw null;

        // .../unityengine/object/op-equality, op-inequality, op-implicit
        public static bool operator ==(Object x, Object y) => throw null;
        public static bool operator !=(Object x, Object y) => throw null;
        public static implicit operator bool(Object exists) => throw null;

        public override bool Equals(object other) => throw null;
        public override int GetHashCode() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/component
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Scripting/Component.bindings.cs
    public class Component : Object
    {
        public Transform transform => throw null;
        public GameObject gameObject => throw null;
        public T GetComponent<T>() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/behaviour
    public class Behaviour : Component
    {
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/monobehaviour
    public class MonoBehaviour : Behaviour
    {
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/scriptableobject
    public class ScriptableObject : Object
    {
        // .../unityengine/scriptableobject/createinstance
        public static T CreateInstance<T>() where T : ScriptableObject => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/gameobject
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Scripting/GameObject.bindings.cs
    public sealed class GameObject : Object
    {
        public GameObject(string name) => throw null;

        public Transform transform => throw null;
        public string tag { get => throw null; set => throw null; }

        public static GameObject CreatePrimitive(PrimitiveType type) => throw null;
        public T AddComponent<T>() where T : Component => throw null;
        public T GetComponent<T>() => throw null;
        public T GetComponentInChildren<T>(bool includeInactive) => throw null;
        public T[] GetComponentsInChildren<T>(bool includeInactive) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/primitivetype
    public enum PrimitiveType
    {
        Cube,
        Plane,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/transform
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Transform/ScriptBindings/Transform.bindings.cs
    public class Transform : Component, System.Collections.IEnumerable
    {
        public Vector3 position { get => throw null; set => throw null; }
        public Vector3 localPosition { get => throw null; set => throw null; }
        public Quaternion rotation { get => throw null; set => throw null; }
        public Quaternion localRotation { get => throw null; set => throw null; }
        public Vector3 localScale { get => throw null; set => throw null; }
        public Matrix4x4 localToWorldMatrix => throw null;
        public int childCount => throw null;

        public void SetParent(Transform parent, bool worldPositionStays) => throw null;
        public Vector3 TransformPoint(Vector3 position) => throw null;
        public Transform Find(string n) => throw null;
        public Transform GetChild(int index) => throw null;

        public System.Collections.IEnumerator GetEnumerator() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/application
    public class Application
    {
        // .../unityengine/application/datapath
        public static string dataPath => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/debug
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Debug/Debug.bindings.cs
    public class Debug
    {
        public static void Log(object message) => throw null;
        public static void LogWarning(object message) => throw null;
        public static void LogError(object message) => throw null;
        public static void LogException(Exception exception) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/systeminfo
    public sealed class SystemInfo
    {
        // .../unityengine/systeminfo/graphicsdevicetype
        public static UnityEngine.Rendering.GraphicsDeviceType graphicsDeviceType => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/colorspace
    public enum ColorSpace
    {
        Linear,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/collider
    public class Collider : Component
    {
    }
}
