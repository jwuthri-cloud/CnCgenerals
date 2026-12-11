// tools/lib/gltf-asset-writer.mjs (docs/spike/asset-spec.md, sections 12.3 and 12.9): an asset written and read back
// with parseGlb equals the input (nodes, mesh attributes, joints and weights in byte and short form, 16- and 32-bit
// index lists, materials, skin, animations); with a base colour texture and texture coordinates too (section 14.2);
// the component types and key-time bounds in the file; the same asset gives the same bytes; what the writer refuses.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseGlb, type GltfAsset, type GltfMaterial, type GltfPrimitive } from '../src/assets/gltf/index.ts';

type WriterModule = { writeGltfAsset(asset: GltfAsset, info: { generator: string; copyright: string }): Uint8Array };

// The writer is plain JavaScript under tools/; load it by URL so that the type-check skips it.
const WRITER_URL = new URL('../tools/lib/gltf-asset-writer.mjs', import.meta.url).href;
const { writeGltfAsset } = (await import(WRITER_URL)) as WriterModule;

const INFO = { generator: 'test', copyright: 'Someone, CC-BY-4.0' };
const UNSIGNED_BYTE = 5121;
const UNSIGNED_SHORT = 5123;
const UNSIGNED_INT = 5125;
/** Byte offset of the JSON chunk's data in a GLB file: file header (12) and chunk header (8). */
const GLB_JSON_OFFSET = 20;
/** A skin this long needs joint numbers above 255, so they are written as unsigned shorts. */
const LONG_SKIN_JOINTS = 300;
/** The most vertices that 16-bit indices address. */
const MAX_VERTICES_FOR_16_BIT_INDICES = 0xffff;
/** One vertex more than 16-bit indices address. */
const VERTICES_FOR_32_BIT_INDICES = 0x10000;

type Json = Record<string, unknown>;
type Accessor = { componentType: number; count: number; type: string; min?: number[]; max?: number[] };

function glbJson(bytes: Uint8Array): Json {
  const length = new DataView(bytes.buffer, bytes.byteOffset).getUint32(12, true);
  return JSON.parse(new TextDecoder().decode(bytes.subarray(GLB_JSON_OFFSET, GLB_JSON_OFFSET + length))) as Json;
}

function material(name: string, change: Partial<GltfMaterial> = {}): GltfMaterial {
  return {
    name,
    baseColor: [0.5, 0.25, 0.125, 1],
    baseColorImage: -1,
    metallic: 0.25,
    roughness: 0.75,
    normalImage: -1,
    emissive: [0, 0, 0],
    emissiveImage: -1,
    alphaMode: 'OPAQUE',
    alphaCutoff: 0.5,
    doubleSided: false,
    ...change,
  };
}

/** A primitive of one triangle per three vertices, normals up, `joints` and `weights` four per vertex or null. */
function primitive(materialIndex: number, positions: number[], skin: { joints: number[]; weights: number[] } | null): GltfPrimitive {
  const vertices = positions.length / 3;
  return {
    material: materialIndex,
    positions: Float32Array.from(positions),
    normals: Float32Array.from({ length: vertices * 3 }, (_, i) => (i % 3 === 1 ? 1 : 0)),
    uvs: null,
    colors: null,
    joints: skin === null ? null : Uint16Array.from(skin.joints),
    weights: skin === null ? null : Float32Array.from(skin.weights),
    indices: Uint32Array.from({ length: vertices }, (_, i) => i),
  };
}

/** A static primitive of `vertices` vertices with the default material and one triangle that uses the last vertex. */
function wideStatic(vertices: number): GltfPrimitive {
  const wide = primitive(-1, Array.from({ length: vertices * 3 }, (_, i) => (i % 3) + Math.floor(i / 3) / vertices), null);
  wide.indices = Uint32Array.from([0, 1, vertices - 1]);
  return wide;
}

/**
 * Node 0 "Root" (all three transform parts) with the skinned mesh node 1, the static mesh node 2 and the joints from
 * node 3 on. Mesh 0 has a primitive whose largest joint number is 255 (bytes) and one whose largest is 256 (shorts);
 * mesh 1 has a primitive with the default material, one with 65,535 vertices (the most for 16-bit indices) and one
 * with 65,536 vertices (32-bit indices). Two materials, one with every optional field set; one skin; one animation
 * with LINEAR and STEP channels on translation, rotation and scale.
 */
function sampleAsset(): GltfAsset {
  const jointNodes = Array.from({ length: LONG_SKIN_JOINTS }, (_, i) => 3 + i);
  return {
    roots: [0],
    nodes: [
      { name: 'Root', parent: -1, children: [1, 2, ...jointNodes], translation: [1, 2, 3], rotation: [0, 0.6, 0, 0.8], scale: [2, 2, 2], mesh: -1, skin: -1 },
      { name: 'Body', parent: 0, children: [], translation: [0, 0, 0], rotation: [0, 0, 0, 1], scale: [1, 1, 1], mesh: 0, skin: 0 },
      { name: '', parent: 0, children: [], translation: [0, 0.5, 0], rotation: [0, 0, 0, 1], scale: [1, 1, 1], mesh: 1, skin: -1 },
      ...jointNodes.map((_, i) => ({
        name: `joint${i}`,
        parent: 0,
        children: [],
        translation: [i / 8, 1, 0] as [number, number, number],
        rotation: [0, 0, 0, 1] as [number, number, number, number],
        scale: [1, 1, 1] as [number, number, number],
        mesh: -1,
        skin: -1,
      })),
    ],
    meshes: [
      {
        name: 'Skinned',
        primitives: [
          primitive(0, [0, 0, 0, 1, 0, 0, 0, 1, 0], { joints: [0, 0, 0, 0, 1, 255, 0, 0, 2, 0, 0, 0], weights: [1, 0, 0, 0, 0.5, 0.5, 0, 0, 1, 0, 0, 0] }),
          primitive(1, [0, 0, 1, 1, 0, 1, 0, 1, 1], { joints: [256, 0, 0, 0, 256, 3, 0, 0, 4, 0, 0, 0], weights: [1, 0, 0, 0, 0.75, 0.25, 0, 0, 1, 0, 0, 0] }),
        ],
      },
      {
        name: 'Static',
        primitives: [primitive(-1, [0, 0, 0, 0, 0, 1, 1, 0, 0], null), wideStatic(MAX_VERTICES_FOR_16_BIT_INDICES), wideStatic(VERTICES_FOR_32_BIT_INDICES)],
      },
    ],
    materials: [material('Plain'), material('Every field', { emissive: [0.25, 0.5, 0], alphaMode: 'BLEND', alphaCutoff: 0.25, doubleSided: true })],
    images: [],
    skins: [
      {
        name: 'Skin',
        joints: jointNodes,
        inverseBindMatrices: Float32Array.from(jointNodes.flatMap((_, i) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -i / 8, -1, 0, 1])),
      },
    ],
    animations: [
      {
        name: 'Clip',
        duration: 1,
        channels: [
          { node: 3, path: 'translation', interpolation: 'LINEAR', times: Float32Array.from([0, 0.5, 1]), values: Float32Array.from([0, 1, 0, 0, 1.5, 0, 0, 1, 0]) },
          { node: 4, path: 'rotation', interpolation: 'STEP', times: Float32Array.from([0, 0.25]), values: Float32Array.from([0, 0, 0, 1, 0, 0.6, 0, 0.8]) },
          { node: 5, path: 'scale', interpolation: 'LINEAR', times: Float32Array.from([0.125, 0.75]), values: Float32Array.from([1, 1, 1, 2, 2, 2]) },
        ],
      },
    ],
    warnings: [],
  };
}

test('writeGltfAsset: an asset written and read back with parseGlb equals the input', () => {
  const asset = sampleAsset();
  assert.deepEqual(parseGlb(writeGltfAsset(asset, INFO)), asset);
});

test('writeGltfAsset: component types, key-time bounds, the asset fields and the values it leaves out', () => {
  const json = glbJson(writeGltfAsset(sampleAsset(), INFO));
  assert.deepEqual(json.asset, { version: '2.0', ...INFO });
  const accessors = json.accessors as Accessor[];
  const meshes = json.meshes as { primitives: { attributes: Record<string, number>; indices: number }[] }[];
  const [bytes, shorts] = meshes[0].primitives;
  assert.equal(accessors[bytes.attributes.JOINTS_0].componentType, UNSIGNED_BYTE, 'largest joint number 255: bytes');
  assert.equal(accessors[shorts.attributes.JOINTS_0].componentType, UNSIGNED_SHORT, 'largest joint number 256: shorts');
  assert.equal(accessors[bytes.indices].componentType, UNSIGNED_SHORT);
  assert.equal(accessors[meshes[1].primitives[1].indices].componentType, UNSIGNED_SHORT, '65,535 vertices: 16-bit indices');
  assert.equal(accessors[meshes[1].primitives[2].indices].componentType, UNSIGNED_INT, '65,536 vertices: 32-bit indices');
  assert.deepEqual(Object.keys(meshes[1].primitives[0].attributes), ['POSITION', 'NORMAL'], 'a static primitive has no joints or weights');
  const [{ samplers }] = json.animations as { samplers: { input: number; interpolation: string }[] }[];
  assert.deepEqual(
    samplers.map(({ input, interpolation }) => [interpolation, accessors[input].min, accessors[input].max]),
    [
      ['LINEAR', [0], [1]],
      ['STEP', [0], [0.25]],
      ['LINEAR', [0.125], [0.75]],
    ],
  );
  const [plain] = json.materials as Json[];
  assert.deepEqual(plain, { name: 'Plain', pbrMetallicRoughness: { baseColorFactor: [0.5, 0.25, 0.125, 1], metallicFactor: 0.25, roughnessFactor: 0.75 } });
  const nodes = json.nodes as Json[];
  assert.deepEqual(nodes[2], { translation: [0, 0.5, 0], mesh: 1 }, 'no empty name, no default rotation or scale');
  assert.equal('images' in json || 'textures' in json, false);
});

test('writeGltfAsset: the same asset gives the same bytes', () => {
  assert.deepEqual(writeGltfAsset(sampleAsset(), INFO), writeGltfAsset(sampleAsset(), INFO));
});

/** The first bytes of a PNG file: enough for the reader to take it as an image. */
const PNG_SIGNATURE = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];

/** The sample asset with two images, the second one the base colour texture of material 1, and texture coordinates on its primitive. */
function texturedAsset(): GltfAsset {
  const asset = sampleAsset();
  asset.images.push(
    { name: 'first', mimeType: 'image/png', bytes: Uint8Array.from([...PNG_SIGNATURE, 1, 2, 3]) },
    { name: '', mimeType: 'image/png', bytes: Uint8Array.from([...PNG_SIGNATURE, 4, 5]) },
  );
  asset.materials[1].baseColorImage = 1;
  asset.meshes[0].primitives[1].uvs = Float32Array.from([0, 0, 1, 0, 0.5, 1]);
  return asset;
}

test('writeGltfAsset: an asset with a base colour texture and texture coordinates is read back equal, one texture per image', () => {
  const asset = texturedAsset();
  const bytes = writeGltfAsset(asset, INFO);
  assert.deepEqual(parseGlb(bytes), asset);
  const json = glbJson(bytes);
  assert.deepEqual(json.textures, [{ source: 0 }, { source: 1 }]);
  assert.equal('samplers' in json, false, 'no sampler: the reader would warn that it drops its settings');
  const accessors = json.accessors as Accessor[];
  const meshes = json.meshes as { primitives: { attributes: Record<string, number> }[] }[];
  const uv = accessors[meshes[0].primitives[1].attributes.TEXCOORD_0];
  assert.deepEqual([uv.type, uv.count], ['VEC2', 3]);
  assert.equal('TEXCOORD_0' in meshes[0].primitives[0].attributes, false);
});

test('writeGltfAsset: a normal texture is written and read back', () => {
  const asset = texturedAsset();
  asset.materials[0].normalImage = 0;
  asset.meshes[0].primitives[0].uvs = Float32Array.from([0, 0, 1, 0, 0, 1]);
  assert.deepEqual(parseGlb(writeGltfAsset(asset, INFO)), asset);
});

test('writeGltfAsset refuses emissive textures, a missing image, missing normals, vertex colours and joints without weights', () => {
  const refuses = (change: (asset: GltfAsset) => void, message: string): void => {
    const asset = sampleAsset();
    change(asset);
    assert.throws(() => writeGltfAsset(asset, INFO), { message });
  };
  refuses(
    (asset) => (asset.materials[0].emissiveImage = 0),
    'gltf-asset-writer: material 0 "Plain" uses a texture (emissiveImage); this writer writes base colour and normal textures only',
  );
  refuses((asset) => (asset.materials[0].normalImage = 0), 'gltf-asset-writer: material 0 "Plain" names image 0, the asset has 0');
  refuses((asset) => (asset.materials[0].baseColorImage = 0), 'gltf-asset-writer: material 0 "Plain" names image 0, the asset has 0');
  refuses((asset) => (asset.meshes[1].primitives[0].normals = null), 'gltf-asset-writer: mesh 1 "Static" primitive 0 has no normals');
  refuses(
    (asset) => (asset.meshes[0].primitives[0].colors = new Float32Array(12)),
    'gltf-asset-writer: mesh 0 "Skinned" primitive 0 has vertex colours, which this writer does not write',
  );
  refuses(
    (asset) => (asset.meshes[0].primitives[0].weights = null),
    'gltf-asset-writer: mesh 0 "Skinned" primitive 0 must have both joints and weights, or neither',
  );
});
