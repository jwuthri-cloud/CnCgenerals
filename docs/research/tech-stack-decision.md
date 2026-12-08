# Tech stack decision: browser, Unity, Unreal or Godot for a modern, original 3D RTS?

Research date: 2026-12-06. Status: recommendation, to be confirmed by a 1-week spike. Reviewed on 2026-12-07, after the spike: section 13.
Evidence appendix: [tech-stack-evidence.md](tech-stack-evidence.md) (512 checked claims; ids such as `unity/c14` point into it).

## 1. Verdict

**Build it in the browser: TypeScript, Babylon.js for rendering, and your own simulation core in integer math.** Start with a 1-week spike that has pass and fail numbers (section 8).

- Plan B, if the spike fails on rendering: **Godot 4**. It is one native app that must be installed first (an exception to the tool rule in section 2).
- Not recommended for this project: Unity 6 (the heaviest native install, section 4.3). Not recommended at all: Unreal Engine 5.
- Confidence: **medium-low**. No stack has a measured frame time for hundreds of animated units on Apple Silicon. On paper the three finalists are close. The pick rests on two points about this project: an AI agent writes all the code, and the project adds no native program to the laptop (tool rule, section 2).

## 2. The project (as decided by the developer on 2026-12-06)

| Point | Decision |
|---|---|
| Game | New, original, "much more up to date", with the classic mechanics and approach of Command & Conquer: Generals |
| Mode | Skirmish only for now: one human against AI opponents |
| Factions | USA, China, Soviet |
| Look | Clean stylized 3D in the style family of Stormgate, in a simpler version |
| Assets | Free models from the internet where the licence allows, AI model generators for the gaps |
| Who builds | One developer with an AI coding agent (Claude Code). No engine experience |
| Not in scope now | Multiplayer, campaign |

The laptop, measured on 2026-12-06: MacBook Pro, Apple M4 Max, 36 GB RAM, macOS 27.2.1. Installed: Node 26.13, npm 11.20, Chrome, Safari, Xcode Command Line Tools. Not installed: Unity, Godot, Unreal, Blender, full Xcode, the .NET SDK.

**Tool rule.** The project adds no native program to the laptop: no engine editor, no native converter (such as Blender), no build tool with native add-ons. It works with the programs that are installed (Node, npm, the browsers) and with packages of pure JavaScript. The reason: an AI agent does the work. A package of plain JavaScript is text that can be read and checked. A native program is not, so each new one needs a check and manual steps by a person before it runs. An exception is a separate decision of the developer.

## 3. How the answer was made

| Step | What | Size |
|---|---|---|
| 1 | Evidence: 19 topics, each with a researcher, two independent verifiers and an adjudicator | 512 claims: 257 verified, 152 corrected, 103 single-source, 0 dropped |
| 2 | Judge panel, first brief (2003-era look, multiplayer planned) | 3 judges, 7 stacks, 10 weighted criteria |
| 3 | Two red teams: each argued for a rival against the leader | 6 agents |
| 4 | Judge panel again, new brief (modern look, skirmish only), for two looks | 6 judges |
| 5 | Red team against the new leader, and pre-mortems for Unity, Godot and the browser on this laptop | 7 agents |

All agents ran on claude-opus-5-5. **Scores and percentages below are judgements of AI judges who read checked evidence. They are not measurements.** The weights are mine.

## 4. Results

### 4.1 Judge scores (weighted mean of 3 judges, scale 1 to 5)

| Stack | First brief | New brief, stylized look | New brief, realistic look |
|---|---|---|---|
| Unity 6 | 3.80 | **3.97** (picked by 3 of 3) | **3.83** (3 of 3) |
| Godot 4 | 3.72 | 3.80 | 3.38 |
| Browser, Babylon.js | 3.72 | 3.58 | 3.45 |
| Browser, three.js | 3.75 (picked by 2 of 3) | 3.57 | 3.30 |
| Browser, WebAssembly simulation | 3.47 | 3.08 | 2.87 |
| Code-first native (Bevy, MonoGame, raylib) | 3.23 | 2.68 | 2.70 |
| Unreal Engine 5 | 2.97 | 2.83 | 3.20 |

Why the scores moved: the new brief gives more weight to visuals and content (15 each) and less to deterministic multiplayer (5, was 15). Engines ship shadows, effects, animation, terrain tools and UI. In the browser these are written by hand or come from libraries.

Per criterion, new brief, stylized look:

| Criterion (weight) | three.js | Babylon.js | Unity | Godot | Unreal |
|---|---|---|---|---|---|
| Agent can build, run, test and see the game alone (20) | 5.00 | 4.00 | 3.00 | 4.00 | 1.67 |
| Visual target with hundreds of units (15) | 3.00 | 3.67 | 4.33 | 4.00 | 4.00 |
| Content pipeline: assets, maps, UI (15) | 2.00 | 3.00 | 4.67 | 4.00 | 3.00 |
| Performance headroom (10) | 3.00 | 3.00 | 5.00 | 4.00 | 4.00 |
| Edit-run-test loop (10) | 4.67 | 4.67 | 3.00 | 3.67 | 1.00 |
| Precedent and API stability (10) | 2.67 | 2.33 | 4.67 | 2.33 | 4.00 |
| Deterministic simulation (5) | 3.33 | 3.33 | 3.00 | 3.00 | 2.00 |
| Distribution (5) | 3.67 | 3.67 | 5.00 | 4.00 | 4.00 |
| Cost (5) | 5.00 | 5.00 | 4.00 | 5.00 | 4.00 |
| Works on this laptop (5) | 3.67 | 3.67 | 3.00 | 4.00 | 1.00 |

### 4.2 Red teams (each argues for a rival; "flips" = the red-teamer would really choose the rival)

| Brief | Leader | Rival | Flips? | Confidence |
|---|---|---|---|---|
| First | Unity (by mean) | three.js, Babylon.js, Godot | Yes, all three | not rated |
| First | three.js (by picks) | Godot | No | medium |
| First | three.js | Unity | No | medium |
| First | three.js | Babylon.js | **Yes** | low |
| New, stylized | Unity | Godot | **Yes** | low |
| New, stylized | Unity | Babylon.js | No | low |

Reading: Unity leads on paper, but each time a red team looked at how an agent would work in it, a text-first stack won. Godot beats Unity for this developer. Babylon.js beats three.js for the look.

### 4.3 Pre-mortems on this laptop (judgement: chance of a playable skirmish in 3 months)

| Stack | Chance | Top failure causes |
|---|---|---|
| Browser, Babylon.js | 25-40% | Scope drift; free assets too few or mixed; animated crowds miss the frame budget |
| Godot 4 | 25-40% | Agent cannot see 3D results well (headless mode renders nothing); assets; custom crowd animation |
| Unity 6.3 LTS | 20-35% | **Heavy install** (about 9.5 GB editor, Hub, licence client, more than 5 helper programs, Hub-only licence activation, 13 manual steps); editor-bound scenes the agent can break |

The three are equal within the noise of a judgement. They differ in the kind of risk.

## 5. Why the browser, with Babylon.js

1. **It runs today.** Node and Chrome are already installed. Unity and Godot each need a native install, which breaks the tool rule (section 2).
2. **The agent loop is the scarce resource.** All files are text. The page reloads in about a second. The agent can open the game in a browser, take a screenshot and read the console without a human. In Unity, scenes are a YAML subset that Unity says not to edit by hand (`unity/c14`), agents have broken `.meta` identifiers (`agents-and-engines/c14`), and screenshots need a live editor (`gap1/c5`). In Godot, headless mode renders nothing (`gap1/c10`, `gap1/c11`).
3. **The engine does not give the hard part.** Every RTS in the evidence wrote its own simulation, pathfinding and command handling: OpenRA, 0 A.D., Recoil, and on Unreal both Bannermen and Stormgate (`open-source-rts-architecture/c2`, `unreal/c6`, `unreal/c7`). Engine navigation, physics and netcode are not built for this.
4. **Babylon.js ships the stylized look.** Physically based materials, cascaded shadows, a post-processing pipeline with bloom and tone mapping, GPU particles, thin instances, and baked vertex animation for crowds (`babylon-playcanvas/c6`, `babylon-playcanvas/c7`). It also has a GUI and an Inspector, and a written rule of no breaking changes in minor versions (`babylon-playcanvas/c3`). three.js has none of the crowd parts in its core and had 79 breaking entries in 10 releases (`gap5/c19`).
5. **The developer cannot repair an editor.** With no engine experience, any editor-side fault needs step-by-step guidance. A code-only stack has no editor-side state.

What this choice gives up: ready terrain and scene editors, a large asset store with drop-in packs, native performance headroom, shipped RTS precedent (Unity has several; the browser has prototypes only, `browser-rts-precedents/c21`), and a simple route to Steam.

## 6. The stacks in one table

| Stack | For | Against | Choose it when |
|---|---|---|---|
| Browser + Babylon.js | Runs now; best agent loop; look built in; free; link to play | No map editor; crowds, fog of war and terrain shader are custom; small community (about 96 times fewer npm downloads than three.js, `agents-and-engines/c20`); no shipped 3D browser RTS | Default |
| Browser + three.js | Largest community and agent knowledge | No instanced skinning, no GUI, high API churn | Babylon.js causes more than 8 wrong-API errors a week after week 1 |
| Godot 4 | Text scenes; a single app to install; MIT; modern renderer; built-in UI; a solo-developer 3D RTS reported to be built on Godot (Defilade) is due in early access on 2026-12-15 (single source) | Needs a native install (tool rule); exported builds are only ad-hoc signed, a problem when they go to other Macs; agents pass 29-54% of Godot benchmark tasks (`agents-and-engines/c3`); crowds still custom | The spike fails on rendering, and the developer makes the exception for Godot |
| Unity 6.3 LTS | Best tools, performance and precedent; official Claude Code plugin and CLI | Heaviest install; fragile scenes for agents; Mono and IL2CPP give different float results on Apple Silicon (`gap2/c1`, `gap2/c2`); forced move to CoreCLR in 7.0 (`gap5/c8`) | A realistic high-end look is wanted, with budget for art, and the developer makes the exception to the tool rule for Unity |
| Unreal Engine 5 | Best renderer | Binary assets, slow loop on macOS, cannot package on macOS 27 until 5.8.4 (`unreal/m5`), full Xcode needed | Not for this project |

## 7. What must be built on any stack

- A simulation that is separate from rendering: fixed tick, integer or fixed-point math, seeded random numbers, data-driven units.
- Grid pathfinding with flow fields or hierarchical search, and unit avoidance.
- Economy, production, combat, vision and the skirmish AI.
- A command log with replay, and AI-against-AI matches that run without graphics. These are the agent's main test tool.
- Fog of war, selection, the command bar and the minimap.

Determinism is cheap to keep from day 1 and expensive to add later. Keep it even without multiplayer: it gives replays, reproducible bugs and automated balance tests.

## 8. The spike: 5 days, pass or fail

Pinned versions (single source, to confirm on day 1): `@babylonjs/core` 9.38.1 (pure JavaScript), `typescript` 6.0.3 (the last version without a native compiler binary; 7.x ships one, which the tool rule excludes), Node's built-in type stripping for simulation tests. Vite 8 loads native add-ons, so it needs an exception to the tool rule; without one, use `tsc` plus native ES modules with an import map.

| Day | Test | Pass | Fail |
|---|---|---|---|
| 1 | Toolchain and agent loop: install pinned packages, type-check, build, run a simulation test in Node, open the page, agent takes a screenshot | 0 new native programs on the pinned path; screenshot is not blank; WebGL2 is hardware-accelerated | A required tool needs a new native program and has no pure-JavaScript replacement |
| 2 | Look and render: 500 units (300 rigid vehicles, 200 animated infantry with per-unit offsets), 256x256 terrain with texture blending, cascaded shadows, bloom, 20 particle systems, fog-of-war mask at 10 Hz, 500 health bars, box selection | p95 frame time 16.7 ms or less in Chrome at native resolution; 33 ms or less with 4x CPU throttling | p95 above 25 ms after one optimisation round |
| 3 | Simulation: integer TypeScript at 30 ticks per second in a Web Worker, two AIs attack-move with 500 and 1,000 units | p95 tick 10 ms or less at 500 units, 20 ms or less at 1,000, first tick 200 ms or less | p95 above 20 ms at 500 units |
| 4 | Determinism and assets: replay 10,000 ticks over 20 seeds in Node, Chrome and Safari; an asset sheet of 18 models (3 tanks, 1 infantry, 2 buildings per faction) from GLB files with a licence ledger and team colours | 0 hash mismatches; 18 assets with clear licences; the developer accepts the look in a screenshot | A mismatch not fixed in 1 day; or the look is rejected |
| 5 | Integration: a map from a heightmap image, a blend image and a JSON entity file; a full AI-against-AI match without graphics; an HTML command bar and minimap | 20 of 20 seeds end with a winner; 3 or fewer human interventions in the week | No complete match |

Decision rules:

- All pass: continue on this stack.
- Day 2 fails at 500 units and at 300 units: install Godot (an exception to the tool rule), then repeat day 2 there. The simulation design carries over; the code is ported.
- Day 3 fails: move the hot loops to WebAssembly and keep the renderer.
- The look is rejected: change the art direction (flatter shading, fewer details). This is not a stack problem.

## 9. Assets

- Free 3D military models are few in the curated packs: Kenney has none in 3D (`distribution-and-assets/c12`), Quaternius has one pack of 4 tanks from 2019 under CC0 (`distribution-and-assets/c13`), Poly Pizza lists 58 results for "tank" with mixed licences (`distribution-and-assets/c15`).
- Larger libraries such as Sketchfab have many downloadable models of real hardware. Use the filter for downloadable models and accept only CC0 or CC-BY (with credit).
- Do not use fan models of units from existing games. The linked Sketchfab collection "Command and Conquer" was checked on 2026-12-06: 65 models; of the first 24, 20 are view-only, and the rest are fan copies of units from the Command & Conquer games or mods. The uploader's licence cannot grant rights to another company's designs.
- AI model generators: Meshy Free gives CC BY 4.0 output, Pro costs $20 per month and the output is private and owned (`distribution-and-assets/c17`). Hunyuan3D bars military use (`distribution-and-assets/c19`).
- Accept only GLB or glTF files. Babylon.js does not load FBX, and a converter would be one more native tool to install.
- One shader, one palette and a team-colour mask make mixed sources look like one army. Keep a ledger file with source, author, licence and date for every asset.

## 10. Main risks and controls

| Risk | Control |
|---|---|
| Scope drift: many systems, no fun game (the agent-built browser RTS VOIDSTRIKE stalled with one faction, `browser-rts-precedents/c2`) | A frozen scope file. One faction and one map first; factions 2 and 3 are added as data. The developer plays every 2 weeks |
| Animated crowds miss the frame budget | Vehicles as rigid instances, infantry as baked vertex animation, level of detail, pixel ratio capped at 1.5. The day-2 test is repeated every week |
| Free assets do not make one coherent army | The day-4 asset sheet decides early. Budget $20 per month for a generator |
| Tools take the time (no map editor) | Maps are text and images that the agent generates. An in-game editor comes after the first playable slice |
| Wrong Babylon.js code from a small corpus | Exact version pins; the Babylon.js documentation pages in the repo; one module with all imports; a smoke test that renders each scene type |
| Simulation too slow in JavaScript (0 A.D. reports lag at 500-600 units, low confidence, `open-source-rts-architecture/c14`) | Web Worker, typed arrays, flow fields shared per goal, spatial hash, a seam for WebAssembly |
| Hidden nondeterminism | A lint rule that bans `Math.*`, `Date` and floating-point values in the simulation folder; replay-hash tests on each commit |

## 11. Open questions

1. How well does Godot 4 work with the agent on this laptop? A 15-minute trial answers it (the trial needs the developer's exception to the tool rule), and it keeps plan B alive. (2026-12-07: replaced by the trial of Unity of section 13.)
2. How should the game reach players later: a web link, a desktop app, or Steam? The web games on Steam in the evidence are 2D (for example `distribution-and-assets/c4`); no wrapped 3D RTS was found.
3. Which setting makes a Soviet faction fit a modern game: an alternate timeline, or a period setting?

## 12. Limits of this research

- No first-hand benchmark exists yet. Every frame-time number comes from other machines, and many are single self-reports (marked low confidence in the appendix).
- The judges and red teams are AI agents of one model family. They can share blind spots. The weights are one person's choice; with the first brief's weights the browser led, with the new weights Unity leads on paper.
- The web-search budget ran out late in the work. Later agents used known URLs only.
- Engine facts change fast: versions, prices and tool status are as of 2026-12-06.
- Licence and legal points are readings of public texts, not legal advice.

## 13. Review of 2026-12-07, after the spike

**What changed.**

1. The spike ran. Every gate that was run passes on the laptop of section 2 ([spike log](../spike/spike-log.md)). Not run: real Chrome and Safari, a weaker GPU, a 4 times slower CPU. The developer has not accepted the look yet.
2. The developer makes the exception that section 2 allows: one engine may be installed for a short trial. The trial runs on a second laptop. The browser build keeps the tool rule.

With that exception, the second reason of the verdict (section 1) no longer excludes an engine. So the choice was judged again.

**Method.** 9 agents (claude-opus-5-5) read this file, the evidence appendix, the spike log and the code. They changed no file. They had four roles. 3 judges scored the stacks with the criteria and weights of section 4.1 (new brief, stylized look), without the cost of a move. 4 advocates argued one side each: a move to Unity, to Godot or to Unreal, or staying without a trial. Each advocate had to say if it would really choose its own side. 1 analyst estimated the cost of a port. 1 writer wrote pre-mortems (a pre-mortem imagines that the project has failed and names the likely causes).

**All scores, chances, day counts and reasons below are judgements of AI agents, not measurements.** No engine was run.

**Scores** (weighted mean of 3 judges, scale 1 to 5):

| Stack | 2026-12-07 | Section 4.1, new brief, stylized look (2026-12-06) |
|---|---|---|
| Browser, Babylon.js | 3.94 | 3.58 |
| Unity 6.3 LTS | 3.94 | 3.97 |
| Godot 4 | 3.77 | 3.80 |
| Unreal Engine 5 | 2.90 | 2.83 |

- The judges' reason for the rise of the browser: the spike measured what was a guess before (the agent's loop, the frame time, the speed of the simulation and its determinism).
- Unity leads on the content pipeline (4.6 against 3.1), the visual target (4.3 against 3.5), performance headroom (4.5 against 3.9), precedent and API stability (4.3 against 2.4) and distribution (4.8 against 3.3).
- The browser leads on "the agent can build, run, test and see the game alone" (4.7 against 3.1), the edit-run-test loop (4.8 against 3.0), the deterministic simulation (4.9 against 3.4), "works on the laptop" (4.8 against 3.8) and cost (5.0 against 4.1).
- On a Windows machine with a separate GPU, only the scores of Unreal move by a point or more. Unreal stays last.

**Decisions of the agents.**

- No agent recommends a migration now (0 of 9). The advocates for Unity, Godot and Unreal would not choose their own side.
- 3 of 3 judges: stay, and run one short trial of Unity before more drawing and page code is written.
- The advocate for staying would run a trial only after a gate of the browser build fails, or after the developer rejects the look for a reason of drawing. Its trial engine was Godot (Unity on a Windows machine with a separate GPU, if Steam is chosen).

**Cost of a port** (one analyst, low confidence): 4 to 12 days of agent work to reach today's state in Unity, 3.5 to 11 in Godot. The analyst judges that after a port, drawing and page work would be 1.5 to 3 times slower than in the browser. The simulation ports by translation, and the two hash scripts of the handoff (`bench/engine-hashes.mjs` and `bench/engine-match-hashes.mjs`) give a byte-by-byte check of a port ([engine-trial-spec.md](../spike/engine-trial-spec.md), section 10 and appendix B).

**Pre-mortems** (chance of a skirmish that a person enjoys, in 3 months): stay 35 to 55%, Godot 25 to 40%, Unity 20 to 40%. The ranges overlap. The writer judges that the design of the game is a top risk of every path and does not depend on the stack. For Unity and Godot the time of the port is an equal risk. For the browser the look of the models is the second risk.

**Result.** The project stays on the browser stack. On 2026-12-07 the developer decided to run one time-boxed trial of Unity 6.3 LTS on a second laptop, with gates that are fixed before the run: [engine-trial-spec.md](../spike/engine-trial-spec.md). The tie on paper rests on unknowns that a trial can measure: how well the agent works alone in Unity, and the frame time and the look of Unity in this project. Plan B of section 1 (Godot) is not tried now, because Unity is the stronger rival on these scores.

**Limits.** The agents are one model family. The weights are those of section 4.1. The agents did not know the hardware of the trial machine. How the game reaches players is not decided; a choice of Steam would raise the weight of the engines. The raw record of the panel is not published.
