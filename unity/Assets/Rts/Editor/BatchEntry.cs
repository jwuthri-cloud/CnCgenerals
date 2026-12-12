// The static methods that the test round starts with -executeMethod (docs/unity/unity-layer.md,
// sections 5, 6 and 7.5): Setup, Models, ModelRowShot and Match.
// Example: -batchmode -projectPath unity -executeMethod Rts.Editor.BatchEntry.Setup
//
// Each method catches every exception, writes Report/steps/<step>.json under the project folder, and
// ends the editor with EditorApplication.Exit: 0 when the step is ok, 1 when not. The manual
// (Command line arguments, -executeMethod) says the method must be static and its script must be in
// an Editor folder, and an uncaught exception makes Unity exit with code 1. The test round also passes
// -quit, but every path here calls Exit itself, so the exit code never depends on -quit.
using System;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace Rts.Editor
{
    public static class BatchEntry
    {
        public const string ShotFile = "model-row.png";
        public const string GridFile = "building-grid.png";
        public const int ShotWidth = 1920;
        public const int ShotHeight = 1080;

        /// Step "setup": ProjectSetup.Apply(), then the settings as they are after it.
        public static void Setup()
        {
            Run("setup", details =>
            {
                ProjectSetup.Apply();
                RenderPipelineAsset pipeline = GraphicsSettings.defaultRenderPipeline;
                details.AddText("colorSpace", PlayerSettings.colorSpace.ToString());
                details.AddText("defaultPipeline", pipeline == null ? "" : AssetDatabase.GetAssetPath(pipeline));
                details.AddNumber("qualityLevels", QualitySettings.count);
                details.AddNumber("qualityLevelsWithPipeline", ProjectSetup.CountQualityLevelsWith(pipeline));
                details.AddText("scriptingBackend", PlayerSettings.GetScriptingBackend(NamedBuildTarget.Standalone).ToString());
                details.AddText("companyName", PlayerSettings.companyName);
                details.AddText("productName", PlayerSettings.productName);
                details.AddNumber("activeInputHandler", ProjectSetup.ReadActiveInputHandler());
                return null;
            });
        }

        /// Step "models": ModelPipeline.BuildAll(), one entry per result in the array details.results.
        /// The test round (tools/unity/run.mjs, extractModelRows) reads the first array of the details
        /// whose items carry a typeId, so the entries must be an array, not an object keyed by type.
        public static void Models()
        {
            Run("models", details =>
            {
                var results = ModelPipeline.BuildAll();
                if (results == null) throw new InvalidOperationException("ModelPipeline.BuildAll returned null");
                int failed = 0;
                StringBuilder failedTypes = new StringBuilder();
                System.Collections.Generic.List<JsonObject> rows = new System.Collections.Generic.List<JsonObject>();
                foreach (var result in results)
                {
                    JsonObject entry = new JsonObject();
                    entry.AddText("typeId", result.typeId);
                    entry.AddText("modelId", result.modelId);
                    entry.AddText("prefabPath", result.prefabPath);
                    entry.AddBool("ok", result.ok);
                    entry.AddBool("placeholder", result.placeholder);
                    entry.AddText("error", result.error);
                    entry.AddNumber("triangles", result.triangles);
                    entry.AddNumber("sizeX", result.sizeX);
                    entry.AddNumber("sizeY", result.sizeY);
                    entry.AddNumber("sizeZ", result.sizeZ);
                    rows.Add(entry);
                    if (!result.ok)
                    {
                        failed += 1;
                        if (failedTypes.Length > 0) failedTypes.Append(", ");
                        failedTypes.Append(result.typeId == null ? "(no type)" : result.typeId);
                    }
                }
                details.AddArray("results", rows);
                if (failed > 0)
                {
                    return failed.ToString(CultureInfo.InvariantCulture) + " of " + results.Count.ToString(CultureInfo.InvariantCulture) + " models failed: " + failedTypes;
                }
                return null;
            });
        }

        /// Step "shot": builds the model row scene, opens it, and writes Report/model-row.png.
        public static void ModelRowShot()
        {
            Run("shot", details =>
            {
                string scenePath = SceneBuilder.BuildModelRow();
                details.AddText("scene", scenePath);
                Scene scene = EditorSceneManager.OpenScene(scenePath, OpenSceneMode.Single);
                Camera camera = null;
                foreach (GameObject root in scene.GetRootGameObjects())
                {
                    camera = root.GetComponentInChildren<Camera>(true);
                    if (camera != null) break;
                }
                if (camera == null) throw new InvalidOperationException("The scene " + scenePath + " has no camera");
                details.AddText("camera", camera.name);

                string reportFolder = Path.Combine(ProjectFolder(), "Report");
                Directory.CreateDirectory(reportFolder);
                string pngPath = Path.Combine(reportFolder, ShotFile);
                if (File.Exists(pngPath)) File.Delete(pngPath);
                Shots.Capture(camera, ShotWidth, ShotHeight, pngPath);
                if (!File.Exists(pngPath)) throw new InvalidOperationException("Shots.Capture wrote no file Report/" + ShotFile);
                details.AddText("picture", "Report/" + ShotFile);
                details.AddNumber("width", ShotWidth);
                details.AddNumber("height", ShotHeight);
                details.AddNumber("bytes", new FileInfo(pngPath).Length);

                // Every Codex building of models.json in one picture, for review (not measured by the round).
                string gridPath = Path.Combine(reportFolder, GridFile);
                if (File.Exists(gridPath)) File.Delete(gridPath);
                details.AddNumber("gridBuildings", SceneBuilder.CaptureBuildingGrid(gridPath, ShotWidth, ShotHeight));
                details.AddText("gridPicture", "Report/" + GridFile);
                return null;
            });
        }

        /// Step "match": MatchAssets.Build(): the materials, the match scene, the build list and any missing
        /// prefab (docs/unity/unity-layer.md, section 7.5). Report/steps/match.json.
        public static void Match()
        {
            Run("match", details =>
            {
                MatchAssetsResult result = MatchAssets.Build();
                System.Collections.Generic.List<JsonObject> materials = new System.Collections.Generic.List<JsonObject>();
                // Build makes the materials in the order of the table of Rts.Run.MatchMaterials, so entry i is material i.
                for (int i = 0; i < result.materialNames.Count; i++)
                {
                    JsonObject material = new JsonObject();
                    material.AddText("name", result.materialNames[i]);
                    material.AddText("shader", Rts.Run.MatchMaterials.SHADERS[i]);
                    material.AddText("path", result.materialPaths[i]);
                    material.AddNumber("renderQueue", result.renderQueues[i]);
                    materials.Add(material);
                }
                details.AddArray("materials", materials);
                details.AddText("scene", result.scenePath);
                details.AddText("firstBuildScene", result.buildScenes.Length > 0 ? result.buildScenes[0] : "");
                details.AddNumber("matchTypes", result.matchTypes);
                details.AddNumber("prefabs", result.prefabs);
                details.AddBool("modelsRebuilt", result.modelsRebuilt);
                if (result.problems.Count == 0) return null;
                return string.Join("; ", result.problems.ToArray());
            });
        }

        /// The body fills the details and returns null when the step is ok, or the reason when not.
        private delegate string StepBody(JsonObject details);

        private static void Run(string step, StepBody body)
        {
            System.Diagnostics.Stopwatch watch = System.Diagnostics.Stopwatch.StartNew();
            JsonObject details = new JsonObject();
            bool ok;
            string error;
            try
            {
                error = body(details);
                ok = error == null;
            }
            catch (Exception exception)
            {
                Debug.LogException(exception);
                ok = false;
                error = Describe(exception);
            }
            watch.Stop();

            int exitCode = ok ? 0 : 1;
            try
            {
                WriteStep(step, ok, watch.Elapsed.TotalSeconds, error == null ? "" : error, details);
            }
            catch (Exception exception)
            {
                Debug.LogException(exception);
                exitCode = 1;
            }
            Debug.Log("BatchEntry " + step + ": " + (ok ? "ok" : "failed") + ", exit code " + exitCode.ToString(CultureInfo.InvariantCulture));
            EditorApplication.Exit(exitCode);
        }

        /// The type and message of an exception and of its inner exceptions. The full exception with
        /// its stack goes to the editor log.
        private static string Describe(Exception exception)
        {
            StringBuilder text = new StringBuilder();
            for (Exception current = exception; current != null; current = current.InnerException)
            {
                if (text.Length > 0) text.Append(" <- ");
                text.Append(current.GetType().Name).Append(": ").Append(current.Message);
            }
            return text.ToString();
        }

        private static void WriteStep(string step, bool ok, double seconds, string error, JsonObject details)
        {
            StringBuilder json = new StringBuilder();
            json.Append("{\"step\": ").Append(JsonObject.Text(step));
            json.Append(", \"ok\": ").Append(ok ? "true" : "false");
            json.Append(", \"seconds\": ").Append(JsonObject.Number(seconds));
            json.Append(", \"error\": ").Append(JsonObject.Text(error));
            json.Append(", \"details\": ").Append(details.ToJson());
            json.Append("}\n");

            string folder = Path.Combine(Path.Combine(ProjectFolder(), "Report"), "steps");
            Directory.CreateDirectory(folder);
            File.WriteAllText(Path.Combine(folder, step + ".json"), json.ToString(), new UTF8Encoding(false));
        }

        /// The project folder: the parent of Assets.
        private static string ProjectFolder()
        {
            return Path.GetDirectoryName(Application.dataPath);
        }

        /// A JSON object built as text, with its members in the order in which they were added.
        private sealed class JsonObject
        {
            private readonly StringBuilder members = new StringBuilder();
            private readonly System.Collections.Generic.HashSet<string> keys = new System.Collections.Generic.HashSet<string>();

            public void AddText(string key, string value)
            {
                AddRaw(key, Text(value));
            }

            public void AddBool(string key, bool value)
            {
                AddRaw(key, value ? "true" : "false");
            }

            public void AddNumber(string key, double value)
            {
                AddRaw(key, Number(value));
            }

            public void AddArray(string key, System.Collections.Generic.List<JsonObject> items)
            {
                StringBuilder array = new StringBuilder("[");
                for (int i = 0; i < items.Count; i++)
                {
                    if (i > 0) array.Append(", ");
                    array.Append(items[i].ToJson());
                }
                array.Append(']');
                AddRaw(key, array.ToString());
            }

            public string ToJson()
            {
                return "{" + members + "}";
            }

            private void AddRaw(string key, string json)
            {
                if (!keys.Add(key)) throw new InvalidOperationException("JsonObject: the key " + key + " is there twice");
                if (members.Length > 0) members.Append(", ");
                members.Append(Text(key)).Append(": ").Append(json);
            }

            /// A JSON string. A null text gives "".
            public static string Text(string value)
            {
                if (value == null) return "\"\"";
                StringBuilder text = new StringBuilder(value.Length + 2);
                text.Append('"');
                foreach (char c in value)
                {
                    switch (c)
                    {
                        case '"': text.Append("\\\""); break;
                        case '\\': text.Append("\\\\"); break;
                        case '\n': text.Append("\\n"); break;
                        case '\r': text.Append("\\r"); break;
                        case '\t': text.Append("\\t"); break;
                        case '\b': text.Append("\\b"); break;
                        case '\f': text.Append("\\f"); break;
                        default:
                            if (c < ' ' || c == '\u2028' || c == '\u2029')
                            {
                                text.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
                            }
                            else
                            {
                                text.Append(c);
                            }
                            break;
                    }
                }
                text.Append('"');
                return text.ToString();
            }

            /// A JSON number with at most 6 decimals. NaN and the infinities give null.
            public static string Number(double value)
            {
                if (double.IsNaN(value) || double.IsInfinity(value)) return "null";
                return value.ToString("0.######", CultureInfo.InvariantCulture);
            }
        }
    }
}
