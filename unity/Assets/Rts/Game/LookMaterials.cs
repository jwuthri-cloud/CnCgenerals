// The materials of the new look (effects, props, the ground skirt). Each one is loaded from
// Resources/Rts/Materials/Look/<name> when MatchAssets made it there (so a player build keeps its shader), else made
// from its shader. Every call gives a new copy that the caller owns and destroys.
using System;
using UnityEngine;

namespace Rts.Game
{
    public static class LookMaterials
    {
        public const string RESOURCES_FOLDER = "Rts/Materials/Look/";
        public const string PARTICLES = "Universal Render Pipeline/Particles/Unlit";
        public const string LIT = "Universal Render Pipeline/Lit";

        public const int FX_ADDITIVE = 0;
        public const int FX_ALPHA = 1;
        public const int PROP = 2;     // lit, the colour comes from _BaseColor of each copy
        public const int GROUND = 3;   // Rts/GroundSplat; its textures are set by LookAssets (editor), so only the saved asset has them
        public const int MODEL = 4;    // Rts/ModelGrime; LookModels sets its grime textures at run time
        public const int WATER = 5;    // Rts/Water; TerrainView sets its height and wave textures at run time
        public const int FOG_SOFT = 6; // Rts/FogSoft; FogView sets its texture at run time
        // The realistic look. Their textures are set by LookAssets (editor), so only the saved assets have them.
        public const int CANOPY = 7;        // Rts/Foliage, the leaf canopy of the trees
        public const int GRASS = 8;         // Rts/Foliage in card mode, the grass tufts
        public const int ROCK = 9;          // Rts/Triplanar, rock
        public const int CONCRETE = 10;     // Rts/Triplanar, concrete (pads, ruined walls)
        public const int RETONE = 11;       // Hidden/Rts/Retone, the blit that tones the structures down
        public const int DECAL_DIRT = 12;   // Shader Graphs/Decal: the dirt apron around a structure
        public const int DECAL_CONTACT = 13; // the soft dark blob under a unit
        public const int DECAL_SCORCH = 14;
        public const int DECAL_TRACKS = 15; // tyre tracks along the roads
        public const int COUNT = 16;
        public const string GROUND_SHADER = "Rts/GroundSplat";
        public const string WATER_SHADER = "Rts/Water";
        public const string FOG_SHADER = "Rts/FogSoft";
        public const string FOLIAGE_SHADER = "Rts/Foliage";
        public const string TRIPLANAR_SHADER = "Rts/Triplanar";
        public const string RETONE_SHADER = "Hidden/Rts/Retone";
        public const string DECAL_SHADER = "Shader Graphs/Decal";

        public static readonly string[] NAMES = { "FxAdditive", "FxAlpha", "Prop", "GroundSplat", "ModelGrime", "Water", "FogSoft",
            "Canopy", "Grass", "Rock", "Concrete", "Retone", "DecalDirt", "DecalContact", "DecalScorch", "DecalTracks" };

        public static bool IsDecal(int kind) { return kind >= DECAL_DIRT && kind <= DECAL_TRACKS; }

        /// The saved ground material with its textures, or null when LookAssets did not make it.
        public static Material LoadGround()
        {
            Material loaded = Resources.Load<Material>(RESOURCES_FOLDER + NAMES[GROUND]);
            return loaded == null ? null : new Material(loaded);
        }

        /// Above the fog (2900) and below the overlay (2950): effects are not darkened by the fog sheet,
        /// and rings and bars stay on top.
        public const int FX_QUEUE = 2925;

        /// Like Make, but null when the shader is missing (the caller keeps its older look).
        public static Material TryMake(int kind)
        {
            Material loaded = Resources.Load<Material>(RESOURCES_FOLDER + NAMES[kind]);
            return loaded != null ? new Material(loaded) : Create(kind);
        }

        private static string ShaderOf(int kind)
        {
            switch (kind)
            {
                case PROP: return LIT;
                case GROUND: return GROUND_SHADER;
                case MODEL: return LookModels.SHADER;
                case WATER: return WATER_SHADER;
                case FOG_SOFT: return FOG_SHADER;
                case CANOPY: case GRASS: return FOLIAGE_SHADER;
                case ROCK: case CONCRETE: return TRIPLANAR_SHADER;
                case RETONE: return RETONE_SHADER;
                default: return IsDecal(kind) ? DECAL_SHADER : PARTICLES;
            }
        }

        public static Material Make(int kind)
        {
            if (kind < 0 || kind >= COUNT) throw new ArgumentOutOfRangeException("kind");
            Material loaded = Resources.Load<Material>(RESOURCES_FOLDER + NAMES[kind]);
            if (loaded != null) return new Material(loaded);
            Material made = Create(kind);
            if (made == null) throw new InvalidOperationException("LookMaterials: the shader of " + NAMES[kind] + " was not found.");
            return made;
        }

        /// A new material of the kind, set up from its shader. Null when the shader is missing. MatchAssets saves these.
        public static Material Create(int kind)
        {
            Shader shader = Shader.Find(ShaderOf(kind));
            if (shader == null) return null;
            Material m = new Material(shader);
            m.name = NAMES[kind];
            if (kind == GROUND || kind == MODEL || kind == WATER || kind == FOG_SOFT || kind == RETONE) return m;
            if (kind == CANOPY || kind == GRASS || kind == ROCK || kind == CONCRETE || IsDecal(kind))
            {
                m.enableInstancing = true;
                if (kind == GRASS) { m.EnableKeyword("_CARD"); m.SetFloat("_Card", 1f); m.SetFloat("_Cutoff", 0.4f); }
                if (kind == ROCK) { m.SetFloat("_Tiling", 2.2f); m.SetFloat("_VertexAO", 1f); m.SetFloat("_Smoothness", 0.12f); }
                if (kind == CONCRETE) { m.SetFloat("_Tiling", 4f); m.SetFloat("_ShadeSpread", 0.05f); m.SetFloat("_Smoothness", 0.2f); }
                return m;
            }
            if (kind == PROP)
            {
                m.SetFloat("_Smoothness", 0.15f);
                // PropsView draws the scatter with Graphics.RenderMeshInstanced.
                m.enableInstancing = true;
                return m;
            }
            // Particles/Unlit as a transparent surface: additive (One One) or alpha blended (SrcAlpha OneMinusSrcAlpha).
            bool additive = kind == FX_ADDITIVE;
            m.SetFloat("_Surface", 1f);
            m.SetFloat("_Blend", additive ? 2f : 0f);
            m.SetFloat("_SrcBlend", additive ? 1f : 5f);
            m.SetFloat("_DstBlend", additive ? 1f : 10f);
            m.SetFloat("_SrcBlendAlpha", 1f);
            m.SetFloat("_DstBlendAlpha", additive ? 1f : 10f);
            m.SetFloat("_ZWrite", 0f);
            m.SetFloat("_Cull", 0f);
            m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            // Additive needs the colour times alpha, or the soft edge of the texture is lost (a hard square).
            if (additive) m.EnableKeyword("_ALPHAPREMULTIPLY_ON");
            m.renderQueue = FX_QUEUE;
            return m;
        }
    }
}
