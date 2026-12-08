# Engine trial: Unity 6.3 LTS against the browser build

Date: 2026-12-07. Status: plan, not started. Every gate and every decision rule of this file was written before any run.

This file is the contract of a short trial. It is for the AI coding agent that runs the trial, and for the developer. Read [../handoff.md](../handoff.md) first. Why the trial exists: [stack decision](../research/tech-stack-decision.md), section 13.

Words of this file:

- **The trial laptop** is the laptop on which the trial runs. It is not the machine of the spike log.
- **The browser build** is the game as it is today: TypeScript and Babylon.js.
- **An arm** is one side of the comparison: the Unity arm, or the browser build.
- **LTS** is a long-term support release of Unity.
- **Batch mode** starts a Unity program from the command line with no window and no person. In this trial that program is the editor. A player can also start in batch mode; section 5 does not allow it.
- **The back end** of a Unity player turns its C# code into machine code. Mono does it while the player runs. IL2CPP turns the code into C++ first, and needs another program for that.
- **Vertical sync** makes each frame wait for the next refresh of the display.
- **A render target** is a picture in the memory of the GPU. A camera draws into it in place of the window.
- **p50, p95 and p99** of a list of frame times are the times that 50%, 95% and 99% of the frames do not exceed. **Nearest rank** takes that value from the sorted list as it is.
- **A look pass** is a fixed number of hours of agent work on the look of one arm (section 7.3).
- **A slot** is one place in the fixed order of the frame-time runs (section 7.4).
- **A prefab** is a saved Unity object that scenes use again. **A `.meta` file** holds the id that Unity gives to a file.

## 1. Question

Should the project move from the browser build to Unity 6.3 LTS?

On paper the two tie at 3.94 of 5 (stack decision, section 13). These scores are judgements of AI agents. For the browser build the judges had this project's measurements. For Unity they had only reports from other projects, because this project has measured nothing in Unity. The code that a move throws away (drawing code and page code) grows with every week of work. So the question is tested now, with numbers, and then closed.

The trial measures three things:

1. **Agent loop.** Can the agent build, test and see a Unity scene with almost no help from a person? (Gates G1 and G2, section 5.)
2. **Frame time.** Can Unity draw 500 model units at 16.7 ms per frame or less, which is 60 frames per second, on the trial laptop? (Gate G3, section 7.4.)
3. **Look.** With the same models, map and camera, and a look pass of the same length, which picture does the developer prefer? (Gate G4, section 7.5.)

The frame of the test:

- Hypothesis: Unity passes all four gates (G1 to G4).
- Default: the project stays on the browser build. The burden of proof is on Unity: the project moves only after a pass of G1 to G4 and of gate P (section 10), and then by a decision of the developer.
- Control: the browser build on the same laptop, with the same scene files, the same camera, the same pixel size and a look pass of the same length.
- Not decided here: Godot or Unreal; how the game reaches players.

## 2. Decision rules

| Result | Decision |
|---|---|
| G1 or G2 fails (stage 1) | Stop the trial. Stay on the browser build |
| G3 fails, after the rule for a slow laptop (section 7.4) | Stop the trial. Stay |
| G4 fails | Stay |
| A gate cannot be decided by its own text, or the shadow proof of the Unity arm fails (section 7.4) | That gate fails. Stay |
| A stop rule of section 3 is hit | Every gate that has not passed counts as failed. Stay |
| The trial kit is not accepted yet (section 6) | No verdict. The trial waits for the kit. This is not a result about Unity |
| The waits for the kit (section 6) add up to more than 30 days | The trial ends as "not finished". The engine question stays open, and the wait of the handoff (section 9) ends |
| G1 to G4 pass, and gate P fails or runs out of time | Stay |
| G1 to G4 and gate P pass | The developer decides about a migration |

After a "stay", the engine question is closed until one of these happens:

- the developer chooses Steam or a desktop app as the main way to reach players;
- a gate of the browser build fails in a real browser or on another machine, when it is run as its own contract says. A failure of `/gate.html` in stage 0 counts; the crowd numbers of section 7.4 do not;
- the developer rejects the look of the browser build for a reason of drawing (light, shadows, effects), not for a reason of the models.

## 3. Time box, human steps, stop rules

**Time box of the Unity arm:** 16 hours of agent work for G1 to G4. Stage 1 may use at most 4 of them. The Unity look pass (3 hours, or less: section 7.3) is part of the 16 hours.

- Agent work is the wall-clock time of the work blocks of the Unity arm. A wait for Unity (an import, a build, a start of the player or of a test) is part of a block.
- The time from a question to the developer until the answer is a pause. A pause is not counted, but only while no agent of the Unity arm works and no Unity program of the arm runs.
- The agent writes the start and the end of every work block and of every pause into the trial log. If helper agents work at the same time, the hours do not add up; the log says how many agents worked in the block.
- Not counted in the 16 hours: stage 0, the install phase, the trial kit, the work of the browser build (its cycle, its look pass, its shadow proof and its runs), and the look test.
- The trial ends at the latest 7 days (168 hours) after the first run of R1 (section 5). Three stretches are not counted in the 7 days. First, the time from each log line "waiting for the kit" until the kit is accepted on the trial laptop (section 6). Second, the work of the browser build: its cycle, its look pass, its shadow proof and its runs. Third, all time after the end of the Unity look pass: there only the 16 hours count.
- These limits end when G4 is scored. Gate P has a clock of its own (section 10).

**Human step:** one action of the developer on the trial laptop that the Unity arm needed in order to go on. Examples: a click in the editor, in the Hub or in a dialog of Unity or of the operating system; a setting; a Unity window brought to the front; a Unity program started by hand; a fix. One step is everything that the developer does for one cause in one go, for example all the clicks in one dialog.

These are not human steps, but the log lists them:

- the start of an agent session;
- an approval that the coding agent's own tool asks for;
- a yes to an install, a download or a package (section 9, rule 1);
- an action that only the browser build needs, and an action that the developer does in the same way for both arms (for example to connect the charger);
- a look at a picture that this file asks for, and the answers of the look test.

The agent writes each human step into the log when it happens. The developer reads the list at the end of each stage. A step that the agent or the developer names counts.

**Stop rules.** Stop the trial and write the reason into the log when one of these happens:

| Phase | Stop rule |
|---|---|
| Install phase (section 4) | It takes more than 3 hours of the developer's own time |
| Stage 1 | 4 hours of agent work without a pass of G1 and G2, or a 4th human step |
| Whole trial after the install phase, until G4 is scored | 16 hours of agent work, a 7th human step, or the 7 days |
| Any stage | A person repairs a file of the Unity project (a scene, a prefab, a material, a settings file or a `.meta` file): G1 fails at once |

## 4. Stage 0 and the install phase

**Stage 0** (the agent; no install):

1. Copy into the trial log the table of checks that the start prompt of the handoff gave in this session (handoff, sections 3 and 4). If this session did not run them, do the set-up and every check now. The trial starts only when no check fails. Two results do not block the trial: a browser check that is "not run" because the session has no browser tool, and a different source hash on Windows (handoff, section 4).
2. Make the branch `engine-trial` from `main`. Every file of the trial goes to this branch, with one exception: the trial kit is built on `main` (section 6). Check that `.git/hooks/pre-commit` exists; if it does not, tell the developer what a commit on this laptop needs (handoff, rule 10). Commit only when the developer asks. Ask the developer at the end of stage 1 and at the end of each look pass: "Shall I commit the trial work on engine-trial now?"
3. Start the trial log (section 8) with the hardware: CPU, GPU, memory, the display's pixels and refresh rate, the operating system, and the versions of Node, npm and the browsers.
4. Optional, 3 minutes, only if a release of Chrome is installed (do not install it): the developer opens `/gate.html` in Chrome with the window on screen; then the agent runs `node bench/gate-report.ts`. The numbers go into the log, not into a gate of this trial.

**Install phase.** The developer does every step, in this order. The agent says what to install and why. The agent never signs in and never types or reads a password, a licence file or a key.

1. **Unity Hub**, from Unity's own site.
2. **Sign in and add a licence**, in the Hub. The developer chooses a licence that Unity's terms allow (`unity/c2`). The evidence covers the sign-in of Unity's command-line tool, which opens a browser, and the activation of a licence from the command line, which the agent never does (`gap1/c7`). The stack decision (section 4.3) found that a licence is activated in the Hub. How the Hub adds a licence is not in the evidence: check it in the Hub.
3. **The editor**, in the Hub: Unity 6.3 LTS (version 6000.3.x), the newest patch that is at least 7 days old (handoff, rule 6). Unity names 6.3 as the latest LTS, supported until December 2027 (`unity/c1`). On a Mac with Apple silicon, take the Apple silicon build. Add no code editor that the Hub offers, and no module, with one exception. The trial uses the desktop player of the laptop's own system with the Mono back end. Unity's release page lists no module of its own for that player, which suggests that the editor brings it; no page of the manual says so. If the Hub shows this build support as a module that is not installed, add it.
4. **The route of R5** (section 5). The agent recommends route B, which needs no more installs, and the developer chooses the route for stage 1. Only for route A: the Unity command-line tool (the evidence calls it the Unity CLI) and Unity's plugin for the coding agent (`unity/c16`, `gap1/c4` to `gap1/c6`). Route A also needs the Unity Pipeline package inside the project, which lets the tool drive a running editor (`gap1/c4`); it is added in R1 with its own yes. In the guide that the evidence cites, the tool was a beta and the package experimental, tested with Unity 6000.6; the evidence names no test with 6.3 (`gap1/c5`).

For each step the agent writes the name, the source, the version and the size into the log before the developer confirms. The agent reads them from Unity's public pages, or the developer reads them from the dialog. To read a public page is not a download. After each step the agent asks the developer how many minutes of the developer's own time it took.

The install phase ends when the editor is installed and the developer says that the licence is active. If the first run of R1 shows a licence error, the install phase is not over. After the install phase every action of the developer counts by section 3, also an action in the Package Manager window.

**Packages.** Packages come from Unity's package registry. `Packages/manifest.json` names them, and `Packages/packages-lock.json` records the versions that Unity resolved.

- Before R1, ask one yes for the packages that Unity adds by itself to a new project. They are not known before the run: list them with their versions in the log right after R1.
- Then ask a separate yes, with name, source and exact version, for each of these: the Universal Render Pipeline (`com.unity.render-pipelines.universal`), the Test Framework (`com.unity.test-framework`, unless Unity added it already) and Unity's glTF importer (`com.unity.cloud.gltfast`). Take the newest stable version that supports the installed editor and is at least 7 days old; take no preview and no experimental version.
- Before the yes, name the packages that a package brings with it, from its documentation. After the fetch, compare with `Packages/packages-lock.json`, and ask again for every package that was not named.
- After the yes, the agent writes the name and the version into `Packages/manifest.json`, and Unity fetches the package. This is not a human step.

**Not installed and not used in this trial:** Unity's AI assistant and its MCP server, because they need Unity Cloud and a trial or a paid plan (`unity/c15`). Also not: anything from the asset store, Blender, the IL2CPP back end and a .NET SDK.

The project uses no Unity Cloud service and no other online service. The editor's own contact with Unity (the licence check, usage data) is not in the project's hands; the log notes it.

## 5. Stage 1: the agent loop (at most 4 hours)

Stage 1 needs nothing from the browser build but the 8 model files. It answers the main unknown first and cheaply.

Build, all from code:

- **R1.** A Unity project in `engine-trial/unity/`. Make it with the editor in batch mode and its option `-createProject`, with a log file under `results/engine-trial/`. Never start the editor on the root of the repository. Right after that, write `engine-trial/unity/.gitignore` (section 9, rule 6). Then add the approved packages. An editor script sets the colour space to linear, makes the Universal Render Pipeline asset, sets it as the default pipeline, and sets the same asset on every quality level, so that no level uses another one. The script writes the colour space and the pipeline in use into the log.
- **R2.** Copy the 8 model files of a match (appendix A.2) to `engine-trial/unity/Assets/Models/`, with the folder names of `public/assets/models/`, and import them with the glTF importer. The files stay unchanged.
- **R3.** One scene that a script makes. It has a flat ground and the 8 models in one row along x, 5 tiles apart. Fit each model by the rules of appendices A.3 and A.6. Give the five unit models facing 0, so that their fronts point to +x, the right of the picture. Place the three structures as the game places them. Give the models the two army colours in turn. Add one sun light with shadows. Use the camera of appendix A.1, with its target at the middle of the row and a radius that shows the whole row. Each soldier stands in frame 0 of its clip `idle`.
- **R4.** One automated test that runs from the command line (`gap1/c3`) and fails when an import is wrong. For each model it checks the triangle count and the fitted size of appendix A.2: within 1% for the six rigid models, within 5% for the two soldiers. It also checks the front and the mirror with the numbers of appendix A.6. Give the test run a result file outside the Unity project, and read the result from that file, not from the exit code (`gap1/m3`). Do not pass the option `-quit` to a test run: the documentation says that the editor then quits before the tests end. It does not say that the editor quits by itself after the run, so give the run a time limit.
- **R5.** One command, or one short script, that writes a PNG of the scene with exactly 1920 x 1080 pixels with no person at the laptop.
- **R6.** Five timed cycles: change one visible value in a C# file of the Unity project (for example the colour of the sun), so that Unity compiles the change; run R5; get the new PNG. A value that the player reads from a data file does not count. After the fifth cycle, put the value back; this is not part of a cycle.

The two routes of R5. The developer chose one in the install phase; write it in the log:

- **A.** A running editor that the Unity command-line tool drives (`gap1/c4`, `gap1/c5`). A running editor is needed, and a picture of overlay UI can come out black (`gap1/c5`). With the editor open, batch mode cannot open the project (`unity/c18`), so the test of R4 must run in the open editor through the tool. The evidence does not say that the tool can do this: check it before you choose route A.
- **B.** No extra tool. Build a desktop player with the editor in batch mode (`unity/c18`, `gap1/c1`), into `engine-trial/unity/Builds/`, which git ignores. Start the player from the shell as a normal window, not in batch mode: it is not documented that a player in batch mode draws (`gap1/c2`). The player draws the camera into a render target of 1920 x 1080 pixels, writes the PNG and quits. A capture of the window is not allowed, because its size depends on the window. On route B the player is built again in each cycle of R6.

In both routes the PNG must show the colours that the window shows. In linear colour, a picture that is read back without the change to sRGB comes out too dark (appendix A.6).

**Gate G1** passes when all of these hold:

- Stage 1 used 3 or fewer human steps, and no person repaired a file (section 3).
- The test of R4 passes from the command line. It fails when one expected number is changed on purpose (show this once, then put the number back).
- The PNG of R5 has 1920 x 1080 pixels and at least 1,000 different colours (the command below). It shows the 8 models the right way up, the five units with their fronts to the right, two army colours, and shadows on the ground. The agent writes what it sees. The developer confirms with one look; without this confirmation G1 fails.

**Gate G2** passes when the median of the five cycles of R6 is 90 seconds or less. A cycle runs from the modification time of the saved C# file to the modification time of the new PNG. Each new PNG must differ from the one before it where the changed value shows: prove it with a short Node script in `engine-trial/tools/` that uses `tools/lib/png.mjs` and prints the number of pixels that differ.

The same cycle of the browser build is measured in stage 2 (section 7, step 2), with the playback page and the picture route of the trial kit: five cycles that change one visible value in a file under `src/render/`. After the fifth cycle, put the value back, build again, and check that the source hash is again the value after the merge of the kit. Both numbers go into the log. The browser's number is not part of G2.

The colour count, with the project's own PNG reader. Run it from the root of the repository. The reader takes 8-bit RGB or RGBA files without interlace; it rejects palette files, and the command gives a wrong count for a grey file:

```bash
node -e "import('./tools/lib/png.mjs').then(async (m) => { const fs = await import('node:fs'); const p = m.decodePng(fs.readFileSync(process.argv[1])); const seen = new Set(); for (let i = 0; i < p.data.length; i += p.channels) seen.add((p.data[i] << 16) | (p.data[i + 1] << 8) | p.data[i + 2]); console.log(p.width + ' x ' + p.height + ', colours ' + seen.size); });" picture.png
```

If G1 or G2 fails, stop here (section 2).

## 6. The trial kit (needed for stage 2, not counted)

Stage 2 compares two drawings of the same scene. The browser build has no tool yet that writes down a scene, plays it back at a fixed tick and camera, and saves a picture. These tools are the trial kit. They are engine-neutral.

- **When.** The kit is not needed before G1 and G2 pass. The developer decides when it is built: after stage 1, which is the cheaper path if stage 1 fails, or earlier.
- **Where.** On the browser build, on `main`, in a session and on a machine that the developer chooses. Never build the kit in a folder that holds trial files that are not committed. The kit changes `src/`, so it gives a new source hash, and section 4 of the handoff gets the new expected values.
- **Its contract** is `docs/spike/trial-kit-spec.md`. It gives the exact file formats, the SHA-256 of each draw file from the machine that built the kit, and the five final views.
- **Into the trial.** When the kit is pushed on `main`, the agent fetches it and merges `main` into `engine-trial`. The merge is a commit and needs the developer's yes.
- **If stage 1 passes and the kit is not accepted:** stop after stage 1, write "waiting for the kit" into the log, and tell the developer: "Stage 1 passed (G1, G2). Stage 2 needs the trial kit of section 6 on main. Where shall it be built?" The clocks of section 3 stop until the kit is accepted on the trial laptop.
- **A later wait.** When a check of the kit fails after the merge, or when stage 2 finds a fault of the kit: write "waiting for the kit" into the log, stop, and ask the developer where the kit is repaired. The kit then counts as not accepted, and the clocks stop, until the repaired kit passes the checks below.

The design is fixed here:

| Part | What it does |
|---|---|
| Draw files | Node writes what the simulation asks a renderer to draw: one record per tick, whole numbers only, plain text lines that a C# program reads with its standard library. Two files: the **match file** (seed 4, map `spike-crossing`, every tick from 0 to 6314) and the **crowd file** (the two-army scenario of `src/scenario/`, seed 1, 250 units per side, ticks 0 to 1050) |
| Values per entity | Type, owner, state, position, facing, hit points, and the values that a renderer would have to derive: the ground height, the up direction of a vehicle on a slope, the aim angle (from the simulation's own integer angle function), and for a structure its base height, its growth and its slab |
| Ground files | The ground of each scene as a GLB file with its colour picture, made by the project's own code, and the water level. The ground of the crowd file is flat |
| Playback page | A page of the browser build that draws a draw file with the parts of the match page. Options: the view (tick and camera), a frozen tick, the pixel size of the canvas, shadows on or off, a timed run, forced frames. It saves pictures and the list of every frame time |
| Picture route | The local server stores a PNG that a page sends, under `results/`, in the folder that the request names |
| Frame summary | One tool for both arms. Input: a list of frame times. Output: p50, p95 and p99 (nearest rank, as `src/web/timing-stats.ts`), the maximum, and the share of late frames |
| Picture tool | Counts the colours of a picture, and compares pictures band by band (the shadow proof of section 7.4) |
| Pair builder | Makes unlabelled pairs of pictures with a hidden key, and scores the answers (section 7.5) |

**Not drawn in either arm:** fog of war, health bars, selection rings, order markers, particles, resource piles, the HUD and the minimap. Reasons: a watch match has no fog; particles are random; the rest is overlay and adds work to the Unity arm without a gain for the decision.

**The five views of the look test** (proposal; match file; game time in ticks):

| View | Tick | Camera target (x, z) | Radius | In view |
|---|---|---|---|---|
| 1. Base | 620 | (20, 20) | 30 | The blue headquarters and barracks, the factory under construction, harvesters |
| 2. Close-up | 1200 | (26, 18) | 20 | Harvesters next to the headquarters and the finished factory |
| 3. Army on the move | 2800 | (62, 42) | 30 | 10 blue units on the move: soldiers, a tank, a scout car |
| 4. Fight | 4800 | (106, 102) | 25 | A blue raid on the red base: blue soldiers, a tank and a scout car against red soldiers, a red tank and a red scout car, next to the red headquarters, barracks and factory |
| 5. Wide | 5400 | (64, 40) | 95 | Most of the map with both armies |

The "In view" texts come from the simulation. Nobody has seen these views in a browser yet. The builder of the kit checks each view in the playback page and may move a tick or a target. Then the builder writes the five final views into the kit's contract, before the first Unity picture of stage 2 exists. After that nobody changes them.

**The crowd run:** ticks 0 to 1050 of the crowd file at 30 ticks per second (35 seconds). Measured with the simulation: from tick 1 to tick 1050 all 500 units are alive and each one moves on every tick; the first unit dies at tick 1163. The camera target is (128, 86). The radius depends on the shape of the display, so that every unit is inside the view from tick 150 to tick 1050 (measured with the unit positions):

| Shape of the display (width to height) | Radius |
|---|---|
| 16:9 and 16:10 | 230 |
| 3:2 | 240 |
| 4:3 | 265 |

**The kit is accepted when:**

- its tests pass, and the checks of the handoff give the new expected values (on Windows a different source hash does not block, as in stage 0, step 1; it goes into the log);
- the SHA-256 of each draw file on the trial laptop equals the value in the kit's contract;
- a test of the kit shows that the last tick of the match file has the same entities, with the same type, owner and position, as the end of the match of seed 4;
- a script shows that every unit of the crowd file is inside the camera's view from second 5 to second 35, at the shape of the display that is used.

## 7. Stage 2: the same scene in both arms

The order of stage 2:

1. The Unity arm builds its player (7.2).
2. The edit-to-picture cycle of the browser build is measured, as R6 of section 5 does it for Unity.
3. Both arms get their look pass (7.3). Between the two passes, the shadow proof of the browser build is made (7.4).
4. The frame time is measured (7.4).
5. The look test comes last (7.5).

The developer sees no picture of stage 2 before the look test.

### 7.1 Fixed and free

| Fixed in both arms | Free in each arm |
|---|---|
| The draw files, the ground files and the 8 model files | The lighting model and every light value, except the direction of the sun |
| Position, facing, aim and size of every unit and structure, and the clip of each soldier (idle, walk or fire by its state) | Materials and shaders |
| The camera of each view (appendix A.1) | The shadow method and its settings, within the rule below |
| The pixel size (see below) | Post-processing and anti-aliasing |
| The army colours `#2f6fe4` and `#d8433a` on the paint materials (appendix A.2) | How soldiers are animated, and how many copies are drawn at once |
| What is drawn: the ground, the water, every structure with its slab, every unit. Nothing else | The time within a soldier's clip |
| The direction of the sun: the light travels along (0.5, -0.65, 0.55), before it is made unit length (appendix A.5) | |
| Sun shadows of every unit and every structure are visible on the whole ground in the picture. The shadow distance is at least 1.8 times the camera radius, as in the browser build (appendix A.5) | |

- **The direction of the sun is fixed,** because it sets how much of the ground is in shadow, and the shadow proof of section 7.4 compares the two arms on that.
- **Pixel size of the pictures:** exactly 1920 x 1080.
- **Pixel size of the crowd run:** the native pixels of the display, in a window that fills the screen. The browser build draws its canvas at exactly that size. Unity draws at render scale 1, with no dynamic resolution and no upscaler. Each arm draws every frame at that size. The log has the size and these settings.
- **One look per arm.** In each arm the same build, with the same settings, draws the crowd runs and the five pictures. The log has the source hash of the browser build and the build time of the Unity player.
- The arms may differ in method. They may not differ in content: no unit left out, no model with fewer triangles or with another size than the fitted model (no level of detail, no flat stand-in), no lower pixel size.

### 7.2 What the Unity arm builds

- **R7.** A reader of the draw files in C#, with the standard library only.
- **R8.** A scene made by a script: the ground file, the water, the slabs, and the 8 models placed by the values of the draw file. No scene, prefab or `.meta` file is written by hand.
- **R9.** Pictures from one command: the five views as PNG files of 1920 x 1080 pixels, and a picture of one frozen tick of the crowd file, with shadows on or off (for the shadow proof of section 7.4).
- **R10.** The crowd run: play the crowd file at 30 ticks per second, move each unit in a straight line between two ticks, and write every frame time to a file. The same player can draw an empty scene, with no ground, no water, no units and no post-processing (for the vertical sync test of section 7.4).
- **R11.** A second automated test: the reader finds 6 entities at tick 0 of the match file (4 units and 2 structures) and 500 at tick 0 of the crowd file.

Until its look pass starts, the Unity arm uses Unity's default values or the values of appendix A.5 for lights, materials, shadows and post-processing. Any other change of the look counts toward the 3 hours of its look pass.

### 7.3 The look pass

Each arm gets 3 hours of agent work on its look, with one agent at a time and no helper agents. The browser build goes first, then Unity.

- Allowed: lights, materials, shaders, shadows, post-processing.
- Not allowed: a change of a model, of the ground, of a camera, of a size, of an army colour or of the direction of the sun; hiding a thing; a picture that is edited after it is drawn.
- The look must still pass the shadow proof of section 7.4. A look-pass session may run the proof on its own arm with the picture tool.
- **Fresh sessions.** Each look pass runs in its own new agent session. The developer starts it with the prompt below; this is not a human step. Each session writes its notes and its pictures only into its own folder. The agent of the trial copies the notes into the log after both passes are over.
- **Before the Unity pass.** A look-pass session cannot see the log. So before the developer starts the Unity look pass, the agent of the trial makes the shadow proof of the browser build (section 7.4), and writes into the log how many of the 16 hours are left and when the 7 days end. Then it writes the file `results/engine-trial/look-pass-unity/start.txt` with four things. One: the length of the pass. Two: the clock time at which the 7 days end. Three: the browser build's count 1 of each band. Four: the commands that build the Unity player, draw the five views and draw the three pictures of the shadow proof, with the path of the picture tool. The length is 3 hours minus the look work that already counted toward the pass (section 7.2), or less: the pass must end at least 1 hour before the 16 hours are over, because section 7.4 needs that time. The pass ends when its length is used, or when the 7 days end, whichever comes first. A shorter pass is written next to the result of G4.
- **No help from the developer.** During both look passes the developer gives no opinion on the look and sees no picture of stage 2. The agent does not tell the developer which arm made a picture before the look test is scored. The log lists every picture of stage 2 that the developer saw before the look test. If the developer saw one, of either arm, write "not blind" next to the result of G4.
- The browser build's look pass happens on the branch `engine-trial`. It changes only settings and shaders under `src/render/`. Its start values are in appendix A.5.

The prompt of the browser build's look pass:

```text
Read docs/spike/engine-trial-spec.md: sections 7.1 to 7.3, the shadow proof of section 7.4, section 9, and appendix A.5. Read docs/spike/trial-kit-spec.md for the playback page and the picture tool. You do the look pass of the browser build. Change only settings and shaders under src/render/, for 3 hours, alone. Write your work blocks, your changes, your questions and your pictures into results/engine-trial/look-pass-browser/. Show me no picture.
```

The prompt of the Unity arm's look pass:

```text
Read docs/spike/engine-trial-spec.md: sections 7.1 to 7.3, the shadow proof of section 7.4, section 9, and appendices A.5 and A.6. Then read results/engine-trial/look-pass-unity/start.txt: it has the length of your pass, the clock time at which you must stop at the latest, the shadow counts of the browser build, and the commands that you use. You do the look pass of the Unity arm. Change only files in engine-trial/unity/, for that length, alone. Do not read docs/spike/engine-trial-log.md, results/engine-trial/look-pass-browser/, src/render/, dist/ or any picture of the browser build, and do not ask git for their changes or their history. Write your work blocks, your changes, your questions and your pictures into results/engine-trial/look-pass-unity/. Show me no picture.
```

### 7.4 Frame time (gate G3)

Scene: the crowd run of section 6, drawn with the settings of the look pass. The developer does not look at the screen during the shadow proof, the test and the runs of this section. The log says whether the developer was at the laptop; it names no person.

**Shadow proof, before the runs.** Each arm saves three pictures of tick 600 of the crowd file, with the camera of the crowd run, at the pixel size and with the settings of the runs. Nothing moves between the three pictures: the same tick, no movement between two ticks, the same time in the clip of every soldier. Pictures A and B have shadows. Picture C has none. The picture tool cuts each picture into three bands of equal height: the far band (the top rows), the middle band and the near band (the bottom rows). In each band it counts two things:

- count 1: the pixels that are at least 8 of 255 darker in A than in C (the mean of red, green and blue);
- count 2: the pixels that differ by 8 of 255 or more between A and B.

The proof of an arm passes when, in each band, count 2 is less than a tenth of count 1. For the Unity arm, count 1 of each band must also be at least half of the browser build's count 1 of that band. The proof of the browser build is made right after its look pass, so that the Unity arm knows this floor before its own look pass (section 7.3). The proof of the Unity arm is made after its look pass. The browser build is the control. If one of its bands has a count 1 of 0, check the kit first: when the option for shadows or the picture tool is faulty, the trial waits for the kit (section 6). When the kit is sound, the browser build has no proof, and the floor of the Unity arm uses the counts as they are. Without the proof of the Unity arm, G3 fails. Without the proof of the browser build, the log marks the browser's frame times as made without a proof. They serve the rule for a slow laptop in one direction only. A browser build with fewer shadows is not slower, so a median above 16.7 ms shows that the laptop is slow. A median of 16.7 ms or less does not show that it is fast: then stop and ask the developer (section 9, rule 10).

**Vertical sync test, before the runs.** The Unity player draws an empty scene twice, for 10 seconds each: no ground, no water, no units and no post-processing. Both runs use the conditions of the runs below: the native pixels in a window that fills the screen, the window on screen and in front, the charger and the same power mode. The first run has vertical sync on. The second run has vertical sync off and no frame-rate limit (in Unity these are `QualitySettings.vSyncCount` and `Application.targetFrameRate`; check them in the installed version). Let T be the median frame time of the first run, and U the median of the second run. Let D be the refresh interval that the operating system reports for the display; on a display with a variable rate, the interval of its highest rate. The test has three results:

- U is less than 0.9 of T: the player can switch vertical sync off. G3 is decided by its own text.
- U is at least 0.9 of T, and T is less than half of D: vertical sync is on in neither run, so the player draws without it. G3 is decided by its own text.
- U is at least 0.9 of T, and T is at least half of D: the player cannot switch vertical sync off.

**Runs.** One run is 5 seconds of warm-up and then 30 measured seconds. The window is on screen and in front. The laptop runs on its charger, in the same power mode for all runs, and no other heavy program runs. Before each run, wait 2 minutes with nothing running. Six slots in this fixed order: browser, Unity, Unity, browser, browser, Unity. The log has the start time of each run.

- **Unity:** a built player, not the editor and not a development build, with the Mono back end, with vertical sync off and no frame-rate limit. The player writes the time of every frame and the values of the engine's own frame timing (appendix A.6).
- **Browser (the control):** each browser slot is two runs in a release of Chrome, or in the browser that the developer names if Chrome is not installed. (a) A run on screen; a browser cannot switch vertical sync off, so this number cannot fall below the refresh interval of the display. (b) Forced frames: the page draws frames back to back and reads one pixel after each frame to wait for the GPU, as the earlier measurements did (spike log, "what all models cost").

**Gate G3** passes when the p95 frame time of Unity is 16.7 ms or less in each of its three runs (nearest rank, over the measured frames). The frame time is the time from the start of one frame to the start of the next, by the player's own clock.

**If the player cannot switch vertical sync off,** this rule takes the place of the gate; write in the log that you used it. With vertical sync on, the display shows each frame for a whole number of refresh intervals, so the rule needs a refresh rate that 16.7 ms fits: 60 Hz or 120 Hz. The developer sets the display to a fixed rate of 60 Hz, or of 120 Hz if 60 Hz is not offered, with any variable rate off, for the test and for all six slots. This is the same for both arms, and it is not a human step. Then do the test again. If it now has another result, follow that result. If not, T must be within 2% of 16.67 ms or of 8.33 ms. If the display offers neither rate, or T does not fit, stop and ask the developer (section 9, rule 10). A frame is late when it takes longer than 18.4 ms, which is 16.7 ms plus a tenth. A player can keep more than one frame in work at a time; then it does not wait for the display after each frame, and a frame of 20 ms stays 20 ms by its own clock. So the median counts too. G3 passes when each Unity run meets all four limits:

- at most 5% of the frames are late;
- the median frame time is at most 1% above 16.67 ms, or above T if T is larger;
- the p95 of the CPU time of the main thread per frame is 16.7 ms or less;
- the p95 of the CPU time of the render thread per frame is 16.7 ms or less.

The GPU time goes into the log and does not decide: Unity's documentation says that it can be 0, and that on a Mac it can be larger than the frame time.

**A laptop that is too slow.** This rule is used at most once, and only when Unity fails G3 at the native pixel size and that size is larger than 1920 x 1080. If the median of the three forced-frame p95 values of the browser build at the native size is also above 16.7 ms, the laptop cannot decide at that size. Then do the shadow proof, the vertical sync test and the six slots again, with every frame of both arms drawn at 1920 x 1080 pixels, and decide G3 there. In every other case G3 fails.

The browser's numbers do not decide G3. They show what the same scene costs in the browser build on the same laptop, and they are the first frame times of the browser build on a second machine.

### 7.5 The look test (gate G4)

1. After the look passes, one command per arm draws the five views at 1920 x 1080 pixels. Nobody edits a picture.
2. The pair builder puts the two pictures of each view side by side. It chooses the side of each arm at random, gives neutral file names, writes both pictures again with one PNG writer, and keeps the key in a file that the developer does not open.
3. The developer looks at the five pairs and answers for each one: left, right, or no difference, with one line of reason.
4. Then the developer answers a second question for each pair: which side is Unity? This checks if the test was blind.
5. The pair builder scores the answers with the key.

**Gate G4** passes when the developer prefers the Unity picture in at least 4 of the 5 pairs. "No difference" counts as not preferred.

Limits of this test, to write next to its result:

- Five pairs of one scene and one look are not five independent tests. With five independent coin flips, 4 or more of 5 happens in 18.75% of cases. When the answers move together the chance is higher: 50% if all five answers follow one coin flip, and up to 62.5% for other patterns. The test is a check of the developer's preference, not a proof.
- The developer knows the browser build. If the developer names the Unity side in 5 of 5 pairs, write "not blind" next to the result. The gate does not change.
- The browser build's look pass comes first. Write next to the result anything that the Unity pass could still take from it.

## 8. The trial log, the sessions and the end

The trial writes its record to `docs/spike/engine-trial-log.md` on the branch `engine-trial`:

| Part | Content |
|---|---|
| Stage 0 | The table of the handoff's checks, the results that do not block the trial, the numbers of `/gate.html` if it ran |
| Hardware | As in stage 0, step 3 |
| Install phase | Each step: what, source, version, size, who did it, minutes of the developer; the route of R5; the packages with their versions; the editor's own contact with Unity |
| Human steps | Time, stage, what the developer did, why the Unity arm needed it; and the list of actions that are not human steps (section 3) |
| Work blocks and pauses | Start, end, stage, arm, number of agents, what was done (for example "R1 to R3"), and the next step |
| Stops and waits | Every stop rule that was hit, with the time and the reason. Every wait for the kit: the time of its line "waiting for the kit", the reason, the time when the kit was accepted, and the sum of the waits so far |
| Questions | Every question of section 9, rule 10: the time, the question and the developer's answer. The agent of the trial copies the questions of a look-pass session from its notes |
| Stage 1 | The colour space and the pipeline in use, the test output, the picture, the five cycle times and the number of pixels that differ in each cycle, G1 and G2 with their numbers |
| Stage 2 | The SHA-256 of each draw file; the source hashes on `engine-trial`; the cycle time of the browser build; the pixel sizes and the settings of each arm; the build time of the Unity player; the prompt and the notes of each look pass; the hours that were left before the Unity look pass, the time at which the 7 days end, and the length of that pass; the pictures that the developer saw before the look test; the two shadow proofs with their counts; the vertical sync test with T, U and D, and the refresh rate of the display during the runs; whether the developer was at the laptop; the six slots with their start times and every summary value; the GPU times of the Unity runs and the number of frames with a GPU time of 0; the rule of G3 that was used; the five pairs with the answers, the reasons and the answers to "which side is Unity?"; G3 and G4 with their numbers and the limits of section 7.5 |
| Gate P | Its work blocks, the SHA-256 of its two output files, the result |
| Not measured | Every thing that was planned and not done, with the reason |
| Verdict | The row of section 2 that applies |

Raw files (frame lists, pictures, the key of the pairs, Unity's log files and test result files) go to `results/engine-trial/`, which git ignores. A picture or a number that the log quotes is copied to `docs/spike/evidence/`. Unity's log files print paths of the machine: quote single numbers, and short lines that hold no path, never a whole file.

**How a session starts.**

- The first session uses the start prompt of the handoff. When its checks are done, the developer says that the trial starts, and the session begins with stage 0.
- A later session does not use the start prompt of the handoff. It starts with the prompt below. If the last work block of the log has a start and no end, the session writes its end as the time of the last file change of that block, and says so in the log.
- A look-pass session starts with its own prompt (section 7.3) and does not read the log.
- On `engine-trial` the build's source hash changes twice. After the kit is merged, it equals the value that the handoff gives on `main` at that commit (on Windows it may differ: stage 0, step 1). After the look pass of the browser build, it differs from every value of the handoff. Write each new hash into the log. The difference is not a fault.

The prompt of a later session:

```text
On the branch engine-trial, read docs/spike/engine-trial-spec.md and docs/spike/engine-trial-log.md. Run the checks of the handoff only where the contract asks for them. Tell me the last work block, its next step and the state of each gate. Then wait for my go.
```

**The end of the trial.**

1. When G1 to G4 pass, tell the developer. Start gate P only when the developer says so.
2. When the row of section 2 is known, write it into the log. Tell the developer in one table: gate, limit, measured, result; then the verdict and the list of what was not measured.
3. With the developer's yes, on `main`: add a dated note to the spike log, and bring the handoff (the "Next step" row and section 9) and the stack decision (section 13) up to date.
4. Ask the developer: whether to push `engine-trial` (only after the checks of section 9, rule 6); whether the look pass of the browser build goes to `main`; and whether to keep or remove `engine-trial/unity/` and the Unity programs. The exception to the tool rule ends with the verdict.

## 9. Rules of the trial

The rules of the handoff (section 7) hold, with the exceptions that this section names.

1. **The exception to the tool rule covers only this:** Unity Hub, the Unity editor, Unity packages and, if the developer chooses route A, the Unity command-line tool and Unity's plugin for the coding agent. Only on the trial laptop, and only for the time of the trial. Every install and download needs the developer's yes, with name, source, version and size. A Unity package needs a yes with its name, its source and its exact version (section 4).
2. **The agent never signs in.** It does not type, read or copy a password, a licence file or a key, and it does not accept terms. The developer does these steps.
3. **No money and no accounts beyond the Unity account:** no purchase, no trial of a paid plan, no asset store, no cloud service.
4. **Unity files are made by code.** Never edit by hand a file that Unity writes in its own text format: `.unity`, `.prefab`, `.asset`, `.mat`, `.controller`, `.anim`, `.renderTexture`, `.meta`, and the files of `ProjectSettings/`. Make and change them through editor scripts (`unity/c14`). Never write a `.meta` file yourself (`agents-and-engines/c14`). `Packages/manifest.json` and `.asmdef` files are JSON; the agent may write them.
5. **Check before you rely.** The Unity facts of this file come from the evidence file of 2026-12-06 and from Unity's documentation (appendix C), and from no run. Check every command and every API against the installed version, by its documentation or by compiling.
6. **The repository is public.** Right after the project is made, write `engine-trial/unity/.gitignore` with: `/[Ll]ibrary/`, `/[Tt]emp/`, `/[Ll]ogs/`, `/[Oo]bj/`, `/[Bb]uild/`, `/[Bb]uilds/`, `/[Uu]ser[Ss]ettings/`, `/[Mm]emory[Cc]aptures/`, `/[Rr]ecordings/`, `/[Aa]ssets/_Recovery/`, `/[Aa]ssets/_Recovery.meta`, `/[Aa]ssets/InitTestScene*`, `.utmp/`, `.vs/`, `.idea/`, `.vsconfig`, `*.csproj`, `*.sln`, `*.slnx`, `*.log`, `*.app`, `sysinfo.txt`, `mono_crash.*`. Set the company name and the product name of the project to neutral values with an editor script. Before a commit, check that `ProjectSettings/ProjectSettings.asset` has no cloud project id, no organisation id and no name of a person in an identifier. Then look through every file that the commit adds or changes for a name of a person, an account name, a host name or a path outside the project (handoff, rule 11). This covers at least `ProjectSettings/`, `Packages/`, `Assets/`, `engine-trial/tools/`, the trial log and every file that was copied to `docs/spike/evidence/`. The gitleaks hook must run.
7. **Nothing that the trial rests on changes while it runs.** On no branch: the simulation, the computer player, the match data and the maps (`src/sim/`, `src/ai/`, `src/data/`, `src/match/`, `src/scenario/`, `maps/`), and the 8 model files. The draw files, the five views and gate P depend on them. The drawing and page code of the browser build changes only through the trial kit (section 6, on `main`) and through its look pass (section 7.3, on `engine-trial`). A value that a timed cycle changes is put back (section 5). New model files may be added on `main` if no match draws them (handoff, section 9, item 7): they change the source hash on `main`, and they do not change the trial.
8. **Measure honestly** (handoff, rule 9): the window on screen, the number of runs, and a list of what was not measured.
9. **Model files.** Rule 4 of the handoff has one exception in the trial: Unity's glTF importer reads copies of the 8 model files of `public/assets/models/`, and the ground files of the trial kit. The project's own tools wrote or checked all of them. No other model file goes into the Unity project, and nothing is downloaded for it.
10. **A gap in this file.** When this file does not cover a case, or two of its sentences disagree: stop, ask the developer, and write the question and the answer into the log before the work goes on. A look-pass session writes them into its own notes. A gap is never read in favour of Unity.

## 10. Gate P: the port of the simulation (only after G1 to G4 pass)

A pass of the trial says that Unity can draw the game. A migration also needs the simulation in C#. Gate P starts only when the developer says so.

- Time box: 16 hours of agent work on a clock of its own, counted as in section 3, within 7 days from the start of the port. The limits of section 3 do not apply to gate P. "Runs out of time" in section 2 means one of these two limits.
- Port `src/sim/`, `src/ai/`, `src/data/`, `src/match/` and `src/scenario/` to one C# library with no floating point. Put it into its own assembly definition with no reference to a Unity assembly (the setting `noEngineReferences`). Test it with the Unity editor in batch mode: a .NET SDK outside Unity is not part of the exception to the tool rule, and a newer compiler would hide traps 4 and 10 of appendix B.
- **Gate P** passes when an editor method, started in batch mode, writes two files. The first has the same bytes as the output of `node bench/engine-hashes.mjs` (20 seeds, 335 hashes each). The second has the same bytes as the output of `node bench/engine-match-hashes.mjs` (20 matches). The SHA-256 values of the two outputs start with `6c4ba2a8afb6` and `19f51f1a9224` (handoff, section 4). The match of seed 4 must end at tick 6314 with winner 1 and final hash 2581276989.
- The traps are in appendix B.

## 11. Limits of this trial

- One laptop, one developer, one scene, one look pass per arm.
- The agent knows the browser build's code and starts Unity from nothing. The trial measures what each stack gives from today on; it does not measure which one is easier to learn.
- The look test is small and may not be blind (section 7.5).
- The Unity player uses the Mono back end, because the faster one needs another native program. A shipped game could be faster.
- The rule for a slow laptop uses the browser's forced frames, which wait for the GPU after every frame. It can only give Unity a second set of runs at a smaller size.
- The trial leaves out particles, overlays and the HUD. A full game needs them in either stack.
- The trial does not test a long project in Unity: version changes, a large scene, a team of agents.

## Appendix A: facts about the scene (browser build, source hash `d3edc408c7b3`)

### A.1 Axes, scale and camera

- One tile is one world unit. World x = simulation x / 1024, world z = simulation y / 1024, and y is up (`src/play/types.ts`, `src/play/convert.ts`).
- The axes are left-handed with y up (Babylon.js default; the project does not switch it).
- Facing has 1024 steps in a full turn. 0 points to +x, 256 points to +z (`src/play/convert.ts`; `src/play/protocol.ts` names the same direction +y, the y axis of the simulation).
- The camera looks at a target on the ground from the -z side. With radius r, the eye is at target + (0, 0.7660 r, -0.6428 r). It looks 50 degrees below the horizon; +x is right on screen. Vertical field of view 0.8 rad (45.84 degrees), near plane 1, far plane 800 (`src/render/scene.ts`, `src/render/match/camera.ts`).
- In the game the radius stays between 18 and 95 and the target between 4 and 124 on each axis (`src/render/match/camera.ts`). The crowd run uses a radius of 230 or more (section 6), which only the playback page allows.

### A.2 The 8 models of a match

All files are in `public/assets/models/`. The list of models is `public/assets/models.json`; authors and licences are in `public/assets/ledger.json`. The model of each type: `src/render/match/unit-models.ts`.

| Model file | Draws | Triangles | Size rule | Fitted length x height x width (tiles) | Yaw | Paint materials |
|---|---|---|---|---|---|---|
| `tank-zsky/tank.glb` | tank | 2,796 | length 2.3 | 2.300 x 0.811 x 0.941 | 0 | `Green_SuperTank` |
| `jeep-zsky/jeep.glb` | scout car | 1,942 | length 1.5 | 1.500 x 0.767 x 0.671 | 0 | `DarkGreen_Jeep` |
| `pickup-zsky/pickup.glb` | harvester | 1,820 | length 1.9 | 1.900 x 0.955 x 0.830 | 0 | `DarkGreen_ScoutCar` |
| `radio-station-zsky/radio-station.glb` | headquarters | 832 | length 3.4 | 3.400 x 3.252 x 2.492 | -90 | `Green_RadioStation` |
| `quarter-zsky/quarter.glb` | barracks | 784 | length 2.9 | 2.900 x 1.103 x 1.592 | -90 | `Orange_Quarter` |
| `storage-zsky/storage.glb` | factory | 1,028 | length 2.3 | 2.300 x 3.168 x 2.300 | -90 | `Color_Storage.001` |
| `soldier-rifle-jtoastie/soldier-rifle.glb` | rifle soldier | 4,829 | height 1.3 | 0.580 x 1.300 x 0.365 | 0 | `Jacket`, `Pants` |
| `soldier-rocket-jtoastie/soldier-rocket.glb` | rocket soldier | 4,817 | height 1.3 | 0.756 x 1.300 x 0.460 | 0 | `Jacket`, `Pants` |

- The files are plain glTF 2.0 in GLB form: no extensions, no textures, no vertex colours in these 8 files. The colour of a surface is the base colour factor of its material.
- The tank has a child node `Turret` that turns about its own origin.
- Each soldier has one skin of 40 joints and three clips at 30 frames per second: `idle` (33 frames), `walk` (14) and `fire` (12). The last frame of a clip equals the first.

### A.3 How the game fits and places a model

- A glTF file is right-handed with +y up, and the model's front is +z. The game maps glTF (x, y, z) to game (z, y, x), and then turns the model by its yaw about the y axis. After this the front of the model is +x. With a yaw angle a: game x = z cos a - x sin a, game z = z sin a + x cos a (`src/assets/gltf/geometry-fit.ts`).
- Size: one scale for all axes, so that the longer horizontal side has the length of the size rule, or so that the height has the height of the size rule (`src/assets/gltf/geometry-fit.ts`, `src/render/assets/prepare.ts`). A soldier is measured in frame 0 of its clip `idle`, the first clip of the file.
- Origin: the centre of the horizontal box of the model, with the lowest point at y = 0.
- Army colour: the base colour of a paint material is replaced by white, and the colour of the army multiplies it (`src/render/assets/prepare.ts`, `src/render/assets/batch.ts`). Every other material keeps its own colour.
- A unit stands at (x, height of the ground, z), and its front points along its facing. A soldier stays upright and turns to its aim while it attacks. A vehicle leans with the slope of the ground. The turret of the tank turns by the aim minus the facing (`src/render/units/vehicle-matrices.ts`, `src/render/units/infantry.ts`).
- A structure does not turn. It stands on a grey slab over its footprint, and it grows from 15% to 100% of its height while it is built (`src/render/match/structures.ts`).
- The draw files of the kit hold these values as numbers, so that the Unity arm places models and does not work the rules out again.

### A.4 The map and the ground

- `maps/spike-crossing/`: 128 x 128 tiles. `height.png` has one 8-bit grey value per tile; the height of a tile is the value times 0.1. `blend.png` has the weights of grass, dirt and rock in red, green and blue. `map.json` has the passable tiles, the two start places and the 8 resource places.
- The height of a corner is the mean of the tiles that touch it. Between corners the height is linear in both directions (`src/play/heightfield.ts`).
- The ground mesh has one point per corner and one per tile centre: 33,025 points and 65,536 triangles (`src/render/match/ground-geometry.ts`). Its colour is one picture of 512 x 512 pixels that the page makes from the weights, the slopes and the shore (`src/render/match/map-terrain.ts`).
- The water is one flat sheet over the whole map at height 4.75.

### A.5 The look of the browser build today

These are the start values of the browser build's look pass. The Unity arm may start from them too. The direction of the sun stays as it is in both arms (section 7.1).

| Thing | Value | File |
|---|---|---|
| Colour behind the scene | (0.55, 0.66, 0.78) | `src/render/scene.ts` |
| Light from the sky | Intensity 0.6; sky colour (0.62, 0.72, 0.9); ground colour (0.3, 0.28, 0.26) | `src/render/scene.ts` |
| Sun | Direction (0.5, -0.65, 0.55) before it is made unit length; intensity 1.3; colour (1, 0.9, 0.74) | `src/render/scene.ts` |
| Shadows | 4 cascades, a map of 2048 pixels, soft edges; a surface in shadow keeps 30% of the sun's light; from 0.55 to 1.8 times the camera radius | `src/render/scene.ts` |
| Post-processing | Bloom (threshold 0.85, weight 0.35), ACES tone mapping with exposure 1.1 and contrast 1.1, FXAA; no multisampling | `src/render/scene.ts` |
| Surfaces | A simple lit material with a weak highlight (0.12, power 24); the metal and roughness values of the files are not used | `src/render/units/instancing.ts` |
| Ground colours | Grass (0.4, 0.55, 0.25), dirt (0.54, 0.42, 0.29), rock (0.6, 0.56, 0.52), shore (0.62, 0.57, 0.42) | `src/render/match/map-terrain.ts` |
| Water | Colour (0.16, 0.36, 0.52) with a highlight | `src/render/match/map-terrain.ts` |
| Slab under a structure | Grey 0.22 | `src/render/match/structures.ts` |

### A.6 Notes for the Unity arm

The numbers of this part were measured with the project's own code. The statements about Unity come from Unity's documentation (appendix C) or are derived from it; none was run. Check each one in the installed version.

- **Axes.** Unity is left-handed with y up, as the game is. A world position carries over without a change.
- **Camera.** Position = target + (0, 0.7660 r, -0.6428 r); the camera looks down by 50 degrees and has no turn about y; vertical field of view 45.84 degrees; near plane 1; far plane 800.
- **Sun.** A directional light of Unity shines along its own forward axis (+z). Turn the light so that this axis points along (0.5, -0.65, 0.55), the direction of section 7.1.
- **Render size.** In the pipeline asset, set the render scale to 1 and the upscaling filter to automatic or bilinear: the documentation says that the filters FSR 1.0 and STP stay active at a scale of 1. On the camera, switch dynamic resolution off.
- **Import.** Unity's glTF importer turns glTF (x, y, z) into Unity (-x, y, z). Do not apply the game's swap of x and z on top of it. A model with the yaw a of table A.2 gets a turn of 90 - a degrees about y. A unit with facing f then has a turn of 90 - a - 360 f / 1024 degrees about y in total. In Unity a positive turn about y takes +z toward +x. This gives the same result as the game's rule of appendix A.3.
- **Check of the front** (R4): in the fitted tank, the pivot of the node `Turret` is at (-0.196, 0.377, 0.006) tiles, measured from the middle of the tank on the ground, with the front along +x. Accept a difference of 0.02.
- **Check of the mirror** (R4): in the fitted rocket soldier in frame 0 of `idle`, with the front along +x, the right hand is on the side of -z and the left hand on the side of +z. The vertices whose largest skin weight is on the joint `mixamorig:RightHand` have a mean z of -0.124 tiles; for `mixamorig:LeftHand` the mean is +0.206 tiles. The test needs only the two signs.
- **Clips.** Import the clips with the importer's legacy animation method, or sample them by script. The documentation says that the importer's other clip type does not play without more work.
- **Size of a soldier.** The bounds that Unity keeps for a skinned mesh are not exact. Sample `idle` at time 0 and bake the mesh. The baked points are given relative to the renderer's own transform: bring them into world space before you measure them. The option `useScale` of the bake decides how the scale of the transform is handled; with the wrong value the size is off by that scale.
- **Picture.** Draw into a render target of 1920 x 1080 pixels with sRGB colour, read it into a texture of the same format (8 bits per colour, sRGB), and write that as a PNG. A render target that is linear, or that has a high dynamic range, holds linear values, and the read-back does not convert them.
- **Frame timing.** In a player that is not a development build, the engine's own frame timing is off until the player setting for frame timing statistics is on. Unity returns the values four frames late. They give, per frame, the CPU time of the main thread, the time that the main thread waits for the display, the CPU time of the render thread, and the GPU time. The main-thread time does not include that wait, and the render-thread time does not include the call that presents the frame. The documentation lists the frame timing as supported on a Mac with Metal, on Windows with DirectX 11, DirectX 12 and Vulkan, and on Linux with Vulkan. The GPU time of a frame is 0 when the GPU returns no result, and on a Mac it can be larger than the frame time. Write the number of frames with a GPU time of 0 into the log.
- **Pixel size on a Mac.** The player setting for Retina support makes the player draw at the native pixels of a Retina display. The documentation says that it is on by default. Write its value and the pixel size that the player reports into the log.

## Appendix B: traps of a port of the simulation to C#

The simulation uses whole numbers, but it relies on how JavaScript handles them. Each trap can change a hash without an error. The traps assume the C# version of Unity 6.3 (C# 9); check it in the installed version.

1. **32-bit hash steps.** The hash uses `Math.imul` and `>>> 0` (`src/sim/hash.ts`). In C# use `uint` in unchecked code.
2. **Negative values in the hash.** "No entity" is -1 and is hashed as four bytes of a 32-bit value. Cast to `uint` before the shifts.
3. **Random numbers.** The generators of `src/sim/random.ts`, `src/ai/random.ts` and `src/scenario/random.ts`, and the seed mix of `src/match/match.ts`, wrap at 32 bits. Use `uint` for every step.
4. **Unsigned shift.** The C# of Unity has no `>>>`. Write `(uint)x >> n`.
5. **Products above 2^31.** JavaScript holds whole numbers exactly up to 2^53. Squared distances and the inputs of the integer square root reach about 2^45 to 2^52 (`src/sim/intmath.ts`, `src/sim/movement.ts`, `src/sim/commands.ts`). These must be `long` in C#; an `int` wraps without an error. `randomBelow` of `src/ai/random.ts` multiplies a 32-bit value by a bound of up to 2^21: write it as `(ulong)value * bound >> 32`.
6. **Bit operations on 32 bits.** JavaScript's `>>`, `&` and `|` work on 32-bit values (`src/sim/spatial.ts`, `src/sim/directions.ts`). The values stay below 2^31 by design, so `int` gives the same results.
7. **Division toward zero.** `Math.trunc(a / b)` with operands that can be negative (`src/sim/intmath.ts` and its callers). The `/` of C# on whole numbers also truncates toward zero.
8. **Floor division.** `Math.floor(a / b)` is used with operands that are not negative today. Write a helper for it, because C# truncates where JavaScript floors as soon as an operand is negative.
9. **Remainder.** `%` takes the sign of the dividend in both languages. The random range of `src/scenario/random.ts` needs `uint % uint`.
10. **Leading zeros.** `Math.clz32` has no twin in the library version that Unity uses. Write a loop.
11. **Typed arrays.** `Int32Array`, `Uint16Array` and `Uint8Array` wrap on write. Use `int[]`, `ushort[]` and `byte[]` with casts. Put every wrap that is meant (the hash steps, the random generators) into an explicit `unchecked` block. If the installed version can build the tests with overflow checks, do so: an overflow that nobody meant then throws.
12. **Sorting.** JavaScript's sort is stable. `Array.Sort` and `List<T>.Sort` of C# are not. Every comparator of the simulation has a tie rule by index, so the order is total. One comparator returns a difference of squared distances (`src/ai/brain.ts`, `rankedNearest`): compare `long` values there.
13. **Order of iteration.** The simulation and the computer player do not iterate a `Map` or a `Set`. Keep it so.
14. **No floating point.** Ban `float`, `double` and `System.Math` in the library with a test that reads its source files and fails when it finds one. Otherwise the two back ends of Unity (Mono and IL2CPP) can give different results on Apple silicon (`gap2/c1`, `gap2/c2`).

The proof of a port is byte-identical output (section 10). The scenario output has a hash every 30 ticks and the match output one every 300 ticks, each over the state of every entity. So the first different hash shows a fault within 30 or 300 ticks.

## Appendix C: sources of the Unity facts

**From the evidence file,** [../research/tech-stack-evidence.md](../research/tech-stack-evidence.md) (the stack decision calls it its evidence appendix). Its facts were checked on 2026-12-06 from documents, not on a machine of this project.

| Id | Fact in short |
|---|---|
| `unity/c1` | 6.3 is the latest LTS, supported until December 2027 |
| `unity/c2` | Unity Personal is free below a limit of revenue or funding; the evidence file has the number |
| `unity/c14` | Scene and prefab files are a subset of YAML that should not be edited by hand; a lost `.meta` file breaks references |
| `unity/c15` | The official MCP server is part of the AI assistant package and needs Unity Cloud and a trial or a paid plan |
| `unity/c16` | An official plugin for the coding agent installs skills, one of them for the command-line tool |
| `unity/c18` | The editor runs from the command line in batch mode; batch mode cannot open a project that is open in an editor (documentation of Unity 6.6) |
| `gap1/c1` | Batch mode runs without a person; without graphics no GPU is used |
| `gap1/c2` | A player in batch mode shows nothing; the documentation does not say if it still draws |
| `gap1/c3` | Tests run from the command line and write a result file |
| `gap1/c4` | The command-line tool runs tests, runs a project in batch mode and sends commands to a running editor; to drive a running editor it needs the Unity Pipeline package |
| `gap1/c5` | A screenshot through the command-line tool needs a running editor; overlay UI can come out black; tested with a beta of the tool, an experimental package and Unity 6000.6 |
| `gap1/c6` | The official plugin has a skill that drives a running editor; the post does not list the Unity versions that it supports |
| `gap1/c7` | The sign-in of Unity's command-line tool opens a browser; a paid licence activates with a serial number; manual activation uses a licence file |
| `gap1/m3` | Unity's parts have no common exit codes; read a test result from its result file |
| `gap2/c1`, `gap2/c2` | Floating-point results differ between the two back ends on Apple silicon; Unity will not fix it |
| `agents-and-engines/c14` | In a public project that connects agents to the Unity editor, a clash of `.meta` identifiers was blamed on agent-made `.meta` files, and a member of that project advised that agents do not make them |

**From Unity's and Microsoft's documentation,** read by reviewers of this file on 2026-12-07. These facts are not in the evidence file.

| Fact | Where it is used |
|---|---|
| The package name of Unity's glTF importer is `com.unity.cloud.gltfast` | Section 4 |
| The importer turns glTF (x, y, z) into Unity (-x, y, z) | Appendix A.6 |
| The importer's legacy animation clips play; its other clip type does not play without more work | Appendix A.6 |
| The editor's command-line option `-createProject` makes an empty project | Section 5, R1 |
| The pipeline in use is the asset of the current quality level; if that level has none, the default asset of the graphics settings; if there is none, the built-in pipeline | Section 5, R1 |
| `Packages/packages-lock.json` records the resolved versions | Section 4 |
| By default a test run writes its result file into the root folder of the project | Section 5, R4 |
| With vertical sync off and no frame-rate limit, a desktop player draws as fast as it can; `QualitySettings.vSyncCount` and `Application.targetFrameRate` exist in 6.3. The pages say nothing about a Mac, a window or a display with a variable rate | Section 7.4 |
| The frame timing of a player that is not a development build is off until a player setting turns it on; its values come four frames late; the main-thread time leaves out the wait for the display, and the render-thread time leaves out the present call; the GPU time can be 0, and with Metal larger than the frame time | Section 7.4, appendix A.6 |
| The bounds of a skinned mesh are worked out ahead from its animations, so they can be larger than the pose | Appendix A.6 |
| The points of a baked skinned mesh are relative to the renderer's own transform; the option `useScale` decides how its scale is handled | Appendix A.6 |
| A read-back needs the same format in the render target and in the texture | Appendix A.6 |
| In a project with linear colour, a default render target without a high dynamic range holds sRGB values, and a linear one holds linear values. That a PNG of linear values looks too dark is derived, not quoted | Section 5, appendix A.6 |
| The player setting for Retina support on a Mac is on by default | Appendix A.6 |
| An assembly definition is a JSON file; its setting `noEngineReferences` removes the references to Unity's assemblies | Sections 9 and 10 |
| Unity 6.3 compiles C# 9.0, without a few of its features; `Array.Sort` and `List<T>.Sort` are not stable; whole-number division truncates toward zero | Appendix B |
| A test run does not support the option `-quit`: the editor then quits before the tests end | Section 5, R4 |
| The back end IL2CPP is an optional module. Unity's release page for 6000.3 lists no module of its own for the Mono player of the editor's own system | Section 4 |
| A directional light shines along its forward axis | Appendix A.6 |
| The render scale and the upscaling filter are settings of the pipeline asset; the filters FSR 1.0 and STP stay active at a scale of 1; dynamic resolution is a setting of the camera | Section 7.1, appendix A.6 |
| On 2026-12-07 the newest stable version of the glTF importer was 6.21.0, released on 2026-11-09. Its lowest editor version is Unity 6.0 LTS. A preview of version 7.0 exists | Section 4 |
