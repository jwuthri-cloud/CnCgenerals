// prepareModel (docs/spike/asset-spec.md, sections 10.2 and 12.5): from a parsed file and its manifest entry to merged
// geometry groups and, for an animated model, its prepared skin, with files written by test/helpers/glb-writer.ts so
// that each test states its input.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fitToGame, flattenSkinned, parseGlb } from '../src/assets/gltf/index.ts';
import type { GltfAsset } from '../src/assets/gltf/index.ts';
import { LINEAR_TO_GAMMA } from '../src/render/assets/emissive.ts';
import type { ManifestModel, TeamColorRule } from '../src/render/assets/manifest.ts';
import { prepareModel, type ModelGroup, type PreparedSkin } from '../src/render/assets/prepare.ts';
import { MAX_CLIP_FRAMES, MAX_SKIN_JOINTS, SKIN_FPS } from '../src/render/assets/prepare-skin.ts';
import { FLOAT, GltfBuilder, UNSIGNED_BYTE, UNSIGNED_SHORT } from './helpers/glb-writer.ts';
import { largestSkinningDifference, skinOf, skinnedPositions } from './helpers/prepared-skin.ts';

const PNG = Uint8Array.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 1, 2, 3]);

/** The hull: one triangle in glTF axes, x 0..2 and z 0..4, so the fitted model is 4 long and 2 wide at lengthTiles 4. */
const HULL_TRIANGLE = [0, 0, 0, 0, 0, 4, 2, 0, 0];
/** A smaller triangle inside the hull's outline, used for further primitives and the turret. */
const SMALL_TRIANGLE = [0, 0, 0, 0, 0, 1, 1, 0, 0];
/** The turret node's origin in glTF axes. In game axes (x = glTF z, z = glTF x), centred and grounded: (1, 1, -0.5). */
const TURRET_ORIGIN = [0.5, 1, 3];

type Primitive = { material?: number; positions?: number[]; colors?: number[]; uvs?: number[] };

/**
 * A file with a node 'Hull' (mesh 0) and, when `turret` is given, a child node 'Turret' (mesh 1) at TURRET_ORIGIN.
 * The first primitive of the hull has HULL_TRIANGLE unless it names its own positions; the others SMALL_TRIANGLE.
 */
function model(materials: Record<string, unknown>[], hull: Primitive[], turret?: Primitive[], images = 0): GltfAsset {
  const b = new GltfBuilder();
  for (let i = 0; i < images; i++) b.add('textures', { source: b.addImage(PNG, 'image/png') });
  for (const material of materials) b.add('materials', material);
  const mesh = (primitives: Primitive[], first: number[]): number =>
    b.add('meshes', {
      primitives: primitives.map((primitive, i) => {
        const attributes: Record<string, number> = {
          POSITION: b.addAccessor({ type: 'VEC3', componentType: FLOAT, values: primitive.positions ?? (i === 0 ? first : SMALL_TRIANGLE) }),
        };
        if (primitive.colors !== undefined) attributes.COLOR_0 = b.addAccessor({ type: 'VEC4', componentType: FLOAT, values: primitive.colors });
        if (primitive.uvs !== undefined) attributes.TEXCOORD_0 = b.addAccessor({ type: 'VEC2', componentType: FLOAT, values: primitive.uvs });
        return primitive.material === undefined ? { attributes } : { attributes, material: primitive.material };
      }),
    });
  const hullMesh = mesh(hull, HULL_TRIANGLE);
  const hullNode: Record<string, unknown> = { name: 'Hull', mesh: hullMesh };
  if (turret !== undefined) {
    const turretMesh = mesh(turret, SMALL_TRIANGLE);
    hullNode.children = [b.add('nodes', { name: 'Turret', mesh: turretMesh, translation: TURRET_ORIGIN })];
  }
  b.add('scenes', { nodes: [b.add('nodes', hullNode)] });
  return parseGlb(b.toGlb());
}

function entry(teamColor: TeamColorRule, turret: string | null = null): ManifestModel {
  return {
    id: 'test-model',
    file: 'models/test-model/test-model.glb',
    kind: 'vehicle',
    lengthTiles: 4,
    heightTiles: null,
    yawDegrees: 0,
    parts: { turret },
    teamColor,
    animations: { idle: null, walk: null, fire: null },
  };
}

const NONE: TeamColorRule = { mode: 'none' };
const UVS = [0, 0, 1, 0, 0, 1];
const gamma = (value: number): number => Math.fround(Math.pow(value, LINEAR_TO_GAMMA));

function material(name: string, extra: Record<string, unknown> = {}): Record<string, unknown> {
  return { name, ...extra };
}

/** The look of a group without its arrays, to compare groups in one assertion. */
function lookOf(group: ModelGroup): Record<string, unknown> {
  const { positions: _p, normals: _n, uvs: _u, colors: _c, indices: _i, joints: _j, weights: _w, ...look } = group;
  return look;
}

test('primitives of one part with the same look share a group: vertices appended in order, indices shifted', () => {
  const asset = model(
    [material('A'), material('B'), material('C', { doubleSided: true })],
    [{ material: 0 }, { material: 1 }, { material: 2 }],
  );
  const prepared = prepareModel(asset, entry(NONE));
  assert.equal(prepared.groups.length, 2);
  const [merged, doubleSided] = prepared.groups;
  assert.deepEqual(lookOf(merged), {
    part: 0,
    team: 'none',
    tintStrength: 0,
    baseColorImage: -1,
    normalImage: -1,
    emissiveImage: -1,
    emissive: { color: [0, 0, 0], textureLevel: null, warning: null },
    alphaMode: 'OPAQUE',
    alphaCutoff: 0.5,
    doubleSided: false,
  });
  assert.equal(doubleSided.doubleSided, true);
  assert.deepEqual([...merged.indices], [0, 1, 2, 3, 4, 5]);
  assert.deepEqual([...doubleSided.indices], [0, 1, 2]);
  // Hull triangle first, then the small one: game x = glTF z, centred (-2), z = glTF x, centred (-1).
  assert.deepEqual([...merged.positions], [-2, 0, -1, 2, 0, -1, -2, 0, 1, -2, 0, -1, -1, 0, -1, -2, 0, 0]);
  assert.equal(merged.normals.length, 18);
  assert.equal(prepared.triangles, 3);
  // A model that is not animated has no skin, joints or weights.
  assert.deepEqual([prepared.skin, merged.joints, merged.weights], [null, null, null]);
});

test('vertex colours are the base colour factor times COLOR_0 in gamma space; alpha only for BLEND', () => {
  const asset = model(
    [
      material('Opaque', { pbrMetallicRoughness: { baseColorFactor: [0.5, 0.25, 1, 0.5] } }),
      material('Glass', { pbrMetallicRoughness: { baseColorFactor: [0.5, 0.25, 1, 0.5] }, alphaMode: 'BLEND' }),
    ],
    [
      { material: 0, colors: [0.5, 1, 1, 0.5, 1, 1, 1, 1, 1, 1, 1, 1] },
      { material: 1, colors: [0.5, 1, 1, 0.5, 1, 1, 1, 1, 1, 1, 1, 1] },
    ],
  );
  const [opaque, glass] = prepareModel(asset, entry(NONE)).groups;
  assert.deepEqual([...opaque.colors.slice(0, 8)], [gamma(0.25), gamma(0.25), gamma(1), 1, gamma(0.5), gamma(0.25), gamma(1), 1]);
  assert.equal(glass.alphaMode, 'BLEND');
  // Alpha stays linear: factor 0.5 times vertex alpha 0.5, then 0.5 alone.
  assert.deepEqual([glass.colors[3], glass.colors[7]], [0.25, 0.5]);
});

test("'materials' mode paints the named materials, leaving their factor out, and keeps the others", () => {
  const asset = model(
    [material('Team', { pbrMetallicRoughness: { baseColorFactor: [0.2, 0.4, 0.6, 1] } }), material('Dark', { pbrMetallicRoughness: { baseColorFactor: [0.2, 0.2, 0.2, 1] } })],
    [{ material: 0, colors: [0.25, 0.25, 0.25, 1, 1, 1, 1, 1, 1, 1, 1, 1] }, { material: 1 }],
  );
  const [team, dark] = prepareModel(asset, entry({ mode: 'materials', materials: ['Team'] })).groups;
  assert.equal(team.team, 'paint');
  assert.equal(team.tintStrength, 0);
  // The army colour replaces the factor; COLOR_0 still shades it.
  assert.deepEqual([...team.colors.slice(0, 8)], [gamma(0.25), gamma(0.25), gamma(0.25), 1, 1, 1, 1, 1]);
  assert.equal(dark.team, 'none');
  assert.deepEqual([...dark.colors.slice(0, 4)], [gamma(0.2), gamma(0.2), gamma(0.2), 1]);
});

test("'tint' applies to every group, the default material's included; a strength of 0 gives 'none'", () => {
  const asset = model([material('A'), material('B', { doubleSided: true })], [{ material: 0 }, { material: 1 }, {}]);
  const tinted = prepareModel(asset, entry({ mode: 'tint', strength: 0.4 })).groups;
  assert.equal(tinted.length, 2);
  for (const group of tinted) assert.deepEqual([group.team, group.tintStrength], ['tint', 0.4]);
  const untinted = prepareModel(asset, entry({ mode: 'tint', strength: 0 })).groups;
  for (const group of untinted) assert.deepEqual([group.team, group.tintStrength], ['none', 0]);
});

test('the default material is white, opaque, single-sided and has no textures', () => {
  const prepared = prepareModel(model([], [{ uvs: UVS }]), entry(NONE));
  assert.equal(prepared.groups.length, 1);
  const [group] = prepared.groups;
  assert.deepEqual([group.alphaMode, group.doubleSided, group.baseColorImage, group.uvs], ['OPAQUE', false, -1, null]);
  assert.deepEqual([...group.colors], [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]);
  assert.equal(prepared.materials, 0);
});

test('a turret part has groups of its own, after the body, and its pivot in fitted model space', () => {
  const asset = model([material('Team'), material('Dark')], [{ material: 0 }, { material: 1 }], [{ material: 0 }, { material: 1 }]);
  const prepared = prepareModel(asset, entry({ mode: 'materials', materials: ['Team'] }, 'Turret'));
  assert.deepEqual(prepared.parts, [
    { name: 'body', pivot: [0, 0, 0] },
    { name: 'Turret', pivot: [1, 1, -0.5] },
  ]);
  assert.deepEqual(
    prepared.groups.map((group) => [group.part, group.team]),
    [
      [0, 'paint'],
      [0, 'none'],
      [1, 'paint'],
      [1, 'none'],
    ],
  );
  // Turret vertices are relative to its pivot.
  assert.deepEqual([...prepared.groups[2].positions], [0, 0, 0, 1, 0, 0, 0, 0, 1]);
});

test('triangles and size count every part at rest', () => {
  const asset = model([], [{}], [{}]);
  const prepared = prepareModel(asset, entry(NONE, 'Turret'));
  assert.equal(prepared.triangles, 2);
  assert.deepEqual(prepared.size, { length: 4, height: 1, width: 2 });
});

test('a group without images has no uvs, even when the file has texture coordinates', () => {
  const asset = model([material('Plain'), material('Painted', { pbrMetallicRoughness: { baseColorTexture: { index: 0 } } })], [{ material: 0, uvs: UVS }, { material: 1, uvs: UVS }], undefined, 1);
  const [plain, painted] = prepareModel(asset, entry(NONE)).groups;
  assert.equal(plain.uvs, null);
  assert.equal(painted.baseColorImage, 0);
  assert.deepEqual([...(painted.uvs ?? [])], UVS);
  assert.equal(prepareModel(asset, entry(NONE)).images, 1);
});

test('a textured material without texture coordinates is an error naming the model, part and material', () => {
  const asset = model([material('Painted', { pbrMetallicRoughness: { baseColorTexture: { index: 0 } } })], [{ material: 0 }], undefined, 1);
  assert.throws(() => prepareModel(asset, entry(NONE)), {
    message: 'test-model: part "body", material "Painted" uses a texture, but its geometry has no texture coordinates',
  });
});

test('a team material that is not in the file is an error that lists the materials', () => {
  const asset = model([material('Hull'), material('Dark')], [{ material: 0 }, { material: 1 }]);
  assert.throws(() => prepareModel(asset, entry({ mode: 'materials', materials: ['Team'] })), {
    message: 'team colour material "Team" is not in the file (materials: "Hull", "Dark")',
  });
});

test('emission: a material with a zero factor shows no emissive texture, and a non-grey factor is a warning', () => {
  const asset = model(
    [
      material('Off', { emissiveTexture: { index: 0 } }),
      material('Lamp', { emissiveTexture: { index: 0 }, emissiveFactor: [1, 0.5, 0] }),
    ],
    [{ material: 0, uvs: UVS }, { material: 1, uvs: UVS }],
    undefined,
    1,
  );
  const prepared = prepareModel(asset, entry(NONE));
  const [off, lamp] = prepared.groups;
  assert.deepEqual([off.emissiveImage, off.uvs], [-1, null]);
  assert.deepEqual([lamp.emissiveImage, lamp.emissive.textureLevel], [0, 1]);
  assert.deepEqual(prepared.warnings, ['emissive factor (1, 0.5, 0) of material "Lamp" is not grey; its texture glows with the brightest channel']);
});

// ---------------------------------------------------------------------------------------------
// Prepared skin (section 12.5)

/**
 * The skinned test model, in glTF axes. Node 0 "Root" at (1, 0, 0) holds node 1 "Mesh" (the skinned mesh, turned and
 * scaled: skinning ignores that) and node 2 "Hip" at (0, 1, 0), whose child is node 3 "Arm" at (0, 1, 0). At rest the
 * joints are at (1, 1, 0) and (1, 2, 0); the inverse bind matrices undo that, so the bind pose is in model space.
 */
const HIP = 0;
const ARM = 1;
const INVERSE_BINDS = [
  [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -1, -1, 0, 1],
  [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -1, -2, 0, 1],
];
/** Material 0 ("Jacket"): four vertices with normals; two on the hip, one on the arm, one shared half and half. */
const JACKET = {
  positions: [0.5, 0, -0.5, 1.5, 0, -0.5, 1, 2, 0.5, 1, 2.5, 0.5],
  normals: [0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0],
  joints: [HIP, 0, 0, 0, HIP, 0, 0, 0, ARM, 0, 0, 0, HIP, ARM, 0, 0],
  weights: [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0.5, 0.5, 0, 0],
  indices: [0, 1, 2, 1, 3, 2],
};
/** Material 1 ("Pants"): one triangle on the hip without normals; its face normal is +Z. */
const PANTS = {
  positions: [0.5, 0, 0.5, 1.5, 0, 0.5, 1, 0.5, 0.5],
  joints: [HIP, 0, 0, 0, HIP, 0, 0, 0, HIP, 0, 0, 0],
  weights: [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0],
  indices: [0, 1, 2],
};
const QUARTER_TURN_Z = [0, 0, Math.SQRT1_2, Math.SQRT1_2];
type Clip = { name: string; node: 'Hip' | 'Arm'; path: 'translation' | 'rotation'; times: number[]; values: number[] };
/** "stand" lifts the hip by 0.5 (4 frames); "step" turns the arm a quarter turn around z (3 frames); "shoot" moves the hip along z (0.05 s: 3 frames, where bakeClip has 2). */
const CLIPS: Clip[] = [
  { name: 'stand', node: 'Hip', path: 'translation', times: [0, 0.1], values: [0, 1.5, 0, 0, 1.5, 0] },
  { name: 'step', node: 'Arm', path: 'rotation', times: [0, 1 / 15], values: [0, 0, 0, 1, ...QUARTER_TURN_Z] },
  { name: 'shoot', node: 'Hip', path: 'translation', times: [0, 0.05], values: [0, 1, 0, 0, 1, 0.3] },
];

type SkinnedOptions = {
  clips?: Clip[];
  /** Joints added to the skin after Hip and Arm, children of Root with identity inverse bind matrices. */
  extraJoints?: number;
  /** A second skinned mesh node, "Mesh2", with a skin of its own; or the mesh node without its skin. */
  meshSkins?: 'one' | 'two' | 'none';
};

function skinnedModel(options: SkinnedOptions = {}): GltfAsset {
  const { clips = CLIPS, extraJoints = 0, meshSkins = 'one' } = options;
  const b = new GltfBuilder();
  const floats = (type: 'SCALAR' | 'VEC3' | 'VEC4' | 'MAT4', values: number[]): number => b.addAccessor({ type, componentType: FLOAT, values });
  b.add('materials', { name: 'Jacket' });
  b.add('materials', { name: 'Pants' });
  const primitive = (material: number, part: typeof JACKET | typeof PANTS): Record<string, unknown> => {
    const attributes: Record<string, number> = {
      POSITION: floats('VEC3', part.positions),
      JOINTS_0: b.addAccessor({ type: 'VEC4', componentType: UNSIGNED_BYTE, values: part.joints }),
      WEIGHTS_0: floats('VEC4', part.weights),
    };
    if ('normals' in part) attributes.NORMAL = floats('VEC3', part.normals);
    return { attributes, indices: b.addAccessor({ type: 'SCALAR', componentType: UNSIGNED_SHORT, values: part.indices }), material };
  };
  b.add('meshes', { name: 'Body', primitives: [primitive(0, JACKET), primitive(1, PANTS)] });
  const extras = Array.from({ length: extraJoints }, (_, i) => 4 + i);
  const mesh: Record<string, unknown> = { name: 'Mesh', mesh: 0, rotation: QUARTER_TURN_Z, scale: [3, 3, 3] };
  if (meshSkins !== 'none') mesh.skin = 0;
  const children = [1, 2, ...extras];
  b.add('nodes', { name: 'Root', translation: [1, 0, 0], children });
  b.add('nodes', mesh);
  b.add('nodes', { name: 'Hip', translation: [0, 1, 0], children: [3] });
  b.add('nodes', { name: 'Arm', translation: [0, 1, 0] });
  for (let i = 0; i < extraJoints; i++) b.add('nodes', { name: `Extra${i}` });
  const identity = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  b.add('skins', { joints: [2, 3, ...extras], inverseBindMatrices: floats('MAT4', [...INVERSE_BINDS.flat(), ...extras.flatMap(() => identity)]) });
  if (meshSkins === 'two') {
    b.add('skins', { joints: [2, 3], inverseBindMatrices: floats('MAT4', INVERSE_BINDS.flat()) });
    children.push(b.add('nodes', { name: 'Mesh2', mesh: 0, skin: 1 }));
  }
  for (const clip of clips) {
    b.add('animations', {
      name: clip.name,
      samplers: [{ input: floats('SCALAR', clip.times), output: floats(clip.path === 'rotation' ? 'VEC4' : 'VEC3', clip.values) }],
      channels: [{ sampler: 0, target: { node: clip.node === 'Hip' ? 2 : 3, path: clip.path } }],
    });
  }
  b.add('scenes', { nodes: [0] });
  return parseGlb(b.toGlb());
}

/** An infantry entry for the skinned model: 1.25 tiles tall, every clip named, no team colour. */
function soldierEntry(change: Partial<ManifestModel> = {}): ManifestModel {
  return {
    id: 'test-soldier',
    file: 'models/test-soldier/test-soldier.glb',
    kind: 'infantry',
    lengthTiles: null,
    heightTiles: 1.25,
    yawDegrees: 0,
    parts: { turret: null },
    teamColor: NONE,
    animations: { idle: 'stand', walk: 'step', fire: 'shoot' },
    ...change,
  };
}

const IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];

/** Matrix `joint` of frame `frame` (16 numbers). */
function matrixAt(skin: PreparedSkin, frame: number, joint: number): number[] {
  const start = (frame * (skin.joints + 1) + joint) * 16;
  return [...skin.matrices.subarray(start, start + 16)];
}

function assertClose(actual: readonly number[], expected: readonly number[], tolerance: number, label: string): void {
  assert.equal(actual.length, expected.length, label);
  actual.forEach((value, i) => assert.ok(Math.abs(value - expected[i]) <= tolerance, `${label}[${i}]: ${value}, expected ${expected[i]}`));
}

test('the prepared skin: clips in the order idle, walk, fire, frames round(duration x fps) + 1, one identity after the joints', () => {
  const prepared = prepareModel(skinnedModel(), soldierEntry());
  const skin = skinOf(prepared);
  assert.equal(skin.joints, 2);
  assert.equal(skin.fps, SKIN_FPS);
  // stand: 0.1 s gives 3 + 1 frames; step: 1/15 s gives 2 + 1; shoot: 0.05 s rounds 1.5 up, so 2 + 1 (bakeClip, which floors, has 2).
  assert.deepEqual(skin.clips, [
    { name: 'idle', start: 0, frames: 4 },
    { name: 'walk', start: 4, frames: 3 },
    { name: 'fire', start: 7, frames: 3 },
  ]);
  assert.equal(skin.frames, 10);
  assert.equal(skin.matrices.length, 10 * 3 * 16);
  for (let frame = 0; frame < skin.frames; frame++) assert.deepEqual(matrixAt(skin, frame, 2), IDENTITY, `frame ${frame}`);
  assert.deepEqual(prepared.parts, [{ name: 'body', pivot: [0, 0, 0] }]);
  assert.equal(prepared.triangles, 3);
  assert.deepEqual(prepared.warnings, []);
});

test('joint matrices: fit x world(joint) x inverseBind(joint), with the fit from the reference pose (frame 0 of idle)', () => {
  const skin = skinOf(prepareModel(skinnedModel(), soldierEntry()));
  // The reference pose is the bind pose lifted by 0.5: y 0.5 to 3, x 0.5 to 1.5, z -0.5 to 0.5. Scale 1.25 / 2.5 =
  // 0.5; game x = glTF z, game z = glTF x (yaw 0); offset (0, -0.25, -0.5) puts it on the ground and centres it.
  // Both joints are moved by (0, 0.5, 0): columns (0, 0, 0.5), (0, 0.5, 0), (0.5, 0, 0) and (0, 0.5 x 0.5 - 0.25, -0.5).
  const lifted = [0, 0, 0.5, 0, 0, 0.5, 0, 0, 0.5, 0, 0, 0, 0, 0, -0.5, 1];
  assertClose(matrixAt(skin, 0, HIP), lifted, 1e-7, 'idle frame 0, hip');
  assertClose(matrixAt(skin, 0, ARM), lifted, 1e-7, 'idle frame 0, arm');
  // walk, frame 2 (2/30 s, the last key): the hip at rest (identity before the fit); the arm turned a quarter
  // around z at (1, 2, 0): x -> y, y -> -x, and (1, 2, 0) stays, so the translation is (3, 1, 0).
  assertClose(matrixAt(skin, 4 + 2, HIP), [0, 0, 0.5, 0, 0, 0.5, 0, 0, 0.5, 0, 0, 0, 0, -0.25, -0.5, 1], 1e-7, 'walk frame 2, hip');
  assertClose(matrixAt(skin, 4 + 2, ARM), [0, 0.5, 0, 0, 0, 0, -0.5, 0, 0.5, 0, 0, 0, 0, 0.25, 1, 1], 1e-6, 'walk frame 2, arm');
  // fire, frame 2: sampled at the clip's end, 0.05 s: the hip moved by (0, 0, 0.3), which is game x 0.15.
  assertClose(matrixAt(skin, 7 + 2, HIP), [0, 0, 0.5, 0, 0, 0.5, 0, 0, 0.5, 0, 0, 0, 0.15, -0.25, -0.5, 1], 1e-7, 'fire frame 2, hip');
});

test('the yaw turns the fit: at 90 degrees game x = -glTF x and game z = glTF z', () => {
  const prepared = prepareModel(skinnedModel(), soldierEntry({ lengthTiles: 2, heightTiles: null, yawDegrees: 90 }));
  // Reference pose in game axes before scale: x -1.5 to -0.5, z -0.5 to 0.5; the larger side is 1, so the scale is 2.
  // Offset (2, -1, 0); the hip's matrix (moved by (0, 0.5, 0)) has the translation (2, 0.5 x 2 - 1, 0).
  assertClose(matrixAt(skinOf(prepared), 0, HIP), [-2, 0, 0, 0, 0, 2, 0, 0, 0, 0, 2, 0, 2, 0, 0, 1], 1e-7, 'idle frame 0, hip');
  assertClose(Object.values(prepared.size), [2, 5, 2], 1e-12, 'size');
});

test('heightTiles scales the reference pose to that height, lengthTiles its larger horizontal side', () => {
  assertClose(Object.values(prepareModel(skinnedModel(), soldierEntry()).size), [0.5, 1.25, 0.5], 1e-12, 'heightTiles 1.25');
  assertClose(Object.values(prepareModel(skinnedModel(), soldierEntry({ lengthTiles: 2, heightTiles: null })).size), [2, 5, 2], 1e-12, 'lengthTiles 2');
});

test('the reference pose skinned with frame 0 stands on the ground, centred; it is frame 0 of the first named clip', () => {
  for (const animations of [
    { idle: 'stand', walk: 'step', fire: 'shoot' },
    { idle: null, walk: 'step', fire: 'shoot' },
  ]) {
    const prepared = prepareModel(skinnedModel(), soldierEntry({ animations }));
    const positions = skinnedPositions(prepared, 0);
    const axis = (index: number): number[] => [...positions].filter((_, i) => i % 3 === index);
    const [xs, ys, zs] = [axis(0), axis(1), axis(2)];
    assert.ok(Math.abs(Math.min(...ys)) < 1e-7, `lowest point ${Math.min(...ys)}`);
    assert.ok(Math.abs(Math.max(...ys) - 1.25) < 1e-7, `highest point ${Math.max(...ys)}`);
    assert.ok(Math.abs(Math.min(...xs) + Math.max(...xs)) < 1e-7 && Math.abs(Math.min(...zs) + Math.max(...zs)) < 1e-7, 'centred');
  }
  // Without idle, walk comes first and the bind pose (y 0 to 2.5) is the reference: no lift, offset y 0.
  const skin = skinOf(prepareModel(skinnedModel(), soldierEntry({ animations: { idle: null, walk: 'step', fire: 'shoot' } })));
  assert.deepEqual(skin.clips, [
    { name: 'walk', start: 0, frames: 3 },
    { name: 'fire', start: 3, frames: 3 },
  ]);
  assertClose(matrixAt(skin, 0, HIP), [0, 0, 0.5, 0, 0, 0.5, 0, 0, 0.5, 0, 0, 0, 0, 0, -0.5, 1], 1e-7, 'walk frame 0, hip');
});

test('groups of an animated model hold the bind pose in the file axes, with joints and weights', () => {
  const prepared = prepareModel(skinnedModel(), soldierEntry());
  assert.equal(prepared.groups.length, 1);
  const [group] = prepared.groups;
  assert.deepEqual([...group.positions], [...JACKET.positions, ...PANTS.positions]);
  // Pants has no normals: its face normal, +Z, in the bind pose.
  assert.deepEqual([...group.normals], [...JACKET.normals, 0, 0, 1, 0, 0, 1, 0, 0, 1]);
  assert.deepEqual([...(group.joints ?? [])], [...JACKET.joints, ...PANTS.joints]);
  assert.deepEqual([...(group.weights ?? [])], [...JACKET.weights, ...PANTS.weights]);
  assert.deepEqual([...group.indices], [...JACKET.indices, ...PANTS.indices.map((index) => index + 4)]);
  // Team colour splits the groups as for any model; each keeps its own vertices' joints and weights.
  const painted = prepareModel(skinnedModel(), soldierEntry({ teamColor: { mode: 'materials', materials: ['Pants'] } }));
  assert.deepEqual(
    painted.groups.map((g) => [g.team, [...(g.joints ?? [])], [...(g.weights ?? [])]]),
    [
      ['none', JACKET.joints, JACKET.weights],
      ['paint', PANTS.joints, PANTS.weights],
    ],
  );
});

test('CPU skinning with PreparedSkin.matrices gives the positions of bakeClip mapped through the fit', (t) => {
  for (const entry of [soldierEntry(), soldierEntry({ lengthTiles: 2, heightTiles: null, yawDegrees: 30 })]) {
    const asset = skinnedModel();
    const largest = largestSkinningDifference(asset, prepareModel(asset, entry), entry);
    t.diagnostic(`yaw ${entry.yawDegrees}: largest difference ${largest} tiles`);
    assert.ok(largest < 1e-6, `largest difference ${largest} tiles`);
  }
});

test('an infantry model without clips in the manifest is prepared as before: fitted bind pose, no skin', () => {
  const asset = skinnedModel();
  const prepared = prepareModel(asset, soldierEntry({ lengthTiles: 2, heightTiles: null, animations: { idle: null, walk: null, fire: null } }));
  assert.equal(prepared.skin, null);
  assert.deepEqual([prepared.groups[0].joints, prepared.groups[0].weights], [null, null]);
  const [fitted] = fitToGame([{ name: 'body', pivot: [0, 0, 0], primitives: flattenSkinned(asset) }], { length: 2, yawDegrees: 0 });
  assert.deepEqual([...prepared.groups[0].positions], fitted.primitives.flatMap((primitive) => [...primitive.positions]));
  // heightTiles works there too: the bind pose is 2.5 high.
  const tall = prepareModel(asset, soldierEntry({ animations: { idle: null, walk: null, fire: null } }));
  assertClose(Object.values(tall.size), [0.5, 1.25, 0.5], 1e-6, 'heightTiles 1.25 without clips');
});

test('limits of an animated model: 128 joints, 600 frames per clip', () => {
  assert.equal(skinOf(prepareModel(skinnedModel({ extraJoints: MAX_SKIN_JOINTS - 2 }), soldierEntry())).joints, MAX_SKIN_JOINTS);
  assert.throws(() => prepareModel(skinnedModel({ extraJoints: MAX_SKIN_JOINTS - 1 }), soldierEntry()), {
    message: 'test-soldier: the skin has 129 joints, more than the limit of 128',
  });
  const long = (seconds: number): Clip[] => [{ name: 'stand', node: 'Hip', path: 'translation', times: [0, seconds], values: [0, 1, 0, 0, 1, 0] }];
  const only = soldierEntry({ animations: { idle: 'stand', walk: null, fire: null } });
  // 599 / 30 s gives 600 frames; 20 s gives 601.
  assert.equal(skinOf(prepareModel(skinnedModel({ clips: long((MAX_CLIP_FRAMES - 1) / SKIN_FPS) }), only)).frames, MAX_CLIP_FRAMES);
  assert.throws(() => prepareModel(skinnedModel({ clips: long(20) }), only), {
    message: 'test-soldier: the idle clip "stand" has 601 frames at 30 per second, more than the limit of 600',
  });
});

test('errors of an animated model: a missing clip, a skinned primitive without joints, two skins, no skin in use, a turret, a bad scene', () => {
  assert.throws(() => prepareModel(skinnedModel(), soldierEntry({ animations: { idle: 'stand', walk: 'run', fire: null } })), {
    message: 'test-soldier: the walk clip "run" is not in the file (clips: "stand", "step", "shoot")',
  });
  // The reader already refuses such a file, so the parsed asset is edited: prepareModel takes any GltfAsset.
  const withoutJoints = skinnedModel();
  withoutJoints.meshes[0].primitives[1].joints = null;
  assert.throws(() => prepareModel(withoutJoints, soldierEntry()), {
    message: 'test-soldier: mesh "Body" primitive 1 is skinned but has no joints or weights',
  });
  assert.throws(() => prepareModel(skinnedModel({ meshSkins: 'two' }), soldierEntry()), {
    message: 'test-soldier: the skinned meshes use 2 skins; an animated model may use one',
  });
  assert.throws(() => prepareModel(skinnedModel({ meshSkins: 'none' }), soldierEntry()), {
    message: 'test-soldier: the file has a skin, but no mesh node of the scene uses it',
  });
  assert.throws(() => prepareModel(skinnedModel(), soldierEntry({ parts: { turret: 'Arm' } })), {
    message: 'test-soldier: a skinned infantry model has no turret part',
  });
  // A scene that reaches a node twice (the reader refuses it; a hand-made asset could have it) must not loop.
  const twice = skinnedModel();
  twice.roots = [0, 0];
  assert.throws(() => prepareModel(twice, soldierEntry()), { message: 'node 0 is out of range or reached twice in the scene' });
});
