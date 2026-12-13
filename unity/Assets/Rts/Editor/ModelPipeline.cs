// Makes one prefab per unit type from the model lists (docs/unity/unity-layer.md, sections 4, 5 and 7.5).
// The types are every type of the match data, then every other type of units.json (TypesToBuild).
// For a type with a model: load the model asset, make an instance, measure it, fit it by the rules of
// the browser build (docs/spike/engine-trial-spec.md, appendix A.3, with the importer's axis change of A.6),
// put it under a root with a UnitVisual, and save Assets/Rts/Generated/Resources/Rts/Prefabs/<typeId>.prefab,
// where the game loads it with Resources.Load.
// A model that fails gives a result with ok false and the error, and a placeholder prefab: a box of the type's size.
// A match type that units.json does not name gets the same box with ok true and a warning.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using Rts.Game;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace Rts.Editor
{
    /// What BuildAll did for one unit type. Sizes are those of the fitted model in tiles:
    /// sizeX the length along x (the front), sizeY the height, sizeZ the width along z.
    public sealed class ModelBuildResult
    {
        public string typeId;
        public string modelId; // null when the lists could not be read or units.json gives the type no model
        public string prefabPath;
        public bool ok;
        public string error = "";
        /// True when the prefab is a plain box: with ok false the model failed, with ok true units.json
        /// gives the type no model.
        public bool placeholder;
        public int triangles;
        public float sizeX;
        public float sizeY;
        public float sizeZ;
    }

    public static class ModelPipeline
    {
        public const string MODELS_FOLDER = "Assets/Rts/Models";
        /// Under a folder named Resources, so that the game finds Rts/Prefabs/<typeId> with Resources.Load.
        public const string PREFABS_FOLDER = MatchResources.PREFABS_FOLDER;
        /// The child of the prefab root that carries the fit (turn, scale, offset); the model instance is below it.
        public const string FIT_NODE = "Fit";
        /// The baked mesh of a skinned model must have a size near that of its original mesh (see MeasureSkinned).
        private const float MAX_BAKE_TO_ORIGINAL_RATIO = 4f;

        /// The results of the last BuildAll in this editor session, for the window; null before the first.
        public static List<ModelBuildResult> LastResults;

        [MenuItem("Rts/Models/Rebuild")]
        public static void RebuildFromMenu()
        {
            List<ModelBuildResult> results = BuildAll();
            int failed = 0;
            int boxes = 0;
            for (int i = 0; i < results.Count; i++)
            {
                if (!results[i].ok) failed += 1;
                else if (results[i].placeholder) boxes += 1;
            }
            string text = "Rts models: " + results.Count.ToString(CultureInfo.InvariantCulture) + " prefab(s) built, "
                + failed.ToString(CultureInfo.InvariantCulture) + " failed model(s) drawn as a box, "
                + boxes.ToString(CultureInfo.InvariantCulture) + " type(s) without a model drawn as a box";
            if (failed > 0 || boxes > 0) Debug.LogWarning(text);
            else Debug.Log(text);
        }

        public static string PrefabPath(string typeId)
        {
            return PREFABS_FOLDER + "/" + typeId + ".prefab";
        }

        /// The full path on disk of a file of the Models folder (Application.dataPath is the Assets folder).
        public static string ModelsFolderOnDisk(string file)
        {
            return Path.Combine(Path.Combine(Path.Combine(Application.dataPath, "Rts"), "Models"), file.Replace('/', Path.DirectorySeparatorChar));
        }

        /// Reads models.json and units.json. Throws a ManifestException or an IOException.
        public static ModelManifest LoadManifest()
        {
            string models = File.ReadAllText(ModelsFolderOnDisk(ModelManifest.MODELS_FILE));
            string units = File.ReadAllText(ModelsFolderOnDisk(ModelManifest.UNITS_FILE));
            return ModelManifest.Parse(models, units);
        }

        /// Writes both lists and tells the asset database about them.
        public static void SaveManifest(ModelManifest manifest)
        {
            // Check the text before it replaces a file: it must read back as the same lists.
            string models = manifest.ModelsJson();
            string units = manifest.UnitsJson();
            ModelManifest.Parse(models, units);
            File.WriteAllText(ModelsFolderOnDisk(ModelManifest.MODELS_FILE), models);
            File.WriteAllText(ModelsFolderOnDisk(ModelManifest.UNITS_FILE), units);
            AssetDatabase.ImportAsset(MODELS_FOLDER + "/" + ModelManifest.MODELS_FILE, ImportAssetOptions.ForceUpdate);
            AssetDatabase.ImportAsset(MODELS_FOLDER + "/" + ModelManifest.UNITS_FILE, ImportAssetOptions.ForceUpdate);
        }

        /// The types that get a prefab: every unit type of the match data in its order, then every type of
        /// units.json that is not a match type, in the order of the file. With no lists (null), the match types only.
        public static List<string> TypesToBuild(ModelManifest manifest)
        {
            List<string> typeIds = new List<string>();
            Rts.Sim.UnitTypeDef[] types = Rts.Data.MatchDataModule.MATCH_UNIT_TYPES;
            for (int i = 0; i < types.Length; i++) typeIds.Add(types[i].id);
            if (manifest != null)
            {
                for (int i = 0; i < manifest.typeIds.Count; i++)
                {
                    if (!typeIds.Contains(manifest.typeIds[i])) typeIds.Add(manifest.typeIds[i]);
                }
            }
            return typeIds;
        }

        /// Makes the prefab of every type of TypesToBuild. A type with a model in units.json gets that model
        /// (or a placeholder when it fails); a match type without one gets a plain box and a warning. When the
        /// lists cannot be read, every unit type of the match gets a placeholder that carries the error, so that
        /// the game still has a prefab for each type.
        public static List<ModelBuildResult> BuildAll()
        {
            AssetDatabase.Refresh(ImportAssetOptions.Default);
            AssetFolders.Ensure(PREFABS_FOLDER);
            List<ModelBuildResult> results = new List<ModelBuildResult>();
            ModelManifest manifest = null;
            string listError = null;
            try
            {
                manifest = LoadManifest();
            }
            catch (Exception error)
            {
                listError = "the model lists cannot be read: " + error.Message;
            }

            List<string> typeIds = TypesToBuild(manifest);
            for (int i = 0; i < typeIds.Count; i++)
            {
                string typeId = typeIds[i];
                if (manifest == null)
                {
                    results.Add(BuildPlaceholderOnly(typeId, null, listError));
                    continue;
                }
                string modelId = manifest.ModelOf(typeId);
                // BuildType(typeId, null) stays a fault; only here does a type without a model get a plain box.
                if (modelId == null) results.Add(BuildPlainBox(typeId));
                else results.Add(BuildType(typeId, manifest.Find(modelId)));
            }
            if (manifest != null) BuildPoints(manifest);
            LastResults = results;
            return results;
        }

        /// Where the capture point prefabs go: Resources/Rts/Points/<model id>, as PointViews loads them.
        public const string POINTS_FOLDER = "Assets/Rts/Generated/Resources/Rts/Points";

        /// One prefab per capture point model (PointViews.MODEL_IDS), fitted to its lengthTiles like a type. A model
        /// that is missing or fails is skipped with a warning: PointViews then draws its placeholder boxes.
        private static void BuildPoints(ModelManifest manifest)
        {
            AssetFolders.Ensure(POINTS_FOLDER);
            foreach (string modelId in PointViews.MODEL_IDS)
            {
                ModelEntry entry = manifest.Find(modelId);
                if (entry == null) { Debug.LogWarning("ModelPipeline: models.json has no point model \"" + modelId + "\"; the point stays boxes."); continue; }
                GameObject root = null;
                try
                {
                    root = BuildModel(modelId, entry, null, new ModelBuildResult());
                    bool success;
                    PrefabUtility.SaveAsPrefabAsset(root, POINTS_FOLDER + "/" + modelId + ".prefab", out success);
                    if (!success) throw new InvalidOperationException("Unity could not save the prefab (see the console)");
                }
                catch (Exception error)
                {
                    Debug.LogWarning("ModelPipeline: the point model \"" + modelId + "\" failed, so the point stays boxes: " + error.Message);
                }
                finally
                {
                    if (root != null) Object.DestroyImmediate(root, false);
                }
            }
        }

        /// Builds the prefab of one type from its entry. Never throws: a fault gives ok false and a placeholder.
        public static ModelBuildResult BuildType(string typeId, ModelEntry entry)
        {
            ModelBuildResult result = new ModelBuildResult { typeId = typeId, modelId = entry == null ? null : entry.id, prefabPath = PrefabPath(typeId) };
            GameObject root = null;
            try
            {
                if (entry == null) throw new InvalidOperationException("units.json gives this type no model");
                Rts.Sim.UnitTypeDef type = RequireType(typeId);
                root = BuildModel(typeId, entry, type, result);
                SavePrefab(root, result.prefabPath);
                result.ok = true;
                result.error = "";
            }
            catch (Exception error)
            {
                if (root != null) Object.DestroyImmediate(root, false);
                root = null;
                string message = (entry == null ? "" : "model \"" + entry.id + "\": ") + error.Message;
                return BuildPlaceholderOnly(typeId, result.modelId, message);
            }
            finally
            {
                if (root != null) Object.DestroyImmediate(root, false);
            }
            return result;
        }

        // ---- The model ----

        private static GameObject BuildModel(string typeId, ModelEntry entry, Rts.Sim.UnitTypeDef type, ModelBuildResult result)
        {
            string assetPath = MODELS_FOLDER + "/" + entry.file;
            if (!File.Exists(ModelsFolderOnDisk(entry.file))) throw new FileNotFoundException("the file " + assetPath + " is missing");
            bool animated = entry.idleClip != null || entry.walkClip != null || entry.fireClip != null;
            if (animated) UseLegacyClips(assetPath);

            GameObject asset = AssetDatabase.LoadMainAssetAtPath(assetPath) as GameObject;
            if (asset == null)
            {
                throw new InvalidOperationException("Unity did not import " + assetPath + " as a model (a .glb or .gltf file needs the package com.unity.cloud.gltfast)");
            }
            AnimationClip idle = FindClip(assetPath, entry.idleClip, "idle");
            AnimationClip walk = FindClip(assetPath, entry.walkClip, "walk");
            AnimationClip fire = FindClip(assetPath, entry.fireClip, "fire");

            // The root stays at the world origin with no turn and no scale, so world space is the space of the prefab.
            GameObject root = new GameObject(typeId);
            try
            {
                UnitVisual visual = root.AddComponent<UnitVisual>();
                GameObject fit = new GameObject(FIT_NODE);
                fit.transform.SetParent(root.transform, false);
                // The turn. The browser build maps a glTF point (x, y, z) to the game as
                //   game x = z cos a - x sin a, game z = z sin a + x cos a   (a = yawDegrees; appendix A.3).
                // The glTF importer of Unity gives the point (ux, uy, uz) = (-x, y, z) (appendix A.6), so
                //   game x = ux sin a + uz cos a, game z = -ux cos a + uz sin a.
                // Quaternion.Euler(0, t, 0) maps (ux, uz) to (ux cos t + uz sin t, -ux sin t + uz cos t): in Unity a
                // positive turn about y takes +z toward +x. The two agree when cos t = sin a and sin t = cos a, so
                // t = 90 - a degrees. Game x is Unity x and game z is Unity z (contract, section 5), so no mirror is
                // needed on top of the importer's. An .fbx file is taken to face +z after Unity's own import, as a
                // glTF file does after its importer, so the same turn applies.
                fit.transform.localRotation = Quaternion.Euler(0f, 90f - entry.yawDegrees, 0f);
                GameObject model = Object.Instantiate<GameObject>(asset, fit.transform, false);
                model.name = asset.name;

                // A model with clips is measured in the first frame of idle (the browser build does the same);
                // without idle it is measured in the pose of the file.
                if (idle != null) idle.SampleAnimation(AnimatedRoot(model, idle), 0f);
                // Before the measure: the hidden state nodes do not count in the size of the finished building.
                FindParts(model, visual);

                Vector3 min;
                Vector3 max;
                int triangles;
                Measure(model, out min, out max, out triangles);
                Vector3 size = max - min;
                float scale;
                if (entry.heightTiles > 0f)
                {
                    if (!(size.y > 0f)) throw new InvalidOperationException("the model has no height, so it cannot be scaled to " + Tiles(entry.heightTiles) + " tiles");
                    scale = entry.heightTiles / size.y;
                }
                else
                {
                    if (!(entry.lengthTiles > 0f) && type == null) throw new InvalidOperationException("the model has no lengthTiles or heightTiles and no type to take a size from");
                    float length = entry.lengthTiles > 0f ? entry.lengthTiles : TypeSide(type);
                    float side = Mathf.Max(size.x, size.z);
                    if (!(side > 0f)) throw new InvalidOperationException("the model has no horizontal extent, so it cannot be scaled to a length");
                    scale = length / side;
                }
                if (float.IsNaN(scale) || float.IsInfinity(scale)) throw new InvalidOperationException("the model's size is not a finite number");
                // One scale for all axes; the centre of the horizontal box on the origin; the lowest point at y = 0.
                // With a uniform scale s, the fit maps a measured point p to s p + offset, so the offset is -s times
                // the point of the box that must land on the origin.
                fit.transform.localScale = new Vector3(scale, scale, scale);
                fit.transform.localPosition = new Vector3(-scale * (min.x + max.x) * 0.5f, -scale * min.y, -scale * (min.z + max.z) * 0.5f);

                visual.typeId = typeId;
                visual.modelId = entry.id;
                visual.placeholder = false;
                visual.turret = entry.turret == null ? null : FindNode(model, entry.turret);
                FindTeamSlots(model, entry.teamMaterials, visual);
                visual.idle = idle;
                visual.walk = walk;
                visual.fire = fire;
                if (animated) visual.clipPlayer = ClipPlayer(model, ClipRoot(model, new AnimationClip[] { idle, walk, fire }));

                result.triangles = triangles;
                result.sizeX = size.x * scale;
                result.sizeY = size.y * scale;
                result.sizeZ = size.z * scale;
                return root;
            }
            catch
            {
                Object.DestroyImmediate(root, false);
                throw;
            }
        }

        /// Clips of the legacy animation system play with the Animation component, without more set-up
        /// (engine-trial-spec, appendix A.6). This sets the importer of the file to make them, and reimports it.
        private static void UseLegacyClips(string assetPath)
        {
            AssetImporter importer = AssetImporter.GetAtPath(assetPath);
            if (importer == null) throw new InvalidOperationException("Unity has no importer for " + assetPath);
            ModelImporter fbx = importer as ModelImporter;
            if (fbx != null)
            {
                if (fbx.animationType != ModelImporterAnimationType.Legacy)
                {
                    fbx.animationType = ModelImporterAnimationType.Legacy;
                    fbx.SaveAndReimport();
                }
            }
            else
            {
                // UNVERIFIED: the glTF importer of com.unity.cloud.gltfast (class GltfImporter) is internal and its manual
                // does not describe its settings, so they are reached through their serialized names: the field
                // importSettings and, inside it, animationMethod (enum GLTFast.AnimationMethod, member Legacy, which the
                // package's API page lists). The field names come from the package's source on GitHub, not from a manual.
                SerializedObject settings = new SerializedObject(importer);
                SerializedProperty method = settings.FindProperty("importSettings.animationMethod");
                if (method == null || method.propertyType != SerializedPropertyType.Enum)
                {
                    throw new InvalidOperationException("the importer of " + assetPath + " has no setting importSettings.animationMethod; set its animation method to Legacy by hand");
                }
                int legacy = Array.IndexOf(method.enumNames, "Legacy");
                if (legacy < 0) throw new InvalidOperationException("the importer of " + assetPath + " has no animation method named Legacy");
                if (method.enumValueIndex != legacy)
                {
                    method.enumValueIndex = legacy;
                    settings.ApplyModifiedPropertiesWithoutUndo();
                    // SaveAndReimport saves the settings only "if asset importer is dirty" (its page in 6000.3).
                    EditorUtility.SetDirty(importer);
                    importer.SaveAndReimport();
                }
            }
            if (AllClipsLegacy(assetPath)) return;
            // The setting can read Legacy while the last import used another method (for example when the importer
            // had no saved settings yet and used its own default). Save the settings as they are and import again.
            importer = AssetImporter.GetAtPath(assetPath);
            EditorUtility.SetDirty(importer);
            importer.SaveAndReimport();
            if (!AllClipsLegacy(assetPath))
            {
                throw new InvalidOperationException("the clips of " + assetPath + " are not legacy clips after a reimport; set the importer's animation method to Legacy by hand");
            }
        }

        /// True when every animation clip of the file is a clip of the legacy animation system (AnimationClip.legacy).
        private static bool AllClipsLegacy(string assetPath)
        {
            Object[] assets = AssetDatabase.LoadAllAssetsAtPath(assetPath);
            for (int i = 0; i < assets.Length; i++)
            {
                AnimationClip clip = assets[i] as AnimationClip;
                if (clip != null && !IsPreviewClip(clip) && !clip.legacy) return false;
            }
            return true;
        }

        /// UNVERIFIED: Unity's model importer also stores internal preview clips named "__preview__<take>" in an .fbx
        /// asset (seen in practice, not on a documentation page). They are not clips of the model and are skipped.
        private static bool IsPreviewClip(AnimationClip clip)
        {
            return clip.name.StartsWith("__preview__", StringComparison.Ordinal);
        }

        /// The object of the model that the paths of the clip are relative to: the model's root when the first animated
        /// path of the clip is found below it, else the first node below which it is found. AnimationClip.SampleAnimation
        /// needs that object; on another object it would change nothing, and the model would be measured in its bind pose.
        private static GameObject AnimatedRoot(GameObject model, AnimationClip clip)
        {
            EditorCurveBinding[] bindings = AnimationUtility.GetCurveBindings(clip);
            string path = null;
            for (int i = 0; i < bindings.Length; i++)
            {
                if (!string.IsNullOrEmpty(bindings[i].path))
                {
                    path = bindings[i].path;
                    break;
                }
            }
            if (path == null || model.transform.Find(path) != null) return model;
            Transform[] nodes = model.GetComponentsInChildren<Transform>(true);
            for (int i = 0; i < nodes.Length; i++)
            {
                if (nodes[i].Find(path) != null) return nodes[i].gameObject;
            }
            throw new InvalidOperationException("the clip \"" + clip.name + "\" animates the node \"" + path + "\", which is not in the model");
        }

        /// The one object that the paths of every clip of the model are relative to. One Animation component plays
        /// all the clips, so clips that animate from different objects are a fault of the model.
        private static GameObject ClipRoot(GameObject model, AnimationClip[] clips)
        {
            GameObject root = null;
            AnimationClip rootClip = null;
            for (int i = 0; i < clips.Length; i++)
            {
                if (clips[i] == null) continue;
                GameObject animated = AnimatedRoot(model, clips[i]);
                if (root == null)
                {
                    root = animated;
                    rootClip = clips[i];
                }
                else if (animated != root)
                {
                    throw new InvalidOperationException("the clip \"" + clips[i].name + "\" animates from the node \"" + animated.name
                        + "\" and the clip \"" + rootClip.name + "\" from the node \"" + root.name + "\"; one Animation component plays all clips, so they must animate from one node");
                }
            }
            if (root == null) throw new InvalidOperationException("the model has no clip to play");
            return root;
        }

        /// The Animation component that plays the clips (UnitVisual.clipPlayer): the one on the object that the
        /// paths of the clips are relative to, added there when the import made none. The game sets the time of
        /// the clips itself, so no Animation of the model plays on its own.
        private static Animation ClipPlayer(GameObject model, GameObject animatedRoot)
        {
            Animation player = animatedRoot.GetComponent<Animation>();
            if (player == null) player = animatedRoot.AddComponent<Animation>();
            Animation[] all = model.GetComponentsInChildren<Animation>(true);
            for (int i = 0; i < all.Length; i++) all[i].playAutomatically = false;
            return player;
        }

        /// The clip of the file with this exact name, or null when the entry names none.
        private static AnimationClip FindClip(string assetPath, string clipName, string role)
        {
            if (clipName == null) return null;
            List<string> names = new List<string>();
            Object[] assets = AssetDatabase.LoadAllAssetsAtPath(assetPath);
            for (int i = 0; i < assets.Length; i++)
            {
                AnimationClip clip = assets[i] as AnimationClip;
                if (clip == null || IsPreviewClip(clip)) continue;
                if (clip.name == clipName) return clip;
                names.Add(clip.name);
            }
            throw new InvalidOperationException("the " + role + " clip \"" + clipName + "\" is not in the file (clips: "
                + (names.Count == 0 ? "none" : string.Join(", ", names.ToArray())) + ")");
        }

        /// The bounds in world space of every vertex of the model, and its triangle count.
        /// A plain renderer is measured by the vertices of its mesh; a skinned one by a mesh baked in the current pose.
        private static void Measure(GameObject model, out Vector3 min, out Vector3 max, out int triangles)
        {
            min = new Vector3(float.PositiveInfinity, float.PositiveInfinity, float.PositiveInfinity);
            max = new Vector3(float.NegativeInfinity, float.NegativeInfinity, float.NegativeInfinity);
            triangles = 0;
            int vertices = 0;
            MeshRenderer[] plain = model.GetComponentsInChildren<MeshRenderer>(true);
            for (int i = 0; i < plain.Length; i++)
            {
                if (!plain[i].gameObject.activeInHierarchy) continue; // a hidden state node (FindParts)
                MeshFilter filter = plain[i].GetComponent<MeshFilter>();
                if (filter == null || filter.sharedMesh == null) continue;
                Matrix4x4 toWorld = plain[i].transform.localToWorldMatrix;
                Vector3[] points = filter.sharedMesh.vertices;
                for (int k = 0; k < points.Length; k++) Grow(toWorld.MultiplyPoint3x4(points[k]), ref min, ref max);
                vertices += points.Length;
                triangles += TriangleCount(filter.sharedMesh);
            }
            SkinnedMeshRenderer[] skinned = model.GetComponentsInChildren<SkinnedMeshRenderer>(true);
            for (int i = 0; i < skinned.Length; i++)
            {
                if (skinned[i].sharedMesh == null) continue;
                vertices += MeasureSkinned(skinned[i], ref min, ref max);
                triangles += TriangleCount(skinned[i].sharedMesh);
            }
            if (vertices == 0) throw new InvalidOperationException("the model has no mesh to measure");
        }

        /// Bakes the mesh in its current pose and adds its points in world space. Unity's page of
        /// SkinnedMeshRenderer.BakeMesh (6000.3) says: "The vertices are relative to the SkinnedMeshRenderer Transform
        /// component", the bake always compensates for the position and rotation of that transform, and with useScale
        /// true it also compensates for its scale, so "the baked Mesh is the same size as the original". So the full
        /// localToWorldMatrix of the renderer (with its scale) takes the baked points to world space.
        /// As a guard against a wrong reading of that page, the baked box (before that matrix) must have a size near
        /// that of the box of the original mesh: a pose moves the limbs, it does not change the size several times.
        private static int MeasureSkinned(SkinnedMeshRenderer renderer, ref Vector3 min, ref Vector3 max)
        {
            Mesh baked = new Mesh();
            try
            {
                renderer.BakeMesh(baked, true);
                Matrix4x4 toWorld = renderer.transform.localToWorldMatrix;
                Vector3[] points = baked.vertices;
                if (points.Length == 0) return 0;
                Vector3 localMin = new Vector3(float.PositiveInfinity, float.PositiveInfinity, float.PositiveInfinity);
                Vector3 localMax = new Vector3(float.NegativeInfinity, float.NegativeInfinity, float.NegativeInfinity);
                for (int k = 0; k < points.Length; k++)
                {
                    Grow(points[k], ref localMin, ref localMax);
                    Grow(toWorld.MultiplyPoint3x4(points[k]), ref min, ref max);
                }
                CheckAgainstOriginal(renderer, (localMax - localMin).magnitude);
                return points.Length;
            }
            finally
            {
                Object.DestroyImmediate(baked, false);
            }
        }

        private static void CheckAgainstOriginal(SkinnedMeshRenderer renderer, float bakedSize)
        {
            float originalSize = renderer.sharedMesh.bounds.size.magnitude;
            if (!(originalSize > 1e-6f)) return;
            float ratio = bakedSize / originalSize;
            if (ratio > MAX_BAKE_TO_ORIGINAL_RATIO || ratio < 1f / MAX_BAKE_TO_ORIGINAL_RATIO)
            {
                throw new InvalidOperationException("the baked mesh of " + renderer.name + " is " + ratio.ToString("0.###", CultureInfo.InvariantCulture)
                    + " times the size of its original mesh; the space of SkinnedMeshRenderer.BakeMesh is not the one this script expects");
            }
        }

        private static int TriangleCount(Mesh mesh)
        {
            long indices = 0;
            for (int s = 0; s < mesh.subMeshCount; s++)
            {
                if (mesh.GetTopology(s) == MeshTopology.Triangles) indices += mesh.GetIndexCount(s);
            }
            return (int)(indices / 3);
        }

        private static void Grow(Vector3 point, ref Vector3 min, ref Vector3 max)
        {
            min = Vector3.Min(min, point);
            max = Vector3.Max(max, point);
        }

        /// The building parts, generic by node name (the NOTES of the Codex buildings, docs/art): "Scaffold" and "Rubble"
        /// are state nodes, hidden in the prefab; "Radar" and "Dish" turn slowly about the up axis; each fan or wheel
        /// ("Fan", "Fan1", "Fan_1", "Wheel_1", or any piece under a node "Fans" or "Wheels") turns about its thinnest side.
        /// ponytail: Crane stays still; the Gun under a defence's Turret does not elevate.
        /// The aircraft parts (the NOTES of docs/art/codex-aircraft): "Rotor" and each "Prop1".."Prop4" turn fast about
        /// the up axis, "TailRotor" about the side axis; "Gear" shows only on the ground. An air building's "Pad1".."PadN"
        /// are the slots its jets park on.
        private static void FindParts(GameObject model, UnitVisual visual)
        {
            List<Transform> spinners = new List<Transform>();
            List<Vector3> axes = new List<Vector3>();
            List<float> speeds = new List<float>();
            SortedDictionary<int, Transform> pads = new SortedDictionary<int, Transform>();
            foreach (Transform node in model.GetComponentsInChildren<Transform>(true))
            {
                string n = node.name;
                string parent = node.parent == null ? "" : node.parent.name;
                if (n == "Rotor" || IsPiece(n, "Prop") && n != "Props")
                {
                    spinners.Add(node);
                    axes.Add(node.InverseTransformDirection(Vector3.up).normalized);
                    speeds.Add(n == "Rotor" ? 1080f : 1440f);
                }
                else if (n == "TailRotor")
                {
                    // The fit turns the model's front to +x, so the side axis is z.
                    spinners.Add(node);
                    axes.Add(node.InverseTransformDirection(Vector3.forward).normalized);
                    speeds.Add(1620f);
                }
                else if (n == "Gear") visual.gear = node.gameObject;
                else if (n.StartsWith("Pad", StringComparison.Ordinal) && int.TryParse(n.Substring(3), out int padNumber)) pads[padNumber] = node;
                else if (n == "Scaffold") { visual.scaffold = node.gameObject; node.gameObject.SetActive(false); }
                else if (n == "Rubble") { visual.rubble = node.gameObject; node.gameObject.SetActive(false); }
                else if (n == "Radar" || n == "Dish")
                {
                    spinners.Add(node);
                    axes.Add(node.InverseTransformDirection(Vector3.up).normalized);
                    speeds.Add(n == "Radar" ? 40f : 15f);
                }
                else if (IsPiece(n, "Fan") || IsPiece(n, "Wheel") || parent == "Fans" || parent == "Wheels")
                {
                    spinners.Add(node);
                    axes.Add(ThinAxis(node));
                    speeds.Add(n.StartsWith("Wheel") || parent == "Wheels" ? 30f : 120f);
                }
            }
            visual.spinners = spinners.ToArray();
            visual.spinAxes = axes.ToArray();
            visual.spinDegrees = speeds.ToArray();
            visual.pads = new Transform[pads.Count];
            pads.Values.CopyTo(visual.pads, 0);
        }

        /// "Fan", "Fan1", "Fan_1", but not the group "Fans".
        private static bool IsPiece(string name, string stem)
        {
            if (!name.StartsWith(stem, StringComparison.Ordinal)) return false;
            if (name.Length == stem.Length) return true;
            char next = name[stem.Length];
            return next == '_' || char.IsDigit(next);
        }

        /// The axis of the node's own mesh box with the smallest size (a fan or a wheel is a flat disc); up without a mesh.
        private static Vector3 ThinAxis(Transform node)
        {
            MeshFilter filter = node.GetComponent<MeshFilter>();
            if (filter == null || filter.sharedMesh == null) return Vector3.up;
            Vector3 size = filter.sharedMesh.bounds.size;
            if (size.x <= size.y && size.x <= size.z) return Vector3.right;
            return size.y <= size.z ? Vector3.up : Vector3.forward;
        }

        /// A fitted copy of a model that no type needs (the building grid of the round): the root at the origin with
        /// its UnitVisual, as a prefab of BuildType would be. The entry must give lengthTiles or heightTiles.
        public static GameObject BuildFitted(ModelEntry entry)
        {
            return BuildModel(entry.id, entry, null, new ModelBuildResult { typeId = entry.id, modelId = entry.id });
        }

        /// The one node of the model with this exact name.
        private static Transform FindNode(GameObject model, string nodeName)
        {
            Transform found = null;
            Transform[] nodes = model.GetComponentsInChildren<Transform>(true);
            for (int i = 0; i < nodes.Length; i++)
            {
                if (nodes[i].name != nodeName) continue;
                if (found != null) throw new InvalidOperationException("the turret node \"" + nodeName + "\" is in the model twice");
                found = nodes[i];
            }
            if (found == null) throw new InvalidOperationException("the turret node \"" + nodeName + "\" is not in the model");
            return found;
        }

        /// Every material slot whose material has one of the names. Each name must match at least one slot.
        private static void FindTeamSlots(GameObject model, string[] names, UnitVisual visual)
        {
            List<Renderer> renderers = new List<Renderer>();
            List<int> slots = new List<int>();
            List<string> seen = new List<string>();
            bool[] matched = new bool[names.Length];
            Renderer[] all = model.GetComponentsInChildren<Renderer>(true);
            for (int i = 0; i < all.Length; i++)
            {
                Material[] materials = all[i].sharedMaterials;
                for (int slot = 0; slot < materials.Length; slot++)
                {
                    if (materials[slot] == null) continue;
                    string materialName = materials[slot].name;
                    if (!seen.Contains(materialName)) seen.Add(materialName);
                    int index = Array.IndexOf(names, materialName);
                    if (index < 0) continue;
                    matched[index] = true;
                    renderers.Add(all[i]);
                    slots.Add(slot);
                }
            }
            for (int n = 0; n < names.Length; n++)
            {
                if (!matched[n])
                {
                    throw new InvalidOperationException("the team material \"" + names[n] + "\" is not in the model (materials: "
                        + (seen.Count == 0 ? "none" : string.Join(", ", seen.ToArray())) + ")");
                }
            }
            visual.teamRenderers = renderers.ToArray();
            visual.teamMaterialIndices = slots.ToArray();
        }

        // ---- The placeholder ----

        /// Saves a box of the type's size with the error, and returns the result. Never throws.
        private static ModelBuildResult BuildPlaceholderOnly(string typeId, string modelId, string error)
        {
            ModelBuildResult result = new ModelBuildResult { typeId = typeId, modelId = modelId, prefabPath = PrefabPath(typeId), ok = false, error = error, placeholder = true };
            try
            {
                Rts.Sim.UnitTypeDef type = null;
                try
                {
                    type = RequireType(typeId);
                }
                catch (Exception typeError)
                {
                    result.error += "; " + typeError.Message + "; the box is 1 tile";
                }
                SaveBox(result, type == null ? 1f : TypeSide(type));
            }
            catch (Exception placeholderError)
            {
                result.error += "; the placeholder failed too: " + placeholderError.Message;
            }
            Debug.LogError("Rts models: " + typeId + ": " + result.error);
            return result;
        }

        /// Saves a box of the size of a match type that units.json does not name, and returns the result with
        /// ok true. A missing model of a type is a gap, not a fault, so it logs a warning and no error (a logged
        /// error fails every play-mode test). Never throws: a box that cannot be saved gives ok false.
        private static ModelBuildResult BuildPlainBox(string typeId)
        {
            ModelBuildResult result = new ModelBuildResult { typeId = typeId, modelId = null, prefabPath = PrefabPath(typeId), placeholder = true };
            try
            {
                SaveBox(result, TypeSide(RequireType(typeId)));
            }
            catch (Exception boxError)
            {
                result.ok = false;
                result.error = "the box failed: " + boxError.Message;
                Debug.LogError("Rts models: " + typeId + ": " + result.error);
                return result;
            }
            result.ok = true;
            result.error = "";
            Debug.LogWarning("Rts models: " + typeId + " has no model in units.json; it is drawn as a box");
            return result;
        }

        /// Makes, saves and measures the box of a result. Throws when the prefab cannot be saved.
        private static void SaveBox(ModelBuildResult result, float side)
        {
            GameObject root = BuildPlaceholder(result.typeId, result.modelId, side);
            try
            {
                SavePrefab(root, result.prefabPath);
            }
            finally
            {
                Object.DestroyImmediate(root, false);
            }
            result.triangles = 12;
            result.sizeX = side;
            result.sizeY = side;
            result.sizeZ = side;
        }

        private static GameObject BuildPlaceholder(string typeId, string modelId, float side)
        {
            GameObject root = new GameObject(typeId);
            UnitVisual visual = root.AddComponent<UnitVisual>();
            GameObject box = GameObject.CreatePrimitive(PrimitiveType.Cube);
            box.name = "Box";
            Collider collider = box.GetComponent<Collider>();
            if (collider != null) Object.DestroyImmediate(collider, false);
            box.transform.SetParent(root.transform, false);
            // The cube primitive is 1 unit on each side, centred on its origin.
            box.transform.localScale = new Vector3(side, side, side);
            box.transform.localPosition = new Vector3(0f, side * 0.5f, 0f);
            Renderer renderer = box.GetComponent<Renderer>();
            UnityEngine.Rendering.RenderPipelineAsset pipeline = UnityEngine.Rendering.GraphicsSettings.defaultRenderPipeline;
            if (pipeline != null && pipeline.defaultMaterial != null) renderer.sharedMaterial = pipeline.defaultMaterial;
            visual.typeId = typeId;
            visual.modelId = modelId;
            visual.placeholder = true;
            visual.teamRenderers = new Renderer[] { renderer };
            visual.teamMaterialIndices = new int[] { 0 };
            return root;
        }

        // ---- Shared steps ----

        /// The unit type of the match with this id; throws when there is none.
        private static Rts.Sim.UnitTypeDef RequireType(string typeId)
        {
            Rts.Sim.UnitTypeDef[] types = Rts.Data.MatchDataModule.MATCH_UNIT_TYPES;
            for (int i = 0; i < types.Length; i++)
            {
                if (types[i].id == typeId) return types[i];
            }
            throw new InvalidOperationException("\"" + typeId + "\" is not a unit type of the match (Rts.Data.MatchDataModule)");
        }

        /// The size of a type in tiles: its footprint for a structure, twice its body radius for a unit.
        /// Both are fixed point in the game data, 1024 per tile.
        public static float TypeSide(Rts.Sim.UnitTypeDef type)
        {
            if (type.structure != null) return type.structure.footprint;
            return 2f * type.radius / Rts.Data.IndexModule.TILE;
        }

        private static void SavePrefab(GameObject root, string prefabPath)
        {
            AssetFolders.Ensure(PREFABS_FOLDER);
            bool success;
            PrefabUtility.SaveAsPrefabAsset(root, prefabPath, out success);
            if (!success) throw new InvalidOperationException("Unity could not save " + prefabPath + " (see the console)");
        }

        private static string Tiles(float value)
        {
            return value.ToString("0.###", CultureInfo.InvariantCulture);
        }
    }
}
