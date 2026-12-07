// From a parsed model file and its manifest entry to merged geometry groups (docs/spike/asset-spec.md, section 10.2),
// and for an animated model its prepared skin (section 12.5). Plain data only, no engine imports, so that tests run
// it. Everything that can reject a model throws here or in the reader, before any engine object exists.
import { fitToGame } from '../../assets/gltf/index.ts';
import type { FlatPart, FlatPrimitive, GltfAsset, GltfMaterial } from '../../assets/gltf/index.ts';
import { modelScale, type ManifestModel, type ModelKind, type TeamColorRule } from './manifest.ts';
import { LINEAR_TO_GAMMA, emissiveSetup, type EmissiveSetup } from './emissive.ts';
import { flattenForKind } from './flatten.ts';
import { isAnimated, prepareSkin, type PreparedSkin } from './prepare-skin.ts';

export type { ClipName, PreparedClip, PreparedSkin } from './prepare-skin.ts';

export type TeamMode = 'none' | 'paint' | 'tint';

/** One mesh of a model: every primitive of one part that shares its textures, alpha mode, sidedness, emission and team mode. */
export type ModelGroup = {
  /** Index into PreparedModel.parts. */
  part: number;
  team: TeamMode;
  /** Mix strength of 'tint', above 0 and at most 1; 0 for the other modes. */
  tintStrength: number;
  /** Indices into the file's images, or -1. */
  baseColorImage: number;
  normalImage: number;
  /** -1 also when the material's emission does not show its texture (a zero emissive factor). */
  emissiveImage: number;
  emissive: EmissiveSetup;
  alphaMode: 'OPAQUE' | 'MASK' | 'BLEND';
  alphaCutoff: number;
  doubleSided: boolean;
  /**
   * 3 per vertex, game axes, fitted (fitToGame). For an animated model: the bind pose in the file's axes, which
   * PreparedSkin.matrices take to fitted model space.
   */
  positions: Float32Array;
  /** 3 per vertex; in the bind pose for an animated model. */
  normals: Float32Array;
  /** 2 per vertex; null when the group uses no texture. */
  uvs: Float32Array | null;
  /**
   * 4 per vertex, RGB in gamma space, alpha linear: the base colour factor (left out for 'paint', where the army
   * colour takes its place) times the file's vertex colour. Alpha is 1 unless the alpha mode is BLEND.
   */
  colors: Float32Array;
  indices: Uint32Array;
  /** 4 joint numbers per vertex, into the skin's joint list; null unless the model is animated. */
  joints: Float32Array | null;
  /** 4 weights per vertex; null unless the model is animated. */
  weights: Float32Array | null;
};

export type PreparedModel = {
  id: string;
  kind: ModelKind;
  /** 'body' first (pivot 0, 0, 0), then the turret when the manifest names one. Pivots are in fitted model space. */
  parts: { name: string; pivot: [number, number, number] }[];
  /** Sorted by part, then in the order of each group's first primitive. */
  groups: ModelGroup[];
  triangles: number;
  /**
   * Extent of the fitted model with every part at rest: along x (the front), up, and along z. For an animated
   * model: of its reference pose, frame 0 of the first clip.
   */
  size: { length: number; height: number; width: number };
  /** Materials and images in the file. */
  materials: number;
  images: number;
  /** What the reader or the preparation dropped or approximated. */
  warnings: string[];
  /** The skeleton animation of an animated model (section 12.5); null for every other model. */
  skin: PreparedSkin | null;
};

/** glTF's default material (index -1): white, opaque, single-sided, without textures or emission. */
const DEFAULT_MATERIAL: GltfMaterial = {
  name: 'default material',
  baseColor: [1, 1, 1, 1],
  baseColorImage: -1,
  metallic: 1,
  roughness: 1,
  normalImage: -1,
  emissive: [0, 0, 0],
  emissiveImage: -1,
  alphaMode: 'OPAQUE',
  alphaCutoff: 0.5,
  doubleSided: false,
};
const NO_EMISSION: EmissiveSetup = { color: [0, 0, 0], textureLevel: null, warning: null };

/** What a material shows, apart from its colours: primitives with equal looks share one group. */
type Look = Omit<ModelGroup, 'part' | 'positions' | 'normals' | 'uvs' | 'colors' | 'indices' | 'joints' | 'weights'>;

/** A merged primitive with, for an animated model, its joints and weights (4 per vertex). */
type SourcePrimitive = FlatPrimitive & { joints: Float32Array | null; weights: Float32Array | null };

type SourcePart = { name: string; pivot: [number, number, number]; primitives: SourcePrimitive[] };

/** A group being collected: its look, and its primitives with their materials. */
type GroupDraft = { part: number; look: Look; members: { primitive: SourcePrimitive; material: GltfMaterial; materialIndex: number }[] };

export function prepareModel(asset: GltfAsset, entry: ManifestModel): PreparedModel {
  const warnings = [...asset.warnings];
  const skinned = isAnimated(asset, entry) ? prepareSkin(asset, entry, warnings) : null;
  const parts: SourcePart[] =
    skinned === null
      ? fittedParts(asset, entry, warnings)
      : [{ name: 'body', pivot: [0, 0, 0], primitives: skinned.primitives }];
  const teamMaterials = findTeamMaterials(asset, entry.teamColor);
  const emission = asset.materials.map((material) => emissiveSetup(material.emissive, material.emissiveImage >= 0, material.name));
  for (const setup of emission) if (setup.warning !== null) warnings.push(setup.warning);

  const drafts: GroupDraft[] = [];
  parts.forEach((part, partIndex) => {
    const byKey = new Map<string, GroupDraft>();
    for (const primitive of part.primitives) {
      const index = primitive.material;
      const material = index < 0 ? DEFAULT_MATERIAL : asset.materials[index];
      const look = lookOf(material, index < 0 ? NO_EMISSION : emission[index], teamModeOf(entry.teamColor, teamMaterials.has(index)));
      const key = lookKey(look);
      let draft = byKey.get(key);
      if (draft === undefined) {
        draft = { part: partIndex, look, members: [] };
        byKey.set(key, draft);
        drafts.push(draft);
      }
      draft.members.push({ primitive, material, materialIndex: index });
    }
  });

  const groups = drafts.map((draft) => buildGroup(draft, entry.id, parts[draft.part].name, skinned !== null));
  return {
    id: entry.id,
    kind: entry.kind,
    parts: parts.map((part) => ({ name: part.name, pivot: [part.pivot[0], part.pivot[1], part.pivot[2]] })),
    groups,
    triangles: groups.reduce((sum, group) => sum + group.indices.length / 3, 0),
    size: skinned === null ? restingSize(groups, parts.map((part) => part.pivot)) : skinned.size,
    materials: asset.materials.length,
    images: asset.images.length,
    warnings,
    skin: skinned === null ? null : skinned.skin,
  };
}

/** The static geometry, or the bind pose of a skinned model without clips, fitted to the game (section 4). */
function fittedParts(asset: GltfAsset, entry: ManifestModel, warnings: string[]): SourcePart[] {
  const parts = flattenForKind(asset, entry, warnings);
  const scale = modelScale(entry);
  const length = scale.by === 'length' ? scale.tiles : lengthForHeight(parts, scale.tiles, entry);
  return fitToGame(parts, { length, yawDegrees: entry.yawDegrees }).map((part) => ({
    ...part,
    primitives: part.primitives.map((primitive) => ({ ...primitive, joints: null, weights: null })),
  }));
}

/** The length that fitToGame needs so that the fitted model is `height` tiles tall: the fit scales both alike. */
function lengthForHeight(parts: readonly FlatPart[], height: number, entry: ManifestModel): number {
  let min = Infinity;
  let max = -Infinity;
  for (const part of fitToGame(parts, { length: 1, yawDegrees: entry.yawDegrees })) {
    for (const { positions } of part.primitives) {
      for (let i = 1; i < positions.length; i += 3) {
        min = Math.min(min, part.pivot[1] + positions[i]);
        max = Math.max(max, part.pivot[1] + positions[i]);
      }
    }
  }
  if (!(max > min)) throw new Error(`${entry.id}: the model has no height, so it cannot be scaled to ${height} tiles`);
  return height / (max - min);
}

/** Indices of the materials that take the army colour in "materials" mode. */
function findTeamMaterials(asset: GltfAsset, rule: TeamColorRule): Set<number> {
  const team = new Set<number>();
  if (rule.mode !== 'materials') return team;
  for (const name of rule.materials) {
    const before = team.size;
    asset.materials.forEach((material, index) => {
      if (material.name === name) team.add(index);
    });
    if (team.size === before) {
      const names = asset.materials.map((material) => `"${material.name}"`).join(', ') || 'none';
      throw new Error(`team colour material "${name}" is not in the file (materials: ${names})`);
    }
  }
  return team;
}

function teamModeOf(rule: TeamColorRule, named: boolean): { team: TeamMode; tintStrength: number } {
  switch (rule.mode) {
    case 'none':
      return { team: 'none', tintStrength: 0 };
    case 'tint':
      // A strength of 0 shows the surface unchanged: no instance colour at all.
      return rule.strength > 0 ? { team: 'tint', tintStrength: rule.strength } : { team: 'none', tintStrength: 0 };
    case 'materials':
      return named ? { team: 'paint', tintStrength: 0 } : { team: 'none', tintStrength: 0 };
  }
}

function lookOf(material: GltfMaterial, emissive: EmissiveSetup, team: { team: TeamMode; tintStrength: number }): Look {
  return {
    team: team.team,
    tintStrength: team.tintStrength,
    baseColorImage: material.baseColorImage,
    normalImage: material.normalImage,
    emissiveImage: emissive.textureLevel === null ? -1 : material.emissiveImage,
    emissive,
    alphaMode: material.alphaMode,
    alphaCutoff: material.alphaCutoff,
    doubleSided: material.doubleSided,
  };
}

/** The merge key: every field of the look; of the emission only what is shown (colour and texture level). */
function lookKey(look: Look): string {
  return JSON.stringify([
    look.team,
    look.tintStrength,
    look.baseColorImage,
    look.normalImage,
    look.emissiveImage,
    look.emissive.color,
    look.emissive.textureLevel,
    look.alphaMode,
    look.alphaCutoff,
    look.doubleSided,
  ]);
}

function usesImages(look: Look): boolean {
  return look.baseColorImage >= 0 || look.normalImage >= 0 || look.emissiveImage >= 0;
}

/** Appends the members' vertices in order and shifts their indices; with `skinned`, their joints and weights too. */
function buildGroup(draft: GroupDraft, modelId: string, partName: string, skinned: boolean): ModelGroup {
  const { look, members } = draft;
  const textured = usesImages(look);
  let vertexCount = 0;
  let indexCount = 0;
  for (const { primitive, material, materialIndex } of members) {
    if (textured && primitive.uvs === null) {
      const name = material.name === '' ? `material ${materialIndex}` : `material "${material.name}"`;
      throw new Error(`${modelId}: part "${partName}", ${name} uses a texture, but its geometry has no texture coordinates`);
    }
    vertexCount += primitive.positions.length / 3;
    indexCount += primitive.indices.length;
  }

  const positions = new Float32Array(vertexCount * 3);
  const normals = new Float32Array(vertexCount * 3);
  const uvs = textured ? new Float32Array(vertexCount * 2) : null;
  const colors = new Float32Array(vertexCount * 4);
  const indices = new Uint32Array(indexCount);
  const joints = skinned ? new Float32Array(vertexCount * 4) : null;
  const weights = skinned ? new Float32Array(vertexCount * 4) : null;
  let vertexBase = 0;
  let indexBase = 0;
  for (const { primitive, material } of members) {
    positions.set(primitive.positions, vertexBase * 3);
    normals.set(primitive.normals, vertexBase * 3);
    // usesImages() above guarantees uvs on every member of a textured group.
    if (uvs !== null && primitive.uvs !== null) uvs.set(primitive.uvs, vertexBase * 2);
    // prepareSkin gives every primitive of an animated model its joints and weights.
    if (joints !== null && weights !== null && primitive.joints !== null && primitive.weights !== null) {
      joints.set(primitive.joints, vertexBase * 4);
      weights.set(primitive.weights, vertexBase * 4);
    }
    writeColors(colors, vertexBase, primitive, material, look);
    for (let i = 0; i < primitive.indices.length; i++) indices[indexBase + i] = primitive.indices[i] + vertexBase;
    vertexBase += primitive.positions.length / 3;
    indexBase += primitive.indices.length;
  }
  return { part: draft.part, ...look, positions, normals, uvs, colors, indices, joints, weights };
}

/**
 * The colour of each vertex of one primitive: base colour factor times COLOR_0 (linear), converted to gamma space,
 * where StandardMaterial lights. A 'paint' group leaves the factor's RGB out: the army colour takes its place.
 */
function writeColors(out: Float32Array, vertexBase: number, primitive: FlatPrimitive, material: GltfMaterial, look: Look): void {
  const factor = material.baseColor;
  const paint = look.team === 'paint';
  const blend = look.alphaMode === 'BLEND';
  const vertexColors = primitive.colors;
  const count = primitive.positions.length / 3;
  for (let v = 0; v < count; v++) {
    const o = (vertexBase + v) * 4;
    for (let c = 0; c < 3; c++) {
      const linear = (paint ? 1 : factor[c]) * (vertexColors === null ? 1 : vertexColors[v * 4 + c]);
      out[o + c] = Math.pow(linear, LINEAR_TO_GAMMA);
    }
    // Alpha is not a colour: it stays linear, and only a blended material is see-through.
    out[o + 3] = blend ? factor[3] * (vertexColors === null ? 1 : vertexColors[v * 4 + 3]) : 1;
  }
}

/** Extent of the model with every part at its pivot, unturned. */
function restingSize(groups: readonly ModelGroup[], pivots: readonly (readonly [number, number, number])[]): PreparedModel['size'] {
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (const group of groups) {
    const pivot = pivots[group.part];
    for (let i = 0; i < group.positions.length; i += 3) {
      for (let axis = 0; axis < 3; axis++) {
        const value = group.positions[i + axis] + pivot[axis];
        if (value < min[axis]) min[axis] = value;
        if (value > max[axis]) max[axis] = value;
      }
    }
  }
  return { length: max[0] - min[0], height: max[1] - min[1], width: max[2] - min[2] };
}
