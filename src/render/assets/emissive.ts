// glTF emission in Babylon.js's StandardMaterial. Plain data only, no engine imports, so that tests run it.
//
// glTF: emission = emissiveFactor * emissiveTexture, both linear. StandardMaterial adds instead: its shader computes
// emissiveColor + texture * texture.level. So with a texture the colour must be black and the factor goes into the
// texture's level, which is one number: a factor with three different channels cannot be expressed exactly.

/** Linear to gamma: StandardMaterial lights in gamma space, glTF colour factors and vertex colours are linear. */
export const LINEAR_TO_GAMMA = 1 / 2.2;

export type EmissiveSetup = {
  /** StandardMaterial.emissiveColor, in gamma space. */
  color: [number, number, number];
  /** The emissive texture's level, or null when the material shows no emissive texture. */
  textureLevel: number | null;
  /** Set when the setup only approximates the file's material. */
  warning: string | null;
};

/** How to show a glTF material's emission. `factor` is glTF's linear emissiveFactor. */
export function emissiveSetup(factor: readonly [number, number, number], hasTexture: boolean, materialName: string): EmissiveSetup {
  const gamma = factor.map((value) => Math.pow(value, LINEAR_TO_GAMMA)) as [number, number, number];
  if (!hasTexture) return { color: gamma, textureLevel: null, warning: null };
  const brightest = Math.max(...factor);
  // A zero factor turns the texture off: glTF multiplies by it.
  if (brightest === 0) return { color: [0, 0, 0], textureLevel: null, warning: null };
  const grey = factor[0] === factor[1] && factor[1] === factor[2];
  return {
    color: [0, 0, 0],
    textureLevel: Math.pow(brightest, LINEAR_TO_GAMMA),
    warning: grey
      ? null
      : `emissive factor (${factor.join(', ')}) of material "${materialName}" is not grey; its texture glows with the brightest channel`,
  };
}
