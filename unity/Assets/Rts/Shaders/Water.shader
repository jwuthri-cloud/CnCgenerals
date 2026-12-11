// The water of the match: a see-through surface whose colour follows the depth (the ground heights come in a
// texture), two scrolled wave normal maps, a sun glint, a sky tint at grazing angles, foam along the shore, and the
// scene fog. Drawn before the fog-of-war sheet (queue 2800 < 2900), so the fog still darkens it.
// Hand-written for URP 17 (Unity 6.3).
Shader "Rts/Water"
{
    Properties
    {
        _HeightMap ("Ground corner heights (r, world units)", 2D) = "black" {}
        _WaveMap ("Wave normal map", 2D) = "bump" {}
        _MapSize ("Map size in world units (x, z)", Vector) = (128, 128, 0, 0)
        _WaterY ("Water height", Float) = 0
        _ShallowColor ("Shallow colour", Color) = (0.22, 0.5, 0.48, 1)
        _DeepColor ("Deep colour", Color) = (0.04, 0.17, 0.27, 1)
        _SkyColor ("Sky reflection", Color) = (0.62, 0.74, 0.82, 1)
        _FoamColor ("Foam", Color) = (0.92, 0.95, 0.93, 1)
    }

    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Transparent" "Queue" = "Transparent-200" }

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            Cull Back

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile_fog

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _HeightMap_ST;
                float4 _WaveMap_ST;
                float4 _MapSize;
                float _WaterY;
                half4 _ShallowColor;
                half4 _DeepColor;
                half4 _SkyColor;
                half4 _FoamColor;
            CBUFFER_END

            TEXTURE2D(_HeightMap); SAMPLER(sampler_HeightMap);
            TEXTURE2D(_WaveMap); SAMPLER(sampler_WaveMap);

            struct Attributes
            {
                float4 positionOS : POSITION;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float fogFactor : TEXCOORD1;
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                VertexPositionInputs position = GetVertexPositionInputs(input.positionOS.xyz);
                output.positionCS = position.positionCS;
                output.positionWS = position.positionWS;
                output.fogFactor = ComputeFogFactor(position.positionCS.z);
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float2 xz = input.positionWS.xz;
                // Corner c of the height texture sits at world c: the texel centre of corner c is (c + 0.5) / (size + 1).
                float2 huv = (clamp(xz, 0, _MapSize.xy) + 0.5) / (_MapSize.xy + 1.0);
                float groundY = SAMPLE_TEXTURE2D(_HeightMap, sampler_HeightMap, huv).r;
                float depth = max(0, _WaterY - groundY);
                float t = _Time.y;

                half3 n1 = UnpackNormal(SAMPLE_TEXTURE2D(_WaveMap, sampler_WaveMap, xz * 0.09 + t * float2(0.021, 0.013)));
                half3 n2 = UnpackNormal(SAMPLE_TEXTURE2D(_WaveMap, sampler_WaveMap, xz * 0.21 - t * float2(0.016, 0.027)));
                half2 slope = (n1.xy + n2.xy) * 0.5h;
                float3 n = normalize(float3(slope.x, 1.0, slope.y));

                Light light = GetMainLight(TransformWorldToShadowCoord(input.positionWS));
                float3 v = GetWorldSpaceNormalizeViewDir(input.positionWS);
                float3 h = normalize(light.direction + v);
                half shadow = lerp(0.55h, 1.0h, light.shadowAttenuation);

                half deep = saturate(depth / 3.5);
                half3 body = lerp(_ShallowColor.rgb, _DeepColor.rgb, deep);
                half3 color = body * (SampleSH(n) * 0.6h + light.color * saturate(dot(n, light.direction)) * 0.55h * shadow);
                half fresnel = pow(1.0h - saturate(dot(n, v)), 4.0h);
                color = lerp(color, _SkyColor.rgb, fresnel * 0.55h);
                color += light.color * pow(saturate(dot(n, h)), 220.0h) * 3.0h * shadow;

                // Foam: a broken band where the water is shallow, moving with the waves, and a thin line at the edge.
                half edge = 1.0h - saturate(depth / 0.28);
                half grain = SAMPLE_TEXTURE2D(_WaveMap, sampler_WaveMap, xz * 0.45 + t * float2(0.03, -0.02)).r;
                half foam = saturate(edge * 1.5h - grain * 1.2h) * 0.7h + smoothstep(0.9h, 1.0h, edge) * 0.5h;
                foam = saturate(foam);
                color = lerp(color, _FoamColor.rgb * (0.6h + 0.4h * shadow), foam * 0.7h);

                half alpha = lerp(0.42h, 0.93h, saturate(depth / 1.4));
                alpha = max(alpha, foam * 0.75h);
                color = MixFog(color, input.fogFactor);
                return half4(color, alpha);
            }
            ENDHLSL
        }
    }
}
