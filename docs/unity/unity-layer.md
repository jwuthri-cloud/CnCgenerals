# Unity build: layout, model slots and the test round

Date: 2026-12-08. Status: [round-log.md](round-log.md) says how far the test rounds are; on this date nothing had run in Unity. This file is the contract for everyone who writes the Unity side of the game. The rules of the logic port are in [port-conventions.md](port-conventions.md).

## 1. How this code is written and tested

- The Unity code was first written without a Unity editor at hand: the editor runs only in a test round (point 3). Code that is written on a machine without Unity has not run when it is pushed.
- Three checks exist:
  1. **The logic and the game without an engine** (`unity/Assets/Rts/Core/` and `unity/Assets/Rts/Run/`) are built and run in CI on every push. The logic is compared with the TypeScript code (port-conventions, section 9): this check is exact. The game without an engine (section 7) plays whole matches in CI without a screen.
  2. **The Unity code** (`unity/Assets/Rts/Game/`, `Editor/`, `Tests/`) is compiled in CI against hand-written declarations of the Unity API that it uses (`dotnet/UnityStubs/`). This check finds C# faults. It does not prove that Unity has that API: a wrong declaration hides a wrong call.
  3. **A test round** on a machine with Unity: one command (section 6) opens the project in batch mode, runs the set-up, the tests and the pictures, and writes a report. The report comes back through git. Only this check is real for the Unity side.
- So every Unity type, member and command-line option that the code uses must be checked against Unity's documentation for Unity 6.3 (version 6000.3) when it is written, and declared in `dotnet/UnityStubs/` with the address of its documentation page in a comment.
- Target: Unity 6.3 LTS, the Universal Render Pipeline, the Mono back end, C# 9, .NET Standard 2.1.

## 2. Folders

```text
unity/
  Packages/manifest.json          the packages (section 3)
  Assets/Rts/Core/                the game logic, no engine references (assembly Rts.Core)
  Assets/Rts/Run/                 the game without an engine: section 7 (assembly Rts.Run, no engine references)
  Assets/Rts/Game/                the runtime side that needs Unity (assembly Rts.Game)
  Assets/Rts/Editor/              editor scripts: set-up, model slots, scenes, pictures, batch entry (assembly Rts.Editor)
  Assets/Rts/Tests/Editor/        edit-mode tests (assembly Rts.Tests.Editor)
  Assets/Rts/Tests/Play/          play-mode tests (assembly Rts.Tests.Play)
  Assets/Rts/Models/              the model files and the two lists of section 4; new models are dropped here
  Assets/StreamingAssets/Maps/    the map files, copied from maps/; the game reads them as bytes
  Assets/Rts/Generated/           prefabs, scenes and settings that the editor scripts make; not in git
  Report/                         what a test round writes; not in git on this branch
dotnet/UnityStubs/                declarations of the Unity API in use, for the CI compile check only
tools/unity/run.mjs               the test round (section 6)
tools/unity/sync-assets.mjs       copies the models and the maps of the browser build into unity/Assets/
```

- Unity writes a `.meta` file next to every file and folder under `Assets/`, and the folder `ProjectSettings/`. Nobody writes or edits these by hand. They are committed from the machine that has Unity, by the test round, after its checks (section 6).
- Scenes, prefabs, materials and settings assets are made by editor scripts, never by hand, and they live under `Assets/Rts/Generated/`.

## 3. Packages

`unity/Packages/manifest.json` names them. Unity fetches them from its own registry when it opens the project.

| Package | Why |
|---|---|
| `com.unity.render-pipelines.universal` | The render pipeline |
| `com.unity.cloud.gltfast` | Reads `.glb` and `.gltf` model files |
| `com.unity.test-framework` | The edit-mode tests and the command-line test run |
| `com.unity.inputsystem` | Keyboard and mouse |
| `com.unity.ugui` | The heads-up display |
| The built-in modules that the code needs (animation, image conversion, physics for picking, UI) | |

- Take, for each package, the version that Unity 6.3 ships or lists as verified, and a release that is at least 7 days old. No preview and no experimental version.
- No package from the asset store, no cloud service, no analytics package.

## 4. Model slots: how a model is replaced

The game draws every unit type and structure type with a model. Two JSON files under `unity/Assets/Rts/Models/` decide which one:

The free-source buildings (CC0 and CC-BY downloads) were removed on 2026-12-11; Codex buildings replace them: the headquarters uses `hq-codex`, the barracks `usa-training-ground-codex` and the factory `usa-vehicle-plant-codex`.

**`models.json`**: one entry per model file.

```json
{
  "models": [
    {
      "id": "tank-zsky",
      "file": "tank-zsky/tank.glb",
      "lengthTiles": 2.3,
      "yawDegrees": 0,
      "turret": "Turret",
      "teamMaterials": ["Green_SuperTank"]
    },
    {
      "id": "soldier-rifle-jtoastie",
      "file": "soldier-rifle-jtoastie/soldier-rifle.glb",
      "heightTiles": 1.3,
      "yawDegrees": 0,
      "teamMaterials": ["Jacket", "Pants"],
      "clips": { "idle": "idle", "walk": "walk", "fire": "fire" }
    }
  ]
}
```

| Field | Meaning | When it is left out |
|---|---|---|
| `id` | The name of the model in `units.json` | Required |
| `file` | The model file, relative to `Assets/Rts/Models/`. `.glb`, `.gltf` or `.fbx` | Required |
| `lengthTiles` or `heightTiles` | The size of the fitted model: its longer horizontal side, or its height, in tiles | The size comes from the unit type that uses the model: twice its body radius for a unit, its footprint for a structure |
| `yawDegrees` | The turn about the up axis that makes the model's front point along +x of the game | 0: the front of the file is its +z axis (the glTF rule) |
| `turret` | The name of the node that turns with the aim | No part turns |
| `teamMaterials` | The names of the materials that take the army colour | No material changes; the unit gets a ring in the army colour on the ground |
| `clips` | The animation clips for `idle`, `walk` and `fire` | The model stands still |

**`units.json`**: which model draws which type. The keys are the type names of the game data.

```json
{ "units": { "vehicle_tank": "tank-zsky", "infantry_rifle": "soldier-rifle-jtoastie" } }
```

To replace a model:

1. Put the new file (and its textures) in a new folder under `unity/Assets/Rts/Models/`.
2. Add an entry to `models.json`. Only `id` and `file` are required.
3. Point the unit type to the new `id` in `units.json`.
4. In Unity: menu **Rts > Models > Rebuild**. Or use the window **Rts > Models > Open Window**, which does steps 2 to 4 when a model is dragged on a slot.

The editor script `ModelPipeline` then makes one prefab per type under `Assets/Rts/Generated/Resources/Rts/Prefabs/`. Every type of the match data gets a prefab: a type that `units.json` does not name gets a plain box of its size.

- It measures the model (a skinned model in the first frame of its `idle` clip, or in its bind pose), scales it with one factor to the size of the entry, puts the centre of its horizontal box on the origin and its lowest point on the ground, and turns it by `yawDegrees`. The rules are those of the browser build (engine-trial-spec, appendix A.3), so the same file has the same size in both builds.
- A model that fails to load, or a missing file, gives a clear error with the `id`, and the type keeps a plain box of its size, so that one bad model never stops the game.
- Only models with a licence that allows the use may be added, and the licence is written into `public/assets/ledger.json` as for the models of the browser build. A model that was taken out of another game is not added to the repository.

### 4.1 Building parts, by node name

`ModelPipeline` reads these nodes in any model, by their exact names (the NOTES of the Codex buildings under `docs/art/`). They are the look only: nothing reaches the simulation.

| Node | What the game does |
|---|---|
| `Scaffold` | Hidden in the prefab; shown while the structure is under construction (`FeedStructures.construction` is not `COMPLETE`) |
| `Rubble` | Hidden in the prefab and kept hidden: the feed drops a structure when it dies, so there is no destroyed state to show yet |
| `Radar`, `Dish` | Turn slowly about the up axis (40 and 15 degrees per second) |
| `Fan`, `Fan1`, `Fan_1`, `Wheel_1`, any piece under `Fans` or `Wheels` | Turn about the thinnest side of their own mesh (fans 120, wheels 30 degrees per second) |
| `Crane`, `Door`, `Smoke`, `Turret` and `Gun` of a defence | Nothing yet: the match has no defence, and no particle setup is tied to a model node |

Only structures turn their parts, and only while they are in view. A hidden state node does not count in the measured size or the triangle count.

### 4.2 Structure models per faction

Only USA is playable today, so only its three match types are in `units.json`. The other rows are for design slice 3: map each structure type to its id when the type exists. Names from `docs/design/milestone-1.md`, 4.2.

| Faction | Structure | Model id | In `units.json` |
|---|---|---|---|
| USA | Headquarters | `hq-codex` | `headquarters` |
| USA | Training Ground | `usa-training-ground-codex` | `barracks` |
| USA | Vehicle Plant | `usa-vehicle-plant-codex` | `factory` |
| USA | Fuel Cell Array | `usa-fuel-cell-array-codex` | |
| USA | Flight Line | `usa-flight-line-codex` | |
| USA | Research Lab | `usa-research-lab-codex` | |
| USA | Missile Battery | `usa-missile-battery-codex` | |
| USA | Oil Well | `usa-oil-well-codex` | |
| USA | Glide Strike Silo | `usa-glide-strike-silo-codex` | |
| China | Headquarters | `china-hq-codex` | |
| China | Grid Station | `china-grid-station-codex` | |
| China | Infantry Hall | `china-infantry-hall-codex` | |
| China | Vehicle Works | `china-vehicle-works-codex` | |
| China | Drone Hangar | `china-drone-hangar-codex` | |
| China | Planning Bureau | `china-planning-bureau-codex` | |
| China | Cannon Tower | `china-cannon-tower-codex` | |
| China | Coal Mine | `china-coal-mine-codex` | |
| China | Swarm Launcher | `china-swarm-launcher-codex` | |
| Soviet | Headquarters | `soviet-hq-codex` | |
| Soviet | Muster Hall | `soviet-muster-hall-codex` | |
| Soviet | Tank Works | `soviet-tank-works-codex` | |
| Soviet | Rotor Pad | `soviet-rotor-pad-codex` | |
| Soviet | Engineering Bureau | `soviet-engineering-bureau-codex` | |
| Soviet | Crypto Farm | `soviet-crypto-farm-codex` | |
| Soviet | Gun Emplacement | `soviet-gun-emplacement-codex` | |
| Soviet | Siege Cannon | `soviet-siege-cannon-codex` | |
| Iraq | Headquarters | `iraq-hq-codex` | |
| Iraq | Forward Post | `iraq-forward-post-codex` | |
| Iraq | Infantry Camp | `iraq-infantry-camp-codex` | |
| Iraq | Motor Pool | `iraq-motor-pool-codex` | |
| Iraq | Jet Apron | `iraq-jet-apron-codex` | |
| Iraq | Staff College | `iraq-staff-college-codex` | |
| Iraq | Gun Post | `iraq-gun-post-codex` | |
| Iraq | Trade Bazaar | `iraq-trade-bazaar-codex` | |
| Iraq | Reserve Depot | `iraq-reserve-depot-codex` | |

The step `shot` of the test round also draws all of them in `unity/Report/building-grid.png`: one row per faction, its HQ first, at the camera angle and light of the model row, with the materials of the files (the in-match pictures show the game's look).

## 5. Names that the files share

| Name | Where | What |
|---|---|---|
| `Rts.Game.ModelManifest` | `Game/ModelManifest.cs` | Reads the two JSON files with `Rts.Sim.JsonValue`: `ModelManifest.Parse(string modelsJson, string unitsJson)`; `List<ModelEntry> models`; `ModelEntry Find(string id)`; `string ModelOf(string typeId)` (null when the type has no model) |
| `Rts.Game.ModelEntry` | `Game/ModelManifest.cs` | `id`, `file`, `float lengthTiles` (0 when absent), `float heightTiles` (0 when absent), `float yawDegrees`, `string turret` (null), `string[] teamMaterials` (empty), `string idleClip`, `walkClip`, `fireClip` (null) |
| `Rts.Game.UnitVisual` | `Game/UnitVisual.cs` | A component on the root of each generated prefab: `string typeId`, `string modelId`, `Transform turret`, `Renderer[] teamRenderers`, `int[] teamMaterialIndices` (same length: the material slot of each renderer that takes the army colour), `AnimationClip idle`, `walk`, `fire`, `bool placeholder`. `void SetTeamColor(Color color)` |
| `Rts.Editor.ProjectSetup.Apply()` | `Editor/ProjectSetup.cs` | Sets the project up, and can run again without harm: linear colour, a Universal Render Pipeline asset under `Assets/Rts/Settings/` (committed, so the project settings keep pointing at the same asset in every checkout; made only when missing) that is the default and the asset of every quality level, neutral company and product names, the Mono back end, the input system |
| `Rts.Editor.ModelPipeline.BuildAll()` | `Editor/ModelPipeline.cs` | Reads the two lists, makes the prefabs, returns `List<ModelBuildResult>` (`typeId`, `modelId`, `prefabPath`, `ok`, `error`, `triangles`, `sizeX`, `sizeY`, `sizeZ` of the fitted model in tiles: length along x, height, width along z) |
| `Rts.Editor.ModelPipeline.PrefabPath(string typeId)` | | `Assets/Rts/Generated/Resources/Rts/Prefabs/<typeId>.prefab`. The game loads it with `Resources.Load<GameObject>("Rts/Prefabs/<typeId>")` |
| `Rts.Editor.SceneBuilder.BuildModelRow()` | `Editor/SceneBuilder.cs` | Makes and saves `Assets/Rts/Generated/Scenes/ModelRow.unity`: flat ground, one sun with shadows, the prefab of every type of `units.json` in one row along x, in two army colours in turn, and a camera that sees the row. Returns the scene path |
| `Rts.Editor.Shots.Capture(Camera camera, int width, int height, string pngPath)` | `Editor/Shots.cs` | Draws the camera into a render target with sRGB colour and writes a PNG |
| `Rts.Editor.BatchEntry` | `Editor/BatchEntry.cs` | The static methods that the test round calls with `-executeMethod`: `Setup`, `Models`, `ModelRowShot`. Each one catches every exception, writes `Report/steps/<name>.json` (`{"step": "...", "ok": true, "seconds": 1, "error": "", "details": {...}}`), and ends the editor with exit code 0 when ok, 1 when not |
| Army colours | | `#2f6fe4` and `#d8433a` |
| Axes | | One tile is one Unity unit. Game x is Unity x, game y (the map's second axis) is Unity z, up is Unity y. A facing of 0 points to +x; 256 of 1024 points to +z |

## 6. The test round

On a machine with Unity 6.3 and Node:

```bash
node tools/unity/run.mjs
```

It finds the editor (the default folders of the Unity Hub, or the path in the environment variable `UNITY_EDITOR`), and runs these steps one after the other, each as its own batch-mode start of the editor, with a time limit:

| Step | What | Passes when |
|---|---|---|
| `open` | Opens the project once, so that Unity fetches the packages and compiles the scripts | No compiler error |
| `setup` | `ProjectSetup.Apply()` | It ends with `ok` |
| `tests` | The edit-mode tests, with a result file | No failed test |
| `models` | `ModelPipeline.BuildAll()` | Every type of `units.json` has a prefab that is not a placeholder |
| `shot` | The model row scene and one picture of 1920 x 1080, then the building grid (`building-grid.png`, not measured) | The PNG exists and has more than 1,000 colours |
| `match` | `MatchAssets.Build()`: the materials and the match scene (section 7.5) | It ends with `ok`, and the match scene is first in the build list |
| `playtests` | The play-mode tests (section 7.7): a watched match to its end, a scripted match of a person, pictures of both | No failed test |

- A step that fails does not stop the later steps, except `open`: with a compiler error nothing else can run.
- The report is `unity/Report/report.md` (for a person) and `unity/Report/report.json` (for a program), with the pictures next to them: the editor version, the system family, the commit at the start of the round, the files that the round reads and that differ from that commit, what changed while the round ran ([README.md](README.md), section "What the report says"), the result and the time of each step, every compiler error with its file and line, every failed test with its message, the table of the models, and the names of the pictures.
- The tool replaces private texts in the report: the repository folder (`<repo>`), the home folder (`<home>`), the user name (`<user>`) and the host name (`<host>`), and it fails if one of these four is still there. It also replaces e-mail addresses, IPv4 addresses, some long ids and serial numbers, and on a Mac the other names of the machine and of the account. [README.md](README.md), section "What the report says", gives the exact rules and what stays in the lines of the editor log.
- `node tools/unity/run.mjs --push` needs a name and an address for commits in the clone's own git settings, because its commits are public: it stops when one is missing, or is still a placeholder between `<` and `>` or a `$(...)` that no shell ran. It then commits the report to the branch `unity-report` and pushes it. The report always goes first, so that the result of a round comes back even when the next part is refused. It also commits to the current branch what Unity made and the project needs: the `.meta` files under `unity/Assets/` (not under `Generated/`), `unity/ProjectSettings/` (not the build list), `unity/Packages/manifest.json`, `unity/Packages/packages-lock.json` and the two settings files that the render pipeline makes at the root of `unity/Assets/`, after the same check for private texts.

## 7. The match

### 7.1 Three layers

| Layer | Folder and assembly | What it is | How it is checked |
|---|---|---|---|
| Logic | `Assets/Rts/Core/`, `Rts.Core` | The simulation, the computer player and the play layer, ported from TypeScript | Built in CI and compared with the TypeScript code |
| The game without an engine | `Assets/Rts/Run/`, `Rts.Run` | Everything that decides something: the match runner, the camera, the input rules, what is drawn in each frame (poses, mesh data, texture bytes) and the heads-up display as a list of rectangles, texts and images. Written in C# for this build. It has no reference to Unity | Built and run in CI: tests per part, cases from the TypeScript code where a twin exists, and whole matches without a screen |
| The display driver | `Assets/Rts/Game/`, `Rts.Game` | Reads the mouse and the keys, gives them to `Rts.Run`, and copies the answer into Unity objects: transforms, meshes, textures, UI objects | Compiled in CI against the API declarations. Real only in a test round |

**Rule: every decision is made in `Rts.Run`.** A file of `Rts.Game` has no game rule, no layout rule and no tuned number. It copies values. If a file of `Rts.Game` needs an `if` about the game, that rule belongs in `Rts.Run`. The reason: `Rts.Run` runs in CI on every push, and `Rts.Game` runs only in a test round.

Rules for the code of `Rts.Run`:

- Namespace `Rts.Run`. C# 9, .NET Standard 2.1. It may use `Rts.Core` and nothing of Unity.
- No clock, no thread, no random source of the platform, no file access. The caller gives the time and the bytes of files.
- Real numbers are `double`. Arithmetic functions come from `Rts.Play.JsNumber` only (never `System.Math`): one place holds the rounding rules.
- A file that follows one TypeScript file line by line is named and written by the port conventions (`<Pascal>Module.cs`, `public static class <Pascal>Module`) and names that file in its first comment. Other files have plain names.
- An error is an exception with a clear text. No silent fallback.

### 7.2 Conventions

- **World.** One tile is one unit. Game x is Unity x, game y is Unity z, height is Unity y. The browser build's engine and Unity are both left-handed with y up, so world coordinates of the browser build hold unchanged.
- **Angles.** A facing f (0 to 1023) points to +x at 0 and to +z at 256. The front of a prefab points along +x of its root (section 4). `Rts.Run` gives every angle as `yawDegrees`: the value for `Quaternion.Euler(0, yawDegrees, 0)`. For a facing that is `-360 f / 1024`.
- **Client units.** The screen is a canvas that is always 1080 units high, with its origin at the top left and y down. With the camera's size in pixels (`pixelWidth`, `pixelHeight`) and a Unity screen position (`px`, `py`, origin at the bottom left): `clientX = px * 1080 / pixelHeight`, `clientY = (pixelHeight - py) * 1080 / pixelHeight`, `clientWidth = pixelWidth * 1080 / pixelHeight`. Every pixel value of the play layer (`ScreenMapper`, `HitTester`, the pick radius) and every position of the heads-up display is in client units.
- **Time.** `nowMs` is a `double` in milliseconds from one clock that the display driver reads (`Time.realtimeSinceStartupAsDouble * 1000`). Tests give their own clock.
- **Colours.** A `uint` `0xRRGGBBAA` in sRGB.
- **Buffers for the engine.** Positions are `float[]` with x, y, z per vertex; texture coordinates `float[]` with u, v per vertex; colours `byte[]` with r, g, b, a per vertex; indices `int[]`, three per triangle, wound so that Unity shows the front (clockwise seen from the front). Each buffer comes with the count of values in use, so that an array can be kept and reused.
- **Textures.** `byte[]` with r, g, b, a per texel. A texture that lies on the map has row r = tile row r, and the mesh that shows it has the texture coordinate (x / width, z / height): no row is flipped. An image for the heads-up display has its top row first; the display driver shows it with a flipped rectangle.
- **Keys.** A key has the name of the browser's `KeyboardEvent.code` (`KeyA`, `Digit1`, `Escape`, `Space`, `ArrowUp`), so that the input rules and their tests carry over.

### 7.3 The frame

`Rts.Run.MatchApp` is the game: it makes and owns every part. The display driver calls it once per frame:

```text
MatchBoot.Update (Rts.Game)                     MatchApp.Frame (Rts.Run), in this order
  nowMs  = the clock                              1. runner: run the ticks that are due; new snapshots go to the view, sight, controller
  input  = InputReader.Read()                     2. feed: the blend factor between the last two snapshots
  output = app.Frame(input, nowMs)                3. input: clicks, drags and keys become calls of the controller, the camera and the HUD
  apply output:                                   4. camera: pan, zoom, pose
    camera pose -> Camera                         5. what to draw: units, structures, resources, fog, rings, ghost, markers, bars, effects
    units, structures, resources -> prefabs       6. the heads-up display: rectangles, texts, images
    terrain, fog, overlays -> meshes, textures    result: FrameOutput (every value the display driver needs, and the errors)
    HUD items -> UI objects
```

- The order follows `draw` in `src/web/play-page.ts`, and the runner follows `src/web/play-worker.ts`. There is no second thread: the simulation runs inside `Frame`, with the pacer's rules and one wake per frame.
- **Errors.** A part that throws is switched off. Its error goes into `FrameOutput` once, the display driver writes it with `Debug.LogError`, and the status line of the heads-up display shows it. The other parts go on, so that one test round shows the faults of every part. A logged error fails a test.

### 7.4 Parts

Each part has one key. The key names its design note, its test class (`Run<Key>Test`) and its oracle file.

| Key | `Rts.Run` | `Rts.Game` | TypeScript to follow |
|---|---|---|---|
| `map` | `MapFiles`: a PNG reader for the map pictures, the SHA-256 check against `map.json`, `BuildMapRender` | None (`MatchBoot` reads the bytes) | `src/render/match/map-loader.ts` |
| `runner` | `MatchRunner`: session, pacer, probe gate, events. `MatchConfig`. `FrameTimes` | None | `src/web/play-worker.ts`, the worker link of `src/web/play-page.ts`, `src/web/play/frame-times.ts`, `src/web/play-options.ts` |
| `camera` | `MatchCamera`: implements `CameraControl` and `ScreenMapper` with its own projection; gives the pose for the engine | None (`MatchBoot` applies the pose) | `src/render/match/camera.ts`, `screen-mapper.ts`, `pixel-ray.ts`, the camera constants of `src/render/scene.ts` |
| `input` | `InputFrame`, the input rules, `MatchInput` | `InputReader` | `src/web/play/input-rules.ts`, `src/web/play/input.ts` |
| `feed` | `MatchFeed`: the units, structures and resource nodes to draw, with pose, clip, army, health | `EntityViews`, `ResourceViews` | `src/render/match/feed.ts`, `unit-models.ts`, `structures.ts`, `structure-models.ts`, `resources.ts`, and the rules of `src/render/units/` (aim of a turret, choice of a clip) |
| `ground` | `TerrainData`: mesh arrays, colour texture, water. `FogTexture`: the fog of war on the map | `TerrainView`, `FogView` | `src/render/match/ground-geometry.ts`, `map-terrain.ts`, `fog-texture.ts`, `src/web/play/fog-pixels.ts`, the colours of `src/render/terrain.ts` |
| `overlay` | `QuadBatch` and its builders: selection rings, placement ghost, order markers, health bars, shot and death effects | `OverlayView` | `src/render/match/rings.ts`, `ghost.ts`, `footprint.ts`, `markers.ts`, `bar-quads.ts`, `src/render/overlay/`, `src/render/fx/particles.ts` |
| `hud` | `Hud`: the frame of rectangles, texts and images, the layout, the hit test, the actions. `MinimapRaster` | `HudView` | `src/web/play/hud.ts`, `command-bar.ts`, `top-bar.ts`, `minimap.ts`, `end-screen.ts`, `hud-text.ts`, `messages.ts`, `dom.ts`, `public/play.css`, `public/play.html` |
| `app` | `MatchApp`, `FrameOutput` | `MatchBoot`, `FrameCapture` | `src/web/play-page.ts` |
| `editor` | None | `Editor/MatchAssets.cs`, `BatchEntry.Match`, the changes in `ModelPipeline`, `tools/unity/sync-assets.mjs` | None |
| `tests` | None | `Tests/Play/`, the steps `match` and `playtests` of `tools/unity/run.mjs`, `docs/unity/README.md` | None |

Rules for the parts of `Rts.Game`:

- **The heads-up display** is drawn with UI objects (`Image`, `RawImage`, the legacy `Text` with the built-in font) on one canvas in the mode "screen space, camera", so that a picture of the camera shows it. The canvas scales with the screen height (reference 1920 x 1080), so one canvas unit is one client unit. No event system and no raycaster: `Rts.Run` does the hit test.
- **Input** is read by polling the Input System (`Mouse.current`, `Keyboard.current`) once per frame into an `InputFrame`. No callbacks and no input actions asset.
- **Overlays** (rings, ghost, markers, bars, effects, fog) are meshes that are filled from the buffers of `Rts.Run` each frame.
- **No custom shader in the first version.** `Universal Render Pipeline/Lit` for solid things, `Sprites/Default` for everything with vertex colours and blending. A shader cannot be checked in CI.
- **Units and structures** are copies of the prefabs of section 4. `EntityViews` makes a copy when an entity is first drawn, keeps it by the entity's id and serial, and takes it away when the entity is no longer drawn.

### 7.5 Assets at run time

- **Maps:** `unity/Assets/StreamingAssets/Maps/<name>/` holds `map.json`, `entities.json`, `height.png` and `blend.png`, copied by `tools/unity/sync-assets.mjs`. `MatchBoot` reads the four files as bytes. `Rts.Run.MapFiles` checks their SHA-256 against `map.json`, reads the pictures with its own PNG reader and makes the same checks as the browser build. Unity's texture importer is not used for them.
- **Prefabs:** `Resources.Load<GameObject>("Rts/Prefabs/<typeId>")` (section 5).
- **Materials:** the editor script `MatchAssets.Build()` makes them under `Assets/Rts/Generated/Resources/Rts/Materials/`, and the game loads them with `Resources.Load`. The game never calls `Shader.Find`.
- **Scene:** `Assets/Rts/Generated/Scenes/Match.unity` holds one object with the component `MatchBoot`. Everything else is made by code when play starts. The menu **Rts > Play Match** makes what is missing, opens the scene and starts play mode.
- A missing prefab, material or map file stops the start with an error that names the file and the menu item that makes it.

### 7.6 The first version

In: one map (`spike-crossing`); a person against the computer player, or two computer players to watch; fog of war; selection, orders, building and training with the mouse, the buttons and the hotkeys; the minimap; health bars, selection rings, the placement ghost and order markers; simple shot and death effects; speed and pause; the end screen with a new match.

Not in: sound; menus; more maps; a replay file; a standalone build of the player; effects with particle systems; post-processing.

### 7.7 Tests

In CI (`dotnet/Rts.Port.Tests`, group `run`):

- One class per part, `Run<Key>Test`, with a method `public static void Run(string root, Report report)`. The group finds these classes by name.
- For code with a twin in TypeScript, cases come from the TypeScript code: `tools/port/run-oracles/<key>.mjs` writes `dotnet/oracle/run/<key>.txt`, and the C# test must give the same text (the format of the play layer's test).
- `RunAppTest` plays whole matches through `MatchApp` with its own clock: a watched match of seed 4 that must end as the match oracle says, and a scripted match of a person whose `InputFrame`s select units, give orders, and build and train through clicks on the heads-up display. Every frame's output is checked for form (buffer sizes, counts, no value that is not a number).

In a test round (`Assets/Rts/Tests/Play/`, play mode):

- A watched match of seed 4 at the highest speed, to its end: the result must be the one of the match oracle.
- The same scripted match of a person as in CI, with pictures of the camera (world and heads-up display) at fixed ticks, written to `unity/Report/`.
- For a grid of world points, `MatchCamera.Project` and Unity's `Camera.WorldToScreenPoint` must agree within half a pixel: this proves that the projection of `Rts.Run` is the one Unity draws with.
