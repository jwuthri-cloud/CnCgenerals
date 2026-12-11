// The assets of the new look that a player build needs: the effect, prop and ground materials under
// Generated/Resources/Rts/Materials/Look/ (LookMaterials loads them first), and the import settings of the ground
// textures (the CC0 sets under Assets/Rts/Textures/Ground/: colour in sRGB, normal maps as normal maps).
using Rts.Game;
using UnityEditor;
using UnityEngine;

namespace Rts.Editor
{
    public sealed class GroundTextureImport : AssetPostprocessor
    {
        private void OnPreprocessTexture()
        {
            if (!assetPath.StartsWith(LookAssets.GROUND_TEXTURES)) return;
            TextureImporter importer = (TextureImporter)assetImporter;
            importer.textureType = assetPath.Contains("_Normal") ? TextureImporterType.NormalMap : TextureImporterType.Default;
            importer.wrapMode = TextureWrapMode.Repeat;
            importer.anisoLevel = 8;
            importer.maxTextureSize = 1024;
            importer.mipmapEnabled = true;
        }
    }

    public static class LookAssets
    {
        public const string GROUND_TEXTURES = "Assets/Rts/Textures/Ground/";
        public const string FOLDER = "Assets/Rts/Generated/Resources/Rts/Materials/Look";

        /// Makes or replaces every look material. Returns the problems (empty when all were made).
        public static System.Collections.Generic.List<string> Build()
        {
            var problems = new System.Collections.Generic.List<string>();
            AssetFolders.Ensure(FOLDER);
            for (int kind = 0; kind < LookMaterials.COUNT; kind++)
            {
                Material made = LookMaterials.Create(kind);
                if (made == null)
                {
                    problems.Add("the shader of the look material " + LookMaterials.NAMES[kind] + " was not found");
                    continue;
                }
                if (kind == LookMaterials.GROUND)
                {
                    string missing = SetGroundTextures(made);
                    if (missing != null) problems.Add(missing);
                }
                string path = FOLDER + "/" + LookMaterials.NAMES[kind] + ".mat";
                AssetDatabase.DeleteAsset(path);
                AssetDatabase.CreateAsset(made, path);
            }
            AssetDatabase.SaveAssets();
            return problems;
        }

        private static string SetGroundTextures(Material material)
        {
            string[,] slots =
            {
                { "_GrassColor", "Grass001/Grass001_Color.jpg" }, { "_GrassNormal", "Grass001/Grass001_NormalGL.jpg" },
                { "_DirtColor", "Ground078/Ground078_Color.jpg" }, { "_DirtNormal", "Ground078/Ground078_NormalGL.jpg" },
                { "_GravelColor", "Ground081/Ground081_Color.jpg" }, { "_GravelNormal", "Ground081/Ground081_NormalGL.jpg" },
                { "_RockColor", "Rock063/Rock063_Color.jpg" }, { "_RockNormal", "Rock063/Rock063_NormalGL.jpg" },
                { "_CliffColor", "Rock051/Rock051_Color.jpg" }, { "_CliffNormal", "Rock051/Rock051_NormalGL.jpg" },
                { "_LeavesColor", "ScatteredLeaves008/ScatteredLeaves008_Color.jpg" }, { "_LeavesNormal", "ScatteredLeaves008/ScatteredLeaves008_NormalGL.jpg" },
                { "_SandColor", "Ground054/Ground054_Color.jpg" },
            };
            for (int i = 0; i < slots.GetLength(0); i++)
            {
                Texture2D texture = AssetDatabase.LoadAssetAtPath<Texture2D>(GROUND_TEXTURES + slots[i, 1]);
                if (texture == null) return "the ground texture " + GROUND_TEXTURES + slots[i, 1] + " is missing";
                material.SetTexture(slots[i, 0], texture);
            }
            return null;
        }
    }
}
