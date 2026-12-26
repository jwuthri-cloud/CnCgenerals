# Handoff: continue this project on another machine

> **Out of date (2026-12-25).** The current handoff is [AGENTS.md](../AGENTS.md). This file is kept for its history and details.

Date: 2026-12-07. Code state: the code of commit `d4686fb` on `main`, the first commit. A later commit that changes only documents, such as the one that adds this file, keeps the build's source hash `d3edc408c7b3`. Check the source hash, not the commit id.

This file is for an AI coding agent that starts with no memory of the earlier work, and for the developer. Everything that the next session needs is in this repository.

## 0. On the branch `unity`: the Unity build

The branch `unity` adds a second build of the game, for Unity 6.3 LTS, in the folder `unity/`. The browser build is unchanged on it (same source hash). On 2026-12-07 the developer asked for the whole game in Unity. The code is written without a Unity editor at hand: CI builds and tests everything that needs no engine, and a test round on a machine with Unity checks the rest. The developer can run that round by hand: the round needs no coding agent on that machine. A coding agent on that machine can also run the rounds and fix what they show. It starts with [unity/agent-start.md](unity/agent-start.md), not with the prompt of section 1, and it keeps [unity/round-log.md](unity/round-log.md).

| Point | State on 2026-12-08 (the C# is that of commit `d2736aa`) |
|---|---|
| The logic and the play layer in C# (`unity/Assets/Rts/Core/`) | CI compares them with the TypeScript code: the same bytes for 20 scenario seeds and 20 matches, and 130 of 130 sections of the play layer. A negative control fails as it must |
| The game without an engine (`unity/Assets/Rts/Run/`) | CI builds and runs it: 962 checks in 12 test classes, among them whole matches without a screen and a scripted person who selects, orders, builds and trains. Two negative controls: the first failed in 11 of the 12 classes; after 277 more checks the second failed in all 12 |
| The Unity code (`unity/Assets/Rts/Game/`, `Editor/`, `Tests/`) | CI compiles it against hand-written declarations of the Unity API (`dotnet/UnityStubs/`). A review through seven lenses traced it for run-time faults; 8 confirmed faults are fixed. **No line of it has run in Unity** |
| The test round tool (`tools/unity/run.mjs`) | Tested from end to end with a stand-in for the editor, on macOS only. Two reviews on 2026-12-08 (faults that are specific to macOS, then the fixes themselves) led to these changes: `--push` wants the name and the address of its commits in the clone's own git settings and gives git nothing else of the person (no signature, no tag, time in UTC); the public message of the report's commit names only paths under `unity/`; the report replaces e-mail addresses, IP addresses and long ids, and cuts a line only after that; a round asks macOS to stay awake; a closed terminal window no longer leaves the editor behind. 27 negative controls on these changes all fail as they must. On 2026-12-09 a review of the first-round page and of `--push` (17 findings, 16 confirmed, none refuted) led to these changes: the command blocks of the first round paste as they are into a stock zsh and bash; the round and its push are two blocks, so that the report can be read before it becomes public; `--push` refuses a name or an address that is a placeholder or a `$(...)` that no shell ran. 10 negative controls on that check all fail as they must. Also on 2026-12-09 the report got the state of the work tree: the files that the round reads and that differ from the commit at its start, and what changed while the round ran (the commit, or such a file). It names the paths under `unity/` and the five files that a round reads outside it, and it counts the other paths. Two reviews and a last check of this part gave 61 findings, 57 of them confirmed: in 7 cases the report said something false about the files that ran. The part was written again after each review. 54 negative controls on its last form all fail as they must |
| Free-source buildings | Removed on 2026-12-11; Codex buildings replace them. Unity draws the headquarters with `hq-codex` and the barracks and the factory as boxes; the browser draws every structure with its built-in shape |
| Next step | The first test round on a machine with Unity, a Mac: [unity/README.md](unity/README.md). Its report comes back through git on the branch `unity-report`. [unity/open-risks.md](unity/open-risks.md) says what each fault will look like. A coding agent on that machine starts with [unity/agent-start.md](unity/agent-start.md); the state after this date is in [unity/round-log.md](unity/round-log.md) |

A session on the machine with Unity reads only what [unity/agent-start.md](unity/agent-start.md) lists. For any other session, what to read, in this order: [unity/README.md](unity/README.md) (how to run and play), [unity/unity-layer.md](unity/unity-layer.md) (the contract; section 7 is the match), [unity/port-conventions.md](unity/port-conventions.md) (how TypeScript becomes C#), [unity/play-layer-decisions.md](unity/play-layer-decisions.md) and [unity/match-decisions.md](unity/match-decisions.md) (why things are as they are), [unity/open-risks.md](unity/open-risks.md).

How the work goes on this branch:

- The TypeScript code stays the source of the game's rules. A change of a rule is made there first, then in the C# port, and the oracle files are written again: `node tools/port/write-oracles.mjs`, `node tools/port/write-play-oracles.mjs`, `node tools/port/write-run-oracles.mjs` (each has `--check`).
- No C# compiler is needed where the code is written. A push to `unity` starts the CI run (`.github/workflows/csharp-port.yml`): it builds the C#, runs `dotnet/Rts.Port.Tests` and compiles the Unity code against the declarations. On a failed test the run keeps state dumps as an artifact.
- A test round (`node tools/unity/run.mjs`, then `node tools/unity/run.mjs --push`) is the only check of the Unity code. Read its report on the branch `unity-report` (`unity/Report/report.md` and the pictures), fix the faults, push, and ask the developer for the next round.
- A session on the machine with Unity runs the same loop there, by the rules of [unity/agent-start.md](unity/agent-start.md), and writes what each round showed into [unity/round-log.md](unity/round-log.md). Then two sessions can change this branch. So on any machine: pull first, and read the section "State" of that log before any work on this branch.
- The front page `README.md` at the root is the same file on `main` and on this branch, so that a later merge has no conflict. It says that the Unity build has not run in Unity yet. That line changes after the first test round. On this branch the session that ran the round changes it, with the words that [unity/agent-start.md](unity/agent-start.md) gives. `main` needs the same words, and a push to `main` needs the developer's yes.
- The engine trial ([spike/engine-trial-spec.md](spike/engine-trial-spec.md)) was planned before this: its gate P (the port of the logic gives the same bytes) is met in CI. Its gates G1 and G2 assume a coding agent on the machine with Unity and need a new text before they are used. Its gates G3 (frame time) and G4 (look) can be run on this build once a match plays.

Checks of this branch that need no Unity (all pass on 2026-12-09):

| Check | Command | Expected |
|---|---|---|
| Oracle files of the logic | `node tools/port/write-oracles.mjs --check` | Every line starts with `same` |
| Oracle files of the play layer | `node tools/port/write-play-oracles.mjs --check` | 14 lines that start with `same` |
| Oracle files of the game without an engine | `node tools/port/write-run-oracles.mjs --check` | 10 lines that start with `same` |
| The test round's own tool | `node tools/unity/run.mjs --self-test` | `self-test: pass (34 cases)` |
| The test round from end to end, with a stand-in for the editor (macOS or Linux; about a minute) | `node tools/unity/test/e2e.mjs` | The last line is `e2e: pass` |
| Copies of models and maps | `node tools/unity/sync-assets.mjs --check` | `12 file(s) up to date` |
| CI | The latest run of `csharp-port` on the branch `unity` | Both jobs pass; the log ends with `== total: 5525 passed, 0 failed` |

## 1. Start prompt

Paste this into a new agent session whose working folder is the clone of this repository:

```text
Read docs/handoff.md to the end, then docs/spike/spike-log.md. Change no file in this folder until I choose the next work: the set-up and the checks write only into node_modules/, dist/ and results/.
First run "node --version". If it is older than 25.2, stop and tell me. Do not install Node.
Do the set-up of section 3, steps 2 to 4. Run the server in the background and stop it when the checks are done.
Run every check of section 4 once. Pass means: the result matches the Expected column; where Expected quotes text in code format, the output contains that text. This also holds where Expected is a failure.
Report one table: check, expected, measured, result (pass, fail or not run). For each fail or not run, give the exact output or the reason.
If a step fails, do not fix it, do not try other flags and do not work around it. Report it, and run the checks that do not depend on it. One exception: a taken port (section 3, step 4).
If "npm ci" fails, stop. Never run "npm install" or "npx", and never change package-lock.json.
If you have no browser tool, mark the browser check "not run".
Install nothing but "npm ci": if a program is missing, tell me. Ask me before any download; the model sources of section 6 are downloads. Never commit or push unless I ask.
Then show the open work of section 9 and wait for my choice.
```

While the engine trial runs (section 9), a later session of the trial does not use this prompt. It uses a prompt of [spike/engine-trial-spec.md](spike/engine-trial-spec.md): section 8 for a session of the trial, section 7.3 for a look pass. A session that builds the trial kit on `main` uses this prompt.

A session on the machine with Unity that works on the Unity build of the branch `unity` does not use this prompt either: this prompt changes no file and checks only the browser build. That session starts with [unity/agent-start.md](unity/agent-start.md), which also gives the words for the developer to say.

## 2. The project in short

| Point | State |
|---|---|
| Game | A new, original real-time strategy game for the browser: base building, an economy, armies. Its design reference is one classic game of the genre, studied in [research/reference-game-study.md](research/reference-game-study.md) |
| Mode | Skirmish: one person against a computer player. Multiplayer and a campaign are not in scope |
| Factions | Three are decided by name: USA, China, Soviet. None is designed: both players use the same units and structures |
| Look | Clean stylized 3D |
| Stack | TypeScript; Babylon.js (`@babylonjs/core` 9.35.0) for drawing; the project's own simulation in integer math; no bundler, no framework. Reasons: [research/tech-stack-decision.md](research/tech-stack-decision.md) |
| Who builds | One developer with an AI coding agent |
| Phase | The spike that tests the stack (plan and decision rules: stack decision, section 8). Gate results and the dated history: [spike/spike-log.md](spike/spike-log.md) |
| Spike verdict | Not closed. Every gate that was run passes, in Node and in one browser (Chromium 156). Not run: real Chrome and Safari, and the render gate with a 4 times slower CPU. Open: the model part of the day-4 gate. The library has 12 models (10 downloaded, 2 demo models of the project) where the plan asked for 18 (3 tanks, 1 infantry and 2 buildings per faction), and the developer has not accepted the look yet. So the decision rule "all pass: continue on this stack" is not met yet |
| Next step | Chosen by the developer on 2026-12-07: a short trial of Unity 6.3 LTS on a second laptop, with gates that were fixed before the run. The browser stack stays the default. Contract: [spike/engine-trial-spec.md](spike/engine-trial-spec.md). Reasons: stack decision, section 13 |

What a match has today:

- Two players on one map (`spike-crossing`, 128 x 128 tiles). Structures: headquarters, barracks, factory. Units: harvester, scout car, tank, rifle soldier, rocket soldier.
- The simulation runs at 30 ticks per second in a Web Worker. It is deterministic: the same seed and the same commands give the same hashes in Node, JavaScriptCore, Deno and Chromium.
- The match page: select (click, box, double click, groups 1 to 9), move, attack-move, stop, build, train; fog of war; a minimap; one replay file per match.
- The computer player is scripted. It reads the whole world (it has no fog of war), and it is too strong for a person who learns the page.
- 8 free models are drawn in a match. Six come from two packs by Zsky: jeep (scout car), pickup (harvester), tank, headquarters, barracks, factory. The two soldiers come from one file by J-Toastie; the project wrote their clips (idle, walk, fire) and their weapons. The resource piles, the slab under a structure and the overlays are shapes built in code. There is no sound.

## 3. Set-up on a new machine

| Program | Version | Note |
|---|---|---|
| Node | 25.2 or later (`engines` in [package.json](../package.json)); developed on 26.13 | Node runs the `.ts` files directly, with its built-in type stripping. Check `node --version` first: on an older Node `npm ci` only warns, and the checks then fail. Do not install or switch Node without the developer |
| npm | developed with 11.20 | |
| Browser | With WebGL 2; developed in Chromium 156 | |
| git | | Commits also need `gitleaks` and `pre-commit` (section 7, rule 10) |

1. Clone the repository and go into its folder.
2. `npm ci`. It installs the four packages of the lockfile and checks their integrity hashes: `@babylonjs/core` 9.35.0, `typescript` 6.0.3, `@types/node` 26.6.6 and `undici-types` 8.9.0. Do not rewrite the lockfile: a change of it is a version decision (section 7, rule 6).
3. `node tools/build.mjs`. It writes `dist/` and prints the source hash.
4. `node tools/serve.mjs`. It serves `dist/` at `http://127.0.0.1:5173/`, to this machine only, and prints `serving ... at http://127.0.0.1:5173/` when it is ready. Only the browser pages need it. It runs until it is stopped, so start it in the background, and stop only the server that you started. If port 5173 is taken, add `--port <n>` and use that port in every address. An agent tool that reads `.claude/launch.json` can start the same server with the configuration `spike`; that configuration always uses port 5173, and the file is not edited for another port.
5. Open `http://127.0.0.1:5173/` for the list of pages.

| Page | What |
|---|---|
| `/play.html` | A match against the computer player. Keys and mouse: [spike/play-spec.md](spike/play-spec.md) section 12 (A attack-move, S stop, Z X C V B N the build and train buttons, arrow keys pan, wheel zoom, P pause, F full screen) |
| `/play.html?watch=1&seed=4&speed=max` | A match between two computer players, a few seconds long |
| `/asset-sheet.html` | Every model of the library in three army colours |
| `/render.html?bench=1&units=500&seconds=30` | The render benchmark |
| `/gate.html` | The browser gate run (about 3 minutes, with the window on screen). Then `node bench/gate-report.ts` prints the gate tables |

Options of the match page: `seed`, `watch`, `speed`, `fog`, `map`, `shadows`, `bloom`, `maxDpr` (play-spec section 13) and `models` (`0` draws the built-in shapes; [spike/asset-spec.md](spike/asset-spec.md) section 10). An unknown option is an error.

## 4. Checks and expected results

Measured on 2026-12-07 on a copy of commit `d4686fb` that had none of the ignored files (section 6), with the packages of the lockfile, on macOS with Node 26.13. A check passes when its result matches the Expected column. Where Expected quotes text in code format, the output must contain that text.

| Check | Command | Expected |
|---|---|---|
| Tests | `node --test "test/**/*.test.ts"` | 859 tests: 857 pass, 0 fail, 2 skipped. The 2 skipped tests need the raw downloads (section 6) |
| Type-check, simulation side | `node node_modules/typescript/bin/tsc --noEmit -p tsconfig.sim.json` | No output, exit code 0 |
| Type-check, render side | `node node_modules/typescript/bin/tsc --noEmit -p tsconfig.render.json` | No output, exit code 0 |
| Purity of the simulation | `node tools/check-sim-purity.mjs` | `OK, 25 files in src/sim, no violations` |
| Purity of the computer player | `node tools/check-sim-purity.mjs --allow-sim-index-import src/ai` | `OK, 6 files in src/ai, no violations` |
| Licence ledger | `node tools/check-assets.mjs` | `OK, 12 models, 12 ledger entries, 12 files` |
| Build | `node tools/build.mjs` | A line that ends in `source hash d3edc408c7b3`, exit code 0. Node also prints an `ExperimentalWarning` for `stripTypeScriptTypes`; that is expected |
| One match in Node | `node bench/match.ts --seed 4` | `"ticks":11581,"winner":1,"reason":"elimination","finalHash":3887355086` (USA against USA: this script names no factions; milestone-1 slice 5 changed it: capture points; slices 1 to 4 before it; [unity/round-log.md](unity/round-log.md)) |
| Match gate | `node bench/match-gate.ts` | `20 of 20 seeds ended by elimination` |
| Engine hashes | The two commands below the table (they need the build) | The two SHA-256 values start with `cda4701011d1` and `fc278a706561` (slice 9 changed the match hashes, was `800290506529`, and the match oracle runs up to 108000 ticks, was 54000) (milestone-1 slice 2 changed both, before it `6c4ba2a8afb6` and `ec54a2639667`; slice 3 changed the match hashes again, was `96dc69fff34f`: every seed plays the faction pairing of `oraclePairing`; slice 4 again, was `063cf95d0227`: power grid and defences; slice 5 again, was `a6dd9af3f327`: capture points; slice 6 again, was `fb52e32e9d53`: tech buildings, upgrades and income buildings; slice 7 again, was `9e25bdde2d04`: veterancy; slice 10 again, was `c226bdbbace6`: superweapons and the Iraq Forward Post; slice 8 again, was `c693e6d3c58c`: aircraft and anti-air; slice 11 again, was `6587090e92ae`: the balance pass; the AI habits again, was `f6c5c0652333`) |
| Watch match in the browser | Open `/play.html?watch=1&seed=4&speed=max` | Status `DONE: elimination, winner 1` (seed 4 is USA against China); `window.__play.state()` gives `tick` 18467 and `result.finalHash` 1939320688 (milestone-1 slice 9 changed it: rank powers; it was 39395 and 1746421247); no error in the console. Then `node bench/play-report.ts` gives the verdict `equal (and equals runMatch)` for the new report |
| Model conversion | `node tools/convert-models.mjs --check` | Fails with `source file ... not found`, because the raw downloads are not in a clone (section 6). This failure is the expected result and counts as pass. Do not get the downloads for this check |

```bash
node bench/engine-hashes.mjs | shasum -a 256
node bench/engine-match-hashes.mjs | shasum -a 256
```

- The simulation uses integer math only. The match results and the simulation hashes (ticks, winner, final hash, the two engine hashes) must be equal on every machine and in every JavaScript engine. A different value is a fault, not a hardware difference.
- The source hash covers the bytes and the relative paths of `src/`, `public/` and the map files. It is `d3edc408c7b3` on macOS. Linux has the same paths and bytes, but was not tried. On Windows the hash will differ, because the paths have backslashes and git may convert line endings: report it and change no code.
- Use the `node node_modules/typescript/bin/tsc` form for the type-checks. It fails at once when the packages are missing, and it never fetches a package.
- `bench/match-gate.ts`, `bench/golden-hashes.ts` and the server (for the reports of the pages) create the folder `results/` on first use; git ignores it. `bench/gate-report.ts` reads the reports that `/gate.html` saves in `results/`. Without the folder it stops with an `ENOENT` error; with no gate report in the folder it prints empty tables and exits with code 0. Empty tables are not a pass.

## 5. Where things are

| Path | What | Contract |
|---|---|---|
| `src/sim/` | The simulation: integer math, no clock, no DOM, no import from outside the folder | [spike/sim-spec.md](spike/sim-spec.md), [spike/match-spec.md](spike/match-spec.md) |
| `src/ai/` | The scripted computer player. It uses only the public API of the simulation | match-spec section 7 |
| `src/match/`, `src/scenario/`, `src/data/` | The match runner and the map file reader; the two-army scenario of the gates; the unit, structure and match data | match-spec, sim-spec |
| `src/play/` | Session, replay, controller, sight and HUD model of the match page, without DOM and without drawing | [spike/play-spec.md](spike/play-spec.md) |
| `src/render/` | Drawing with Babylon.js: terrain, units, structures, fog, models, and the asset sheet with its page entry | [spike/render-spec.md](spike/render-spec.md), play-spec section 11, asset-spec sections 6, 7 and 10 to 13 |
| `src/assets/gltf/` | The project's own reader for GLB and glTF files, and its geometry helpers | [spike/asset-spec.md](spike/asset-spec.md) |
| `src/web/` | The other page entries, the workers and the DOM parts of the match page | play-spec sections 12 and 13 (match page); sim-spec section 8 (hash and worker pages); render-spec sections 4 and 6 (render and gate pages) |
| `public/` | The HTML pages and CSS; `assets/models.json` (the model list), `assets/ledger.json` (the licences), `assets/models/` (12 GLB files) | asset-spec section 5 for the model list, the ledger and the model files; each page in the contract of its page |
| `maps/spike-crossing/` | The one map: two pictures, the entities and the baked `map.json` | match-spec section 6 |
| `assets/conversions.json` | The recipes: which downloaded source makes which GLB file, with the hash of every source | asset-spec sections 11 to 13 |
| `tools/` | Build (`build.mjs`), server (`serve.mjs`), the purity check and the ledger check (`check-sim-purity.mjs`, `check-assets.mjs`), the map tools (`make-map.mjs`, `bake-map.mjs`), the model tools (`convert-models.mjs`, `make-demo-models.mjs`), shared code in `lib/` | The header comment of each file |
| `bench/` | The gate and benchmark scripts | The header comment of each file |
| `test/` | 63 test files for `node --test` | |
| `docs/research/` | The stack decision and the study of the reference game, each with its evidence | |
| `docs/spike/` | The five contracts of the browser build, the contract of the engine trial, the spike log, and evidence (pictures and measurement records) | |
| `docs/assets/` | The model shortlist and its evidence | |
| `unity/` (branch `unity`) | The Unity project: `Assets/Rts/Core/` (ported logic), `Run/` (the game without an engine), `Game/` (display driver), `Editor/`, `Tests/`, `Models/` (model files and the two lists that say which model draws which type), `Assets/StreamingAssets/Maps/` | [unity/unity-layer.md](unity/unity-layer.md) |
| `dotnet/` (branch `unity`) | What CI builds outside Unity: `Rts.Core`, `Rts.Run`, the test program `Rts.Port.Tests`, the oracle files under `oracle/`, the declarations of the Unity API (`UnityStubs`) and the compile check (`Rts.Unity.Check`) | [unity/port-conventions.md](unity/port-conventions.md) section 9, unity-layer section 7.7 |
| `tools/port/`, `tools/unity/` (branch `unity`) | The writers of the oracle files; the test round (`run.mjs`) and the copy of models and maps (`sync-assets.mjs`) | The header comment of each file; [unity/README.md](unity/README.md) |

Older lines in the contracts and in the spike log describe the state at their date. Where they differ from this file, this file and the latest dated note of the spike log are right. Known stale lines:

- Models draw every unit type and structure type now (asset-spec sections 11 to 13), and the benchmark page draws its soldiers, scout cars and tanks as models with `models=1`. These lines say otherwise: play-spec section 17, open defect 6, first sentence ("The unit and structure shapes are placeholders built in code"); play-spec sections 2 and 16 (real 3D models are not in scope); asset-spec section 10.9, "Open", third point ("no real model yet"); asset-spec section 11 ("the soldier file is not downloaded yet"); render-spec section 2 ("No model files are loaded").
- Stack decision, section 8: `@babylonjs/core` 9.38.1 was the plan. The installed pin is 9.35.0.
- Spike log, early notes "No commit yet" and "real models wait for the developer's approval of the download": the first commit exists, and the models of five downloads are in the library. Only the 11 Sketchfab models still wait.

## 6. What is not in the repository

| Thing | What it is | How to get it |
|---|---|---|
| `node_modules/` | The four packages | `npm ci` |
| `dist/` | The built pages | `node tools/build.mjs` |
| `results/` | The raw result files of the first machine | Not needed. The documents quote their numbers. The render-cost records and the pictures are copied to `docs/spike/evidence/`; the other raw files exist only on the first machine, and the bench scripts make them again. A path that starts with `results/` in a document names such a file |
| `assets/incoming/` | The raw model downloads (14 MB) | Needed only to run `tools/convert-models.mjs` and for the 2 skipped tests. The game does not need them: the converted GLB files are in `public/assets/models/`. See below |
| The commit hook | A clone has no hooks | Section 7, rule 10 |

The raw downloads, if the model conversion must run again. Each download needs the developer's yes. `assets/conversions.json` has the SHA-256 of every source file, and for each archive its file address and its SHA-256. For the soldier it has the page address: the file was downloaded by hand from that page.

| Put it here | Source | Bytes |
|---|---|---|
| `assets/incoming/zsky-vehicles-pack/extracted/Military_Vehicles_LP/OBJ/` | `military_vehicles_lp.zip`, [OpenGameArt, "Vehicles pack"](https://opengameart.org/content/vehicles-pack), by Zsky, CC BY 4.0 | 4,985,292 |
| `assets/incoming/zsky-military-base-pack/extracted/Military_Base/OBJ/` | `military_base.zip`, [OpenGameArt, "Military base pack"](https://opengameart.org/content/military-base-pack), by Zsky, CC BY 4.0 | 5,866,438 |
| `assets/incoming/soldier-jtoastie/soldier.glb` | "Soldier" by J-Toastie, [Poly Pizza](https://poly.pizza/m/9wbCF0iWpu), CC BY 3.0. The site refused command-line downloads with a bot check, so the developer downloaded the file in a browser | 720,836 |

For each of the two archives:

1. Check the SHA-256 of the archive against `archiveSha256` in `assets/conversions.json`. The tool checks the hash of every file that it reads, but not the archive.
2. List the entries before you extract. No entry may be a link or a path that leaves the folder.
3. Extract only the `OBJ/` folder and `License.txt` into `extracted/`, and keep the folder names of the archive.

## 7. Rules of the project

1. **The game is original.** The reference game is a design reference only. Never copy or port its code (the source is under GPL v3, and a port is an adaptation). Use no name, faction, unit, art, audio, map or data file of it or of another game. The three faction themes USA, China and Soviet are real-world themes that the developer chose; their design must be the project's own, and the study (pitfall 10) suggests a light fictional layer over them. A unit that is drawn by a model of real hardware gets a generic name, and national and maker's marks are removed. Written in: [research/reference-game-study.md](research/reference-game-study.md), "Licence", "Rule for this project" and pitfall 10; [assets/asset-shortlist.md](assets/asset-shortlist.md), section 1 (no copy of a unit, building or character of an existing game) and section 6 (generic names, no marks).
2. **Every shipped model has a ledger entry** with author, source, licence and hash, and `node tools/check-assets.mjs` passes. Allowed licences (asset-spec section 5): `own`, `CC0-1.0`, `CC-BY-4.0`, `CC-BY-3.0`, `CC-BY-SA-4.0`; for fonts also `OFL-1.1` (the developer, 2026-12-10). No model that was taken out of a game: check where a model comes from yourself, because the licence label of an uploader does not prove it (asset-shortlist sections 1 and 3).
3. **Downloads need the developer's yes**, with file name, source and size. On asset sites make few requests, with pauses: after a burst of about 130 page requests, one site answered with a bot check (probably a rate rule; not proven). Never work around a bot check or a login.
4. **Model files and archives are untrusted input.** Only the project's own reader and converter parse model files. An archive is unpacked only after the checks of section 6. Nothing from a download is run. The engine trial has one exception: Unity's glTF importer reads copies of the 8 model files of a match and the ground files of the trial kit (engine-trial-spec, section 9, rule 9). The Unity build of the branch `unity` has the same exception: Unity's glTF importer reads the copies of those 8 model files under `unity/Assets/Rts/Models/`, which `node tools/unity/sync-assets.mjs` makes, and a model that the developer adds there by the rules of [unity/unity-layer.md](unity/unity-layer.md), section 4.
5. **The simulation stays pure and deterministic** (sim-spec section 2): integers only, a short list of allowed `Math` members, no clock, no environment, no import from outside `src/sim/`, a fixed order of iteration. The purity check and the golden fixture `test/fixtures/golden-hashes-seed1.json` guard this. Write the fixture again only when a rule changes on purpose, and say so in the spike log. The tie rules commute with a half turn of the map (match-spec section 11). They hold for two players on a point-symmetric map only: another map shape or player count needs new tie rules and the measurement with swapped starts, because the match gate cannot see a start bias.
6. **Tool rule** (stack decision, section 2): the project adds no native program, because an agent can read and check a package of plain JavaScript but not a native program. It uses packages of pure JavaScript, with exact version pins (stack decision, section 10), no release younger than 7 days (spike log, day-1 gate), and installs from the lockfile. The reason for the 7 days: a bad release is usually found in its first days. TypeScript stays on 6.x, because 7.x ships a native compiler. A new package, a new version or a new program is a decision of the developer. `gitleaks` (a native program) and `pre-commit` are the exception: the developer installs them, not an agent (rule 10). One more exception, decided by the developer on 2026-12-07: the engine trial may use Unity on a second laptop, within the rules of its contract (engine-trial-spec, sections 4 and 9). The Unity build of the branch `unity` uses Unity on that laptop too, by the developer's decision of the same day (section 0). The browser build keeps the tool rule.
7. **No package runner for agents:** no `npx`, no `npm install`, no `npm exec`. The only npm command that an agent runs is `npm ci`. Type-check with `node node_modules/typescript/bin/tsc`. Reason: an agent's `npx` once fetched a package that nobody had approved (spike log, "process fault"). That note allowed `npx` for the installed `tsc`; this rule is stricter and replaces it.
8. **TypeScript stays erasable:** no `enum`, no `namespace`, no parameter properties, no decorators; relative imports end in `.ts`. There is no bundler: the build only strips types.
9. **Measure honestly.** Write the gate with its numbers before the runs. Keep what was measured apart from what is inferred, and give the number of runs. A frame time counts only while the page is on screen: a hidden or covered window slows the animation frames. The benchmark page needs `bench=1`; without it the page draws only the units that player 0 sees. When the window cannot be on screen, measure forced frames and say so. The script of the earlier forced-frame runs is `docs/spike/evidence/unit-models-render-cost-method-2026-12-07.js`; the fixed order of its runs is in `method.order` of `unit-models-render-cost-2026-12-07.json` and of `scout-jeep-render-cost-2026-12-07.json` in the same folder. After a back-to-back run with `models=1` the benchmark page stops with an error about a time step below 0; the error comes after the timed frames and is expected.
10. **Secrets and commits.** No secret in any file. The gitleaks hook runs before each commit (`.pre-commit-config.yaml`, `.gitleaks.toml`; developed with gitleaks 8.30 and pre-commit 4.7). A clone has no hook. The developer installs `gitleaks` and `pre-commit` and runs `pre-commit install`; an agent does not. If the developer asks for a commit and `.git/hooks/pre-commit` is missing, say so and do not commit. Never commit with `--no-verify`, and never weaken those two files. Never commit or push unless the developer asks.
11. **The repository is public.** Keep personal and machine-specific details out of every file and commit message: no names of people, e-mail addresses, account names, host names, paths outside the project, or settings of a machine. Write "the developer", not a name. Commit with the same author name and e-mail address as the earlier commits (see `git log`). For a measurement, name the hardware as line 5 of the spike log does (CPU, memory, display, OS, Node and npm versions).

## 8. Verified and not verified

Verified on the first machine at source hash `d3edc408c7b3`:

- Every check of section 4. With the raw downloads present, 859 of 859 tests pass and `convert-models --check` passes for 8 models.
- On a copy of the commit without the ignored files: section 4 as listed, and a `dist/` folder that is byte-identical to the one of the working folder.

Not verified or not measured:

- A fresh clone on another machine, and Linux and Windows.
- Real Chrome and Safari. Every browser run was in Chromium 156 in an embedded browser pane, not in a release of Chrome.
- The frame time on screen with the models. Only forced frames were measured (spike log, "what all models cost" and "what the jeep saves"). The cause of rare slow frames (0.14 to 0.59 s) in the paced runs is not known.
- A GPU weaker than the one of the first machine. There the models cost 1.6 to 3 times the GPU work of the built-in shapes.
- The render gate with a 4 times slower CPU (inferred pass only).
- A remembered structure under fog that is drawn by a model, seen in a browser (a unit test stands for it).
- The cost of the pickup against the truck, and the cost of the building models (the benchmark scene has no harvester and no structure).
- A normal map, an emissive texture and `BLEND` or `MASK` materials with a real model file (test files only).
- Full screen, edge pan and the group keys with Ctrl or Cmd, with real keys.

The contracts list more: asset-spec sections 10.9, 12.10 and 13.5, play-spec section 17.

Every performance number in the documents comes from one machine (Apple M4 Max, 36 GB, a 120 Hz display). Do not compare numbers across machines. When the developer asks for performance work on a new machine, measure again and add the hardware to the spike log.

## 9. Open work

**On the branch `unity`: the first test round of the Unity build** (section 0). Then: fix what the round shows, and run the frame-time and look gates of the engine trial on the Unity build. The file `.gitattributes` of this branch (line endings of the hashed map files) also belongs on `main`.

**Chosen next (2026-12-07): the engine trial.** The developer decided to test Unity 6.3 LTS on a second laptop before more drawing and page code is written: [spike/engine-trial-spec.md](spike/engine-trial-spec.md). The trial starts with stage 0 of that file, when the developer says so. Until the trial ends, two things wait unless the developer says otherwise. First, the browser build gets no new drawing or page work except what the contract names (the trial kit and the look pass). Second, nothing changes under `src/sim/`, `src/ai/`, `src/data/`, `src/match/`, `src/scenario/` or `maps/`, and the 8 models of a match stay as they are: the draw files, the five views and gate P of the trial depend on them (contract, section 9, rule 7). Design work on paper does not wait. The state of the trial is in `docs/spike/engine-trial-log.md` on the branch `engine-trial`; if that branch is not on the remote, ask the developer if the trial still runs.

The other open work. The developer chooses; nothing of this list is started. While the trial runs, these wait unless the developer says otherwise: items 3, 4, 5, 8 and 9, and the part of item 6 that puts the factions into data. Item 7 may add models, but it may not change the 8 models of a match. Items 1, 2, 10 and 11 do not wait. But from the look pass of the browser build until the look test is scored, items 1 and 2 do not show the build of the branch `engine-trial` to the developer (contract, section 7.3).

1. The developer accepts or rejects the look of the models (the asset sheet and a match). This closes the model part of the day-4 gate. A rejection changes the art direction, not the stack (stack decision, section 8). The look test of the engine trial (section 7.5 of its contract) also shows the browser build after a look pass.
2. Measure the frame time on screen with the models, and run the browser gate in real Chrome and Safari. Stage 0 and section 7.4 of the engine trial give the first of these numbers on a second machine.
3. A credits screen. CC BY needs the names of the authors where a player can read them: Zsky, J-Toastie, madtrollstudio. The ledger has the credit lines.
4. A difficulty setting, and fog of war for the computer player. A match lasts about 3.5 minutes of game time, because the first attack decides it.
5. Look and feel: the jeep has no gun, but the scout car shoots; the soldiers of one group overlap in tight columns; the dark slab shows around the smaller buildings; health bars, selection rings and the hit test still use the sizes of the built-in shapes, not of the models (asset-spec sections 10.9 and 12.7).
6. The design of the factions (units, structures, what differs), then the factions as data. First ask the developer the open question of the stack decision, section 11: which setting makes a Soviet faction fit a modern game. The plan there (section 10) is one faction and one map first, then factions 2 and 3 as data.
7. More models. 11 shortlisted Sketchfab models wait for a sign-in by the developer (asset-shortlist section 9). Big battles need lighter models or levels of detail.
8. Known defects, open. Read both lists before you call a behaviour a regression. Match-spec section 10: harvesters that meet exactly head-on push each other back for good (the computer player works around it); no rule for a match where both players have nothing left; the match setup and the computer player copy the simulation's exit-tile and blocked-tile logic. Play-spec section 17: orders on their way are not counted by the buttons; rings and the ghost show through hills; a unit that chases a target out of sight stays hidden until it fires; the status keeps `RUNNING` while the game is paused; small windows.
9. Rules that are not built: sound, rally points, cancel and refund, sell, repair, an attack order on one target, patrol, guard, formations, alerts, camera rotation, saved games, replay playback (play-spec section 16).
10. One more open question of the stack decision, section 11: how the game reaches players. The other one, a short trial of plan B, is replaced by the engine trial.
11. Project files that are not written: a README, a licence for the project's own code, and an instructions file for coding agents with the rules of section 7.

## 10. How the earlier sessions worked

These steps are for the work that the developer chooses, not for the set-up.

1. Contract first: write or amend the contract in `docs/spike/` before the code, with the gate and its numbers.
2. Build, then have the code reviewed by readers who did not write it. Fix every confirmed finding in the code with a test that fails without the fix. Fix a finding in a contract in the contract text. Write down a finding that is not fixed as a decision.
3. Run the checks of section 4 yourself, and look at the page yourself. A render bug was once reported as an art problem (spike log).
4. Add a dated note to the spike log: what was measured, how many runs, and what was not measured.
