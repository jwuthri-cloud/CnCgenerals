// The ground of the match: three tiled CC0 texture sets (grass, dirt, rock) mixed per pixel by the map's blend
// weights (MapRender.blend: red grass, green dirt, blue rock), with rock on steep slopes, a second dirt set to break
// up the repeats, and URP main-light lighting with shadows. On top: the look mask of MapShape (roads, ruts, craters,
// forest floor), a sand and wet band at the waterline, a haze past the map edge (the skirt uses this material too),
// and the scene fog. Hand-written for URP 17 (Unity 6.3).
Shader "Rts/GroundSplat"
{
    Properties
    {
        _BlendMap ("Blend weights (r grass, g dirt, b rock)", 2D) = "red" {}
        _GrassColor ("Grass colour", 2D) = "white" {}
        _GrassNormal ("Grass normal", 2D) = "bump" {}
        _DirtColor ("Dirt colour", 2D) = "white" {}
        _DirtNormal ("Dirt normal", 2D) = "bump" {}
        _GravelColor ("Gravel colour", 2D) = "white" {}
        _GravelNormal ("Gravel normal", 2D) = "bump" {}
        _RockColor ("Rock colour", 2D) = "white" {}
        _RockNormal ("Rock normal", 2D) = "bump" {}
        _Tiling ("World units per repeat", Float) = 6
        _BaseColor ("Tint", Color) = (1, 1, 1, 1)
        _Smoothness ("Smoothness", Range(0, 1)) = 0.12
        _NormalStrength ("Normal strength", Range(0, 2)) = 1
        _LookMask ("Look mask (r road, g ruts, b craters, a forest floor)", 2D) = "black" {}
        _WaterY ("Water height", Float) = -100
        _MapSize ("Map size in world units (x, z)", Vector) = (128, 128, 0, 0)
        _HazeColor ("Haze past the map edge", Color) = (0.62, 0.68, 0.72, 1)
    }

    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Opaque" "Queue" = "Geometry" }

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

        CBUFFER_START(UnityPerMaterial)
            float4 _BlendMap_ST;
            float _Tiling;
            half4 _BaseColor;
            half _Smoothness;
            half _NormalStrength;
            float _WaterY;
            float4 _MapSize;
            half4 _HazeColor;
        CBUFFER_END
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fog

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            TEXTURE2D(_BlendMap); SAMPLER(sampler_BlendMap);
            TEXTURE2D(_GrassColor); TEXTURE2D(_GrassNormal);
            TEXTURE2D(_DirtColor); TEXTURE2D(_DirtNormal);
            TEXTURE2D(_GravelColor); TEXTURE2D(_GravelNormal);
            TEXTURE2D(_RockColor); TEXTURE2D(_RockNormal);
            TEXTURE2D(_LookMask); SAMPLER(sampler_LookMask);
            SAMPLER(sampler_GrassColor);

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
                float2 uv : TEXCOORD0;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float3 normalWS : TEXCOORD1;
                float2 uv : TEXCOORD2;
                float fogFactor : TEXCOORD3;
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                VertexPositionInputs position = GetVertexPositionInputs(input.positionOS.xyz);
                output.positionCS = position.positionCS;
                output.positionWS = position.positionWS;
                output.normalWS = TransformObjectToWorldNormal(input.normalOS);
                output.uv = input.uv;
                output.fogFactor = ComputeFogFactor(position.positionCS.z);
                return output;
            }

            half3 Unpack(TEXTURE2D_PARAM(map, samp), float2 uv)
            {
                return UnpackNormalScale(SAMPLE_TEXTURE2D(map, samp, uv), _NormalStrength);
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float3 n = normalize(input.normalWS);
                half3 weights = SAMPLE_TEXTURE2D(_BlendMap, sampler_BlendMap, input.uv).rgb;
                // Steep ground is rock, whatever the map says.
                half slope = saturate((1.0h - n.y - 0.18h) * 4.0h);
                weights.b = max(weights.b, slope);
                // Sharper borders between the sets, then normalise.
                weights = weights * weights + 1e-4h;
                weights /= (weights.r + weights.g + weights.b);

                float2 wuv = input.positionWS.xz / _Tiling;
                float2 wuvLarge = input.positionWS.xz / (_Tiling * 3.7);
                half4 grass = SAMPLE_TEXTURE2D(_GrassColor, sampler_GrassColor, wuv);
                half4 dirt = SAMPLE_TEXTURE2D(_DirtColor, sampler_GrassColor, wuv);
                half4 gravel = SAMPLE_TEXTURE2D(_GravelColor, sampler_GrassColor, wuvLarge);
                half4 rock = SAMPLE_TEXTURE2D(_RockColor, sampler_GrassColor, wuv * 0.6);
                // A second, larger dirt set breaks up the repeats of the first.
                half breakup = saturate(SAMPLE_TEXTURE2D(_GravelColor, sampler_GrassColor, wuvLarge * 0.21).g * 2.2h - 0.7h);
                half3 dirtMix = lerp(dirt.rgb, gravel.rgb, breakup * 0.6h);
                // Large patches of lighter, drier grass and darker, lusher grass, so wide fields do not read as one flat green.
                half macro = SAMPLE_TEXTURE2D(_GravelColor, sampler_GrassColor, wuvLarge * 0.09).g;
                half3 grassLit = grass.rgb * 1.35h * lerp(half3(0.85h, 0.9h, 0.8h), half3(1.2h, 1.12h, 0.85h), saturate(macro * 2.0h - 0.4h));
                half3 albedo = (grassLit * weights.r + dirtMix * weights.g + rock.rgb * weights.b);

                // The look mask (MapShape): forest floor, roads with wheel ruts, old craters. It fades out past the edge.
                float outside = length(max(0, abs(input.uv - 0.5) - 0.5) * _MapSize.xy);
                half4 look = SAMPLE_TEXTURE2D(_LookMask, sampler_LookMask, input.uv) * (1.0h - saturate(outside * 0.5));
                half3 floorColor = dirt.rgb * half3(0.5h, 0.45h, 0.36h) + grass.rgb * 0.18h;
                albedo = lerp(albedo, floorColor, look.a * 0.7h);
                half3 roadColor = lerp(gravel.rgb, dirt.rgb, 0.4h) * half3(1.02h, 0.95h, 0.84h);
                albedo = lerp(albedo, roadColor, look.r * 0.92h);
                albedo *= 1.0h - 0.38h * look.g;
                half scorch = saturate(look.b * 2.0h - 1.0h);
                half rim = look.b < 0.5h ? look.b * 2.0h : 0.0h;
                albedo = lerp(albedo, dirt.rgb * 1.05h, rim * 0.55h);
                albedo *= 1.0h - 0.72h * scorch;

                // The shore: a pale sand band just above the water, wet and dark at the waterline, murky below it.
                float y = input.positionWS.y;
                half sand = smoothstep(_WaterY - 0.3, _WaterY + 0.15, y) * (1.0 - smoothstep(_WaterY + 0.5, _WaterY + 1.7, y));
                albedo = lerp(albedo, gravel.rgb * half3(1.08h, 1.0h, 0.82h), sand * 0.65h);
                half wet = 1.0h - smoothstep(_WaterY - 0.05, _WaterY + 0.55, y);
                albedo *= lerp(1.0h, 0.58h, wet);
                albedo *= lerp(1.0h, 0.55h, saturate((_WaterY - y) * 0.4));
                half smoothness = lerp(_Smoothness, 0.6h, wet);

                // Past the map edge the land falls into a haze, so the playable ground reads at a glance.
                albedo *= lerp(1.0h, 0.62h, saturate(outside / 5.0));
                albedo = lerp(albedo, _HazeColor.rgb, saturate(outside / 110.0) * 0.6h);
                albedo *= _BaseColor.rgb;

                half3 tn = Unpack(TEXTURE2D_ARGS(_GrassNormal, sampler_GrassColor), wuv) * weights.r
                    + Unpack(TEXTURE2D_ARGS(_DirtNormal, sampler_GrassColor), wuv) * weights.g
                    + Unpack(TEXTURE2D_ARGS(_RockNormal, sampler_GrassColor), wuv * 0.6) * weights.b;
                // Tangent space of the world xz mapping: u along +x, v along +z.
                float3 t = normalize(float3(1, 0, 0) - n * n.x);
                float3 b = cross(t, n);
                float3 normalWS = normalize(t * tn.x + b * tn.y + n * tn.z);

                InputData inputData = (InputData)0;
                inputData.positionWS = input.positionWS;
                inputData.positionCS = input.positionCS;
                inputData.normalWS = normalWS;
                inputData.viewDirectionWS = GetWorldSpaceNormalizeViewDir(input.positionWS);
                inputData.shadowCoord = TransformWorldToShadowCoord(input.positionWS);
                inputData.bakedGI = SampleSH(normalWS);
                inputData.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(input.positionCS);
                inputData.shadowMask = half4(1, 1, 1, 1);

                SurfaceData surface = (SurfaceData)0;
                surface.albedo = albedo;
                surface.smoothness = smoothness;
                surface.occlusion = 1;
                surface.alpha = 1;
                surface.normalTS = half3(0, 0, 1);
                half4 color = UniversalFragmentPBR(inputData, surface);
                color.rgb = MixFog(color.rgb, input.fogFactor);
                return color;
            }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode" = "DepthOnly" }
            ZWrite On
            ColorMask R

            HLSLPROGRAM
            #pragma vertex DepthVert
            #pragma fragment DepthFrag

            float4 DepthVert(float4 positionOS : POSITION) : SV_POSITION
            {
                return TransformObjectToHClip(positionOS.xyz);
            }

            half DepthFrag() : SV_Target
            {
                return 0;
            }
            ENDHLSL
        }
    }
}
