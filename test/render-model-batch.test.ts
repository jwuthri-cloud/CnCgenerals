// Model batches (docs/spike/asset-spec.md, sections 10.3, 10.4 and 12.6) on Babylon.js's NullEngine: loadModel reads
// the demo tank and the soldier from public/assets, and small files built by test/helpers/glb-writer.ts, through a
// stubbed fetch, and the batches are prepared as a frame would prepare them.
// The colours on screen are checked in the browser on the asset sheet.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { NullEngine } from '@babylonjs/core/Engines/nullEngine.js';
import { Scene } from '@babylonjs/core/scene.js';
import { ArcRotateCamera } from '@babylonjs/core/Cameras/arcRotateCamera.js';
import { DirectionalLight } from '@babylonjs/core/Lights/directionalLight.js';
import { ShadowGenerator } from '@babylonjs/core/Lights/Shadows/shadowGenerator.js';
import { Material } from '@babylonjs/core/Materials/material.js';
import type { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import '@babylonjs/core/Lights/Shadows/shadowGeneratorSceneComponent.js';
import { Vector3 } from '@babylonjs/core/Maths/math.vector.js';
import type { Mesh } from '@babylonjs/core/Meshes/mesh.js';
import type { RenderContext } from '../src/render/types.ts';
import { parseManifest, type ManifestModel } from '../src/render/assets/manifest.ts';
import { loadModel, type LoadedModel } from '../src/render/assets/model.ts';
import { TEAM_TINT_KIND, TeamTintPlugin } from '../src/render/assets/team-tint-plugin.ts';
import { TINT_GAIN, tintColor, tintGlsl } from '../src/render/assets/team-tint.ts';
import { mapBounds, writeTeamColor } from '../src/render/units/instancing.ts';
import { CLIP_SETTINGS_KIND, CLIP_SETTINGS_STRIDE, clipCycleSeconds, writeClipSettings } from '../src/render/units/baked-clips.ts';
import { FLOAT, GltfBuilder } from './helpers/glb-writer.ts';
import { MAX_SHADER_FRAMES, prepareMesh as prepare } from './helpers/prepare-mesh.ts';

const PUBLIC = join(import.meta.dirname, '..', 'public');
const MANIFEST_URL = '/assets/models.json';
const PAGE_URL = 'http://localhost/asset-sheet.html';
const CAPACITY = 8;

const manifest = parseManifest(JSON.parse(readFileSync(join(PUBLIC, 'assets', 'models.json'), 'utf8')));
const demoTank = manifest.models.find((model) => model.id === 'demo-tank');
if (demoTank === undefined) throw new Error('the manifest has no demo-tank');
const tintedTank: ManifestModel = { ...demoTank, teamColor: { mode: 'tint', strength: 0.4 } };
const RIFLEMAN = 'soldier-rifle-jtoastie';
const rifleman = manifest.models.find((model) => model.id === RIFLEMAN);
if (rifleman === undefined) throw new Error(`the manifest has no ${RIFLEMAN}`);

/** Model files that exist only in this test, by URL path; every other path is read from public/. */
const servedFiles = new Map<string, Uint8Array<ArrayBuffer>>();

// loadModel resolves the manifest URL against the page and downloads with fetch: serve both from public/.
const realFetch = globalThis.fetch;
before(() => {
  Object.defineProperty(globalThis, 'location', { value: { href: PAGE_URL }, configurable: true });
  globalThis.fetch = (async (input: string | URL | Request) => {
    const path = decodeURIComponent(new URL(input instanceof Request ? input.url : String(input)).pathname);
    return new Response(servedFiles.get(path) ?? readFileSync(join(PUBLIC, path)));
  }) as typeof fetch;
});
after(() => {
  globalThis.fetch = realFetch;
  Reflect.deleteProperty(globalThis, 'location');
});

function context(withShadows = false): RenderContext {
  const engine = new NullEngine();
  const scene = new Scene(engine);
  const camera = new ArcRotateCamera('camera', 0, 1, 40, new Vector3(64, 0, 64), scene);
  const sun = new DirectionalLight('sun', new Vector3(-1, -2, -1), scene);
  // The game uses a cascaded generator; its depth pass prepares meshes the same way as the plain one.
  const shadows = withShadows ? (new ShadowGenerator(256, sun) as unknown as RenderContext['shadows']) : null;
  return { engine, scene, camera, sun, shadows, options: null as never, heightAt: () => 0 };
}

/** The meshes of one batch, in group order. */
function batchMeshes(ctx: RenderContext, batchName: string): Mesh[] {
  return ctx.scene.meshes.filter((mesh) => mesh.name.startsWith(`${batchName}/`)) as Mesh[];
}

/**
 * Prepares the shadow depth pass of the mesh as the shadow map's render would (in its render pass), until its shader is
 * ready; returns the attributes of that shader.
 */
async function prepareShadowDepth(shadows: ShadowGenerator, mesh: Mesh): Promise<string[]> {
  const subMesh = mesh.subMeshes[0];
  const engine = mesh.getEngine();
  const map = shadows.getShadowMap();
  if (map === null) throw new Error('the shadow generator has no map');
  const mainPass = engine.currentRenderPassId;
  for (let frame = 0; frame < MAX_SHADER_FRAMES; frame++) {
    engine.currentRenderPassId = map.renderPassId;
    const ready = shadows.isReady(subMesh, true, false);
    engine.currentRenderPassId = mainPass;
    const effect = subMesh._getDrawWrapper(map.renderPassId)?.effect;
    if (ready && effect !== null && effect !== undefined) return effect.getAttributesNames();
    await new Promise((resolve) => setTimeout(resolve, 1));
  }
  throw new Error(`${mesh.name}: the shadow depth shader is not ready after ${MAX_SHADER_FRAMES} frames`);
}

function identity(out: Float32Array, slot: number): void {
  out.fill(0, slot * 16, slot * 16 + 16);
  out[slot * 16] = out[slot * 16 + 5] = out[slot * 16 + 10] = out[slot * 16 + 15] = 1;
}

/** Fills `count` copies with identity matrices and team colours, as a caller does, and shows them. */
function showCopies(model: LoadedModel, batch: ReturnType<LoadedModel['createBatch']>, count: number): void {
  for (let slot = 0; slot < count; slot++) {
    for (const matrices of batch.partMatrices) identity(matrices.data, slot);
    writeTeamColor(batch.colors, slot, slot % 2);
  }
  for (const matrices of batch.partMatrices) matrices.changed = true;
  assert.equal(batch.partMatrices.length, model.prepared.parts.length);
  batch.show(count);
}

test('a batch of the demo tank has one mesh per group; show sets the copy count and hides empty meshes', async () => {
  const ctx = context();
  const model = await loadModel(ctx, MANIFEST_URL, demoTank);
  const batch = model.createBatch('tanks', CAPACITY, mapBounds(() => 0));
  const meshes = batchMeshes(ctx, 'tanks');
  assert.deepEqual(
    meshes.map((mesh) => mesh.name),
    model.prepared.groups.map((group, index) => `tanks/${model.prepared.parts[group.part].name}/${index}`),
  );
  assert.equal(batch.capacity, CAPACITY);
  for (const mesh of meshes) assert.deepEqual([mesh.thinInstanceCount, mesh.isVisible], [0, false]);

  showCopies(model, batch, 3);
  for (const mesh of meshes) assert.deepEqual([mesh.thinInstanceCount, mesh.isVisible], [3, true]);
  batch.show(0);
  for (const mesh of meshes) assert.deepEqual([mesh.thinInstanceCount, mesh.isVisible], [0, false]);
  assert.throws(() => batch.show(CAPACITY + 1), { message: `tanks: cannot show ${CAPACITY + 1} copies of demo-tank; the batch holds 0 to ${CAPACITY}` });
  model.dispose();
});

test("a 'paint' mesh reads the instance colour once its first copy appears; a 'none' mesh reads no colour", async () => {
  const ctx = context();
  const model = await loadModel(ctx, MANIFEST_URL, demoTank);
  const batch = model.createBatch('tanks', CAPACITY, mapBounds(() => 0));
  const meshes = batchMeshes(ctx, 'tanks');
  const teams = model.prepared.groups.map((group) => group.team);
  assert.deepEqual(teams, ['paint', 'none', 'paint', 'none']);

  // The scene is prepared before the first tank exists (scene.whenReadyAsync on the match page).
  for (const mesh of meshes) assert.equal((await prepare(mesh)).attributes.includes('instanceColor'), false);
  showCopies(model, batch, 1);
  for (const [index, mesh] of meshes.entries()) {
    const { defines, attributes } = await prepare(mesh);
    assert.equal(defines.INSTANCESCOLOR, teams[index] === 'paint', mesh.name);
    assert.equal(attributes.includes('instanceColor'), teams[index] === 'paint', mesh.name);
    assert.equal(attributes.includes(TEAM_TINT_KIND), false, mesh.name);
    assert.equal(defines.VERTEXCOLOR, true, `${mesh.name}: colours are in the vertex colours`);
  }
  model.dispose();
});

test("a 'tint' mesh has the plugin, its define on and its attribute listed, also when prepared while empty; no instance colour", async () => {
  const ctx = context(true);
  const model = await loadModel(ctx, MANIFEST_URL, tintedTank);
  const batch = model.createBatch('tinted', CAPACITY, mapBounds(() => 0));
  const meshes = batchMeshes(ctx, 'tinted');
  assert.equal(meshes.length, model.prepared.groups.length);

  for (const mesh of meshes) {
    const plugin = mesh.material?.pluginManager?.getPlugin('TeamTint');
    assert.ok(plugin instanceof TeamTintPlugin, `${mesh.name} has the plugin`);
    const empty = await prepare(mesh);
    assert.equal(empty.defines.TEAM_TINT, true, `${mesh.name}: define on while empty`);
    assert.ok(empty.attributes.includes(TEAM_TINT_KIND), `${mesh.name}: attribute listed while empty`);
    assert.equal(mesh.isVerticesDataPresent(TEAM_TINT_KIND), true, `${mesh.name} carries the tint buffer`);
    assert.equal(mesh.isVerticesDataPresent('instanceColor'), false, `${mesh.name} must not also multiply by the instance colour`);
  }
  showCopies(model, batch, 2);
  for (const mesh of meshes) {
    const { defines, attributes, vertex, fragment } = await prepare(mesh);
    assert.equal(defines.INSTANCES, true, `${mesh.name}: drawn as instances`);
    assert.equal(defines.TEAM_TINT, true);
    assert.equal(defines.INSTANCESCOLOR, false);
    assert.ok(attributes.includes(TEAM_TINT_KIND), `${mesh.name}: attribute listed with copies`);
    assert.ok(vertex.includes(`vTeamTint = ${TEAM_TINT_KIND}.rgb;`), `${mesh.name}: the vertex shader passes the colour on`);
    // The formula runs on the textured, vertex-coloured surface, before lighting.
    const tint = fragment.indexOf(`baseColor.rgb = ${tintGlsl('baseColor.rgb', 'vTeamTint', 'teamTintStrength')};`);
    assert.ok(tint > fragment.indexOf('baseColor.rgb*=vColor.rgb') && fragment.indexOf('baseColor.rgb*=vColor.rgb') > 0, `${mesh.name}: tint after the vertex colour`);
    assert.ok(tint < fragment.indexOf('finalDiffuse'), `${mesh.name}: tint before lighting`);
  }

  // The shadow depth pass builds its own shader without material plugins: it must be ready without the attribute.
  const shadows = ctx.shadows;
  if (shadows === null) throw new Error('the context has no shadows');
  for (const mesh of meshes) {
    assert.ok(shadows.getShadowMap()?.renderList?.includes(mesh), `${mesh.name} casts shadows`);
    const attributes = await prepareShadowDepth(shadows, mesh);
    assert.equal(attributes.includes(TEAM_TINT_KIND), false, `${mesh.name}: depth pass without the attribute`);
  }
  model.dispose();
});

/** Records the kinds of every buffer upload of the mesh. */
function recordUploads(mesh: Mesh): string[] {
  const uploaded: string[] = [];
  const original = mesh.thinInstanceBufferUpdated.bind(mesh);
  mesh.thinInstanceBufferUpdated = (kind: string) => {
    uploaded.push(kind);
    original(kind);
  };
  return uploaded;
}

test('writing one colour array uploads it under each kind a mesh reads it as, and only when it changed', async () => {
  const ctx = context();
  const tinted = await loadModel(ctx, MANIFEST_URL, tintedTank);
  const painted = await loadModel(ctx, MANIFEST_URL, demoTank);
  for (const [model, name] of [[tinted, 'tinted'], [painted, 'painted']] as const) {
    const batch = model.createBatch(name, CAPACITY, mapBounds(() => 0));
    const meshes = batchMeshes(ctx, name);
    const uploads = meshes.map(recordUploads);
    showCopies(model, batch, 1);
    // Babylon's instance colour is set and updated as kind "color", and read by the shader as "instanceColor".
    const colorKind = { tint: TEAM_TINT_KIND, paint: 'color', none: null };
    meshes.forEach((mesh, index) => {
      const kind = colorKind[model.prepared.groups[index].team];
      assert.deepEqual(uploads[index].sort(), kind === null ? ['matrix'] : [kind, 'matrix'].sort(), mesh.name);
    });
    assert.equal(batch.colors.changed, false);
    for (const uploaded of uploads) uploaded.length = 0;
    batch.show(1);
    assert.deepEqual(uploads.flat(), [], `${name}: nothing changed, nothing uploaded`);
    // A new colour for the copy goes up again under each colour kind; the matrices did not change.
    writeTeamColor(batch.colors, 0, 2);
    batch.show(1);
    meshes.forEach((mesh, index) => {
      const kind = colorKind[model.prepared.groups[index].team];
      assert.deepEqual(uploads[index], kind === null ? [] : [kind], `${mesh.name}: colour changed`);
    });
  }
  assert.deepEqual(
    [...tinted.prepared.groups, ...painted.prepared.groups].map((group) => group.team),
    ['tint', 'tint', 'tint', 'tint', 'paint', 'none', 'paint', 'none'],
    'every colour kind is covered',
  );
  tinted.dispose();
  painted.dispose();
});

test('dispose leaves no mesh, material or texture of the model in the scene', async () => {
  const ctx = context(true);
  const model = await loadModel(ctx, MANIFEST_URL, demoTank);
  const initial = { meshes: ctx.scene.meshes.length, materials: ctx.scene.materials.length, textures: ctx.scene.textures.length };
  assert.ok(ctx.scene.materials.some((material) => material.name.startsWith('demo-tank/')));
  assert.ok(ctx.scene.textures.some((texture) => texture.name.startsWith('demo-tank/')));
  model.createBatch('first', CAPACITY, mapBounds(() => 0));
  const second = model.createBatch('second', CAPACITY, mapBounds(() => 0));
  second.dispose();
  assert.equal(batchMeshes(ctx, 'second').length, 0, 'a disposed batch removes its meshes');
  assert.equal(ctx.scene.meshes.length, initial.meshes + model.prepared.groups.length);

  model.dispose();
  assert.equal(ctx.scene.meshes.length, initial.meshes);
  assert.equal(ctx.scene.meshes.filter((mesh) => mesh.name.startsWith('first/')).length, 0);
  assert.deepEqual(ctx.scene.materials.filter((material) => material.name.startsWith('demo-tank/')), []);
  assert.deepEqual(ctx.scene.textures.filter((texture) => texture.name.startsWith('demo-tank/')), []);
  assert.equal(ctx.scene.materials.length, initial.materials - model.prepared.groups.length);
  assert.equal(ctx.scene.textures.length, initial.textures - 1);
  assert.equal(ctx.shadows?.getShadowMap()?.renderList?.length, 0, 'no shadow caster left');
  assert.throws(() => model.createBatch('late', CAPACITY, mapBounds(() => 0)), { message: 'demo-tank: the model was disposed; cannot create batch "late"' });
});

/** One triangle per primitive, in glTF axes. */
const TRIANGLE = [0, 0, 0, 0, 0, 1, 1, 0, 0];
/** Bytes that the reader takes as a PNG image; nothing decodes them in these tests. */
const PNG = Uint8Array.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 1, 2, 3]);

/**
 * Serves a file with one node and one mesh, one triangle per material, under models/<id>/ and returns its manifest
 * entry. With `textured`, the file has one image, and a material may use it; no primitive has texture coordinates.
 */
function serveModel(id: string, materials: Record<string, unknown>[], textured = false): ManifestModel {
  const b = new GltfBuilder();
  if (textured) b.add('textures', { source: b.addImage(PNG, 'image/png') });
  for (const material of materials) b.add('materials', material);
  const primitives = materials.map((_, material) => ({
    attributes: { POSITION: b.addAccessor({ type: 'VEC3', componentType: FLOAT, values: TRIANGLE }) },
    material,
  }));
  b.add('scenes', { nodes: [b.add('nodes', { name: 'Hull', mesh: b.add('meshes', { primitives }) })] });
  const file = `models/${id}/${id}.glb`;
  servedFiles.set(`/assets/${file}`, new Uint8Array(b.toGlb()));
  return {
    id,
    file,
    kind: 'vehicle',
    lengthTiles: 1,
    heightTiles: null,
    yawDegrees: 0,
    parts: { turret: null },
    teamColor: { mode: 'none' },
    animations: { idle: null, walk: null, fire: null },
  };
}

test('alpha modes: a BLEND mesh reads its vertex alpha and casts no shadow; OPAQUE and MASK meshes cast', async () => {
  const ctx = context(true);
  const entry = serveModel('alpha-modes', [
    { name: 'Opaque' },
    { name: 'Cutout', alphaMode: 'MASK', alphaCutoff: 0.3 },
    { name: 'Glass', alphaMode: 'BLEND', pbrMetallicRoughness: { baseColorFactor: [1, 1, 1, 0.5] } },
  ]);
  const model = await loadModel(ctx, MANIFEST_URL, entry);
  assert.deepEqual(model.prepared.groups.map((group) => group.alphaMode), ['OPAQUE', 'MASK', 'BLEND']);
  model.createBatch('alpha', CAPACITY, mapBounds(() => 0));
  const meshes = batchMeshes(ctx, 'alpha');
  const casters = ctx.shadows?.getShadowMap()?.renderList ?? [];
  assert.deepEqual(
    meshes.map((mesh) => ({
      vertexAlpha: mesh.hasVertexAlpha,
      casts: casters.includes(mesh),
      receives: mesh.receiveShadows,
      transparency: mesh.material?.transparencyMode,
      // The blend factor's alpha is in the vertex colours: the material's own alpha would apply it a second time.
      alpha: mesh.material?.alpha,
    })),
    [
      { vertexAlpha: false, casts: true, receives: true, transparency: Material.MATERIAL_OPAQUE, alpha: 1 },
      { vertexAlpha: false, casts: true, receives: true, transparency: Material.MATERIAL_ALPHATEST, alpha: 1 },
      { vertexAlpha: true, casts: false, receives: true, transparency: Material.MATERIAL_ALPHABLEND, alpha: 1 },
    ],
  );
  assert.equal((meshes[1].material as StandardMaterial).alphaCutOff, 0.3);
  model.dispose();
});

test('a model that prepareModel rejects leaves nothing in the engine: no mesh, material or texture', async () => {
  const ctx = context(true);
  const empty = { meshes: ctx.scene.meshes.length, materials: ctx.scene.materials.length, textures: ctx.scene.textures.length };
  // The demo tank has textures: they would be decoded if loadModel checked the team materials only after them.
  const missingTeam: ManifestModel = { ...demoTank, teamColor: { mode: 'materials', materials: ['Missing'] } };
  await assert.rejects(loadModel(ctx, MANIFEST_URL, missingTeam), { message: /^team colour material "Missing" is not in the file/ });
  const withoutUvs = serveModel('no-uvs', [{ name: 'Painted', pbrMetallicRoughness: { baseColorTexture: { index: 0 } } }], true);
  await assert.rejects(loadModel(ctx, MANIFEST_URL, withoutUvs), {
    message: 'no-uvs: part "body", material "Painted" uses a texture, but its geometry has no texture coordinates',
  });
  assert.deepEqual({ meshes: ctx.scene.meshes.length, materials: ctx.scene.materials.length, textures: ctx.scene.textures.length }, empty);
});

test('the tint formula: mix(surface, army * min(1, luma(surface) * TINT_GAIN), strength), by hand', () => {
  assert.equal(TINT_GAIN, 2);
  const army = [0.2, 0.4, 0.8] as const;
  // Grey 0.25: luma 0.25, gain 2 -> the army colour at half brightness; half way there at strength 0.5.
  const grey = tintColor([0.25, 0.25, 0.25], army, 0.5);
  [0.175, 0.225, 0.325].forEach((value, i) => assert.ok(Math.abs(grey[i] - value) < 1e-12, `grey ${i}: ${grey[i]}`));
  // A bright surface saturates the factor at 1: strength 1 gives the army colour itself.
  const bright = tintColor([1, 0.8, 0.6], army, 1);
  army.forEach((value, i) => assert.ok(Math.abs(bright[i] - value) < 1e-12, `bright ${i}`));
  // Black stays black at any strength: dark parts (tyres, windows) stay dark.
  assert.deepEqual(tintColor([0, 0, 0], army, 1), [0, 0, 0]);
  // Strength 0 is the surface.
  assert.deepEqual(tintColor([0.3, 0.5, 0.1], army, 0), [0.3, 0.5, 0.1]);
  // Olive (0.4, 0.4, 0.2): luma 0.3794 -> factor 0.7588; at strength 0.4: 0.6 * surface + 0.4 * 0.7588 * army.
  const olive = tintColor([0.4, 0.4, 0.2], army, 0.4);
  const factor = (0.4 * 0.299 + 0.4 * 0.587 + 0.2 * 0.114) * 2;
  [0.4, 0.4, 0.2].forEach((surface, i) => assert.ok(Math.abs(olive[i] - (0.6 * surface + 0.4 * factor * army[i])) < 1e-12, `olive ${i}`));
});

test('the GLSL text is built from the same constants', () => {
  assert.equal(
    tintGlsl('baseColor.rgb', 'vTeamTint', 'teamTintStrength'),
    'mix(baseColor.rgb, vTeamTint * min(1.0, dot(baseColor.rgb, vec3(0.299, 0.587, 0.114)) * 2.0), teamTintStrength)',
  );
});

/** The CPU-side array of a per-instance buffer of the mesh. */
function instanceData(mesh: Mesh, kind: string): number[] {
  const data = mesh.getVertexBuffer(kind)?.getData();
  if (!(data instanceof Float32Array)) throw new Error(`${mesh.name} has no Float32Array instance buffer "${kind}"`);
  return Array.from(data);
}

test("a skinned model's meshes have the skeleton, 4 bone influencers, the manager and the clip settings buffer", async () => {
  const ctx = context(true);
  const model = await loadModel(ctx, MANIFEST_URL, rifleman);
  const { prepared, animation } = model;
  const skin = prepared.skin;
  if (skin === null || animation === null) throw new Error(`${RIFLEMAN} is not animated`);
  assert.deepEqual([animation.fps, animation.clips], [skin.fps, skin.clips]);
  const batch = model.createBatch('riflemen', CAPACITY, mapBounds(() => 0));
  const meshes = batchMeshes(ctx, 'riflemen');
  assert.equal(meshes.length, prepared.groups.length);
  assert.ok(batch.clipSettings !== null);
  assert.deepEqual([batch.clipSettings.kind, batch.clipSettings.stride, batch.clipSettings.data.length], [CLIP_SETTINGS_KIND, CLIP_SETTINGS_STRIDE, CAPACITY * CLIP_SETTINGS_STRIDE]);

  // One skeleton and one manager for the model: one bone per joint, the texture holds (joints + 1) matrices per frame.
  const [skeleton] = ctx.scene.skeletons;
  assert.equal(ctx.scene.skeletons.length, 1);
  assert.equal(skeleton.bones.length, skin.joints);
  const manager = meshes[0].bakedVertexAnimationManager;
  if (manager === null || manager.texture === null) throw new Error('the soldier mesh has no baked animation');
  assert.equal(manager.texture.name, `${RIFLEMAN}/clips`);
  const size = manager.texture.getSize();
  assert.deepEqual([size.width, size.height], [(skin.joints + 1) * 4, skin.frames]);
  for (const mesh of meshes) {
    assert.equal(mesh.skeleton, skeleton, mesh.name);
    assert.equal(mesh.numBoneInfluencers, 4, mesh.name);
    assert.equal(mesh.bakedVertexAnimationManager, manager, mesh.name);
    for (const kind of ['matricesIndices', 'matricesWeights', CLIP_SETTINGS_KIND]) assert.ok(mesh.isVerticesDataPresent(kind), `${mesh.name}: ${kind}`);
  }

  // The scene is prepared before the first soldier exists: the shader has the animation, but no instance attributes.
  for (const mesh of meshes) {
    const { defines, attributes } = await prepare(mesh);
    assert.deepEqual([defines.BAKED_VERTEX_ANIMATION_TEXTURE, defines.INSTANCES], [true, false], mesh.name);
    assert.equal(attributes.includes(CLIP_SETTINGS_KIND), false, mesh.name);
  }
  // The first copies appear: every mesh reads its clip settings, joints and weights; the painted one also its colour.
  const [idle, walk] = animation.clips;
  writeClipSettings(batch.clipSettings, 0, idle, 0.5, animation.fps);
  writeClipSettings(batch.clipSettings, 1, walk, 0.25, animation.fps);
  showCopies(model, batch, 2);
  for (const [index, mesh] of meshes.entries()) {
    const painted = prepared.groups[index].team === 'paint';
    const { defines, attributes, vertex } = await prepare(mesh);
    assert.deepEqual(
      [defines.INSTANCES, defines.BAKED_VERTEX_ANIMATION_TEXTURE, defines.NUM_BONE_INFLUENCERS, defines.INSTANCESCOLOR],
      [true, true, 4, painted],
      mesh.name,
    );
    for (const attribute of ['matricesIndices', 'matricesWeights', CLIP_SETTINGS_KIND]) assert.ok(attributes.includes(attribute), `${mesh.name}: ${attribute}`);
    assert.equal(attributes.includes('instanceColor'), painted, mesh.name);
    assert.ok(vertex.includes('readMatrixFromRawSamplerVAT'), `${mesh.name}: the vertex shader reads the baked matrices`);
    assert.deepEqual(
      instanceData(mesh, CLIP_SETTINGS_KIND).slice(0, 2 * CLIP_SETTINGS_STRIDE),
      [idle.start, idle.start + idle.frames - 1, 0.5 * (idle.frames - 1), 30, walk.start, walk.start + walk.frames - 1, 0.25 * (walk.frames - 1), 30].map(Math.fround),
      mesh.name,
    );
  }
  assert.ok(prepared.groups.some((group) => group.team === 'paint'), 'the soldier has a painted group');

  // Shadows follow the animation: the depth pass reads the same settings, joints and weights.
  const shadows = ctx.shadows;
  if (shadows === null) throw new Error('the context has no shadows');
  for (const mesh of meshes) {
    const attributes = await prepareShadowDepth(shadows, mesh);
    for (const attribute of ['matricesIndices', 'matricesWeights', CLIP_SETTINGS_KIND]) assert.ok(attributes.includes(attribute), `${mesh.name} depth pass: ${attribute}`);
  }
  model.dispose();
});

test('advance moves the animation time of the model and keeps it in [period, 2 x period)', async () => {
  const ctx = context();
  const model = await loadModel(ctx, MANIFEST_URL, rifleman);
  const { animation } = model;
  if (animation === null) throw new Error(`${RIFLEMAN} is not animated`);
  // The clips have 33, 14 and 12 frames: every clip is back at its first frame after lcm(33, 14, 12) = 924 frames.
  const period = clipCycleSeconds(animation.clips, animation.fps);
  assert.equal(period, 924 / 30);
  const first = model.createBatch('first', CAPACITY, mapBounds(() => 0));
  model.createBatch('second', CAPACITY, mapBounds(() => 0));
  const managers = new Set(batchMeshes(ctx, 'first').concat(batchMeshes(ctx, 'second')).map((mesh) => mesh.bakedVertexAnimationManager));
  assert.equal(managers.size, 1, 'every batch of the model shares one manager');
  const [manager] = managers;
  if (manager === null || manager === undefined) throw new Error('no manager');
  assert.equal(manager.time, period, 'the time starts one period in');

  animation.advance(250);
  assert.equal(manager.time, period + 0.25);
  animation.advance(0);
  assert.equal(manager.time, period + 0.25);
  // Past two periods the time goes back by one period, so the same frames show.
  animation.advance((period - 0.25) * 1000);
  assert.ok(Math.abs(manager.time - period) < 1e-9, `time ${manager.time}`);
  for (const stepMs of [100, period * 1000 - 1, 2.5 * period * 1000, 1e7]) {
    const previous: number = manager.time;
    animation.advance(stepMs);
    assert.ok(manager.time >= period && manager.time < 2 * period, `after ${stepMs} ms: ${manager.time}`);
    const shift: number = (previous + stepMs / 1000 - manager.time) / period;
    assert.ok(Math.abs(shift - Math.round(shift)) < 1e-6, `after ${stepMs} ms the time moved by whole periods: ${shift}`);
  }
  assert.throws(() => animation.advance(-1), { message: 'baked clips: the time step must be a finite number of milliseconds at or above 0, got -1' });
  assert.throws(() => animation.advance(Number.NaN), { message: 'baked clips: the time step must be a finite number of milliseconds at or above 0, got NaN' });
  first.dispose();
  model.dispose();
});

test('dispose of a skinned model leaves no skeleton, texture, material or mesh of it in the scene', async () => {
  const ctx = context(true);
  const empty = { meshes: ctx.scene.meshes.length, materials: ctx.scene.materials.length, textures: ctx.scene.textures.length, skeletons: ctx.scene.skeletons.length };
  const model = await loadModel(ctx, MANIFEST_URL, rifleman);
  model.createBatch('riflemen', CAPACITY, mapBounds(() => 0));
  assert.ok(ctx.scene.textures.some((texture) => texture.name === `${RIFLEMAN}/clips`));
  assert.equal(ctx.scene.skeletons.length, empty.skeletons + 1);
  model.dispose();
  assert.deepEqual(
    { meshes: ctx.scene.meshes.length, materials: ctx.scene.materials.length, textures: ctx.scene.textures.length, skeletons: ctx.scene.skeletons.length },
    empty,
  );
  assert.equal(ctx.shadows?.getShadowMap()?.renderList?.length, 0, 'no shadow caster left');
});

test('a model without a skin has no animation, no clip settings buffer, no skeleton and no manager', async () => {
  const ctx = context();
  const model = await loadModel(ctx, MANIFEST_URL, demoTank);
  const batch = model.createBatch('tanks', CAPACITY, mapBounds(() => 0));
  assert.deepEqual([model.animation, batch.clipSettings, model.prepared.skin], [null, null, null]);
  assert.equal(ctx.scene.skeletons.length, 0);
  for (const mesh of batchMeshes(ctx, 'tanks')) {
    assert.deepEqual([mesh.skeleton, mesh.bakedVertexAnimationManager], [null, null], mesh.name);
    for (const kind of ['matricesIndices', 'matricesWeights', CLIP_SETTINGS_KIND]) assert.equal(mesh.isVerticesDataPresent(kind), false, `${mesh.name}: ${kind}`);
  }
  model.dispose();
});
