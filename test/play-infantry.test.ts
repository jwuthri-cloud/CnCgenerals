// Infantry drawn by models in the match (docs/spike/asset-spec.md, sections 12.7 and 12.9) on Babylon.js's NullEngine:
// createInfantry draws a kind by a model batch or by the built-in soldier. The models are the real files of
// public/assets, served through a stubbed fetch and loaded by loadModel, the code the match page uses. What the soldiers
// look like is checked in the browser on the match page.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { NullEngine } from '@babylonjs/core/Engines/nullEngine.js';
import { Scene } from '@babylonjs/core/scene.js';
import { ArcRotateCamera } from '@babylonjs/core/Cameras/arcRotateCamera.js';
import { Vector3 } from '@babylonjs/core/Maths/math.vector.js';
import type { Mesh } from '@babylonjs/core/Meshes/mesh.js';
import {
  KIND_INFANTRY_RIFLE,
  KIND_INFANTRY_ROCKET,
  KIND_VEHICLE_SCOUT,
  UNIT_STATE_ATTACKING,
  UNIT_STATE_IDLE,
  UNIT_STATE_MOVING,
  type RenderContext,
  type UnitFeed,
} from '../src/render/types.ts';
import { parseManifest, type ManifestModel } from '../src/render/assets/manifest.ts';
import { loadModel, type LoadedModel } from '../src/render/assets/model.ts';
import { COLOR_KIND, COLOR_STRIDE, createInstanceBuffer, slotPhase, writeTeamColor } from '../src/render/units/instancing.ts';
import { CLIP_SETTINGS_KIND, CLIP_SETTINGS_STRIDE, clipCycleSeconds, type ClipFrames } from '../src/render/units/baked-clips.ts';
import { CLIP_FIRE, CLIP_FRAME_RATE, CLIP_IDLE, CLIP_WALK } from '../src/render/units/soldier-model.ts';
import { INFANTRY_KINDS, createInfantry, type InfantryModels } from '../src/render/units/infantry.ts';

const PUBLIC = join(import.meta.dirname, '..', 'public');
const MANIFEST_URL = '/assets/models.json';
const PAGE_URL = 'http://localhost/play.html';
const RIFLEMAN = 'soldier-rifle-jtoastie';
const ROCKET_SOLDIER = 'soldier-rocket-jtoastie';
const CAPACITY = 8;
/** The built-in soldier is drawn at this scale (infantry.ts). */
const SOLDIER_SCALE = 1.35;
const BUILT_IN_MESHES = ['rifleman-team', 'rifleman-neutral', 'rocket-soldier-team', 'rocket-soldier-neutral'];

const manifest = parseManifest(JSON.parse(readFileSync(join(PUBLIC, 'assets', 'models.json'), 'utf8')));

function entryOf(id: string): ManifestModel {
  const entry = manifest.models.find((model) => model.id === id);
  if (entry === undefined) throw new Error(`the manifest has no ${id}`);
  return entry;
}

const realFetch = globalThis.fetch;
before(() => {
  Object.defineProperty(globalThis, 'location', { value: { href: PAGE_URL }, configurable: true });
  globalThis.fetch = (async (input: string | URL | Request) => {
    const path = decodeURIComponent(new URL(input instanceof Request ? input.url : String(input), PAGE_URL).pathname);
    return new Response(readFileSync(join(PUBLIC, path)));
  }) as typeof fetch;
});
after(() => {
  globalThis.fetch = realFetch;
  Reflect.deleteProperty(globalThis, 'location');
});

/** A sloped map, so that every soldier stands at its own height. */
const heightAt = (x: number, z: number): number => 0.05 * x - 0.03 * z;

function context(): RenderContext {
  const engine = new NullEngine();
  const scene = new Scene(engine);
  const camera = new ArcRotateCamera('camera', 0, 1, 40, new Vector3(64, 0, 64), scene);
  return { engine, scene, camera, sun: null as never, shadows: null, options: null as never, heightAt };
}

type Unit = { kind: number; owner: number; state: number; x: number; z: number; facing: number; aim: number };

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
    feed.state[i] = unit.state;
    feed.prevX[i] = feed.x[i] = unit.x;
    feed.prevZ[i] = feed.z[i] = unit.z;
    feed.facing[i] = unit.facing;
    feed.aim[i] = unit.aim;
  });
  return feed;
}

/** The meshes whose names start with `prefix`, in scene order. */
function meshesNamed(ctx: RenderContext, prefix: string): Mesh[] {
  return ctx.scene.meshes.filter((mesh) => mesh.name.startsWith(prefix)) as Mesh[];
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

/** The RGBA that writeTeamColor gives an owner. */
function teamColor(owner: number): number[] {
  const colors = createInstanceBuffer(COLOR_KIND, 1, COLOR_STRIDE);
  writeTeamColor(colors, 0, owner);
  return Array.from(colors.data);
}

/** Upright matrix of section 12.7: scale, the yaw (the aim while attacking, else the facing), on the ground. */
function expectedMatrix(unit: Unit, scale: number): number[] {
  const [x, z, facing, aim] = [unit.x, unit.z, unit.facing, unit.aim].map(Math.fround);
  const yaw = unit.state === UNIT_STATE_ATTACKING ? aim : facing;
  const cos = scale * Math.cos(yaw);
  const sin = scale * Math.sin(yaw);
  return [cos, 0, sin, 0, 0, scale, 0, 0, -sin, 0, cos, 0, x, heightAt(x, z), z, 1].map(Math.fround);
}

/** Clip settings of section 12.6: first frame, last frame, phase x (frames - 1), frames per second. */
function expectedSettings(clip: ClipFrames, row: number, fps: number): number[] {
  return [clip.start, clip.start + clip.frames - 1, slotPhase(row) * (clip.frames - 1), fps].map(Math.fround);
}

function animationOf(model: LoadedModel): NonNullable<LoadedModel['animation']> {
  if (model.animation === null) throw new Error(`${model.prepared.id} is not animated`);
  return model.animation;
}

function clipNamed(model: LoadedModel, name: string): ClipFrames {
  const clip = animationOf(model).clips.find((candidate) => candidate.name === name);
  if (clip === undefined) throw new Error(`${model.prepared.id} has no clip ${name}`);
  return clip;
}

const UNITS: readonly Unit[] = [
  { kind: KIND_INFANTRY_RIFLE, owner: 0, state: UNIT_STATE_IDLE, x: 40, z: 60, facing: 0.7, aim: 2.1 },
  { kind: KIND_INFANTRY_ROCKET, owner: 1, state: UNIT_STATE_MOVING, x: 50, z: 20, facing: -1.1, aim: 0.3 },
  { kind: KIND_INFANTRY_RIFLE, owner: 1, state: UNIT_STATE_MOVING, x: 80, z: 30, facing: -1.2, aim: 0.4 },
  { kind: KIND_INFANTRY_RIFLE, owner: 0, state: UNIT_STATE_ATTACKING, x: 100, z: 100, facing: 3, aim: 1.5 },
];
const CLIP_OF_STATE = ['idle', 'walk', 'fire'];
const BUILT_IN_CLIP_OF_STATE = [CLIP_IDLE, CLIP_WALK, CLIP_FIRE];

test('INFANTRY_KINDS are the rifle and rocket kinds', () => {
  assert.deepEqual(INFANTRY_KINDS, [KIND_INFANTRY_RIFLE, KIND_INFANTRY_ROCKET]);
});

test('without models, createInfantry makes the built-in meshes it always made and draws the built-in soldier', async () => {
  const ctx = context();
  const feed = feedOf(UNITS);
  const infantry = await createInfantry(ctx, feed);
  assert.deepEqual(ctx.scene.meshes.map((mesh) => mesh.name), BUILT_IN_MESHES);
  assert.deepEqual(ctx.scene.materials.map((material) => material.name), ['infantry-material']);
  assert.deepEqual(ctx.scene.skeletons.map((skeleton) => skeleton.name), ['soldier']);
  assert.equal(ctx.scene.textures.length, 1, 'the baked clips');

  infantry.update(feed, 1, 16);
  const riflemen = UNITS.map((unit, row) => ({ unit, row })).filter(({ unit }) => unit.kind === KIND_INFANTRY_RIFLE);
  for (const name of ['rifleman-team', 'rifleman-neutral']) {
    const mesh = meshesNamed(ctx, name)[0];
    assert.equal(mesh.thinInstanceCount, riflemen.length, name);
    riflemen.forEach(({ unit, row }, slot) => {
      assert.deepEqual(copyMatrix(mesh, slot), expectedMatrix(unit, SOLDIER_SCALE), `${name} copy ${slot}`);
      assert.deepEqual(
        instanceData(mesh, CLIP_SETTINGS_KIND).slice(slot * CLIP_SETTINGS_STRIDE, (slot + 1) * CLIP_SETTINGS_STRIDE),
        expectedSettings(BUILT_IN_CLIP_OF_STATE[unit.state], row, CLIP_FRAME_RATE),
        `${name} copy ${slot}`,
      );
    });
  }
  assert.deepEqual(instanceData(meshesNamed(ctx, 'rifleman-team')[0], 'instanceColor').slice(0, 3 * COLOR_STRIDE), riflemen.flatMap(({ unit }) => teamColor(unit.owner)));
  assert.equal(meshesNamed(ctx, 'rocket-soldier-team')[0].thinInstanceCount, 1);

  infantry.dispose();
  assert.deepEqual([ctx.scene.meshes.length, ctx.scene.materials.length, ctx.scene.skeletons.length, ctx.scene.textures.length], [0, 0, 0, 0]);
});

test('a kind with a model draws one copy per soldier with its matrix, clip settings and colour; the other kind keeps the built-in soldier', async () => {
  const ctx = context();
  const rifleman = await loadModel(ctx, MANIFEST_URL, entryOf(RIFLEMAN));
  const animation = animationOf(rifleman);
  const manager = (): number => {
    const mesh = meshesNamed(ctx, `rifleman-${RIFLEMAN}/`)[0];
    if (mesh.bakedVertexAnimationManager === null) throw new Error(`${mesh.name} has no manager`);
    return mesh.bakedVertexAnimationManager.time;
  };
  const feed = feedOf(UNITS);
  const infantry = await createInfantry(ctx, feed, new Map([[KIND_INFANTRY_RIFLE, rifleman]]));

  // The rifle kind has no built-in meshes; the rocket kind keeps its two.
  assert.deepEqual(ctx.scene.meshes.map((mesh) => mesh.name).filter((name) => !name.includes(RIFLEMAN)), ['rocket-soldier-team', 'rocket-soldier-neutral']);
  const meshes = meshesNamed(ctx, `rifleman-${RIFLEMAN}/`);
  assert.deepEqual(meshes.map((mesh) => mesh.name), rifleman.prepared.groups.map((_, index) => `rifleman-${RIFLEMAN}/body/${index}`));

  const period = clipCycleSeconds(animation.clips, animation.fps);
  assert.equal(manager(), period);
  infantry.update(feed, 1, 16);
  assert.equal(manager(), period + 0.016, 'the part moves the model time once per frame');
  const riflemen = UNITS.map((unit, row) => ({ unit, row })).filter(({ unit }) => unit.kind === KIND_INFANTRY_RIFLE);
  for (const mesh of meshes) {
    assert.equal(mesh.thinInstanceCount, riflemen.length, mesh.name);
    riflemen.forEach(({ unit, row }, slot) => {
      // Scale 1: the model has its size from the manifest.
      assert.deepEqual(copyMatrix(mesh, slot), expectedMatrix(unit, 1), `${mesh.name} copy ${slot}`);
      assert.deepEqual(
        instanceData(mesh, CLIP_SETTINGS_KIND).slice(slot * CLIP_SETTINGS_STRIDE, (slot + 1) * CLIP_SETTINGS_STRIDE),
        expectedSettings(clipNamed(rifleman, CLIP_OF_STATE[unit.state]), row, animation.fps),
        `${mesh.name} copy ${slot}`,
      );
    });
  }
  // The painted group (Jacket and Pants) reads the owner's colour; the other group reads none.
  const teams = rifleman.prepared.groups.map((group) => group.team);
  assert.deepEqual(teams, ['paint', 'none']);
  assert.deepEqual(instanceData(meshes[0], 'instanceColor').slice(0, riflemen.length * COLOR_STRIDE), riflemen.flatMap(({ unit }) => teamColor(unit.owner)));
  assert.equal(meshes[1].isVerticesDataPresent('instanceColor'), false);
  assert.equal(meshesNamed(ctx, 'rocket-soldier-team')[0].thinInstanceCount, 1);

  // Soldiers leave: the batch hides its meshes.
  feed.count = 0;
  infantry.update(feed, 1, 16);
  for (const mesh of meshes) assert.deepEqual([mesh.thinInstanceCount, mesh.isVisible], [0, false], mesh.name);

  // createInfantry does not own the models: its dispose leaves their materials, skeleton and baked clips.
  infantry.dispose();
  assert.equal(ctx.scene.meshes.length, 0);
  assert.deepEqual(ctx.scene.skeletons.map((skeleton) => skeleton.name), [`${RIFLEMAN}/skeleton`]);
  assert.ok(ctx.scene.textures.some((texture) => texture.name === `${RIFLEMAN}/clips`));
  rifleman.dispose();
  assert.deepEqual([ctx.scene.materials.length, ctx.scene.skeletons.length, ctx.scene.textures.length], [0, 0, 0]);
});

test('with a model for every kind, the built-in skeleton, baked texture and material are not made', async () => {
  const ctx = context();
  const models: InfantryModels = new Map([
    [KIND_INFANTRY_RIFLE, await loadModel(ctx, MANIFEST_URL, entryOf(RIFLEMAN))],
    [KIND_INFANTRY_ROCKET, await loadModel(ctx, MANIFEST_URL, entryOf(ROCKET_SOLDIER))],
  ]);
  const existing = { materials: ctx.scene.materials.length, skeletons: ctx.scene.skeletons.length, textures: ctx.scene.textures.length };
  const feed = feedOf(UNITS);
  const infantry = await createInfantry(ctx, feed, models);
  assert.deepEqual({ materials: ctx.scene.materials.length, skeletons: ctx.scene.skeletons.length, textures: ctx.scene.textures.length }, existing);
  assert.deepEqual(ctx.scene.meshes.filter((mesh) => BUILT_IN_MESHES.includes(mesh.name)), []);
  infantry.update(feed, 1, 16);
  const rocketMeshes = meshesNamed(ctx, `rocket-soldier-${ROCKET_SOLDIER}/`);
  assert.ok(rocketMeshes.length > 0);
  for (const mesh of rocketMeshes) assert.equal(mesh.thinInstanceCount, 1, mesh.name);
  infantry.dispose();
  for (const model of models.values()) model.dispose();
});

test('a model given for both kinds moves its time once per frame', async () => {
  const ctx = context();
  const rifleman = await loadModel(ctx, MANIFEST_URL, entryOf(RIFLEMAN));
  const feed = feedOf(UNITS);
  const infantry = await createInfantry(ctx, feed, new Map(INFANTRY_KINDS.map((kind) => [kind, rifleman])));
  const manager = meshesNamed(ctx, `rifleman-${RIFLEMAN}/`)[0].bakedVertexAnimationManager;
  if (manager === null) throw new Error('no manager');
  const start = manager.time;
  infantry.update(feed, 1, 100);
  assert.equal(manager.time, start + 0.1);
  infantry.dispose();
  rifleman.dispose();
});

test('createInfantry rejects a model that cannot draw its kind, before it makes any mesh', async () => {
  const ctx = context();
  const rifleman = await loadModel(ctx, MANIFEST_URL, entryOf(RIFLEMAN));
  const animation = animationOf(rifleman);
  const changed = (changes: Partial<LoadedModel>): LoadedModel => ({ ...rifleman, ...changes });
  const withPrepared = (changes: Partial<LoadedModel['prepared']>): LoadedModel => changed({ prepared: { ...rifleman.prepared, ...changes } });
  const attempt = async (kind: number, model: LoadedModel): Promise<void> => {
    await createInfantry(ctx, feedOf([]), new Map([[kind, model]]));
  };
  await assert.rejects(attempt(KIND_VEHICLE_SCOUT, rifleman), {
    message: `createInfantry: model "${RIFLEMAN}" is given for feed kind ${KIND_VEHICLE_SCOUT}, which infantry.ts does not draw (kinds ${INFANTRY_KINDS.join(', ')})`,
  });
  await assert.rejects(attempt(KIND_INFANTRY_RIFLE, withPrepared({ kind: 'vehicle' })), {
    message: `createInfantry: model "${RIFLEMAN}" has kind "vehicle", not "infantry"`,
  });
  await assert.rejects(attempt(KIND_INFANTRY_RIFLE, changed({ animation: null })), {
    message: `createInfantry: model "${RIFLEMAN}" has no skin; an infantry model must be animated`,
  });
  const idleOnly = changed({ animation: { ...animation, clips: animation.clips.filter((clip) => clip.name === 'idle') } });
  await assert.rejects(attempt(KIND_INFANTRY_RIFLE, idleOnly), {
    message: `createInfantry: model "${RIFLEMAN}" lacks the clips walk, fire (it has idle); a soldier needs idle, walk, fire`,
  });
  const pivot: [number, number, number] = [0, 0, 0];
  await assert.rejects(attempt(KIND_INFANTRY_RIFLE, withPrepared({ parts: [{ name: 'body', pivot }, { name: 'Turret', pivot }] })), {
    message: `createInfantry: model "${RIFLEMAN}" has 2 parts (body, Turret); an infantry model has one`,
  });
  // The demo soldier of the manifest names only an idle clip.
  const demo = await loadModel(ctx, MANIFEST_URL, entryOf('demo-soldier'));
  await assert.rejects(attempt(KIND_INFANTRY_ROCKET, demo), {
    message: 'createInfantry: model "demo-soldier" lacks the clips walk, fire (it has idle); a soldier needs idle, walk, fire',
  });
  assert.deepEqual(ctx.scene.meshes.map((mesh) => mesh.name), [], 'the checks run before any mesh is made');
  assert.deepEqual(ctx.scene.skeletons.map((skeleton) => skeleton.name), [`${RIFLEMAN}/skeleton`, 'demo-soldier/skeleton'], 'no built-in skeleton either');
  rifleman.dispose();
  demo.dispose();
});
