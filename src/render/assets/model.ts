// Turns a model file into a model that draws batches of copies. Contracts: docs/spike/asset-spec.md, sections 6, 10,
// 11.5 and 12.6. The file is untrusted: the reader in src/assets/gltf checks its structure; this module also bounds what it
// downloads and the size of every image before the browser decodes it.
import { BakedVertexAnimationManager } from '@babylonjs/core/BakedVertexAnimation/bakedVertexAnimationManager.js';
import { VertexAnimationBaker } from '@babylonjs/core/BakedVertexAnimation/vertexAnimationBaker.js';
import { Bone } from '@babylonjs/core/Bones/bone.js';
import { Skeleton } from '@babylonjs/core/Bones/skeleton.js';
import { VertexData } from '@babylonjs/core/Meshes/mesh.vertexData.js';
import type { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import { Material } from '@babylonjs/core/Materials/material.js';
import { Texture } from '@babylonjs/core/Materials/Textures/texture.js';
import { Color3 } from '@babylonjs/core/Maths/math.color.js';
import { Matrix } from '@babylonjs/core/Maths/math.vector.js';
import type { Scene } from '@babylonjs/core/scene.js';
import { GLTF_LIMITS, parseGlb, parseGltf } from '../../assets/gltf/index.ts';
import type { GltfAsset, GltfImage } from '../../assets/gltf/index.ts';
import type { RenderContext } from '../types.ts';
import { createUnitMaterial, type MapBounds } from '../units/instancing.ts';
import { advanceClipTime, clipCycleSeconds } from '../units/baked-clips.ts';
import type { ManifestModel } from './manifest.ts';
import { checkTexturePixels } from './image-size.ts';
import { prepareModel, type ModelGroup, type PreparedClip, type PreparedModel, type PreparedSkin } from './prepare.ts';
import { createModelBatch, type BatchSkin, type BatchSource, type ModelBatch } from './batch.ts';
import { TeamTintPlugin } from './team-tint-plugin.ts';

/** The clips of a skinned model, played by every batch of the model. */
export type ModelAnimation = {
  readonly fps: number;
  /** The clips that the manifest names, in the order idle, walk, fire (PreparedSkin.clips). */
  readonly clips: readonly PreparedClip[];
  /** Moves the animation time of every batch of the model by `dtMs` milliseconds. */
  advance(dtMs: number): void;
};

export type LoadedModel = {
  readonly prepared: PreparedModel;
  /** null for a model without a skin. */
  readonly animation: ModelAnimation | null;
  /** The material of each group, in group order, shared by every batch of the model. A caller may add a material plugin; the model disposes them. */
  readonly materials: readonly StandardMaterial[];
  /** The meshes that draw up to `capacity` copies. `bounds` holds every place a copy can be (mapBounds). */
  createBatch(name: string, capacity: number, bounds: MapBounds): ModelBatch;
  /** Disposes every batch made, then the materials and textures, and the skeleton and baked animation of a skinned model. */
  dispose(): void;
};

/** A .gltf may name at most this many buffer files next to its images. */
const MAX_BUFFER_FILES = 16;

/** Downloads, reads and prepares one manifest model. Rejects with a clear message for anything it cannot show. */
export async function loadModel(ctx: RenderContext, manifestUrl: string, entry: ManifestModel): Promise<LoadedModel> {
  const fileUrl = new URL(entry.file, new URL(manifestUrl, location.href));
  const asset = await readAsset(fileUrl);
  // Everything that can reject the model runs before the first engine object exists, so a failure leaks nothing:
  // prepareModel, then the texture budget inside loadTextures.
  const prepared = prepareModel(asset, entry);
  const textures = await loadTextures(ctx.scene, asset, textureRequests(prepared.groups), entry.id);
  return assemble(ctx, prepared, textures);
}

// ---------------------------------------------------------------------------------------------
// Download and parse

async function readAsset(fileUrl: URL): Promise<GltfAsset> {
  const bytes = await fetchBytes(fileUrl, GLTF_LIMITS.maxFileBytes);
  if (fileUrl.pathname.endsWith('.glb')) return parseGlb(bytes);
  const json = parseJsonBytes(bytes, fileUrl);
  const files = await fetchReferencedFiles(json, fileUrl, GLTF_LIMITS.maxFileBytes - bytes.length);
  return parseGltf(json, (uri) => {
    const file = files.get(uri);
    if (file === undefined) throw new Error(`${fileUrl.pathname}: "${uri}" was not downloaded`);
    return file;
  });
}

async function fetchBytes(url: URL, maxBytes: number): Promise<Uint8Array> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url.pathname}: HTTP ${response.status}`);
  const declared = response.headers.get('Content-Length');
  if (declared !== null && Number(declared) > maxBytes) throw new Error(`${url.pathname}: ${declared} bytes, the limit is ${maxBytes}`);
  const buffer = await response.arrayBuffer();
  if (buffer.byteLength > maxBytes) throw new Error(`${url.pathname}: ${buffer.byteLength} bytes, the limit is ${maxBytes}`);
  return new Uint8Array(buffer);
}

function parseJsonBytes(bytes: Uint8Array, url: URL): unknown {
  try {
    return JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(bytes));
  } catch (error) {
    throw new Error(`${url.pathname}: not a glTF JSON document (${error instanceof Error ? error.message : String(error)})`);
  }
}

/**
 * The relative URIs of a .gltf's buffers and images, for parseGltf's synchronous resolve. Only well-formed entries
 * are collected; parseGltf reports malformed ones. data: URIs are decoded by the reader.
 */
function referencedUris(json: unknown): string[] {
  const uris = new Set<string>();
  if (typeof json !== 'object' || json === null) return [];
  for (const key of ['buffers', 'images']) {
    const list: unknown = (json as Record<string, unknown>)[key];
    if (!Array.isArray(list)) continue;
    for (const item of list) {
      if (typeof item !== 'object' || item === null || !('uri' in item) || typeof item.uri !== 'string') continue;
      if (!/^data:/i.test(item.uri)) uris.add(item.uri);
    }
  }
  return [...uris];
}

/**
 * Downloads every file a .gltf names, within one byte budget for all files together (the limit of a single .glb).
 * URIs are checked before any request: relative, no scheme, no "..", no backslash, and inside the model's folder.
 * The map is keyed by the percent-decoded file name, which is what the reader passes to `resolve`.
 */
async function fetchReferencedFiles(json: unknown, fileUrl: URL, budget: number): Promise<Map<string, Uint8Array>> {
  const uris = referencedUris(json);
  const maxFiles = GLTF_LIMITS.maxImages + MAX_BUFFER_FILES;
  if (uris.length > maxFiles) throw new Error(`${fileUrl.pathname}: names ${uris.length} files, the limit is ${maxFiles}`);
  const files = new Map<string, Uint8Array>();
  let remaining = budget;
  for (const uri of uris) {
    const url = resolveInsideFolder(uri, fileUrl);
    const bytes = await fetchBytes(url, remaining);
    remaining -= bytes.length;
    files.set(decodeURIComponent(uri), bytes);
  }
  return files;
}

function resolveInsideFolder(uri: string, fileUrl: URL): URL {
  const bad = (reason: string): Error => new Error(`${fileUrl.pathname}: URI "${uri.slice(0, 80)}" ${reason}`);
  let name: string;
  try {
    name = decodeURIComponent(uri);
  } catch {
    throw bad('has invalid percent-encoding');
  }
  if (/^[A-Za-z][A-Za-z0-9+.-]*:/.test(name)) throw bad('has a scheme; only relative file names and data: URIs are allowed');
  if (name === '' || name.startsWith('/') || name.includes('\\') || name.includes('..') || /^\s|\s$/.test(name)) {
    throw bad('is not a plain relative file name');
  }
  const folder = new URL('.', fileUrl);
  const url = new URL(uri, fileUrl);
  // The URL parser also decodes "%2e%2e" segments: compare the result, not only the text.
  if (url.origin !== folder.origin || !url.pathname.startsWith(folder.pathname)) throw bad("leaves the model's folder");
  return url;
}

// ---------------------------------------------------------------------------------------------
// Textures

/** One texture to decode: the image, and the level the shader multiplies its colour by. */
type TextureRequest = { key: string; image: number; level: number };

/** The key of a texture: base colour and normal textures are shared by image; emissive ones carry their level. */
function textureKey(image: number, level: number | null): string {
  return level === null ? `image${image}` : `emissive${image}@${level}`;
}

/** The textures that the groups show, without repeats. */
function textureRequests(groups: readonly ModelGroup[]): TextureRequest[] {
  const requests = new Map<string, TextureRequest>();
  const add = (image: number, level: number | null): void => {
    const key = textureKey(image, level);
    if (image >= 0 && !requests.has(key)) requests.set(key, { key, image, level: level ?? 1 });
  };
  for (const group of groups) {
    add(group.baseColorImage, null);
    add(group.normalImage, null);
    const { textureLevel } = group.emissive;
    if (textureLevel !== null) add(group.emissiveImage, textureLevel);
  }
  return [...requests.values()];
}

/** Decodes every requested texture, shared by every material and batch, after checking the pixel budget of all of them. */
async function loadTextures(scene: Scene, asset: GltfAsset, requests: readonly TextureRequest[], modelId: string): Promise<Map<string, Texture>> {
  const images = requests.map((request) => {
    const image = asset.images[request.image];
    if (image === undefined) throw new Error(`${modelId}: the file has no image ${request.image}`);
    return { ...image, name: `${modelId}/image${request.image}` };
  });
  checkTexturePixels(images);
  const results = await Promise.allSettled(images.map((image, i) => createImageTexture(scene, image, requests[i].level)));
  const textures = new Map<string, Texture>();
  const errors: string[] = [];
  results.forEach((result, i) => {
    if (result.status === 'fulfilled') textures.set(requests[i].key, result.value);
    else errors.push(result.reason instanceof Error ? result.reason.message : String(result.reason));
  });
  if (errors.length > 0) {
    for (const texture of textures.values()) texture.dispose();
    throw new Error(errors.join('; '));
  }
  return textures;
}

/**
 * Decodes an image through a Blob URL; the URL is revoked once the texture has loaded or failed.
 *
 * glTF puts the texture coordinate origin at the top left of the image (v grows downwards). WebGL uploads image
 * row 0 (the top row) at t = 0 when rows are not flipped, so with invertY = false a glTF v samples the right row
 * as it is: neither the image nor the coordinates are flipped. Babylon's default, invertY = true, would flip
 * the image on upload and turn every texture upside down.
 */
function createImageTexture(scene: Scene, image: GltfImage, level: number): Promise<Texture> {
  const { name } = image;
  // A copy: the Blob then holds only this image, not the whole file the reader's bytes may point into.
  const url = URL.createObjectURL(new Blob([new Uint8Array(image.bytes)], { type: image.mimeType }));
  return new Promise((resolve, reject) => {
    const texture = new Texture(url, scene, {
      invertY: false,
      mimeType: image.mimeType,
      // A Blob URL has no file extension; without this Babylon would take one from the host name.
      forcedExtension: image.mimeType === 'image/png' ? '.png' : '.jpg',
      onLoad: () => {
        URL.revokeObjectURL(url);
        resolve(texture);
      },
      onError: (message) => {
        URL.revokeObjectURL(url);
        texture.dispose();
        reject(new Error(`${name}: the browser cannot decode the ${image.mimeType} image${message === undefined ? '' : ` (${message})`}`));
      },
    });
    texture.name = name;
    texture.level = level;
  });
}

// ---------------------------------------------------------------------------------------------
// Materials

function textureOf(textures: ReadonlyMap<string, Texture>, image: number, emissiveLevel: number | null = null): Texture | null {
  if (image < 0) return null;
  const texture = textures.get(textureKey(image, emissiveLevel));
  if (texture === undefined) throw new Error(`image ${image} has no texture`);
  return texture;
}

/**
 * The material of one group, shared by every batch of the model. The diffuse colour stays white: the colours are
 * in the vertex colours, and the army colour comes per copy (Babylon's instance colour, or TeamTintPlugin).
 */
function createGroupMaterial(scene: Scene, name: string, group: ModelGroup, textures: ReadonlyMap<string, Texture>): StandardMaterial {
  const material = createUnitMaterial(scene, name);
  const baseTexture = textureOf(textures, group.baseColorImage);
  // The vertex colour multiplies the texture: a painted group's army colour shades the texture's painted detail.
  material.diffuseTexture = baseTexture;
  const normalTexture = textureOf(textures, group.normalImage);
  if (normalTexture !== null) {
    material.bumpTexture = normalTexture;
    // glTF normal maps point +Y to the image's top. fitToGame mirrors the model into the left-handed game axes
    // and the textures are not flipped (invertY = false); for that combination the tangent-space X is inverted,
    // as Babylon's own glTF loader does in a left-handed scene. Not yet checked against a real normal-mapped model.
    material.invertNormalMapX = true;
    material.invertNormalMapY = false;
  }
  // glTF adds emission to the lit colour; by default StandardMaterial would also multiply it by the base texture.
  material.useEmissiveAsIllumination = true;
  material.emissiveColor = new Color3(...group.emissive.color);
  material.emissiveTexture = group.emissive.textureLevel === null ? null : textureOf(textures, group.emissiveImage, group.emissive.textureLevel);
  material.backFaceCulling = !group.doubleSided;
  material.twoSidedLighting = group.doubleSided;
  applyAlphaMode(material, group, baseTexture);
  if (group.team === 'tint') new TeamTintPlugin(material, group.tintStrength);
  return material;
}

/** The blend factor's alpha is in the vertex colours (prepareModel), so the material's own alpha stays 1. */
function applyAlphaMode(material: StandardMaterial, group: ModelGroup, baseTexture: Texture | null): void {
  switch (group.alphaMode) {
    case 'OPAQUE':
      material.transparencyMode = Material.MATERIAL_OPAQUE;
      return;
    case 'MASK':
      material.transparencyMode = Material.MATERIAL_ALPHATEST;
      material.alphaCutOff = group.alphaCutoff;
      if (baseTexture !== null) baseTexture.hasAlpha = true;
      return;
    case 'BLEND':
      material.transparencyMode = Material.MATERIAL_ALPHABLEND;
      if (baseTexture !== null) {
        baseTexture.hasAlpha = true;
        material.useAlphaFromDiffuseTexture = true;
      }
      return;
  }
}

// ---------------------------------------------------------------------------------------------
// Model

function toVertexData(group: ModelGroup): VertexData {
  const data = new VertexData();
  data.positions = group.positions;
  data.normals = group.normals;
  data.indices = group.indices;
  // No V flip: the textures keep glTF's top-left origin (see createImageTexture).
  if (group.uvs !== null) data.uvs = group.uvs;
  data.colors = group.colors;
  // An animated model's groups are in the bind pose; the baked joint matrices take them to fitted model space.
  if (group.joints !== null) data.matricesIndices = group.joints;
  if (group.weights !== null) data.matricesWeights = group.weights;
  return data;
}

/**
 * The skeleton and the baked animation of a skinned model, built as infantry.ts builds the built-in soldier's: a
 * skeleton with one bone per joint (identity matrices, no parents), and a manager whose texture holds the joint
 * matrices of every frame. The time starts one period in and stays in [period, 2 x period) (see baked-clips.ts).
 */
function createSkin(scene: Scene, modelId: string, skin: PreparedSkin): { batch: BatchSkin; animation: ModelAnimation } {
  const skeleton = new Skeleton(`${modelId}/skeleton`, `${modelId}/skeleton`, scene);
  for (let joint = 0; joint < skin.joints; joint++) {
    new Bone(`${modelId}/joint${joint}`, skeleton, null, Matrix.Identity(), null, null, joint);
  }
  const manager = new BakedVertexAnimationManager(scene);
  const texture = new VertexAnimationBaker(scene, skeleton).textureFromBakedVertexData(skin.matrices);
  texture.name = `${modelId}/clips`;
  manager.texture = texture;
  const period = clipCycleSeconds(skin.clips, skin.fps);
  manager.time = period;
  return {
    batch: { skeleton, manager },
    animation: { fps: skin.fps, clips: skin.clips, advance: (dtMs) => advanceClipTime(manager, dtMs, period) },
  };
}

function assemble(ctx: RenderContext, prepared: PreparedModel, textures: Map<string, Texture>): LoadedModel {
  const materials = prepared.groups.map((group, index) => createGroupMaterial(ctx.scene, `${prepared.id}/group${index}`, group, textures));
  const skin = prepared.skin === null ? null : createSkin(ctx.scene, prepared.id, prepared.skin);
  const source: BatchSource = {
    modelId: prepared.id,
    partNames: prepared.parts.map((part) => part.name),
    meshes: prepared.groups.map((group, index) => ({
      part: group.part,
      team: group.team,
      geometry: toVertexData(group),
      material: materials[index],
      blended: group.alphaMode === 'BLEND',
    })),
    skin: skin === null ? null : skin.batch,
  };
  const batches = new Set<ModelBatch>();
  let disposed = false;

  return {
    prepared,
    animation: skin === null ? null : skin.animation,
    materials,
    createBatch(name, capacity, bounds) {
      if (disposed) throw new Error(`${prepared.id}: the model was disposed; cannot create batch "${name}"`);
      const batch = createModelBatch(ctx, name, capacity, bounds, source, (done) => batches.delete(done));
      batches.add(batch);
      return batch;
    },
    dispose() {
      disposed = true;
      for (const batch of [...batches]) batch.dispose();
      for (const material of materials) material.dispose();
      for (const texture of textures.values()) texture.dispose();
      textures.clear();
      if (skin !== null) {
        // true: the manager also disposes its texture.
        skin.batch.manager.dispose(true);
        skin.batch.skeleton.dispose();
      }
    },
  };
}
