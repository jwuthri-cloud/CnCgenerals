// Size limits of the glTF reader (contract: docs/spike/asset-spec.md, section 3). The reader checks
// each count against these limits before it allocates memory for it.

const MEGABYTE = 1024 * 1024;

export type GltfLimits = {
  /** A .glb file, or all buffers and images of a .gltf document together. */
  readonly maxFileBytes: number;
  /** Vertices over all primitives. */
  readonly maxVertices: number;
  /** Triangles over all primitives. */
  readonly maxTriangles: number;
  readonly maxNodes: number;
  readonly maxImages: number;
  readonly maxImageBytes: number;
  /** Animation keys over all channels of all animations. */
  readonly maxKeys: number;
};

export const GLTF_LIMITS: GltfLimits = Object.freeze({
  maxFileBytes: 64 * MEGABYTE,
  maxVertices: 2_000_000,
  maxTriangles: 2_000_000,
  maxNodes: 10_000,
  maxImages: 256,
  maxImageBytes: 32 * MEGABYTE,
  maxKeys: 1_000_000,
});
