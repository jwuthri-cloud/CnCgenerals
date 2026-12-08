// Types of the UnityEditor assembly that the Unity-side code uses. Declarations for the CI compile check only.
using System;
using UnityEngine;
using Object = UnityEngine.Object;

namespace UnityEditor
{
    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/menuitem
    [AttributeUsage(AttributeTargets.Method, AllowMultiple = true)]
    public sealed class MenuItem : Attribute
    {
        public MenuItem(string itemName) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/assetdatabase
    public sealed class AssetDatabase
    {
        // .../assetdatabase/importasset
        public static void ImportAsset(string path, ImportAssetOptions options) => throw null;
        // .../assetdatabase/refresh
        public static void Refresh(ImportAssetOptions options) => throw null;
        // .../assetdatabase/loadmainassetatpath
        public static Object LoadMainAssetAtPath(string assetPath) => throw null;
        // .../assetdatabase/loadallassetsatpath
        public static Object[] LoadAllAssetsAtPath(string assetPath) => throw null;
        // .../assetdatabase/loadassetatpath
        public static T LoadAssetAtPath<T>(string assetPath) where T : Object => throw null;
        // .../assetdatabase/getassetpath
        public static string GetAssetPath(Object assetObject) => throw null;
        // .../assetdatabase/createasset
        public static void CreateAsset(Object asset, string path) => throw null;
        // .../assetdatabase/saveassets
        public static void SaveAssets() => throw null;
        // .../assetdatabase/isvalidfolder
        public static bool IsValidFolder(string path) => throw null;
        // .../assetdatabase/createfolder: the GUID of the new folder, or an empty string
        public static string CreateFolder(string parentFolder, string newFolderName) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/importassetoptions
    [Flags]
    public enum ImportAssetOptions
    {
        Default,
        ForceUpdate,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/assetimporter
    public class AssetImporter : Object
    {
        // .../assetimporter/getatpath
        public static AssetImporter GetAtPath(string path) => throw null;
        // .../assetimporter/saveandreimport ("Save asset importer settings if asset importer is dirty")
        public void SaveAndReimport() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/modelimporter
    public class ModelImporter : AssetImporter
    {
        // .../modelimporter/animationtype
        public ModelImporterAnimationType animationType { get => throw null; set => throw null; }
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/modelimporteranimationtype
    public enum ModelImporterAnimationType
    {
        Legacy,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/serializedobject
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Editor/Mono/SerializedObject.bindings.cs
    public class SerializedObject : IDisposable
    {
        public SerializedObject(Object obj) => throw null;

        // .../serializedobject/findproperty
        public SerializedProperty FindProperty(string propertyPath) => throw null;
        // .../serializedobject/applymodifiedpropertieswithoutundo
        public bool ApplyModifiedPropertiesWithoutUndo() => throw null;
        public void Dispose() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/serializedproperty
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Editor/Mono/SerializedProperty.bindings.cs
    public class SerializedProperty : IDisposable
    {
        private SerializedProperty() => throw null;

        public SerializedPropertyType propertyType => throw null;
        public string[] enumNames => throw null;
        public int enumValueIndex { get => throw null; set => throw null; }
        public int intValue { get => throw null; set => throw null; }

        public void Dispose() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/serializedpropertytype
    // Value from SerializedProperty.bindings.cs (6000.3 branch).
    public enum SerializedPropertyType
    {
        Enum = 7,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/editorutility
    public class EditorUtility
    {
        // .../editorutility/setdirty
        public static void SetDirty(Object target) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/animationutility
    public class AnimationUtility
    {
        // .../animationutility/getcurvebindings (float curves only)
        public static EditorCurveBinding[] GetCurveBindings(AnimationClip clip) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/editorcurvebinding
    public struct EditorCurveBinding : IEquatable<EditorCurveBinding>
    {
        // A field (the page lists it under Fields).
        public string path;

        public bool Equals(EditorCurveBinding other) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/prefabutility
    public sealed class PrefabUtility
    {
        // .../prefabutility/saveasprefabasset
        public static GameObject SaveAsPrefabAsset(GameObject instanceRoot, string assetPath, out bool success) => throw null;
        // .../prefabutility/instantiateprefab (the overloads with a second parameter, so that resolution is as in Unity)
        public static Object InstantiatePrefab(Object assetComponentOrGameObject, UnityEngine.SceneManagement.Scene destinationScene) => throw null;
        public static Object InstantiatePrefab(Object assetComponentOrGameObject, Transform parent) => throw null;
        // .../prefabutility/recordprefabinstancepropertymodifications
        public static void RecordPrefabInstancePropertyModifications(Object targetObject) => throw null;
        // .../prefabutility/loadprefabcontents
        public static GameObject LoadPrefabContents(string assetPath) => throw null;
        // .../prefabutility/unloadprefabcontents
        public static void UnloadPrefabContents(GameObject contentsRoot) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/editorapplication
    public sealed class EditorApplication
    {
        // .../editorapplication/callbackfunction
        public delegate void CallbackFunction();

        // .../editorapplication/delaycall (a field)
        public static CallbackFunction delayCall;

        // .../editorapplication/isplaying
        public static bool isPlaying { get => throw null; set => throw null; }

        // .../editorapplication/exit
        public static void Exit(int returnValue) => throw null;
        // .../editorapplication/enterplaymode
        public static void EnterPlaymode() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/editorbuildsettings
    // ("public class EditorBuildSettings : Object")
    public class EditorBuildSettings : Object
    {
        // .../editorbuildsettings/scenes
        public static EditorBuildSettingsScene[] scenes { get => throw null; set => throw null; }
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/editorbuildsettingsscene
    // ("public class EditorBuildSettingsScene : IComparable")
    public class EditorBuildSettingsScene : IComparable
    {
        // UNVERIFIED: the class page lists no constructor. The example on the page of EditorBuildSettings.scenes
        // calls "new EditorBuildSettingsScene(scenePath, true)".
        public EditorBuildSettingsScene(string path, bool enabled) => throw null;

        // .../editorbuildsettingsscene/path
        public string path { get => throw null; set => throw null; }

        public int CompareTo(object obj) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/playersettings
    public sealed class PlayerSettings : Object
    {
        // .../playersettings/colorspace, companyname, productname
        public static ColorSpace colorSpace { get => throw null; set => throw null; }
        public static string companyName { get => throw null; set => throw null; }
        public static string productName { get => throw null; set => throw null; }

        // .../playersettings/getscriptingbackend, setscriptingbackend (the NamedBuildTarget overloads; the
        // BuildTargetGroup overloads are deprecated)
        public static ScriptingImplementation GetScriptingBackend(UnityEditor.Build.NamedBuildTarget buildTarget) => throw null;
        public static void SetScriptingBackend(UnityEditor.Build.NamedBuildTarget buildTarget, ScriptingImplementation backend) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/scriptingimplementation
    public enum ScriptingImplementation
    {
        Mono2x,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/editorwindow
    public class EditorWindow : ScriptableObject
    {
        // .../editorwindow/getwindow
        public static T GetWindow<T>(string title) where T : EditorWindow => throw null;
        public void Repaint() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/editorguilayout
    public sealed class EditorGUILayout
    {
        // .../editorguilayout/beginhorizontal
        public static Rect BeginHorizontal(params GUILayoutOption[] options) => throw null;
        // .../editorguilayout/endhorizontal
        public static void EndHorizontal() => throw null;
        // .../editorguilayout/labelfield
        public static void LabelField(string label, params GUILayoutOption[] options) => throw null;
        public static void LabelField(string label, string label2, params GUILayoutOption[] options) => throw null;
        // .../editorguilayout/helpbox
        public static void HelpBox(string message, MessageType type) => throw null;
        // .../editorguilayout/beginscrollview
        public static Vector2 BeginScrollView(Vector2 scrollPosition, params GUILayoutOption[] options) => throw null;
        // .../editorguilayout/endscrollview
        public static void EndScrollView() => throw null;
        // .../editorguilayout/objectfield (the overload with allowSceneObjects; the others are deprecated)
        public static Object ObjectField(Object obj, Type objType, bool allowSceneObjects, params GUILayoutOption[] options) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/messagetype
    public enum MessageType
    {
        Info,
        Warning,
        Error,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/shaderutil
    public sealed class ShaderUtil
    {
        // .../shaderutil/allowasynccompilation
        public static bool allowAsyncCompilation { get => throw null; set => throw null; }
    }
}

namespace UnityEditor.Build
{
    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/build/namedbuildtarget
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Editor/Mono/BuildPipeline/NamedBuildTarget.cs
    public readonly struct NamedBuildTarget : IEquatable<NamedBuildTarget>, IComparable<NamedBuildTarget>
    {
        public static readonly NamedBuildTarget Standalone;

        public bool Equals(NamedBuildTarget other) => throw null;
        public int CompareTo(NamedBuildTarget other) => throw null;
    }
}

namespace UnityEditor.SceneManagement
{
    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/scenemanagement/editorscenemanager
    public sealed class EditorSceneManager : UnityEngine.SceneManagement.SceneManager
    {
        // .../editorscenemanager/openscene
        public static UnityEngine.SceneManagement.Scene OpenScene(string scenePath, OpenSceneMode mode) => throw null;
        // .../editorscenemanager/newscene
        public static UnityEngine.SceneManagement.Scene NewScene(NewSceneSetup setup, NewSceneMode mode) => throw null;
        // .../editorscenemanager/savescene
        public static bool SaveScene(UnityEngine.SceneManagement.Scene scene, string dstScenePath, bool saveAsCopy) => throw null;
        // .../editorscenemanager/savecurrentmodifiedscenesifuserwantsto
        public static bool SaveCurrentModifiedScenesIfUserWantsTo() => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/scenemanagement/openscenemode
    public enum OpenSceneMode
    {
        Single,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/scenemanagement/newscenesetup
    public enum NewSceneSetup
    {
        EmptyScene,
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/scenemanagement/newscenemode
    public enum NewSceneMode
    {
        Single,
    }
}
