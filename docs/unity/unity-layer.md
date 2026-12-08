# Unity build: layout, model slots and the test round

Date: 2026-12-07. Status: first drop, not run in Unity yet. This file is the contract for everyone who writes the Unity side of the game. The rules of the logic port are in [port-conventions.md](port-conventions.md).

## 1. How this code is written and tested

- The Unity code is written without a Unity editor at hand: the editor runs only in a test round (point 3). So no line of the Unity side has run when it is pushed.
- Three checks exist:
  1. **The logic** (`unity/Assets/Rts/Core/`) is built and compared with the TypeScript code in CI on every push (port-conventions, section 9). This check is exact.
  2. **The Unity code** (`unity/Assets/Rts/Game/`, `Editor/`, `Tests/`) is compiled in CI against hand-written declarations of the Unity API that it uses (`dotnet/UnityStubs/`). This check finds C# faults. It does not prove that Unity has that API: a wrong declaration hides a wrong call.
  3. **A test round** on a machine with Unity: one command (section 6) opens the project in batch mode, runs the set-up, the tests and the pictures, and writes a report. The report comes back through git. Only this check is real for the Unity side.
- So every Unity type, member and command-line option that the code uses must be checked against Unity's documentation for Unity 6.3 (version 6000.3) when it is written, and declared in `dotnet/UnityStubs/` with the address of its documentation page in a comment.
- Target: Unity 6.3 LTS, the Universal Render Pipeline, the Mono back end, C# 9, .NET Standard 2.1.

## 2. Folders

```text
unity/
  Packages/manifest.json          the packages (section 3)
  Assets/Rts/Core/                the game logic, no engine references (assembly Rts.Core)
  Assets/Rts/Game/                the runtime side that needs Unity (assembly Rts.Game)
  Assets/Rts/Editor/              editor scripts: set-up, model slots, scenes, pictures, batch entry (assembly Rts.Editor)
  Assets/Rts/Tests/Editor/        edit-mode tests (assembly Rts.Tests.Editor)
  Assets/Rts/Models/              the model files and the two lists of section 4; new models are dropped here
  Assets/Rts/Maps/                the map files, copied from maps/
  Assets/Rts/Generated/           prefabs, scenes and settings that the editor scripts make; not in git
  Report/                         what a test round writes; not in git on this branch
dotnet/UnityStubs/                declarations of the Unity API in use, for the CI compile check only
tools/unity/run.mjs               the test round (section 6)
tools/unity/sync-assets.mjs       copies the models and the maps of the browser build into unity/Assets/Rts/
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

The editor script `ModelPipeline` then makes one prefab per type under `Assets/Rts/Generated/Prefabs/`:

- It measures the model (a skinned model in the first frame of its `idle` clip, or in its bind pose), scales it with one factor to the size of the entry, puts the centre of its horizontal box on the origin and its lowest point on the ground, and turns it by `yawDegrees`. The rules are those of the browser build (engine-trial-spec, appendix A.3), so the same file has the same size in both builds.
- A model that fails to load, or a missing file, gives a clear error with the `id`, and the type keeps a plain box of its size, so that one bad model never stops the game.
- Only models with a licence that allows the use may be added, and the licence is written into `public/assets/ledger.json` as for the models of the browser build. A model that was taken out of another game is not added to the repository.

## 5. Names that the files share

| Name | Where | What |
|---|---|---|
| `Rts.Game.ModelManifest` | `Game/ModelManifest.cs` | Reads the two JSON files with `Rts.Sim.JsonValue`: `ModelManifest.Parse(string modelsJson, string unitsJson)`; `List<ModelEntry> models`; `ModelEntry Find(string id)`; `string ModelOf(string typeId)` (null when the type has no model) |
| `Rts.Game.ModelEntry` | `Game/ModelManifest.cs` | `id`, `file`, `float lengthTiles` (0 when absent), `float heightTiles` (0 when absent), `float yawDegrees`, `string turret` (null), `string[] teamMaterials` (empty), `string idleClip`, `walkClip`, `fireClip` (null) |
| `Rts.Game.UnitVisual` | `Game/UnitVisual.cs` | A component on the root of each generated prefab: `string typeId`, `string modelId`, `Transform turret`, `Renderer[] teamRenderers`, `int[] teamMaterialIndices` (same length: the material slot of each renderer that takes the army colour), `AnimationClip idle`, `walk`, `fire`, `bool placeholder`. `void SetTeamColor(Color color)` |
| `Rts.Editor.ProjectSetup.Apply()` | `Editor/ProjectSetup.cs` | Sets the project up, and can run again without harm: linear colour, a Universal Render Pipeline asset under `Assets/Rts/Generated/Settings/` that is the default and the asset of every quality level, neutral company and product names, the Mono back end, the input system |
| `Rts.Editor.ModelPipeline.BuildAll()` | `Editor/ModelPipeline.cs` | Reads the two lists, makes the prefabs, returns `List<ModelBuildResult>` (`typeId`, `modelId`, `prefabPath`, `ok`, `error`, `triangles`, `sizeX`, `sizeY`, `sizeZ` of the fitted model in tiles: length along x, height, width along z) |
| `Rts.Editor.ModelPipeline.PrefabPath(string typeId)` | | `Assets/Rts/Generated/Prefabs/<typeId>.prefab` |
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
| `shot` | The model row scene and one picture of 1920 x 1080 | The PNG exists and has more than 1,000 colours |

- A step that fails does not stop the later steps, except `open`: with a compiler error nothing else can run.
- The report is `unity/Report/report.md` (for a person) and `unity/Report/report.json` (for a program), with the pictures next to them: the editor version, the system family, the result and the time of each step, every compiler error with its file and line, every failed test with its message, the table of the models, and the names of the pictures.
- The report never holds a path outside the repository, a user name or a host name: the tool replaces the repository folder by `<repo>` and the home folder by `<home>`, and it fails if such a text is still there.
- `node tools/unity/run.mjs --push` then commits the report to the branch `unity-report` and pushes it. It also commits to the branch `unity` what Unity made and the project needs: the `.meta` files under `unity/Assets/` (not under `Generated/`), `unity/ProjectSettings/` and `unity/Packages/packages-lock.json`, after the same check for private texts.
