# Models of the Unity build

This folder holds the model files of the game and two lists that decide which model draws which unit type. The contract is `docs/unity/unity-layer.md`, section 4.

- `models.json`: one entry per model file.
- `units.json`: which model draws which unit type. The keys are the type names of the game data.
- One folder per model, with the model file and its textures.

The 8 models of a match are copies of `public/assets/models/`. `node tools/unity/sync-assets.mjs` copies them again (and the map files into `../../StreamingAssets/Maps/`); `node tools/unity/sync-assets.mjs --check` fails when a copy differs. The tool takes the 8 models from the browser build (`src/render/match/unit-models.ts` and `public/assets/models.json`), not from the lists of this folder. It only writes into the folders of those 8 models, it does not touch `models.json` or `units.json`, and it never deletes a file. A new model that you add in its own folder is never overwritten.

## Replace a model

1. Put the new file (and its textures) in a new folder here, for example `my-tank/tank.glb`. A `.glb`, `.gltf` or `.fbx` file. Keep the names of the texture files: a `.gltf` file finds them by name.
2. Add an entry to `models.json`. Only `id` and `file` are required.
3. Point the unit type to the new `id` in `units.json`.
4. In Unity: menu **Rts > Models > Rebuild**.

Or open the window **Rts > Models > Open Window** and drag the model file from this folder onto the slot of the type. The window does steps 2 to 4: it adds an entry (the id is the file name in lowercase, with "-" between words; a number is added when the id is taken), copies `lengthTiles` or `heightTiles` from the model that the slot had before, points the type to it, and rebuilds. A file outside this folder is refused. Then add the other fields by hand if the model needs them, and rebuild.

## Fields of `models.json`

| Field | Meaning | When it is left out |
|---|---|---|
| `id` | The name of the model in `units.json`: lowercase words of a-z and 0-9 joined by "-", at most 64 characters | Required |
| `file` | The model file, relative to this folder: plain names joined by "/", ending in `.glb`, `.gltf` or `.fbx` | Required |
| `lengthTiles` | The longer horizontal side of the fitted model, in tiles (above 0, at most 64) | See below |
| `heightTiles` | The height of the fitted model, in tiles (above 0, at most 64). Not together with `lengthTiles` | See below |
| `yawDegrees` | The turn about the up axis, from -360 to 360, that makes the model's front point along +x of the game. A positive value turns the front from +x toward +z | 0: the front of the file is its +z axis (the glTF rule) |
| `turret` | The exact name of the node that turns with the aim | No part turns |
| `teamMaterials` | The exact names of the materials that take the army colour | No material changes; the unit gets a ring in the army colour on the ground |
| `clips` | `{ "idle": "...", "walk": "...", "fire": "..." }`: the names of the animation clips of the file | The model stands still |

- When `lengthTiles` and `heightTiles` are both left out, the size comes from the unit type: twice its body radius for a unit, its footprint for a structure.
- A field name that the list does not know is an error, so that a typing mistake shows. Every error names the file, the entry and the field.

## What the rebuild does

`ModelPipeline` makes one prefab per type under `Assets/Rts/Generated/Resources/Rts/Prefabs/<type>.prefab`, where the game loads it. The types are every unit type of the match data, then every other type of `units.json`:

- It measures the model (a model with clips in the first frame of its `idle` clip), scales it with one factor to the size of its entry, puts the centre of its horizontal box on the origin and its lowest point on the ground, and turns it by `yawDegrees`. These are the rules of the browser build, so the same file has the same size in both builds.
- It finds the turret node, the material slots of `teamMaterials` and the clips, and stores them on the `UnitVisual` component of the prefab, with the `Animation` component that plays the clips (`clipPlayer`). That component does not play on its own: the game sets the time of the clips.
- For a model with clips it sets the importer to make clips of the legacy animation system. This changes the `.meta` file of the model, which Unity writes.
- A model that fails (a missing file, a name that is not in the file, a model without size) gives a clear error with its `id`, and the type gets a plain box of its size. One bad model never stops the game.
- A type of the match data that `units.json` does not name gets a plain box of its size and a warning, not an error. The window shows it as "box (no model)".

## Licences

Only models with a licence that allows the use may be added: `own`, `CC0-1.0`, `CC-BY-4.0`, `CC-BY-3.0` or `CC-BY-SA-4.0`. Write the licence into `public/assets/ledger.json`, as for the models of the browser build (author, source, licence, address of the licence, date of the download, changes). A model that was taken out of another game is never added to the repository.
