# Handoff for a coding agent

State on 2026-12-25: branch `unity`, commit `3b742c1`, pushed. You start with no memory of the earlier work; this file is the entry point. It replaces the start instructions, state and open work of `docs/handoff.md` and `docs/unity/agent-start.md`, which are older. Where they disagree with this file, this file is right.

## 1. The game

An original real-time strategy game in a modern military setting: one person against one computer player, base building, economy, armies. Four factions: USA, China, Soviet Union, Iraq. The look is realistic, cinematic and grounded. Target platform (tentative): Windows PCs with a discrete GPU; development runs on a Mac.

There are two builds of the same rules:

- **TypeScript** (`src/`): the source of the rules, also called the oracle. Its browser page is no longer developed.
- **Unity 6000.3.24f1, URP** (`unity/`): the game people play. Its rules are a C# port that must compute exactly what the TypeScript computes.

All 11 slices of milestone 1 are built (`docs/design/milestone-1.md`, section 6): fog of war that the computer player obeys, damage and armour types, four factions, power grid and defences, capture points, tech and upgrades, veterancy, aircraft, player rank with 16 powers, superweapons, and a balance pass. There are also two maps (`spike-crossing`, `paris`), sound, a main menu and a setup screen. The last Unity round built 81 of 81 models.

Not in milestone 1: multiplayer, campaign, difficulty levels, transports, stealth, walls, selling structures (section 7 of the design doc).

## 2. Where things are

| Path | What |
|---|---|
| `src/sim/` | The simulation: integers only, deterministic, 30 ticks per second |
| `src/data/factions/*.ts` | All unit, structure, upgrade and power numbers |
| `src/ai/` | The computer player: `brain.ts`, `habits.ts` (tuning values), `powers.ts` |
| `src/play/` | Snapshots, HUD model, controller, sight |
| `unity/Assets/Rts/Core/` | C# port of the four folders above |
| `unity/Assets/Rts/Run/` | View decisions without an engine: HUD, input, camera, marks |
| `unity/Assets/Rts/Game/` | Unity code: drawing, sound, menus |
| `unity/Assets/Rts/Editor/` | Editor scripts that make every scene, prefab and material |
| `unity/Assets/Rts/Models/` | Models; `units.json` maps a type to its model |
| `dotnet/` | Port tests, oracle files, and hand-written Unity declarations (`UnityStubs/`) for CI |
| `tools/unity/run.mjs` | The Unity test round |
| `tools/balance-matrix.mjs` | Computer against computer over all 16 pairings |
| `docs/unity/round-log.md` | What every round showed. The newest entry is last; its "State" section at the top is out of date |
| `docs/unity/README.md` | How to play, all controls, how to replace a model |
| `docs/art/briefs/` | The brief behind each generated model |

## 3. Rules that must hold

1. **The game is original.** Copy no name, unit, art, map, sound, data or code of any existing game, not even renamed. Check new names for clashes.
2. **Iraq is a conventional army.** No real flags, emblems, slogans or chants for any faction.
3. **A rule changes in TypeScript first,** then in the C# port, then the oracle files are written again (section 5). Never edit an oracle file by hand.
4. **The simulation stays deterministic:** integers only, no clock, no environment, no import from outside `src/sim/`, fixed iteration order. The computer player reads enemies only through its own vision.
5. **TypeScript stays erasable:** no `enum`, `namespace`, parameter properties or decorators; relative imports end in `.ts`.
6. **Packages:** run only `npm ci`. Never `npm install` or `npx`, and never change `package-lock.json`. A new package or version is the developer's decision.
7. **Assets** need an entry in `public/assets/ledger.json`. Allowed: `own`, `CC0-1.0`, `CC-BY-3.0`, `CC-BY-4.0`, `CC-BY-SA-4.0`, and `OFL-1.1` for fonts. Every download needs the developer's yes, with name, source and size. Run nothing that came from a download.
8. **The repository is public.** No personal names, e-mail addresses, account names, home folders, keys or machine details in files or commit messages. Commit with the name and address of the earlier commits (`git log -1 --format='%an <%ae>'`).
9. **Commit or push only when the developer asks.** Never use `--no-verify`. The developer has waived the gitleaks hook, so a missing hook does not block a commit.
10. **Do not commit** `unity/ProjectSettings/EditorBuildSettings.asset`; it holds ids of one machine. In the developer's working copy five more Unity settings files show as modified: leave them alone.
11. **Unity's own files are made by editor scripts.** Do not write `.meta`, `.unity`, `.prefab`, `.mat` or `Generated/` files by hand.
12. **Never weaken a test to make it pass.** If an expectation is wrong, show why, then change it.
13. The developer signs in, accepts terms and handles passwords and licences. The agent never does.

Developer's art choices: tan, khaki and olive, worn and dusty, low saturation. Trees use many small alpha-cut leaf cards; solid leaf clumps were rejected. Infantry keep the female radio voice.

## 4. Play it

Needs Node 25.2 or later, and Unity 6000.3.24f1 with a licence.

1. In a new clone: `npm ci`, then `node tools/unity/run.mjs` once. It makes the scenes and prefabs, and the first import can take up to an hour.
2. Open the folder `unity/` in the Unity 6000.3 editor.
3. Menu **Rts > Build and Play** makes a macOS player and opens it full screen (the sharpest picture). **Rts > Play Match** plays in the editor.

## 5. Change a rule or a number

1. Change `src/`, with a test in `test/`.
2. Make the same change in `unity/Assets/Rts/Core/` (`docs/unity/port-conventions.md`).
3. Write the generated files again:

   ```bash
   node tools/port/write-raw-data.mjs && node tools/port/write-oracles.mjs && node tools/port/write-play-oracles.mjs && node tools/port/write-run-oracles.mjs
   ```

4. Update the pinned hashes that changed on purpose: `tools/port/write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `dotnet/Rts.Port.Tests/RunRunnerTest.cs` and `RunAppTest.cs`, `unity/Assets/Rts/Tests/Play/ShellTests.cs`.
5. Run the checks of section 6. After a change of numbers or of the computer player, also run `node tools/balance-matrix.mjs 20 --minutes=90`, then again with `--from=21`.
6. Close the Unity editor and run `node tools/unity/run.mjs` (without `--push`). In `unity/Report/report.md` the Unity row and the Oracle row must be equal.
7. Add an entry at the end of `docs/unity/round-log.md`.

The round's watched match at `3b742c1`: winner 1, elimination, 18467 ticks, final hash 1939320688.

## 6. Checks, and what they give today

"Measured" was run on `3b742c1` for this handoff or right after its merge. "Reported" comes from the round log.

| Check | Result |
|---|---|
| `node --test "test/**/*.test.ts"` (about 2.5 minutes) | Measured: 1109 tests, 1107 pass, 0 fail, 2 skipped |
| `node tools/check-sim-purity.mjs` | Measured: OK |
| `node tools/check-assets.mjs` | Measured: OK, 218 ledger entries |
| `write-oracles`, `write-play-oracles`, `write-run-oracles`, each with `--check` | Measured: every file "same" |
| `node tools/unity/run.mjs` | Reported: pass; edit-mode tests 49 of 51 and playtests 10 of 12, the rest skipped on purpose; Unity and Oracle rows equal |
| `node node_modules/typescript/bin/tsc --noEmit -p tsconfig.json` | **Fails**, measured: 2 errors in `test/play-ui.test.ts` (lines 347 and 357 lack `level` and `levelName`) |
| `node tools/unity/run.mjs --self-test` | **Fails**, measured: 1 of 34, the list of files outside `unity/` that the round's tests read |
| `node tools/unity/test/e2e.mjs` | **Fails**, measured: `Cannot read properties of null (reading 'passed')` |
| `node tools/unity/sync-assets.mjs --check` | **Fails**, measured: `UNIT_MODEL_IDS names 5 model(s), not 8` |
| GitHub Actions, `csharp-port` | **Fails on both jobs.** The last green run was on 2026-12-08 |

Why GitHub Actions fails (run of `3b742c1`):

- **Job `test`:** 5420 checks pass, 241 fail. 238 are in the group `run`: most of the messages are about the HUD, the minimap and the scripted person, and `RunHudTest.cs` is known to expect an old HUD layout. The other 3 are in the group `purity`: banned `Math.` calls in `Run/Hud.cs`, `Run/Overlay.cs` and `Run/Picker.cs`. The groups that compare the C# rules with the TypeScript (`unit`, `scenario`, `match`, `play`) all pass.
- **Job `unity-compile-check`:** `dotnet/UnityStubs/` lacks declarations of Unity API that the game now uses (audio, `LineRenderer`, decals, volume profiles and others). The code compiles in Unity itself.

## 7. Balance today

Win rate of the first faction over 80 matches of computer against computer; the target band is 35 to 65%. Reported in the round log.

| Pairing | Seeds 1 to 20 | Seeds 21 to 40 | All 80 |
|---|---|---|---|
| China against USA | 48% | **73%** | 60% |
| Soviet against USA | 38% | 45% | 41% |
| Iraq against USA | 45% | 35% | 40% |
| China against Soviet | **28%** | 43% | 35% |
| China against Iraq | 60% | 60% | 60% |
| Iraq against Soviet | 50% | 48% | 49% |

The noise at 40 matches is about 8 points. The median match lasts about 18 minutes; the target is 20 to 25.

No person has yet given feedback on the game since the balance pass, the new habits of the computer player and the rank powers. All of these were tuned on computer against computer only.

## 8. Open work

The developer chooses the order. Suggested:

1. **Make the failing checks of section 6 pass.** Until then GitHub Actions cannot show a new fault.
2. **The developer plays several matches.** What they feel decides between pacing, balance and polish.
3. **Match length** to 20 to 25 minutes, and the two bold balance numbers of section 7.
4. **One match that never ends:** China against USA, seed 9. Both sides run out of money and both bases hold. It is listed in `KNOWN_STALLS` (`test/helpers/pairings.ts`).
5. **A wrong card text:** the Glide Strike Silo card says "1,400 Blast", but the balance pass made it 7,000 (`unity/Assets/Rts/Run/HudStyle.cs:106`).
6. **Small items:** a surrender command; another recording in place of the Land Rover Defender clip (licence risk); faint tank tracks; the Iraq Wheel Gun sounds like a tank; the USA Survey Kite and Cover Drone use China's drone models.

## 9. First message to the developer

Change nothing yet. Run `git status -sb`, `node --version`, and the measured checks of section 6. Report what differs from the table, then ask which item of section 8 to start with.
