// Makes the assets of the match (docs/unity/unity-layer.md, section 7.5): the materials of the table
// Rts.Run.MatchMaterials under Assets/Rts/Generated/Resources/Rts/Materials/, the match scene with one
// MatchBoot, the main menu scene, the build list with the match scene first, and the prefabs when one is missing.
// The menu Rts > Play Match makes what is missing, opens the match scene and starts play mode; Rts > Play Game
// starts at the main menu.
using System;
using System.Collections.Generic;
using System.IO;
using Rts.Game;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Rts.Editor
{
    /// What MatchAssets.Build() made. problems is empty when everything is in place.
    public sealed class MatchAssetsResult
    {
        /// In the order of the table of Rts.Run.MatchMaterials.
        public List<string> materialNames = new List<string>();
        /// The same order.
        public List<string> materialPaths = new List<string>();
        /// Read back from each saved material.
        public List<int> renderQueues = new List<int>();
        /// MatchResources.MATCH_SCENE.
        public string scenePath;
        /// The paths of EditorBuildSettings.scenes after Build; the first is the match scene.
        public string[] buildScenes = new string[0];
        /// The number of unit types of the match data.
        public int matchTypes;
        /// The number of match types whose prefab loads.
        public int prefabs;
        /// True when Build had to run ModelPipeline.BuildAll().
        public bool modelsRebuilt;
        public List<string> problems = new List<string>();
    }

    public static class MatchAssets
    {
        /// Makes every material (or updates it in place, so that it keeps its GUID), the match scene, the build
        /// list, and the prefabs when one is missing. It can run again without harm. It replaces the open scenes.
        /// Throws on a fault that stops it: no render pipeline, a shader not found, a property not on its
        /// shader, the scene not saved.
        public static MatchAssetsResult Build()
        {
            if (UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline == null)
            {
                throw new InvalidOperationException("MatchAssets: the built-in render pipeline is active. Run ProjectSetup.Apply() first (menu Rts > Set Up Project).");
            }
            CheckTable();
            MatchAssetsResult result = new MatchAssetsResult();

            AssetFolders.Ensure(MatchResources.MATERIALS_FOLDER);
            AssetFolders.Ensure(MatchResources.SCENES_FOLDER);
            for (int m = 0; m < Rts.Run.MatchMaterials.COUNT; m++) BuildMaterial(m, result);
            AssetDatabase.SaveAssets();
            result.problems.AddRange(LookAssets.Build());
            result.problems.AddRange(CityAssets.Build());
            result.problems.AddRange(DepositAssets.Build());

            BuildPrefabs(result);
            BuildScene(result);
            BuildList(result);
            // No page says when the editor writes the build list to disk, so save it here, as ProjectSetup does.
            AssetDatabase.SaveAssets();
            return result;
        }

        /// Build() when a material, the match scene, the first build scene or a prefab is missing; else null.
        public static MatchAssetsResult BuildMissing()
        {
            return SomethingMissing() ? Build() : null;
        }

        /// The menu Rts > Play Match. It does nothing in play mode. It asks to save modified scenes and stops on
        /// cancel, makes what is missing, opens the match scene and starts play mode.
        [MenuItem("Rts/Play Match")]
        public static void PlayMatch()
        {
            if (EditorApplication.isPlaying) return;
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            MatchAssetsResult result = BuildMissing();
            if (result != null && result.problems.Count > 0)
            {
                throw new InvalidOperationException("MatchAssets: the match cannot start: " + string.Join("; ", result.problems.ToArray()));
            }
            EditorSceneManager.OpenScene(MatchResources.MATCH_SCENE, OpenSceneMode.Single);
            // The Game view must be set before play: it cannot change in play mode.
            LivePlay.SetGameView();
            EditorApplication.EnterPlaymode();
        }

        /// The menu Rts > Play Game: as Play Match, from the main menu.
        [MenuItem("Rts/Play Game")]
        public static void PlayGame()
        {
            if (EditorApplication.isPlaying) return;
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            MatchAssetsResult result = BuildMissing();
            if (result != null && result.problems.Count > 0)
            {
                throw new InvalidOperationException("MatchAssets: the game cannot start: " + string.Join("; ", result.problems.ToArray()));
            }
            EditorSceneManager.OpenScene(MatchResources.MENU_SCENE, OpenSceneMode.Single);
            LivePlay.SetGameView();
            EditorApplication.EnterPlaymode();
        }

        /// The arrays of the table must have one entry per material.
        private static void CheckTable()
        {
            int count = Rts.Run.MatchMaterials.COUNT;
            if (Rts.Run.MatchMaterials.NAMES.Length != count || Rts.Run.MatchMaterials.SHADERS.Length != count
                || Rts.Run.MatchMaterials.BASE_COLOURS.Length != count || Rts.Run.MatchMaterials.SMOOTHNESS.Length != count
                || Rts.Run.MatchMaterials.RENDER_QUEUES.Length != count)
            {
                throw new InvalidOperationException("MatchAssets: the arrays of Rts.Run.MatchMaterials do not all have COUNT entries.");
            }
        }

        /// Makes or updates the material of index m of the table, and adds it to the result.
        private static void BuildMaterial(int m, MatchAssetsResult result)
        {
            string name = Rts.Run.MatchMaterials.NAMES[m];
            string shaderName = Rts.Run.MatchMaterials.SHADERS[m];
            Shader shader = Shader.Find(shaderName);
            if (shader == null)
            {
                throw new InvalidOperationException("MatchAssets: the shader \"" + shaderName + "\" was not found (material " + name + "). Is the package com.unity.render-pipelines.universal installed?");
            }
            string path = MatchResources.MaterialAssetPath(m);
            Material material = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (material == null)
            {
                material = new Material(shader);
                material.name = name;
                AssetDatabase.CreateAsset(material, path);
            }
            else if (material.shader != shader)
            {
                material.shader = shader;
            }

            string colorProperty = ColorProperty(shaderName, name);
            RequireProperty(material, colorProperty, shaderName, name);
            material.SetColor(colorProperty, ToColor(Rts.Run.MatchMaterials.BASE_COLOURS[m]));
            double smoothness = Rts.Run.MatchMaterials.SMOOTHNESS[m];
            if (smoothness >= 0)
            {
                RequireProperty(material, Rts.Run.MatchMaterials.LIT_SMOOTHNESS, shaderName, name);
                material.SetFloat(Rts.Run.MatchMaterials.LIT_SMOOTHNESS, (float)smoothness);
            }
            // -1 gives the material the queue of its shader. The page of renderQueue says that loading a render
            // pipeline can change the value, so the step file shows the value read back.
            material.renderQueue = Rts.Run.MatchMaterials.RENDER_QUEUES[m];
            EditorUtility.SetDirty(material);

            result.materialNames.Add(name);
            result.materialPaths.Add(path);
            result.renderQueues.Add(material.renderQueue);
        }

        /// The colour property of the base colour: LIT_BASE_COLOR for the Lit shader, SPRITES_COLOR for Sprites.
        private static string ColorProperty(string shaderName, string materialName)
        {
            if (shaderName == Rts.Run.MatchMaterials.LIT) return Rts.Run.MatchMaterials.LIT_BASE_COLOR;
            if (shaderName == Rts.Run.MatchMaterials.SPRITES) return Rts.Run.MatchMaterials.SPRITES_COLOR;
            throw new InvalidOperationException("MatchAssets: no colour property is known for the shader \"" + shaderName + "\" (material " + materialName + "); Rts.Run.MatchMaterials names one for " + Rts.Run.MatchMaterials.LIT + " and " + Rts.Run.MatchMaterials.SPRITES + " only.");
        }

        private static void RequireProperty(Material material, string property, string shaderName, string materialName)
        {
            if (!material.HasProperty(property))
            {
                throw new InvalidOperationException("MatchAssets: the shader \"" + shaderName + "\" has no property " + property + " (material " + materialName + ").");
            }
        }

        /// A colour 0xRRGGBBAA in sRGB, as the table gives it. SetColor takes sRGB values (SceneBuilder does the same).
        private static Color ToColor(uint rgba)
        {
            return new Color(((rgba >> 24) & 0xFFu) / 255f, ((rgba >> 16) & 0xFFu) / 255f, ((rgba >> 8) & 0xFFu) / 255f, (rgba & 0xFFu) / 255f);
        }

        /// Runs ModelPipeline.BuildAll() once when a prefab of TypesToBuild is missing. A type still without a
        /// prefab is a problem.
        private static void BuildPrefabs(MatchAssetsResult result)
        {
            List<string> typeIds = ModelPipeline.TypesToBuild(ReadManifest());
            List<string> missing = MissingPrefabs(typeIds);
            if (missing.Count > 0)
            {
                ModelPipeline.BuildAll();
                result.modelsRebuilt = true;
                missing = MissingPrefabs(typeIds);
            }
            for (int i = 0; i < missing.Count; i++)
            {
                result.problems.Add("no prefab for " + missing[i] + " at " + ModelPipeline.PrefabPath(missing[i]));
            }

            Rts.Sim.UnitTypeDef[] types = Rts.Data.MatchDataModule.MATCH_UNIT_TYPES;
            result.matchTypes = types.Length;
            result.prefabs = 0;
            for (int i = 0; i < types.Length; i++)
            {
                if (AssetDatabase.LoadAssetAtPath<GameObject>(ModelPipeline.PrefabPath(types[i].id)) != null) result.prefabs += 1;
            }
        }

        /// The match scene: one object that carries MatchBoot, off, the MatchSetupScreen that turns it on with the
        /// chosen settings, and the GameShell (GameFlow.MakeMatch). The menu scene: one MainMenu (GameFlow.MakeMenu).
        /// No camera and no light: MatchBoot makes them.
        private static void BuildScene(MatchAssetsResult result)
        {
            SaveNewScene(MatchResources.MATCH_SCENE, () => GameFlow.MakeMatch());
            SaveNewScene(MatchResources.MENU_SCENE, () => GameFlow.MakeMenu());
            result.scenePath = MatchResources.MATCH_SCENE;
        }

        private static void SaveNewScene(string path, Action fill)
        {
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            fill();
            if (!EditorSceneManager.SaveScene(scene, path, false))
            {
                throw new InvalidOperationException("MatchAssets: the scene could not be saved to " + path + ".");
            }
        }

        /// The match scene first, then every other scene of the old list in its old order.
        private static void BuildList(MatchAssetsResult result)
        {
            List<EditorBuildSettingsScene> list = new List<EditorBuildSettingsScene>();
            list.Add(new EditorBuildSettingsScene(MatchResources.MATCH_SCENE, true));
            // The menu second: the editor's play mode loads it by path. The standalone build puts it first (LivePlay).
            list.Add(new EditorBuildSettingsScene(MatchResources.MENU_SCENE, true));
            EditorBuildSettingsScene[] old = EditorBuildSettings.scenes;
            for (int i = 0; i < old.Length; i++)
            {
                if (old[i] != null && old[i].path != MatchResources.MATCH_SCENE && old[i].path != MatchResources.MENU_SCENE) list.Add(old[i]);
            }
            EditorBuildSettings.scenes = list.ToArray();

            EditorBuildSettingsScene[] after = EditorBuildSettings.scenes;
            result.buildScenes = new string[after.Length];
            for (int i = 0; i < after.Length; i++) result.buildScenes[i] = after[i] == null ? "" : after[i].path;
            if (result.buildScenes.Length == 0 || result.buildScenes[0] != MatchResources.MATCH_SCENE)
            {
                result.problems.Add("the first build scene is \"" + (result.buildScenes.Length == 0 ? "" : result.buildScenes[0]) + "\", not " + MatchResources.MATCH_SCENE);
            }
        }

        private static bool SomethingMissing()
        {
            for (int m = 0; m < Rts.Run.MatchMaterials.COUNT; m++)
            {
                if (AssetDatabase.LoadAssetAtPath<Material>(MatchResources.MaterialAssetPath(m)) == null) return true;
            }
            if (!File.Exists(Path.Combine(ProjectFolder(), MatchResources.MATCH_SCENE))) return true;
            if (!File.Exists(Path.Combine(ProjectFolder(), MatchResources.MENU_SCENE))) return true;
            if (DepositAssets.Missing()) return true;
            EditorBuildSettingsScene[] scenes = EditorBuildSettings.scenes;
            if (scenes.Length < 2 || scenes[0] == null || scenes[0].path != MatchResources.MATCH_SCENE
                || scenes[1] == null || scenes[1].path != MatchResources.MENU_SCENE) return true;
            return MissingPrefabs(ModelPipeline.TypesToBuild(ReadManifest())).Count > 0;
        }

        /// The types of the list whose prefab does not load.
        private static List<string> MissingPrefabs(List<string> typeIds)
        {
            List<string> missing = new List<string>();
            for (int i = 0; i < typeIds.Count; i++)
            {
                if (AssetDatabase.LoadAssetAtPath<GameObject>(ModelPipeline.PrefabPath(typeIds[i])) == null) missing.Add(typeIds[i]);
            }
            return missing;
        }

        /// The model lists, or null when they cannot be read: then only the match types are checked. The step
        /// models reports the fault of the lists; here it is a warning.
        private static ModelManifest ReadManifest()
        {
            try
            {
                return ModelPipeline.LoadManifest();
            }
            catch (Exception error)
            {
                Debug.LogWarning("MatchAssets: the model lists cannot be read (" + error.Message + "); only the prefabs of the match types are checked.");
                return null;
            }
        }

        /// The project folder: the parent of Assets.
        private static string ProjectFolder()
        {
            return Path.GetDirectoryName(Application.dataPath);
        }
    }
}
