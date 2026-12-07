// The glTF 2.0 reader (contract: docs/spike/asset-spec.md, section 3). Model files are untrusted:
// every count, index, offset and length is checked before it is used, and anything the reader cannot
// read safely makes it throw an Error with a clear message. Features it drops are listed in `warnings`.
// No DOM, no Node APIs, no engine: it runs in a browser and in Node.

import { readAnimations, readSkins } from './animation.ts';
import { createContext, warn, type BufferSource, type ReadContext } from './context.ts';
import { readGlbContainer } from './glb.ts';
import { asObject, fail, optionalArray, requiredObject, requiredString, type JsonObject } from './json.ts';
import { GLTF_LIMITS } from './limits.ts';
import { readImages, readMaterials } from './material.ts';
import { readMeshes } from './mesh.ts';
import { readNodeTree } from './nodes.ts';
import type { GltfAsset } from './types.ts';

export { GLTF_LIMITS };

function checkVersion(doc: JsonObject): void {
  const asset = requiredObject(doc, 'asset', '');
  const version = requiredString(asset, 'version', 'asset');
  if (!/^2\.\d+$/.test(version)) fail('asset.version', `is ${JSON.stringify(version)}; only glTF 2.x is supported`);
}

function stringList(doc: JsonObject, key: string): string[] {
  return optionalArray(doc, key, '').map((item, i) => {
    if (typeof item !== 'string') fail(`${key}[${i}]`, 'must be a string');
    return item;
  });
}

/** The reader implements no extension: a required one is an error, a used one is dropped. */
function checkExtensions(ctx: ReadContext): void {
  const required = stringList(ctx.doc, 'extensionsRequired');
  if (required.length > 0) fail('extensionsRequired', `names ${required[0]}, which this reader does not support`);
  for (const name of stringList(ctx.doc, 'extensionsUsed')) warn(ctx, `extension ${name} dropped`);
}

function checkListLimits(doc: JsonObject): void {
  const nodes = optionalArray(doc, 'nodes', '').length;
  if (nodes > GLTF_LIMITS.maxNodes) fail('nodes', `has ${nodes} entries, more than the limit of ${GLTF_LIMITS.maxNodes}`);
  const images = optionalArray(doc, 'images', '').length;
  if (images > GLTF_LIMITS.maxImages) fail('images', `has ${images} entries, more than the limit of ${GLTF_LIMITS.maxImages}`);
}

function readDocument(json: unknown, source: BufferSource, containerWarnings: readonly string[]): GltfAsset {
  const doc = asObject(json, 'the document');
  checkVersion(doc);
  checkListLimits(doc);
  const ctx = createContext(doc, source);
  for (const message of containerWarnings) warn(ctx, message);
  checkExtensions(ctx);
  if (optionalArray(doc, 'cameras', '').length > 0) warn(ctx, 'cameras dropped');

  const images = readImages(ctx);
  const materials = readMaterials(ctx, images.length);
  const meshes = readMeshes(ctx, materials.length);
  const nodeCount = optionalArray(doc, 'nodes', '').length;
  const skins = readSkins(ctx, nodeCount);
  const { nodes, roots } = readNodeTree(ctx, meshes, skins);
  const animations = readAnimations(ctx, nodeCount);
  return { roots, nodes, meshes, materials, images, skins, animations, warnings: [...ctx.warnings] };
}

/** Reads a binary glTF file (.glb). Throws on anything it cannot read safely. */
export function parseGlb(bytes: Uint8Array): GltfAsset {
  const container = readGlbContainer(bytes, GLTF_LIMITS.maxFileBytes);
  const skipped = container.skippedChunkTypes.map(
    (type) => `GLB chunk of unknown type 0x${type.toString(16).padStart(8, '0')} skipped`,
  );
  return readDocument(container.json, { kind: 'glb', bin: container.bin }, skipped);
}

/**
 * Reads a glTF JSON document (.gltf) whose buffers and images are separate files.
 * `resolve` gets a relative file name from the document and returns that file's bytes.
 */
export function parseGltf(json: unknown, resolve: (uri: string) => Uint8Array): GltfAsset {
  return readDocument(json, { kind: 'gltf', resolve }, []);
}
