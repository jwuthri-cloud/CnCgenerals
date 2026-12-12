// The ground of the match: three tiled CC0 texture sets (grass, dirt, rock) mixed per pixel by the map's blend
// weights (MapRender.blend: red grass, green dirt, blue rock), with rock on steep slopes, a second dirt set to break
// up the repeats, and URP main-light lighting with shadows. On top: the look mask of MapShape (roads, ruts, craters,
// forest floor, from a leaf-litter set), a sand band at the waterline (a sand set), layered cliff rock on steep faces
// (projected on the side planes, so it does not stretch), a haze past the map edge (the skirt uses this material too),
// and the scene fog. Hand-written for URP 17 (Unity 6.3).
Shader "Rts/GroundSplat"
{
    Properties
    {
        _BlendMap ("Blend weights (r grass, g dirt, b rock)", 2D) = "red" {}
        _GrassColor ("Grass colour", 2D) = "white" {}
        _GrassNormal ("Grass normal", 2D) = "bump" {}
        _MeadowColor ("Meadow colour (sparse grass on soil)", 2D) = "white" {}
        _MeadowNormal ("Meadow normal", 2D) = "bump" {}
        _DryGrassColor ("Withered grass colour", 2D) = "white" {}
        _DryGrassNormal ("Withered grass normal", 2D) = "bump" {}
        _CrackColor ("Cracked dry earth colour", 2D) = "white" {}
        _CrackNormal ("Cracked dry earth normal", 2D) = "bump" {}
        _BurnColor ("Burnt ground", 2D) = "white" {}
        _DirtColor ("Dirt colour", 2D) = "white" {}
        _DirtNormal ("Dirt normal", 2D) = "bump" {}
        _GravelColor ("Gravel colour", 2D) = "white" {}
        _GravelNormal ("Gravel normal", 2D) = "bump" {}
        _RockColor ("Rock colour", 2D) = "white" {}
        _RockNormal ("Rock normal", 2D) = "bump" {}
        _CliffColor ("Cliff colour", 2D) = "white" {}
        _CliffNormal ("Cliff normal", 2D) = "bump" {}
        _LeavesColor ("Forest floor colour", 2D) = "white" {}
        _LeavesNormal ("Forest floor normal", 2D) = "bump" {}
        _SandColor ("Shore sand colour", 2D) = "white" {}
        _Tiling ("World units per repeat", Float) = 6
        _BaseColor ("Tint", Color) = (1, 1, 1, 1)
        _Smoothness ("Smoothness", Range(0, 1)) = 0.12
        _NormalStrength ("Normal strength", Range(0, 2)) = 1
        _LookMask ("Look mask (r road, g ruts, b craters, a forest floor)", 2D) = "black" {}
        _WaterY ("Water height", Float) = -100
        _MapSize ("Map size in world units (x, z)", Vector) = (128, 128, 0, 0)
        _HazeColor ("Haze past the map edge", Color) = (0.62, 0.68, 0.72, 1)
        _PaveMix ("Paving: 0 desert khaki dirt, 1 grey paving (a city)", Range(0, 1)) = 0
        _PaveTint ("Paving tint", Color) = (0.62, 0.63, 0.65, 1)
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
            half _PaveMix;
            half4 _PaveTint;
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
            TEXTURE2D(_MeadowColor); TEXTURE2D(_MeadowNormal);
            TEXTURE2D(_DryGrassColor); TEXTURE2D(_DryGrassNormal);
            TEXTURE2D(_CrackColor); TEXTURE2D(_CrackNormal);
            TEXTURE2D(_BurnColor);
            TEXTURE2D(_DirtColor); TEXTURE2D(_DirtNormal);
            TEXTURE2D(_GravelColor); TEXTURE2D(_GravelNormal);
            TEXTURE2D(_RockColor); TEXTURE2D(_RockNormal);
            TEXTURE2D(_CliffColor); TEXTURE2D(_CliffNormal);
            TEXTURE2D(_LeavesColor); TEXTURE2D(_LeavesNormal);
            TEXTURE2D(_SandColor);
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

            // Value noise in world space (positions stay under a few hundred units, so the float hash holds).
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

            float Fbm(float2 p)
            {
                float sum = 0, amp = 0.5;
                for (int k = 0; k < 4; k++)
                {
                    sum += VNoise(p) * amp;
                    p = p * 2.03 + 17.1;
                    amp *= 0.5;
                }
                return sum / 0.9375;
            }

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
                float2 xz = input.positionWS.xz;
                // The map gives one blend weight per tile. Used as is, bilinear, it smears every border over a tile in a
                // soft diamond. So the weights are only a hint: a world-space noise warps where they are read, and the
                // textures' own light and dark (their "height") decide the border at texel scale, as grass between stones.
                float2 warp = float2(Fbm(xz * 0.31), Fbm(xz * 0.31 + 17.3)) - 0.5;
                half3 weights = SAMPLE_TEXTURE2D(_BlendMap, sampler_BlendMap, input.uv + warp * 1.6 / _MapSize.xy).rgb;
                // Steep ground is rock, whatever the map says.
                half slope = saturate((1.0h - n.y - 0.18h) * 4.0h);
                weights.b = max(weights.b, slope);

                // Two samples of each set, at two scales and turned, mixed by a slow noise: no visible repeat.
                float2 wuv = xz / _Tiling;
                float2 wuv2 = float2(xz.x * 0.8 - xz.y * 0.6, xz.x * 0.6 + xz.y * 0.8) / (_Tiling * 2.3);
                half mixN = smoothstep(0.3h, 0.7h, Fbm(xz * 0.06 + 3.1));
                half4 lawn = lerp(SAMPLE_TEXTURE2D(_GrassColor, sampler_GrassColor, wuv), SAMPLE_TEXTURE2D(_GrassColor, sampler_GrassColor, wuv2), mixN);
                // The open land is dry steppe: withered grass and sparse green tufts on soil, in large patches from a
                // slow noise; dense green grass only in a few lush hollows.
                half meadowMix = smoothstep(0.22h, 0.48h, Fbm(xz * 0.035 + 23.0));
                half dryMix = smoothstep(0.3h, 0.66h, Fbm(xz * 0.05 + 51.0));
                float2 muv = xz / (_Tiling * 1.3);
                half4 meadow = lerp(SAMPLE_TEXTURE2D(_MeadowColor, sampler_GrassColor, muv), SAMPLE_TEXTURE2D(_DryGrassColor, sampler_GrassColor, muv * 0.9),
                    0.25h + 0.6h * dryMix);
                half4 grass = lerp(lawn * half4(0.8h, 0.84h, 0.66h, 1.0h), meadow, meadowMix);
                // Dirt: sandy khaki earth with patches of cracked dry ground.
                half crackMix = smoothstep(0.48h, 0.68h, Fbm(xz * 0.07 + 77.0));
                half4 dirt = lerp(SAMPLE_TEXTURE2D(_DirtColor, sampler_GrassColor, wuv), SAMPLE_TEXTURE2D(_DirtColor, sampler_GrassColor, wuv2), mixN);
                dirt.rgb = lerp(dirt.rgb, SAMPLE_TEXTURE2D(_CrackColor, sampler_GrassColor, xz / 4.0).rgb * half3(1.08h, 0.98h, 0.8h), crackMix * 0.85h);
                // From the photo's orange-brown to a pale khaki: less saturated, a little lighter, less red.
                dirt.rgb = lerp(dot(dirt.rgb, half3(0.3h, 0.59h, 0.11h)).xxx, dirt.rgb, 0.62h) * half3(1.06h, 1.05h, 0.96h);
                half4 rock = lerp(SAMPLE_TEXTURE2D(_RockColor, sampler_GrassColor, wuv * 0.6), SAMPLE_TEXTURE2D(_RockColor, sampler_GrassColor, wuv2 * 0.6), mixN);
                half4 gravel = SAMPLE_TEXTURE2D(_GravelColor, sampler_GrassColor, wuv * 0.8);
                // A city: the dirt and gravel sets become neutral grey paving (off, 0, on the desert maps).
                dirt.rgb = lerp(dirt.rgb, dot(dirt.rgb, half3(0.3h, 0.59h, 0.11h)).xxx * _PaveTint.rgb * 1.6h, _PaveMix);
                gravel.rgb = lerp(gravel.rgb, dot(gravel.rgb, half3(0.3h, 0.59h, 0.11h)).xxx * _PaveTint.rgb * 1.6h, _PaveMix);

                // Height blend: each set's brightness lifts its weight, a fine noise frays the border, and only what
                // is near the top weight shows. A set the map does not have here never shows.
                half3 present = saturate(weights * 6.0h);
                half3 third = half3(0.333h, 0.333h, 0.333h);
                half3 height = half3(dot(grass.rgb, third), dot(dirt.rgb, third), dot(rock.rgb, third));
                half fray = Fbm(xz * 2.7) - 0.5h;
                half3 lifted = (weights + height * 0.6h + half3(fray, -fray, fray * 0.5h) * 0.3h) * present;
                half top = max(lifted.r, max(lifted.g, lifted.b)) - 0.16h;
                weights = max(lifted - top, 0.0h) + 1e-4h;
                weights /= (weights.r + weights.g + weights.b);

                // Dirt broken up by gravel, and large patches of drier and lusher grass, from noise (not a stretched photo).
                half breakup = smoothstep(0.45h, 0.75h, Fbm(xz * 0.11 + 9.7));
                half3 dirtMix = lerp(dirt.rgb, gravel.rgb, breakup * 0.55h);
                half macro = Fbm(xz * 0.018 + 41.0);
                // Large patches of drier and greener grass, muted and warm: khaki scrub, not a lawn.
                half3 grassLit = grass.rgb * 1.08h * lerp(half3(0.94h, 0.92h, 0.84h), half3(1.1h, 1.02h, 0.86h), smoothstep(0.3h, 0.7h, macro));
                grassLit = lerp(dot(grassLit, half3(0.3h, 0.59h, 0.11h)).xxx, grassLit, 0.78h);
                half3 albedo = (grassLit * weights.r + dirtMix * weights.g + rock.rgb * weights.b);
                // A fine grain on top, so close ground keeps crisp detail.
                albedo *= 0.9h + 0.2h * VNoise(xz * 3.3);

                // Steep faces: a layered cliff set on the two side planes, mixed by how much the face looks along x or z.
                half steep = smoothstep(0.22h, 0.5h, 1.0h - n.y);
                float3 p3 = input.positionWS / (_Tiling * 1.3);
                half2 side = pow(abs(n.xz), 4.0h);
                side /= (side.x + side.y + 1e-4h);
                half3 cliff = SAMPLE_TEXTURE2D(_CliffColor, sampler_GrassColor, p3.zy).rgb * side.x
                    + SAMPLE_TEXTURE2D(_CliffColor, sampler_GrassColor, p3.xy).rgb * side.y;
                albedo = lerp(albedo, cliff * half3(0.92h, 0.9h, 0.86h), steep);

                // The look mask (MapShape): forest floor, roads with wheel ruts, old craters. It fades out past the edge.
                float outside = length(max(0, abs(input.uv - 0.5) - 0.5) * _MapSize.xy);
                half4 look = SAMPLE_TEXTURE2D(_LookMask, sampler_LookMask, input.uv) * (1.0h - saturate(outside * 0.5));
                // Leaf litter, muted from its bright autumn yellow to a dark brown-olive, over dark soil.
                half3 leaves = SAMPLE_TEXTURE2D(_LeavesColor, sampler_GrassColor, wuv * 1.7).rgb;
                leaves = lerp(dot(leaves, third).xxx, leaves, 0.5h) * half3(0.66h, 0.58h, 0.42h);
                half3 floorColor = lerp(dirt.rgb * half3(0.5h, 0.45h, 0.36h), leaves, 0.8h);
                albedo = lerp(albedo, floorColor, look.a * 0.75h);
                half3 roadColor = lerp(gravel.rgb, dirt.rgb, 0.4h) * half3(1.02h, 0.95h, 0.84h);
                albedo = lerp(albedo, roadColor, look.r * 0.92h);
                albedo *= 1.0h - 0.38h * look.g;
                half scorch = saturate(look.b * 2.0h - 1.0h);
                half rim = look.b < 0.5h ? look.b * 2.0h : 0.0h;
                albedo = lerp(albedo, dirt.rgb * 1.05h, rim * 0.55h);
                half3 burnt = SAMPLE_TEXTURE2D(_BurnColor, sampler_GrassColor, xz / 2.5).rgb * 0.7h;
                albedo = lerp(albedo, burnt, scorch * 0.9h);

                // The shore: a pale sand band just above the water, wet and dark at the waterline, murky below it.
                float y = input.positionWS.y;
                // The sand runs on under the shallow water, so the lake bed near the shore shows through it.
                half sand = smoothstep(_WaterY - 1.6, _WaterY - 0.4, y) * (1.0 - smoothstep(_WaterY + 0.5, _WaterY + 1.7, y));
                half3 sandColor = lerp(SAMPLE_TEXTURE2D(_SandColor, sampler_GrassColor, wuv * 1.3).rgb,
                    SAMPLE_TEXTURE2D(_SandColor, sampler_GrassColor, wuv2 * 1.3).rgb, mixN) * 1.05h;
                albedo = lerp(albedo, sandColor, sand * 0.8h);
                half wet = 1.0h - smoothstep(_WaterY - 0.05, _WaterY + 0.55, y);
                albedo *= lerp(1.0h, 0.58h, wet);
                albedo *= lerp(1.0h, 0.55h, saturate((_WaterY - y) * 0.4));
                half smoothness = lerp(_Smoothness, 0.6h, wet);

                // Past the map edge the land falls into a haze, so the playable ground reads at a glance.
                albedo *= lerp(1.0h, 0.62h, saturate(outside / 5.0));
                albedo = lerp(albedo, _HazeColor.rgb, saturate(outside / 110.0) * 0.6h);
                albedo *= _BaseColor.rgb;

                half3 meadowN = lerp(Unpack(TEXTURE2D_ARGS(_MeadowNormal, sampler_GrassColor), muv), Unpack(TEXTURE2D_ARGS(_DryGrassNormal, sampler_GrassColor), muv * 0.9), 0.25h + 0.6h * dryMix);
                half3 grassN = lerp(Unpack(TEXTURE2D_ARGS(_GrassNormal, sampler_GrassColor), wuv), meadowN, meadowMix);
                half3 dirtN = lerp(Unpack(TEXTURE2D_ARGS(_DirtNormal, sampler_GrassColor), wuv), Unpack(TEXTURE2D_ARGS(_CrackNormal, sampler_GrassColor), xz / 4.0), crackMix * 0.85h);
                half3 tn = grassN * weights.r
                    + dirtN * weights.g
                    + Unpack(TEXTURE2D_ARGS(_RockNormal, sampler_GrassColor), wuv * 0.6) * weights.b;
                tn = lerp(tn, Unpack(TEXTURE2D_ARGS(_LeavesNormal, sampler_GrassColor), wuv * 1.7), look.a * 0.75h);
                // Tangent space of the world xz mapping: u along +x, v along +z.
                float3 t = normalize(float3(1, 0, 0) - n * n.x);
                float3 b = cross(t, n);
                float3 normalWS = normalize(t * tn.x + b * tn.y + n * tn.z);
                // The cliff's normal maps on the side planes (whiteout-style: their xy added to the face normal).
                half3 cnx = Unpack(TEXTURE2D_ARGS(_CliffNormal, sampler_GrassColor), p3.zy);
                half3 cnz = Unpack(TEXTURE2D_ARGS(_CliffNormal, sampler_GrassColor), p3.xy);
                float3 cliffN = normalize(n + float3(0, cnx.y, cnx.x) * side.x + float3(cnz.x, cnz.y, 0) * side.y);
                normalWS = normalize(lerp(normalWS, cliffN, steep));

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
