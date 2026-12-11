// The "camera feed" of the selected unit's live portrait (a RawImage of the HUD): a dark studio backdrop where the
// render is clear, a warm half-desaturated picture with a slight colour fringe, scan lines, a slow rolling band,
// grain and a vignette. Hand-written for URP 17 (Unity 6.3), for uGUI on a "screen space, camera" canvas.
Shader "Rts/HudFeed"
{
    Properties
    {
        [PerRendererData] _MainTex ("Render", 2D) = "black" {}
        _Desat ("Desaturation", Float) = 0.55
        _Fringe ("Colour fringe, uv", Float) = 0.0022
        _Scan ("Scan line depth", Float) = 0.14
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
            Name "HudFeed"

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Color.hlsl"

            TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);

            CBUFFER_START(UnityPerMaterial)
                float4 _MainTex_ST;
                float _Desat;
                float _Fringe;
                float _Scan;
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
                #if !defined(UNITY_COLORSPACE_GAMMA)
                output.color.rgb = SRGBToLinear(output.color.rgb);
                #endif
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float2 uv = input.uv;
                half4 centre = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, uv);
                half red = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, uv + float2(_Fringe, 0)).r;
                half blue = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, uv - float2(_Fringe, 0)).b;
                half3 picture = half3(red, centre.g, blue);
                half grey = dot(picture, half3(0.299, 0.587, 0.114));
                picture = lerp(picture, grey * half3(1.0, 0.96, 0.88), _Desat);

                // The studio: dark warm grey, lighter towards the top, a faint floor line.
                half3 studio = lerp(half3(0.010, 0.010, 0.011), half3(0.040, 0.038, 0.034), uv.y);
                studio += 0.012 * smoothstep(0.004, 0.0, abs(uv.y - 0.3));
                half3 colour = lerp(studio, picture, saturate(centre.a));

                float scale = _ScaledScreenParams.y / 1080.0;
                float period = max(2.0, round(2.0 * scale));
                colour *= 1.0 - _Scan * step(period - 1.0, fmod(input.positionCS.y, period));
                float band = frac(uv.y - _Time.y * 0.12);
                colour += 0.025 * smoothstep(0.0, 0.05, band) * smoothstep(0.14, 0.05, band);
                colour += (Ign(input.positionCS.xy + frac(_Time.y * 11.0) * 131.0) - 0.5) * 0.03;
                float2 d = uv - 0.5;
                colour *= saturate(1.0 - dot(d, d) * 1.3);
                return half4(max(colour, 0.0) * input.color.rgb, input.color.a);
            }
            ENDHLSL
        }
    }
}
