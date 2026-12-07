// The army colour of a model in team mode "tint" (docs/spike/asset-spec.md, section 10.3). Plain data only, no engine
// imports, so that tests run it. The formula exists twice, as a TypeScript function and as GLSL text for
// TeamTintPlugin; both are built from the constants below, so they cannot drift apart.
//
//   tint(surface, army, strength) = mix(surface, army * min(1, luma(surface) * TINT_GAIN), strength)
//
// A plain multiply would turn a dark or strongly coloured model (olive, tan) into mud, and the three armies would
// look alike. The luma factor keeps dark parts (tyres, windows) dark. Colours are in gamma space, where
// StandardMaterial lights.

type Rgb = readonly [number, number, number];

/** How much the surface's brightness is raised before it scales the army colour. */
export const TINT_GAIN = 2;

/** Weights of luma(c) = dot(c, LUMA_WEIGHTS) (ITU-R BT.601). */
const LUMA_WEIGHTS: Rgb = [0.299, 0.587, 0.114];

/** The shown colour of a surface tinted with an army colour; `strength` is 0 (surface) to 1 (army colour only). */
export function tintColor(surface: Rgb, army: Rgb, strength: number): [number, number, number] {
  const luma = surface[0] * LUMA_WEIGHTS[0] + surface[1] * LUMA_WEIGHTS[1] + surface[2] * LUMA_WEIGHTS[2];
  const shade = Math.min(1, luma * TINT_GAIN);
  const mix = (s: number, a: number): number => s + (a * shade - s) * strength;
  return [mix(surface[0], army[0]), mix(surface[1], army[1]), mix(surface[2], army[2])];
}

/** A number as a GLSL float literal: GLSL ES rejects "2" where a float is expected. */
function glslFloat(value: number): string {
  return Number.isInteger(value) ? value.toFixed(1) : String(value);
}

/**
 * The formula as a GLSL expression of type vec3. The arguments are GLSL expressions: `surface` and `army` of type
 * vec3, `strength` of type float. `surface` appears twice, so it should be a variable, not a computation.
 */
export function tintGlsl(surface: string, army: string, strength: string): string {
  const weights = `vec3(${LUMA_WEIGHTS.map(glslFloat).join(', ')})`;
  return `mix(${surface}, ${army} * min(1.0, dot(${surface}, ${weights}) * ${glslFloat(TINT_GAIN)}), ${strength})`;
}
