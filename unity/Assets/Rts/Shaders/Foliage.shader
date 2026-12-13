// Leaves and grass: a CC0 photo texture with alpha, cut out (alpha to coverage with the pipeline's MSAA, so the cut
// edge is smooth), lit on both faces. Canopy mode: the leaf texture is projected on the dominant object axis (the
// mesh needs no uv) and the mesh normals point out of the crown, so a crown lights like one soft mass. Card mode
// (_CARD): grass tufts on uv0, normals up. Tree mode (_TREE): the leaf cards of a tree model, its atlas on uv0, the mesh
// normals kept. The vertex colour's red is the ambient occlusion baked by PropsView. Each
// instance gets its own shade from its position. Drawn with Graphics.RenderMeshInstanced. Hand-written for URP 17.
Shader "Rts/Foliage"
{
    Properties
    {
        _BaseMap ("Leaves (rgb colour, a coverage)", 2D) = "white" {}
        _BaseColor ("Tint", Color) = (1, 1, 1, 1)
        _TintA ("Instance shade A", Color) = (1, 1, 1, 1)
        _TintB ("Instance shade B", Color) = (1, 1, 1, 1)
        _Cutoff ("Alpha cut", Range(0, 1)) = 0.45
        _Tiling ("World units per repeat (canopy)", Float) = 1.4
        _Translucency ("Light through the leaves", Range(0, 1)) = 0.35
        [Toggle(_CARD)] _Card ("Card on uv0", Float) = 0
    }

    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "TransparentCutout" "Queue" = "AlphaTest" }
        Cull Off

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

        CBUFFER_START(UnityPerMaterial)
            float4 _BaseMap_ST;
            half4 _BaseColor;
            half4 _TintA;
            half4 _TintB;
            half _Cutoff;
            float _Tiling;
            half _Translucency;
        CBUFFER_END

        TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);

        float3 ObjectScale()
        {
            return float3(length(UNITY_MATRIX_M._m00_m10_m20), length(UNITY_MATRIX_M._m01_m11_m21), length(UNITY_MATRIX_M._m02_m12_m22));
        }

        // The leaf texture at an object position: on the axis the normal faces most (no blend, so the cut stays sharp).
        half4 SampleLeaves(float3 p, float3 n, float2 uv)
        {
        #if defined(_CARD) || defined(_TREE)
            return SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, uv);
        #else
            float3 a = abs(n);
            float2 tuv = a.x > a.y && a.x > a.z ? p.zy : (a.y > a.z ? p.xz + 0.37 : p.xy + 0.71);
            return SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, tuv);
        #endif
        }

        float3 LeafPos(float3 positionOS)
        {
            return positionOS * ObjectScale() / _Tiling;
        }
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            AlphaToMask On

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma shader_feature_local _CARD
            #pragma multi_compile_local _ _TREE
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_instancing
            #pragma multi_compile_fog

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
                float4 color : COLOR;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float3 normalWS : TEXCOORD1;
                float3 leafPos : TEXCOORD2;
                float3 normalOS : TEXCOORD3;
                float2 uv : TEXCOORD4;
                half4 tint : TEXCOORD5;   // rgb the instance shade, a the baked occlusion
                float fogFactor : TEXCOORD6;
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
                output.normalWS = TransformObjectToWorldNormal(input.normalOS);
                output.leafPos = LeafPos(input.positionOS.xyz);
                output.normalOS = input.normalOS;
                output.uv = input.uv;
                float3 origin = UNITY_MATRIX_M._m03_m13_m23;
                half pick = frac(sin(dot(origin.xz, float2(12.9898, 78.233))) * 43758.5453);
                output.tint = half4(lerp(_TintA.rgb, _TintB.rgb, pick) * _BaseColor.rgb, input.color.r);
                output.fogFactor = ComputeFogFactor(position.positionCS.z);
                return output;
            }

            half4 Frag(Varyings input, FRONT_FACE_TYPE face : FRONT_FACE_SEMANTIC) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                half4 leaves = SampleLeaves(input.leafPos, input.normalOS, input.uv);
                // Sharpened alpha: with alpha to coverage the edge is anti-aliased instead of dithered.
                half alpha = saturate((leaves.a - _Cutoff) / max(fwidth(leaves.a), 1e-4h) + 0.5h);
                clip(leaves.a - _Cutoff * 0.5h);

                float3 n = normalize(input.normalWS) * (IS_FRONT_VFACE(face, 1.0, -1.0));
            #if defined(_CARD)
                n = float3(0, 1, 0);
            #endif
                half occlusion = input.tint.a;
                half3 albedo = leaves.rgb * input.tint.rgb * lerp(0.55h, 1.0h, occlusion);

                InputData inputData = (InputData)0;
                inputData.positionWS = input.positionWS;
                inputData.positionCS = input.positionCS;
                inputData.normalWS = n;
                inputData.viewDirectionWS = GetWorldSpaceNormalizeViewDir(input.positionWS);
                inputData.shadowCoord = TransformWorldToShadowCoord(input.positionWS);
                inputData.bakedGI = SampleSH(n);
                inputData.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(input.positionCS);
                inputData.shadowMask = half4(1, 1, 1, 1);

                SurfaceData surface = (SurfaceData)0;
                surface.albedo = albedo;
                surface.smoothness = 0.08;
                surface.occlusion = occlusion;
                surface.alpha = alpha;
                surface.normalTS = half3(0, 0, 1);
                half4 color = UniversalFragmentPBR(inputData, surface);

                // Light through the leaves: the sun from behind brightens the thin edges.
                Light sun = GetMainLight(inputData.shadowCoord);
                half back = saturate(dot(-inputData.viewDirectionWS, sun.direction) * 0.5h + 0.5h);
                color.rgb += albedo * sun.color * sun.shadowAttenuation * back * back * _Translucency * occlusion;
                color.rgb = MixFog(color.rgb, input.fogFactor);
                color.a = alpha;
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
            #pragma shader_feature_local _CARD
            #pragma multi_compile_local _ _TREE
            #pragma multi_compile_instancing

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"

            float3 _LightDirection;

            struct ShadowAttributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct ShadowVaryings
            {
                float4 positionCS : SV_POSITION;
                float3 leafPos : TEXCOORD0;
                float3 normalOS : TEXCOORD1;
                float2 uv : TEXCOORD2;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            ShadowVaryings ShadowVert(ShadowAttributes input)
            {
                ShadowVaryings output;
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_TRANSFER_INSTANCE_ID(input, output);
                float3 positionWS = TransformObjectToWorld(input.positionOS.xyz);
                float3 normalWS = TransformObjectToWorldNormal(input.normalOS);
                float4 positionCS = TransformWorldToHClip(ApplyShadowBias(positionWS, normalWS, _LightDirection));
            #if UNITY_REVERSED_Z
                positionCS.z = min(positionCS.z, UNITY_NEAR_CLIP_VALUE);
            #else
                positionCS.z = max(positionCS.z, UNITY_NEAR_CLIP_VALUE);
            #endif
                output.positionCS = positionCS;
                output.leafPos = LeafPos(input.positionOS.xyz);
                output.normalOS = input.normalOS;
                output.uv = input.uv;
                return output;
            }

            half4 ShadowFrag(ShadowVaryings input) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                clip(SampleLeaves(input.leafPos, input.normalOS, input.uv).a - _Cutoff);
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
            #pragma shader_feature_local _CARD
            #pragma multi_compile_local _ _TREE
            #pragma multi_compile_instancing

            struct DepthAttributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct DepthVaryings
            {
                float4 positionCS : SV_POSITION;
                float3 leafPos : TEXCOORD0;
                float3 normalOS : TEXCOORD1;
                float2 uv : TEXCOORD2;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            DepthVaryings DepthVert(DepthAttributes input)
            {
                DepthVaryings output;
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_TRANSFER_INSTANCE_ID(input, output);
                output.positionCS = TransformObjectToHClip(input.positionOS.xyz);
                output.leafPos = LeafPos(input.positionOS.xyz);
                output.normalOS = input.normalOS;
                output.uv = input.uv;
                return output;
            }

            half DepthFrag(DepthVaryings input) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(input);
                clip(SampleLeaves(input.leafPos, input.normalOS, input.uv).a - _Cutoff);
                return 0;
            }
            ENDHLSL
        }
    }
}
