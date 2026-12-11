// The ground of the match: three tiled CC0 texture sets (grass, dirt, rock) mixed per pixel by the map's blend
// weights (MapRender.blend: red grass, green dirt, blue rock), with rock on steep slopes, a second dirt set to break
// up the repeats, and URP main-light lighting with shadows. Hand-written for URP 17 (Unity 6.3).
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

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            TEXTURE2D(_BlendMap); SAMPLER(sampler_BlendMap);
            TEXTURE2D(_GrassColor); TEXTURE2D(_GrassNormal);
            TEXTURE2D(_DirtColor); TEXTURE2D(_DirtNormal);
            TEXTURE2D(_GravelColor); TEXTURE2D(_GravelNormal);
            TEXTURE2D(_RockColor); TEXTURE2D(_RockNormal);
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
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                VertexPositionInputs position = GetVertexPositionInputs(input.positionOS.xyz);
                output.positionCS = position.positionCS;
                output.positionWS = position.positionWS;
                output.normalWS = TransformObjectToWorldNormal(input.normalOS);
                output.uv = input.uv;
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
                half3 albedo = (grassLit * weights.r + dirtMix * weights.g + rock.rgb * weights.b) * _BaseColor.rgb;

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
                surface.smoothness = _Smoothness;
                surface.occlusion = 1;
                surface.alpha = 1;
                surface.normalTS = half3(0, 0, 1);
                return UniversalFragmentPBR(inputData, surface);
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
