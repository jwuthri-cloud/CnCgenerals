# Spike: asset pipeline contract (day 4, asset sheet)

Status: contract (2026-12-07). Goal: show real 3D models (GLB or glTF 2.0 files) in the game's scene, with a licence ledger, without any model-loader package.

Why an own reader and no loader package: glTF is a simple open format, and a reader for what the game needs is small (as built: about 1,500 lines, about 2,800 with the geometry helpers). Model files are untrusted, so the project checks them with code that it controls (gate "Safety" in section 1).

## 1. Gate

| Gate | Pass |
|---|---|
| Asset sheet | `/asset-sheet.html` shows every model of the manifest in the game's light, shadows and post-processing, each in the three army colours, with its name, author, licence and triangle count |
| Ledger | `node tools/check-assets.mjs` passes: every model file has a ledger entry with an allowed licence and the right hash, and nothing in the manifest lacks a ledger entry |
| Safety | A damaged or hostile file makes the reader throw a clear error. It never reads outside its buffers and never hangs |
| Look | The developer accepts the look from a screenshot (after the real models are in) |

Model files come from the internet, so they are **untrusted data**. No model is downloaded by this work: it ships two small demo models that the project generates itself.

## 2. Layers and owners

| Path | Content | Rules |
|---|---|---|
| `src/assets/gltf/types.ts` | Data types (written, do not change) | plain data |
| `src/assets/gltf/reader.ts` (+ helpers), `src/assets/gltf/index.ts` | GLB and glTF reader | no DOM, no Node APIs, no engine imports; runs in Node and in a browser |
| `src/assets/gltf/geometry.ts` | Node matrices, flattening to parts, size and axis fixes, baking a skinned animation to vertex frames | same |
| `src/render/assets/**` | Turns parsed data into Babylon.js meshes and materials; loads the manifest | may import `@babylonjs/core` and `src/assets/gltf` |
| `src/render/asset-sheet/**`, `public/asset-sheet.html` | The asset sheet page | as the other render pages |
| `public/assets/models.json`, `public/assets/ledger.json`, `public/assets/models/<id>/` | Manifest, licence ledger, model files | |
| `tools/make-demo-models.mjs`, `tools/check-assets.mjs` | Demo model generator, ledger check | Node built-ins only |
| `test/gltf-*.test.ts`, `test/assets-*.test.ts`, `test/helpers/glb-writer.ts` | Tests | `node --test` |

Type-check: `src/assets` and its tests are covered by `tsconfig.sim.json` through the tests that import them; `src/render/**` by `tsconfig.render.json`. Do not put Babylon.js imports in `src/web` or `src/assets`.

## 3. Reader API (`src/assets/gltf/index.ts`)

```ts
export type { GltfAsset, GltfNode, GltfMesh, GltfPrimitive, GltfMaterial, GltfImage, GltfSkin, GltfAnimation, GltfChannel } from './types.ts';

/** Reads a binary glTF file (.glb). Throws on anything it cannot read safely. */
export function parseGlb(bytes: Uint8Array): GltfAsset;

/**
 * Reads a glTF JSON document (.gltf) whose buffers and images are separate files.
 * `resolve` gets a relative file name from the document and returns that file's bytes.
 */
export function parseGltf(json: unknown, resolve: (uri: string) => Uint8Array): GltfAsset;

export const GLTF_LIMITS: { maxFileBytes: number; maxVertices: number; maxTriangles: number; maxNodes: number; maxImages: number; maxImageBytes: number; maxKeys: number };
```

What the reader supports:

- Container: GLB version 2 with one JSON chunk and at most one binary chunk; `.gltf` with `data:` URIs (base64) and relative file URIs.
- Meshes: mode 4 (triangles) only. Attributes `POSITION`, `NORMAL`, `TEXCOORD_0`, `COLOR_0`, `JOINTS_0`, `WEIGHTS_0`, with every component type and `normalized` flag that glTF allows for them, with `byteStride`. Index lists of 8, 16 or 32 bits, or none.
- Materials: the metallic-roughness model: base colour factor and texture, metallic and roughness factors, normal texture, emissive factor and texture, alpha mode and cutoff, double-sided. Texture coordinates set 0 only.
- Images: PNG and JPEG, embedded or by URI. The reader returns the encoded bytes and checks the first bytes against the MIME type.
- Nodes: TRS or a matrix (decomposed; a matrix with shear is an error). The default scene.
- Skins and animations: joints, inverse bind matrices; channels for translation, rotation and scale with `LINEAR` or `STEP`. `CUBICSPLINE` keeps the value of each key and drops the tangents, with a warning.

What it drops with an entry in `warnings` (never silently): morph targets and their animation channels, cameras, lights, texture coordinate sets above 0, sampler wrap and filter settings, and extensions that the file uses but does not require.

What makes it throw: a required extension (`extensionsRequired`) that it does not implement, such as Draco or meshopt compression or Basis textures; sparse accessors; primitive modes other than triangles; any index, offset, length or count that leaves its buffer; a count above `GLTF_LIMITS`; non-finite numbers in positions; an index that points past the vertex list; a URI that is absolute, has a scheme other than `data:`, or contains `..` or a backslash; a cycle in the node tree; JSON that is not an object.

Limits (`GLTF_LIMITS`): file 64 MB; 2,000,000 vertices and 2,000,000 triangles in total; 10,000 nodes; 256 images of at most 32 MB each; 1,000,000 animation keys in total.

## 4. Geometry API (`src/assets/gltf/geometry.ts`)

```ts
/** World matrix of every node (16 numbers per node, column-major) for the rest pose, or for a pose sampled from an animation. */
export function nodeWorldMatrices(asset: GltfAsset, pose?: { animation: number; time: number }): Float32Array;

export type FlatPrimitive = {
  material: number;                 // index into asset.materials, or -1
  positions: Float32Array;          // 3 per vertex
  normals: Float32Array;            // 3 per vertex; computed from the triangles when the file has none
  uvs: Float32Array | null;
  colors: Float32Array | null;
  indices: Uint32Array;
};
export type FlatPart = {
  name: string;                     // 'body', or the name of the separated node
  pivot: [number, number, number];  // origin of the part in model space; (0, 0, 0) for the body
  primitives: FlatPrimitive[];      // one per material, merged
};

/**
 * Applies all node transforms and merges the static geometry by material. Nodes whose name is in `separate`
 * (with their subtrees) become parts of their own, with vertices relative to the node's origin: a turret that turns.
 * Throws when a name in `separate` matches no node or more than one.
 */
export function flattenStatic(asset: GltfAsset, separate: readonly string[]): FlatPart[];

/**
 * Fits parts to the game: converts from glTF axes (right-handed, front +Z) to the game's (left-handed, +Y up,
 * front +X, see render-spec), turns by `yawDegrees` around the up axis, scales so that the larger horizontal
 * side of the whole model is `length`, puts the lowest point on y = 0 and the horizontal centre on the origin.
 * Pivots move with the model. Triangle winding stays front-facing.
 */
export function fitToGame(parts: readonly FlatPart[], options: { length: number; yawDegrees: number }): FlatPart[];

export type BakedClip = {
  name: string;
  fps: number;
  frames: number;
  vertexCount: number;
  positions: Float32Array;          // frames * vertexCount * 3
  normals: Float32Array;            // frames * vertexCount * 3
};

/** Samples one animation at `fps` and skins every skinned primitive on the CPU (4 joints per vertex). Vertex order: flattenSkinned(asset). */
export function bakeClip(asset: GltfAsset, options: { animation: number; fps: number }): BakedClip;

/** The skinned geometry in its bind pose, merged by material, in the vertex order that bakeClip uses. */
export function flattenSkinned(asset: GltfAsset): FlatPrimitive[];
```

All of this is plain arithmetic on typed arrays; floating point is fine here (this is not the simulation).

## 5. Manifest and ledger

`public/assets/models.json`:

```json
{
  "models": [
    {
      "id": "demo-tank",
      "file": "models/demo-tank/demo-tank.glb",
      "kind": "vehicle",
      "lengthTiles": 2.2,
      "yawDegrees": 0,
      "parts": { "turret": "Turret" },
      "teamColor": { "mode": "materials", "materials": ["Team"] }
    }
  ]
}
```

- `kind`: `vehicle`, `building` or `infantry`.
- `parts.turret` (optional): the name of the node that turns with the aim.
- `teamColor.mode`: `materials` (the named materials take the army colour; their own colour or texture shades it), `tint` (every surface is mixed with the army colour by `strength`, 0 to 1; the formula is in section 10.3) or `none`.
- `animations` (optional, `infantry`): names of the clips for `idle`, `walk`, `fire`.

`public/assets/ledger.json`:

```json
{
  "assets": [
    {
      "id": "demo-tank",
      "file": "models/demo-tank/demo-tank.glb",
      "sha256": "<hex>",
      "title": "Demo tank",
      "author": "this project",
      "source": "tools/make-demo-models.mjs",
      "licence": "own",
      "licenceUrl": "",
      "downloaded": "",
      "changes": ""
    }
  ]
}
```

Allowed `licence` values: `own`, `CC0-1.0`, `CC-BY-4.0`, `CC-BY-3.0`, `CC-BY-SA-4.0`, and `OFL-1.1` for fonts only. For every value but `own`, `author`, `source` (a URL), `licenceUrl` and `downloaded` (a date) must be present.

`tools/check-assets.mjs` fails (exit code 1, one line per problem) when: a file under `public/assets/models/` has no ledger entry; a ledger entry has no file, a wrong hash, a licence outside the list or a missing field; a manifest model has no ledger entry or names a missing file; an id appears twice.

Both JSON files are validated strictly when loaded: unknown keys, missing keys and wrong types are errors.

## 6. Babylon.js side (`src/render/assets/**`)

Since 2026-12-07 section 10 replaces `instantiate` and the per-copy meshes below with thin-instance batches; the download, the checks and the material rules of this section still hold.

```ts
export type LoadedModel = {
  id: string;
  kind: 'vehicle' | 'building' | 'infantry';
  triangles: number;
  warnings: string[];
  /** Creates the meshes of one copy of the model in the scene, coloured for an army. */
  instantiate(name: string, armyColor: Color3): TransformNode;
  dispose(): void;
};
export function loadManifest(url: string): Promise<Manifest>;
export function loadModel(ctx: RenderContext, manifestUrl: string, entry: ManifestModel): Promise<LoadedModel>;
```

- Fetch the file, run `parseGlb` (or `parseGltf` with the model's folder as the base for URIs), `flattenStatic`, `fitToGame` with the entry's `lengthTiles` and `yawDegrees`.
- One Babylon mesh per part and material, built with `VertexData`. Materials are `StandardMaterial`: base colour factor and base colour texture (from the image bytes through a `Blob` URL that is revoked when the texture is ready), normal texture when present, low specular, the scene's light and shadows (meshes cast and receive shadows).
- Army colour as the manifest says. `materials` mode: the diffuse colour of the named materials becomes the army colour (a texture then multiplies it).
- A turret part gets its pivot as the origin of its own transform node, so `rotation.y` turns it.
- `kind: infantry` in this step: shown in its bind pose, or in the first frame of its `idle` clip when the manifest names one. Wiring baked clips into the benchmark's animated infantry is a later step.

## 7. Asset sheet page

`/asset-sheet.html` (`src/render/asset-sheet/page.ts`), built on `createRenderContext` so that light, shadows and post-processing are the game's:

- A flat ground in the terrain's colours. Models in rows; each model three times, in the army colours of USA, China and Soviet (three clearly different colours, defined once in `src/render/assets/army-colors.ts`).
- An HTML label under each model: title, author, licence, triangle count, and a warning mark when the reader dropped something (the text in a tooltip).
- Turrets turn slowly, so that a wrong pivot is visible (how copies are placed: section 10.6).
- Camera: the game's angle by default; drag to orbit, wheel to zoom. `?model=<id>` shows one model large.
- `#status` shows `LOADING`, then `DONE` or `ERROR: <message>`. A model that fails to load shows its error in its label; the others still load.
- When done, the page stores `window.__assetSheet` (`[{ id, triangles, materials, images, parts, warnings, error }]`) and POSTs it to `/report?name=asset-sheet`.

## 8. Demo models

`tools/make-demo-models.mjs` writes two small GLB files with the project's own GLB writer and adds their ledger entries:

- `demo-tank`: a hull, a child node `Turret` with a barrel, two materials (`Team`, `Dark`), a small embedded PNG texture on one of them (made with `tools/lib/png.mjs`), vertex normals, a 16-bit index list.
- `demo-soldier`: a simple figure of a few boxes with a skin of at least 3 joints and one animation `idle` (so the skinning and baking paths run end to end).

The same arguments give byte-identical files.

## 9. Tests

| File | Covers |
|---|---|
| `test/gltf-reader.test.ts` | every supported feature with exact values (built with `test/helpers/glb-writer.ts`); every error and limit of section 3, including truncated files, offsets past the end, bad URIs and a node cycle; `warnings` for dropped features |
| `test/gltf-geometry.test.ts` | node matrices; `flattenStatic` with nested transforms and a separated turret; `fitToGame` (axes, yaw, size, ground, winding); `bakeClip` against hand-computed vertices for a two-joint skin; computed normals |
| `test/assets-ledger.test.ts` | `check-assets.mjs` passes on the project's files and fails on each kind of problem (in a temporary folder) |
| `test/assets-demo.test.ts` | the demo models are generated byte-identically and the reader reads them: node names, triangle counts, materials, skin, animation |

The Babylon.js side is checked in the browser: the page reaches `DONE`, a screenshot shows both demo models in three colours with shadows, the turret turns around the right point.

## 10. Models in the match (contract, 2026-12-07)

Goal: the match page draws real models in place of the shapes built in code, for every unit type that has one. The asset sheet and the match draw a model through the same code, so the sheet shows what the match shows.

First models: `humvee-madtrollstudio` (8,148 triangles, one material with a palette texture) for `vehicle_scout`, and `m939-truck-jtoastie` (9,938 triangles, 11 untextured materials) for `harvester`. Tanks, soldiers and buildings keep their built-in shapes until their models are in the manifest.

This section replaces parts of sections 5, 6 and 7: the `tint` formula, `LoadedModel.instantiate` (removed) and how the sheet places its copies.

### 10.1 What changes, and who owns it

| Path | Change | Owner |
|---|---|---|
| `src/render/assets/prepare.ts` (new) | Plain data, no engine imports: from a parsed file and its manifest entry to merged geometry groups | assets |
| `src/render/assets/team-tint.ts` (new) | Plain data: the tint formula as a TypeScript function and as GLSL text | assets |
| `src/render/assets/team-tint-plugin.ts` (new) | Material plugin: per-instance army colour mixed into the surface colour | assets |
| `src/render/assets/batch.ts` (new) | Thin-instance meshes that draw up to N copies of a model | assets |
| `src/render/assets/model.ts` | `loadModel` returns a model that makes batches; `instantiate`, `findPartNode`, `partNodeName` and the per-army material cache are removed | assets |
| `src/render/units/vehicle-matrices.ts` (new) | Plain arithmetic: world matrices of a vehicle's hull and turret | assets |
| `src/render/asset-sheet/page.ts` | Places its copies through a batch and `writeVehicleMatrices` | assets |
| `src/render/units/vehicles.ts` | A vehicle kind is drawn by a model when one is given, else by its built-in shape | match |
| `src/render/match/unit-models.ts` (new) | Which model draws which unit type; loads them | match |
| `src/render/match/feed.ts` | Exports the kind of a unit type id | match |
| `src/web/play-options.ts`, `src/web/play-page.ts` | Option `models`; the page loads the models before it creates the unit parts | match |
| `test/assets-prepare.test.ts`, `test/assets-real-models.test.ts`, `test/render-model-batch.test.ts`, `test/vehicle-matrices.test.ts` (new) | | assets |
| `test/play-unit-models.test.ts` (new), `test/play-options.test.ts` | | match |

`src/render/units/instancing.ts` may get small additions that both sides need; it keeps every export it has. The simulation, the reader in `src/assets/gltf`, the manifest and ledger formats and the benchmark page's numbers do not change. `/render.html` keeps the built-in shapes: `createVehicles(ctx, feed)` without models draws exactly what it draws today.

### 10.2 Prepared model (`src/render/assets/prepare.ts`)

```ts
export type TeamMode = 'none' | 'paint' | 'tint';

/** One mesh of a model: every primitive of one part that shares its textures, alpha mode, sidedness, emission and team mode. */
export type ModelGroup = {
  /** Index into PreparedModel.parts. */
  part: number;
  team: TeamMode;
  /** Mix strength of 'tint', above 0 and at most 1; 0 for the other modes. */
  tintStrength: number;
  /** Indices into the file's images, or -1. */
  baseColorImage: number;
  normalImage: number;
  emissiveImage: number;
  emissive: EmissiveSetup;
  alphaMode: 'OPAQUE' | 'MASK' | 'BLEND';
  alphaCutoff: number;
  doubleSided: boolean;
  positions: Float32Array;        // 3 per vertex, game axes, fitted (fitToGame)
  normals: Float32Array;          // 3 per vertex
  uvs: Float32Array | null;       // 2 per vertex; null when the group uses no texture
  colors: Float32Array;           // 4 per vertex, see below
  indices: Uint32Array;
};

export type PreparedModel = {
  id: string;
  kind: ModelKind;
  /** 'body' first (pivot 0, 0, 0), then the turret when the manifest names one. Pivots are in fitted model space. */
  parts: { name: string; pivot: [number, number, number] }[];
  /** Sorted by part, then in the order of each group's first primitive. */
  groups: ModelGroup[];
  triangles: number;
  /** Extent of the fitted model with every part at rest: along x (the front), up, and along z. */
  size: { length: number; height: number; width: number };
  /** Materials and images in the file. */
  materials: number;
  images: number;
  /** What the reader or the preparation dropped or approximated. */
  warnings: string[];
};

export function prepareModel(asset: GltfAsset, entry: ManifestModel): PreparedModel;
```

- Geometry: `fitToGame(flattenForKind(asset, entry, warnings), { length: entry.lengthTiles, yawDegrees: entry.yawDegrees })`, as `loadModel` does today.
- Team mode of a primitive, from the manifest's `teamColor`: mode `none` gives `none`; mode `tint` gives `tint` with the manifest's strength (a strength of 0 gives `none`); mode `materials` gives `paint` for the named materials and `none` for the others. A named material that is not in the file is an error, with the message `findTeamMaterials` gives today.
- Vertex colours (`colors`), in gamma space (`LINEAR_TO_GAMMA`, alpha stays linear): the material's base colour factor times the file's vertex colour (`COLOR_0`), or the factor alone. A `paint` group leaves the factor's RGB out: the army colour takes its place, as in section 5. Alpha is 1 unless the material is `BLEND`; then it is the factor's alpha times the vertex alpha. The default material (index -1) is white, opaque, single-sided, without textures.
- Merging: primitives of the same part with equal `team`, `tintStrength`, the three image indices, `emissive` (colour and level), `alphaMode`, `alphaCutoff` and `doubleSided` become one group; their vertices are appended in order and their indices shifted. So the 11 untextured materials of the truck become two groups: the painted body and the rest.
- A group with any image needs texture coordinates on every primitive; one without is an error that names the model, the part and the material. A group without images has `uvs: null`.
- Everything that can reject a model throws here or in the reader, before any engine object exists.

### 10.3 Army colour on a model

| Team mode | Shown colour of a surface | How |
|---|---|---|
| `none` | surface | no instance colour |
| `paint` | army colour x texture x vertex colour | Babylon's own per-instance colour (thin-instance kind `color`), which multiplies |
| `tint` | `mix(surface, army * min(1, luma(surface) * TINT_GAIN), strength)` | `TeamTintPlugin` with its own per-instance attribute |

`surface` is the texture colour times the vertex colour, in gamma space (StandardMaterial lights in gamma space). `luma(c) = dot(c, (0.299, 0.587, 0.114))`. `TINT_GAIN = 2`. Lighting comes after: the model keeps its shading. Why not a plain multiply: on a dark or strongly coloured model (olive, tan) a multiply gives mud, and the three armies look the same. Why the luma factor: dark parts (tyres, windows) stay dark.

`src/render/assets/team-tint.ts` holds `TINT_GAIN`, `tintColor(surface, army, strength)` in TypeScript and the GLSL expression text used by the plugin, built from the same constants; a test compares the function with hand-computed values.

`TeamTintPlugin` (`src/render/assets/team-tint-plugin.ts`), built like `MatchFogPlugin`:
- `new TeamTintPlugin(material, strength)`; exported `TEAM_TINT_KIND = 'teamTint'`: the thin-instance buffer kind (4 floats per instance, RGB = army colour in sRGB as `TEAM_COLORS`).
- `getAttributes` adds the attribute; the vertex shader passes it to the fragment shader in a varying; the fragment shader applies the formula to `baseColor.rgb` at `CUSTOM_FRAGMENT_UPDATE_DIFFUSE`. The strength is a uniform or a constant in the shader text.
- The shadow depth pass does not use the attribute and must still work.
- A mesh of a `tint` group must not also carry the `color` kind (it would multiply as well).

### 10.4 Batch (`src/render/assets/batch.ts`) and loaded model

```ts
export type ModelBatch = {
  readonly capacity: number;
  /** World matrix of each part of each copy: 16 floats per copy, Babylon's row-major layout. Index = PreparedModel.parts index. The caller writes them and sets `changed`. */
  readonly partMatrices: readonly InstanceBuffer[];
  /** RGBA per copy: its army colour. The caller writes it (writeTeamColor works) and sets `changed`. */
  readonly colors: InstanceBuffer;
  /** Draws the first `count` copies and uploads what changed since the last call. */
  show(count: number): void;
  dispose(): void;
};

export type LoadedModel = {
  readonly prepared: PreparedModel;
  /** The meshes that draw up to `capacity` copies. `bounds` holds every place a copy can be (mapBounds). */
  createBatch(name: string, capacity: number, bounds: MapBounds): ModelBatch;
  /** Disposes every batch made, then the materials and textures. */
  dispose(): void;
};

export async function loadModel(ctx: RenderContext, manifestUrl: string, entry: ManifestModel): Promise<LoadedModel>;
```

- One mesh per group, made with `createInstancedMesh` (map-sized bounding box, no per-mesh culling, frozen world matrix). Its matrix buffer is its part's; a `paint` mesh reads `colors` as kind `color`, a `tint` mesh as kind `TEAM_TINT_KIND`, a `none` mesh reads no colour.
- The caller writes one `colors` array; `show` uploads it to every mesh that reads it, under whichever kind. The existing rule holds: a mesh with zero copies is hidden, and its defines are prepared again when its first copy appears (`setInstanceCount`).
- Materials: one StandardMaterial per group, white diffuse colour, the specular values of `createUnitMaterial`, textures as today (`createImageTexture`, shared per image by every batch of the model), normal map, emission, alpha mode, sidedness as `createMaterial` sets them today. Vertex colours are on for every group (`hasVertexAlpha` only for `BLEND` groups).
- Shadows: every mesh receives; `OPAQUE` and `MASK` meshes cast, `BLEND` meshes do not.
- `loadModel` still downloads and checks the file as today (byte limit, URI rules, texture pixel budget) and builds nothing in the engine before `prepareModel` and the texture checks pass.

### 10.5 Vehicle matrices (`src/render/units/vehicle-matrices.ts`)

```ts
/**
 * Writes the world matrices of one vehicle into slot `slot` (16 floats each, Babylon's row-major layout).
 * Hull: at (x, heightAt(x, z), z), tilted to the terrain slope, its front (+X of the model) towards `facing`.
 * Turret (when `turret` is not null): its origin at the hull's `pivot` (model space: forward, up, left = +Z of the model), turned to `aim`.
 * Angles in radians: 0 points to +X, PI / 2 to +Z.
 */
export function writeVehicleMatrices(
  heightAt: (x: number, z: number) => number,
  hull: Float32Array,
  turret: Float32Array | null,
  pivot: readonly [number, number, number],
  slot: number,
  x: number,
  z: number,
  facing: number,
  aim: number,
): void;
```

This is the function that `vehicles.ts` has today, moved, with the pivot as three numbers (today's `pivotForward` and `pivotUp`, plus a sideways part). For a built-in shape the results are bit-identical to today's.

### 10.6 Asset sheet

- Per model one batch of three copies (USA, China, Soviet colours from `ARMY_COLORS`), placed with `writeVehicleMatrices` on flat ground: `facing = -SHOW_ROTATION_Y` (the front turns 30 degrees from +X towards the camera, as today), `aim = facing + spin`, where `spin` grows by `TURRET_SPEED` per second for a model with a turret part.
- Labels, legend, camera, `?model=`, the report (`window.__assetSheet`, same fields) and the status rules stay. The label's triangle count is `prepared.triangles`.
- Infantry and building models are placed the same way (one part, no spin).

### 10.7 Vehicles in the match (`src/render/units/vehicles.ts`, `src/render/match/unit-models.ts`)

Note of the night of 2026-12-07: sections 10 to 12 name the Humvee and the truck as the models of the scout car and the harvester. That was the table when they were written. Since section 13 the jeep and the pickup draw them.

```ts
/** Models by feed kind (KIND_VEHICLE_*). A kind without an entry is drawn by its built-in shape. */
export type VehicleModels = ReadonlyMap<number, LoadedModel>;
export function createVehicles(ctx: RenderContext, feed: UnitFeed, models?: VehicleModels): RenderPart;
```

- For a kind with a model: one `createBatch(name, feed.capacity, bounds)`; per drawn unit one copy with the hull matrix, the turret matrix when the model has a turret part (pivot = that part's pivot), and the owner's colour (`writeTeamColor`). A model for a kind that `vehicles.ts` does not draw (infantry kinds), a model whose manifest kind is not `vehicle`, or a model with more than two parts is an error when the part is created.
- For a kind without a model: the built-in shape, exactly as today.
- `createVehicles` does not own the models: `dispose` disposes its batches, not the `LoadedModel`s.

```ts
/** The model that draws each unit type; a type that is not listed keeps its built-in shape. */
export const UNIT_MODEL_IDS: Readonly<Record<string, string>> = {
  vehicle_scout: 'humvee-madtrollstudio',
  harvester: 'm939-truck-jtoastie',
};

export type UnitModels = { readonly vehicles: VehicleModels; dispose(): void };
/** Loads the manifest and every model of UNIT_MODEL_IDS. Rejects when a model is missing, fails to load, or is listed for a unit type the match cannot draw with a model yet (infantry, structures). */
export function loadUnitModels(ctx: RenderContext, manifestUrl: string): Promise<UnitModels>;
```

- `src/render/match/feed.ts` exports `kindOfTypeId(typeId: string): number | undefined` (the table it has today).
- Match page: query option `models` (`1` default, `0` = built-in shapes only: the control for frame-time comparisons). With `models=1` the page awaits `loadUnitModels(ctx, '/assets/models.json')` before it creates the unit parts; a failure is a page error (`ERROR: ...` in `#status`), never a silent switch to the built-in shapes. `window.__play.state()` gets `models: string[]`, the ids of the loaded models (empty with `models=0`).
- Health bars, selection rings and hit tests keep their per-kind sizes.

### 10.8 Tests

| File | Covers |
|---|---|
| `test/assets-prepare.test.ts` | with files built by `test/helpers/glb-writer.ts`: merging by key, baked colours (gamma, factor times `COLOR_0`), `paint` leaves the factor out, `tint` on every group, strength 0 gives `none`, a turret part's groups, `uvs: null` without images, the missing-uv error, the missing team material error, `triangles`, `size`, the default material |
| `test/assets-real-models.test.ts` | every model of `public/assets/models.json` is read from disk and prepared without error; the measured facts of the two downloaded models (triangles 8,148 and 9,938; groups: Humvee one textured `tint` group, truck one `paint` group and one `none` group; no warnings) |
| `test/render-model-batch.test.ts` | on `NullEngine`: a batch of the demo tank has one mesh per group, `show(n)` sets the instance counts and hides empty meshes, the `tint` mesh's material has the plugin with its define on and its attribute listed, the `paint` mesh reads the instance colour after its first copy appears, `dispose` leaves no mesh or material of the model in the scene |
| `test/vehicle-matrices.test.ts` | flat ground: rows of the hull for facing 0 and PI / 2; turret origin for a pivot with all three parts; turret rows for an aim; on a slope the basis stays orthonormal and the up row is the terrain normal |
| `test/play-unit-models.test.ts` | every id in `UNIT_MODEL_IDS` names a unit type of the match data that is not a structure and whose kind `vehicles.ts` draws, and a manifest model of kind `vehicle` |
| `test/play-options.test.ts` | `models` |

Browser checks (by hand, with screenshots): the asset sheet reaches `DONE` with all models, the demo tank's turret turns around its pivot, the Humvee shows three clearly different army colours with dark tyres and windows; a watch match (`/play.html?watch=1&seed=4&speed=max`) ends with the same tick count and final hash as before this change, and shows Humvees and trucks in team colours with shadows; frame time p95 with `models=1` against `models=0` on the same seed.

### 10.9 As built and measured (2026-12-07)

Built by a workflow of coding agents and checked by the main session (see the spike log). Differences from the text above, all accepted:

| Topic | As built |
|---|---|
| Tint strength | A uniform (`teamTintStrength`), not a constant in the shader text: Babylon.js caches compiled shaders by their defines, so two models with different strengths would share one shader. |
| Plugin define and attribute | Always on for a tinted material, also while its mesh has no copy yet. |
| Alpha of `BLEND` materials | Only in the vertex colours (`hasVertexAlpha`); the material's own alpha stays 1, so the factor is not applied twice. |
| Textures | Decoded only for images that a group shows. `ModelGroup.emissiveImage` is -1 when the emission shows no texture. |
| Group order | The file's material order. The truck's groups are `none`, then `paint`. |
| `batch.ts` | Exports `createModelBatch(ctx, name, capacity, bounds, source, onDispose)`; `LoadedModel.createBatch` calls it. Mesh names are `<batch>/<part>/<group index>`. |
| `instancing.ts` | `createInstancedMesh` has an optional last parameter `castShadows` (default true), used for `BLEND` meshes. |
| Asset sheet | One bounding box around the sheet for every batch (not `mapBounds`). Turrets turn towards +Z. The hull matrices are uploaded once; only the turrets are uploaded per frame. |
| `vehicles.ts` | Exports `VEHICLE_KINDS`, the kinds that can take a model. The harvester's built-in scoop is gone when the truck model draws it: the model has one part. |
| `unit-models.ts` | Exports `listedModels(table)` so that tests can give a bad table. The manifest kind is also checked before any download. |
| Match page | The models load while the page waits for the first snapshot; the match is paused the whole time. |
| Benchmark page | New option `models` (`0` default): `/render.html?bench=1&units=500&models=1` draws the scout cars as Humvees. The gate scene keeps the built-in shapes. |
| Humvee tint | Strength 0.55 in the manifest (0.4 looked pale on the sheet). |

Measured (details and limits in the spike log, numbers in `evidence/vehicle-models-render-cost-2026-12-07.json`): a match with 5 model vehicles costs nothing measurable; 150 Humvees in the benchmark scene about double the GPU time per frame (p50 11.0 ms against 5.4 ms, off-screen runs, 3 each).

Open:
- Frame time on screen with models, and in real Chrome and Safari: not measured.
- Levels of detail, or models of about 1,000 triangles, for battles with hundreds of vehicles.
- Tanks (a turret part from a real file), soldiers (skinned, animated) and buildings: no real model yet. A real turret, a normal map, an emissive texture and `BLEND` or `MASK` materials have run only with test files.
- Health bars, selection rings and hit tests still use the sizes of the built-in shapes.

## 11. Models from OBJ files: tank and buildings in the match (contract, 2026-12-07)

Goal: the match draws the tank and the three structures as real models. The models come from two packs by Zsky (CC BY 4.0, OpenGameArt) that hold BLEND, FBX and OBJ files, but no glTF. The project converts the OBJ files to GLB with its own tool, so the reader of section 3 and the pipeline of section 10 stay the only way a model reaches the screen.

Soldiers are not part of this section: the soldier file is not downloaded yet.

### 11.1 Source files (measured on 2026-12-07)

| Archive | Bytes | SHA-256 | Folder under `assets/incoming/` |
|---|---|---|---|
| `https://opengameart.org/sites/default/files/military_vehicles_lp.zip` | 4,985,292 | `da5e2caf8324b2ad5566c0813b76ae556c2707f13d8b6a783c511bcadd2e64e4` | `zsky-vehicles-pack/` |
| `https://opengameart.org/sites/default/files/military_base.zip` | 5,866,438 | `d205090aa84763ea22dec5ba614171f954206e9f93b2a1780c702745a149bfa5` | `zsky-military-base-pack/` |

Only the `OBJ/` folders and `License.txt` are extracted, into `<folder>/extracted/`. `assets/incoming/` is not in the repository. The files are untrusted data: tools read them as text and never run anything from those folders.

What the OBJ files hold (all 31 of them): the line types `v`, `vt`, `vn`, `f`, `o`, `s`, `usemtl`, `mtllib` and comments; one object per file; triangles only; one normal per face corner; no texture. The MTL files hold `newmtl`, `Ns`, `Ka`, `Kd`, `Ks`, `Ke`, `Ni`, `d`, `illum`; every `d` is 1; no `map_` line. The `Kd` colours are linear values (Blender writes the material's base colour as it is).

| Model | OBJ file | SHA-256 of the OBJ / of the MTL | Triangles | Materials | Connected pieces |
|---|---|---|---|---|---|
| Tank | `zsky-vehicles-pack/extracted/Military_Vehicles_LP/OBJ/Super_Tank.obj` | `1253b81ba594efe7491c081c378a77fc0c934b5eaf3dab475ef0615e8a4cd691` / `24a007dceea19fe8f2ffb94e2ff6bc9fb5055e4dc24a32393578b02cd932fad0` | 2,796 | 7 | 42 |
| Radio station | `zsky-military-base-pack/extracted/Military_Base/OBJ/RadioStation.obj` | `1768dcc409deb108b54f094cf0790fa4753c19050eda490a37fd34ee13dfdc64` / `bfc80a4cefe6c5a3659d8c940d63c6919119507e57c5e2a97119580be3b08346` | 832 | 7 | not used |
| Quarter | `zsky-military-base-pack/extracted/Military_Base/OBJ/Quarter.obj` | `a8738ffb0d456ef9e052574064494cbff42b6d6fce0f1354c0a07b30e7429d36` / `9a81c70aa27374fb3e47a3b58895e5403836580cda36d17741bbc6df8ff0c0d0` | 784 | 6 | not used |
| Storage | `zsky-military-base-pack/extracted/Military_Base/OBJ/Storage.obj` | `9efca3e6f7b32813fc2d46bc8b57bcb79689c8d5ccedb98c7e13c8435e400ea4` / `046f35da24964caea7ee0c6a103eeef229822f78bd1484798d08b11d658677e0` | 1,028 | 6 | not used |

The tank is one object: its turret is not a node of its own. It is made of 42 pieces that share no vertex. With the two boxes of section 11.3, 14 pieces (544 triangles) form the turret: the turret body, its rear basket, the gun, two antennas and the hatch parts. The gun points to +Z of the file. The base of the turret body is at y = 0.2104 and spans x -0.830 to 0.836 and z -1.358 to 0.580.

### 11.2 OBJ and MTL reader (`tools/lib/obj-reader.mjs`)

Node built-ins only; pure functions from text to plain data; no file access.

```js
export const OBJ_LIMITS = { maxBytes, maxVertices, maxTriangles, maxMaterials };
/** Geometry of an OBJ text: positions, normals, triangles (three corners with a position index and a normal index or none, and a material name or none), the names of its material libraries, and counts of what was dropped. */
export function parseObj(text);
/** Materials of an MTL text, in file order: name, diffuse colour (three numbers), alpha. */
export function parseMtl(text);
```

- Lines end with LF or CRLF. Blank lines and `#` comments are skipped.
- `v`: exactly three numbers that are finite as 32-bit floats (the GLB stores positions as 32-bit floats). `vn`: exactly three finite numbers; a normal of length 0 is an error. Numbers are plain decimals with an optional exponent; `NaN`, `Infinity` and hexadecimal forms are errors. `vt`: read and counted as dropped (the output has no texture).
- `f`: three or more corners of the form `v`, `v/vt`, `v//vn` or `v/vt/vn`; indices are 1-based, a negative index counts back from the last element read so far; an index of 0 or outside the list is an error. A face with more than three corners becomes a fan of triangles from its first corner. A triangle whose three positions give a zero area is dropped and counted.
- `usemtl <name>`: the material of the faces that follow. `mtllib <name>`: the name must be a plain file name (no `/`, no `\`, no `..`, not `.`, not empty, no control character).
- `o`, `g`, `s`: read and ignored (pieces come from shared vertices, normals from `vn`).
- Any other keyword is an error that names the line number and the keyword. So is a line with a wrong number of values.
- MTL: `newmtl`, `Kd` (three finite numbers from 0 to 1), `d` (0 to 1; default 1) are used; `Ns`, `Ka`, `Ks`, `Ke`, `Ni`, `illum` are read and ignored. A `map_...`, `bump`, `disp`, `decal` or `refl` line is an error ("textures are not supported"). Any other keyword is an error. A name that appears twice is an error. A material without `Kd` is an error.
- Limits (`OBJ_LIMITS`): text 16 MiB; 2,000,000 vertices; 2,000,000 triangles; 256 materials. A text above a limit is an error before more memory is taken.

### 11.3 Conversion (`tools/convert-models.mjs`, recipes in `assets/conversions.json`)

The recipe file is in the repository; it says how each shipped GLB is made from a downloaded file:

```json
{
  "conversions": [
    {
      "id": "tank-zsky",
      "source": {
        "obj": "zsky-vehicles-pack/extracted/Military_Vehicles_LP/OBJ/Super_Tank.obj",
        "objSha256": "<hex>",
        "mtlSha256": "<hex>",
        "archive": "https://opengameart.org/sites/default/files/military_vehicles_lp.zip",
        "archiveSha256": "<hex>"
      },
      "output": "models/tank-zsky/tank.glb",
      "parts": [
        {
          "name": "Turret",
          "pivot": [0, 0.21, -0.39],
          "boxes": [
            { "min": [-0.9, 0.2, -2.0], "max": [0.9, 1.1, 1.0] },
            { "min": [-0.15, 0.35, 0.5], "max": [0.15, 0.65, 2.3] }
          ]
        }
      ],
      "ledger": {
        "title": "Super Tank",
        "author": "Zsky (https://www.patreon.com/Zsky)",
        "source": "https://opengameart.org/content/vehicles-pack",
        "licence": "CC-BY-4.0",
        "licenceUrl": "https://creativecommons.org/licenses/by/4.0/",
        "downloaded": "2026-12-07",
        "changes": "<what the conversion and the game change>"
      }
    }
  ]
}
```

- The file is validated strictly (unknown keys, missing keys and wrong types are errors, one line per problem). `source.obj` is relative to the incoming folder and has the form `<download folder>/extracted/<path in the archive>`; `output` is relative to the assets folder and must be `models/<id>/<name>.glb`; no path may hold `..`, a backslash, a leading `/` or a control character. `parts` may be empty; part names are unique and are not `Body` or `body`; a box has `min` at or below `max` on each axis.
- The four conversions: `tank-zsky` (above), `radio-station-zsky` (`RadioStation.obj` to `models/radio-station-zsky/radio-station.glb`), `quarter-zsky` (`Quarter.obj` to `models/quarter-zsky/quarter.glb`), `storage-zsky` (`Storage.obj` to `models/storage-zsky/storage.glb`); the buildings have no parts; the base pack's source page is `https://opengameart.org/content/military-base-pack`.
- Source check: the tool compares the SHA-256 of the OBJ with the recipe before it parses the OBJ, then reads the MTL named by the OBJ's `mtllib` line in the same folder (exactly one `mtllib` line) and compares its SHA-256 before it parses the MTL. A missing source file is an error that names the archive URL, its SHA-256 and the folder to extract it into; the tool never downloads.
- Pieces: two triangles belong to one piece when they share a position index, directly or through other triangles. A piece belongs to a part when the centre of its bounding box lies inside one of the part's boxes (borders count). A piece inside boxes of two parts is an error. A part without a piece is an error. Every other piece is the body.
- Output GLB, written with `tools/lib/glb-writer.mjs`:
  - `asset`: `version` "2.0", `generator` "tools/convert-models.mjs", `copyright` = the ledger's author and licence.
  - One scene. Its root node is named `Body` and carries the body mesh. Each part is a child node with the part's name, `translation` = its pivot, and a mesh whose positions are relative to the pivot.
  - One primitive per material that the mesh uses, in MTL file order: `POSITION` and `NORMAL` as 32-bit floats, 16-bit indices when the primitive has at most 65,535 vertices, else 32-bit. Normals are the file's `vn` values scaled to length 1; a corner without a normal gets its triangle's face normal. Corners with the same position index and the same normal are one vertex.
  - Materials: only those that a triangle uses, in MTL file order, with the MTL name, `baseColorFactor` = `Kd` and `d`, `metallicFactor` 0, `roughnessFactor` 1, and `alphaMode` "BLEND" when `d` is below 1. A face without a material, or with a material that the MTL does not define, is an error.
  - Coordinates are copied as they are (OBJ and glTF are both right-handed with +Y up). Texture coordinates are dropped.
  - The same inputs give a byte-identical file.
- Command line: `node tools/convert-models.mjs` converts every recipe, writes the GLB files, and inserts or replaces their ledger entries (id, file, sha256 of the GLB, and the recipe's `ledger` fields; an existing entry keeps its place, a new one goes to the end; other entries and the file's formatting stay). It prints one line per model: triangles, pieces per part, materials, dropped counts, bytes, hash. `--check` writes nothing and exits with code 1 and one line per difference when a GLB or a ledger entry on disk is not what the recipes give. `--recipes <file>`, `--incoming <dir>` and `--assets <dir>` replace the defaults (`assets/conversions.json`, `assets/incoming`, `public/assets`); the tests use them.

### 11.4 Manifest entries and unit table

```json
{ "id": "tank-zsky", "file": "models/tank-zsky/tank.glb", "kind": "vehicle", "lengthTiles": 2.3, "yawDegrees": 0, "parts": { "turret": "Turret" }, "teamColor": { "mode": "materials", "materials": ["Green_SuperTank"] } },
{ "id": "radio-station-zsky", "file": "models/radio-station-zsky/radio-station.glb", "kind": "building", "lengthTiles": 3.4, "yawDegrees": -90, "teamColor": { "mode": "materials", "materials": ["Green_RadioStation"] } },
{ "id": "quarter-zsky", "file": "models/quarter-zsky/quarter.glb", "kind": "building", "lengthTiles": 2.9, "yawDegrees": -90, "teamColor": { "mode": "materials", "materials": ["Orange_Quarter"] } },
{ "id": "storage-zsky", "file": "models/storage-zsky/storage.glb", "kind": "building", "lengthTiles": 2.3, "yawDegrees": -90, "teamColor": { "mode": "materials", "materials": ["Color_Storage.001"] } }
```

`lengthTiles`, `yawDegrees` and `teamColor` are set by eye on the asset sheet and in a match (the values above are the ones of 2026-12-07, see section 11.7), so no test pins them. A structure's matrix has no rotation and the match camera looks from -z towards +z: the side of a building that faces the camera is the game's -z side. With `game (x, z) = (Z cos - X sin, Z sin + X cos)` (section 4), a yaw of -90 degrees turns the file's +Z side to the camera.

```ts
export const UNIT_MODEL_IDS: Readonly<Record<string, string>> = {
  vehicle_scout: 'humvee-madtrollstudio',
  vehicle_tank: 'tank-zsky',
  harvester: 'm939-truck-jtoastie',
  headquarters: 'radio-station-zsky',
  barracks: 'quarter-zsky',
  factory: 'storage-zsky',
};
```

### 11.5 Structures drawn by models

```ts
// src/render/assets/model.ts: LoadedModel gains
/** The material of each group, in group order, shared by every batch of the model. A caller may add a material plugin; the model disposes them. */
readonly materials: readonly StandardMaterial[];

// src/render/match/structures.ts
/** Models by structure type id. A type without an entry is drawn by its built-in model. */
export type StructureModels = ReadonlyMap<string, LoadedModel>;
export function createStructures(
  ctx: RenderContext,
  unitTypes: readonly UnitTypeDef[],
  map: { width: number; height: number },
  models?: StructureModels,
): { update(list: readonly SeenStructure[]): void; setFogTexture(texture: BaseTexture | null): void; dispose(): void };

// src/render/match/unit-models.ts
export type UnitModels = { readonly vehicles: VehicleModels; readonly structures: StructureModels; dispose(): void };
export function loadUnitModels(ctx: RenderContext, manifestUrl: string, unitTypes: readonly UnitTypeDef[]): Promise<UnitModels>;
export function listedModels(table: Readonly<Record<string, string>>, unitTypes: readonly UnitTypeDef[]): Listed[];
```

- A structure type with a model is drawn by one batch of that model (`createBatch`), with one copy per structure: body matrix = scale (1, grow, 1) and translation (footprint centre, slab top), where `grow` is the construction height of today; `colors` = the owner's team colour. The base slab, the bars, the capacity growth (a full batch is disposed and made again with twice the capacity) and the order of the draw work as today. The bars use `prepared.size.height` as the model's height.
- Errors when the part is created: a model for a type id that is not a structure type of `unitTypes`; a model whose kind is not `building`; a model with more than one part; a model whose fitted length or width is larger than the type's footprint (the message names both sizes).
- Remembered structures: a model's groups read no shade per copy. So each material of a structure model gets a `MatchFogPlugin(material, map)`, and `setFogTexture(texture)` gives the mask to all of them: a structure on tiles that are not in view is darkened like the ground under it (explored 0.6, unseen 0.2). `dispose()` sets these masks to null, because the models outlive the part. One `LoadedModel` serves one `createStructures` at most.
- A type without a model keeps its built-in model, and that path does not change: it keeps its per-copy shade, and `setFogTexture` does not touch it. With `models=0` the match draws exactly what it draws today.
- `listedModels` gives every line of the table with what draws it: a vehicle kind (as today) or a structure. A type id that is not in `unitTypes` and an infantry type are errors. `loadUnitModels` needs the manifest kind `vehicle` for a vehicle and `building` for a structure, checked before any download, and returns both maps; `dispose()` disposes every model.
- Match page: `loadUnitModels(ctx, MODEL_MANIFEST_URL, unitTypes)`; `createStructures(ctx, unitTypes, map, unitModels?.structures)`; the fog texture goes to the terrain and to the structures; `window.__play.state().models` lists the ids of all loaded models, vehicles first, then structures, each group in table order.
- The asset sheet shows every model of the manifest; with eight models its rows and labels must not overlap.

### 11.6 Tests

| File | Covers |
|---|---|
| `test/obj-reader.test.ts` | every rule of section 11.2 with exact values: fans, negative indices, the four corner forms, CRLF, dropped `vt` and zero-area triangles; every error (unknown keyword with its line number, bad counts, non-finite numbers, index 0 and out of range, a path in `mtllib`, a texture line, a repeated material, a missing `Kd`, each limit) |
| `test/convert-models.test.ts` | in a temporary folder with small OBJ and MTL texts: the GLB is read by `parseGlb`; node names, the part's translation and its vertices relative to the pivot (`flattenStatic` with the part separated gives the file's own positions back); one primitive per used material in MTL order; colours and alpha; shared vertices; 16-bit indices; `asset.copyright`; two runs give the same bytes; the ledger entry is inserted, and replaced in place on a second run; `--check` passes after a run and fails after a byte of the GLB or a ledger field changes; errors: wrong source hash, missing source (the message names the archive), a piece in two parts, a part without a piece, an undefined material, a bad recipe |
| `test/convert-models.test.ts` (real sources) | when `assets/incoming` holds the four sources: `--check` passes on the project's files. Without them the test is skipped with a reason that says so |
| `test/assets-real-models.test.ts` | the four new models are read and prepared without warnings: triangles 2,796 / 832 / 784 / 1,028; the tank has the parts `body` and `Turret` with 2,252 and 544 triangles; each building has one part |
| `test/play-unit-models.test.ts` | the new rules of `listedModels` and the table: every id names a unit type of the match data and a manifest model of the right kind |
| `test/play-structures.test.ts` | on `NullEngine`, with a model built from a GLB of the test helper: one copy per structure, the copy's matrix and colour, growth above the first capacity, the four errors, `setFogTexture` reaches every material of the model and `dispose` clears it; without models the meshes are the ones of today |

Browser checks (main session, with screenshots): the asset sheet reaches `DONE` with eight models; the tank's turret turns around the turret ring and nothing of the hull turns with it; the buildings stand inside their footprints with the front towards the camera; a watch match of seed 4 ends at tick 6,314 with winner 1 and final hash 2581276989; in a match with fog a remembered structure is darker than one in view.

### 11.7 As built and checked (2026-12-07)

Built by a workflow of 9 coding agents (2 builders in sequence, 3 reviewers, 3 sceptics, 1 fixer) and checked by the main session. The reviewers reported 15 findings; the sceptics confirmed 7 and refuted 8; all 7 are fixed, each with a test where a test could catch it.

| Topic | As built |
|---|---|
| Files | `tools/lib/obj-reader.mjs` (276 lines), `tools/convert-models.mjs` (546), `tools/lib/ledger-file.mjs` (the ledger update that `make-demo-models.mjs` had, now shared by both tools; the demo models are byte-identical), `assets/conversions.json` |
| The four GLB files | `tank-zsky/tank.glb` 132,868 bytes (2,796 triangles: body 28 pieces and 2,252 triangles, `Turret` 14 pieces and 544 triangles, pivot (0, 0.21, -0.39)); `radio-station-zsky/radio-station.glb` 44,304 bytes (832); `quarter-zsky/quarter.glb` 42,672 bytes (784); `storage-zsky/storage.glb` 37,468 bytes (1,028). Hashes: `public/assets/ledger.json` |
| Vertex merge | Corners merge when the position index is the same and the unit normal, rounded to 32-bit floats, is the same value (not the same `vn` index) |
| `asset.copyright` | `<author>, <licence>`, for example "Zsky (https://www.patreon.com/Zsky), CC-BY-4.0" |
| `--check` | Needs the sources. Without them it stops with the missing-source error; the test of the real sources is then skipped with a reason that lists the missing files |
| A part that takes every piece | The root node `Body` then has no mesh. Not reached by the four recipes |
| Number pattern | The first pattern took quadratic time on a long digit string (a reviewer measured 2.9 s for 80,000 digits and 11.7 s for 160,000). The fixed pattern is linear (measured by the main session: 0.6 ms for 200,000 digits, 6.4 ms for 4 million); error messages cut a long value |
| `createStructures` | A fifth error: a model that already serves another structures part (Babylon.js ignores a second plugin of the same name without an error). Two structure types may share one model. `fog-plugin.ts` exports `MATCH_FOG_PLUGIN_NAME` for this check |
| `listedModels` | Lines are `{ typeId, modelId, drawer }` with `drawer` = `{ part: 'vehicle', kind }` or `{ part: 'structure' }` |
| Benchmark page | `models=1` now draws scout cars and tanks as models (the table gives the tank a model), and loads the three building models without drawing them. The numbers of section 10.9 (150 Humvees) are from the build before this change |
| Asset sheet | One-line labels; the label sits at the model's real horizontal reach; the first view is fitted in perspective (before, the last row was cut off). With eight models nothing overlaps at 800 x 839 and 1500 x 1000 (seen). By the fixer's projection script nothing overlaps from 1024 x 768 up, and at 800 x 600 two labels of far rows touch the next row by 1 to 3 pixels |
| Team colour | The tank's `tint` at strength 0.55 gave three dark, similar tanks (dark blue, olive, brown) on the sheet, because the model's greens are dark. Now the material `Green_SuperTank` is painted: the tank shows the army colour with dark green patches |
| Building yaw | -90 degrees for all three: the radio station's door and ladder and the storage's door are on the file's +Z side; the quarter is symmetric |

Checked by the main session on the final build (source hash `8a6d5a9372de`):

- 810 tests pass, 0 skipped (768 before this work); both type-checks, the purity check, `check-assets` (8 models, 8 ledger entries, 8 files), `convert-models --check` and the build pass.
- Asset sheet: `DONE`, eight models, no warning, no console error. The tank's turret turns around the turret ring; the hull, the tracks and the lights on the hull front stay (two pictures: [a](../assets/evidence/asset-sheet-tank-zsky-turret-a-2026-12-07.jpg), [b](../assets/evidence/asset-sheet-tank-zsky-turret-b-2026-12-07.jpg); [whole sheet](../assets/evidence/asset-sheet-eight-models-2026-12-07.jpg)).
- Watch match of seed 4: 6,314 ticks, winner 1, final hash 2581276989, the values from before this work; `state().models` lists the six models. Pictures of the same match: [built-in shapes](evidence/play-page-blue-base-built-in-shapes-2026-12-07.jpg) (`models=0`), [models, blue base](evidence/play-page-blue-base-real-models-2026-12-07.jpg), [models, red base](evidence/play-page-red-base-real-models-2026-12-07.jpg).
- `models=0`: the built-in shapes are drawn and `state().models` is empty.

Not checked in a browser:

- **A remembered structure drawn by a model.** Two tries to scout the other base in a match with fog failed (the scouts were destroyed before they saw a structure). What is known: the unit test on `NullEngine` (defines and mask on every material, also after a batch grows); in a browser match with fog the own headquarters is drawn with the fog code compiled in and at full brightness, while the map origin is dark, so the mask is read at the copy's world position; the darkening line is the terrain's.
- Frame time with the new models. Later that day the cost of forced frames was measured for the soldier, Humvee and tank models (section 12.10); the frame time on screen and the cost of the truck and of the building models are still not measured.

Open:

- Soldiers: the file is not downloaded (the host answers with a bot check). Done later that day: the developer downloaded the file by hand (section 12).
- The dark base slab is larger than the quarter (2.9 x 1.6 tiles on a 3 x 3 slab) and shows as a black square around it.
- The jeep (1,942 triangles) and the pickup (1,820) of the same pack would give the scout car and the harvester the same look as the tank, at about a quarter and a fifth of the triangles of the Humvee and of the truck. Done later that day: section 13.

## 12. Soldiers: a skinned model with the project's own clips and weapons (contract, 2026-12-07)

Goal: the match draws both infantry types as a real, animated model. The downloaded soldier has no weapon and one standing clip that comes from Mixamo; the project does not ship that clip. So the conversion tool makes two files from the one download: the same body with the project's own clips (idle, walk, fire) and a rifle, or a rocket launcher, made of boxes.

### 12.1 Source file (measured on 2026-12-07)

| Fact | Value |
|---|---|
| File | "Soldier" by J-Toastie, `https://poly.pizza/m/9wbCF0iWpu`, CC BY 3.0. The file host answers command-line requests with a bot check, so the developer downloaded the file by hand |
| On disk | `assets/incoming/soldier-jtoastie/soldier.glb`, 720,836 bytes, SHA-256 `68ad28b700b7b1b79688a19c03e7234e3e8a63c992749184ef743103d865fb5e` |
| Format | GLB version 2 written by FBX2glTF v0.9.7, no extension; the reader gives no warning |
| Content | 51 nodes; one mesh node `Soldier` (scale 14.71, turned by -90 degrees around x) with 15 primitives and 15 materials without textures; 4,757 triangles and 9,488 vertices (the site says 3,346 triangles); every vertex has a normal, texture coordinates, 4 joints and 4 weights |
| Skin | one skin with 40 joints named `mixamorig:<Name>`; the root joint is `mixamorig:Hips`; every joint has scale 1 |
| Rest pose | a T-pose, 2.10 units tall (y 0.006 to 2.103), arms from x -0.98 to 0.99; the front is +Z, the left hand is at +X |
| Animation | one, named `mixamo.com`, 6.917 s, 41 channels (40 rotations, 1 translation), 6,847 keys |
| Materials | `Jacket` (1,021 triangles), `Silver`, `Pants` (559), `shoe_shade1`, `shoe_shade2`, `Shirt`, `skin`, `laces`, `Belt`, `Buttons`, `Eyes`, `balaclava`, `Hair`, `Vest`, `Vest2` |

### 12.2 Clips and weapons (`tools/lib/soldier-rig.mjs`)

Written by the main session and checked by eye on frames drawn from the baked clips. Agents add tests; they do not change poses, clips or weapon shapes.

```js
export const SOLDIER_KINDS = ['rifle', 'rocket'];
export const SOLDIER_FPS = 30;
/** Clips and weapon of a soldier of `kind` for the skeleton of `asset` (a parsed glTF file with joints named "mixamorig:<Name>"). */
export function buildSoldier(asset, kind); // { animations, weapon: { joint, parts: [{ name, color, positions, normals, indices }] }, report }
```

- `animations`: `idle` (33 frames), `walk` (14), `fire` (12), in that order, in the shape of the reader's `GltfAnimation`: a translation channel for the hips and a rotation channel for every joint the clip turns, `LINEAR`, keys at `frame / 30` seconds; the last key repeats the first.
- `weapon.joint`: the node index of the joint that carries the weapon (`mixamorig:RightHand` for the rifle, `mixamorig:Spine2` for the launcher). `weapon.parts`: one per material (`Weapon_Gun`, `Weapon_Wood`, `Weapon_Tube`) with a linear colour, positions and unit normals in model space for the rest pose (three numbers per vertex, four vertices per box face) and counter-clockwise triangles.
- A clip says where the weapon is; a two-bone solver then puts the wrists on it and gives each hand one fixed turn against the weapon, so a weapon that is rigid to a hand does not slip.
- Measured with the downloaded file: rifle 72 triangles (144 vertices), launcher 60 triangles (120 vertices). The right hand is on its place in every frame; the left hand of the rifleman stays up to 0.112 units short (the arm is that much too short). Lowest point of a baked frame: -0.008 to 0.005. First and last frame of every clip differ by at most 1.2e-7.
- Errors: an unknown kind; a skeleton without the root joint `mixamorig:Hips`, with a joint before its parent, with a joint scale other than 1, or without a joint that a clip or weapon names.

### 12.3 Soldier conversions (`tools/convert-models.mjs`, `tools/lib/gltf-asset-writer.mjs`)

`assets/conversions.json` gets a second form of recipe. A recipe has either the OBJ form of section 11.3 (`source.obj`, `parts`) or this form (`source.glb`, `soldier`); a mix is an error.

```json
{
  "id": "soldier-rifle-jtoastie",
  "source": {
    "glb": "soldier-jtoastie/soldier.glb",
    "glbSha256": "68ad28b700b7b1b79688a19c03e7234e3e8a63c992749184ef743103d865fb5e",
    "page": "https://poly.pizza/m/9wbCF0iWpu"
  },
  "output": "models/soldier-rifle-jtoastie/soldier-rifle.glb",
  "soldier": "rifle",
  "ledger": { "title": "Soldier with a rifle", "author": "J-Toastie", "source": "https://poly.pizza/m/9wbCF0iWpu", "licence": "CC-BY-3.0", "licenceUrl": "https://creativecommons.org/licenses/by/3.0/", "downloaded": "2026-12-07", "changes": "<what the conversion and the game change>" }
}
```

- Two recipes: `soldier-rifle-jtoastie` (above) and `soldier-rocket-jtoastie` (`"soldier": "rocket"`, output `models/soldier-rocket-jtoastie/soldier-rocket.glb`, title "Soldier with a launcher"). `source.glb` is relative to the incoming folder, with the path rules of section 11.3; `source.page` is an http(s) URL.
- Source check: the SHA-256 of the file is compared before it is parsed. A missing file is an error that names the page, says that the file must be downloaded there by hand (the host refuses command-line clients), and gives the folder and the file name it must have. The tool never downloads.
- The source is read with the project's reader (`parseGlb`). Each of these is an error: a reader warning (the tool would drop data without saying so); not exactly one skin; not exactly one node with a mesh, or that node does not use the skin; an image; a vertex colour; a primitive without normals, joints or weights.
- Output, through a new module `tools/lib/gltf-asset-writer.mjs` that writes a parsed asset back to a GLB with `tools/lib/glb-writer.mjs`:
  - `asset`: `version` "2.0", `generator` "tools/convert-models.mjs", `copyright` = the ledger's author and licence.
  - Nodes: all nodes of the source in the same order, with their names, children and translation, rotation and scale; the same scene roots; the same mesh and skin on the mesh node.
  - Mesh: the source primitives in order, each with `POSITION`, `NORMAL`, `JOINTS_0`, `WEIGHTS_0` and its index list. Texture coordinates are dropped. Then one primitive per weapon part: positions `p_mesh = inverse(W_rest(joint) x inverseBind(joint)) x p`, normals turned by the same matrix and scaled to length 1, `JOINTS_0` = (number of the weapon joint in the skin's joint list, 0, 0, 0), `WEIGHTS_0` = (1, 0, 0, 0). A weapon joint that is not in the skin's joint list is an error.
  - Component types: positions, normals and weights 32-bit floats; joints unsigned bytes when every joint number is below 256, else unsigned shorts; indices 16-bit up to 65,535 vertices in the primitive, else 32-bit.
  - Materials: the source materials in order (name, base colour factor, metallic and roughness factors, emissive factor, alpha mode and cutoff, double-sided), then the weapon materials (name, colour, `metallicFactor` 0, `roughnessFactor` 1).
  - Skin: the joints and the inverse bind matrices of the source.
  - Animations: only the three of `buildSoldier`, in its order. The source's own animations are not written.
  - The same inputs give a byte-identical file.
- The ledger entries are written as in section 11.3. `--check` covers these recipes too.
- Expected: `soldier-rifle.glb` has 4,829 triangles and 17 materials, `soldier-rocket.glb` 4,817 triangles and 17 materials; both have 40 joints and the animations `idle`, `walk`, `fire` with durations 32/30, 13/30 and 11/30 seconds; the reader gives no warning; `flattenSkinned` of an output with its animations removed gives the source's rest pose plus the weapon in the rest pose.

### 12.4 Manifest: `heightTiles`, entries, unit table

- New key `heightTiles` (a number above 0, same upper limit as `lengthTiles`), allowed only for `kind: "infantry"`. A model has exactly one of `lengthTiles` and `heightTiles`; the type gets `lengthTiles: number | null` and `heightTiles: number | null`. With `heightTiles` the model is scaled so that its reference pose is that many tiles tall; with `lengthTiles` as before (the larger horizontal side).

```json
{ "id": "soldier-rifle-jtoastie", "file": "models/soldier-rifle-jtoastie/soldier-rifle.glb", "kind": "infantry", "heightTiles": 1.05, "yawDegrees": 0, "teamColor": { "mode": "materials", "materials": ["Jacket", "Pants"] }, "animations": { "idle": "idle", "walk": "walk", "fire": "fire" } },
{ "id": "soldier-rocket-jtoastie", "file": "models/soldier-rocket-jtoastie/soldier-rocket.glb", "kind": "infantry", "heightTiles": 1.05, "yawDegrees": 0, "teamColor": { "mode": "materials", "materials": ["Jacket", "Pants"] }, "animations": { "idle": "idle", "walk": "walk", "fire": "fire" } }
```

`heightTiles`, `yawDegrees` and `teamColor` are set by eye; no test pins them (as built, `heightTiles` is 1.3: section 12.10). `UNIT_MODEL_IDS` gets `infantry_rifle: 'soldier-rifle-jtoastie'` and `infantry_rocket: 'soldier-rocket-jtoastie'`.

### 12.5 Prepared skin (`src/render/assets/prepare.ts`, plain data)

A model is animated when its kind is `infantry`, the file has a skin, and the manifest names at least one clip. Every other model is prepared as before.

```ts
export type ClipName = 'idle' | 'walk' | 'fire';
export type PreparedClip = {
  readonly name: ClipName;
  /** First frame of the clip in PreparedSkin.matrices. */
  readonly start: number;
  /** Frames, both ends included. */
  readonly frames: number;
};
export type PreparedSkin = {
  /** Joints of the skin: the bones of the render skeleton. */
  readonly joints: number;
  /** Frames per second: SKIN_FPS = 30. */
  readonly fps: number;
  /** The clips that the manifest names, in the order idle, walk, fire. */
  readonly clips: readonly PreparedClip[];
  /** Frames of all clips together. */
  readonly frames: number;
  /**
   * frames x (joints + 1) x 16 numbers. For each frame: per joint the column-major matrix that takes a vertex of
   * the bind pose (ModelGroup.positions) to the fitted model space at that frame, then one identity matrix. This
   * is the layout of Babylon.js's baked vertex animation data (one more matrix than bones).
   */
  readonly matrices: Float32Array;
};
// PreparedModel gains:  skin: PreparedSkin | null
// ModelGroup gains:     joints: Float32Array | null   (4 joint numbers per vertex)
//                       weights: Float32Array | null  (4 weights per vertex)
```

- Groups of an animated model: `positions` and `normals` are the file's own bind-pose values in the file's axes (computed normals when the file has none); `joints` and `weights` as in the file; colours, team modes and merging as in section 10.2. `parts` is the body alone. Static meshes of such a file are not shown and give a warning, as today.
- Reference pose: frame 0 of the first clip of `clips`. `PreparedModel.size` is the extent of the reference pose after the fit; `triangles` counts every group.
- Frames of a clip: `round(duration x fps) + 1`, frame `f` sampled at `min(f / fps, duration)`.
- Matrix of joint `j` at time `t`: `F x W_j(t) x inverseBind_j`, where `W_j(t)` is the joint's world matrix with the clip applied (the mesh node's own transform is not applied, as glTF says) and `F` is the fit: the axis map and yaw of section 4, the scale from `heightTiles` or `lengthTiles`, and an offset that puts the lowest point of the reference pose on y = 0 and its horizontal centre on the origin. As a column-major matrix with scale `s`: columns `(-s sin, 0, s cos, 0)`, `(0, s, 0, 0)`, `(s cos, 0, s sin, 0)`, `(offset, 1)`.
- The fit holds a mirror, as for static models: the index lists stay as they are (section 4).
- Limits, each an error with the model id: more than 128 joints; a clip of more than 600 frames; a clip that the manifest names and the file lacks (the message lists the file's clips); a skinned primitive without joints or weights; more than one skin in use.
- The geometry module (`src/assets/gltf`) may get one new exported function for the joint matrices `W_j x inverseBind_j` of a pose; nothing that exists there changes its behaviour.

### 12.6 Skinned batches (`src/render/assets/batch.ts`, `model.ts`)

```ts
// ModelBatch gains:
/** Per copy: first frame, last frame, frame offset, frames per second (Babylon.js's instanced baked-animation settings). null for a model without a skin. The caller writes it and sets `changed`. */
readonly clipSettings: InstanceBuffer | null;

// LoadedModel gains:
export type ModelAnimation = {
  readonly fps: number;
  readonly clips: readonly PreparedClip[];
  /** Moves the animation time of every batch of the model by `dtMs` milliseconds. */
  advance(dtMs: number): void;
};
readonly animation: ModelAnimation | null;
```

- For a model with a skin, built as `src/render/units/infantry.ts` does it today for the built-in soldier: one Babylon.js `Skeleton` with `joints` bones (identity matrices, no parents); one `BakedVertexAnimationManager` whose texture comes from `new VertexAnimationBaker(scene, skeleton).textureFromBakedVertexData(matrices)`; the time starts at one period and stays in [period, 2 x period), where period = least common multiple of the clips' frame counts, divided by `fps` (the shader treats the first loop apart).
- Each mesh of such a model: `matricesIndices` and `matricesWeights` from the group, `mesh.skeleton`, `mesh.numBoneInfluencers = 4`, `mesh.bakedVertexAnimationManager`; its instance buffers are the part's matrices, the clip settings (kind `bakedVertexAnimationSettingsInstanced`, 4 floats) and the colour buffer of its team mode. Shadows follow the animation (the shadow pass reads the same manager).
- `dispose()` also disposes the skeleton, the manager and its texture. A model without a skin has `animation: null`, its batches have `clipSettings: null`, and nothing else about it changes.
- The clip settings of one copy are written by one shared function (today `writeClipSettings` in `infantry.ts`): first frame = `clip.start`, last frame = `clip.start + clip.frames - 1`, frame offset = `phase x (clip.frames - 1)`, frames per second.

### 12.7 Infantry in the match (`src/render/units/infantry.ts`, `src/render/match/unit-models.ts`)

```ts
/** The feed kinds that createInfantry draws; only these can be drawn by an infantry model. */
export const INFANTRY_KINDS: readonly number[];
/** Models by feed kind (KIND_INFANTRY_*). A kind without an entry is drawn by its built-in shape. */
export type InfantryModels = ReadonlyMap<number, LoadedModel>;
export function createInfantry(ctx: RenderContext, feed: UnitFeed, models?: InfantryModels): Promise<RenderPart>;
```

- A kind with a model: one batch (`createBatch(name, feed.capacity, bounds)`); per soldier one copy: the upright matrix of today with scale 1 (the model has its size from the manifest), the yaw of today (the aim while attacking, else the facing), the clip of its state (idle, moving, attacking give `idle`, `walk`, `fire`) with the soldier's phase, and the owner's colour. Once per frame the part calls `animation.advance(dtMs)` of each model it draws.
- Errors when the part is created: a model for a kind that `infantry.ts` does not draw; a model whose kind is not `infantry`; a model without a skin (`animation` is null); a model that lacks one of the clips `idle`, `walk`, `fire`; a model with more than one part.
- A kind without a model keeps the built-in soldier, which draws exactly what it draws today. The built-in skeleton, its baked texture and its material are made only when a kind needs them.
- `unit-models.ts`: `UnitModels` gains `readonly infantry: InfantryModels`; a line of `listedModels` for an infantry type has the drawer `{ part: 'infantry', kind }`; `loadUnitModels` needs the manifest kind `infantry` and all three clip names for it, checked before any download.
- Match page: `createInfantry(ctx, feed, unitModels?.infantry)`; `window.__play.state().models` lists vehicles, then infantry, then structures, each group in table order. Benchmark page: with `models=1` the infantry kinds are drawn by their models too.
- Health bars, selection rings and hit tests keep their sizes.

### 12.8 Asset sheet

An animated model plays its clips on the sheet: copy `i` of its row plays clip `i mod (number of clips)` (for the soldiers: USA idle, China walk, Soviet fire), and the page advances the animation every frame. A model without a skin is shown as today.

### 12.9 Tests

| File | Covers |
|---|---|
| `test/soldier-rig.test.ts` | on a small skinned asset with Mixamo joint names built in the test, and on the downloaded file when it is there (skipped with a reason otherwise): clip names, frame counts, key times, the loop (first key = last key), unit quaternions, neighbouring keys on the same side; the weapon's joint, part names, vertex and triangle counts, unit normals, outward winding; the same input gives the same numbers; every error of section 12.2 |
| `test/gltf-asset-writer.test.ts` | an asset written and read back with `parseGlb` equals the input: nodes, mesh attributes, joints and weights (byte and short forms), index widths, materials, skin, animations; two runs give the same bytes |
| `test/convert-models.test.ts` | soldier recipes in a temporary folder with a small skinned GLB of the test helper: the output's nodes, materials, skin and the three clips; the source's own animation is gone; the weapon primitives follow their joint (a baked frame moves a weapon vertex exactly as its joint moves); the errors of section 12.3; a recipe that mixes both forms; the real sources `--check` test covers the soldier too |
| `test/assets-real-models.test.ts` | the two soldier models are read and prepared without warnings: triangles 4,829 and 4,817; 40 joints; clips idle (start 0, 33 frames), walk (33, 14), fire (47, 12); one part; a painted group of 1,580 triangles (`Jacket` and `Pants`) |
| `test/assets-prepare.test.ts` | the prepared skin of a small asset against hand-computed matrices (fit, yaw, joint, inverse bind), `heightTiles` against `lengthTiles`, frame counts, the reference pose on the ground and centred, groups with joints and weights in bind space, every error and limit of section 12.5; a model without clips in the manifest is prepared as before |
| manifest tests | `heightTiles`: allowed for infantry only, exactly one of the two keys, range |
| `test/render-model-batch.test.ts` | on `NullEngine`: a skinned model's meshes have the skeleton, 4 bone influencers, the manager and the settings buffer; `advance` moves the manager's time and keeps it in [period, 2 x period); `dispose` leaves no skeleton, texture or mesh; a static model has no settings buffer |
| `test/play-infantry.test.ts` (new) | on `NullEngine`: a kind with a model draws one copy per soldier with the matrix, clip settings and colour of section 12.7; the errors; without models the built-in meshes are the ones of today |
| `test/play-unit-models.test.ts` | the infantry lines of the table and the new rules |

Browser checks (main session, with screenshots): the asset sheet shows both soldiers playing idle, walk and fire with the weapon in the hands; a watch match of seed 4 ends at tick 6,314 with winner 1 and final hash 2581276989; soldiers in a match walk, stand and fire with their team colour and cast shadows; `models=0` draws the built-in soldiers.

### 12.10 As built and checked (2026-12-07)

Built by a workflow of 9 coding agents (3 builders in sequence: tools, plain data, render; 3 reviewers; 2 sceptics; 1 fixer) and checked by the main session. The reviewers reported 8 findings; the sceptics confirmed 5 and refuted 3; all 5 are fixed.

| Topic | As built |
|---|---|
| Files | `tools/lib/soldier-rig.mjs` (534 lines), `tools/lib/gltf-asset-writer.mjs` (140), `tools/convert-models.mjs` (772, both recipe forms), `src/render/assets/prepare-skin.ts` (278), `src/render/units/baked-clips.ts` (61) |
| The two GLB files | `soldier-rifle-jtoastie/soldier-rifle.glb` 512,852 bytes, 4,829 triangles (body 4,757, rifle 72); `soldier-rocket-jtoastie/soldier-rocket.glb` 502,520 bytes, 4,817 triangles (body 4,757, launcher 60). Both: 17 materials, 40 joints, the clips `idle`, `walk`, `fire` with 33, 14 and 12 frames, no clip named `mixamo.com`, no reader warning. Hashes: `public/assets/ledger.json`. Two runs of the tool give the same bytes |
| Size in the game | `heightTiles` is **1.3**, not the 1.05 of section 12.4: at the normal zoom of a match a soldier of 1.05 tiles was too small to read |
| Launcher in the fire clip | The first fire clip of the rocket soldier lifted the launcher. The launcher's geometry is rigid to the chest joint, so the right hand left the drawn launcher by up to 0.024 units, and the report still said 0.000 (review finding). The report now measures each wrist against the drawn weapon, and the clip no longer lifts or turns the launcher against the chest (the launcher moves with the hips): the right hand is at 0.000 in all three clips |
| Left hand of the rifleman | It stays 0.111 (idle), 0.112 (walk) and 0.069 (fire) units short of its place on the rifle: the arm is that much too short for the pose. The model is 2.10 units tall |
| Skin code | In a new file, `src/render/assets/prepare-skin.ts`; `prepare.ts` exports its types again. It exports `SKIN_FPS` (30), `MAX_SKIN_JOINTS` (128) and `MAX_CLIP_FRAMES` (600) |
| `modelScale(entry)` | A new helper in `manifest.ts` that gives `{ by: 'length' or 'height', tiles }`; every reader of a model's size uses it |
| Geometry module | The one new export is `jointMatrices(asset, skin, pose)` |
| Clip settings | The shared writer, the period rule and the time step are in a new module, `src/render/units/baked-clips.ts` (`writeClipSettings`, `clipCycleSeconds`, `advanceClipTime`), which the batch, the infantry part and the asset sheet use. A negative or non-finite time step is an error |
| Baked texture | 164 x 59 texels for a soldier (41 matrices of 4 texels in a row, 59 frames). Period: the least common multiple of 33, 14 and 12 is 924 frames, 30.8 s |
| Weapon normals | Turned by the inverse transpose of the matrix of section 12.3, then scaled to length 1. For the soldier file, whose matrix is a turn with one even scale, this is the same direction |
| `source.glb` | Must have at least one folder before the file name (`<download folder>/.../<file>.glb`), so that the missing-file error can name the folder and the file |
| Writer | It also refuses a primitive with texture coordinates or vertex colours, and joints without weights or weights without joints. The tool removes the texture coordinates itself and says how many. Node transforms, emissive colour, alpha mode, alpha cutoff and the double-sided flag are left out of the file when they have the glTF default value |
| Extra errors | A skin that no mesh node of the scene uses; a node that is out of range or reached twice in the scene. `createInfantry` lists every missing clip name |
| `heightTiles` on a model without clips | The static path is scaled so that its fitted height is `heightTiles` |
| `demo-soldier` | Its manifest entry names `idle`, so it is now an animated model too (5 joints, 61 frames). It keeps `lengthTiles` 0.45 |
| Asset sheet | Ten rows did not fit one column: the labels of far rows covered the next row. The rows now stand in blocks of five, side by side; a label stays on one line up to 460 pixels (changed again in section 13.3: at most two blocks). Every copy starts its clip at phase 0. The label place of an animated model comes from skinning every frame |
| Benchmark page | `models=1` draws all four unit kinds of the scene as models. With fog on (the default) and without `bench=1` the page draws only the units that player 0 can see (250 of 500 at the start); with `bench=1` it draws all 500 |

The 8 review findings:

- Confirmed and fixed (5): the launcher in the fire clip (above); four gaps in tests (the border between byte and short joint numbers; the 16-bit index border at 65,535 vertices; a winding check that passed with every weapon normal pointing inwards; a wrong-hash test that could not see a parse before the hash check).
- Refuted (3): the rig ignores a transform on a node above the hips (not in the contract's error list; the downloaded file has none); a recipe that mixes both forms reports one problem and stops (the contract asks for one line per problem, not for all problems at once); labels of far rows overlap on the asset sheet with ten models (real, but section 12.8 does not cover the layout; the main session then changed the layout, see the table).

Checked by the main session on the final build (source hash `6021d8c01b66`):

- 851 tests pass, 0 skipped (810 before this work); both type-checks, the purity check, `check-assets` (10 models, 10 ledger entries, 10 files), `convert-models --check` (6 models) and the build pass.
- Clips by eye, on frames drawn from the baked clips by a throwaway software renderer: [rest pose](../assets/evidence/soldier-rest-pose-2026-12-07.png), [rifle soldier](../assets/evidence/soldier-rifle-clip-frames-2026-12-07.png), [rocket soldier](../assets/evidence/soldier-rocket-clip-frames-2026-12-07.png).
- Asset sheet in a view of 1024 x 768 (the saved picture is scaled to 800 x 600): `DONE`, ten models, no console error, no label on a model, every model in the first view ([whole sheet](../assets/evidence/asset-sheet-ten-models-2026-12-07.jpg)). The three copies of a soldier play idle, walk and fire with the weapon in the hands ([three clips](../assets/evidence/asset-sheet-soldier-rifle-three-clips-2026-12-07.jpg), [walk, close](../assets/evidence/asset-sheet-soldier-walk-close-up-2026-12-07.jpg)).
- Watch match of seed 4 with `models=1`: 6,314 ticks, winner 1, final hash 2581276989, the values from before this work; `state().models` lists eight models (Humvee, tank, truck, two soldiers, three buildings). With `models=0`: the same result, and the built-in shapes are drawn. Soldiers in the match walk, stand and fire in their army colour and cast shadows that follow the animation ([picture](evidence/play-page-real-soldiers-2026-12-07.jpg)).

Cost of a frame, measured on the development laptop (Apple M4 Max) with the benchmark scene and all 500 units drawn (the page with `bench=1`): 100 rifle soldiers, 100 rocket soldiers, 150 scout cars and 150 tanks, which is 2,606,200 model triangles in one colour pass. The control is `models=0` (shapes built in code): same page, same seed, same canvas (2048 x 1536). Run order: shapes, models, models, shapes, twice for the 8 back-to-back runs and once for the 4 paced runs; the order was fixed, not random. Raw data, every frame of the 12 runs: [unit-models-render-cost-runs-2026-12-07.json](evidence/unit-models-render-cost-runs-2026-12-07.json). Record with method and computed summary: [unit-models-render-cost-2026-12-07.json](evidence/unit-models-render-cost-2026-12-07.json); the script: [unit-models-render-cost-method-2026-12-07.js](evidence/unit-models-render-cost-method-2026-12-07.js).

| Measure (milliseconds per frame) | Shapes | Models | Runs per arm |
|---|---|---|---|
| Frames back to back: frame function plus a one-pixel read, mean | 2.99 (runs 2.58 to 3.25) | 5.27 (runs 5.22 to 5.33) | 4 of 600 frames |
| Frames back to back: the same, p95 | 4.72 | 5.77 | 4 of 600 frames |
| Frames back to back: smallest GPU time of a run (mean of the 4 runs) | 1.23 | 4.07 | 4 of 600 frames |
| Frames back to back: mean GPU time | 3.18 | 5.19 | 4 of 600 frames |
| Frames back to back: frame function alone (the page's JavaScript and the command encoding), mean | 0.40 | 0.37 | 4 of 600 frames |
| Paced at 42 to 48 frames per second: frame p50 | 4.63 | 6.09 | 2 of 480 frames |
| Paced: frame p95 | 6.70 | 12.75 | 2 of 480 frames |
| Paced: GPU time p50 | 4.79 | 5.68 | 2 of 480 frames |
| Paced: GPU time p95 | 8.74 | 11.96 | 2 of 480 frames |
| 1 animation frame per second (the page's own GPU timer), p50. Not comparable with the rows above: the particle systems were not active | 3.9 and 4.0 | 16.3 and 13.6 | 2 of about 10 frames |

- The app window was covered or not in view, so the page's own frame-time benchmark is not valid, and **the frame time on screen is not measured**. The numbers are costs of frames that the measurement script forces. A run is the unit; the frames inside a run are not independent.
- A first set of runs was wrong and is not in the table: without `bench=1` the page drew only the units in view (250 at the start), not 500. A checker of this document found it. The record keeps those runs, marked (2.99 ms against 3.70 ms).
- Measured: with frames back to back a frame costs 2.28 ms more with models, a factor of 1.76. Every one of the 4 model runs is above every one of the 4 shape runs; the exact two-sided permutation test on the run means gives p = 0.029, the smallest value that 4 runs against 4 can give (a description of these 8 runs, not a designed test). A forced frame has 108 draw calls with shapes and 93 with models; the frame function alone shows no clear difference.
- Inferred: on this laptop a forced frame of 500 units as real models stays below 16.7 ms at the median and at the p95. This does not show that the frame time on screen does: 8 frames of the 4 paced runs took 0.14 to 0.59 s (both arms; the cause was not measured), and they spoil the p99 of those runs.
- Inferred: the GPU work for the models is between 1.6 times (mean GPU time) and about 3 times (smallest GPU time of a run: a factor of 2.9 to 3.3) the work for the shapes. A weaker GPU may miss 60 frames per second with these models where the shapes pass; no weaker GPU was measured. Lighter models are the likely fix, not tested: the Humvee (8,148 triangles) gives 47% of the model triangles of the scene, the soldiers 37%. A share of the triangles is not a share of the cost: the shadow passes draw every unit again, and the soldiers are animated in the vertex shader.
- One observation, not a benchmark: for a short time the page was animated at the rate of the display, and in 3.0 s it drew 360 frames with models and all 500 units (GPU time about 7.2 ms per frame).

Not checked:

- The frame time on screen with models (the gate measure of the spike), and any other machine or browser.
- A remembered structure drawn by a model (as in section 11.7).
- The cost of the truck and of the building models: the benchmark scene has no harvester and no structures.
- The GPU clock, and what a covered app window does to the forced frames.

Open:

- Soldiers of one group overlap in tight columns (seen in a match). My reading, not checked: a soldier is now 1.3 tiles tall, and the spacing of the simulation was made for smaller shapes.
- `demo-soldier`: remove it from the manifest, or give it `heightTiles`.
- The game has no credits screen yet. CC BY needs the authors' names shown: Zsky, J-Toastie, madtrollstudio. The ledger holds the texts.
- The 11 Sketchfab models are on hold (sign-in needed).

## 13. Jeep and pickup in place of the Humvee and the truck (2026-12-07)

The developer asked for this swap after the cost measurement of section 12.10. Goal: one look for all vehicles (the pack of the tank) and lighter models. Built by the main session; reviewed by agents (section 13.5).

### 13.1 Source files (measured on 2026-12-07)

Both are in "Vehicles Pack" by Zsky (CC BY 4.0), the archive of section 11.1, folder `Military_Vehicles_LP/OBJ`.

| File | Bytes | SHA-256 | Triangles | Pieces | Materials | Size x, y, z |
|---|---|---|---|---|---|---|
| `Jeep.obj` | 143,260 | `bb80ad93…db153100` | 1,942 | 34 | 8 | 2.039, 2.330, 4.556 |
| `Jeep.mtl` | 1,542 | `4546367d…d636cff9` | | | | |
| `Scout_Car.obj` (a pickup truck) | 129,334 | `d0bffa2e…82e525b5` | 1,820 | 28 | 7 | 1.936, 2.228, 4.431 |
| `Scout_Car.mtl` | 1,383 | `fa66e4b3…be4c27a6` | | | | |

- The front of both models is the file's +Z side, as for the tank: the jeep's headlights are at z = +2.24 and its spare can and tail lights at about z = -1.9; the pickup's headlights are at z = +1.78 and its bed at z from -2.59 to -0.12 (a reviewer measured this; I saw the same in the browser).
- Materials of the jeep (triangles): `DarkGreen_Jeep` 570, `DarkBlue_Jeep` 740, `Black_Jeep` 452, `LightGreen_Jeep` 120, `Orange_Jeep` 24, `GasTank_Jeep` 20, `White_Jeep` 12, `Windows_Jeep` 4. Of the pickup: `Black_ScoutCar` 1,312, `DarkGreen_ScoutCar` 234, `Gray_ScoutCar` 184, `Orange_ScoutCar` 48, `CarHandle_ScoutCar` 24, `Windows_ScoutCar` 10, `DarkRed_ScoutCar` 8.

### 13.2 What changed

| Where | Change |
|---|---|
| `assets/conversions.json` | Two recipes of the OBJ form without parts: `jeep-zsky` (`Jeep.obj`, output `models/jeep-zsky/jeep.glb`, ledger title "Jeep") and `pickup-zsky` (`Scout_Car.obj`, output `models/pickup-zsky/pickup.glb`, ledger title "Scout Car", the author's own name for the model) |
| The two GLB files | Written by `node tools/convert-models.mjs`: `jeep.glb` 99,284 bytes, 1,942 triangles, 8 materials; `pickup.glb` 95,040 bytes, 1,820 triangles, 7 materials. Hashes: `public/assets/ledger.json`. The six earlier outputs are unchanged: the tool gives them the SHA-256 that they had before |
| `public/assets/models.json` | `jeep-zsky`: vehicle, `lengthTiles` 1.5, `yawDegrees` 0, paint `DarkGreen_Jeep` (570 triangles). `pickup-zsky`: vehicle, `lengthTiles` 1.9, `yawDegrees` 0, paint `DarkGreen_ScoutCar` (234 triangles). The lengths are those of the models they replace. Set by eye; no test pins them |
| `src/render/match/unit-models.ts` | `UNIT_MODEL_IDS`: `vehicle_scout` is `jeep-zsky`, `harvester` is `pickup-zsky` |
| Humvee and truck | They stay in the manifest, in the ledger and on the asset sheet. No code of the match uses them. They are kept because the three factions will need different vehicles |
| Sizes after the fit (length x width x height, tiles) | Jeep 1.5 x 0.67 x 0.77; pickup 1.9 x 0.83 x 0.96; for comparison the tank 2.3 x 0.94 x 0.81 and a soldier 1.3 high. The lowest point of both is on the ground |

### 13.3 Asset sheet layout

With 12 models the sheet of section 12.10 (blocks of five rows) had three blocks, and the labels of neighbour blocks overlapped. Now:

- The layout is a module of its own without Babylon.js, `src/render/asset-sheet/layout.ts` (`computeLayout`), with tests. The page loads the models first, because the layout needs their sizes.
- Up to five rows stand in one block; more rows are split evenly over two blocks, side by side, 7 tiles apart, with the same far edge.
- Between the centres of two rows there is room for the reach of the first row, its label (0.3 + 2.6 tiles), the reach of the next row, and the ground that the height of the next row covers on screen (height x tangent of the camera's angle from the vertical). So a tall building no longer stands in the label of the row behind it.
- A label shows the author's name without a web address in brackets (the ledger keeps it), so a label is at most about 350 pixels wide.

### 13.4 Tests

| File | Covers |
|---|---|
| `test/asset-sheet-layout.test.ts` (new, 6 tests) | one or two blocks and the split of the rows; the spacing of copies and blocks; the exact room between two rows; a tall next row moves the rows apart; both blocks start at the far edge and every row and label is inside the sheet; no rows is an error |
| `test/play-unit-models.test.ts` | the table and `loadUnitModels` with the jeep and the pickup; the batch test takes its expectations from the groups of the models (mesh names, one painted group and one that keeps its colours, the instance colour only on the painted group); a new test keeps the tint mode covered with the Humvee, which no model of the table uses any more |
| `test/assets-real-models.test.ts` | a new test: triangles (1,942 and 1,820), one part, two groups, the painted triangles (570 and 234), no warnings |

### 13.5 As built and checked

Review: a workflow of 3 agents (2 reviewers, 1 sceptic for the reviewer that had findings). The reviewer of the assets and tests found no defect; it checked the hashes, the licence, every triangle corner of both GLB files against the OBJ files (5,826 and 5,460 corners, 0 differences), the front of both models, and 11 changes to copies of the code, of which the tests caught 10 (the one not caught is a turned `yawDegrees`, which no test pins by design). The reviewer of the render side reported 2 findings on the asset sheet, and the sceptic confirmed both: the labels of the two blocks overlapped at the far rows, and tall buildings stood in the label of the row behind them. Both are fixed by section 13.3.

Checked by the main session on the final build (source hash `d3edc408c7b3`):

- 859 tests pass, 0 skipped (851 before this work); both type-checks, the purity check, `check-assets` (12 models, 12 ledger entries, 12 files), `convert-models --check` (8 models) and the build pass.
- Asset sheet in a view of 1024 x 768 (the saved pictures are scaled to 800 x 600): `DONE`, twelve models, no console error from the sheet. A script in the page compared the rectangles of the labels and read the pixels under each label: no label overlaps another, no label is cut by the window, every label is on one line, and at most 0.7% of the pixels under a label belong to a model ([picture](../assets/evidence/asset-sheet-twelve-models-2026-12-07.jpg)). In a view of 800 x 600 no label overlaps another, the label of the last row is cut by the right edge of the window, and up to 3.7% of the pixels under a label belong to a model.
- The jeep and the pickup in the three army colours: the body takes the army colour, the front points where the tank's gun points ([jeep](../assets/evidence/asset-sheet-jeep-zsky-2026-12-07.jpg), [pickup](../assets/evidence/asset-sheet-pickup-zsky-2026-12-07.jpg)).
- In a match (seed 4, paused at tick 620): four pickups at the blue base, in the army colour, on the ground, with shadows ([picture](evidence/play-page-pickup-harvesters-2026-12-07.jpg)). In the benchmark scene: jeeps next to tanks ([picture](evidence/render-bench-jeeps-and-tanks-2026-12-07.jpg)).
- Watch match of seed 4 with `models=1`: 6,314 ticks, winner 1, final hash 2581276989, the values from before this work; `state().models` lists `jeep-zsky`, `tank-zsky`, `pickup-zsky`, the two soldiers and the three buildings. With `models=0`: the same result.

Cost of a frame, jeep against Humvee, measured as in section 12.10 (forced frames, all 500 units of the benchmark scene, development laptop). The page got 13 to 18 real animation frames per second before a run and 3 to 13 after it, far below the rate of the display, so its own frame-time benchmark is not valid; my reading, not checked, is that the app window was not in view. Control: the same build with `vehicle_scout` set to the Humvee (source hash `5aceb49f4c51`); the jeep build had the source hash `c255aa7b61b2`, which differs from the final build only in the asset sheet. Both arms ran in one session; run order Humvee, jeep, jeep, Humvee, twice for the 8 back-to-back runs and once for the 4 paced runs, fixed, not random. Record: [scout-jeep-render-cost-2026-12-07.json](evidence/scout-jeep-render-cost-2026-12-07.json); every frame of the 12 runs: [scout-jeep-render-cost-runs-2026-12-07.json](evidence/scout-jeep-render-cost-runs-2026-12-07.json).

| Measure (milliseconds per frame) | Humvee | Jeep | Runs per arm |
|---|---|---|---|
| Frames back to back: frame function plus a one-pixel read, mean | 5.30 (runs 5.16 to 5.37) | 4.35 (runs 4.18 to 4.47) | 4 of 600 frames |
| Frames back to back: the same, p95 | 5.73 | 4.73 | 4 of 600 frames |
| Frames back to back: mean GPU time | 5.21 | 4.21 | 4 of 600 frames |
| Frames back to back: smallest GPU time of a run (mean of the 4 runs) | 4.06 | 3.16 | 4 of 600 frames |
| Paced at 45 to 52 frames per second: frame p50 | 6.04 | 5.65 | 2 of 480 frames |
| Paced: frame p95 | 12.99 | 10.38 | 2 of 480 frames |
| Paced: GPU time p50 | 5.63 | 5.38 | 2 of 480 frames |
| Paced: GPU time p95 | 13.01 | 9.95 | 2 of 480 frames |

- Measured: with frames back to back a frame costs 0.95 ms less with the jeep, 18% less. Every one of the 4 jeep runs is below every one of the 4 Humvee runs; the exact two-sided permutation test on the run means gives p = 0.029, the smallest value that 4 runs against 4 can give (a description of these 8 runs, not a designed test).
- Measured: the scene has 2,606,200 model triangles in one colour pass with the Humvee and 1,675,300 with the jeep (36% less); the last timed frame has 93 draw calls with the Humvee and 98 with the jeep. The jeep is drawn as two meshes and the Humvee as one; 5 more draw calls fit one more mesh in the colour pass and in each of the 4 shadow passes (a reading, not counted per pass).
- Measured: the Humvee arm repeats section 12.10: 5.30 ms here, 5.27 ms there. The state of the machine was not the same in the two sessions (6 real animation frames per second before a run there, 13 to 18 here), which weakens comparisons between them.
- Inferred: the frame time fell by 18% while the model triangles fell by 36%. The two arms also differ in draw calls, materials and one texture, so this gives no cost per triangle. With the jeep a forced frame costs 4.35 ms against 2.99 ms for the built-in shapes of section 12.10; the shapes were not measured again in this session.
- In the paced runs 5 frames took 0.14 to 0.46 s (both arms). The time went into the frame function, not into the wait for the GPU; why is not known. Only the p50 and the p95 of these runs are used.

Not checked:

- The frame time on screen (the gate measure of the spike), and any other machine or browser.
- The cost of the pickup against the truck: the benchmark scene has no harvester.

Open:

- The jeep has no gun, and the scout car shoots (the Humvee had none either).
- The sizes of the vehicles against the soldiers are set by eye: a soldier (1.3 tiles) is taller than a jeep (0.77).
- The asset sheet is made for a view of 1024 x 768 or larger. My estimate, not tested: it stays readable up to about 16 models (a sheet about 50 tiles deep).

## 14. Eight Sketchfab models on the asset sheet: Look A and Look B (contract, 2026-12-07)

Goal: the developer chooses an art direction by eye. The asset sheet shows the 8 readable models of the shortlist ([asset-shortlist.md](../assets/asset-shortlist.md) sections 4 and 9) next to the 12 models of the library, in the game's light and in the three army colours. No unit of a match changes: `src/render/match/unit-models.ts` stays as it is.

### 14.1 Source files (measured on 2026-12-07)

The developer approved the download; the files were downloaded on 2026-12-07 from Sketchfab's download API as GLB files (the 1024-pixel texture variant where Sketchfab offered 4096). They lie in the git-ignored folder `assets/incoming/sketchfab/<folder>/`. Every one is CC BY 4.0 (`http://creativecommons.org/licenses/by/4.0/`). The three models by ToporEnterprise (B4, B6, B7) need `KHR_materials_pbrSpecularGlossiness`, which the reader does not implement, so they are out of scope.

| # | Folder / file | Bytes | SHA-256 | Triangles | Materials | Images used as base colour (other images) | Reader warnings |
|---|---|---|---|---|---|---|---|
| A1 | `a1-abrams-gsr19891/low_poly_abrams_free_model.glb` | 12,947,264 | `0cc62ca8…0c614f0c14` | 15,586 | 2 | 2 PNG 1024² (2 normal, 2 metallic-roughness) | metallic-roughness textures, sampler settings, `TANGENT`, texture coordinate sets above 0 |
| A2 | `a2-bradley-gsr19891/low_poly_m2_bradley_free_model.glb` | 13,283,232 | `9c586d0c…de0023d36` | 16,591 | 2 | 2 PNG 1024² (2 normal, 2 metallic-roughness) | as A1 |
| A3 | `a3-t72-vitlabs/t-72_main_battle_tank_-_low_poly_v1.glb` | 4,139,684 | `cec34391…21dbe1b68` | 5,820 | 3 | 2 PNG 1024², 1 palette PNG 512² (3 normal, 2 metallic-roughness) | metallic-roughness and occlusion textures, sampler settings, `TANGENT` |
| B1 | `b1-m1-abrams-galuppo/m1_abrams.glb` | 131,448 | `6c926f63…dde760a36` | 1,542 | 2 | 1 PNG 64² palette texture | `KHR_materials_specular`, sampler settings |
| B5 | `b5-t80b-galuppo/t-80b.glb` | 157,408 | `77b16f6f…cf89ebd0` | 2,267 | 1 | 1 PNG 64² palette texture | as B1 |
| B8 | `b8-lazar3-polyte/low_poly_lazar_3_multipurpose_fighting_vehicle.glb` | 726,044 | `39257b51…7bc1427` | 8,675 | 11 flat colours | none | `KHR_materials_emissive_strength` |
| C1 | `c1-soldier-oliveira/low_poly_soldier_-free.glb` | 1,617,660 | `aeb15d9a…866ec93bc` | 1,432 | 1 | 1 PNG 1024² | sampler settings. One skin, 5 animations |
| C2 | `c2-factory-kifir/factory_low-poly.glb` | 12,540,304 | `be6441cc…7b7b24c6` | 6,776 | 4 | 4 JPEG 1024² (4 normal, 4 metallic-roughness) | metallic-roughness and occlusion textures, sampler settings, `TANGENT` |

The full hashes are in `assets/conversions.json`. Most of the bytes are textures that the game does not show (metallic-roughness, occlusion) or that it would show at a cost that the repository cannot carry (normal maps): the library is public and its model files are committed.

### 14.2 A third recipe form: a GLB copied with fewer textures (`tools/convert-models.mjs`)

```json
{
  "id": "abrams-gsr19891",
  "source": { "glb": "sketchfab/a1-abrams-gsr19891/low_poly_abrams_free_model.glb", "glbSha256": "<hex>", "page": "https://sketchfab.com/3d-models/…" },
  "output": "models/abrams-gsr19891/abrams.glb",
  "maxTextureSize": 512,
  "ledger": { "title": "Low Poly Abrams Free Model", "author": "…", "source": "<the page>", "licence": "CC-BY-4.0", "licenceUrl": "http://creativecommons.org/licenses/by/4.0/", "downloaded": "2026-12-07", "changes": "…" }
}
```

- A recipe with `maxTextureSize` has this form; with `soldier`, the form of section 12.3; else the OBJ form of section 11.3. Keys of two forms in one recipe are an error. `source` has the keys and rules of section 12.3. `maxTextureSize` is an integer from 1 to 4096.
- Source check as in section 12.3: the hash is compared before the file is parsed; a missing file names the page and says that the tool never downloads.
- The tool reads the source with `parseGlb` and writes a new GLB with `tools/lib/gltf-asset-writer.mjs`. What the output keeps: every node (name, children, translation, rotation, scale, mesh, skin), the scene roots, every mesh and primitive (positions, normals, index lists, joints and weights), every material's factors (base colour, metallic, roughness, emissive, alpha mode and cutoff, double-sided), the skins and the animations.
- What it drops, and says so in its summary line: every normal and emissive texture; every image that no material uses as its base colour texture; the texture coordinates of a primitive whose material has no base colour texture. What the reader drops already (section 3) stays dropped.
- Base colour textures: an image whose width or height is above `maxTextureSize` is halved, with each new pixel the rounded mean of 2 x 2 old pixels (the sRGB values, not linear light), until both sides fit, and stored as a PNG (`tools/lib/png.mjs`). Only 8-bit grey, RGB or RGBA PNG files without a palette, with even sides at each step, can be halved; any other image above the limit is an error. Images that fit are copied byte for byte.
- Optional `dropMeshes`: names of meshes to leave out. Each name must match exactly one mesh; a node that showed a dropped mesh keeps its place in the tree without a mesh or a skin; the other meshes are numbered again. Added after the first look: the soldier file holds a holster mesh about 7 units below the feet, which made the soldier a sixth of its height on the sheet (the height fit measures every vertex).
- Errors: a vertex colour (the writer does not write them); a primitive without normals; a reader warning in the output. The tool reads its own output again and fails if the reader warns: the library file must say everything that it holds.
- The writer (section 12.3) now writes images (`bufferView`, `mimeType`), one texture per image without a sampler, `baseColorTexture` on a material, and `TEXCOORD_0`. It still refuses a normal or emissive texture and vertex colours. A soldier recipe still sets the texture coordinates to null before it writes, so its output does not change.
- Ledger: as in section 11.3. `changes` says what was dropped and halved, and that the game scales and colours the model.
- New option `--only <id>[,<id>…]`: convert or check only those recipes (an unknown id is an error). The reason: in a clone the raw downloads are missing, and the 8 new sources are on one machine only; `--check --only` checks the new files where their sources are. Without `--only` the tool works as before, so `convert-models --check` in a clone fails as section 4 of the handoff says.

The 8 recipes (`maxTextureSize` 512 where every base colour texture can be halved, else 1024):

| # | id | Output | `maxTextureSize` |
|---|---|---|---|
| A1 | `abrams-gsr19891` | `models/abrams-gsr19891/abrams.glb` | 512 |
| A2 | `bradley-gsr19891` | `models/bradley-gsr19891/bradley.glb` | 512 |
| A3 | `t72-vitlabs` | `models/t72-vitlabs/t72.glb` | 512 |
| B1 | `m1-abrams-galuppo` | `models/m1-abrams-galuppo/m1-abrams.glb` | 1024 (64² texture) |
| B5 | `t80b-galuppo` | `models/t80b-galuppo/t80b.glb` | 1024 (64² texture) |
| B8 | `lazar3-polyte` | `models/lazar3-polyte/lazar3.glb` | 1024 (no texture) |
| C1 | `soldier-oliveira` | `models/soldier-oliveira/soldier.glb` | 512 |
| C2 | `factory-kifir` | `models/factory-kifir/factory.glb` | 1024 (JPEG: the project has no JPEG decoder) |

Gate for the shipped files: each at most about 4 MB; the sizes are reported in section 14.6.

### 14.3 Manifest and sheet (as built)

- `public/assets/models.json`: 8 new entries. Tanks `lengthTiles` 2.3 (as `tank-zsky`), the Bradley and the Lazar 2.2; the soldier `heightTiles` 1.3 with its clips `idle` (`rig|idle -loop`) and `walk` (`rig|walk -loop`), the file's own clips (it has no fire clip); the factory a `building` of 4 tiles (a row of four buildings with a chimney: at 3.4 tiles, the size of the radio station, its buildings looked like toys). Army colour: `tint` 0.55 for the textured models, `materials` for the Lazar (its two greens `Tamno_Zelena.001` and `Svijetlo_Zelena.001`). `yawDegrees`, set by eye against the gun of `tank-zsky`: 90 for the T-72, the M1 and the T-80B, 0 for the others, -90 for the factory (as the other buildings). No turret part: the turrets of these files are not split off (open).
- Order of the manifest, which is the order of the sheet: three blocks of 7, 7 and 6 rows. In each block the far rows hold models of the game today and the near rows, which get the most pixels, hold the shortlist: block 1 demo tank, demo soldier, tank, jeep, then Look A (A1, A2, A3); block 2 pickup, radio station, quarter, then Look B (B1, B5, B8 and the Humvee B2); block 3 storage, both soldiers, then the truck B3 (Look B) and the two models for both looks (C1, C2).
- `src/render/asset-sheet/page.ts`: the label of a shortlist model starts with a coloured tag, "Look A", "Look B" or "A and B" (a table in the page; the shortlist numbers are not data of the game). Labels have two lines: the tag and the title, then author, licence and triangles (one line was up to 560 pixels wide with the long titles). The legend says which rows are which.
- `src/render/asset-sheet/layout.ts`: more than 5 rows stand in `max(2, ceil(rows / 7))` blocks (`MAX_BLOCK_ROWS` 7), rows split evenly; so up to 14 rows give two blocks as before, 20 rows give three. `LABEL_DEPTH` is 6.5 tiles (was 2.6 for one line). Two blocks of 10 rows were tried first: the sheet was so deep that the labels of the far rows filled their row pitch and hid the models, and labels of the two blocks overlapped.

### 14.4 Marks

Rule 1 of the handoff: national and maker's marks are removed before a model draws a unit in the game. This work edits no texture: it lists what it sees on the sheet (section 14.6) for the developer.

### 14.5 Tests

| File | Covers |
|---|---|
| `test/convert-models.test.ts` | the copy form with a small textured GLB: what is kept and dropped, a texture halved twice with the exact pixel values, an image that fits copied byte for byte and the same bytes twice, `dropMeshes`, a JPEG and an odd-sided PNG above the limit, the hash check, a missing source, a bad recipe, `--only`; `--check --only` on the 8 project files when their sources are on the machine |
| `test/gltf-asset-writer.test.ts` | an asset with a base colour texture and texture coordinates is written and read back equal; normal and emissive textures and vertex colours are still refused |
| `test/asset-sheet-layout.test.ts` | up to 14 rows give two blocks; 15 to 29 rows give 3 to 5 blocks of at most 7; 20 rows: every block starts at the far edge, the room of section 13.3 between rows, every label inside the sheet |
| `test/assets-real-models.test.ts` | the new models: triangles, groups, no warnings (it reads every model of the manifest already) |

Section 4 of the handoff changes: the test count, `check-assets` (20 models) and the source hash. The simulation results must not change.

### 14.6 As built and checked

Built by one session; not reviewed by other agents (open).

Shipped files (written by `node tools/convert-models.mjs --only <the 8 ids>`; hashes in `public/assets/ledger.json`):

| id | Bytes | Triangles | Textures kept |
|---|---|---|---|
| `abrams-gsr19891` | 1,796,900 | 15,586 | 2 PNG, 1024 halved to 512 |
| `bradley-gsr19891` | 1,876,420 | 16,591 | 2 PNG, 1024 halved to 512 |
| `t72-vitlabs` | 1,316,180 | 5,820 | 2 PNG halved to 512, 1 PNG 512 as it is |
| `m1-abrams-galuppo` | 120,752 | 1,542 | 1 PNG 64 |
| `t80b-galuppo` | 142,940 | 2,267 | 1 PNG 64 |
| `lazar3-polyte` | 680,204 | 8,675 | none |
| `soldier-oliveira` | 1,094,692 | 1,420 (the holster's 12 dropped) | 1 PNG, 1024 halved to 512 |
| `factory-kifir` | 2,367,180 | 6,776 | 4 JPEG 1024 as they are |
| **Total** | **9,395,268** | | |

The 8 sources hold 45,543,044 bytes. The largest file is the factory (2.4 MB, its JPEG files cannot be halved without a JPEG decoder).

Marks seen in the base colour textures (rule 1 of the handoff: to be removed before a model draws a unit; nothing was edited):

- A1 Abrams: a unit emblem (an animal head) twice; bumper codes ("A-45" and "35" with a small triangle); triangle and chevron tactical marks.
- A2 Bradley: a white star in a square with a line of small text under it (a national mark); triangle tactical marks with a "1"; a stencilled "A".
- A3 T-72, C1 soldier, C2 factory: none seen (the T-72 at 512 pixels, the factory's four textures at 1024).
- B1 M1 Abrams, B5 T-80B: 64-pixel palette textures, so no mark can be in them; none seen on the models.
- B8 Lazar: flat colours, no texture; no flag or text seen up close. It is a real Serbian vehicle (shortlist section 4).
- Names: the titles name real vehicles (Abrams, Bradley, T-72, T-80B, Lazar 3), as the Humvee and M939 labels already do. Units drawn by them need generic names (rule 1).

Checked by this session on the final build (source hash `dd9e80889775`), Node 26.6:

- 870 tests: 868 pass, 0 fail, 2 skipped (the two that need the raw downloads of the Zsky and J-Toastie sources). In a clone without `assets/incoming/` the new test of `--check --only` skips too: 867 pass, 3 skipped. Before: 859.
- Both type-checks, both purity checks; `check-assets`: 20 models, 20 ledger entries, 20 files; `convert-models --check --only <the 8 ids>`: OK, 8 models; `convert-models --check` without `--only` still fails with `source file ... not found` for the first OBJ recipe, as section 4 of the handoff expects.
- Simulation unchanged: `bench/match.ts --seed 4` gives 6,314 ticks, winner 1, final hash 2581276989; match gate 20 of 20; engine hashes `6c4ba2a8afb6…` and `19f51f1a9224…`. Watch match in the browser: `DONE: elimination, winner 1`, tick 6314, final hash 2581276989, no console error, `play-report` verdict `equal (and equals runMatch)`.
- Asset sheet in a view of 1024 x 768 (Chromium in the app's browser pane): `DONE`, 20 models, no reader or prepare warning, no console error. A script compared the 20 label rectangles: no overlap, none outside the window, at least 27 pixels between labels side by side ([picture](evidence/asset-sheet-twenty-models-2026-12-07.jpg), scaled to 800 x 600). Each new model was also seen alone (`?model=<id>`) in its three colours, front against the tank's gun.

Not checked or not done:

- No pixel check under the labels (section 13.5 did one); by eye, labels hang close above the next row's models in the far rows. No check at 800 x 600.
- At 1024 x 768 the models of the sheet are small (a tank about 30 pixels long); `?model=<id>` or the wheel shows them large. The sheet is near its limit: more models need another way to show them (my estimate).
- The turrets of the new tanks are not split off, so they do not turn. No new model draws a unit of a match. Frame cost not measured: A1 and A2 have 15,586 and 16,591 triangles, twice the Humvee that already doubled the GPU time (spike log).
- Normal maps are dropped on all files; the realistic look would gain from them at close range, at a cost in bytes.
- The sizes, yaws and paint choices are set by eye; no test pins them.

## 15. Look A in the match: T-72, soldier and factory (contract, 2026-12-07)

The developer chose Look A (spike log, late night of 2026-12-07). The CTO session mapped the roles: tank → A3 T-72 V1 (lighter than the Abrams, no marks, a turret node of its own); rifle soldier and rocket soldier → C1 soldier, armed; factory → C2 factory. The scout car (jeep), the harvester (pickup), the headquarters and the barracks keep their models. The Abrams and the Bradley draw nothing in a match (their textures carry marks, section 14.6).

### 15.1 Gate

| Gate | Pass |
|---|---|
| Table | `UNIT_MODEL_IDS`: `vehicle_tank` → `t72-vitlabs`, `infantry_rifle` → `soldier-rifle-oliveira`, `infantry_rocket` → `soldier-rocket-oliveira`, `factory` → `factory-kifir`; the other four lines unchanged |
| Tank | The T-72 file is drawn with its top detail level only (`*_LOD0` meshes, 3,494 triangles); its turret and gun turn to the aim around the pivot of the file's `Turret` node |
| Soldiers | Both soldiers have the clips idle, walk and fire and a weapon rigid to a joint, made by the project's own boxes (section 12.2): the rifle in the right hand, the launcher on the right shoulder |
| Factory | The factory fits its 3 x 3 footprint (the structures part refuses a larger model) |
| Names | Nothing that a player reads names real hardware. The labels of the match (`TYPE_LABELS`: Tank, Rifleman, Rocket soldier, Factory, …) are already generic; the model titles show only on the developer's asset sheet |
| Simulation | Unchanged: match of seed 4 6,314 ticks, winner 1, final hash 2581276989; match gate 20 of 20; both engine hashes; the watch match in the browser equal to Node |
| Tests | Tests that fail without the change: the table, the T-72's parts and triangles, the weapon of the copy form, the soldiers' clips and weapon materials |
| Look | Seen in a watch match of seed 4 at normal speed and in the benchmark scene with `models=1`; one screenshot in `docs/spike/evidence/` |

### 15.2 Changes

- `assets/conversions.json`, recipe `t72-vitlabs`: `dropMeshes` lists the ten `*_LOD1` and `*_LOD2` meshes. The file then holds the top detail level only. Its manifest entry gets `"parts": { "turret": "Turret" }`. The `Turret` node carries the `Gun` node, so the gun turns with it; the gun does not tilt (the game has no elevation).
- The copy form (section 14.2) gets an optional `weapon`: `{ "kind": "rifle" | "rocket", "joint": "<node name>", "origin": [x, y, z], "turns": [["x" | "y" | "z", degrees], …] }`. The weapon's boxes are those of section 12.2 (`tools/lib/soldier-rig.mjs`, now exported as `weaponParts(kind)`) in the weapon's own axes (+z muzzle, +y up, origin at the grip or at the shoulder point). The tool turns them by `turns`, moves them to `origin` (model space of the rest pose) and adds them as skinned primitives rigid to `joint`, with one untextured material per weapon part, as section 12.3 does (`weaponPrimitives`). The joint must be in the skin's joint list. The weapon goes into the mesh of the first skinned node that uses that skin.
- Two copy recipes from the C1 file replace `soldier-oliveira`: `soldier-rifle-oliveira` (rifle in `hand_R_022`) and `soldier-rocket-oliveira` (launcher on `chest_03`). Both drop the holster (section 14) and the knife in the hand (`hand_knife_soldier_0`). The file's own clips are used; the project writes no clip for this skeleton. Manifest: `idle` = `rig|idle -loop`, `walk` = `rig|walk -loop`, `fire` = `rig|idle -loop` (the file has no fire clip; its other clips are a jump, a knife stab and a run).
- `factory-kifir`: `lengthTiles` 3 (the footprint).
- `src/render/match/unit-models.ts`: the four lines of the table.

### 15.3 Not in this step

- Clips of the project's own for the C1 skeleton (aim, recoil, hands on the weapon): the rifle is carried in the right hand as the file's clips move it; the left hand does not hold it.
- Health bars, rings and the hit test: they use the simulation's radius and footprint. The new models are fitted to the same lengths and heights as the models they replace (tank 2.3 tiles, soldier 1.3 tiles tall, factory the 3-tile footprint), so these marks fit as well as before; they were not changed.

### 15.4 As built and checked (2026-12-07)

Built by one session; not reviewed by other agents (open). This section replaces two lines of section 14.6: the T-72 file now holds 3,494 triangles (1,139,692 bytes), and `soldier-oliveira` is gone, replaced by the two armed soldiers.

| Shipped file | Bytes | Triangles | Note |
|---|---|---|---|
| `t72-vitlabs/t72.glb` | 1,139,692 | 3,494 | top detail level; turret part 1,014 (turret 690, gun 324) |
| `soldier-rifle-oliveira/soldier-rifle.glb` | 1,095,780 | 1,432 | body 1,360 (holster and knife dropped), rifle 72 on `hand_R_022` |
| `soldier-rocket-oliveira/soldier-rocket.glb` | 1,094,648 | 1,420 | launcher 60 on `chest_03` |
| `factory-kifir/factory.glb` | 2,367,180 | 6,776 | unchanged; `lengthTiles` 3 |

The 21 library files hold 13,044,876 bytes; the 9 files made from the Sketchfab downloads 10,314,516.

Checked on the final build (source hash `182508a4e526`), Node 26.6:

- 873 tests: 871 pass, 0 fail, 2 skipped (870 before). In a clone without `assets/incoming/`: 870 pass, 3 skipped. Tests that fail on the old table: the four tests of `test/play-unit-models.test.ts` that name the table's models (now the T-72, the two armed soldiers and the factory), the T-72 tank test (its turret part), and `test/assets-real-models.test.ts` "Look A in the match" (T-72 parts and triangles, the soldiers' clips, weapon materials, height). New in `test/convert-models.test.ts`: the weapon of the copy form (each weapon vertex at the place that `weaponParts` gives, through the skin at rest, within 1e-5) and its errors.
- Both type-checks, both purity checks, `check-assets` 21 models, `convert-models --check --only <the 9 copy recipes>` OK; without `--only` it fails with `source file ... not found` as before. The J-Toastie soldiers' clips and weapons are built by the same code as before (`weaponOf` calls the shared `weaponGeometry` with the same arguments), but their sources are not on this machine, so their bytes were not converted again.
- Simulation unchanged: match of seed 4 6,314 ticks, winner 1, final hash 2581276989; match gate 20 of 20; engine hashes `6c4ba2a8afb6…` and `19f51f1a9224…`. Watch match in the browser on the final build: `DONE: elimination, winner 1`, tick 6314, final hash 2581276989, `state().models` lists `t72-vitlabs`, both `-oliveira` soldiers and `factory-kifir`; `play-report` `equal (and equals runMatch)`; no console error.
- Seen at normal speed (`/play.html?watch=1&seed=4`, paused at 2:47): a blue T-72 and blue soldiers in front of the red base, the red factory on its slab ([picture](evidence/play-page-look-a-t72-soldiers-factory-2026-12-07.jpg)). Benchmark scene with `models=1`: T-72s, soldiers and jeeps, `RUNNING`, no error. Asset sheet: 21 models, `DONE`, no label overlaps another at 1024 x 768; the T-72's turret turns around its ring.

Cost of a frame, Look A against the table of before (record: [look-a-render-cost-2026-12-07.json](evidence/look-a-render-cost-2026-12-07.json)). Method: the forced-frame script of section 12.10 (`unit-models-render-cost-method-2026-12-07.js`, part A, unchanged), back-to-back protocol (120 warm-up and 600 timed frames), all 500 units of `/render.html?bench=1&units=500&seconds=600&models=1`. The two arms differ only in the table (control source hash `3074b5c42e24`); order control, Look A, Look A, control, control, Look A, Look A, control, fixed. Canvas 1024 x 768 (the browser pane emulated that size), not the 2048 x 1536 of section 12.10, so the numbers do not compare with that section. The pane got 2 to 3 real animation frames per second (not in view), so the frame time on screen is not measured.

| Measure (ms per frame) | Control (J-Toastie soldiers, Zsky tank) | Look A | Runs per arm |
|---|---|---|---|
| Frame function plus a one-pixel read, mean of run means | 5.44 (runs 5.01 to 5.79) | 3.66 (runs 3.28 to 4.01) | 4 of 600 frames |
| Same, p95 of the runs | 6.11 to 7.84 | 3.89 to 5.30 | 4 |
| GPU time, mean of run means | 5.85 (5.70 to 6.08) | 3.27 (2.75 to 3.59) | 4 |
| Model triangles in one colour pass | 1,675,300 | 1,100,600 | |
| Draw calls (last timed frame) | 98 | 98 | |

- Measured: a forced frame of the scene costs 1.8 ms less with Look A (33% less); every Look A run is below every control run.
- Inferred, not measured: most of the saving comes from the soldiers (200 x 4,8k triangles before, 200 x 1,4k now); the T-72 (3,494) is heavier than the Zsky tank (2,796). The new soldiers have 41 joints and up to 250 baked frames per clip (their idle is 8.3 s), so their animation data on the GPU is larger; it did not show in these runs.

Not done or not checked:

- Soldiers read as dark figures: their texture is mostly black, and the tint keeps dark parts dark (section 10.3), so the army colour shows little on them. A lighter texture or a painted part is a look decision for the developer.
- The rifle hangs in the right hand as the file's clips move it; the left hand does not hold it; firing plays the idle clip (no recoil). The launcher lies on the shoulder; the right hand does not hold it.
- The factory is a row of four buildings and a chimney, 3 x 0.9 tiles, on a 3 x 3 slab: much of the slab stays empty.
- The T-72's gun does not tilt; its turret pivot is the file's `Turret` node, checked by eye and by a test that it lies near the hull's middle, not against the drawing of the ring.
- Health bars, rings and the hit test are unchanged (section 15.3).
- Frame time on screen, real Chrome and Safari, another machine.
