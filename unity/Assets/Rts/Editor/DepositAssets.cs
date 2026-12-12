// The prefabs of the resource deposits (docs/art/briefs/ore-deposit.md, salvage-dump.md): one per deposit model of
// Assets/Rts/Models/<id>/ under Generated/Resources/Rts/Deposits/ (ResourceViews loads them with Resources.Load).
// MatchAssets.Build calls Build. A model folder that is missing is no problem: ResourceViews draws the crystal piles.
using System.Collections.Generic;
using System.IO;
using Rts.Game;
using UnityEditor;
using UnityEngine;

namespace Rts.Editor
{
    public static class DepositAssets
    {
        public const string MODELS = "Assets/Rts/Models";
        public const string FOLDER = "Assets/Rts/Generated/Resources/Rts/Deposits";
        private static readonly string[] IDS = { ResourceViews.ORE, ResourceViews.SALVAGE };

        public static List<string> Build()
        {
            List<string> problems = new List<string>();
            AssetFolders.Ensure(FOLDER);
            foreach (string id in IDS)
            {
                string folder = MODELS + "/" + id;
                if (!Directory.Exists(folder)) continue;
                string[] files = Directory.GetFiles(folder, "*.glb");
                if (files.Length == 0) { problems.Add("the deposit model " + id + " has no .glb"); continue; }
                string assetPath = files[0].Replace('\\', '/');
                GameObject asset = AssetDatabase.LoadMainAssetAtPath(assetPath) as GameObject;
                if (asset == null) { problems.Add("the deposit model " + assetPath + " did not import"); continue; }
                GameObject root = new GameObject(id);
                try
                {
                    Object.Instantiate<GameObject>(asset, root.transform, false).name = "Model";
                    PrefabUtility.SaveAsPrefabAsset(root, FOLDER + "/" + id + ".prefab", out bool saved);
                    if (!saved) problems.Add("the deposit prefab " + id + " was not saved");
                }
                finally
                {
                    Object.DestroyImmediate(root);
                }
            }
            AssetDatabase.SaveAssets();
            return problems;
        }

        /// A deposit model folder without its prefab.
        public static bool Missing()
        {
            foreach (string id in IDS)
            {
                if (Directory.Exists(MODELS + "/" + id) && !File.Exists(FOLDER + "/" + id + ".prefab")) return true;
            }
            return false;
        }
    }
}
