// Public API of the glTF reader (contract: docs/spike/asset-spec.md, sections 3 and 4).

export type {
  GltfAsset,
  GltfNode,
  GltfMesh,
  GltfPrimitive,
  GltfMaterial,
  GltfImage,
  GltfSkin,
  GltfAnimation,
  GltfChannel,
} from './types.ts';
export { parseGlb, parseGltf, GLTF_LIMITS } from './reader.ts';
export type { FlatPrimitive, FlatPart, BakedClip } from './geometry.ts';
export { nodeWorldMatrices, jointMatrices, flattenStatic, fitToGame, bakeClip, flattenSkinned } from './geometry.ts';
