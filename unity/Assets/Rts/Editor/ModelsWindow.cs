// The window Rts > Models > Open Window (docs/unity/unity-layer.md, section 4): one row per unit type with its
// model id, a field to drag a model asset onto, and the result of the last build. A drop writes the entry into
// models.json and units.json and rebuilds the prefabs. Plain immediate-mode editor GUI.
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
    public sealed class ModelsWindow : EditorWindow
    {
        private ModelManifest manifest;
        private string listError;
        private string message;
        private MessageType messageType = MessageType.Info;
        private Vector2 scroll;

        // A dropped model is applied after the rows are drawn, so that the layout of this pass is not cut short.
        private string pendingType;
        private Object pendingAsset;

        [MenuItem("Rts/Models/Open Window")]
        public static void Open()
        {
            EditorWindow.GetWindow<ModelsWindow>("Models");
        }

        private void OnEnable()
        {
            Reload();
        }

        private void OnFocus()
        {
            Reload();
        }

        private void Reload()
        {
            try
            {
                manifest = ModelPipeline.LoadManifest();
                listError = null;
            }
            catch (Exception error)
            {
                manifest = null;
                listError = error.Message;
            }
        }

        private void OnGUI()
        {
            EditorGUILayout.BeginHorizontal();
            if (GUILayout.Button("Rebuild all", GUILayout.Width(120)))
            {
                // The build imports and saves assets: it runs after this GUI pass, not inside it.
                EditorApplication.delayCall += RebuildAll;
            }
            // A reload can change the number of rows, so it also waits until this pass ends.
            if (GUILayout.Button("Reload lists", GUILayout.Width(120))) EditorApplication.delayCall += ReloadAndRepaint;
            EditorGUILayout.EndHorizontal();
            EditorGUILayout.LabelField("Drag a model file of Assets/Rts/Models/ onto a slot. Sizes are length x height x width in tiles.");
            if (listError != null) EditorGUILayout.HelpBox("The model lists cannot be read: " + listError, MessageType.Error);
            if (message != null) EditorGUILayout.HelpBox(message, messageType);

            scroll = EditorGUILayout.BeginScrollView(scroll);
            List<string> typeIds = ListedTypes();
            for (int i = 0; i < typeIds.Count; i++) DrawRow(typeIds[i]);
            EditorGUILayout.EndScrollView();

            if (pendingType != null)
            {
                string typeId = pendingType;
                Object asset = pendingAsset;
                pendingType = null;
                pendingAsset = null;
                // The drop writes files and builds prefabs: it runs after this GUI pass, not inside it.
                EditorApplication.delayCall += () => ApplyDrop(typeId, asset);
            }
        }

        private void ReloadAndRepaint()
        {
            if (this == null) return; // the window was closed before the delayed call ran
            Reload();
            Repaint();
        }

        private void RebuildAll()
        {
            if (this == null) return; // the window was closed before the delayed call ran
            ModelPipeline.BuildAll();
            Reload();
            Repaint();
        }

        /// Every unit type of the match, then any other type that units.json names.
        private List<string> ListedTypes()
        {
            List<string> typeIds = new List<string>();
            try
            {
                Rts.Sim.UnitTypeDef[] types = Rts.Data.MatchDataModule.MATCH_UNIT_TYPES;
                for (int i = 0; i < types.Length; i++) typeIds.Add(types[i].id);
            }
            catch (Exception error)
            {
                EditorGUILayout.HelpBox("The game data cannot be read: " + error.Message, MessageType.Error);
            }
            if (manifest != null)
            {
                for (int i = 0; i < manifest.typeIds.Count; i++)
                {
                    if (!typeIds.Contains(manifest.typeIds[i])) typeIds.Add(manifest.typeIds[i]);
                }
            }
            return typeIds;
        }

        private void DrawRow(string typeId)
        {
            string modelId = manifest == null ? null : manifest.ModelOf(typeId);
            ModelEntry entry = modelId == null ? null : manifest.Find(modelId);
            Object current = entry == null ? null : AssetDatabase.LoadMainAssetAtPath(ModelPipeline.MODELS_FOLDER + "/" + entry.file);
            ModelBuildResult result = LastResult(typeId);

            EditorGUILayout.BeginHorizontal();
            EditorGUILayout.LabelField(typeId, GUILayout.Width(140));
            EditorGUILayout.LabelField(modelId == null ? "(no model)" : modelId, GUILayout.Width(190));
            Object dropped = EditorGUILayout.ObjectField(current, typeof(GameObject), false, GUILayout.Width(200));
            EditorGUILayout.LabelField(ResultText(result));
            EditorGUILayout.EndHorizontal();
            if (result != null && !result.ok) EditorGUILayout.HelpBox(result.error, MessageType.Error);

            if (dropped != null && dropped != current)
            {
                pendingType = typeId;
                pendingAsset = dropped;
            }
        }

        private static ModelBuildResult LastResult(string typeId)
        {
            List<ModelBuildResult> results = ModelPipeline.LastResults;
            if (results == null) return null;
            for (int i = 0; i < results.Count; i++)
            {
                if (results[i].typeId == typeId) return results[i];
            }
            return null;
        }

        private static string ResultText(ModelBuildResult result)
        {
            if (result == null) return "not built in this session";
            string size = result.sizeX.ToString("0.000", CultureInfo.InvariantCulture) + " x "
                + result.sizeY.ToString("0.000", CultureInfo.InvariantCulture) + " x "
                + result.sizeZ.ToString("0.000", CultureInfo.InvariantCulture);
            string triangles = result.triangles.ToString(CultureInfo.InvariantCulture) + " triangles";
            return (result.ok ? "ok, " : "FAILED, placeholder box, ") + size + ", " + triangles;
        }

        /// Writes the model into models.json (a new entry unless the file has one) and points the type to it in
        /// units.json, then rebuilds. A new entry keeps the size of the model that the slot had before.
        private void ApplyDrop(string typeId, Object asset)
        {
            if (this == null) return; // the window was closed before the delayed call ran
            string assetPath = AssetDatabase.GetAssetPath(asset);
            string prefix = ModelPipeline.MODELS_FOLDER + "/";
            if (!assetPath.StartsWith(prefix, StringComparison.Ordinal))
            {
                Show("Refused: " + (assetPath.Length == 0 ? "this object is not a file of the project" : assetPath + " is not in " + prefix)
                    + ". Put the model file and its textures in a new folder under " + prefix + " (for example " + prefix
                    + "my-tank/tank.glb), then drag it from there.", MessageType.Warning);
                return;
            }
            string file = assetPath.Substring(prefix.Length);
            if (!ModelManifest.IsValidFile(file))
            {
                Show("Refused: " + file + " must be plain names (letters, digits, \"_\", \"-\", \".\") joined by \"/\" and end in .glb, .gltf or .fbx.", MessageType.Warning);
                return;
            }

            try
            {
                ModelManifest lists = ModelPipeline.LoadManifest();
                ModelEntry entry = null;
                for (int i = 0; i < lists.models.Count; i++)
                {
                    if (lists.models[i].file == file) entry = lists.models[i];
                }
                bool added = entry == null;
                if (added)
                {
                    entry = new ModelEntry { id = UniqueId(lists, IdFromFileName(file)), file = file };
                    ModelEntry before = lists.Find(lists.ModelOf(typeId));
                    if (before != null)
                    {
                        entry.lengthTiles = before.lengthTiles;
                        entry.heightTiles = before.heightTiles;
                    }
                    lists.AddModel(entry);
                }
                lists.SetModel(typeId, entry.id);
                ModelPipeline.SaveManifest(lists);
                List<ModelBuildResult> results = ModelPipeline.BuildAll();
                Reload();
                ModelBuildResult result = LastResult(typeId);
                bool ok = result != null && result.ok;
                Show(typeId + " now uses " + entry.id + (added ? " (a new entry of models.json)" : "") + ". "
                    + (ok ? "The prefab is built." : "The model failed; see the row. Edit its entry in models.json (yawDegrees, lengthTiles or heightTiles, turret, teamMaterials, clips), then Rebuild all.")
                    + " " + results.Count.ToString(CultureInfo.InvariantCulture) + " prefab(s) rebuilt.", ok ? MessageType.Info : MessageType.Error);
            }
            catch (Exception error)
            {
                Show("The lists were not changed: " + error.Message, MessageType.Error);
                Reload();
            }
        }

        private void Show(string text, MessageType type)
        {
            message = text;
            messageType = type;
            Repaint();
        }

        /// The id from the file name: lowercase, every run of other characters than a-z and 0-9 becomes one "-".
        private static string IdFromFileName(string file)
        {
            string name = Path.GetFileNameWithoutExtension(file).ToLowerInvariant();
            System.Text.StringBuilder id = new System.Text.StringBuilder();
            for (int i = 0; i < name.Length; i++)
            {
                char c = name[i];
                bool plain = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9');
                if (plain) id.Append(c);
                else if (id.Length > 0 && id[id.Length - 1] != '-') id.Append('-');
            }
            while (id.Length > 0 && id[id.Length - 1] == '-') id.Length -= 1;
            if (id.Length == 0) id.Append("model");
            // Leave room for a "-<number>" that UniqueId may add.
            if (id.Length > ModelManifest.MAX_ID_LENGTH - 4) id.Length = ModelManifest.MAX_ID_LENGTH - 4;
            while (id.Length > 0 && id[id.Length - 1] == '-') id.Length -= 1;
            return id.ToString();
        }

        private static string UniqueId(ModelManifest lists, string id)
        {
            if (lists.Find(id) == null) return id;
            for (int n = 2; ; n++)
            {
                string candidate = id + "-" + n.ToString(CultureInfo.InvariantCulture);
                if (lists.Find(candidate) == null) return candidate;
            }
        }
    }
}
