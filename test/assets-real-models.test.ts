// Every model of public/assets/models.json, read from disk and prepared as the game does (docs/spike/asset-spec.md,
// sections 10.8, 11.6 and 12.9), and the measured facts of the downloaded and converted models. The files are
// untrusted data: only parsed.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { parseGlb, type GltfAsset } from '../src/assets/gltf/index.ts';
import { modelScale, parseManifest, type ManifestModel } from '../src/render/assets/manifest.ts';
import { prepareModel, type PreparedModel } from '../src/render/assets/prepare.ts';
import { largestSkinningDifference, skinOf } from './helpers/prepared-skin.ts';

const ASSETS = join(import.meta.dirname, '..', 'public', 'assets');
const manifest = parseManifest(JSON.parse(readFileSync(join(ASSETS, 'models.json'), 'utf8')));

function read(entry: ManifestModel): GltfAsset {
  // Every manifest model is a .glb today; a .gltf with separate files would need the page's download rules.
  assert.match(entry.file, /\.glb$/, `${entry.id}: only .glb files are read by this test`);
  return parseGlb(new Uint8Array(readFileSync(join(ASSETS, entry.file))));
}

function prepare(entry: ManifestModel): PreparedModel {
  return prepareModel(read(entry), entry);
}

function entryById(id: string): ManifestModel {
  const entry = manifest.models.find((model) => model.id === id);
  if (entry === undefined) throw new Error(`model "${id}" is not in the manifest`);
  return entry;
}

function preparedById(id: string): PreparedModel {
  return prepare(entryById(id));
}

test('every model of the manifest is read and prepared without error', () => {
  assert.ok(manifest.models.length > 0);
  for (const entry of manifest.models) {
    const prepared = prepare(entry);
    assert.equal(prepared.id, entry.id);
    assert.ok(prepared.groups.length > 0, `${entry.id}: no groups`);
    assert.ok(prepared.triangles > 0, `${entry.id}: no triangles`);
    // The fit scales the larger horizontal side to the manifest's length, or the height to its height.
    const scale = modelScale(entry);
    const measured = scale.by === 'length' ? Math.max(prepared.size.length, prepared.size.width) : prepared.size.height;
    assert.ok(Math.abs(measured - scale.tiles) < 1e-4, `${entry.id}: ${scale.by} ${measured}, manifest ${scale.tiles}`);
  }
});

test('Humvee: 8,148 triangles in one textured tint group, no warnings', () => {
  const humvee = preparedById('humvee-madtrollstudio');
  assert.equal(humvee.triangles, 8148);
  assert.deepEqual(humvee.parts.map((part) => part.name), ['body']);
  assert.equal(humvee.groups.length, 1);
  const [group] = humvee.groups;
  // The strength is a look setting of the manifest, not a fact of the file: the group carries it unchanged.
  const rule = entryById('humvee-madtrollstudio').teamColor;
  if (rule.mode !== 'tint') assert.fail(`the manifest gives the Humvee the team colour mode "${rule.mode}", not "tint"`);
  assert.deepEqual([group.team, group.tintStrength], ['tint', rule.strength]);
  assert.ok(group.baseColorImage >= 0, 'the palette texture is used');
  assert.notEqual(group.uvs, null);
  assert.deepEqual(humvee.warnings, []);
});

test('M939 truck: 9,938 triangles in one paint group and one none group, no warnings', () => {
  const truck = preparedById('m939-truck-jtoastie');
  assert.equal(truck.triangles, 9938);
  assert.equal(truck.materials, 11);
  // Groups follow the file's material order; the file lists an untinted material first.
  assert.deepEqual(
    truck.groups.map((group) => [group.team, group.baseColorImage, group.uvs]),
    [
      ['none', -1, null],
      ['paint', -1, null],
    ],
  );
  assert.deepEqual(truck.warnings, []);
});

/** Triangles of each part of a prepared model, by part name. */
function trianglesByPart(prepared: PreparedModel): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const group of prepared.groups) {
    const name = prepared.parts[group.part].name;
    counts[name] = (counts[name] ?? 0) + group.indices.length / 3;
  }
  return counts;
}

test('Super Tank (converted from OBJ): 2,796 triangles, a body of 2,252 and a turret of 544, no warnings', () => {
  const tank = preparedById('tank-zsky');
  assert.equal(tank.triangles, 2796);
  assert.deepEqual(tank.parts.map((part) => part.name), ['body', 'Turret']);
  assert.deepEqual(trianglesByPart(tank), { body: 2252, Turret: 544 });
  assert.deepEqual(tank.warnings, []);
});

test('Jeep and pickup (converted from OBJ): triangle counts, one part, the painted body, no warnings', () => {
  // The painted triangles are those of the material that the manifest names: "DarkGreen_Jeep", "DarkGreen_ScoutCar".
  for (const [id, triangles, painted] of [
    ['jeep-zsky', 1942, 570],
    ['pickup-zsky', 1820, 234],
  ] as const) {
    const vehicle = preparedById(id);
    assert.equal(vehicle.triangles, triangles, id);
    assert.deepEqual(vehicle.parts.map((part) => part.name), ['body'], id);
    const paintedGroups = vehicle.groups.filter((group) => group.team === 'paint');
    assert.equal(paintedGroups.length, 1, id);
    assert.equal(paintedGroups[0].indices.length / 3, painted, id);
    assert.equal(vehicle.groups.length, 2, `${id}: one painted group and one that keeps its colours`);
    assert.deepEqual(vehicle.warnings, [], id);
  }
});

test('the three buildings (converted from OBJ): triangle counts, one part each, no warnings', () => {
  for (const [id, triangles] of [
    ['radio-station-zsky', 832],
    ['quarter-zsky', 784],
    ['storage-zsky', 1028],
  ] as const) {
    const building = preparedById(id);
    assert.equal(building.triangles, triangles, id);
    assert.deepEqual(building.parts.map((part) => part.name), ['body'], id);
    assert.deepEqual(building.warnings, [], id);
  }
});

/** The two soldiers (section 12): the same body, with the rifle or the launcher; triangles of each. */
const SOLDIERS = [
  ['soldier-rifle-jtoastie', 4829],
  ['soldier-rocket-jtoastie', 4817],
] as const;
/** Triangles of the materials "Jacket" (1,021) and "Pants" (559) of the downloaded body. */
const JACKET_AND_PANTS_TRIANGLES = 1580;

test('the two soldiers: triangles, 40 joints, clips idle, walk and fire, one part, the painted jacket and pants, no warnings', () => {
  for (const [id, triangles] of SOLDIERS) {
    const soldier = preparedById(id);
    assert.equal(soldier.triangles, triangles, id);
    assert.deepEqual(soldier.parts.map((part) => part.name), ['body'], id);
    const skin = skinOf(soldier);
    assert.equal(skin.joints, 40, id);
    assert.deepEqual(
      skin.clips,
      [
        { name: 'idle', start: 0, frames: 33 },
        { name: 'walk', start: 33, frames: 14 },
        { name: 'fire', start: 47, frames: 12 },
      ],
      id,
    );
    assert.equal(skin.matrices.length, 59 * 41 * 16, id);
    const painted = soldier.groups.filter((group) => group.team === 'paint');
    assert.deepEqual(painted.map((group) => group.indices.length / 3), [JACKET_AND_PANTS_TRIANGLES], id);
    for (const group of soldier.groups) assert.ok(group.joints !== null && group.weights !== null, `${id}: a group without joints or weights`);
    assert.deepEqual(soldier.warnings, [], id);
  }
});

test('the two soldiers: CPU skinning with PreparedSkin.matrices gives bakeClip mapped through the fit, within 1e-4 tiles', (t) => {
  for (const [id] of SOLDIERS) {
    // Without team colour every material of the soldier has the same look: one group, in bakeClip's vertex order.
    const entry: ManifestModel = { ...entryById(id), teamColor: { mode: 'none' } };
    const asset = read(entry);
    const largest = largestSkinningDifference(asset, prepareModel(asset, entry), entry);
    t.diagnostic(`${id}: largest difference ${largest} tiles`);
    assert.ok(largest < 1e-4, `${id}: largest difference ${largest} tiles`);
  }
});

test('the Sketchfab models (copied with fewer textures, sections 14 and 15): triangles, images, groups, no warnings', () => {
  // The match's models keep full-size textures and their normal maps (the Unity build draws them, section 15).
  const expected: Record<string, { triangles: number; images: number; maxPngSide: number; normals?: boolean }> = {
    'abrams-gsr19891': { triangles: 15586, images: 2, maxPngSide: 512 },
    'bradley-gsr19891': { triangles: 16591, images: 2, maxPngSide: 512 },
    't72-vitlabs': { triangles: 3494, images: 6, maxPngSide: 1024, normals: true },
    'm1-abrams-galuppo': { triangles: 1542, images: 1, maxPngSide: 64 },
    't80b-galuppo': { triangles: 2267, images: 1, maxPngSide: 64 },
    'lazar3-polyte': { triangles: 8675, images: 0, maxPngSide: 0 },
    'soldier-rifle-oliveira': { triangles: 1432, images: 1, maxPngSide: 1024 },
    'soldier-rocket-oliveira': { triangles: 1420, images: 1, maxPngSide: 1024 },
    'factory-kifir': { triangles: 6776, images: 8, maxPngSide: 1024, normals: true },
  };
  for (const [id, facts] of Object.entries(expected)) {
    const entry = entryById(id);
    const asset = read(entry);
    assert.deepEqual(asset.warnings, [], `${id}: the copy says everything that it holds`);
    assert.equal(asset.images.length, facts.images, `${id}: images`);
    assert.ok(asset.materials.every((material) => material.emissiveImage === -1 && (facts.normals === true) === (material.normalImage >= 0)), `${id}: base colour textures${facts.normals === true ? ' and normal maps' : ' only'}`);
    // The PNG header holds the width and the height at bytes 16 and 20. The factory's four JPEG files are copied as they are (1024 pixels).
    const pngSides = asset.images.filter((image) => image.mimeType === 'image/png').map(({ bytes }) => {
      const view = new DataView(bytes.buffer, bytes.byteOffset);
      return Math.max(view.getUint32(16), view.getUint32(20));
    });
    assert.equal(Math.max(0, ...pngSides), facts.maxPngSide, `${id}: largest PNG side`);
    const prepared = prepare(entry);
    assert.equal(prepared.triangles, facts.triangles, `${id}: triangles`);
    assert.deepEqual(prepared.warnings, [], `${id}: prepared without warnings`);
    assert.ok(prepared.groups.some((group) => group.team !== 'none'), `${id}: some group takes the army colour`);
  }
});

test('Look A in the match (section 15): the T-72 draws its top detail level with a turret part; both soldiers have three clips and a weapon', () => {
  const tank = preparedById('t72-vitlabs');
  assert.deepEqual(tank.parts.map((part) => part.name), ['body', 'Turret']);
  const turretTriangles = tank.groups.filter((group) => group.part === 1).reduce((sum, group) => sum + group.indices.length / 3, 0);
  // Turret_LOD0 (690) and Gun_LOD0 (324): the gun turns with the turret.
  assert.equal(turretTriangles, 1014);
  assert.equal(tank.triangles, 3494, 'no mesh of the two lower detail levels is left');
  // The pivot lies inside the hull's outline, near its middle: a turret that turns around a far point would swing.
  const [pivotX, , pivotZ] = tank.parts[1].pivot;
  assert.ok(Math.hypot(pivotX, pivotZ) < 0.25 * tank.size.length, `pivot ${tank.parts[1].pivot.join(', ')}`);
  for (const [id, weapon] of [['soldier-rifle-oliveira', ['Weapon_Gun', 'Weapon_Wood']], ['soldier-rocket-oliveira', ['Weapon_Tube', 'Weapon_Gun']]] as const) {
    const asset = read(entryById(id));
    assert.deepEqual(asset.materials.slice(1).map((material) => material.name), weapon, `${id}: the weapon's materials follow the file's own`);
    assert.ok(!asset.meshes.some((mesh) => mesh.name === 'hand_knife_soldier_0' || mesh.name === 'holster_soldier_0'), `${id}: no knife in the hand, no holster`);
    const soldier = preparedById(id);
    assert.deepEqual(soldier.skin?.clips.map((clip) => clip.name), ['idle', 'walk', 'fire']);
    // The holster that the file puts 7 units below the feet is gone, so the soldier is as tall as the manifest says.
    assert.ok(Math.abs(soldier.size.height - 1.3) < 1e-4, `${id}: height ${soldier.size.height}`);
  }
});
