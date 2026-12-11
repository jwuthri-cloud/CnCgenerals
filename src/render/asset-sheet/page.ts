// Asset sheet page (docs/spike/asset-spec.md, sections 7, 10.6, 11.5 and 12.8): every model of the manifest, three times
// in the army colours, in the game's light, shadows and post-processing, each with its licence data from the ledger. The
// copies are drawn by a model batch and placed by writeVehicleMatrices, as in the match, so the sheet shows what the
// match shows. The copies of an animated model play its clips: copy i plays clip i mod (number of clips). Query:
// ?model=<id> shows one model large.
//
// The models of the shortlist (docs/assets/asset-shortlist.md, section 4) carry their look in their label: the
// developer compares Look A and Look B on this page (asset-spec section 14.3).
//
// Rows and labels: layout.ts says where each row stands. The models are loaded first, because the room between two
// rows depends on their sizes.
import { CreateGround } from '@babylonjs/core/Meshes/Builders/groundBuilder.js';
import { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial.js';
import { RawTexture } from '@babylonjs/core/Materials/Textures/rawTexture.js';
import { Texture } from '@babylonjs/core/Materials/Textures/texture.js';
import { Color3 } from '@babylonjs/core/Maths/math.color.js';
import { Matrix, Vector3 } from '@babylonjs/core/Maths/math.vector.js';
import { readOptions } from '../options.ts';
import { createRenderContext } from '../scene.ts';
import { MAP_SIZE } from '../types.ts';
import type { RenderContext } from '../types.ts';
import { ARMY_COLORS } from '../assets/army-colors.ts';
import { LABEL_MARGIN, computeLayout, type RowSize, type SheetLayout } from './layout.ts';
import { loadLedger, loadManifest, modelScale } from '../assets/manifest.ts';
import type { Ledger, ManifestModel } from '../assets/manifest.ts';
import { loadModel } from '../assets/model.ts';
import type { LoadedModel } from '../assets/model.ts';
import type { PreparedModel, PreparedSkin } from '../assets/prepare.ts';
import type { ModelBatch } from '../assets/batch.ts';
import type { MapBounds } from '../units/instancing.ts';
import { writeClipSettings } from '../units/baked-clips.ts';
import { writeVehicleMatrices } from '../units/vehicle-matrices.ts';
import { errorMessage, postReport, setStatus } from '../../web/page-ui.ts';

const MANIFEST_URL = '/assets/models.json';
const LEDGER_URL = '/assets/ledger.json';
const REPORT_NAME = 'asset-sheet';

/** Centre of the sheet: the map centre, where the shadow and camera set-up of the game is tuned. */
const CENTER_X = MAP_SIZE / 2;
const CENTER_Z = MAP_SIZE / 2;
/** Ground beyond the sheet, in tiles: enough to fill the top of a tall window at the game's angle. */
const GROUND_MARGIN = 60;
/**
 * Every copy turns its front 30 degrees from +X (the game's facing 0) towards the camera, which looks along +Z:
 * front and side both show. Facing angles grow from +X towards +Z, away from the camera, so the angle is negative.
 */
const SHOW_FACING = -Math.PI / 6;
/** Turrets turn slowly so that a wrong pivot shows as a wobble. Radians per second. */
const TURRET_SPEED = 0.5;
/** The sheet's ground is flat. */
const flatGround = (): number => 0;
/** writeVehicleMatrices needs a pivot also for a model without a turret, where it is not used. */
const NO_PIVOT = [0, 0, 0] as const;
/** Room above the tallest model and around the sheet in the copies' bounding box, in tiles. */
const BOUNDS_MARGIN = 2;
/** Every copy of an animated model starts its clip at the clip's first frame. */
const CLIP_PHASE = 0;
const MATRIX_FLOATS = 16;
/** Joints and weights per vertex of an animated model's groups. */
const INFLUENCES = 4;

// Camera: the game's angle from scene.ts; drag orbits, the wheel zooms.
const MIN_RADIUS = 3;
const MAX_RADIUS = 160;
const MIN_BETA = 0.1;
/** Stops just above the horizon, so the camera never goes under the ground. */
const MAX_BETA = 1.45;
const WHEEL_ZOOM_SHARE = 0.01;
/** Free space around the sheet in the first view, as a share of the camera distance that just fits it. */
const VIEW_MARGIN = 1.15;
const MIN_START_RADIUS = 6;

// Ground: one texture repeated per tile, grass with a faint line on two edges, so model sizes can be read in tiles.
// The grass colours are those of the terrain bands in src/render/terrain.ts (sRGB).
const GROUND_TEXTURE_SIZE = 16;

/** The look of each shortlisted model, shown before its title; not data of the game, so it lives here. */
const SHORTLIST_GROUPS: ReadonlyMap<string, string> = new Map([
  ['abrams-gsr19891', 'Look A'],
  ['bradley-gsr19891', 'Look A'],
  ['t72-vitlabs', 'Look A'],
  ['m1-abrams-galuppo', 'Look B'],
  ['t80b-galuppo', 'Look B'],
  ['lazar3-polyte', 'Look B'],
  ['humvee-madtrollstudio', 'Look B'],
  ['m939-truck-jtoastie', 'Look B'],
  ['soldier-rifle-oliveira', 'A and B'],
  ['soldier-rocket-oliveira', 'A and B'],
  ['factory-kifir', 'A and B'],
]);
const GRASS = [0.4, 0.55, 0.25] as const;
const TILE_LINE = [0.34, 0.47, 0.21] as const;

/** One model of the sheet: what was loaded, or why it failed. */
type SheetRow = {
  entry: ManifestModel;
  title: string;
  author: string;
  licence: string;
  model: LoadedModel | null;
  error: string | null;
};

/** What the page reports (window.__assetSheet and POST /report?name=asset-sheet). */
type SheetReport = {
  id: string;
  triangles: number | null;
  materials: number | null;
  images: number | null;
  parts: string[];
  warnings: string[];
  error: string | null;
};

declare global {
  interface Window {
    __assetSheet?: SheetReport[];
  }
}

function requireElement<T extends HTMLElement>(id: string, type: new () => T): T {
  const element = document.getElementById(id);
  if (!(element instanceof type)) throw new Error(`page has no ${type.name} with id "${id}"`);
  return element;
}

/** The only query parameter is "model"; anything else is an error, as on the other pages. */
function readModelQuery(search: string): string | null {
  const params = new URLSearchParams(search);
  for (const key of params.keys()) {
    if (key !== 'model') throw new Error(`unknown query parameter "${key}" (allowed: model)`);
  }
  const models = params.getAll('model');
  if (models.length > 1) throw new Error('query parameter "model" is given more than once');
  return models[0] ?? null;
}

function pickModels(models: readonly ManifestModel[], wanted: string | null): ManifestModel[] {
  if (wanted === null) return [...models];
  const entry = models.find((model) => model.id === wanted);
  if (entry === undefined) throw new Error(`model "${wanted}" is not in the manifest (models: ${models.map((model) => model.id).join(', ')})`);
  return [entry];
}

async function loadRow(ctx: RenderContext, entry: ManifestModel, ledger: Ledger): Promise<SheetRow> {
  const licence = ledger.assets.find((asset) => asset.id === entry.id);
  if (licence === undefined) {
    // A model without a ledger entry is not shown: its licence is unknown.
    return { entry, title: entry.id, author: '', licence: '', model: null, error: 'no ledger entry: run node tools/check-assets.mjs' };
  }
  const row = { entry, title: licence.title, author: licence.author, licence: licence.licence };
  try {
    return { ...row, model: await loadModel(ctx, MANIFEST_URL, entry), error: null };
  } catch (error) {
    console.error(`${entry.id}:`, error);
    return { ...row, model: null, error: errorMessage(error) };
  }
}

/** What the layout needs of each row: the model's reach and height; zero for a model that failed to load. */
function rowSizes(rows: readonly SheetRow[]): RowSize[] {
  return rows.map(({ model }) => (model === null ? { reach: 0, height: 0 } : { reach: horizontalReach(model.prepared), height: model.prepared.size.height }));
}

/** The author's name for a label: a web address in brackets after the name is left out; the ledger has it. */
function authorName(author: string): string {
  return author.replace(/\s*\(https?:\/\/[^()\s]+\)$/, '');
}

/**
 * A box that holds every copy of the sheet, also with a turned turret: the batches' bounds, which the shadow
 * generator fits its depth range around. A copy's origin is its horizontal centre, so no point of it is farther
 * from the origin than its length or width.
 */
function sheetBounds(layout: SheetLayout, models: readonly LoadedModel[]): MapBounds {
  const reach = Math.max(0, ...models.map(({ prepared }) => Math.max(prepared.size.length, prepared.size.width))) + BOUNDS_MARGIN;
  const height = Math.max(0, ...models.map(({ prepared }) => prepared.size.height)) + BOUNDS_MARGIN;
  return {
    minimum: new Vector3(CENTER_X - layout.width / 2 - reach, -BOUNDS_MARGIN, CENTER_Z - layout.depth / 2 - reach),
    maximum: new Vector3(CENTER_X + layout.width / 2 + reach, height, CENTER_Z + layout.depth / 2 + reach),
  };
}

/**
 * The farthest any point of a model gets from its origin, horizontally, however it and its turret turn. The body's
 * vertices are relative to the model origin, a turret's to its pivot, which it turns around. An animated model's
 * vertices are in its bind pose: its reach is measured over every frame of its clips.
 */
function horizontalReach({ parts, groups, skin }: PreparedModel): number {
  if (skin !== null) return animatedReach(groups, skin);
  let reach = 0;
  for (const { part, positions } of groups) {
    const [pivotX, , pivotZ] = parts[part].pivot;
    let radius = 0;
    for (let i = 0; i < positions.length; i += 3) radius = Math.max(radius, Math.hypot(positions[i], positions[i + 2]));
    reach = Math.max(reach, Math.hypot(pivotX, pivotZ) + radius);
  }
  return reach;
}

/** The farthest any vertex gets from the origin, horizontally, in any frame: each vertex skinned as the shader does. */
function animatedReach(groups: PreparedModel['groups'], skin: PreparedSkin): number {
  const { matrices } = skin;
  const frameFloats = (skin.joints + 1) * MATRIX_FLOATS;
  let reachSquared = 0;
  for (const { positions, joints, weights } of groups) {
    if (joints === null || weights === null) throw new Error('asset sheet: a group of an animated model has no joints or weights');
    for (let frame = 0; frame < skin.frames; frame++) {
      for (let v = 0; v < positions.length / 3; v++) {
        const [px, py, pz] = [positions[v * 3], positions[v * 3 + 1], positions[v * 3 + 2]];
        let x = 0;
        let z = 0;
        for (let k = 0; k < INFLUENCES; k++) {
          const weight = weights[v * INFLUENCES + k];
          // Column-major: column c of the matrix starts at m + 4c.
          const m = frame * frameFloats + joints[v * INFLUENCES + k] * MATRIX_FLOATS;
          x += weight * (matrices[m] * px + matrices[m + 4] * py + matrices[m + 8] * pz + matrices[m + 12]);
          z += weight * (matrices[m + 2] * px + matrices[m + 6] * py + matrices[m + 10] * pz + matrices[m + 14]);
        }
        reachSquared = Math.max(reachSquared, x * x + z * z);
      }
    }
  }
  return Math.sqrt(reachSquared);
}

/** Copy `column` of row `row`; a column between two copies is a point between them. */
function copyPosition(layout: SheetLayout, row: number, column: number): Vector3 {
  const { x, z } = layout.rows[row];
  return new Vector3(CENTER_X + x + (column - (ARMY_COLORS.length - 1) / 2) * layout.spacing, 0, CENTER_Z + z);
}

function createGround(ctx: RenderContext, layout: SheetLayout): void {
  const size = Math.ceil(Math.max(layout.width, layout.depth) + 2 * GROUND_MARGIN);
  const ground = CreateGround('sheet-ground', { width: size, height: size }, ctx.scene);
  ground.position.set(CENTER_X, 0, CENTER_Z);
  ground.receiveShadows = true;

  const texture = RawTexture.CreateRGBATexture(tilePixels(), GROUND_TEXTURE_SIZE, GROUND_TEXTURE_SIZE, ctx.scene, true, false, Texture.TRILINEAR_SAMPLINGMODE);
  // The ground's texture coordinates run 0..1 over its whole size: repeat the texture once per tile.
  texture.uScale = size;
  texture.vScale = size;
  const material = new StandardMaterial('sheet-ground', ctx.scene);
  material.diffuseTexture = texture;
  material.specularColor = Color3.Black();
  ground.material = material;
}

function tilePixels(): Uint8Array {
  const pixels = new Uint8Array(GROUND_TEXTURE_SIZE * GROUND_TEXTURE_SIZE * 4);
  for (let row = 0; row < GROUND_TEXTURE_SIZE; row++) {
    for (let column = 0; column < GROUND_TEXTURE_SIZE; column++) {
      // One line on two edges: neighbouring tiles share it, so every tile edge is drawn once.
      const color = row === 0 || column === 0 ? TILE_LINE : GRASS;
      const p = (row * GROUND_TEXTURE_SIZE + column) * 4;
      pixels.set([Math.round(color[0] * 255), Math.round(color[1] * 255), Math.round(color[2] * 255), 255], p);
    }
  }
  return pixels;
}

/** The copies of one row: a batch with one copy per army, and where each copy stands. */
type RowCopies = {
  readonly batch: ModelBatch;
  /** Model-space origin of the turret part, or null for a model without one. */
  readonly turretPivot: readonly [number, number, number] | null;
  /** x and z of each copy, in the order of ARMY_COLORS. */
  readonly positions: readonly Vector3[];
};

/** One batch per model, one copy per army, coloured, set to its clip and placed once. */
function createCopies(model: LoadedModel, rowIndex: number, layout: SheetLayout, bounds: MapBounds): RowCopies {
  const { parts, id } = model.prepared;
  const batch = model.createBatch(`${id}/sheet`, ARMY_COLORS.length, bounds);
  ARMY_COLORS.forEach(({ color }, column) => batch.colors.data.set([color.r, color.g, color.b, 1], column * batch.colors.stride));
  batch.colors.changed = true;
  const { animation } = model;
  if (animation !== null) {
    const { clipSettings } = batch;
    if (clipSettings === null) throw new Error(`asset sheet: the batch of ${id} has no clip settings, though the model is animated`);
    const { clips, fps } = animation;
    ARMY_COLORS.forEach((_, column) => writeClipSettings(clipSettings, column, clips[column % clips.length], CLIP_PHASE, fps));
  }
  const copies = {
    batch,
    // prepareModel gives the body, then the turret when the manifest names one: never more than two parts.
    turretPivot: parts.length === 2 ? parts[1].pivot : null,
    positions: ARMY_COLORS.map((_, column) => copyPosition(layout, rowIndex, column)),
  };
  // The hulls never move: they are uploaded once, here; later frames upload only the turrets.
  batch.partMatrices[0].changed = true;
  placeCopies(copies, 0);
  return copies;
}

/**
 * Writes the matrices of every copy of a row, its turret turned `spin` radians from the hull's front, and shows them.
 * The hull matrices are written again but come out the same, so only the turret's are marked for upload. Runs every
 * frame for the models with a turret, so it allocates nothing.
 */
function placeCopies(copies: RowCopies, spin: number): void {
  const { batch, turretPivot, positions } = copies;
  const hull = batch.partMatrices[0];
  const turret = turretPivot === null ? null : batch.partMatrices[1];
  for (let slot = 0; slot < positions.length; slot++) {
    const { x, z } = positions[slot];
    writeVehicleMatrices(flatGround, hull.data, turret === null ? null : turret.data, turretPivot ?? NO_PIVOT, slot, x, z, SHOW_FACING, SHOW_FACING + spin);
  }
  if (turret !== null) turret.changed = true;
  batch.show(positions.length);
}

// ---------------------------------------------------------------------------------------------
// HTML labels and legend

type Label = { element: HTMLElement; anchor: Vector3 };

/**
 * Two lines: the shortlist group and the title, then the author's name, the licence and the triangle count; a failed
 * model's error replaces the second line.
 */
function createLabel(container: HTMLElement, row: SheetRow, anchor: Vector3): Label {
  const element = document.createElement('div');
  element.className = 'label';
  const group = SHORTLIST_GROUPS.get(row.entry.id);
  if (group !== undefined) {
    const tag = document.createElement('span');
    tag.className = `label-group label-group-${group === 'Look A' ? 'a' : group === 'Look B' ? 'b' : 'ab'}`;
    tag.textContent = group;
    element.append(tag, ' ');
  }
  const title = document.createElement('span');
  title.className = 'label-title';
  title.textContent = row.title;
  element.append(title);

  const warnings = row.model?.prepared.warnings ?? [];
  if (warnings.length > 0) {
    const mark = document.createElement('span');
    mark.className = 'label-warning';
    mark.textContent = '!';
    mark.title = warnings.join('\n');
    title.append(' ', mark);
  }

  if (row.error !== null) {
    const error = document.createElement('div');
    error.className = 'label-error';
    error.textContent = `ERROR: ${row.error}`;
    element.append(error);
  } else {
    const details = document.createElement('div');
    details.textContent = `${authorName(row.author)} · ${row.licence} · ${row.model?.prepared.triangles ?? 0} triangles`;
    element.append(details);
  }
  container.append(element);
  return { element, anchor };
}

/** Places each label at the screen position of its anchor, in CSS pixels; hides labels behind the camera. */
function updateLabels(ctx: RenderContext, labels: readonly Label[]): void {
  const canvas = ctx.engine.getRenderingCanvas();
  if (canvas === null) return;
  const viewport = ctx.camera.viewport.toGlobal(canvas.clientWidth, canvas.clientHeight);
  const transform = ctx.scene.getTransformMatrix();
  for (const { element, anchor } of labels) {
    const screen = Vector3.Project(anchor, Matrix.IdentityReadOnly, transform, viewport);
    element.hidden = screen.z < 0 || screen.z > 1;
    element.style.transform = `translate(${screen.x.toFixed(1)}px, ${screen.y.toFixed(1)}px) translateX(-50%)`;
  }
}

function fillLegend(legend: HTMLElement, shortlist: boolean): void {
  if (shortlist) legend.append('Tagged rows: the shortlist (Look A, Look B, or A and B); the match draws its tank, soldiers and factory with Look A models. ');
  legend.append('Columns, left to right:');
  for (const { army, color } of ARMY_COLORS) {
    const item = document.createElement('span');
    item.className = 'legend-item';
    const swatch = document.createElement('span');
    swatch.className = 'legend-swatch';
    swatch.style.background = color.toHexString();
    item.append(swatch, army);
    legend.append(item);
  }
}

// ---------------------------------------------------------------------------------------------

function toReport(row: SheetRow): SheetReport {
  const { model } = row;
  return {
    id: row.entry.id,
    triangles: model?.prepared.triangles ?? null,
    materials: model?.prepared.materials ?? null,
    images: model?.prepared.images ?? null,
    parts: model?.prepared.parts.map((part) => part.name) ?? [],
    warnings: model?.prepared.warnings ?? [],
    error: row.error,
  };
}

/**
 * The first view at the game's angle: the point on the sheet's centre line that the camera looks at, and its
 * distance, so that the whole sheet fits. The vertical field of view is fixed (Babylon's default); the horizontal one
 * follows the canvas's aspect ratio. In perspective the near half of the sheet takes more of the view than the far
 * half, so the target moves towards the camera until both edges need the same distance.
 */
function firstView(ctx: RenderContext, layout: SheetLayout): { target: Vector3; radius: number } {
  const { camera } = ctx;
  const canvas = ctx.engine.getRenderingCanvas();
  const aspect = canvas === null || canvas.clientHeight === 0 ? 1 : canvas.clientWidth / canvas.clientHeight;
  const halfVertical = camera.fov / 2;
  const halfHorizontal = Math.atan(Math.tan(halfVertical) * aspect);
  if (camera.beta + halfVertical >= Math.PI / 2) {
    throw new Error(`asset sheet: at the camera angle beta ${camera.beta} the top edge of the view does not meet the ground`);
  }
  // At distance r, the bottom edge of the view meets the ground r * nearShare in front of the target, and the top
  // edge r * farShare behind it.
  const nearShare = Math.sin(halfVertical) / Math.cos(camera.beta - halfVertical);
  const farShare = Math.sin(halfVertical) / Math.cos(camera.beta + halfVertical);
  // The target offset along +Z for which the near and the far half of the sheet need the same distance.
  const targetOffset = ((layout.depth / 2) * (nearShare - farShare)) / (nearShare + farShare);
  const forDepth = layout.depth / (nearShare + farShare);
  const forWidth = layout.width / 2 / Math.tan(halfHorizontal);
  return {
    target: new Vector3(CENTER_X, 0, CENTER_Z + targetOffset),
    radius: Math.max(MIN_START_RADIUS, VIEW_MARGIN * Math.max(forWidth, forDepth)),
  };
}

function setUpCamera(ctx: RenderContext, layout: SheetLayout): void {
  const { camera } = ctx;
  const { target, radius } = firstView(ctx, layout);
  // Keep the game's angles: without the last argument, setTarget would compute them again from the old position.
  camera.setTarget(target, false, false, true);
  camera.radius = radius;
  camera.lowerRadiusLimit = MIN_RADIUS;
  camera.upperRadiusLimit = MAX_RADIUS;
  camera.lowerBetaLimit = MIN_BETA;
  camera.upperBetaLimit = MAX_BETA;
  camera.wheelDeltaPercentage = WHEEL_ZOOM_SHARE;
  // Only orbit and zoom: panning could move the sheet out of the shadow range, which follows the target.
  camera.panningSensibility = 0;
  camera.attachControl();
}

async function main(): Promise<void> {
  const wanted = readModelQuery(location.search);
  const canvas = requireElement('render-canvas', HTMLCanvasElement);
  const labelLayer = requireElement('labels', HTMLDivElement);

  // The benchmark's defaults: shadows, bloom, device pixel ratio cap. The unit options are not used here.
  const ctx = createRenderContext(canvas, readOptions(''));
  const { engine, scene } = ctx;
  const [manifest, ledger] = await Promise.all([loadManifest(MANIFEST_URL), loadLedger(LEDGER_URL)]);
  const entries = pickModels(manifest.models, wanted);
  if (entries.length === 0) throw new Error('the manifest has no models');
  fillLegend(requireElement('legend', HTMLDivElement), entries.some((entry) => SHORTLIST_GROUPS.has(entry.id)) && entries.length > 1);
  const rows = await Promise.all(entries.map((entry) => loadRow(ctx, entry, ledger)));
  const sizes = rowSizes(rows);
  // A model scaled by its height (a soldier) is taller than it is long, so its height bounds its length.
  const longest = Math.max(...entries.map((entry) => modelScale(entry).tiles));
  const layout = computeLayout(sizes, longest, ARMY_COLORS.length, Math.tan(ctx.camera.beta));
  createGround(ctx, layout);
  setUpCamera(ctx, layout);

  const bounds = sheetBounds(layout, rows.flatMap((row) => (row.model === null ? [] : [row.model])));
  const spinning: RowCopies[] = [];
  const labels = rows.map((row, index) => {
    if (row.model !== null) {
      const copies = createCopies(row.model, index, layout, bounds);
      if (copies.turretPivot !== null) spinning.push(copies);
    }
    const middle = copyPosition(layout, index, (ARMY_COLORS.length - 1) / 2);
    return createLabel(labelLayer, row, middle.add(new Vector3(0, 0, -(sizes[index].reach + LABEL_MARGIN))));
  });

  const animations = rows.flatMap(({ model }) => (model === null || model.animation === null ? [] : [model.animation]));
  let spin = 0;
  scene.onBeforeRenderObservable.add(() => {
    const dtMs = engine.getDeltaTime();
    spin += (TURRET_SPEED * dtMs) / 1000;
    for (const copies of spinning) placeCopies(copies, spin);
    for (const animation of animations) animation.advance(dtMs);
  });
  scene.onAfterRenderObservable.add(() => updateLabels(ctx, labels));

  await scene.whenReadyAsync();
  // One frame now: a page in the background gets few or no animation frames, and a screenshot must show the sheet.
  scene.render();
  engine.runRenderLoop(() => scene.render());

  const report = rows.map(toReport);
  window.__assetSheet = report;
  await postReport(REPORT_NAME, { models: report });
  const failed = rows.filter((row) => row.error !== null);
  if (failed.length === 0) setStatus('DONE');
  else setStatus('ERROR', `${failed.length} of ${rows.length} models failed: ${failed.map((row) => `${row.entry.id}: ${row.error}`).join('; ')}`);
}

function fail(error: unknown): void {
  console.error(error);
  setStatus('ERROR', errorMessage(error));
}

window.addEventListener('error', (event) => fail(event.error ?? event.message));
window.addEventListener('unhandledrejection', (event) => fail(event.reason));
main().catch(fail);
