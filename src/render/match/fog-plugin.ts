// Fog of war on a material: multiplies the lit colour by mix(0.2, 1.0, mask.r), with the mask sampled at
// u = x / width, v = z / height of the fragment's world position (contract: docs/spike/play-spec.md, section 11).
// The ground, the water and the structure models of the match (docs/spike/asset-spec.md, section 11.5) share one mask
// texture; each material gets its own plugin.
import { MaterialPluginBase } from '@babylonjs/core/Materials/materialPluginBase.js';
import type { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import type { BaseTexture } from '@babylonjs/core/Materials/Textures/baseTexture.js';
import type { MaterialDefines } from '@babylonjs/core/Materials/materialDefines.js';
import type { UniformBuffer } from '@babylonjs/core/Materials/uniformBuffer.js';

/** Brightness of an unseen tile; an explored tile (mask 0.5) gets 0.6. */
const UNSEEN_BRIGHTNESS = 0.2;
const MASK_SAMPLER = 'matchFogMask';
const MAP_SIZE_UNIFORM = 'matchFogMapSize';
/** The plugin's name on a material (material.pluginManager.getPlugin). A material takes one plugin of a name. */
export const MATCH_FOG_PLUGIN_NAME = 'MatchFog';

export class MatchFogPlugin extends MaterialPluginBase {
  private mask: BaseTexture | null = null;
  private readonly mapWidth: number;
  private readonly mapHeight: number;

  constructor(material: StandardMaterial, map: { width: number; height: number }) {
    super(material, MATCH_FOG_PLUGIN_NAME, 200, { MATCH_FOG: false });
    this.mapWidth = map.width;
    this.mapHeight = map.height;
    this._enable(true);
  }

  setMask(mask: BaseTexture | null): void {
    // Only switching between "mask" and "no mask" changes the shader.
    const shaderChanges = (mask === null) !== (this.mask === null);
    this.mask = mask;
    if (shaderChanges) this.markAllDefinesAsDirty();
  }

  override getClassName(): string {
    return 'MatchFogPlugin';
  }

  override prepareDefines(defines: MaterialDefines): void {
    defines['MATCH_FOG'] = this.mask !== null;
  }

  override isReadyForSubMesh(): boolean {
    return this.mask === null || this.mask.isReady();
  }

  override getSamplers(samplers: string[]): void {
    samplers.push(MASK_SAMPLER);
  }

  override getUniforms(): { ubo: { name: string; size: number; type: string }[]; fragment: string } {
    return {
      ubo: [{ name: MAP_SIZE_UNIFORM, size: 2, type: 'vec2' }],
      fragment: `
#ifdef MATCH_FOG
uniform vec2 ${MAP_SIZE_UNIFORM};
#endif
`,
    };
  }

  override bindForSubMesh(uniformBuffer: UniformBuffer): void {
    if (this.mask === null) return;
    uniformBuffer.updateFloat2(MAP_SIZE_UNIFORM, this.mapWidth, this.mapHeight);
    uniformBuffer.setTexture(MASK_SAMPLER, this.mask);
  }

  override hasTexture(texture: BaseTexture): boolean {
    return texture === this.mask;
  }

  override getActiveTextures(activeTextures: BaseTexture[]): void {
    if (this.mask !== null) activeTextures.push(this.mask);
  }

  override getCustomCode(shaderType: string): { [pointName: string]: string } | null {
    if (shaderType !== 'fragment') return null;
    return {
      CUSTOM_FRAGMENT_DEFINITIONS: `
#ifdef MATCH_FOG
uniform sampler2D ${MASK_SAMPLER};
#endif
`,
      CUSTOM_FRAGMENT_BEFORE_FOG: `
#ifdef MATCH_FOG
color.rgb *= mix(${UNSEEN_BRIGHTNESS.toFixed(3)}, 1.0, texture2D(${MASK_SAMPLER}, vPositionW.xz / ${MAP_SIZE_UNIFORM}).r);
#endif
`,
    };
  }
}
