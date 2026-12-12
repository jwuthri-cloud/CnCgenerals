// Structures of the match page (play-spec section 11 "Structures"; models: docs/spike/asset-spec.md, sections 11.5 and
// 11.6) on Babylon.js's NullEngine. The simulation sets no limit on structures, so the part draws any number of them. A
// structure model is a small file built by test/helpers/glb-writer.ts, served through a stubbed fetch and loaded by
// loadModel, the code the match page uses.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { NullEngine } from '@babylonjs/core/Engines/nullEngine.js';
import { Scene } from '@babylonjs/core/scene.js';
import { ArcRotateCamera } from '@babylonjs/core/Cameras/arcRotateCamera.js';
import { RawTexture } from '@babylonjs/core/Materials/Textures/rawTexture.js';
import { Vector3 } from '@babylonjs/core/Maths/math.vector.js';
import type { Mesh } from '@babylonjs/core/Meshes/mesh.js';
import { MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import type { SeenStructure } from '../src/play/types.ts';
import type { ManifestModel } from '../src/render/assets/manifest.ts';
import { loadModel, type LoadedModel } from '../src/render/assets/model.ts';
import { MATCH_FOG_PLUGIN_NAME, type MatchFogPlugin } from '../src/render/match/fog-plugin.ts';
import { SLAB_RISE, footprintGround } from '../src/render/match/footprint.ts';
import { createStructures } from '../src/render/match/structures.ts';
import { teamColor } from '../src/render/match/team-colors.ts';
import type { RenderContext } from '../src/render/types.ts';
import { FLOAT, GltfBuilder } from './helpers/glb-writer.ts';
import { prepareMesh } from './helpers/prepare-mesh.ts';

const BARRACKS = matchTypeIndex('usa_training_ground');
const HEADQUARTERS = matchTypeIndex('usa_headquarters');
const BARRACKS_TYPE = MATCH_UNIT_TYPES[BARRACKS];
const MAP = { width: 256, height: 256 };
const PAGE_URL = 'http://localhost/play.html';
const MANIFEST_URL = '/assets/models.json';
/** The structure buffers' first capacity (structures.ts). */
const INITIAL_CAPACITY = 64;
const HUT = 'test-hut';
/** The hut's fitted length; the barracks' footprint is 3 tiles. */
const HUT_LENGTH = 2;

/** Model files that exist only in this test, by URL path. */
const servedFiles = new Map<string, Uint8Array<ArrayBuffer>>();
const realFetch = globalThis.fetch;
before(() => {
  Object.defineProperty(globalThis, 'location', { value: { href: PAGE_URL }, configurable: true });
  globalThis.fetch = (async (input: string | URL | Request) => {
    const file = servedFiles.get(new URL(input instanceof Request ? input.url : String(input)).pathname);
    return file === undefined ? new Response(null, { status: 404 }) : new Response(file);
  }) as typeof fetch;
});
after(() => {
  globalThis.fetch = realFetch;
  Reflect.deleteProperty(globalThis, 'location');
});

/** A sloped map, so that the slab top is the highest corner of the footprint. */
const heightAt = (x: number, z: number): number => 0.02 * x + 0.01 * z;

function context(): RenderContext {
  const engine = new NullEngine();
  const scene = new Scene(engine);
  const camera = new ArcRotateCamera('camera', 0, 1, 40, new Vector3(64, 0, 64), scene);
  return { engine, scene, camera, sun: null as never, shadows: null, options: null as never, heightAt };
}

function structure(k: number, typeIndex: number, changes: Partial<SeenStructure> = {}): SeenStructure {
  return {
    ref: { id: k, serial: 1 },
    typeIndex,
    owner: k % 2,
    tileX: (k % 40) * 4,
    tileY: Math.floor(k / 40) * 4,
    hp: MATCH_UNIT_TYPES[typeIndex].maxHp,
    constructionLeft: 0,
    current: true,
    row: k,
    ...changes,
  };
}

/** The structure type ids of the match data, in type order. */
const STRUCTURE_IDS = MATCH_UNIT_TYPES.filter((type) => type.structure !== undefined).map((type) => type.id);

/** The built-in meshes of every structure type but those of `skipped`, in type order. */
function shapeMeshes(skipped: readonly string[]): string[] {
  return STRUCTURE_IDS.filter((id) => !skipped.includes(id)).flatMap((id) => [`${id}-team`, `${id}-neutral`]);
}

function barracks(count: number): SeenStructure[] {
  return Array.from({ length: count }, (_, k) => structure(k, BARRACKS));
}

function drawn(ctx: RenderContext, name: string): number {
  const mesh = ctx.scene.getMeshByName(name) as Mesh | null;
  if (mesh === null) throw new Error(`no mesh ${name}`);
  return mesh.isVisible ? mesh.thinInstanceCount : 0;
}

/**
 * Serves a building of two triangles, each of its own material, and loads it as the match page does. "Paint" takes the
 * army colour; "Trim" keeps its own. In glTF axes it spans one unit in x, y and z, fitted to HUT_LENGTH tiles.
 */
async function loadHut(ctx: RenderContext): Promise<LoadedModel> {
  const b = new GltfBuilder();
  const triangle = (values: number[], material: number) => ({
    attributes: { POSITION: b.addAccessor({ type: 'VEC3', componentType: FLOAT, values }) },
    material,
  });
  b.add('materials', { name: 'Paint', pbrMetallicRoughness: { baseColorFactor: [0.8, 0.8, 0.8, 1] } });
  b.add('materials', { name: 'Trim', pbrMetallicRoughness: { baseColorFactor: [0.2, 0.2, 0.2, 1] } });
  const primitives = [triangle([0, 0, 0, 0, 0, 1, 1, 0, 0], 0), triangle([0, 0, 0, 1, 1, 0, 0, 0, 1], 1)];
  b.add('scenes', { nodes: [b.add('nodes', { name: 'Hut', mesh: b.add('meshes', { primitives }) })] });
  const file = `models/${HUT}/${HUT}.glb`;
  servedFiles.set(`/assets/${file}`, new Uint8Array(b.toGlb()));
  const entry: ManifestModel = {
    id: HUT,
    file,
    kind: 'building',
    lengthTiles: HUT_LENGTH,
    heightTiles: null,
    yawDegrees: 0,
    parts: { turret: null },
    teamColor: { mode: 'materials', materials: ['Paint'] },
    animations: { idle: null, walk: null, fire: null },
  };
  return loadModel(ctx, MANIFEST_URL, entry);
}

/** The hut's meshes, in group order: "Paint", then "Trim". */
function hutMeshes(ctx: RenderContext): Mesh[] {
  return ctx.scene.meshes.filter((mesh) => mesh.name.startsWith(`usa_training_ground-${HUT}/`)) as Mesh[];
}

/** The world matrix of one copy as the mesh holds it. */
function copyMatrix(mesh: Mesh, slot: number): number[] {
  return Array.from(mesh.thinInstanceGetWorldMatrices()[slot].asArray());
}

/** The CPU-side array of a per-instance buffer of the mesh. */
function instanceData(mesh: Mesh, kind: string): number[] {
  const data = mesh.getVertexBuffer(kind)?.getData();
  if (!(data instanceof Float32Array)) throw new Error(`${mesh.name} has no Float32Array instance buffer "${kind}"`);
  return Array.from(data);
}

/** Body matrix of a structure: scale (1, grow, 1), at the footprint centre on the slab top. */
function expectedMatrix(seen: SeenStructure, footprint: number, grow: number): number[] {
  const ground = footprintGround(heightAt, seen.tileX, seen.tileY, footprint, { min: 0, max: 0 });
  const top = ground.max + SLAB_RISE;
  return [1, 0, 0, 0, 0, grow, 0, 0, 0, 0, 1, 0, seen.tileX + footprint / 2, top, seen.tileY + footprint / 2, 1].map(Math.fround);
}

function fogPluginOf(material: LoadedModel['materials'][number]): MatchFogPlugin {
  const plugin = material.pluginManager?.getPlugin<MatchFogPlugin>(MATCH_FOG_PLUGIN_NAME);
  if (plugin === null || plugin === undefined) throw new Error(`${material.name} has no fog plugin`);
  return plugin;
}

/** A one-pixel fog mask, a raw texture like that of fog-texture.ts. NullEngine uploads nothing, so it is marked ready here. */
function fogMask(ctx: RenderContext): RawTexture {
  const texture = RawTexture.CreateRGBATexture(new Uint8Array([255, 255, 255, 255]), 1, 1, ctx.scene);
  const internal = texture.getInternalTexture();
  if (internal === null) throw new Error('the fog mask has no internal texture');
  internal.isReady = true;
  return texture;
}

test('more structures of one type than the first buffers hold are all drawn', () => {
  const ctx = context();
  const structures = createStructures(ctx, MATCH_UNIT_TYPES, MAP);
  structures.update(barracks(10));
  assert.equal(drawn(ctx, 'usa_training_ground-team'), 10);
  const many = barracks(200);
  many.push({ ...many[0], ref: { id: 500, serial: 1 }, typeIndex: HEADQUARTERS, tileX: 0, tileY: 100, hp: 1, row: 200 });
  structures.update(many);
  assert.equal(drawn(ctx, 'usa_training_ground-team'), 200);
  assert.equal(drawn(ctx, 'usa_training_ground-neutral'), 200);
  assert.equal(drawn(ctx, 'usa_headquarters-team'), 1);
  assert.equal(drawn(ctx, 'structure-slab'), 201);
  assert.equal(drawn(ctx, 'structure-bars'), 2, 'one damaged headquarters: backing and bar');
  structures.update(barracks(3));
  assert.equal(drawn(ctx, 'usa_training_ground-team'), 3);
  assert.equal(drawn(ctx, 'usa_headquarters-team'), 0);
  structures.dispose();
  assert.equal(ctx.scene.meshes.length, 0, 'every mesh is disposed, also those of the replaced buffers');
  ctx.engine.dispose();
});

test('without models the meshes are the built-in ones, shaded per copy, and the fog texture touches no material', () => {
  const ctx = context();
  const structures = createStructures(ctx, MATCH_UNIT_TYPES, MAP);
  assert.deepEqual(ctx.scene.meshes.map((mesh) => mesh.name), [...shapeMeshes([]), 'structure-slab', 'structure-bars']);
  assert.deepEqual(ctx.scene.materials.map((material) => material.name), ['structure-material', 'structure-bars']);
  structures.setFogTexture(fogMask(ctx));
  for (const material of ctx.scene.materials) assert.equal(material.pluginManager?.getPlugin(MATCH_FOG_PLUGIN_NAME) ?? null, null, material.name);

  // A structure as last seen keeps its shade per copy: team colour and neutral grey times 0.55.
  structures.update([structure(0, BARRACKS, { owner: 1, current: false, row: -1 })]);
  const team = teamColor(1);
  const shade = 0.55;
  assert.deepEqual(
    instanceData(ctx.scene.getMeshByName('usa_training_ground-team') as Mesh, 'instanceColor').slice(0, 4),
    [team.r * shade, team.g * shade, team.b * shade, 1].map(Math.fround),
  );
  assert.deepEqual(instanceData(ctx.scene.getMeshByName('usa_training_ground-neutral') as Mesh, 'instanceColor').slice(0, 4), [shade, shade, shade, 1].map(Math.fround));
  structures.dispose();
  ctx.engine.dispose();
});

test('a type with a model is drawn by a batch of it: one copy per structure, placed on the slab, in the team colour', async () => {
  const ctx = context();
  const hut = await loadHut(ctx);
  assert.deepEqual(hut.prepared.groups.map((group) => group.team), ['paint', 'none']);
  const structures = createStructures(ctx, MATCH_UNIT_TYPES, MAP, new Map([['usa_training_ground', hut]]));
  // The barracks' built-in meshes are not made; the other types keep theirs.
  assert.deepEqual(
    ctx.scene.meshes.map((mesh) => mesh.name).filter((name) => name.endsWith('-team') || name.endsWith('-neutral')),
    shapeMeshes(['usa_training_ground']),
  );
  const meshes = hutMeshes(ctx);
  assert.deepEqual(meshes.map((mesh) => mesh.name), [`usa_training_ground-${HUT}/body/0`, `usa_training_ground-${HUT}/body/1`]);

  const ticks = BARRACKS_TYPE.build?.ticks ?? 0;
  const list = [
    structure(0, BARRACKS, { owner: 1 }),
    structure(1, HEADQUARTERS),
    // Half built: 15% + 85% of a half = 57.5% of the full height.
    structure(2, BARRACKS, { owner: 0, constructionLeft: ticks / 2 }),
    // As last seen: no shade per copy; the fog mask darkens it.
    structure(3, BARRACKS, { owner: 1, current: false, row: -1 }),
  ];
  structures.update(list);
  const copies = [list[0], list[2], list[3]];
  const grows = [1, 0.15 + 0.85 * 0.5, 1];
  for (const mesh of meshes) {
    assert.equal(mesh.thinInstanceCount, copies.length, mesh.name);
    copies.forEach((seen, slot) => assert.deepEqual(copyMatrix(mesh, slot), expectedMatrix(seen, 3, grows[slot]), `${mesh.name} copy ${slot}`));
  }
  const colors = copies.flatMap(({ owner }) => [teamColor(owner).r, teamColor(owner).g, teamColor(owner).b, 1].map(Math.fround));
  assert.deepEqual(instanceData(meshes[0], 'instanceColor').slice(0, colors.length), colors, 'the painted mesh reads the team colours');
  assert.equal(meshes[1].isVerticesDataPresent('instanceColor'), false, 'the trim reads no colour');
  assert.equal(drawn(ctx, 'structure-slab'), list.length, 'every structure stands on a slab');
  assert.equal(drawn(ctx, 'usa_headquarters-team'), 1);

  structures.dispose();
  assert.deepEqual(hutMeshes(ctx), [], 'dispose removes the batch');
  assert.ok(ctx.scene.materials.some((material) => material.name.startsWith(`${HUT}/`)), 'the model outlives the part');
  hut.dispose();
  ctx.engine.dispose();
});

test('a full model batch is made again, twice as large, and every copy keeps its colour and the fog mask', async () => {
  const ctx = context();
  const hut = await loadHut(ctx);
  const structures = createStructures(ctx, MATCH_UNIT_TYPES, MAP, new Map([['usa_training_ground', hut]]));
  const mask = fogMask(ctx);
  structures.setFogTexture(mask);

  // The page prepares the scene before the first structure is seen (scene.whenReadyAsync).
  const [painted] = hutMeshes(ctx);
  const empty = await prepareMesh(painted);
  assert.deepEqual([empty.defines.INSTANCESCOLOR, empty.defines.MATCH_FOG], [false, true]);

  // The first structure appears: the painted mesh reads the instance colour, and the fog define stays on.
  structures.update(barracks(1));
  const first = await prepareMesh(painted);
  assert.deepEqual([first.defines.INSTANCESCOLOR, first.defines.MATCH_FOG], [true, true]);
  assert.ok(first.attributes.includes('instanceColor'));

  // More structures than the first capacity: new meshes of the same names replace the old ones.
  const many = barracks(INITIAL_CAPACITY + 6);
  structures.update(many);
  const grown = hutMeshes(ctx);
  assert.equal(grown.length, 2, 'the full batch was disposed');
  assert.ok(!grown.includes(painted));
  for (const mesh of grown) assert.equal(drawn(ctx, mesh.name), many.length, mesh.name);
  const last = many[many.length - 1];
  assert.deepEqual(copyMatrix(grown[0], many.length - 1), expectedMatrix(last, 3, 1));
  const lastColor = teamColor(last.owner);
  assert.deepEqual(
    instanceData(grown[0], 'instanceColor').slice((many.length - 1) * 4, many.length * 4),
    [lastColor.r, lastColor.g, lastColor.b, 1].map(Math.fround),
  );
  for (const [index, mesh] of grown.entries()) {
    const { defines, attributes } = await prepareMesh(mesh);
    assert.equal(defines.MATCH_FOG, true, mesh.name);
    assert.equal(defines.INSTANCESCOLOR, index === 0, mesh.name);
    assert.equal(attributes.includes('instanceColor'), index === 0, mesh.name);
  }
  structures.dispose();
  hut.dispose();
  ctx.engine.dispose();
});

test('setFogTexture reaches every material of the models; dispose clears it', async () => {
  const ctx = context();
  const hut = await loadHut(ctx);
  const structures = createStructures(ctx, MATCH_UNIT_TYPES, MAP, new Map([['usa_training_ground', hut]]));
  const mask = fogMask(ctx);
  assert.equal(hut.materials.length, hut.prepared.groups.length);
  for (const material of hut.materials) assert.equal(fogPluginOf(material).hasTexture(mask), false, material.name);
  structures.setFogTexture(mask);
  for (const material of hut.materials) assert.equal(fogPluginOf(material).hasTexture(mask), true, material.name);
  structures.dispose();
  for (const material of hut.materials) assert.equal(fogPluginOf(material).hasTexture(mask), false, `${material.name} after dispose`);
  hut.dispose();
  ctx.engine.dispose();
});

test('createStructures rejects a model that cannot draw its type, before it makes any mesh', async () => {
  const ctx = context();
  const hut = await loadHut(ctx);
  const withPrepared = (changes: Partial<LoadedModel['prepared']>): LoadedModel => ({ ...hut, prepared: { ...hut.prepared, ...changes } });
  const attempt = (typeId: string, model: LoadedModel): void => {
    createStructures(ctx, MATCH_UNIT_TYPES, MAP, new Map([[typeId, model]]));
  };
  assert.throws(() => attempt('usa_strike_tank', hut), {
    message: `createStructures: model "${HUT}" is given for "usa_strike_tank", which is not a structure type (structure types: ${STRUCTURE_IDS.join(', ')})`,
  });
  assert.throws(() => attempt('no_such_type', hut), {
    message: `createStructures: model "${HUT}" is given for "no_such_type", which is not a structure type (structure types: ${STRUCTURE_IDS.join(', ')})`,
  });
  assert.throws(() => attempt('usa_training_ground', withPrepared({ kind: 'vehicle' })), {
    message: `createStructures: model "${HUT}" for "usa_training_ground" has kind "vehicle", not "building"`,
  });
  const pivot: [number, number, number] = [0, 0, 0];
  assert.throws(() => attempt('usa_training_ground', withPrepared({ parts: [{ name: 'body', pivot }, { name: 'Turret', pivot }] })), {
    message: `createStructures: model "${HUT}" for "usa_training_ground" has 2 parts (body, Turret); a structure model has one`,
  });
  assert.throws(() => attempt('usa_training_ground', withPrepared({ size: { length: 3.5, height: 2, width: 1.25 } })), {
    message: `createStructures: model "${HUT}" is 3.50 tiles long and 1.25 tiles wide; the footprint of "usa_training_ground" is 3 x 3 tiles`,
  });
  assert.throws(() => attempt('usa_training_ground', withPrepared({ size: { length: 2, height: 2, width: 3.01 } })), {
    message: `createStructures: model "${HUT}" is 2.00 tiles long and 3.01 tiles wide; the footprint of "usa_training_ground" is 3 x 3 tiles`,
  });
  assert.deepEqual(ctx.scene.meshes.map((mesh) => mesh.name), [], 'the checks run before any mesh is made');
  for (const material of hut.materials) assert.equal(material.pluginManager?.getPlugin(MATCH_FOG_PLUGIN_NAME) ?? null, null, material.name);

  // A model serves one structures part at most: a second one would share its fog plugins.
  const structures = createStructures(ctx, MATCH_UNIT_TYPES, MAP, new Map([['usa_training_ground', hut]]));
  assert.throws(() => attempt('usa_vehicle_plant', hut), {
    message: `createStructures: model "${HUT}" already serves another structures part; a model serves one at most`,
  });
  structures.dispose();
  hut.dispose();
  ctx.engine.dispose();
});
