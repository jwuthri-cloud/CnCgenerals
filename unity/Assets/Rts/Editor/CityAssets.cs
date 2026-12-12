// The assets of a city map that a player build needs (docs/design/map-paris.md, section 12): one prefab per city
// model of Assets/Rts/Models/paris-*/ under Generated/Resources/Rts/City/ (CityView loads them with Resources.Load),
// and the city ground material GroundCity next to the look materials (CityLook.LoadGround). MatchAssets.Build calls
// Build after LookAssets.Build. A model folder that is missing is no problem: CityView draws a box for it.
using System.Collections.Generic;
using System.IO;
using Rts.Game;
using UnityEditor;
using UnityEngine;

namespace Rts.Editor
{
    public static class CityAssets
    {
        public const string MODELS = "Assets/Rts/Models";
        public const string PREFIX = "paris-";
        public const string FOLDER = "Assets/Rts/Generated/Resources/Rts/City";

        public static List<string> Build()
        {
            List<string> problems = new List<string>();
            AssetFolders.Ensure(FOLDER);
            BuildGround(problems);
            foreach (string folder in Directory.GetDirectories(MODELS))
            {
                string id = Path.GetFileName(folder);
                if (!id.StartsWith(PREFIX)) continue;
                string[] files = Directory.GetFiles(folder, "*.glb");
                if (files.Length == 0) { problems.Add("the city model " + id + " has no .glb"); continue; }
                string assetPath = files[0].Replace('\\', '/');
                GameObject asset = AssetDatabase.LoadMainAssetAtPath(assetPath) as GameObject;
                if (asset == null) { problems.Add("the city model " + assetPath + " did not import"); continue; }
                GameObject root = new GameObject(id);
                try
                {
                    Object.Instantiate<GameObject>(asset, root.transform, false).name = "Model";
                    PrefabUtility.SaveAsPrefabAsset(root, FOLDER + "/" + id + ".prefab", out bool saved);
                    if (!saved) problems.Add("the city prefab " + id + " was not saved");
                }
                finally
                {
                    Object.DestroyImmediate(root);
                }
            }
            AssetDatabase.SaveAssets();
            return problems;
        }

        /// The desert ground material with paving for the streets (dirt), gravel paths in the gardens (meadow) and
        /// stone for the blocks and decks (rock). The lawns keep the grass.
        private static void BuildGround(List<string> problems)
        {
            string source = LookAssets.FOLDER + "/" + LookMaterials.NAMES[LookMaterials.GROUND] + ".mat";
            Material desert = AssetDatabase.LoadAssetAtPath<Material>(source);
            if (desert == null) { problems.Add("the ground material " + source + " is missing"); return; }
            Material city = new Material(desert) { name = "GroundCity" };
            string[] pairs =
            {
                "_DirtColor", "Ground/ConcreteFloor02/ConcreteFloor02_Color.jpg", "_DirtNormal", "Ground/ConcreteFloor02/ConcreteFloor02_NormalGL.jpg",
                "_CrackColor", "Ground/ConcreteFloor02/ConcreteFloor02_Color.jpg", "_CrackNormal", "Ground/ConcreteFloor02/ConcreteFloor02_NormalGL.jpg",
                "_GravelColor", "Ground/ConcreteFloor02/ConcreteFloor02_Color.jpg", "_GravelNormal", "Ground/ConcreteFloor02/ConcreteFloor02_NormalGL.jpg",
                "_RockColor", "Ground/ConcreteFloor02/ConcreteFloor02_Color.jpg", "_RockNormal", "Ground/ConcreteFloor02/ConcreteFloor02_NormalGL.jpg",
                // The lawns stay green: the meadow and dry-grass mixes of the desert ground take the lawn too.
                "_MeadowColor", "Ground/Grass001/Grass001_Color.jpg", "_MeadowNormal", "Ground/Grass001/Grass001_NormalGL.jpg",
                "_DryGrassColor", "Ground/Grass001/Grass001_Color.jpg", "_DryGrassNormal", "Ground/Grass001/Grass001_NormalGL.jpg",
                "_SandColor", "Ground/GravellySand/GravellySand_Color.jpg",
            };
            for (int i = 0; i + 1 < pairs.Length; i += 2)
            {
                Texture2D texture = AssetDatabase.LoadAssetAtPath<Texture2D>(LookAssets.TEXTURES + pairs[i + 1]);
                if (texture == null) { problems.Add("the city ground texture " + pairs[i + 1] + " is missing"); continue; }
                if (city.HasProperty(pairs[i])) city.SetTexture(pairs[i], texture);
            }
            // Grey paving instead of the desert's khaki (GroundSplat _PaveMix).
            if (city.HasProperty("_PaveMix")) city.SetFloat("_PaveMix", 1f);
            if (city.HasProperty("_PaveTint")) city.SetColor("_PaveTint", new Color(0.6f, 0.61f, 0.63f));
            string path = LookAssets.FOLDER + "/GroundCity.mat";
            AssetDatabase.DeleteAsset(path);
            AssetDatabase.CreateAsset(city, path);
        }
    }
}
