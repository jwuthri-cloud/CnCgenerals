// The generated assets of the match and the map files (docs/unity/unity-layer.md, 7.5).
// Editor scripts make the assets; the game loads them with these methods only.
// A missing asset stops the start with a text that names the file and the menu item that makes it.
using System;
using System.IO;
using Rts.Run;
using UnityEngine;

namespace Rts.Game
{
    public static class MatchResources
    {
        /// The Resources path of the prefabs (relative to a folder "Resources", no extension): PREFABS + typeId.
        public const string PREFABS = "Rts/Prefabs/";

        /// The asset folders, for the editor scripts and for the error texts.
        public const string PREFABS_FOLDER = "Assets/Rts/Generated/Resources/Rts/Prefabs";
        public const string MATERIALS_FOLDER = "Assets/Rts/Generated/Resources/Rts/Materials";
        public const string SCENES_FOLDER = "Assets/Rts/Generated/Scenes";
        public const string MATCH_SCENE = "Assets/Rts/Generated/Scenes/Match.unity";
        /// The main menu (Rts.Game.MainMenu): the first scene of the standalone build.
        public const string MENU_SCENE = "Assets/Rts/Generated/Scenes/Menu.unity";

        /// The menu items that make the assets, named in the error texts.
        public const string MENU_PLAY = "Rts > Play Match";
        public const string MENU_MODELS = "Rts > Models > Rebuild";

        /// The folder that Application.streamingAssetsPath points to in the editor, for the error texts.
        private const string STREAMING_ASSETS_FOLDER = "Assets/StreamingAssets";
        /// The command that copies the map files into the streaming assets.
        private const string SYNC_COMMAND = "node tools/unity/sync-assets.mjs";

        /// The prefab of a unit or structure type. Throws when the prefab does not exist.
        public static GameObject LoadPrefab(string typeId)
        {
            if (string.IsNullOrEmpty(typeId))
            {
                throw new InvalidOperationException("MatchResources.LoadPrefab: the type id is empty.");
            }
            GameObject prefab = Resources.Load<GameObject>(PREFABS + typeId);
            if (prefab == null)
            {
                throw new InvalidOperationException("MatchResources: there is no prefab for the type " + typeId + " at "
                    + PREFABS_FOLDER + "/" + typeId + ".prefab. Make it with the menu " + MENU_MODELS + " or " + MENU_PLAY + ".");
            }
            return prefab;
        }

        /// The material asset of a MatchMaterials index. A view never changes it: it uses CopyMaterial.
        /// Throws for an index outside the table and when the asset does not exist.
        public static Material LoadMaterial(int material)
        {
            string assetPath = MaterialAssetPath(material);
            Material loaded = Resources.Load<Material>(MatchMaterials.ResourcePath(material));
            if (loaded == null)
            {
                throw new InvalidOperationException("MatchResources: there is no material " + MatchMaterials.NAMES[material]
                    + " at " + assetPath + ". Make it with the menu " + MENU_PLAY + ".");
            }
            return loaded;
        }

        /// A new copy of the material asset for this match. The copy gets the render queue of the table when
        /// the table gives one, because the queue of the asset may change when the pipeline loads.
        /// The view that asks for the copy destroys it in its Dispose.
        public static Material CopyMaterial(int material)
        {
            Material copy = new Material(LoadMaterial(material));
            int renderQueue = MatchMaterials.RENDER_QUEUES[material];
            if (renderQueue >= 0) copy.renderQueue = renderQueue;
            return copy;
        }

        /// The asset path of a MatchMaterials index: MATERIALS_FOLDER, then "/", the name and ".mat".
        /// Throws for an index outside the table.
        public static string MaterialAssetPath(int material)
        {
            if (material < 0 || material >= MatchMaterials.COUNT)
            {
                throw new InvalidOperationException("MatchResources: the material index " + material + " is not in [0, "
                    + MatchMaterials.COUNT + "). Use a constant of Rts.Run.MatchMaterials.");
            }
            return MATERIALS_FOLDER + "/" + MatchMaterials.NAMES[material] + ".mat";
        }

        /// The bytes of one map file under the streaming assets. MapFiles.RelativePath checks the map name and the
        /// file name. A missing file throws FileNotFoundException with the command that copies the maps.
        public static byte[] ReadMapFile(string mapName, string file)
        {
            string relativePath = MapFiles.RelativePath(mapName, file);
            string fullPath = Path.Combine(Application.streamingAssetsPath, relativePath);
            if (!File.Exists(fullPath))
            {
                throw new FileNotFoundException("MatchResources: the map file " + STREAMING_ASSETS_FOLDER + "/" + relativePath
                    + " is missing. Copy the maps with " + SYNC_COMMAND + ".", fullPath);
            }
            return File.ReadAllBytes(fullPath);
        }

        /// The maps under the streaming assets: every folder of Maps with a map name and a map.json, in ordinal order.
        public static string[] MapNames()
        {
            string folder = Path.Combine(Application.streamingAssetsPath, MapFiles.FOLDER);
            if (!Directory.Exists(folder)) return new string[0];
            System.Collections.Generic.List<string> names = new System.Collections.Generic.List<string>();
            foreach (string path in Directory.GetDirectories(folder))
            {
                string name = Path.GetFileName(path);
                if (Rts.Matches.MapFileModule.IsMapName(name) && File.Exists(Path.Combine(path, MapFiles.FILE_NAMES[0]))) names.Add(name);
            }
            names.Sort(StringComparer.Ordinal);
            return names.ToArray();
        }

        /// The four files of a map. MapFiles.FILE_NAMES lists them in this order:
        /// map.json, height.png, blend.png, entities.json.
        public static MapFileBytes ReadMapFiles(string mapName)
        {
            string[] names = MapFiles.FILE_NAMES;
            MapFileBytes bytes = new MapFileBytes();
            bytes.mapJson = ReadMapFile(mapName, names[0]);
            bytes.heightPng = ReadMapFile(mapName, names[1]);
            bytes.blendPng = ReadMapFile(mapName, names[2]);
            bytes.entitiesJson = ReadMapFile(mapName, names[3]);
            return bytes;
        }
    }
}
