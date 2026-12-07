// The plain-data rules of the Babylon.js side (src/render/assets): emission, the geometry chosen per model kind,
// and the texture budget. The engine calls themselves are checked in the browser on the asset sheet.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseGlb } from '../src/assets/gltf/index.ts';
import { emissiveSetup, LINEAR_TO_GAMMA } from '../src/render/assets/emissive.ts';
import { flattenForKind } from '../src/render/assets/flatten.ts';
import { checkTexturePixels, MAX_MODEL_TEXTURE_PIXELS } from '../src/render/assets/image-size.ts';
import type { ManifestModel } from '../src/render/assets/manifest.ts';
import { FLOAT, GltfBuilder, UNSIGNED_BYTE } from './helpers/glb-writer.ts';

test('emission without a texture is the factor, in gamma space', () => {
  assert.deepEqual(emissiveSetup([0.25, 0, 1], false, 'Lamp'), {
    color: [Math.pow(0.25, LINEAR_TO_GAMMA), 0, 1],
    textureLevel: null,
    warning: null,
  });
});

test('emission with a texture multiplies the factor into the texture level; the colour, which Babylon adds, is black', () => {
  assert.deepEqual(emissiveSetup([1, 1, 1], true, 'Lamp'), { color: [0, 0, 0], textureLevel: 1, warning: null });
  assert.deepEqual(emissiveSetup([0.5, 0.5, 0.5], true, 'Lamp'), {
    color: [0, 0, 0],
    textureLevel: Math.pow(0.5, LINEAR_TO_GAMMA),
    warning: null,
  });
  // glTF multiplies by a zero factor: no glow, whatever the texture holds.
  assert.deepEqual(emissiveSetup([0, 0, 0], true, 'Lamp'), { color: [0, 0, 0], textureLevel: null, warning: null });
  // One level cannot hold three channels: the brightest is used, and the model says so.
  assert.deepEqual(emissiveSetup([1, 0.5, 0], true, 'Lamp'), {
    color: [0, 0, 0],
    textureLevel: 1,
    warning: 'emissive factor (1, 0.5, 0) of material "Lamp" is not grey; its texture glows with the brightest channel',
  });
});

function entry(kind: ManifestModel['kind']): ManifestModel {
  return {
    id: 'test-model',
    file: 'models/test-model/test-model.glb',
    kind,
    lengthTiles: 1,
    heightTiles: null,
    yawDegrees: 0,
    parts: { turret: null },
    teamColor: { mode: 'none' },
    animations: { idle: null, walk: null, fire: null },
  };
}

/** A static node 'Hull' (unless `withStatic` is false) and a skinned node 'Tracks', both with one triangle. */
function skinnedVehicle(withStatic: boolean): Uint8Array {
  const b = new GltfBuilder();
  const position = b.addAccessor({ type: 'VEC3', componentType: FLOAT, values: [0, 0, 0, 1, 0, 0, 0, 0, 1] });
  const joints = b.addAccessor({ type: 'VEC4', componentType: UNSIGNED_BYTE, values: new Array<number>(12).fill(0) });
  const weights = b.addAccessor({ type: 'VEC4', componentType: UNSIGNED_BYTE, normalized: true, values: [255, 0, 0, 0, 255, 0, 0, 0, 255, 0, 0, 0] });
  b.add('meshes', { primitives: [{ attributes: { POSITION: position } }] });
  b.add('meshes', { primitives: [{ attributes: { POSITION: position, JOINTS_0: joints, WEIGHTS_0: weights } }] });
  const bone = b.add('nodes', { name: 'Bone' });
  b.add('skins', { joints: [bone] });
  const roots = [bone, b.add('nodes', { name: 'Tracks', mesh: 1, skin: 0 })];
  if (withStatic) roots.push(b.add('nodes', { name: 'Hull', mesh: 0 }));
  b.add('scenes', { nodes: roots });
  return b.toGlb();
}

test('skinned meshes of a vehicle or building are not shown, and the model says which', () => {
  const warnings: string[] = [];
  const parts = flattenForKind(parseGlb(skinnedVehicle(true)), entry('vehicle'), warnings);
  assert.equal(parts.length, 1);
  assert.equal(parts[0].primitives[0].indices.length, 3);
  assert.deepEqual(warnings, ['skinned meshes are shown only for kind "infantry"; not shown: Tracks']);
});

test('a vehicle or building whose every mesh is skinned is an error that says why', () => {
  assert.throws(() => flattenForKind(parseGlb(skinnedVehicle(false)), entry('building'), []), {
    message: 'test-model: every mesh is skinned, and skinned meshes are shown only for kind "infantry", not "building"',
  });
});

test('infantry shows its skinned meshes and names the static ones it leaves out', () => {
  const warnings: string[] = [];
  const parts = flattenForKind(parseGlb(skinnedVehicle(true)), entry('infantry'), warnings);
  assert.equal(parts[0].primitives[0].indices.length, 3);
  assert.deepEqual(warnings, ['static meshes of a skinned model are not shown yet: Hull']);
});

/** The first 24 bytes of a PNG: signature and IHDR with the given size; the size check reads nothing more. */
function pngHeader(width: number, height: number): Uint8Array {
  const bytes = new Uint8Array(24);
  bytes.set([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0, 0, 0, 13, 0x49, 0x48, 0x44, 0x52]);
  const view = new DataView(bytes.buffer);
  view.setUint32(16, width);
  view.setUint32(20, height);
  return bytes;
}

test('the textures of one model have a pixel budget, checked before any is decoded', () => {
  const image = (name: string, side: number) => ({ name, bytes: pngHeader(side, side), mimeType: 'image/png' as const });
  // One 8192 x 8192 image fills the budget exactly.
  assert.equal(MAX_MODEL_TEXTURE_PIXELS, 8192 * 8192);
  assert.equal(checkTexturePixels([image('a', 8192)]), MAX_MODEL_TEXTURE_PIXELS);
  // Each image is allowed on its own; together they pass the budget by one pixel.
  assert.throws(() => checkTexturePixels([image('a', 8192), image('b', 1)]), {
    message: `the textures of the model have ${MAX_MODEL_TEXTURE_PIXELS + 1} pixels together, more than the limit of ${MAX_MODEL_TEXTURE_PIXELS}`,
  });
  assert.throws(() => checkTexturePixels([image('model/image3', 9000)]), {
    message: 'model/image3: image is 9000 x 9000 pixels; each side must be 1 to 8192',
  });
});
