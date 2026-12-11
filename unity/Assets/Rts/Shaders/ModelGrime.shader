// Painted metal and concrete for the flat-coloured models (no uv, no texture): the base colour of the glTF material,
// broken up by tiling noise projected on the three object axes (sized in world units), dust that rises from the
// ground, a darker crease where faces turn down, and a fine bump. URP main and additional lights, shadows.
// Hand-written for URP 17 (Unity 6.3). LookModels swaps it in; _GroundOS is set per renderer.
Shader "Rts/ModelGrime"
{
    Properties
    {
        _BaseColor ("Base colour", Color) = (1, 1, 1, 1)
        _Metallic ("Metallic", Range(0, 1)) = 0
        _Smoothness ("Smoothness", Range(0, 1)) = 0.35
        _GrimeMap ("Grime (r fine, g blotches)", 2D) = "grey" {}
        _GrimeNormal ("Grime bump", 2D) = "bump" {}
        _GrimeTiling ("World units per repeat", Float) = 2.5
        _GrimeStrength ("Grime strength", Range(0, 1)) = 0.6
        _DustColor ("Dust colour", Color) = (0.42, 0.34, 0.25, 1)
        _DustHeight ("Dust height (world units)", Float) = 0.9
        _GroundOS ("Ground height in object space", Float) = 0
        _BumpStrength ("Bump strength", Range(0, 2)) = 0.6
    }

    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Opaque" "Queue" = "Geometry" }

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

        CBUFFER_START(UnityPerMaterial)
            half4 _BaseColor;
            half _Metallic;
            half _Smoothness;
            float _GrimeTiling;
            half _GrimeStrength;
            half4 _DustColor;
            float _DustHeight;
            float _GroundOS;
            half _BumpStrength;
        CBUFFER_END

        // The world size of one object unit along each axis (the columns of the object-to-world matrix).
        float3 ObjectScale()
        {
            return float3(length(UNITY_MATRIX_M._m00_m10_m20), length(UNITY_MATRIX_M._m01_m11_m21), length(UNITY_MATRIX_M._m02_m12_m22));
        }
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
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile_instancing
            #pragma multi_compile_fog

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            TEXTURE2D(_GrimeMap); SAMPLER(sampler_GrimeMap);
            TEXTURE2D(_GrimeNormal);

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float3 grimePos : TEXCOORD1;   // object position in world-sized units
                float3 normalOS : TEXCOORD2;
                float height : TEXCOORD3;      // world units above the model's ground
                float fogFactor : TEXCOORD4;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_TRANSFER_INSTANCE_ID(input, output);
                VertexPositionInputs position = GetVertexPositionInputs(input.positionOS.xyz);
                output.positionCS = position.positionCS;
                output.positionWS = position.positionWS;
                float3 scale = ObjectScale();
                output.grimePos = input.positionOS.xyz * scale / _GrimeTiling;
                output.normalOS = input.normalOS;
                output.height = (input.positionOS.y - _GroundOS) * scale.y;
                output.fogFactor = ComputeFogFactor(position.positionCS.z);
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                float3 n = normalize(input.normalOS);
                half3 w = pow(abs(n), 4.0);
                w /= (w.x + w.y + w.z);
                float3 p = input.grimePos;

                half4 gx = SAMPLE_TEXTURE2D(_GrimeMap, sampler_GrimeMap, p.zy);
                half4 gy = SAMPLE_TEXTURE2D(_GrimeMap, sampler_GrimeMap, p.xz);
                half4 gz = SAMPLE_TEXTURE2D(_GrimeMap, sampler_GrimeMap, p.xy);
                half4 g = gx * w.x + gy * w.y + gz * w.z;
                // Larger blotches from the same map at a fifth of the frequency.
                half4 bx = SAMPLE_TEXTURE2D(_GrimeMap, sampler_GrimeMap, p.zy * 0.2);
                half4 by = SAMPLE_TEXTURE2D(_GrimeMap, sampler_GrimeMap, p.xz * 0.2);
                half4 bz = SAMPLE_TEXTURE2D(_GrimeMap, sampler_GrimeMap, p.xy * 0.2);
                half blotch = (bx.g * w.x + by.g * w.y + bz.g * w.z);

                half3 albedo = _BaseColor.rgb;
                // Fine grain (x2 around 0.5), then dirty blotches that darken and brown the paint.
                albedo *= lerp(1.0h, g.r * 2.0h, _GrimeStrength);
                half dirt = saturate((blotch - 0.45h) * 3.0h) * _GrimeStrength;
                albedo = lerp(albedo, albedo * half3(0.62h, 0.56h, 0.5h), dirt);
                // Dust from the ground up, uneven along its top edge.
                half dust = saturate(1.0h - (input.height + (g.g - 0.5h) * 0.5h) / _DustHeight);
                dust = dust * dust * 0.75h;
                albedo = lerp(albedo, _DustColor.rgb, dust);
                // Faces that turn down catch less light from the sky: a soft crease.
                half under = saturate(-n.y);
                half occlusion = 1.0h - 0.35h * under - 0.25h * dust;

                // Triplanar bump (whiteout blend) in object space.
                half3 tx = UnpackNormalScale(SAMPLE_TEXTURE2D(_GrimeNormal, sampler_GrimeMap, p.zy), _BumpStrength);
                half3 ty = UnpackNormalScale(SAMPLE_TEXTURE2D(_GrimeNormal, sampler_GrimeMap, p.xz), _BumpStrength);
                half3 tz = UnpackNormalScale(SAMPLE_TEXTURE2D(_GrimeNormal, sampler_GrimeMap, p.xy), _BumpStrength);
                tx = half3(tx.xy + n.zy, abs(tx.z) * n.x);
                ty = half3(ty.xy + n.xz, abs(ty.z) * n.y);
                tz = half3(tz.xy + n.xy, abs(tz.z) * n.z);
                float3 bumped = normalize(tx.zyx * w.x + ty.xzy * w.y + tz.xyz * w.z);
                float3 normalWS = normalize(TransformObjectToWorldNormal(bumped));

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
                surface.metallic = _Metallic * (1.0h - dust);
                // Dirt and dust are matte; clean paint keeps its sheen.
                surface.smoothness = _Smoothness * (1.0h - dirt * 0.6h) * (1.0h - dust) * lerp(0.75h, 1.15h, g.r);
                surface.occlusion = occlusion;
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
            Name "ShadowCaster"
            Tags { "LightMode" = "ShadowCaster" }
            ZWrite On
            ZTest LEqual
            ColorMask 0

            HLSLPROGRAM
            #pragma vertex ShadowVert
            #pragma fragment ShadowFrag
            #pragma multi_compile_instancing

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"

            float3 _LightDirection;

            struct ShadowAttributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            float4 ShadowVert(ShadowAttributes input) : SV_POSITION
            {
                UNITY_SETUP_INSTANCE_ID(input);
                float3 positionWS = TransformObjectToWorld(input.positionOS.xyz);
                float3 normalWS = TransformObjectToWorldNormal(input.normalOS);
                float4 positionCS = TransformWorldToHClip(ApplyShadowBias(positionWS, normalWS, _LightDirection));
            #if UNITY_REVERSED_Z
                positionCS.z = min(positionCS.z, UNITY_NEAR_CLIP_VALUE);
            #else
                positionCS.z = max(positionCS.z, UNITY_NEAR_CLIP_VALUE);
            #endif
                return positionCS;
            }

            half4 ShadowFrag() : SV_Target
            {
                return 0;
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
            #pragma multi_compile_instancing

            struct DepthAttributes
            {
                float4 positionOS : POSITION;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            float4 DepthVert(DepthAttributes input) : SV_POSITION
            {
                UNITY_SETUP_INSTANCE_ID(input);
                return TransformObjectToHClip(input.positionOS.xyz);
            }

            half DepthFrag() : SV_Target
            {
                return 0;
            }
            ENDHLSL
        }
    }
}
