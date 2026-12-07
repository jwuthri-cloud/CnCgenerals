// Images (encoded PNG or JPEG bytes) and metallic-roughness materials.

import { addToTotal, bufferViewBytes, bufferViewInfo, list, loadUri, warn, type ReadContext } from './context.ts';
import { GLTF_LIMITS } from './limits.ts';
import {
  fail,
  has,
  optionalBoolean,
  optionalIndex,
  optionalNumber,
  optionalNumberIn,
  optionalNumbers,
  optionalObject,
  optionalString,
  optionalUint,
  requiredIndex,
  requiredString,
  type JsonObject,
} from './json.ts';
import type { GltfImage, GltfMaterial, Rgba, Vec3 } from './types.ts';

type ImageMimeType = GltfImage['mimeType'];

const SAMPLER_SETTINGS = ['magFilter', 'minFilter', 'wrapS', 'wrapT'];
const PNG_SIGNATURE = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];
const JPEG_SIGNATURE = [0xff, 0xd8, 0xff];

function startsWith(bytes: Uint8Array, signature: readonly number[]): boolean {
  return bytes.length >= signature.length && signature.every((byte, i) => bytes[i] === byte);
}

function detectMimeType(bytes: Uint8Array): ImageMimeType | null {
  if (startsWith(bytes, PNG_SIGNATURE)) return 'image/png';
  if (startsWith(bytes, JPEG_SIGNATURE)) return 'image/jpeg';
  return null;
}

function checkMimeType(value: string, where: string): ImageMimeType {
  if (value !== 'image/png' && value !== 'image/jpeg') fail(where, `${JSON.stringify(value)} is not supported (PNG or JPEG only)`);
  return value;
}

function imageBytes(ctx: ReadContext, image: JsonObject, where: string): { bytes: Uint8Array; mediaType: string } {
  if (has(image, 'uri') === has(image, 'bufferView')) fail(where, 'must have exactly one of uri and bufferView');
  if (has(image, 'uri')) return loadUri(ctx, requiredString(image, 'uri', where), `${where}.uri`, GLTF_LIMITS.maxImageBytes);
  const view = requiredIndex(image, 'bufferView', where, list(ctx, 'bufferViews').length, 'bufferViews');
  const { byteLength, byteStride } = bufferViewInfo(ctx, view);
  if (byteLength > GLTF_LIMITS.maxImageBytes) {
    fail(where, `has ${byteLength} bytes, more than the limit of ${GLTF_LIMITS.maxImageBytes}`);
  }
  if (byteStride !== 0) fail(where, `uses bufferViews[${view}], which has a byteStride`);
  return { bytes: bufferViewBytes(ctx, view), mediaType: '' };
}

function readImage(ctx: ReadContext, image: JsonObject, index: number): GltfImage {
  const where = `images[${index}]`;
  const { bytes, mediaType } = imageBytes(ctx, image, where);
  const detected = detectMimeType(bytes);
  if (detected === null) fail(where, 'is neither a PNG nor a JPEG file');
  // The declared type: the image's mimeType, else the media type of its data: URI when that names an image.
  const declared = has(image, 'mimeType')
    ? checkMimeType(requiredString(image, 'mimeType', where), `${where}.mimeType`)
    : mediaType.startsWith('image/')
      ? checkMimeType(mediaType, `${where}.uri`)
      : detected;
  if (declared !== detected) fail(where, `says ${declared}, but its bytes are ${detected}`);
  // Every image gets its own copy. Images may share bytes (one buffer view, or one file, for many images), so the
  // copies are bounded as a whole: the images of a real file lie inside it and never total more than the file limit.
  addToTotal(ctx, 'imageBytes', bytes.length, GLTF_LIMITS.maxFileBytes, where);
  return { name: optionalString(image, 'name', where, ''), mimeType: detected, bytes: bytes.slice() };
}

export function readImages(ctx: ReadContext): GltfImage[] {
  return list(ctx, 'images').map((image, i) => readImage(ctx, image, i));
}

/** The image index behind a textureInfo, or -1 when the texture is dropped (with a warning). */
function textureImage(ctx: ReadContext, info: JsonObject | null, where: string, imageCount: number): number {
  if (info === null) return -1;
  const textures = list(ctx, 'textures');
  const textureIndex = requiredIndex(info, 'index', where, textures.length, 'textures');
  if (optionalUint(info, 'texCoord', where, 0) !== 0) {
    warn(ctx, 'texture coordinate sets above 0 dropped (textures that use them are not shown)');
    return -1;
  }
  const texture = textures[textureIndex];
  const textureWhere = `textures[${textureIndex}]`;
  const samplerIndex = optionalIndex(texture, 'sampler', textureWhere, list(ctx, 'samplers').length, 'samplers');
  if (samplerIndex >= 0 && SAMPLER_SETTINGS.some((key) => has(list(ctx, 'samplers')[samplerIndex], key))) {
    warn(ctx, 'sampler wrap and filter settings dropped');
  }
  const image = optionalIndex(texture, 'source', textureWhere, imageCount, 'images');
  if (image < 0) warn(ctx, 'textures without a PNG or JPEG source dropped');
  return image;
}

function readMaterial(ctx: ReadContext, material: JsonObject, index: number, imageCount: number): GltfMaterial {
  const where = `materials[${index}]`;
  const pbrWhere = `${where}.pbrMetallicRoughness`;
  const pbr = optionalObject(material, 'pbrMetallicRoughness', where) ?? {};
  if (has(pbr, 'metallicRoughnessTexture')) warn(ctx, 'metallic-roughness textures dropped');
  if (has(material, 'occlusionTexture')) warn(ctx, 'occlusion textures dropped');

  const normalInfo = optionalObject(material, 'normalTexture', where);
  if (normalInfo !== null && optionalNumber(normalInfo, 'scale', `${where}.normalTexture`, 1) !== 1) {
    warn(ctx, 'normal texture scale dropped');
  }
  const alphaMode = optionalString(material, 'alphaMode', where, 'OPAQUE');
  if (alphaMode !== 'OPAQUE' && alphaMode !== 'MASK' && alphaMode !== 'BLEND') {
    fail(`${where}.alphaMode`, `${JSON.stringify(alphaMode)} is not OPAQUE, MASK or BLEND`);
  }
  return {
    name: optionalString(material, 'name', where, ''),
    baseColor: optionalNumbers(pbr, 'baseColorFactor', pbrWhere, [1, 1, 1, 1], 0, 1) as Rgba,
    baseColorImage: textureImage(ctx, optionalObject(pbr, 'baseColorTexture', pbrWhere), `${pbrWhere}.baseColorTexture`, imageCount),
    metallic: optionalNumberIn(pbr, 'metallicFactor', pbrWhere, 1, 0, 1),
    roughness: optionalNumberIn(pbr, 'roughnessFactor', pbrWhere, 1, 0, 1),
    normalImage: textureImage(ctx, normalInfo, `${where}.normalTexture`, imageCount),
    emissive: optionalNumbers(material, 'emissiveFactor', where, [0, 0, 0], 0, 1) as Vec3,
    emissiveImage: textureImage(ctx, optionalObject(material, 'emissiveTexture', where), `${where}.emissiveTexture`, imageCount),
    alphaMode,
    alphaCutoff: optionalNumberIn(material, 'alphaCutoff', where, 0.5, 0, Infinity),
    doubleSided: optionalBoolean(material, 'doubleSided', where, false),
  };
}

export function readMaterials(ctx: ReadContext, imageCount: number): GltfMaterial[] {
  return list(ctx, 'materials').map((material, i) => readMaterial(ctx, material, i, imageCount));
}
