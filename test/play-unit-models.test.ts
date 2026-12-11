// Unit types drawn by models in the match (docs/spike/asset-spec.md, sections 10.7, 10.8, 11.5, 11.6, 12.7 and 12.9):
// the table of unit-models.ts against the match data and the manifest, loadUnitModels on Babylon.js's NullEngine with
// the real files of public/assets served through a stubbed fetch, and createVehicles drawing a kind by a model or by
// its built-in shape (createInfantry: test/play-infantry.test.ts). What the models look like is checked in the browser
// on the match page. No test here pins the manifest's lengthTiles, heightTiles, yawDegrees or teamColor of the models:
// the main session tunes them on the pages.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { NullEngine } from '@babylonjs/core/Engines/nullEngine.js';
import { Scene } from '@babylonjs/core/scene.js';
import { ArcRotateCamera } from '@babylonjs/core/Cameras/arcRotateCamera.js';
import { Vector3 } from '@babylonjs/core/Maths/math.vector.js';
import type { Mesh } from '@babylonjs/core/Meshes/mesh.js';
import { MATCH_UNIT_TYPES, matchTypeIndex } from '../src/data/match-data.ts';
import {
  KIND_INFANTRY_RIFLE,
  KIND_INFANTRY_ROCKET,
  KIND_VEHICLE_HARVESTER,
  KIND_VEHICLE_SCOUT,
  KIND_VEHICLE_TANK,
  type RenderContext,
  type UnitFeed,
} from '../src/render/types.ts';
import { parseManifest } from '../src/render/assets/manifest.ts';
import { loadModel, type LoadedModel } from '../src/render/assets/model.ts';
import { kindOfTypeId } from '../src/render/match/feed.ts';
import { UNIT_MODEL_IDS, listedModels, loadUnitModels } from '../src/render/match/unit-models.ts';
import { COLOR_KIND, COLOR_STRIDE, MATRIX_STRIDE, createInstanceBuffer, writeTeamColor } from '../src/render/units/instancing.ts';
import { writeVehicleMatrices } from '../src/render/units/vehicle-matrices.ts';
import { VEHICLE_KINDS, createVehicles } from '../src/render/units/vehicles.ts';
import { INFANTRY_KINDS } from '../src/render/units/infantry.ts';

const PUBLIC = join(import.meta.dirname, '..', 'public');
const MANIFEST_URL = '/assets/models.json';
const PAGE_URL = 'http://localhost/play.html';
const JEEP = 'jeep-zsky';
/** The tank of Look A (asset-spec section 15): its Turret node turns. */
const TANK = 't72-vitlabs';
const PICKUP = 'pickup-zsky';
/** Not in the match's table: the model of the manifest with the team colour mode "tint". */
const HUMVEE = 'humvee-madtrollstudio';
/** The soldier of Look A with the project's weapons (section 15). */
const RIFLEMAN = 'soldier-rifle-oliveira';
const ROCKET_SOLDIER = 'soldier-rocket-oliveira';
const RADIO_STATION = 'radio-station-zsky';
const QUARTER = 'quarter-zsky';
/** The factory of Look A (section 15). */
const FACTORY = 'factory-kifir';
const ALL_MODELS = [JEEP, TANK, PICKUP, RIFLEMAN, ROCKET_SOLDIER, RADIO_STATION, QUARTER, FACTORY];
const CAPACITY = 8;

const manifestJson: { models: { id: string; file: string; heightTiles?: number; animations?: Record<string, string> }[] } = JSON.parse(readFileSync(join(PUBLIC, 'assets', 'models.json'), 'utf8'));
const manifest = parseManifest(manifestJson);

/** Manifests that exist only in this test, by URL path; every other path is read from public/. */
const servedJson = new Map<string, unknown>();
/** Every path the stubbed fetch was asked for, in order. */
const requested: string[] = [];

const realFetch = globalThis.fetch;
before(() => {
  Object.defineProperty(globalThis, 'location', { value: { href: PAGE_URL }, configurable: true });
  globalThis.fetch = (async (input: string | URL | Request) => {
    const path = decodeURIComponent(new URL(input instanceof Request ? input.url : String(input), PAGE_URL).pathname);
    requested.push(path);
    const json = servedJson.get(path);
    if (json !== undefined) return new Response(JSON.stringify(json));
    try {
      return new Response(readFileSync(join(PUBLIC, path)));
    } catch {
      return new Response(null, { status: 404 });
    }
  }) as typeof fetch;
});
after(() => {
  globalThis.fetch = realFetch;
  Reflect.deleteProperty(globalThis, 'location');
});

/** A sloped map, so that the hull matrices are tilted. */
const heightAt = (x: number, z: number): number => 0.05 * x - 0.03 * z;

function context(): RenderContext {
  const engine = new NullEngine();
  const scene = new Scene(engine);
  const camera = new ArcRotateCamera('camera', 0, 1, 40, new Vector3(64, 0, 64), scene);
  return { engine, scene, camera, sun: null as never, shadows: null, options: null as never, heightAt };
}

type Unit = { kind: number; owner: number; x: number; z: number; facing: number; aim: number };

/** A feed that stands still: previous and latest positions are equal. */
function feedOf(units: readonly Unit[]): UnitFeed {
  const feed: UnitFeed = {
    capacity: CAPACITY,
    count: units.length,
    kind: new Uint8Array(CAPACITY),
    owner: new Uint8Array(CAPACITY),
    state: new Uint8Array(CAPACITY),
    hp: new Uint8Array(CAPACITY).fill(255),
    prevX: new Float32Array(CAPACITY),
    prevZ: new Float32Array(CAPACITY),
    x: new Float32Array(CAPACITY),
    z: new Float32Array(CAPACITY),
    facing: new Float32Array(CAPACITY),
    aim: new Float32Array(CAPACITY),
    update: () => 1,
  };
  units.forEach((unit, i) => {
    feed.kind[i] = unit.kind;
    feed.owner[i] = unit.owner;
    feed.prevX[i] = feed.x[i] = unit.x;
    feed.prevZ[i] = feed.z[i] = unit.z;
    feed.facing[i] = unit.facing;
    feed.aim[i] = unit.aim;
  });
  return feed;
}

function meshNamed(ctx: RenderContext, name: string): Mesh {
  const mesh = ctx.scene.getMeshByName(name);
  if (mesh === null) throw new Error(`the scene has no mesh "${name}"`);
  return mesh as Mesh;
}

/** The world matrix of one copy as the mesh holds it. */
function copyMatrix(mesh: Mesh, slot: number): number[] {
  return Array.from(mesh.thinInstanceGetWorldMatrices()[slot].asArray());
}

/** The hull matrix (16 floats) that writeVehicleMatrices gives for one unit; the feed holds its numbers as float32. */
function expectedHull(unit: Unit): number[] {
  const hull = new Float32Array(MATRIX_STRIDE);
  const [x, z, facing, aim] = [unit.x, unit.z, unit.facing, unit.aim].map(Math.fround);
  writeVehicleMatrices(heightAt, hull, null, [0, 0, 0], 0, x, z, facing, aim);
  return Array.from(hull);
}

/** The CPU-side array of a per-instance buffer of the mesh. */
function instanceData(mesh: Mesh, kind: string): number[] {
  const data = mesh.getVertexBuffer(kind)?.getData();
  if (!(data instanceof Float32Array)) throw new Error(`${mesh.name} has no Float32Array instance buffer "${kind}"`);
  return Array.from(data);
}

/** The RGBA that writeTeamColor gives an owner. */
function teamColor(owner: number): number[] {
  const colors = createInstanceBuffer(COLOR_KIND, 1, COLOR_STRIDE);
  writeTeamColor(colors, 0, owner);
  return Array.from(colors.data);
}

function modelMeshes(ctx: RenderContext, modelId: string): Mesh[] {
  return ctx.scene.meshes.filter((mesh) => mesh.name.includes(modelId)) as Mesh[];
}

function sceneObjectsOf(ctx: RenderContext, modelId: string): string[] {
  return [...ctx.scene.meshes, ...ctx.scene.materials, ...ctx.scene.textures]
    .map((object) => object.name)
    .filter((name) => name.includes(modelId));
}

test('every model of UNIT_MODEL_IDS names a unit type of the match and a manifest model of the right kind', () => {
  const entries = Object.entries(UNIT_MODEL_IDS);
  assert.ok(entries.length > 0);
  const kinds = new Set<number>();
  for (const [typeId, modelId] of entries) {
    const type = MATCH_UNIT_TYPES.find((unitType) => unitType.id === typeId);
    if (type === undefined) assert.fail(`${typeId}: not a unit type of the match data`);
    const model = manifest.models.find((entry) => entry.id === modelId);
    if (type.structure !== undefined) {
      assert.equal(model?.kind, 'building', `${modelId} (${typeId}): not a building model of the manifest`);
      continue;
    }
    const kind = kindOfTypeId(typeId);
    assert.ok(kind !== undefined, `${typeId}: no feed kind`);
    assert.ok(!kinds.has(kind), `${typeId}: two unit types share kind ${kind}`);
    kinds.add(kind);
    if (INFANTRY_KINDS.includes(kind)) {
      assert.equal(model?.kind, 'infantry', `${modelId} (${typeId}): not an infantry model of the manifest`);
      assert.ok(model.animations.idle !== null && model.animations.walk !== null && model.animations.fire !== null, `${modelId}: names idle, walk and fire`);
    } else {
      assert.ok(VEHICLE_KINDS.includes(kind), `${typeId}: kind ${kind} is drawn neither by vehicles.ts nor by infantry.ts`);
      assert.equal(model?.kind, 'vehicle', `${modelId} (${typeId}): not a vehicle model of the manifest`);
    }
  }
  // Both infantry types have a model.
  assert.deepEqual([UNIT_MODEL_IDS.infantry_rifle, UNIT_MODEL_IDS.infantry_rocket], [RIFLEMAN, ROCKET_SOLDIER]);
  // Every structure type of the match has a model.
  const structureIds = MATCH_UNIT_TYPES.filter((type) => type.structure !== undefined).map((type) => type.id);
  assert.deepEqual(structureIds.filter((typeId) => !Object.hasOwn(UNIT_MODEL_IDS, typeId)), []);
});

test('kindOfTypeId gives the kind of each drawn unit type and nothing for structures or other ids', () => {
  assert.equal(kindOfTypeId('vehicle_scout'), KIND_VEHICLE_SCOUT);
  assert.equal(kindOfTypeId('vehicle_tank'), KIND_VEHICLE_TANK);
  assert.equal(kindOfTypeId('harvester'), KIND_VEHICLE_HARVESTER);
  assert.equal(kindOfTypeId('infantry_rifle'), KIND_INFANTRY_RIFLE);
  assert.equal(kindOfTypeId('headquarters'), undefined);
  assert.equal(kindOfTypeId('constructor'), undefined);
});

test('the unit model table lists vehicles and soldiers by their kind and structures, in table order; other types are errors', () => {
  assert.deepEqual(listedModels(UNIT_MODEL_IDS, MATCH_UNIT_TYPES), [
    { typeId: 'vehicle_scout', modelId: JEEP, drawer: { part: 'vehicle', kind: KIND_VEHICLE_SCOUT } },
    { typeId: 'vehicle_tank', modelId: TANK, drawer: { part: 'vehicle', kind: KIND_VEHICLE_TANK } },
    { typeId: 'harvester', modelId: PICKUP, drawer: { part: 'vehicle', kind: KIND_VEHICLE_HARVESTER } },
    { typeId: 'infantry_rifle', modelId: RIFLEMAN, drawer: { part: 'infantry', kind: KIND_INFANTRY_RIFLE } },
    { typeId: 'infantry_rocket', modelId: ROCKET_SOLDIER, drawer: { part: 'infantry', kind: KIND_INFANTRY_ROCKET } },
    { typeId: 'headquarters', modelId: RADIO_STATION, drawer: { part: 'structure' } },
    { typeId: 'barracks', modelId: QUARTER, drawer: { part: 'structure' } },
    { typeId: 'factory', modelId: FACTORY, drawer: { part: 'structure' } },
  ]);
  assert.throws(() => listedModels({ vehicle_scout: JEEP, no_such_unit: PICKUP }, MATCH_UNIT_TYPES), {
    message: `unit models: "no_such_unit" (model ${PICKUP}) is not a unit type of the match`,
  });
  // The ids are checked against the unit types given, not against a fixed list.
  const withoutBarracks = MATCH_UNIT_TYPES.filter((type) => type.id !== 'barracks');
  assert.throws(() => listedModels({ barracks: QUARTER }, withoutBarracks), {
    message: `unit models: "barracks" (model ${QUARTER}) is not a unit type of the match`,
  });
  // A unit type that is not a structure and has no feed kind.
  const strayType = { ...MATCH_UNIT_TYPES[matchTypeIndex('vehicle_scout')], id: 'stray' };
  assert.throws(() => listedModels({ stray: JEEP }, [...MATCH_UNIT_TYPES, strayType]), {
    message: `unit models: "stray" (model ${JEEP}) is not a vehicle, a soldier or a structure; only those can be drawn by a model`,
  });
  // Two unit types drawn as one kind cannot be listed with today's kind table, where every type has a kind of its own.
});

test('loadUnitModels loads the vehicle and infantry models by kind and the structure models by type id; dispose removes them all', async () => {
  const ctx = context();
  const models = await loadUnitModels(ctx, MANIFEST_URL, MATCH_UNIT_TYPES);
  assert.deepEqual(
    [...models.vehicles].map(([kind, model]) => [kind, model.prepared.id]),
    [[KIND_VEHICLE_SCOUT, JEEP], [KIND_VEHICLE_TANK, TANK], [KIND_VEHICLE_HARVESTER, PICKUP]],
  );
  assert.deepEqual(
    [...models.infantry].map(([kind, model]) => [kind, model.prepared.id]),
    [[KIND_INFANTRY_RIFLE, RIFLEMAN], [KIND_INFANTRY_ROCKET, ROCKET_SOLDIER]],
  );
  for (const model of models.infantry.values()) assert.deepEqual(model.animation?.clips.map((clip) => clip.name), ['idle', 'walk', 'fire']);
  assert.deepEqual(
    [...models.structures].map(([typeId, model]) => [typeId, model.prepared.id]),
    [['headquarters', RADIO_STATION], ['barracks', QUARTER], ['factory', FACTORY]],
  );
  for (const modelId of ALL_MODELS) assert.ok(sceneObjectsOf(ctx, modelId).length > 0, modelId);
  models.dispose();
  assert.deepEqual(ALL_MODELS.flatMap((modelId) => sceneObjectsOf(ctx, modelId)), []);
});

test('loadUnitModels rejects a listed model that is missing from the manifest, of the wrong kind or a soldier without all clips, before any download', async () => {
  const ctx = context();
  const manifestWith = (path: string, models: unknown[]): string => {
    servedJson.set(path, { models });
    return path;
  };
  const cases = [
    {
      url: manifestWith('/assets/without-pickup.json', manifestJson.models.filter((model) => model.id !== PICKUP)),
      message: `unit models: model "${PICKUP}" for "harvester" is not in the manifest`,
    },
    {
      url: manifestWith('/assets/pickup-as-building.json', manifestJson.models.map((model) => (model.id === PICKUP ? { ...model, kind: 'building' } : model))),
      message: `unit models: model "${PICKUP}" for "harvester" has kind "building" in the manifest, not "vehicle"`,
    },
    {
      url: manifestWith('/assets/quarter-as-vehicle.json', manifestJson.models.map((model) => (model.id === QUARTER ? { ...model, kind: 'vehicle' } : model))),
      message: `unit models: model "${QUARTER}" for "barracks" has kind "vehicle" in the manifest, not "building"`,
    },
    {
      // A valid vehicle entry: heightTiles and animations are for infantry only.
      url: manifestWith(
        '/assets/rifleman-as-vehicle.json',
        manifestJson.models.map((model) => {
          if (model.id !== RIFLEMAN) return model;
          const { heightTiles, animations, ...vehicle } = model;
          return { ...vehicle, kind: 'vehicle', lengthTiles: 0.5 };
        }),
      ),
      message: `unit models: model "${RIFLEMAN}" for "infantry_rifle" has kind "vehicle" in the manifest, not "infantry"`,
    },
    {
      url: manifestWith(
        '/assets/rocket-soldier-idle-only.json',
        manifestJson.models.map((model) => (model.id === ROCKET_SOLDIER ? { ...model, animations: { idle: 'idle' } } : model)),
      ),
      message: `unit models: model "${ROCKET_SOLDIER}" for "infantry_rocket" names no clip for walk, fire in the manifest; a soldier needs idle, walk, fire`,
    },
  ];
  for (const { url, message } of cases) {
    requested.length = 0;
    await assert.rejects(loadUnitModels(ctx, url, MATCH_UNIT_TYPES), { message });
    assert.deepEqual(requested, [url], 'only the manifest was downloaded');
  }
  assert.equal(ctx.scene.meshes.length, 0);
});

test('loadUnitModels rejects when a model fails to load, and disposes the models that loaded', async () => {
  const ctx = context();
  servedJson.set('/assets/broken-pickup.json', {
    models: manifestJson.models.map((model) => (model.id === PICKUP ? { ...model, file: 'models/pickup-zsky/missing.glb' } : model)),
  });
  await assert.rejects(loadUnitModels(ctx, '/assets/broken-pickup.json', MATCH_UNIT_TYPES), {
    message: `unit models: ${PICKUP}: /assets/models/pickup-zsky/missing.glb: HTTP 404`,
  });
  assert.deepEqual(ALL_MODELS.flatMap((modelId) => sceneObjectsOf(ctx, modelId)), [], 'the models that loaded were disposed');
});

test('without models, createVehicles makes the built-in meshes it always made', () => {
  const ctx = context();
  const vehicles = createVehicles(ctx, feedOf([]));
  const names = ['scout', 'tank', 'harvester'].flatMap((kind) => ['hull-team', 'hull-neutral', 'turret-team', 'turret-neutral'].map((part) => `${kind}-${part}`));
  assert.deepEqual(ctx.scene.meshes.map((mesh) => mesh.name), names);
  assert.deepEqual(ctx.scene.materials.map((material) => material.name), ['vehicle-material']);
  vehicles.dispose();
  assert.deepEqual([ctx.scene.meshes.length, ctx.scene.materials.length], [0, 0]);
});

test('a kind with a model is drawn by a batch of the model, placed and coloured per unit; the others keep their shapes', async () => {
  const ctx = context();
  const models = await loadUnitModels(ctx, MANIFEST_URL, MATCH_UNIT_TYPES);
  const scout: Unit = { kind: KIND_VEHICLE_SCOUT, owner: 1, x: 40, z: 60, facing: 0.7, aim: 2.1 };
  const tank: Unit = { kind: KIND_VEHICLE_TANK, owner: 0, x: 80, z: 30, facing: -1.2, aim: 0.4 };
  const harvesters: Unit[] = [
    { kind: KIND_VEHICLE_HARVESTER, owner: 0, x: 100, z: 100, facing: 3, aim: 3 },
    { kind: KIND_VEHICLE_HARVESTER, owner: 1, x: 20, z: 200, facing: 1.5, aim: 1.5 },
  ];
  const feed = feedOf([harvesters[0], scout, tank, harvesters[1]]);
  // The tank is left out of the models here, so that one kind keeps its built-in shape.
  const vehicles = createVehicles(ctx, feed, new Map([...models.vehicles].filter(([kind]) => kind !== KIND_VEHICLE_TANK)));

  // The model kinds have no built-in meshes; the tank keeps its four.
  const shapeNames = ctx.scene.meshes.map((mesh) => mesh.name).filter((name) => !name.includes(JEEP) && !name.includes(PICKUP));
  assert.deepEqual(shapeNames, ['tank-hull-team', 'tank-hull-neutral', 'tank-turret-team', 'tank-turret-neutral']);
  // One mesh per group of a model, named after the feed kind, the model, the part and the group.
  const jeepGroups = (models.vehicles.get(KIND_VEHICLE_SCOUT) as LoadedModel).prepared.groups;
  const pickupGroups = (models.vehicles.get(KIND_VEHICLE_HARVESTER) as LoadedModel).prepared.groups;
  const jeepMeshes = modelMeshes(ctx, JEEP);
  const pickupMeshes = modelMeshes(ctx, PICKUP);
  assert.deepEqual(jeepMeshes.map((mesh) => mesh.name), jeepGroups.map((_, index) => `scout-${JEEP}/body/${index}`));
  assert.deepEqual(pickupMeshes.map((mesh) => mesh.name), pickupGroups.map((_, index) => `harvester-${PICKUP}/body/${index}`));
  // Each of the two models has one painted group (the body) and one group that keeps its colours.
  assert.deepEqual(jeepGroups.map((group) => group.team).sort(), ['none', 'paint']);
  assert.deepEqual(pickupGroups.map((group) => group.team).sort(), ['none', 'paint']);

  vehicles.update(feed, 1, 16);
  for (const mesh of jeepMeshes) {
    assert.equal(mesh.thinInstanceCount, 1, mesh.name);
    assert.deepEqual(copyMatrix(mesh, 0), expectedHull(scout), mesh.name);
  }
  for (const mesh of pickupMeshes) {
    assert.equal(mesh.thinInstanceCount, 2, mesh.name);
    assert.deepEqual([copyMatrix(mesh, 0), copyMatrix(mesh, 1)], harvesters.map(expectedHull), mesh.name);
  }
  // Only a painted group reads Babylon's instance colour, which multiplies.
  const drawn = [
    { meshes: jeepMeshes, groups: jeepGroups, owners: [scout.owner] },
    { meshes: pickupMeshes, groups: pickupGroups, owners: harvesters.map((harvester) => harvester.owner) },
  ];
  for (const { meshes, groups, owners } of drawn) {
    assert.deepEqual(meshes.map((mesh) => mesh.isVerticesDataPresent('instanceColor')), groups.map((group) => group.team === 'paint'));
    const painted = meshes[groups.findIndex((group) => group.team === 'paint')];
    assert.deepEqual(instanceData(painted, 'instanceColor').slice(0, owners.length * COLOR_STRIDE), owners.flatMap(teamColor), painted.name);
  }
  assert.equal(meshNamed(ctx, 'tank-hull-team').thinInstanceCount, 1);

  // Units leave: the batches hide their meshes.
  feed.count = 0;
  vehicles.update(feed, 1, 16);
  for (const mesh of [...jeepMeshes, ...pickupMeshes]) assert.deepEqual([mesh.thinInstanceCount, mesh.isVisible], [0, false]);

  // createVehicles does not own the models: its dispose leaves their materials.
  vehicles.dispose();
  assert.equal(ctx.scene.meshes.length, 0);
  assert.ok(ctx.scene.materials.some((material) => material.name.startsWith(`${JEEP}/`)));
  models.dispose();
  assert.deepEqual(ALL_MODELS.flatMap((modelId) => sceneObjectsOf(ctx, modelId)), []);
});

test('a tinted model gets its army colour through the tint attribute', async () => {
  const ctx = context();
  const entry = manifest.models.find((model) => model.id === HUMVEE);
  if (entry === undefined) throw new Error(`the manifest has no ${HUMVEE}`);
  if (entry.teamColor.mode !== 'tint') assert.fail(`the manifest gives ${HUMVEE} the team colour mode "${entry.teamColor.mode}", not "tint"`);
  const model = await loadModel(ctx, MANIFEST_URL, entry);
  const scout: Unit = { kind: KIND_VEHICLE_SCOUT, owner: 1, x: 40, z: 60, facing: 0.7, aim: 2.1 };
  const feed = feedOf([scout]);
  const vehicles = createVehicles(ctx, feed, new Map([[KIND_VEHICLE_SCOUT, model]]));
  vehicles.update(feed, 1, 16);

  const meshes = modelMeshes(ctx, HUMVEE);
  assert.deepEqual(meshes.map((mesh) => mesh.name), [`scout-${HUMVEE}/body/0`]);
  const [humvee] = meshes;
  assert.equal(humvee.thinInstanceCount, 1);
  assert.deepEqual(copyMatrix(humvee, 0), expectedHull(scout));
  assert.deepEqual(instanceData(humvee, 'teamTint').slice(0, COLOR_STRIDE), teamColor(scout.owner));

  vehicles.dispose();
  model.dispose();
  assert.deepEqual(sceneObjectsOf(ctx, HUMVEE), []);
});

test("a model with a turret part: its turret meshes turn to the aim around that part's pivot", async () => {
  const ctx = context();
  const entry = manifest.models.find((model) => model.id === 'demo-tank');
  if (entry === undefined) throw new Error('the manifest has no demo-tank');
  const model = await loadModel(ctx, MANIFEST_URL, entry);
  const { parts, groups } = model.prepared;
  assert.equal(parts.length, 2, 'demo-tank has a body and a turret');
  const tank: Unit = { kind: KIND_VEHICLE_TANK, owner: 1, x: 70, z: 50, facing: -0.6, aim: 1.9 };
  const feed = feedOf([tank]);
  const vehicles = createVehicles(ctx, feed, new Map([[KIND_VEHICLE_TANK, model]]));
  vehicles.update(feed, 1, 16);

  const hull = new Float32Array(MATRIX_STRIDE);
  const turret = new Float32Array(MATRIX_STRIDE);
  const [x, z, facing, aim] = [tank.x, tank.z, tank.facing, tank.aim].map(Math.fround);
  writeVehicleMatrices(heightAt, hull, turret, parts[1].pivot, 0, x, z, facing, aim);
  assert.notDeepEqual(Array.from(turret), Array.from(hull));
  const meshes = modelMeshes(ctx, 'demo-tank');
  assert.equal(meshes.length, groups.length);
  for (const [index, mesh] of meshes.entries()) {
    assert.equal(mesh.thinInstanceCount, 1, mesh.name);
    assert.deepEqual(copyMatrix(mesh, 0), Array.from(groups[index].part === 1 ? turret : hull), mesh.name);
  }
  assert.ok(meshes.some((mesh, index) => groups[index].part === 1), 'some meshes belong to the turret');

  vehicles.dispose();
  model.dispose();
});

test("the match's tank model draws the tank: its hull and its turret part, turned to the aim around the part's pivot", async () => {
  const ctx = context();
  const models = await loadUnitModels(ctx, MANIFEST_URL, MATCH_UNIT_TYPES);
  const model = models.vehicles.get(KIND_VEHICLE_TANK) as LoadedModel;
  const { parts, groups } = model.prepared;
  assert.deepEqual(parts.map((part) => part.name), ['body', 'Turret']);
  const tank: Unit = { kind: KIND_VEHICLE_TANK, owner: 0, x: 90, z: 40, facing: 2.2, aim: -0.3 };
  const feed = feedOf([tank]);
  const vehicles = createVehicles(ctx, feed, models.vehicles);
  vehicles.update(feed, 1, 16);

  const hull = new Float32Array(MATRIX_STRIDE);
  const turret = new Float32Array(MATRIX_STRIDE);
  const [x, z, facing, aim] = [tank.x, tank.z, tank.facing, tank.aim].map(Math.fround);
  writeVehicleMatrices(heightAt, hull, turret, parts[1].pivot, 0, x, z, facing, aim);
  const meshes = modelMeshes(ctx, TANK);
  assert.deepEqual(meshes.map((mesh) => mesh.name), groups.map((group, index) => `tank-${TANK}/${parts[group.part].name}/${index}`));
  assert.ok(groups.some((group) => group.part === 1), 'some meshes belong to the turret');
  for (const [index, mesh] of meshes.entries()) {
    assert.equal(mesh.thinInstanceCount, 1, mesh.name);
    assert.deepEqual(copyMatrix(mesh, 0), Array.from(groups[index].part === 1 ? turret : hull), mesh.name);
  }
  vehicles.dispose();
  models.dispose();
});

test('createVehicles rejects a model for a kind it does not draw, a model that is not a vehicle, and more than two parts', async () => {
  const ctx = context();
  const models = await loadUnitModels(ctx, MANIFEST_URL, MATCH_UNIT_TYPES);
  const jeep = models.vehicles.get(KIND_VEHICLE_SCOUT) as LoadedModel;
  const withPrepared = (changes: Partial<LoadedModel['prepared']>): LoadedModel => ({ ...jeep, prepared: { ...jeep.prepared, ...changes } });
  const attempt = (kind: number, model: LoadedModel): void => {
    createVehicles(ctx, feedOf([]), new Map([[kind, model]]));
  };
  assert.throws(() => attempt(KIND_INFANTRY_RIFLE, jeep), {
    message: `createVehicles: model "${JEEP}" is given for feed kind ${KIND_INFANTRY_RIFLE}, which vehicles.ts does not draw (kinds ${VEHICLE_KINDS.join(', ')})`,
  });
  assert.throws(() => attempt(KIND_VEHICLE_SCOUT, withPrepared({ kind: 'infantry' })), {
    message: `createVehicles: model "${JEEP}" has kind "infantry", not "vehicle"`,
  });
  const pivot: [number, number, number] = [0, 0, 0];
  const threeParts = withPrepared({ parts: [{ name: 'body', pivot }, { name: 'turret', pivot }, { name: 'gun', pivot }] });
  assert.throws(() => attempt(KIND_VEHICLE_SCOUT, threeParts), {
    message: `createVehicles: model "${JEEP}" has 3 parts (body, turret, gun); a vehicle has a body and at most one turret`,
  });
  // The checks run before any mesh is made.
  assert.deepEqual(ctx.scene.meshes.map((mesh) => mesh.name), []);
  models.dispose();
});
