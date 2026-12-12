// Sets the project up (docs/unity/unity-layer.md, section 5). Apply() can run again without harm:
// it creates only what is missing and changes only the settings that differ.
//
// Every setting goes through a documented editor API, with these exceptions:
// - The active input handling has no documented API in Unity 6.3. Apply() writes the serialized
//   field "activeInputHandler" of the player settings with SerializedObject. The field name and its
//   values (0 = Input Manager (Old), 1 = Input System Package (New), 2 = Both) come from the source
//   of the Input System package (Editor/Settings/EditorPlayerSettingHelpers.cs), not from the
//   scripting reference.
// - UNVERIFIED: the player settings object is loaded with AssetDatabase.LoadAllAssetsAtPath on
//   "ProjectSettings/ProjectSettings.asset". The page of LoadAllAssetsAtPath says that paths are
//   relative to the project folder, but it shows only paths under Assets/.
// - The URP asset needs renderer data with post-processing data. The function that finds the
//   default post-processing data is internal to URP, so Apply() loads the same asset by its path in
//   the package (UniversalRenderPipelineAsset.packagePath + "/Runtime/Data/PostProcessData.asset"),
//   as that function does in URP 17.3.
// - The renderer features (screen-space ambient occlusion, decals) keep their settings in internal fields. Apply()
//   writes them with SerializedObject by the field names of URP 17.3 (Runtime/RendererFeatures/
//   ScreenSpaceAmbientOcclusion.cs and DecalRendererFeature.cs), and appends each new feature's local file id to the
//   renderer's m_RendererFeatureMap, as the renderer's own inspector does.
// - No page says when the editor writes changed project settings to disk. Apply() marks the
//   settings objects dirty and calls AssetDatabase.SaveAssets() before it returns.
using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.Build;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Rts.Editor
{
    public static class ProjectSetup
    {
        public const string SettingsFolder = "Assets/Rts/Generated/Settings";
        public const string PipelineAssetPath = SettingsFolder + "/UniversalPipeline.asset";
        public const string RendererAssetPath = SettingsFolder + "/UniversalRenderer.asset";
        public const string CompanyName = "Rts";
        public const string ProductName = "Rts";

        /// The value of "activeInputHandler" for "Input System Package (New)".
        public const int InputSystemPackageOnly = 1;

        private const string PlayerSettingsPath = "ProjectSettings/ProjectSettings.asset";
        private const string ActiveInputHandlerField = "activeInputHandler";
        private const string PostProcessDataInPackage = "/Runtime/Data/PostProcessData.asset";

        /// Max Distance of the URP asset, in world units, measured from the camera. URP has no shadow distance per
        /// camera. 130 covers the whole picture up to a radius of about 65 (the watch view of the Unity build) and
        /// most of it at MatchCamera.MAX_RADIUS 95, where the farthest corners (about 194 units) lose their shadows.
        /// The old 200 spread one shadow map over the widest view and gave stair-stepped edges up close.
        public const float ShadowDistance = 130f;

        /// Cascade ends as shares of ShadowDistance: 13, 32.5 and 71.5 units. At the closest zoom (radius 18) the
        /// ground in view lies about 10 to 35 units from the camera, in the first two cascades.
        public static readonly Vector3 Cascade4Split = new Vector3(0.1f, 0.25f, 0.55f);

        /// 4x MSAA for the geometry edges, a 4096 main-light shadow map (2048 per cascade) and soft shadows at
        /// high quality (the serialized fields m_SoftShadowsSupported and m_SoftShadowQuality; their setters are internal).
        public const int MsaaSamples = 4;
        public const int MainLightShadowmapResolution = 4096;
        private const string SoftShadowsField = "m_SoftShadowsSupported";
        private const string SoftShadowQualityField = "m_SoftShadowQuality";
        private const string SoftShadowQualityHigh = "High";

        /// Ambient occlusion in world units (one tile is one unit): a radius about a quarter of a tank, laid over the
        /// finished opaque picture (AfterOpaque) so every shader gets it, from the depth buffer (the custom shaders
        /// have depth passes, not depth-normals passes). It also darkens the sunlight a little in creases.
        public const float AoRadius = 0.55f;
        public const float AoIntensity = 1.6f;
        public const float AoDirectLighting = 0.35f;
        public const float AoFalloff = 500f;
        /// Decals in screen space: drawn over the opaque picture, so they work on the custom ground shader.
        private const int DecalTechniqueScreenSpace = 2;
        public const float DecalDrawDistance = 600f;

        /// The browser build renders sun shadows with 4 cascades (src/render/scene.ts, SHADOW_CASCADES).
        public const int ShadowCascades = 4;

        [MenuItem("Rts/Set Up Project")]
        public static void Apply()
        {
            AssetFolders.Ensure(SettingsFolder);

            if (PlayerSettings.colorSpace != UnityEngine.ColorSpace.Linear)
            {
                PlayerSettings.colorSpace = UnityEngine.ColorSpace.Linear;
            }

            UniversalRenderPipelineAsset pipeline = EnsurePipelineAsset();
            if (GraphicsSettings.defaultRenderPipeline != pipeline)
            {
                GraphicsSettings.defaultRenderPipeline = pipeline;
            }
            // ForEach visits every quality level and restores the current level at the end.
            QualitySettings.ForEach(() =>
            {
                if (QualitySettings.renderPipeline != pipeline)
                {
                    QualitySettings.renderPipeline = pipeline;
                }
                // Anisotropic filtering on every texture: the ground and the models are seen at a slant.
                if (QualitySettings.anisotropicFiltering != AnisotropicFiltering.ForceEnable)
                {
                    QualitySettings.anisotropicFiltering = AnisotropicFiltering.ForceEnable;
                }
            });

            if (PlayerSettings.companyName != CompanyName)
            {
                PlayerSettings.companyName = CompanyName;
            }
            if (PlayerSettings.productName != ProductName)
            {
                PlayerSettings.productName = ProductName;
            }

            if (PlayerSettings.GetScriptingBackend(NamedBuildTarget.Standalone) != ScriptingImplementation.Mono2x)
            {
                PlayerSettings.SetScriptingBackend(NamedBuildTarget.Standalone, ScriptingImplementation.Mono2x);
            }

            PlayerSettings playerSettings = LoadPlayerSettings();
            using (SerializedObject serialized = new SerializedObject(playerSettings))
            {
                SerializedProperty handler = RequireInputHandlerField(serialized);
                if (handler.intValue != InputSystemPackageOnly)
                {
                    handler.intValue = InputSystemPackageOnly;
                    serialized.ApplyModifiedPropertiesWithoutUndo();
                }
            }

            EnsureRendererFeatures();

            EditorUtility.SetDirty(playerSettings);
            EditorUtility.SetDirty(GraphicsSettings.GetGraphicsSettings());
            EditorUtility.SetDirty(QualitySettings.GetQualitySettings());
            EditorUtility.SetDirty(pipeline);
            AssetDatabase.SaveAssets();

            ReimportModelsMadeWithoutPipeline();
            Check(pipeline);
        }

        /// glTFast picks its shaders from the render pipeline active at import time. A checkout opens before this
        /// step sets the pipeline (the committed settings name a pipeline asset that only exists once generated),
        /// so a model imported then keeps the built-in shaders ("glTF/..."), which URP draws magenta. Reimport those.
        private static void ReimportModelsMadeWithoutPipeline()
        {
            foreach (string guid in AssetDatabase.FindAssets("", new[] { ModelPipeline.MODELS_FOLDER }))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                if (!path.EndsWith(".glb", StringComparison.OrdinalIgnoreCase)) continue;
                foreach (UnityEngine.Object asset in AssetDatabase.LoadAllAssetsAtPath(path))
                {
                    Material material = asset as Material;
                    if (material == null || material.shader == null || !material.shader.name.StartsWith("glTF/", StringComparison.Ordinal)) continue;
                    Debug.Log("ProjectSetup: reimport " + path + " (material " + material.name + " has the built-in shader " + material.shader.name + ")");
                    AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceUpdate);
                    break;
                }
            }
        }

        /// The value of the serialized field "activeInputHandler" of the player settings.
        public static int ReadActiveInputHandler()
        {
            using (SerializedObject serialized = new SerializedObject(LoadPlayerSettings()))
            {
                return RequireInputHandlerField(serialized).intValue;
            }
        }

        /// The number of quality levels whose render pipeline asset is the given one.
        public static int CountQualityLevelsWith(RenderPipelineAsset pipeline)
        {
            int count = 0;
            for (int i = 0; i < QualitySettings.count; i++)
            {
                if (pipeline != null && QualitySettings.GetRenderPipelineAssetAt(i) == pipeline) count += 1;
            }
            return count;
        }

        private static UniversalRenderPipelineAsset EnsurePipelineAsset()
        {
            UniversalRenderPipelineAsset pipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(PipelineAssetPath);
            if (pipeline == null)
            {
                UniversalRendererData renderer = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(RendererAssetPath);
                if (renderer == null)
                {
                    string postProcessPath = UniversalRenderPipelineAsset.packagePath + PostProcessDataInPackage;
                    PostProcessData postProcess = AssetDatabase.LoadAssetAtPath<PostProcessData>(postProcessPath);
                    if (postProcess == null)
                    {
                        throw new InvalidOperationException("ProjectSetup: the default post-processing data of URP is missing at " + postProcessPath);
                    }
                    renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
                    renderer.postProcessData = postProcess;
                    AssetDatabase.CreateAsset(renderer, RendererAssetPath);
                }
                pipeline = UniversalRenderPipelineAsset.Create(renderer);
                AssetDatabase.CreateAsset(pipeline, PipelineAssetPath);
            }
            // The picture must have the size of its render target: render scale 1, and a filter that
            // does no upscaling of its own (FSR 1.0 and STP stay active at a scale of 1).
            if (pipeline.renderScale != 1f)
            {
                pipeline.renderScale = 1f;
            }
            if (pipeline.upscalingFilter != UpscalingFilterSelection.Linear)
            {
                pipeline.upscalingFilter = UpscalingFilterSelection.Linear;
            }
            if (pipeline.shadowDistance != ShadowDistance)
            {
                pipeline.shadowDistance = ShadowDistance;
            }
            if (pipeline.shadowCascadeCount != ShadowCascades)
            {
                pipeline.shadowCascadeCount = ShadowCascades;
            }
            if (pipeline.cascade4Split != Cascade4Split)
            {
                pipeline.cascade4Split = Cascade4Split;
            }
            if (pipeline.msaaSampleCount != MsaaSamples)
            {
                pipeline.msaaSampleCount = MsaaSamples;
            }
            if (pipeline.mainLightShadowmapResolution != MainLightShadowmapResolution)
            {
                pipeline.mainLightShadowmapResolution = MainLightShadowmapResolution;
            }
            using (SerializedObject serialized = new SerializedObject(pipeline))
            {
                SerializedProperty soft = serialized.FindProperty(SoftShadowsField);
                SerializedProperty quality = serialized.FindProperty(SoftShadowQualityField);
                if (soft == null || soft.propertyType != SerializedPropertyType.Boolean || quality == null || quality.propertyType != SerializedPropertyType.Enum)
                {
                    throw new InvalidOperationException("ProjectSetup: the URP asset has no fields " + SoftShadowsField + " and " + SoftShadowQualityField + "; turn soft shadows on by hand");
                }
                int high = Array.IndexOf(quality.enumNames, SoftShadowQualityHigh);
                if (high < 0) throw new InvalidOperationException("ProjectSetup: the soft shadow quality has no member " + SoftShadowQualityHigh);
                if (!soft.boolValue || quality.enumValueIndex != high)
                {
                    soft.boolValue = true;
                    quality.enumValueIndex = high;
                    serialized.ApplyModifiedPropertiesWithoutUndo();
                }
            }
            return pipeline;
        }

        private static void EnsureRendererFeatures()
        {
            UniversalRendererData renderer = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(RendererAssetPath);
            if (renderer == null) throw new InvalidOperationException("ProjectSetup: no renderer data at " + RendererAssetPath);
            ScreenSpaceAmbientOcclusion ao = Feature<ScreenSpaceAmbientOcclusion>(renderer, "Ambient Occlusion");
            using (SerializedObject serialized = new SerializedObject(ao))
            {
                Field(serialized, "m_Settings.AfterOpaque").boolValue = true;
                Field(serialized, "m_Settings.Source").enumValueIndex = 0;          // Depth
                Field(serialized, "m_Settings.NormalSamples").enumValueIndex = 1;   // Medium
                Field(serialized, "m_Settings.Samples").enumValueIndex = 1;         // Medium, 8 samples
                Field(serialized, "m_Settings.Downsample").boolValue = false;
                Field(serialized, "m_Settings.Radius").floatValue = AoRadius;
                Field(serialized, "m_Settings.Intensity").floatValue = AoIntensity;
                Field(serialized, "m_Settings.DirectLightingStrength").floatValue = AoDirectLighting;
                Field(serialized, "m_Settings.Falloff").floatValue = AoFalloff;
                serialized.ApplyModifiedPropertiesWithoutUndo();
            }
            DecalRendererFeature decals = Feature<DecalRendererFeature>(renderer, "Decals");
            using (SerializedObject serialized = new SerializedObject(decals))
            {
                Field(serialized, "m_Settings.technique").enumValueIndex = DecalTechniqueScreenSpace;
                Field(serialized, "m_Settings.maxDrawDistance").floatValue = DecalDrawDistance;
                serialized.ApplyModifiedPropertiesWithoutUndo();
            }
            renderer.SetDirty();
            EditorUtility.SetDirty(renderer);
        }

        /// The renderer's feature of type T, added as a sub-asset when it has none.
        private static T Feature<T>(UniversalRendererData renderer, string name) where T : ScriptableRendererFeature
        {
            foreach (ScriptableRendererFeature feature in renderer.rendererFeatures)
            {
                if (feature is T found) return found;
            }
            T made = ScriptableObject.CreateInstance<T>();
            made.name = name;
            AssetDatabase.AddObjectToAsset(made, renderer);
            renderer.rendererFeatures.Add(made);
            if (!AssetDatabase.TryGetGUIDAndLocalFileIdentifier(made, out string guid, out long localId))
            {
                throw new InvalidOperationException("ProjectSetup: the renderer feature " + name + " has no local file id");
            }
            using (SerializedObject serialized = new SerializedObject(renderer))
            {
                SerializedProperty map = Field(serialized, "m_RendererFeatureMap");
                map.arraySize = renderer.rendererFeatures.Count;
                map.GetArrayElementAtIndex(map.arraySize - 1).longValue = localId;
                serialized.ApplyModifiedPropertiesWithoutUndo();
            }
            return made;
        }

        private static SerializedProperty Field(SerializedObject serialized, string path)
        {
            SerializedProperty property = serialized.FindProperty(path);
            if (property == null) throw new InvalidOperationException("ProjectSetup: " + serialized.targetObject.GetType().Name + " has no field " + path + " (URP changed?)");
            return property;
        }

        private static PlayerSettings LoadPlayerSettings()
        {
            UnityEngine.Object[] objects = AssetDatabase.LoadAllAssetsAtPath(PlayerSettingsPath);
            foreach (UnityEngine.Object item in objects)
            {
                PlayerSettings settings = item as PlayerSettings;
                if (settings != null) return settings;
            }
            throw new InvalidOperationException("ProjectSetup: no player settings object in " + PlayerSettingsPath);
        }

        private static SerializedProperty RequireInputHandlerField(SerializedObject serialized)
        {
            SerializedProperty handler = serialized.FindProperty(ActiveInputHandlerField);
            if (handler == null)
            {
                throw new InvalidOperationException("ProjectSetup: the player settings have no field " + ActiveInputHandlerField + "; set Active Input Handling by hand in Project Settings > Player");
            }
            return handler;
        }

        /// Reads every setting back and throws when one of them is not what Apply() set.
        private static void Check(UniversalRenderPipelineAsset pipeline)
        {
            List<string> faults = new List<string>();
            if (PlayerSettings.colorSpace != UnityEngine.ColorSpace.Linear) faults.Add("colour space is " + PlayerSettings.colorSpace);
            if (GraphicsSettings.defaultRenderPipeline != pipeline) faults.Add("the default render pipeline is not " + PipelineAssetPath);
            int levels = CountQualityLevelsWith(pipeline);
            if (levels != QualitySettings.count) faults.Add(levels + " of " + QualitySettings.count + " quality levels use " + PipelineAssetPath);
            if (pipeline.shadowDistance != ShadowDistance) faults.Add("shadow distance is " + pipeline.shadowDistance);
            if (pipeline.shadowCascadeCount != ShadowCascades) faults.Add("shadow cascade count is " + pipeline.shadowCascadeCount);
            if (pipeline.cascade4Split != Cascade4Split) faults.Add("cascade splits are " + pipeline.cascade4Split);
            if (pipeline.msaaSampleCount != MsaaSamples) faults.Add("MSAA is " + pipeline.msaaSampleCount);
            if (pipeline.mainLightShadowmapResolution != MainLightShadowmapResolution) faults.Add("main light shadow map is " + pipeline.mainLightShadowmapResolution);
            if (!pipeline.supportsSoftShadows) faults.Add("soft shadows are off");
            UniversalRendererData renderer = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(RendererAssetPath);
            bool hasAo = false, hasDecals = false;
            if (renderer != null)
            {
                foreach (ScriptableRendererFeature feature in renderer.rendererFeatures)
                {
                    hasAo |= feature is ScreenSpaceAmbientOcclusion && feature.isActive;
                    hasDecals |= feature is DecalRendererFeature && feature.isActive;
                }
            }
            if (!hasAo) faults.Add("the renderer has no active ambient occlusion");
            if (!hasDecals) faults.Add("the renderer has no active decals");
            QualitySettings.ForEach(() =>
            {
                if (QualitySettings.anisotropicFiltering != AnisotropicFiltering.ForceEnable) faults.Add("quality level " + QualitySettings.names[QualitySettings.GetQualityLevel()] + " has anisotropic filtering " + QualitySettings.anisotropicFiltering);
            });
            if (PlayerSettings.companyName != CompanyName) faults.Add("company name is " + PlayerSettings.companyName);
            if (PlayerSettings.productName != ProductName) faults.Add("product name is " + PlayerSettings.productName);
            ScriptingImplementation backend = PlayerSettings.GetScriptingBackend(NamedBuildTarget.Standalone);
            if (backend != ScriptingImplementation.Mono2x) faults.Add("scripting back end is " + backend);
            int handler = ReadActiveInputHandler();
            if (handler != InputSystemPackageOnly) faults.Add(ActiveInputHandlerField + " is " + handler);
            if (faults.Count > 0)
            {
                throw new InvalidOperationException("ProjectSetup: " + string.Join("; ", faults));
            }
        }
    }
}
