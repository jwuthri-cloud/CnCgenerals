// The frosted glass of the HUD panels (HudSkin.Glass). Each pixel blurs the opaque picture of the scene behind it
// (URP's _CameraOpaqueTexture, which the match camera asks for) with 16 taps on a golden-angle spiral, turned by a
// per-pixel noise so the blur reads as frost and not as rings. The blur is darkened and mixed with the item colour,
// then gets faint scan lines, a little grain and a sheen near the top edge (the red channel of the mask sprite).
// The sprite's alpha cuts the panel's shape; the vertex alpha fades the whole panel.
// Hand-written for URP 17 (Unity 6.3), for uGUI on a "screen space, camera" canvas.
Shader "Rts/HudGlass"
{
    Properties
    {
        [PerRendererData] _MainTex ("Shape (a) and sheen (r)", 2D) = "white" {}
        _Blur ("Blur radius, pixels at 1080 lines", Float) = 22
        _Keep ("Brightness of the blurred scene", Float) = 0.3
        _Mix ("Share of the item colour", Float) = 0.62
        _Scan ("Scan line depth", Float) = 0.04
        _Grain ("Grain", Float) = 0.012
        _Sheen ("Sheen strength", Float) = 0.05
    }

    SubShader
    {
        Tags { "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" "PreviewType" = "Plane" "RenderPipeline" = "UniversalPipeline" }
        Cull Off
        ZWrite Off
        ZTest [unity_GUIZTestMode]
        Blend SrcAlpha OneMinusSrcAlpha

        Pass
        {
            Name "HudGlass"

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Color.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareOpaqueTexture.hlsl"

            TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);

            CBUFFER_START(UnityPerMaterial)
                float4 _MainTex_ST;
                float _Blur;
                float _Keep;
                float _Mix;
                float _Scan;
                float _Grain;
                float _Sheen;
            CBUFFER_END

            struct Attributes
            {
                float4 positionOS : POSITION;
                float4 color : COLOR;
                float2 uv : TEXCOORD0;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                half4 color : COLOR;
                float2 uv : TEXCOORD0;
            };

            // Interleaved gradient noise (Jimenez 2014): 0 to 1 per pixel.
            float Ign(float2 p)
            {
                return frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715))));
            }

            Varyings Vert(Attributes input)
            {
                Varyings output;
                output.positionCS = TransformObjectToHClip(input.positionOS.xyz);
                output.uv = input.uv;
                output.color = input.color;
                // The canvas sends sRGB vertex colours (Canvas.vertexColorAlwaysGammaSpace).
                #if !defined(UNITY_COLORSPACE_GAMMA)
                output.color.rgb = SRGBToLinear(output.color.rgb);
                #endif
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                half4 shape = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, input.uv);
                float2 uv = GetNormalizedScreenSpaceUV(input.positionCS);
                float scale = _ScaledScreenParams.y / 1080.0;
                float2 texel = 1.0 / _ScaledScreenParams.xy;
                float radius = _Blur * scale;
                float spin = Ign(input.positionCS.xy) * 6.2831853;

                half3 sum = SampleSceneColor(uv);
                UNITY_UNROLL
                for (int k = 1; k <= 16; k++)
                {
                    float angle = spin + k * 2.3999632;
                    float r = radius * sqrt(k / 16.0);
                    sum += SampleSceneColor(uv + float2(cos(angle), sin(angle)) * r * texel);
                }
                half3 blur = sum / 17.0;

                half3 colour = lerp(blur * _Keep, input.color.rgb, _Mix);
                // One dark line every three pixels at 1080 lines (more at higher resolutions).
                float period = max(2.0, round(3.0 * scale));
                colour *= 1.0 - _Scan * step(period - 1.0, fmod(input.positionCS.y, period));
                colour += shape.r * _Sheen;
                colour += (Ign(input.positionCS.xy + frac(_Time.y * 7.0) * 97.0) - 0.5) * _Grain;
                return half4(max(colour, 0.0), shape.a * input.color.a);
            }
            ENDHLSL
        }
    }
}
