// The fog-of-war sheet with a soft edge. The fog texture has one texel per tile; drawn bilinear it shows the tile
// grid as a jagged, blocky edge. This shader reads it with a 3 x 3 tent filter about one texel wide and a small
// world-space noise warp, so the edge is soft and a little ragged. The fog data does not change: only how it is drawn.
// Hand-written for URP 17 (Unity 6.3). Queue 2900, as the Sprites material it replaces.
Shader "Rts/FogSoft"
{
    Properties
    {
        _MainTex ("Fog texels (rgb haze, a strength)", 2D) = "white" {}
        _Color ("Tint", Color) = (1, 1, 1, 1)
    }

    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Transparent" "Queue" = "Transparent-100" "IgnoreProjector" = "True" }

        Pass
        {
            Name "FogSoft"
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            Cull Off

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _MainTex_ST;
                float4 _MainTex_TexelSize;
                half4 _Color;
            CBUFFER_END

            TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);

            struct Attributes
            {
                float4 positionOS : POSITION;
                float2 uv : TEXCOORD0;
                half4 color : COLOR;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float2 uv : TEXCOORD0;
                float2 xz : TEXCOORD1;
                half4 color : COLOR;
            };

            float Hash21(float2 p)
            {
                p = frac(p * float2(123.34, 456.21));
                p += dot(p, p + 45.32);
                return frac(p.x * p.y);
            }

            float VNoise(float2 p)
            {
                float2 i = floor(p);
                float2 f = frac(p);
                f = f * f * (3.0 - 2.0 * f);
                float a = Hash21(i), b = Hash21(i + float2(1, 0)), c = Hash21(i + float2(0, 1)), d = Hash21(i + float2(1, 1));
                return lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y);
            }

            Varyings Vert(Attributes input)
            {
                Varyings output;
                VertexPositionInputs position = GetVertexPositionInputs(input.positionOS.xyz);
                output.positionCS = position.positionCS;
                output.uv = input.uv;
                output.xz = position.positionWS.xz;
                output.color = input.color * _Color;
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float2 texel = _MainTex_TexelSize.xy;
                // A ragged edge: the read point moves by up to half a texel with a slow noise.
                float2 warp = float2(VNoise(input.xz * 0.45), VNoise(input.xz * 0.45 + 7.7)) - 0.5;
                float2 uv = input.uv + warp * texel;
                half4 sum = 0;
                for (int y = -1; y <= 1; y++)
                {
                    for (int x = -1; x <= 1; x++)
                    {
                        half w = (x == 0 ? 2.0h : 1.0h) * (y == 0 ? 2.0h : 1.0h);
                        sum += SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, uv + float2(x, y) * texel * 0.85) * w;
                    }
                }
                return sum / 16.0h * input.color;
            }
            ENDHLSL
        }
    }
}
