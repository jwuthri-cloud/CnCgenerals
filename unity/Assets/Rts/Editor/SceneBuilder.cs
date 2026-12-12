// Builds the model row scene: flat ground, one sun with soft shadows, one instance of the prefab
// of every type of units.json in a row along x, and a camera that sees the whole row
// (docs/unity/unity-layer.md, section 5; docs/spike/engine-trial-spec.md, appendix A).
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
    public static class SceneBuilder
    {
        public const string SCENE_FOLDER = "Assets/Rts/Generated/Scenes";
        public const string SCENE_PATH = SCENE_FOLDER + "/ModelRow.unity";
        public const string GROUND_MATERIAL_PATH = SCENE_FOLDER + "/ModelRowGround.mat";
        /// The materials in army colour of the units of the row (see KeepTeamColor).
        public const string TEAM_MATERIAL_FOLDER = SCENE_FOLDER + "/ModelRowMaterials";

        /// The list of types, relative to the Assets folder (section 4).
        private const string UNITS_JSON = "Rts/Models/units.json";

        /// The lit shader of the Universal Render Pipeline (its Lit.shader starts with this name).
        private const string LIT_SHADER = "Universal Render Pipeline/Lit";

        /// Distance between two units of the row, in tiles.
        private const float SPACING = 5f;

        /// Camera of appendix A.1: vertical field of view 0.8 rad, near 1, far 800.
        private const float FIELD_OF_VIEW = 45.84f;
        private const float NEAR = 1f;
        private const float FAR = 800f;
        private const float EYE_UP = 0.7660f; // eye = target + (0, 0.7660 r, -0.6428 r)
        private const float EYE_BACK = 0.6428f;

        /// The picture of the test round is 16:9.
        private const float ASPECT = 16f / 9f;

        /// The smallest radius of the game's camera (appendix A.1).
        private const float MIN_RADIUS = 18f;

        /// Room for the largest models of table A.2: half the longest side (3.4 / 2) plus air,
        /// the tallest height and half the widest width.
        private const float END_MARGIN = 2.5f;
        private const float MAX_HEIGHT = 3.3f;
        private const float MAX_HALF_WIDTH = 1.3f;

        /// The ground is a square of this many tiles, centred on the camera target.
        private const float GROUND_SIZE = 200f;

        /// A plane primitive is a square of 10 units.
        private const float PLANE_SIZE = 10f;

        /// Look values of appendix A.5.
        private static readonly Color BACKGROUND = new Color(0.55f, 0.66f, 0.78f);
        private static readonly Color GRASS = new Color(0.4f, 0.55f, 0.25f);
        private static readonly Color SUN_COLOR = new Color(1f, 0.9f, 0.74f);
        private const float SUN_INTENSITY = 1.3f;
        private const float SHADOW_STRENGTH = 0.7f; // a surface in shadow keeps 30% of the sun
        private static readonly Vector3 SUN_DIRECTION = new Vector3(0.5f, -0.65f, 0.55f);
        /// Light from the sky of appendix A.5: intensity 0.6, sky colour from above, ground colour from below.
        /// The colour from the side is the mean of the two, as in a sky light that blends them by the normal.
        private const float SKY_INTENSITY = 0.6f;
        private static readonly Color SKY_COLOR = new Color(0.62f, 0.72f, 0.9f);
        private static readonly Color SKY_GROUND_COLOR = new Color(0.3f, 0.28f, 0.26f);

        /// Army colours #2f6fe4 and #d8433a (section 5).
        private static readonly Color[] ARMY_COLORS =
        {
            new Color(0x2f / 255f, 0x6f / 255f, 0xe4 / 255f),
            new Color(0xd8 / 255f, 0x43 / 255f, 0x3a / 255f),
        };

        [MenuItem("Rts/Scenes/Build model row")]
        private static void BuildModelRowMenu()
        {
            // BuildModelRow replaces the open scenes. From the menu, ask first about unsaved changes.
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            string path = BuildModelRow();
            Debug.Log("SceneBuilder: saved " + path);
        }

        /// Makes and saves the model row scene, and returns its path.
        public static string BuildModelRow()
        {
            if (UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline == null)
            {
                throw new InvalidOperationException("SceneBuilder: the built-in render pipeline is active. Run ProjectSetup.Apply() first.");
            }
            Shader lit = Shader.Find(LIT_SHADER);
            if (lit == null)
            {
                throw new InvalidOperationException("SceneBuilder: the shader \"" + LIT_SHADER + "\" was not found. Is the package com.unity.render-pipelines.universal installed?");
            }

            List<string> typeIds = ReadTypeIds();
            List<GameObject> prefabs = LoadPrefabs(typeIds);

            AssetFolders.Ensure(SCENE_FOLDER);
            AssetFolders.Ensure(TEAM_MATERIAL_FOLDER);
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            float rowLength = SPACING * (typeIds.Count - 1);
            Vector3 target = new Vector3(rowLength / 2f, 0f, 0f);

            MakeGround(GROUND_MATERIAL_PATH, lit, target);
            MakeSun();
            MakeSkyLight();
            for (int i = 0; i < typeIds.Count; i++)
            {
                PlaceUnit(prefabs[i], typeIds[i], scene, new Vector3(SPACING * i, 0f, 0f), ARMY_COLORS[i % ARMY_COLORS.Length]);
            }
            MakeCamera(target, RowRadius(rowLength));

            if (!EditorSceneManager.SaveScene(scene, SCENE_PATH, false))
            {
                throw new InvalidOperationException("SceneBuilder: the scene could not be saved to " + SCENE_PATH);
            }
            return SCENE_PATH;
        }

        /// The factions of the building grid, one row each, from the back of the picture to the front. A model is in a
        /// faction's row when its id starts with the prefix (the USA HQ is "hq-codex") and it has a node "Scaffold".
        private static readonly string[] GRID_FACTIONS = { "usa-", "china-", "soviet-", "iraq-" };
        private const float GRID_SPACING = 5.5f;

        /// Draws every building of models.json (a model with a "Scaffold" node) in a grid, one faction per row with
        /// its HQ first, at the camera angle and light of the model row, into a PNG. The materials are those of the files:
        /// the game's grime look (LookModels) draws magenta in this editor capture. The scene is not saved.
        /// Returns the number of buildings drawn.
        public static int CaptureBuildingGrid(string pngPath, int width, int height)
        {
            Shader lit = Shader.Find(LIT_SHADER);
            if (lit == null) throw new InvalidOperationException("SceneBuilder: the shader \"" + LIT_SHADER + "\" was not found.");
            ModelManifest manifest = ModelPipeline.LoadManifest();
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            int columns = 0;
            int drawn = 0;
            for (int row = 0; row < GRID_FACTIONS.Length; row++)
            {
                List<GameObject> buildings = new List<GameObject>();
                foreach (ModelEntry entry in manifest.models)
                {
                    bool hq = entry.id == GRID_FACTIONS[row] + "hq-codex" || (row == 0 && entry.id == "hq-codex");
                    if (!hq && !entry.id.StartsWith(GRID_FACTIONS[row], StringComparison.Ordinal)) continue;
                    GameObject building = ModelPipeline.BuildFitted(entry);
                    if (building.GetComponent<UnitVisual>().scaffold == null) { UnityEngine.Object.DestroyImmediate(building); continue; }
                    if (hq) buildings.Insert(0, building); else buildings.Add(building);
                }
                for (int i = 0; i < buildings.Count; i++)
                {
                    buildings[i].transform.position = new Vector3(GRID_SPACING * i, 0f, GRID_SPACING * (GRID_FACTIONS.Length - 1 - row));
                    buildings[i].GetComponent<UnitVisual>().SetTeamColor(ARMY_COLORS[0]);
                }
                columns = Math.Max(columns, buildings.Count);
                drawn += buildings.Count;
            }
            Vector3 target = new Vector3(GRID_SPACING * (columns - 1) / 2f, 0f, GRID_SPACING * (GRID_FACTIONS.Length - 1) / 2f);
            MakeGround(null, lit, target);
            MakeSun();
            MakeSkyLight();
            // RowRadius fits one row; the front row of the grid is nearer the camera and wider, so step back.
            MakeCamera(target, RowRadius(GRID_SPACING * (columns - 1)) * 1.1f);
            Camera camera = Camera.main;
            if (camera == null) throw new InvalidOperationException("SceneBuilder: the building grid has no camera.");
            Shots.Capture(camera, width, height, pngPath);
            return drawn;
        }

        /// The keys of units.json, in the order of the file.
        private static List<string> ReadTypeIds()
        {
            string file = Path.Combine(Application.dataPath, UNITS_JSON);
            if (!File.Exists(file))
            {
                throw new FileNotFoundException("SceneBuilder: Assets/" + UNITS_JSON + " does not exist.");
            }
            Rts.Sim.JsonValue root;
            try
            {
                root = Rts.Sim.JsonValue.Parse(File.ReadAllText(file));
            }
            catch (Exception e)
            {
                throw new InvalidOperationException("SceneBuilder: Assets/" + UNITS_JSON + " is not valid JSON: " + e.Message, e);
            }
            Rts.Sim.JsonValue units = root.Get("units");
            if (units == null || units.kind != Rts.Sim.JsonKind.Object)
            {
                throw new InvalidOperationException("SceneBuilder: Assets/" + UNITS_JSON + " has no object \"units\".");
            }
            if (units.keys.Count == 0)
            {
                throw new InvalidOperationException("SceneBuilder: Assets/" + UNITS_JSON + " lists no type.");
            }
            return new List<string>(units.keys);
        }

        /// The prefab of each type. When one is missing, the model pipeline runs once.
        private static List<GameObject> LoadPrefabs(List<string> typeIds)
        {
            List<GameObject> prefabs = LoadExisting(typeIds);
            bool missing = false;
            foreach (GameObject prefab in prefabs)
            {
                if (prefab == null) missing = true;
            }
            if (!missing) return prefabs;

            var results = ModelPipeline.BuildAll();
            prefabs = LoadExisting(typeIds);
            for (int i = 0; i < typeIds.Count; i++)
            {
                if (prefabs[i] != null) continue;
                string reason = "no build result";
                foreach (var result in results)
                {
                    if (result.typeId == typeIds[i])
                    {
                        reason = string.IsNullOrEmpty(result.error) ? "no error was given" : result.error;
                        break;
                    }
                }
                throw new InvalidOperationException("SceneBuilder: no prefab for the type " + typeIds[i] + " at " + ModelPipeline.PrefabPath(typeIds[i]) + " after ModelPipeline.BuildAll() (" + reason + ").");
            }
            return prefabs;
        }

        private static List<GameObject> LoadExisting(List<string> typeIds)
        {
            List<GameObject> prefabs = new List<GameObject>(typeIds.Count);
            foreach (string typeId in typeIds)
            {
                prefabs.Add(AssetDatabase.LoadAssetAtPath<GameObject>(ModelPipeline.PrefabPath(typeId)));
            }
            return prefabs;
        }

        /// materialPath: where to save the ground material; null keeps it in memory.
        private static void MakeGround(string materialPath, Shader lit, Vector3 centre)
        {
            Material material = new Material(lit);
            material.name = "ModelRowGround";
            material.SetColor("_BaseColor", GRASS);
            material.SetFloat("_Smoothness", 0.1f); // a weak highlight, as in appendix A.5
            if (materialPath != null) AssetDatabase.CreateAsset(material, materialPath);

            GameObject ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
            ground.name = "Ground";
            ground.transform.position = centre;
            ground.transform.localScale = new Vector3(GROUND_SIZE / PLANE_SIZE, 1f, GROUND_SIZE / PLANE_SIZE);
            ground.GetComponent<Renderer>().sharedMaterial = material;
        }

        /// A directional light shines along its forward axis; turn it to the direction of appendix A.5.
        private static void MakeSun()
        {
            GameObject sunObject = new GameObject("Sun");
            sunObject.transform.rotation = Quaternion.LookRotation(SUN_DIRECTION.normalized, Vector3.up);
            Light sun = sunObject.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = SUN_COLOR;
            sun.intensity = SUN_INTENSITY;
            sun.shadows = LightShadows.Soft;
            sun.shadowStrength = SHADOW_STRENGTH;
        }

        /// The light from the sky, as the scene's ambient light in three colours (it is saved with the scene).
        private static void MakeSkyLight()
        {
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = SKY_COLOR * SKY_INTENSITY;
            RenderSettings.ambientEquatorColor = (SKY_COLOR + SKY_GROUND_COLOR) * (0.5f * SKY_INTENSITY);
            RenderSettings.ambientGroundColor = SKY_GROUND_COLOR * SKY_INTENSITY;
        }

        /// One unit with facing 0. The prefab already turns the model so that its front is +x
        /// (section 4), so the instance keeps the identity rotation.
        private static void PlaceUnit(GameObject prefab, string typeId, Scene scene, Vector3 position, Color armyColor)
        {
            GameObject unit = PrefabUtility.InstantiatePrefab(prefab, scene) as GameObject;
            if (unit == null)
            {
                throw new InvalidOperationException("SceneBuilder: the prefab of " + typeId + " could not be instantiated.");
            }
            UnitVisual visual = unit.GetComponent<UnitVisual>();
            if (visual == null)
            {
                throw new InvalidOperationException("SceneBuilder: the prefab of " + typeId + " has no UnitVisual on its root.");
            }
            visual.SetTeamColor(armyColor);
            KeepTeamColor(visual, typeId, armyColor);
            // A soldier stands in the first frame of its idle clip. The clip goes first, so that
            // a curve on the animated root cannot move the unit away from its place in the row.
            if (visual.idle != null)
            {
                visual.idle.SampleAnimation(AnimationRoot(unit, typeId), 0f);
            }
            unit.transform.position = position;
            unit.transform.rotation = Quaternion.identity;

            // Changes made by script to a prefab instance are lost on save unless they are recorded.
            foreach (Component component in unit.GetComponentsInChildren<Component>(true))
            {
                if (component != null) PrefabUtility.RecordPrefabInstancePropertyModifications(component);
            }
        }

        /// SetTeamColor gives the colour through a MaterialPropertyBlock. A renderer keeps no property
        /// block in the scene file, and BatchEntry.ModelRowShot opens the saved scene before it draws it.
        /// So each team slot that SetTeamColor coloured also gets its own material asset in the army
        /// colour. The property block stays; it holds the same colour.
        private static void KeepTeamColor(UnitVisual visual, string typeId, Color armyColor)
        {
            MaterialPropertyBlock block = new MaterialPropertyBlock();
            for (int i = 0; i < visual.teamRenderers.Length; i++)
            {
                Renderer renderer = visual.teamRenderers[i];
                int slot = visual.teamMaterialIndices[i];
                renderer.GetPropertyBlock(block, slot);
                // An empty block: SetTeamColor found no colour property on this material (it warned).
                if (block.isEmpty) continue;

                Material[] materials = renderer.sharedMaterials;
                Material copy = new Material(materials[slot]);
                Shader shader = copy.shader;
                bool coloured = false;
                for (int p = 0; p < shader.GetPropertyCount(); p++)
                {
                    if (shader.GetPropertyType(p) != UnityEngine.Rendering.ShaderPropertyType.Color) continue;
                    string property = shader.GetPropertyName(p);
                    if (!block.HasColor(property)) continue;
                    copy.SetColor(property, armyColor);
                    coloured = true;
                }
                if (!coloured)
                {
                    UnityEngine.Object.DestroyImmediate(copy);
                    continue;
                }
                copy.name = typeId + "-" + i;
                AssetDatabase.CreateAsset(copy, TEAM_MATERIAL_FOLDER + "/" + copy.name + ".mat");
                materials[slot] = copy;
                renderer.sharedMaterials = materials;
            }
        }

        /// The object that the clip's paths start from. ModelPipeline samples the clip on the model,
        /// the only child of the node "Fit" under the root, so the same object is used here.
        private static GameObject AnimationRoot(GameObject unit, string typeId)
        {
            Transform fit = unit.transform.Find(ModelPipeline.FIT_NODE);
            if (fit == null || fit.childCount == 0)
            {
                throw new InvalidOperationException("SceneBuilder: the prefab of " + typeId + " has an idle clip but no model under the node \"" + ModelPipeline.FIT_NODE + "\".");
            }
            return fit.GetChild(0).gameObject;
        }

        /// The radius that shows the whole row at 16:9. A point at the row's end lies on the
        /// camera's x axis at depth r; the tallest and widest parts of a model come nearer by
        /// their height times 0.7660 and their half width times 0.6428.
        private static float RowRadius(float rowLength)
        {
            double tanHalfHorizontal = Math.Tan(FIELD_OF_VIEW * Math.PI / 360.0) * ASPECT;
            double halfWidth = rowLength / 2.0 + END_MARGIN;
            double radius = (halfWidth / tanHalfHorizontal + EYE_UP * MAX_HEIGHT + EYE_BACK * MAX_HALF_WIDTH) * 1.05;
            return Math.Max(MIN_RADIUS, (float)radius);
        }

        private static void MakeCamera(Vector3 target, float radius)
        {
            GameObject cameraObject = new GameObject("Main Camera");
            cameraObject.tag = "MainCamera";
            Vector3 eye = target + new Vector3(0f, EYE_UP * radius, -EYE_BACK * radius);
            cameraObject.transform.position = eye;
            // Looks at the target: 50 degrees below the horizon, no turn about y.
            cameraObject.transform.rotation = Quaternion.LookRotation(target - eye, Vector3.up);

            Camera camera = cameraObject.AddComponent<Camera>();
            camera.orthographic = false;
            camera.fieldOfView = FIELD_OF_VIEW;
            camera.nearClipPlane = NEAR;
            camera.farClipPlane = FAR;
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = BACKGROUND;
            camera.allowDynamicResolution = false;
        }
    }
}
