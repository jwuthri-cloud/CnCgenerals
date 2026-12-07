// Army colour on a model in team mode "tint" (docs/spike/asset-spec.md, section 10.3): each thin instance carries
// its army colour in its own attribute, and the fragment shader mixes it into the surface colour with the formula of
// team-tint.ts, before lighting, so the model keeps its shading. Built like MatchFogPlugin (src/render/match/fog-plugin.ts).
//
// Why not Babylon's own instance colour (thin-instance kind "color"): it multiplies the surface, which turns a dark or
// strongly coloured model into mud. A mesh of a "tint" group must therefore not carry the "color" kind as well.
// The shadow depth pass builds its own shader without material plugins, so it neither reads nor needs the attribute.
import { MaterialPluginBase } from '@babylonjs/core/Materials/materialPluginBase.js';
import type { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import type { MaterialDefines } from '@babylonjs/core/Materials/materialDefines.js';
import type { UniformBuffer } from '@babylonjs/core/Materials/uniformBuffer.js';
import { tintGlsl } from './team-tint.ts';

/**
 * Thin-instance buffer kind of the army colour: 4 floats per instance, RGB = army colour in sRGB (as TEAM_COLORS in
 * src/render/units/instancing.ts), the fourth float unused. It is also the name of the vertex attribute.
 */
export const TEAM_TINT_KIND = 'teamTint';

const DEFINE = 'TEAM_TINT';
const VARYING = 'vTeamTint';
/**
 * A uniform, not a constant in the shader text: Babylon caches compiled shaders by their defines, so two models with
 * different strengths would otherwise share the first one's shader.
 */
const STRENGTH_UNIFORM = 'teamTintStrength';
/**
 * Order among the plugins of one material; MatchFogPlugin uses 200. Both plugins add declarations at
 * CUSTOM_FRAGMENT_DEFINITIONS, which Babylon joins in priority order (fog, then tint); every other injection point
 * is used by one plugin only.
 */
const PRIORITY = 210;

export class TeamTintPlugin extends MaterialPluginBase {
  private readonly strength: number;

  /** `strength`: how far the surface moves to the tinted army colour, above 0 and at most 1. */
  constructor(material: StandardMaterial, strength: number) {
    if (!(strength > 0 && strength <= 1)) throw new Error(`${material.name}: tint strength ${strength} must be above 0 and at most 1`);
    super(material, 'TeamTint', PRIORITY, { [DEFINE]: false });
    this.strength = strength;
    this._enable(true);
  }

  override getClassName(): string {
    return 'TeamTintPlugin';
  }

  /**
   * Always on: the attribute is part of the shader from the first preparation, also for a mesh that is prepared
   * while it has no instance yet (the define also keeps these shaders apart from those of untinted materials).
   */
  override prepareDefines(defines: MaterialDefines): void {
    defines[DEFINE] = true;
  }

  override getAttributes(attributes: string[]): void {
    attributes.push(TEAM_TINT_KIND);
  }

  override getUniforms(): { ubo: { name: string; size: number; type: string }[]; fragment: string } {
    return {
      ubo: [{ name: STRENGTH_UNIFORM, size: 1, type: 'float' }],
      fragment: `
#ifdef ${DEFINE}
uniform float ${STRENGTH_UNIFORM};
#endif
`,
    };
  }

  override bindForSubMesh(uniformBuffer: UniformBuffer): void {
    uniformBuffer.updateFloat(STRENGTH_UNIFORM, this.strength);
  }

  override getCustomCode(shaderType: string): { [pointName: string]: string } | null {
    if (shaderType === 'vertex') {
      return {
        CUSTOM_VERTEX_DEFINITIONS: `
#ifdef ${DEFINE}
attribute vec4 ${TEAM_TINT_KIND};
varying vec3 ${VARYING};
#endif
`,
        CUSTOM_VERTEX_MAIN_END: `
#ifdef ${DEFINE}
${VARYING} = ${TEAM_TINT_KIND}.rgb;
#endif
`,
      };
    }
    // baseColor is the texture colour times the vertex colour here, before lighting (CUSTOM_FRAGMENT_UPDATE_DIFFUSE
    // follows "baseColor.rgb *= vColor.rgb" in Babylon's default fragment shader).
    return {
      CUSTOM_FRAGMENT_DEFINITIONS: `
#ifdef ${DEFINE}
varying vec3 ${VARYING};
#endif
`,
      CUSTOM_FRAGMENT_UPDATE_DIFFUSE: `
#ifdef ${DEFINE}
baseColor.rgb = ${tintGlsl('baseColor.rgb', VARYING, STRENGTH_UNIFORM)};
#endif
`,
    };
  }
}
