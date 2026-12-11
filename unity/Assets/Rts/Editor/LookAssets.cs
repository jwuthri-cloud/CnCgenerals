// The assets of the new look that a player build needs: the effect, prop, ground, foliage, rock and decal materials
// under Generated/Resources/Rts/Materials/Look/ (LookMaterials loads them first), and the import settings of the CC0
// textures under Assets/Rts/Textures/ (colour in sRGB, normal maps as normal maps, decals clamped, cut-outs with
// their alpha kept for the mip maps).
using Rts.Game;
using UnityEditor;
using UnityEngine;

namespace Rts.Editor
{
    public sealed class GroundTextureImport : AssetPostprocessor
    {
        /// Raised when the settings below change, so Unity imports the textures again.
        public override uint GetVersion() { return 3; }

        private void OnPreprocessTexture()
        {
            if (!assetPath.StartsWith(LookAssets.TEXTURES)) return;
            TextureImporter importer = (TextureImporter)assetImporter;
            importer.textureType = assetPath.Contains("_Normal") ? TextureImporterType.NormalMap : TextureImporterType.Default;
            importer.wrapMode = assetPath.StartsWith(LookAssets.DECAL_TEXTURES) ? TextureWrapMode.Clamp : TextureWrapMode.Repeat;
            // The tyre tracks tile along the road (u) and stop at their sides (v).
            if (assetPath.EndsWith("TyreTracks.png")) { importer.wrapModeU = TextureWrapMode.Repeat; importer.wrapModeV = TextureWrapMode.Clamp; }
            if (assetPath.EndsWith(".png"))
            {
                importer.alphaSource = TextureImporterAlphaSource.FromInput;
                // Bleeds the colour of the opaque texels into the clear ones, so the small mips of a cut-out do not
                // turn black at its edges (the clear texels of the PNGs are black).
                importer.alphaIsTransparency = true;
                // Cut-out leaves keep their coverage in the small mips instead of thinning to nothing.
                importer.mipMapsPreserveCoverage = assetPath.StartsWith(LookAssets.FOLIAGE_TEXTURES);
                importer.alphaTestReferenceValue = 0.45f;
            }
            importer.anisoLevel = 8;
            importer.maxTextureSize = 1024;
            importer.mipmapEnabled = true;
        }
    }

    public static class LookAssets
    {
        public const string TEXTURES = "Assets/Rts/Textures/";
        public const string GROUND_TEXTURES = TEXTURES + "Ground/";
        public const string FOLIAGE_TEXTURES = TEXTURES + "Foliage/";
        public const string DECAL_TEXTURES = TEXTURES + "Decals/";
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
                string missing = kind == LookMaterials.GROUND ? SetGroundTextures(made) : SetTextures(kind, made);
                if (missing != null) problems.Add(missing);
                string path = FOLDER + "/" + LookMaterials.NAMES[kind] + ".mat";
                AssetDatabase.DeleteAsset(path);
                AssetDatabase.CreateAsset(made, path);
            }
            AssetDatabase.SaveAssets();
            return problems;
        }

        private static string SetGroundTextures(Material material)
        {
            return Set(material,
                "_GrassColor", "Ground/Grass001/Grass001_Color.jpg", "_GrassNormal", "Ground/Grass001/Grass001_NormalGL.jpg",
                "_MeadowColor", "Ground/SparseGrass/SparseGrass_Color.jpg", "_MeadowNormal", "Ground/SparseGrass/SparseGrass_NormalGL.jpg",
                "_DryGrassColor", "Ground/WitheredGrass/WitheredGrass_Color.jpg", "_DryGrassNormal", "Ground/WitheredGrass/WitheredGrass_NormalGL.jpg",
                "_DirtColor", "Ground/GravellySand/GravellySand_Color.jpg", "_DirtNormal", "Ground/GravellySand/GravellySand_NormalGL.jpg",
                "_CrackColor", "Ground/DryGround01/DryGround01_Color.jpg", "_CrackNormal", "Ground/DryGround01/DryGround01_NormalGL.jpg",
                "_GravelColor", "Ground/Ground081/Ground081_Color.jpg", "_GravelNormal", "Ground/Ground081/Ground081_NormalGL.jpg",
                "_RockColor", "Ground/Rock063/Rock063_Color.jpg", "_RockNormal", "Ground/Rock063/Rock063_NormalGL.jpg",
                "_CliffColor", "Ground/Rock051/Rock051_Color.jpg", "_CliffNormal", "Ground/Rock051/Rock051_NormalGL.jpg",
                "_LeavesColor", "Ground/ScatteredLeaves008/ScatteredLeaves008_Color.jpg", "_LeavesNormal", "Ground/ScatteredLeaves008/ScatteredLeaves008_NormalGL.jpg",
                "_SandColor", "Ground/Ground054/Ground054_Color.jpg",
                "_BurnColor", "Ground/BurnedGround01/BurnedGround01_Color.jpg");
        }

        /// The textures of the realistic-look kinds; null when they were set, else what is missing.
        private static string SetTextures(int kind, Material material)
        {
            switch (kind)
            {
                case LookMaterials.CANOPY: return Set(material, "_BaseMap", "Foliage/LeafCanopy.png");
                case LookMaterials.GRASS: return Set(material, "_BaseMap", "Foliage/GrassTuft.png");
                case LookMaterials.ROCK: return Set(material, "_BaseMap", "Ground/AerialRocks02/AerialRocks02_Color.jpg", "_BumpMap", "Ground/AerialRocks02/AerialRocks02_NormalGL.jpg");
                case LookMaterials.CONCRETE: return Set(material, "_BaseMap", "Ground/ConcreteFloor02/ConcreteFloor02_Color.jpg", "_BumpMap", "Ground/ConcreteFloor02/ConcreteFloor02_NormalGL.jpg");
                case LookMaterials.DECAL_DIRT: return Set(material, "Base_Map", "Decals/DirtApron.png");
                case LookMaterials.DECAL_CONTACT: return Set(material, "Base_Map", "Decals/ContactBlob.png");
                case LookMaterials.DECAL_SCORCH: return Set(material, "Base_Map", "Decals/Scorch.png");
                case LookMaterials.DECAL_TRACKS: return Set(material, "Base_Map", "Decals/TyreTracks.png");
                default: return null;
            }
        }

        /// Pairs of property name and path under TEXTURES.
        private static string Set(Material material, params string[] pairs)
        {
            for (int i = 0; i + 1 < pairs.Length; i += 2)
            {
                Texture2D texture = AssetDatabase.LoadAssetAtPath<Texture2D>(TEXTURES + pairs[i + 1]);
                if (texture == null) return "the look texture " + TEXTURES + pairs[i + 1] + " is missing";
                if (!material.HasProperty(pairs[i])) return "the material " + material.name + " has no texture slot " + pairs[i];
                material.SetTexture(pairs[i], texture);
            }
            return null;
        }
    }
}
