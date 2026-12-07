// Data types of a parsed glTF 2.0 model (contract: docs/spike/asset-spec.md, section 3).
// Plain data only: no engine objects, no DOM, no Node APIs. Angles and matrices follow glTF:
// right-handed, +Y up, a model's front is +Z, matrices are column-major, quaternions are (x, y, z, w).

export type Vec3 = [number, number, number];
export type Quat = [number, number, number, number];
export type Rgba = [number, number, number, number];

export type GltfAsset = {
  /** Root nodes of the default scene (scene 0 when the file names no default). */
  roots: number[];
  nodes: GltfNode[];
  meshes: GltfMesh[];
  materials: GltfMaterial[];
  images: GltfImage[];
  skins: GltfSkin[];
  animations: GltfAnimation[];
  /** Features of the file that the reader dropped (for example morph targets). Never hidden: callers show them. */
  warnings: string[];
};

export type GltfNode = {
  name: string;
  /** Index of the parent node, or -1 for a root. */
  parent: number;
  children: number[];
  /** Local transform. A node given as a matrix in the file is decomposed. */
  translation: Vec3;
  rotation: Quat;
  scale: Vec3;
  /** Index into meshes, or -1. */
  mesh: number;
  /** Index into skins, or -1. */
  skin: number;
};

export type GltfMesh = {
  name: string;
  primitives: GltfPrimitive[];
};

/** One triangle list with one material. Every attribute array has one entry per vertex. */
export type GltfPrimitive = {
  /** Index into materials, or -1 for the default material. */
  material: number;
  /** 3 numbers per vertex. */
  positions: Float32Array;
  /** 3 numbers per vertex, unit length; null when the file has none. */
  normals: Float32Array | null;
  /** 2 numbers per vertex (TEXCOORD_0); null when the file has none. */
  uvs: Float32Array | null;
  /** 4 numbers per vertex (COLOR_0, alpha 1 when the file has RGB), 0 to 1; null when the file has none. */
  colors: Float32Array | null;
  /** 4 joint indices per vertex, into the skin's joint list (JOINTS_0); null without skinning. */
  joints: Uint16Array | null;
  /** 4 weights per vertex that sum to 1 (WEIGHTS_0); null without skinning. */
  weights: Float32Array | null;
  /** 3 vertex indices per triangle. Written as 0, 1, 2, ... when the file has no index list. */
  indices: Uint32Array;
};

export type GltfMaterial = {
  name: string;
  baseColor: Rgba;
  /** Index into images, or -1. */
  baseColorImage: number;
  metallic: number;
  roughness: number;
  /** Index into images, or -1. */
  normalImage: number;
  emissive: Vec3;
  /** Index into images, or -1. */
  emissiveImage: number;
  alphaMode: 'OPAQUE' | 'MASK' | 'BLEND';
  alphaCutoff: number;
  doubleSided: boolean;
};

/** An image file as stored in the model: encoded bytes, not pixels. */
export type GltfImage = {
  name: string;
  mimeType: 'image/png' | 'image/jpeg';
  bytes: Uint8Array;
};

export type GltfSkin = {
  name: string;
  /** Node index of every joint. */
  joints: number[];
  /** 16 numbers per joint, column-major; the identity when the file has none. */
  inverseBindMatrices: Float32Array;
};

export type GltfAnimation = {
  name: string;
  /** Seconds: the largest key time over all channels. */
  duration: number;
  channels: GltfChannel[];
};

export type GltfChannel = {
  /** Index of the animated node. */
  node: number;
  path: 'translation' | 'rotation' | 'scale';
  interpolation: 'LINEAR' | 'STEP';
  /** Key times in seconds, ascending. */
  times: Float32Array;
  /** 3 numbers per key for translation and scale, 4 per key for rotation. */
  values: Float32Array;
};
