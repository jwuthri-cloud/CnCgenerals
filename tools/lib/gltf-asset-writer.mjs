// Writes a parsed glTF asset (the reader's GltfAsset shape, src/assets/gltf/types.ts) back to a GLB file with
// tools/lib/glb-writer.mjs (docs/spike/asset-spec.md, section 12.3). It writes skinned, texture-free assets: nodes,
// meshes with positions, normals, joints, weights and index lists, materials without textures, skins and animations.
// It refuses what it cannot write instead of dropping it: an image, a material with a texture, a primitive without
// normals, with texture coordinates or with vertex colours. A caller that wants texture coordinates gone sets them to
// null first, so that the drop is its own decision.
// Values that equal the glTF default are left out, so the reader gives them back as they were.
// The same asset gives byte-identical files.

import { createGlbWriter } from './glb-writer.mjs';

const TRIANGLES = 4;
/** Largest vertex count that 16-bit indices can address (65,535 itself is reserved as a restart marker). */
const MAX_16_BIT_VERTICES = 0xffff;
/** Joint numbers below this fit in unsigned bytes. */
const BYTE_JOINT_LIMIT = 256;

const DEFAULT_TRANSLATION = [0, 0, 0];
const DEFAULT_ROTATION = [0, 0, 0, 1];
const DEFAULT_SCALE = [1, 1, 1];
const DEFAULT_EMISSIVE = [0, 0, 0];
const DEFAULT_ALPHA_MODE = 'OPAQUE';
const DEFAULT_ALPHA_CUTOFF = 0.5;
const ACCESSOR_TYPE_OF_PATH = { translation: 'VEC3', rotation: 'VEC4', scale: 'VEC3' };

function sameNumbers(a, b) {
  return a.length === b.length && a.every((value, index) => value === b[index]);
}

/** Copies `name` into `json` when it is not empty: the reader gives '' for a missing name. */
function withName(json, name) {
  if (name !== '') json.name = name;
  return json;
}

function checkTextureFree(asset) {
  if (asset.images.length > 0) {
    throw new Error(`gltf-asset-writer: the asset has ${asset.images.length} image(s); this writer writes texture-free assets only`);
  }
  asset.materials.forEach((material, index) => {
    for (const key of ['baseColorImage', 'normalImage', 'emissiveImage']) {
      if (material[key] !== -1) throw new Error(`gltf-asset-writer: material ${index} "${material.name}" uses a texture (${key}); this writer writes texture-free assets only`);
    }
  });
}

function nodeJson(node) {
  const json = withName({}, node.name);
  if (node.children.length > 0) json.children = [...node.children];
  if (!sameNumbers(node.translation, DEFAULT_TRANSLATION)) json.translation = [...node.translation];
  if (!sameNumbers(node.rotation, DEFAULT_ROTATION)) json.rotation = [...node.rotation];
  if (!sameNumbers(node.scale, DEFAULT_SCALE)) json.scale = [...node.scale];
  if (node.mesh !== -1) json.mesh = node.mesh;
  if (node.skin !== -1) json.skin = node.skin;
  return json;
}

function materialJson(material) {
  const json = withName({}, material.name);
  json.pbrMetallicRoughness = { baseColorFactor: [...material.baseColor], metallicFactor: material.metallic, roughnessFactor: material.roughness };
  if (!sameNumbers(material.emissive, DEFAULT_EMISSIVE)) json.emissiveFactor = [...material.emissive];
  if (material.alphaMode !== DEFAULT_ALPHA_MODE) json.alphaMode = material.alphaMode;
  if (material.alphaCutoff !== DEFAULT_ALPHA_CUTOFF) json.alphaCutoff = material.alphaCutoff;
  if (material.doubleSided) json.doubleSided = true;
  return json;
}

function primitiveJson(writer, primitive, where) {
  if (primitive.normals === null) throw new Error(`gltf-asset-writer: ${where} has no normals`);
  if (primitive.uvs !== null) throw new Error(`gltf-asset-writer: ${where} has texture coordinates; this writer writes texture-free assets only`);
  if (primitive.colors !== null) throw new Error(`gltf-asset-writer: ${where} has vertex colours, which this writer does not write`);
  if ((primitive.joints === null) !== (primitive.weights === null)) {
    throw new Error(`gltf-asset-writer: ${where} must have both joints and weights, or neither`);
  }
  const attributes = {
    POSITION: writer.accessor(Float32Array.from(primitive.positions), 'VEC3', { target: 'vertex', bounds: true }),
    NORMAL: writer.accessor(Float32Array.from(primitive.normals), 'VEC3', { target: 'vertex' }),
  };
  if (primitive.joints !== null) {
    const JointArray = primitive.joints.every((joint) => joint < BYTE_JOINT_LIMIT) ? Uint8Array : Uint16Array;
    attributes.JOINTS_0 = writer.accessor(JointArray.from(primitive.joints), 'VEC4', { target: 'vertex' });
    attributes.WEIGHTS_0 = writer.accessor(Float32Array.from(primitive.weights), 'VEC4', { target: 'vertex' });
  }
  const IndexArray = primitive.positions.length / 3 <= MAX_16_BIT_VERTICES ? Uint16Array : Uint32Array;
  const json = { attributes, indices: writer.accessor(IndexArray.from(primitive.indices), 'SCALAR', { target: 'index' }) };
  if (primitive.material !== -1) json.material = primitive.material;
  json.mode = TRIANGLES;
  return json;
}

function meshJson(writer, mesh, index) {
  const json = withName({}, mesh.name);
  json.primitives = mesh.primitives.map((primitive, p) => primitiveJson(writer, primitive, `mesh ${index} "${mesh.name}" primitive ${p}`));
  return json;
}

function skinJson(writer, skin) {
  const json = withName({}, skin.name);
  json.inverseBindMatrices = writer.accessor(Float32Array.from(skin.inverseBindMatrices), 'MAT4');
  json.joints = [...skin.joints];
  return json;
}

/** One sampler per channel: key times with min and max (glTF requires them), then the values. */
function animationJson(writer, animation) {
  const samplers = animation.channels.map((channel) => ({
    input: writer.accessor(Float32Array.from(channel.times), 'SCALAR', { bounds: true }),
    interpolation: channel.interpolation,
    output: writer.accessor(Float32Array.from(channel.values), ACCESSOR_TYPE_OF_PATH[channel.path]),
  }));
  const json = withName({}, animation.name);
  json.channels = animation.channels.map((channel, index) => ({ sampler: index, target: { node: channel.node, path: channel.path } }));
  json.samplers = samplers;
  return json;
}

/** Adds `list` to `document` under `key` when it is not empty: glTF lists hold at least one entry. */
function addList(document, key, list) {
  if (list.length > 0) document[key] = list;
}

/**
 * The GLB file of a parsed, texture-free asset. `info` gives the document's `asset.generator` and `asset.copyright`.
 * The reader's `warnings` are not written: a caller that must not lose data checks them before.
 */
export function writeGltfAsset(asset, info) {
  checkTextureFree(asset);
  const writer = createGlbWriter();
  const document = {
    asset: { version: '2.0', generator: info.generator, copyright: info.copyright },
    scene: 0,
    scenes: [asset.roots.length > 0 ? { nodes: [...asset.roots] } : {}],
  };
  addList(document, 'nodes', asset.nodes.map(nodeJson));
  addList(document, 'meshes', asset.meshes.map((mesh, index) => meshJson(writer, mesh, index)));
  addList(document, 'materials', asset.materials.map(materialJson));
  addList(document, 'skins', asset.skins.map((skin) => skinJson(writer, skin)));
  addList(document, 'animations', asset.animations.map((animation) => animationJson(writer, animation)));
  return writer.write(document);
}
