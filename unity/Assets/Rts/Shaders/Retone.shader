// A blit that repaints the bright orange and red panels of the sci-fi building textures as light sand and concrete,
// and takes some colour out of everything else, so the structures sit with the realistic vehicles. LookModels blits each
// colour texture of a structure through it once. LookModels.Retone (C#) does the same to flat colours.
Shader "Hidden/Rts/Retone"
{
    Properties
    {
        _MainTex ("Source", 2D) = "white" {}
        _Olive ("Target (hue, saturation share, value; w 1 lifts the value toward z)", Vector) = (0.11, 0.32, 0.82, 1)
        _Desaturate ("Desaturate the rest", Range(0, 1)) = 0.3
    }

    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" }
        ZTest Always ZWrite Off Cull Off

        Pass
        {
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Color.hlsl"

            TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);
            float4 _Olive;
            float _Desaturate;

            struct Attributes { float4 positionOS : POSITION; float2 uv : TEXCOORD0; };
            struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                output.positionCS = TransformObjectToHClip(input.positionOS.xyz);
                output.uv = input.uv;
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                half4 source = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, input.uv);
                // In display space, as the artist saw it.
                half3 c = LinearToSRGB(source.rgb);
                half3 hsv = RgbToHsv(c);
                // Orange and red (hue 0.96 to 0.13), saturated: the trim to repaint.
                half hue = hsv.x > 0.5h ? hsv.x - 1.0h : hsv.x;
                half warm = (1.0h - smoothstep(0.05h, 0.1h, abs(hue - 0.06h))) * smoothstep(0.3h, 0.55h, hsv.y);
                // Value: the source's own, scaled (w 0), or lifted toward z keeping some of its shading (w 1).
                half value = lerp(hsv.z * _Olive.z, lerp(_Olive.z, hsv.z, 0.35h), _Olive.w);
                half3 olive = HsvToRgb(half3(_Olive.x, _Olive.y * hsv.y, value));
                half grey = dot(c, half3(0.299h, 0.587h, 0.114h));
                half3 rest = lerp(c, grey.xxx, _Desaturate);
                c = lerp(rest, olive, warm);
                return half4(SRGBToLinear(c), source.a);
            }
            ENDHLSL
        }
    }
}
