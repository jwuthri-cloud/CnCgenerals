// Live play that looks like the round's pictures. The pictures render off-screen at 1920 x 1080 with MSAA 4; live play
// in the editor renders at the Game view's own pixel size, which is often much smaller, and on a Retina screen can be
// half resolution and upscaled ("Low Resolution Aspect Ratios"). These menus set the Game view to 1920 x 1080 at scale
// 1, and build a standalone player that runs full screen at the screen's native resolution.
using System;
using System.Reflection;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Rts.Editor
{
    public static class LivePlay
    {
        public const int WIDTH = 1920, HEIGHT = 1080;
        public const string SIZE_NAME = "Rts 1920 x 1080";
        public const string PLAYER_PATH = "Builds/macOS/Rts.app";

        /// Selects a fixed 1920 x 1080 size in the Game view (added once to the current group), turns "Low Resolution
        /// Aspect Ratios" off and sets the zoom to 1. The Game view's API is internal, so this goes by reflection;
        /// a missing member is reported in the Console and the rest still runs.
        [MenuItem("Rts/Game View 1920 x 1080")]
        public static void SetGameView()
        {
            Assembly editor = typeof(EditorWindow).Assembly;
            Type gameViewType = editor.GetType("UnityEditor.GameView");
            Type sizesType = editor.GetType("UnityEditor.GameViewSizes");
            Type sizeType = editor.GetType("UnityEditor.GameViewSize");
            Type sizeKindType = editor.GetType("UnityEditor.GameViewSizeType");
            if (gameViewType == null || sizesType == null || sizeType == null || sizeKindType == null)
            {
                Debug.LogWarning("LivePlay: this editor has no GameView size API; set the Game view to 1920 x 1080 by hand.");
                return;
            }
            const BindingFlags any = BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic;
            EditorWindow view = EditorWindow.GetWindow(gameViewType);

            object sizes = typeof(ScriptableSingleton<>).MakeGenericType(sizesType).GetProperty("instance", any).GetValue(null);
            object groupKind = sizesType.GetProperty("currentGroupType", any).GetValue(sizes);
            object group = sizesType.GetMethod("GetGroup", any).Invoke(sizes, new[] { groupKind });
            Type groupType = group.GetType();
            int count = (int)groupType.GetMethod("GetTotalCount", any).Invoke(group, null);
            int index = -1;
            for (int i = 0; i < count && index < 0; i++)
            {
                object size = groupType.GetMethod("GetGameViewSize", any).Invoke(group, new object[] { i });
                int w = (int)sizeType.GetProperty("width", any).GetValue(size);
                int h = (int)sizeType.GetProperty("height", any).GetValue(size);
                string kind = sizeType.GetProperty("sizeType", any).GetValue(size).ToString();
                if (w == WIDTH && h == HEIGHT && kind == "FixedResolution") index = i;
            }
            if (index < 0)
            {
                object fixedKind = Enum.Parse(sizeKindType, "FixedResolution");
                object size = Activator.CreateInstance(sizeType, fixedKind, WIDTH, HEIGHT, SIZE_NAME);
                groupType.GetMethod("AddCustomSize", any).Invoke(group, new[] { size });
                index = count;
                sizesType.GetMethod("SaveToHDD", any)?.Invoke(sizes, null);
            }
            Set(gameViewType, view, "selectedSizeIndex", index);
            Set(gameViewType, view, "lowResolutionForAspectRatios", false);
            MethodInfo snap = gameViewType.GetMethod("SnapZoom", any);
            if (snap != null) snap.Invoke(view, new object[] { 1f });
            else Debug.LogWarning("LivePlay: no GameView.SnapZoom; move the Game view's Scale slider to 1x by hand.");
            view.Repaint();
            Debug.Log("LivePlay: the Game view is set to " + WIDTH + " x " + HEIGHT + ", low resolution off, scale 1.");
        }

        private static void Set(Type type, object target, string name, object value)
        {
            PropertyInfo property = type.GetProperty(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
            if (property != null && property.CanWrite) property.SetValue(target, value);
            else Debug.LogWarning("LivePlay: no GameView." + name + "; set it by hand.");
        }

        /// Builds the macOS player of the game (main menu, then the match scene), full screen at the screen's native resolution, and opens it.
        [MenuItem("Rts/Build and Play")]
        public static void BuildAndPlay()
        {
            if (!Build()) return;
            System.Diagnostics.Process.Start("open", "\"" + System.IO.Path.GetFullPath(PLAYER_PATH) + "\"");
        }

        /// Builds the player; true when it succeeded. Also the batch entry of `-executeMethod Rts.Editor.LivePlay.BuildPlayer`.
        public static bool Build()
        {
            MatchAssetsResult result = MatchAssets.BuildMissing();
            if (result != null && result.problems.Count > 0)
            {
                throw new InvalidOperationException("LivePlay: the match cannot be built: " + string.Join("; ", result.problems.ToArray()));
            }
            IncludeRuntimeShaders();
            PlayerSettings.fullScreenMode = FullScreenMode.FullScreenWindow;
            PlayerSettings.defaultIsNativeResolution = true;
            PlayerSettings.resizableWindow = true;
            PlayerSettings.runInBackground = true;
            PlayerSettings.macRetinaSupport = true;
            BuildReport report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                // The main menu first: the game starts there. The build list of the editor stays as MatchAssets makes it.
                scenes = new[] { Rts.Game.MatchResources.MENU_SCENE, Rts.Game.MatchResources.MATCH_SCENE },
                locationPathName = PLAYER_PATH,
                target = BuildTarget.StandaloneOSX,
                options = BuildOptions.None,
            });
            bool ok = report.summary.result == BuildResult.Succeeded;
            Debug.Log("LivePlay: build " + report.summary.result + ", " + report.summary.totalErrors + " error(s), " + PLAYER_PATH);
            return ok;
        }

        /// The shaders the game finds by name at run time (Shader.Find): every shader under Assets/Rts/Shaders and the
        /// URP Lit and Sprites/Default. A build keeps only shaders that an included asset uses, so these go into
        /// Graphics Settings > Always Included Shaders; without them the player's HUD and look fail to start.
        public static void IncludeRuntimeShaders()
        {
            System.Collections.Generic.List<Shader> wanted = new System.Collections.Generic.List<Shader>();
            foreach (string guid in AssetDatabase.FindAssets("t:Shader", new[] { "Assets/Rts/Shaders" }))
            {
                Shader shader = AssetDatabase.LoadAssetAtPath<Shader>(AssetDatabase.GUIDToAssetPath(guid));
                if (shader != null) wanted.Add(shader);
            }
            foreach (string name in new[] { "Universal Render Pipeline/Lit", "Sprites/Default" })
            {
                Shader shader = Shader.Find(name);
                if (shader != null) wanted.Add(shader);
            }
            SerializedObject settings = new SerializedObject(AssetDatabase.LoadAssetAtPath<UnityEngine.Object>("ProjectSettings/GraphicsSettings.asset"));
            SerializedProperty list = settings.FindProperty("m_AlwaysIncludedShaders");
            foreach (Shader shader in wanted)
            {
                bool present = false;
                for (int i = 0; i < list.arraySize && !present; i++) present = list.GetArrayElementAtIndex(i).objectReferenceValue == shader;
                if (present) continue;
                list.InsertArrayElementAtIndex(list.arraySize);
                list.GetArrayElementAtIndex(list.arraySize - 1).objectReferenceValue = shader;
            }
            settings.ApplyModifiedPropertiesWithoutUndo();
            AssetDatabase.SaveAssets();
        }

        public static void BuildPlayer()
        {
            if (!Build()) EditorApplication.Exit(1);
        }
    }
}
