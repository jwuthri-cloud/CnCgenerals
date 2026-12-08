# The Unity build: how to run it

The game has two builds. The browser build is the reference. The Unity build lives on the branch `unity`, in the folder `unity/`. It uses the same game logic, ported to C# (`unity/Assets/Rts/Core/`), and draws the game with Unity 6.3 LTS and the Universal Render Pipeline.

## Where it stands

- The C# logic is checked in CI against the TypeScript code on every push ([port-conventions.md](port-conventions.md), section 9).
- The Unity code (`Game/`, `Editor/`, `Tests/`) was written on a machine without Unity. CI compiles it against hand-written declarations of the Unity API, but no line of it has run in Unity yet.
- So the first real check is the test round below, on a machine with Unity. The contract of the Unity side is [unity-layer.md](unity-layer.md).

## What to install on the machine with Unity

The developer installs and signs in. The agent never does.

1. The Unity Hub, from Unity's own site.
2. In the Hub: sign in and add a licence that Unity's terms allow.
3. In the Hub: the editor **Unity 6.3 LTS** (a version `6000.3.x`), the newest patch. Add no module and no code editor. On a Mac with Apple silicon, take the Apple silicon build.
4. Node 25 or later.
5. Git, with the right to push to the repository.

Keep the Hub's default folder for editors. Then the round finds the editor by itself. With another folder, give the editor program with `--unity <path>` or the environment variable `UNITY_EDITOR`.

## The first round

Close the project in the Unity editor first: batch mode cannot open a project that an editor has open.

```bash
git clone <repository> && cd <folder> && git switch unity   # or, in a clone you have: git switch unity && git pull
node tools/unity/run.mjs
node tools/unity/run.mjs --push
```

- `node tools/unity/run.mjs` runs five steps. Each is its own start of the editor in batch mode, with a time limit:

| Step | What | Passes when |
|---|---|---|
| `open` | Opens the project. Unity fetches the packages and compiles the scripts. The first time takes long | No compiler error |
| `setup` | Sets the project up (colour space, render pipeline, input system) | The step ends with `ok` |
| `tests` | The edit-mode tests | No failed test |
| `models` | Makes one prefab per unit type from the model files | Every type has a real model, not a placeholder |
| `shot` | Makes the model row scene and one picture of 1920 x 1080 pixels | The picture exists and has more than 1,000 colours |

- A failed step does not stop the later ones, except `open`: with a compiler error nothing else can run.
- Options: `--steps setup,tests` runs only some steps. `--timeout 90` sets the time limit of each step in minutes. `--unity <path>` names the editor program. `--help` prints all of them.
- `node tools/unity/run.mjs --push` sends the result back through git:
  1. It refuses to run when the work tree has changes that it may not commit. It then lists them.
  2. It commits the report to the branch `unity-report` and pushes it. Your checkout stays on its branch.
  3. It commits what Unity made and the project needs to the current branch: the `.meta` files under `unity/Assets/` (not under `Generated/`), `unity/ProjectSettings/` and `unity/Packages/packages-lock.json`. Before that it checks these files for private texts and for a cloud project id or an organisation id. Then it pulls with rebase and pushes.
  4. It prints what it did. It never forces a push.
- `node tools/unity/run.mjs --self-test` checks the parts of the tool that need no Unity.

## What the report says

The round writes `unity/Report/report.md` (for a person) and `unity/Report/report.json` (for a program), and the picture next to them:

- the editor version, the system family, the commit, and the result;
- the result, the time and the exit code of each step;
- every compiler error with its file and line;
- every failed test with its message;
- the table of the models: type, model, triangles, fitted size in tiles;
- the picture, with its size and its number of colours;
- for each failed step, the error lines of its log.

The report holds no path outside the repository, no user name and no host name: the tool writes `<repo>`, `<home>`, `<user>` and `<host>` in their place. It stops with an error if such a text is still there.

The full logs stay on the machine, in `unity/Report/logs/`. They are never pushed. Look there when the error lines of the report are not enough.

## How to replace a model

See [unity/Assets/Rts/Models/README.md](../../unity/Assets/Rts/Models/README.md) and section 4 of [unity-layer.md](unity-layer.md). In short: put the new file in a new folder under `unity/Assets/Rts/Models/`, add an entry to `models.json`, point the unit type to it in `units.json`, and rebuild with the menu **Rts > Models > Rebuild** in Unity, or with `node tools/unity/run.mjs --steps models,shot`. A model needs a licence that allows its use, written into the ledger.

## How to open the project by hand

1. Run the test round once first: its `open` step fetches the packages and makes `unity/ProjectSettings/`, with the editor version of the project.
2. In the Unity Hub, in the window **Projects**: the menu **Add** (top right) > **Add project from disk**, and choose the folder `unity/` of the repository, not the root of the repository.
3. Open it with the 6.3 editor.
4. The scenes and prefabs are made by editor scripts under `Assets/Rts/Generated/`. Do not edit them by hand: run the set-up and the model build again instead.
5. Close the editor before the next test round.
