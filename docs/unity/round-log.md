# Log of the test rounds on the machine with Unity

An agent session on the machine with Unity writes this file ([agent-start.md](agent-start.md)). A session on another machine reads it before any work on the branch `unity`.

The repository is public. Write no name of a person, no path outside the project, and no name or setting of the machine ([../handoff.md](../handoff.md), section 7, rule 11). Copy lines from the report of a round, not from a raw editor log: the report replaces private texts, a raw log does not. The report already gives the editor version and the system family.

## State

Write this section again before you start a change, after each round, and after `--push`. Between the commit of the log and `--push`, change no file: `--push` stops on a changed log ([agent-start.md](agent-start.md), "The order of a push"). Keep each line short. Do not write here that the developer allowed a push: each push needs a new yes.

- Rounds so far: 16. Round 16 passed with every step (look pass 2 and the textured ground).
- Report of the last round: round 16, pass, not pushed.
- Fixed: the flat colours of the model row picture. New look (pass 1): a closer camera, post-processing, ground detail, animated water, props, battle effects.
- Open fault: none in the round. Open: `dotnet/Rts.Port.Tests/RunHudTest.cs` still expects the old HUD layout. Open work: `dotnet/UnityStubs/` lacks the Unity API of the new look (post-processing volume and effects, `Material.SetTexture`, `EnableKeyword`, `Mesh.tangents`, some `Vector3` and `Color` members); the CI compile check fails until they are added. Add them before the next push.
- Work in progress: none of this session. Another session's model swap is still not committed.
- Next: the developer looks at the pictures and plays a match. Then the HUD, then better unit models (CC0 or CC-BY downloads, each with the developer's yes). No push until the developer says so.

## Rounds

The newest entry is last. Write an entry for each round, as soon as you have read its report. For a round that shows nothing new, one line is enough: its number, the date, the command and the result. The form of an entry:

```markdown
### Round <number>, <date and time in UTC>

- Commit: <short id>. Changes that were not committed: <none, or the files>
- Command: <the command, with its --steps when it had one>
- Result: <pass or fail>. Steps: <the result of each step that ran>
- Fault: <the line of the report that shows it>
- Cause: <what it is>. Measured: <what you saw>. Inferred: <what you only conclude>
- Fix: <what changed, and in which files; the commit when there is one>
- Open risks: <the entries of open-risks.md that this round settled, or none>
- Next: <the next step>
```

### Round 1, 2026-12-10 07:02 UTC

- Commit: 401ba10. Changes that were not committed: none
- Command: `node tools/unity/run.mjs --unity <editor 6000.3.24f1>`
- Result: fail. Steps: open fail (5 s, exit code 198); the other six skipped
- Fault: `[Licensing::Module] Error: Access token is unavailable; failed to update`, then `[Licensing::Module] Error: 'com.unity.editor.headless' was not found.` and `No valid Unity Editor license found. Please activate your license.`
- Cause: the editor found no licence. Measured: the licensing client started and connected, then found 0 entitlements; Unity Hub was not running at the end of the round. Inferred: no licence is active for the signed-in account, or the sign-in token of the Hub was not available to the licensing client.
- Fix: none; a licence is the developer's task.
- Open risks: none settled (no script compiled)
- Next: the developer checks the licence in Unity Hub; then round 2

### Round 2, 2026-12-10 UTC

- Round 2: `--steps open`, fail (1 s, exit code 198), the same licence fault as round 1 (`No valid Unity Editor license found. Please activate your license.`).

### Round 3, 2026-12-10 07:05 UTC

- Commit: 401ba10. Changes that were not committed: none at the start. While the round ran, Unity wrote 4 files that the round reads: `unity/.vscode/extensions.json`, `launch.json`, `settings.json` and `unity/Assets/Resources/BillingMode.json`
- Command: `node tools/unity/run.mjs` (the editor named with `--unity`)
- Result: fail. Steps: open pass (71 s, no compiler error), setup pass, tests pass (25: 23 passed, 2 skipped), models pass (8 models), shot fail, match pass (9 materials, prefabs for 8 of 8 types), playtests pass (3 of 3, 7 pictures of 1920 x 1080)
- Watched match: Unity winner 1, elimination, 6314 ticks, final hash 2581276989; the oracle the same.
- Fault: `model-row.png has 811 colours, not more than 1000`. In the picture every vehicle and building has one flat brown colour; only near-black parts differ.
- Cause: the first draw after the shaders compile in the same editor session. Measured: the saved model row scene, drawn again in a new session, has 1261 colours and the right colours of the materials; with the shader cache of the project removed, the first draw of a session gives every model one flat colour (707 colours) and a second draw right after it is right (1261 colours). The materials hold the right `baseColorFactor` values. Inferred: the constants of the glTF shader graph materials are not ready in the first draw after a compile.
- Fix: `Shots.Capture` draws once to warm up, then draws the picture (`unity/Assets/Rts/Editor/Shots.cs`). Not committed.
- Packages: in the step `open`, Unity wrote `unity/Packages/manifest.json` again with its default template list (35 more packages, among them `com.unity.purchasing`, `com.unity.analytics`, `com.unity.collab-proxy`, `com.unity.ide.visualstudio`, `com.unity.ide.rider`). Those packages made `unity/.vscode/` and `unity/Assets/Resources/BillingMode.json`. No package was approved: the manifest was set back to the committed list, and the files that those packages made were moved out of the project.
- Open risks: 1, 2, 3, 4, 5, 14, 15, 25, 28, 30 and 31 hold as designed (the play tests pass and the match equals the oracle); 4: the step `match` found the shader `Universal Render Pipeline/Lit` and `Sprites/Default`; 18: the queues read back are 2900 (Fog) and 2950 (Overlay).
- Next: round 4 with every step

### Round 4, 2026-12-10 07:10 UTC

- Commit: 401ba10. Changes that were not committed: `unity/Assets/Rts/Editor/Shots.cs` (the warm-up draw); the manifest as in the commit
- Command: `node tools/unity/run.mjs`
- Result: pass. Steps: every step passed; shot 1261 colours; watched match the same as the oracle (winner 1, 6314 ticks, hash 2581276989). Unity did not write the manifest again. The shader cache was warm (an earlier run of the editor had filled it)
- The 2 skipped edit-mode tests are `OracleTests.AllMatchSeedsGiveTheOracleFile` and `AllScenarioSeedsGiveTheOracleFile`, marked `Explicit`
- Next: the step `shot` with an empty shader cache

### Round 5, 2026-12-10 UTC

- Round 5: `--steps shot` after the folder `unity/Library/ShaderCache` was removed: pass, 1261 colours.

### Round 6, 2026-12-10 07:13 UTC

- Commit: 401ba10. Changes that were not committed: `unity/Assets/Rts/Editor/Shots.cs`
- Command: `node tools/unity/run.mjs`, after the folder `unity/Library/ShaderCache` was removed
- Result: pass. Steps: open, setup, tests (23 of 25, 2 explicit tests skipped), models (8), shot (1261 colours), match (9 materials, 8 of 8 prefabs), playtests (3 of 3, 7 pictures)
- Watched match: Unity winner 1, elimination, 6314 ticks, final hash 2581276989; the oracle the same
- Seen in the pictures, for the developer's look: the status text "RUNNING" and the button text "Headquarters" break into two lines; in `watch-end.png` the top bar shows 3:00 and 28 units of Blue while the end panel shows 3:30 and 0 units
- Open risks: 29 settled for the step `shot`: the first draw after a compile was wrong in the model row, so `Shots.Capture` draws twice
- Next: commit and push with the developer; a match by hand

### Rounds 7 to 10, 2026-12-10 UTC (the new look, pass 1)

- Commit at the start: 0e38964, with the changes of the new look not committed (the files below).
- Commands: `node tools/unity/run.mjs` (rounds 7, 8 and 10) and `--steps open,playtests` (round 9).
- Result: every round passed every step that it ran. The watched match equals the oracle in each round (winner 1, 6314 ticks, hash 2581276989).
- Changes, all in the view layer except a list of deaths that `Run/` now hands to it:
  - `Run/BattleEffects.cs`, `Overlay.cs`, `FrameOutput.cs`, `MatchApp.cs`: `FrameOutput.deaths`, every death that the viewer saw (position, size, structure or not). No rule changes.
  - `Game/FxView.cs`: explosions (fireballs, smoke, debris, sparks, a shock ring, a scorch mark that stays, fire on a destroyed structure), muzzle flashes, tracers, shells and rockets with impacts. A small CPU particle system in two dynamic meshes (additive and alpha).
  - `Game/PropsView.cs`: trees and rocks made in code: rocks and trees on the slopes that units cannot enter, a forest band along the map edges that keeps clear of the start bases and the crystal fields. In chunks of 4 x 4 tiles that show once a tile of the chunk is explored, so the fog hides them.
  - `Game/GroundDetail.cs`, `TerrainView.cs`: a tiling grain and bump map on the ground (URP Lit detail maps), and moving waves on the water.
  - `Game/LookPost.cs`: bloom, ACES tone mapping, a colour grade and a light vignette.
  - `Game/MatchBoot.cs`: the camera starts at radius 30 for a person and 65 for a spectator (the browser build: 45 and 95), set through `MatchCamera.SetRadius`, so the camera constants and their oracle stay as they are.
- Seen in the pictures: the first passes showed hard squares for additive effects (fixed with `_ALPHAPREMULTIPLY_ON`), trees above the black fog (fixed with the chunks) and a dark grade (fixed with a higher exposure).
- Not checked: menu play by hand; the effects at play speed (the watched test runs at the highest speed, so its pictures show few effects).

### Rounds 11 to 13, 2026-12-10 UTC (the new HUD)

- Commit at the start: 5b8dcfa, with the HUD changes not committed. Round 13 also ran another session's uncommitted model swap (new textured models in `units.json` and `models.json`).
- Commands: `--steps open,playtests` (rounds 11 and 12), `node tools/unity/run.mjs` (round 13).
- Result: rounds 11 and 12 pass. Round 13: every step passes except `tests`, where 6 `ModelTests` cases fail with `expected a type of units.json that uses the model tank-zsky (tank-zsky/tank.glb), found none among 8 build results` (also storage-zsky, soldier-rifle-jtoastie, soldier-rocket-jtoastie): the model swap of the other session, not the HUD. The watched match equals the oracle (winner 1, 6314 ticks, hash 2581276989).
- Changes:
  - `Run/Hud.cs`, `HudStyle.cs`, `HudFrame.cs`, `HudTextModule.cs`: a new layout. A console across the bottom (240 client units high) with the minimap on the left, the selection in the middle (a picture of the first selected type, the title, the lines with segmented bars, the hint) and a command card of 5 x 3 square buttons on the right (a picture of the type, the cost, the hotkey, the reason when disabled, a light on hover). At the top: the game controls on the left, the clock in the middle, the resources on the right. In watch mode the console shows one column per player. The status line shows only an error. `HudItem.skin` names how a rectangle is drawn; `PanelContent.typeIndex` names the type of the picture. The click, hotkey and minimap rules are unchanged.
  - `Game/HudSkins.cs`: the skin pictures, made in code (a panel with cut corners and a gradient, a glowing edge, a glassy button, segmented bars, a soft light). `Game/HudView.cs` draws them, and gives each text a drop shadow.
  - `Game/UnitIcons.cs`: a picture of each unit type, drawn once from its prefab on a stage that only the icon camera sees (layer 31; the match camera leaves it out).
- Not checked: menu play by hand; `RunHudTest` in CI (it expects the old layout; no .NET SDK on this machine).

### Round 14, 2026-12-10 UTC

- Round 14: `node tools/unity/run.mjs`, pass with every step. It ran commit 2c3be2b plus the other session's uncommitted model swap and its updated `ModelTests` table (25 edit-mode tests: 23 pass, 2 explicit skipped). Watched match equal to the oracle (winner 1, 6314 ticks, hash 2581276989).

### Round 15, 2026-12-10 UTC

- Round 15: `node tools/unity/run.mjs`, fail: `open` ended with exit code 1 at once, after `Successfully changed project path`. The project was open in the Unity editor at the time (the developer's editor). Next: run the round again when the editor is closed.

### Round 16, 2026-12-10 UTC (look pass 2)

- Commit at the start: 382d1b4, with look pass 2 not committed, and another session's uncommitted model swap.
- Command: `node tools/unity/run.mjs`, started when the developer's editor had closed.
- Result: pass with every step. Edit-mode 25 (23 pass, 2 explicit skipped), play-mode 3 of 3, 7 pictures. Watched match equal to the oracle (winner 1, 6314 ticks, hash 2581276989).
- Changes:
  - The ground: the shader `Assets/Rts/Shaders/GroundSplat.shader` mixes four CC0 texture sets (grass, dirt, gravel, rock) by the map's blend weights, with rock on steep slopes and URP main-light lighting and shadows. `Editor/LookAssets.cs` builds its material (and the effect and prop materials) under `Generated/Resources/Rts/Materials/Look/` in the step `match`, and sets the import of the textures. `Game/TerrainView.cs` uses it when it exists, else the detail grain.
  - The four texture sets (ambientCG, CC0 1.0, downloaded with the developer's yes; 26.9 MB of archives, 9.2 MB kept): Grass001 (10710313 bytes), Ground078 (5482645), Ground081 (5739942), Rock063 (4979523), from `https://ambientcg.com/get?file=<set>_1K-JPG.zip`. Names, sources and sizes are in `unity/Assets/Rts/Textures/Ground/README.md`.
  - Fog at about 70 % at most (`Game/FogView.cs`), so unexplored ground shows dark, not black. A muted ground tint, less saturation and more bloom (`LookPost.cs`). Camera radius 27 for a person.
  - Selection rings in the team blue (`Run/OverlayStyle.cs`). A bar over every selected unit, also at full health (`Run/HealthBars.cs`, `Overlay.cs`). The overlay's own shot and death billboards are off in Unity (`MatchApp.ShowOverlayEffects`); `FxView` draws the effects.
  - A selection of several units shows a tab per type and one small picture per unit, framed and underlined in the colour of its health (`Run/Hud.cs`).
- Not checked: menu play by hand; the multi-unit grid (no test picture selects several units); CI (`RunHudTest`, stubs).

### Rounds 17 to 19, 2026-12-11 UTC (look pass 3)

- Commit at the start: c350cf0, with look pass 3 not committed, and another session's uncommitted model files.
- Command: `node tools/unity/run.mjs`, three times.
- Round 17: every step passes except `playtests` (3 of 3 fail in TearDown: "Destroying assets is not permitted"). Cause: `LookModels.Dispose` destroyed the textured glTF materials, which it keeps as they are and caches as their own copy. Fix: destroy only the copies it made.
- Round 18: pass with every step. The fog haze was too light and flat: the fog texture is linear data, and the haze colours were written as sRGB. Fix: store them as linear values.
- Round 19: pass with every step. Edit-mode 25 (23 pass, 2 explicit skipped), play-mode 3 of 3, 7 pictures. Watched match equal to the oracle (winner 1, 6314 ticks, hash 2581276989).
- Changes:
  - Fog (`Game/FogView.cs`): a cool haze instead of black. Explored ground under about 28 %, unexplored under about 52 % of a dark blue.
  - Light: sun 1.2 times and ambient 1.45 times the browser's start values (`Game/MatchBoot.cs`; `Run/MatchLook.cs` is unchanged), post exposure 1.05 (`LookPost.cs`). The grass of `GroundSplat.shader` is lighter, with large dry and lush patches.
  - Minimap (`Run/MinimapRaster.fogLimit`, set to 150 by `Game/HudView.cs`; the default 255 keeps the browser's picture): the terrain shows under the fog, unseen at about 40 % and explored at about 70 % of its colour.
  - Models: the shader `Assets/Rts/Shaders/ModelGrime.shader` (painted metal with object-space noise, dirt patches, dust from the ground up, darker undersides, a fine bump, shadows). `Game/LookModels.cs` swaps it in for each flat-coloured, opaque glTF material; textured and transparent materials stay. The army colour is pulled toward a dark olive grey (`UnitVisual.SetTeamColor`). Crystals are glossy and glow (`ResourceViews.cs`).
  - Effects (`Game/FxView.cs`): a 2 x 2 texture atlas made in code (soft disc, puffy cloud, streak, star). Smoke, fire and scorch marks use the cloud. Sparks and tracers are streaks stretched along their motion. Muzzle flashes and explosions start with a star flash. Explosions push out a ring of dust.
- Not checked: menu play by hand; CI (`RunHudTest`, the stubs for the new APIs); model scale (the model slots belong to another session).

### Rounds 20 to 22, 2026-12-11 UTC (look pass 4: render quality, camera, pads, light)

- Commit at the start: c637774 (rounds 21 and 22), with look pass 4 not committed. Round 20 ran on d9b674f with an earlier close-up.
- Command: `node tools/unity/run.mjs` (round 20: steps open, setup, match, playtests).
- Round 20: pass. The first close-up framed the midpoint of a tank and a structure after the match was over: empty grass behind the end panel. The close-up was redone.
- Round 21 (the "before" picture, old render settings): pass with every step. Scripted 302 frames in 1.838 s; watched 18 frames in 1.212 s.
- Round 22 (the "after"): pass with every step. Edit-mode 25 (23 pass, 2 explicit skipped), play-mode 3 of 3, 8 pictures. Watched match equal to the oracle (winner 1, 6314 ticks, hash 2581276989). Scripted 302 frames in 1.947 s; watched 18 frames in 1.206 s.
- Changes:
  - Render quality (`Editor/ProjectSetup.cs`, read back by its check): 4x MSAA; a 4096 main-light shadow map; soft shadows at high quality; shadow distance 130 (was 200), cascade ends at 0.1, 0.25 and 0.55 of it; anisotropic filtering forced on at every quality level, with at least 8x (`Texture.SetGlobalAnisotropicFilteringLimits` in `MatchBoot`). SMAA is off (it blurred the textures under MSAA), and bloom uses its high-quality filtering (`LookPost.cs`). No film grain, chromatic aberration, render scale or upscaler is in the stack. The pictures of the tests render with 4x MSAA too (`FrameCapture.cs`, `Shots.cs`, `PlayMatchTests.cs`).
  - Camera: `Run/MatchCamera.SetLens` (the browser's lens stays the default, so the oracle tests of the camera are unchanged). The Unity look uses an eye 45 degrees above the ground (was 50) and a 35-degree field of view (was 46); the person's start radius is 32, the watch radius 88.
  - Footprints: a weathered concrete pad (`LookModels.Pad`, the grime shader) instead of the black slab; a remembered structure's pad is darker. The team colour square shows only on a selected structure, as before.
  - Light: a warm sun 38 degrees above the horizon (the browser's: 41), from the same side; a cool fill light from the other side without shadows; ambient 1.15 times the browser's (was 1.45).
  - A close-up picture `play/closeup.png` in the watched-match test: in the first frame with a tank within 14 units of a structure, the camera goes to the closest zoom over the pair, draws, and goes back in the same frame.
- Not checked: menu play by hand; CI (the stubs for the new APIs, `RunHudTest`); the long diagonal shadow bands on open grass in the wide view (terrain and props belong to the map session).

### Map look rounds, 2026-12-11 UTC (branch of the map look, from 4366fae)

- Command: `node tools/unity/run.mjs`, run in a separate work tree of commit 4366fae with the map look not committed; then `--steps shot`, `match,playtests` and `playtests` rounds to check the look and the frame time.
- Result of the last full round: every step passes except `shot` (`model-row.png has 525 colours, not more than 1000`). The same commit 4366fae without the map look gives the same fault in a clean work tree (the committed models show magenta in the model row; the model swap of the other session was not in either tree): not caused by this change. Edit-mode 25 (23 pass, 2 explicit skipped), play-mode 3 of 3, 7 pictures. Watched match equal to the oracle (winner 1, elimination, 6314 ticks, hash 2581276989).
- Changes (visual only; no change in `Core/`, `Run/`, the map data or the rules):
  - `Game/MapShape.cs` (new): crags on the inside of the blocked ridges (only corners whose four tiles are all blocked dry land move; every tile a unit can enter keeps its height), the land past the edge (110 units of rolling hills, a higher ring far out, lakes where the edge is water), roads planned by A* over the passable tiles (base to base, and each base to the two middle crystal fields), craters, and a look mask texture (road, wheel ruts, craters, forest floor).
  - `Game/TerrainView.cs`: the crags on the ground mesh, the skirt mesh (one draw, the ground material), the water quad stretched under the skirt, the new water material. `Game/FogView.cs`: the fog sheet follows the crags.
  - `Shaders/GroundSplat.shader`: the look mask, a sand band and a wet band at the waterline, a dim haze past the map edge, scene fog. `Shaders/Water.shader` (new): colour by depth (the corner heights in a float texture), two scrolled wave maps, sun glint, sky tint, shore foam, fog. `Shaders/ModelGrime.shader`: scene fog.
  - `Game/PropsView.cs`: the dressing placed by rule (ridge woods and crags, edge band, deep woods past the edge, bushes and stones, ruined walls near roads, wrecks by the road and in big craters, fences along the main road), drawn with `Graphics.RenderMeshInstanced` in 64-unit regions; props past the edge use darker materials and cast no shadow. About 11,700 props.
  - `Game/MatchBoot.cs`: one haze colour for the camera background and a linear scene fog (150 to 430 units). `Game/LookMaterials.cs`: the material `Water`; prop materials allow instancing.
- Cost: the look is built once in the first frame (map shape about 50 ms, terrain view about 350 ms, props about 50 ms on this machine). Frame time of the scripted match (302 frames), median of 5 runs while the machine was busy (load about 23): 4.64 s with the map look, 2.52 s without; one more run after the last change gave 2.55 s. The numbers are too noisy for a firm figure: measure on the Windows PC.
- Not checked: the CI compile check (the stubs in `dotnet/UnityStubs/` lack `RenderParams`, `Graphics.RenderMeshInstanced`, `RenderSettings.fog*`, `Mesh.RecalculateNormals`, `Material.enableInstancing`, `TextureFormat.RFloat` and others, as for the earlier look passes); menu play by hand; a frame time on a discrete GPU.
- Sharpness pass (the developer: the ground looked pixelated): the splat ground read the map's one-blend-weight-per-tile bilinear, so every grass and dirt border was a soft diamond a tile wide, and its macro and break-up variation came from a 1K photo stretched over about 200 units. Now `GroundSplat.shader` warps where it reads the weights with world-space noise and blends by the textures' own brightness (a height blend frayed by fine noise), samples each set at two scales and two turns mixed by noise (no visible repeat), takes the macro variation from noise, and adds a fine grain. The fog sheet uses `Shaders/FogSoft.shader` (new): a 3 x 3 tent filter about one texel wide and a small noise warp; the fog data is unchanged. The 1K sets stay: at a tiling of 6 units they give about 170 texels per unit, more than the screen shows at the default camera. Round: same results as above (`shot` the known fault, the rest pass, oracle equal); scripted match 302 frames in 2.52 s.

### HUD rounds 1 to 3, 2026-12-11 UTC (HUD look, in the worktree of the HUD session)

- Commit at the start: 4366fae, with the HUD changes not committed. Numbered apart from the main rounds, because they ran in another work tree.
- Commands: `node tools/unity/run.mjs` (rounds 1 and 3, every step); `--steps open,playtests` (round 2).
- Result: all three pass. Round 3: every step passes; tests 23 of 25 (2 skipped, 0 failed), playtests 3 of 3, 7 pictures of 1920 x 1080. The watched match equals the oracle (winner 1, elimination, 6314 ticks, hash 2581276989). Nothing that the round reads changed while it ran.
- Changes:
  - `Run/Hud.cs`, `HudStyle.cs`, `HudFrame.cs`: an armoured console. Gunmetal plates, raised housings for the minimap and the command card, bezels with bolts, sunken screens, one faction accent (USA steel blue). Top: three housings (speed keys, clock with a glyph, credits and units with glyphs and a unit-cap bar). Selection screen: a lit portrait, the name, a rank socket (three chevrons, all off: the simulation has no veterancy), the role, the bars, and the production queue (clock wipe and percent) or the numbers of the type (damage, range, speed, sight, armour). Command keys: hover, pressed, active, disabled with the reason, the cost, a hotkey cap, a clock wipe and the count in production. A tooltip (name, cost, time, role, hotkey, reason). Alert pings on the minimap where the viewer's entities lose health. New skins: Plate, Bezel, Recess, Key, KeyDown, Sweep, Ring, Shade and four glyphs; `HudItem.fill` for the Sweep. Region keys and click rules are unchanged.
  - `Game/HudSkins.cs`: the new skins, made in code at two texels per client unit. `Game/HudView.cs`: the Barlow Condensed font (Medium, SemiBold, Bold) from `Assets/Rts/Fonts/Resources`, the clock wipe. `Game/UnitIcons.cs`: pictures at 512 with mip maps and three studio lights.
  - The font is the one download (the developer's yes, 2026-12-10). `OFL-1.1` joins the licence list of the ledger (`src/render/assets/manifest.ts`, for fonts only).
- Not checked: play by hand; a picture with several units selected, a unit selected, a queue in production, a ping and watch mode (the test pictures show none of them); `RunHudTest` in CI (it still expects the old layout). The stubs got the members that the new HUD calls (`Image` fill, `Sprite`, `Vector4`, `Light.range`, `RenderTexture` mips); a compile of `Game/` against them without `LookPost` and `MatchBoot` still shows older gaps (`Camera`, `Renderer.bounds`, `Bounds`, `Shadow`, `Graphics.Blit`, `RenderTexture.GetTemporary`, and more).

### HUD round 4, 2026-12-11 UTC (sharpness)

- Command: `node tools/unity/run.mjs`. Result: pass, every step; the watched match equals the oracle.
- Changes: the skin and glyph textures and the minimap texture get mip chains and trilinear filtering (they are drawn smaller than their texels; without mips the shrink aliases). The unit pictures draw with MSAA 8 into a temporary target, then resolve into the 512 picture with mips (512 is at least twice every box that shows them at 1440 lines: 54 to 180 client units).
- Not checked: a picture at 1440 lines (the pictures of the round are 1920 x 1080); the Game view of the editor on a Retina screen.
- Texture pass, 2026-12-11 UTC: three ambientCG CC0 sets added with the developer's yes (Rock051 cliffs on steep faces, ScatteredLeaves008 forest floor, Ground054 shore sand). Round: all steps pass but shot (the old model-row fault); oracle row equal (1, elimination, 6314, 2581276989); scripted match 2.53 s for 302 frames.

### Realistic look rounds 1 to 4, 2026-12-11 UTC (art direction, in the worktree of the art-direction session)

- Branch `claude/art-direction-realistic-ae45f2`, from `unity` at 0ffe8c4, with the map pass (`e511741`) merged in. Command: `node tools/unity/run.mjs`. Round 1 was stopped (a merge in progress). Rounds 2 to 4 pass, every step; tests 23 of 25 (2 skipped), playtests 3 of 3, `shot` passes. The watched match equals the oracle (winner 1, elimination, 6314 ticks, hash 2581276989). Round 4 ran 5 paths not in the commit, all written by the editor on this machine (`unity/.vscode/*`, `Assets/Resources/BillingMode.json`, `Packages/manifest.json`), none read by the game.
- Art direction (the developer, 2026-12-11): the feel of a 2003-era strategy game in modern rendering. A high, wide camera, dry khaki ground, a hard bright sun with long crisp shadows, light sand and concrete buildings with team colour as accents, grounded military realism. Style reference only.
- Changes:
  - Rendering (`Editor/ProjectSetup.cs`): the renderer gets screen-space ambient occlusion (from depth, laid over the finished opaque picture, radius 0.55 units) and screen-space decals. `Game/LookPost.cs`: ACES, saturation -12, contrast +22, cool shadows, warm highlights, softer bloom. `Game/MatchBoot.cs`: the sun at 35 degrees and gain 1.55, shadow strength 0.78, a weaker fill, aerial haze from 60 units; the camera at 52 degrees, a 38 degree lens, start radius 44.
  - Ground (`Shaders/GroundSplat.shader`): khaki earth (GravellySand) with patches of cracked dry ground, dry steppe (withered and sparse grass, dense grass only in a few hollows), burnt ground in old craters; Ground078 (orange) removed.
  - Props (`Game/PropsView.cs`, `Shaders/Foliage.shader`, `Shaders/Triplanar.shader`): tree crowns and bushes made of a CC0 leaf photo cut out on soft crowns (alpha to coverage), conifers in drooping tiers, rocks and wrecks with a CC0 rock photo, ruined walls in concrete, baked occlusion at the foot of every prop, grass tufts near the camera (no shadows, past 110 units not drawn), small stones on the dirt, tyre-track decals along the roads and scorch decals in craters.
  - Structures and units (`Game/LookModels.cs`, `Game/EntityViews.cs`, `Shaders/Retone.shader`): the orange panels of the sci-fi buildings repainted light sand and the rest desaturated, by a GPU blit of their colour textures (the model files are unchanged); concrete pads with a CC0 concrete photo; a dirt-apron decal around each structure and a contact-shadow decal under each unit; units drawn smaller (vehicles 0.76, infantry 0.6), visual only.
  - Textures: CC0 downloads with the developer's yes (Poly Haven and ambientCG, 1K), listed with sources and sizes in `unity/Assets/Rts/Textures/Ground/README.md`; the cut-outs and decals are made by `tools/unity/derive-look-textures.py`.
- Cost: props 26575 (was 11741; most of the new ones are grass tufts), built in about 80 ms. Batch timings, noisy on this machine: scripted match 302 frames in 3.45 s (base 0ffe8c4: 4.66 s), watch 18 frames in 1.92 s (base: 3.09 s). Measure on the Windows PC.
- Not checked: the CI compile stubs (they lack the URP decal and renderer-feature types, as for the earlier look passes); play by hand; a discrete GPU.

### Brightening rounds 5 and 6, 2026-12-11 UTC (art direction, in the worktree of the art-direction session)

- Branch `claude/art-direction-realistic-ae45f2`, from `unity` at 9535870. Command: `node tools/unity/run.mjs`. Both rounds pass, every step; tests 23 of 25 (2 skipped), playtests 3 of 3. The watched match equals the oracle (winner 1, elimination, 6314 ticks, hash 2581276989).
- Changes:
  - Light (`Game/MatchBoot.cs`, `Game/LookPost.cs`): a high-key desert noon. Sun gain 1.95 at 42 degrees, warmer; shadow strength 0.62; a warm bounce fill; a bright warm trilight ambient instead of the browser's dark blue one; a paler haze. Exposure +1.1, contrast +12, saturation -14, lifted shadows, bloom only above 1.35, a lighter vignette.
  - Fog of war (`Game/FogView.cs`): explored ground under a light haze (alpha about 0.2), unexplored under a blue-grey veil (about 0.42), so both read.
  - Tyre tracks (`Game/PropsView.cs`, `tools/unity/derive-look-textures.py`): one unbroken strip along each road, cut in pieces of at most 6 units that follow the ground, the texture carried on from piece to piece. The texture tiles along the road, shows two faint dusty tracks, and its tread is smeared so it does not read as dashes from afar.
  - Units and camera (`Game/LookModels.cs`, `Game/MatchBoot.cs`): vehicles 0.92 and infantry 0.74 (were 0.76 and 0.6); the watch view at radius 72 (was 88). Visual only.
  - Base dressing (`Game/PropsView.cs`, `Game/FxView.cs`): around each start base, a ring of low concrete barriers at 18.5 units (gaps at roads, crystal fields and water), two helipads with a painted H, and a concrete smokestack with light smoke drifting in the wind (made in code, no downloads).
- Cost: props 26667 (were 26575). Batch timings: scripted match 302 frames in 3.95 s, watch 18 frames in 2.06 s.
- Not checked: the smokestacks and most of the barrier rings are outside every test picture (the log counts 2 stacks); play by hand; the CI compile stubs.

### Cinematic HUD rounds, 2026-12-11 UTC (HUD session)

- Branch `claude/hud-cinematic`, from `unity` at 60d1b4c. Command: `node tools/unity/run.mjs`. The last full round passes, every step; tests 23 of 25 (2 skipped), playtests 3 of 3. The watched match equals the oracle (winner 1, elimination, 6314 ticks, hash 2581276989). One round in between failed on a shader include (`SRGBToLinear` needs `Color.hlsl`), fixed.
- Changes:
  - The console is gone. The HUD is thin floating panels of frosted glass (`Shaders/HudGlass.shader`): each pixel blurs URP's opaque picture of the scene (16 taps on a golden-angle spiral, turned per pixel), darkened and mixed with a neutral tint, with faint scan lines, grain and a top sheen. Hairline edges, two cut corners, amber brackets on the two square ones. The match camera asks for the opaque texture.
  - One accent, amber, over warm white and greys; Barlow Condensed with tracked small labels and tabular figures (one cell per character).
  - Motion: the panels ease in, the credits count to their value and their changes drop and fade, the speed light slides, keys light and lift under the pointer and sink when pressed, the selection text slides in and the portrait flashes on a change, the tooltip eases in, the minimap has a sweeping scan line.
  - The selection portrait is live: the type's model turns on the icon stage, drawn again every 2 frames (512 texels, MSAA 8), shown as a camera feed (`Shaders/HudFeed.shader`: half desaturated, colour fringe, scan lines, rolling band, vignette, LIVE mark, time code).
  - The minimap's tile colours become a desert duotone (`MinimapRaster.Retone`); team colours, nodes and the camera outline keep theirs.
  - In the world: thinner selection rings and squares in warm white, thinner health bars in the HUD's mint, amber and red, an amber move marker and build progress (`OverlayStyle`, `HealthBars`). The dotnet port tests compare these with the browser oracles and will flag them, as they already do for the earlier look passes.
  - The scripted test writes one more picture at 2560 x 1440 (`scripted-end-1440.png`, not listed, so the round's 1920 x 1080 check is untouched) and the mean wall time of its frames without picture frames (`frameMs` in `scripted.json`).
- Cost: interleaved runs of the playtests, old HUD 10.4, 14.2, 7.0 ms a frame; new HUD 9.6, 12.6, 9.6 ms. No change within the noise of this machine.
- Not checked: play by hand; a discrete GPU; the Game view of the editor on a Retina screen; the CI compile stubs.

### Slice 1 round, 2026-12-12 UTC (vision in the simulation, in the worktree of the slice 1 session)

- Branch `claude/slice1-vision-0875a1`, from `unity` at 5996e18. The round ran on commit 426af96 plus the C# port and the regenerated oracles, which were committed after it. Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 21 of 23 (2 skipped), playtests 3 of 4 (1 skipped).
- **The oracle row changed on purpose.** Milestone 1, slice 1 (`docs/design/milestone-1.md`, section 3.8): the computer player reads enemies only through its own vision, scouts the enemy start with its fastest unit until it has seen an enemy structure, then attacks the nearest known enemy structure, else the enemy start. Its commands change, so the match of seed 4 changes. Before: `1 | elimination | 6314 | 2581276989`. Now, both rows equal:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 0 | elimination | 7183 | 1764136411 |
| Oracle | 0 | elimination | 7183 | 1764136411 |

- Oracle files: `node tools/port/write-oracles.mjs`, `write-play-oracles.mjs`, `write-run-oracles.mjs`. `engine-match-hashes.jsonl` SHA-256 now starts with `ec54a2639667` (was `19f51f1a9224`); `engine-hashes.jsonl` is unchanged (`6c4ba2a8afb6`): vision changes no rule and is not hashed, so the scenario hashes stay. Pins updated with a comment: `tools/port/write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `RunRunnerTest.cs`, `RunAppTest.cs`.
- Port tests (dotnet/Rts.Port.Tests, built with the editor's own compiler and runtime on this machine): scenario, match, play, unit and json pass. The run and purity groups fail 245 checks, the same checks that fail on 5996e18 without this change (stale HUD, overlay and HUD-text tests; "Math." in `Run/Hud.cs`; the fake HUD of `RunInputTest.cs` lacks `RecallArmy`, so CI does not build the tests at all).
- AI against AI, `node bench/match-gate.ts`: spike-crossing, seeds 1 to 50, all by elimination; ticks median 6487 before, 9641 now (mean 7227, 9974; max 13532, 23514). Paris, seeds 1 to 20, all by elimination; median 12639 before, 8122 now (mean 13889, 8542). Player 0 wins 28 of 50 (spike-crossing) and 13 of 20 (Paris).
- Cost of vision (Node 26): `bench/sim-tick-bench.ts` (500 units, 3000 ticks) mean 0.196 ms a tick before, 0.445 ms now (p99 0.33, 0.70), same final hash. In full matches `updateVision` costs 22 us a tick on spike-crossing, 17 us on Paris (tick budget 33 ms).
- Pictures: `play/scripted-tick-000000.png` (fog at the start: only the headquarters' circle is seen) and `play/scripted-tick-000900.png` (later: the base's circles; the minimap shows the fog).

### Slice 1 round after merging `unity` (0db7527), 2026-12-12 UTC

- Commit b2be05c (merge 57b4a97 plus the port-test fixes). Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 22 of 24 (2 skipped; the resource-setting oracle test passes), playtests 4 of 5 (1 skipped).
- Watched match, both rows `0 | elimination | 7183 | 1764136411`: unchanged by the merge (the resource setting at its default of 100% changes nothing). The 25% oracle (`engine-match-resources.jsonl`) moved with slice 1: `0 | elimination | 6527 | 2221488199`, was `0 | elimination | 5847 | 3617924867`.
- Port tests (local build): the fake HUD of `RunInputTest.cs` got `RecallArmy`, so the test project builds again; the input group passes in full. The run and purity groups are back to the failures they had before the HUD pass (068067f^), plus one check of the same kind: "hud-text minimap remembered" pixel (2, 4), which the HUD pass's larger unit dots (`UNIT_DOT_TILES` 2.4) cover. The remaining 239 failures are stale expectations of the look and HUD passes: the old HUD layout (RunHudTest 120), the minimap retone and HUD text items (RunHudTextTest 105), HUD image order in the app frames (RunAppTest 7), overlay and health-bar styles (RunBarsTest 3, RunOverlayTest 3), and "Math." in `Run/Hud.cs` (purity 1).

### Slice 2 round, 2026-12-12 UTC (damage types, armour and target flags, in the worktree of the slice 2 session)

- Branch `claude/slice-2-damage-armour-2102b6`, from `unity` at c7637e1. The round ran on commit b5dd259 (oracle a063556, port b5dd259). Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 22 of 24 (2 skipped), playtests 4 of 5 (1 skipped).
- **The oracle row changed on purpose.** Milestone 1, slice 2 (`docs/design/milestone-1.md`, section 3.2): the shared 5 x 5 table (Bullet, Cannon, Rocket, Blast, Flak against Infantry, Light, Heavy, Structure, Air; only 0, 20, 50, 100 and 175) replaces the spike's 3 x 4 table, and every weapon has a target flag (ground, air or both). The four test units move to Bullet/G, Rocket/GA, Bullet/G and Cannon/G. Every hit between them changes (for example Bullet on Infantry 150% → 100%, Rocket on Heavy 150% → 175%, the tank's shell on Light 150% → Cannon 100%), so the match of seed 4 changes. Before: `0 | elimination | 7183 | 1764136411`. Now, both rows equal:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 1 | elimination | 12006 | 1639972452 |
| Oracle | 1 | elimination | 12006 | 1639972452 |

- Oracle files: `node tools/port/write-raw-data.mjs`, `write-oracles.mjs`, `write-play-oracles.mjs`, `write-run-oracles.mjs`. Both pinned SHA-256 values changed: `engine-hashes.jsonl` now `cda4701011d1` (was `6c4ba2a8afb6`; the scenario's armies meet at tick 1789, so the 1,500-tick golden fixture of `test/golden-hashes.test.ts` is unchanged), `engine-match-hashes.jsonl` now `96dc69fff34f` (was `ec54a2639667`). The 25% oracle (`engine-match-resources.jsonl`) moved too. Pins updated with a comment: `tools/port/write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `RunRunnerTest.cs` (40 interval hashes, was 23), `RunAppTest.cs`, `docs/handoff.md`.
- Rts.Run: an "ineffective" mark (a dark square with a muted red bar) over each drawn target that an attacking unit hits for 20% or less, drawn after the unit bars; the selection card says "Weak against ..." (classes at 20% or less, or excluded by the target flag). Hand checks in `RunBarsTest.cs`. Model slots unchanged.
- Port tests (local build with the editor's compiler and runtime): purity, json, unit, scenario, match and play pass in full except the known purity check; run 732 passed, 238 failed: the same stale checks as after the slice 1 merge (RunHud 120, RunHudText 105, RunApp 7, RunBars 3, RunOverlay 3); the new mark and weak-against checks pass.
- AI against AI, `node bench/match-gate.ts --seeds 50` (spike-crossing): all 50 by elimination; ticks median 10488 (was 9641), mean 10790 (was 9974), max 16702 (was 23514). Player 0 wins 28 of 50.
- Not checked: the mark and the card line on screen. No picture of the round shows an armed unit's card or a hit of 20% or less; there are no aircraft yet, so the target flag only shows in the unit tests.

### Slice 3 round, 2026-12-12 UTC (four factions, ground forces, in the worktree of the slice 3 session)

- Branch `claude/slice-3-factions-ba3ba3`, from `unity` at d96f840. The round ran on commit 30a8ee6 (oracle 9834d49, port 5d8ceba). Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 22 of 24 (2 skipped), playtests 4 of 5 (1 skipped); models 44 of 44 (10 plain boxes, see below). The first round on 5d8ceba failed one edit-mode test (`ManifestTests.RealListsGiveAModelToEveryTypeOfAMatch` wanted a model for every type); 30a8ee6 lists the 10 placeholder types there, as `ModelTests` does.
- **The oracle row changed on purpose.** Milestone 1, slice 3 (`docs/design/milestone-1.md`, sections 2, 3.9, 4 and 5): four faction files replace the spike's match data (44 types; start 3,000 credits), with the faction mechanisms (China production learning, Soviet field repair, USA Repair Truck, Iraq Recovery Crew, recovery refund, any-structure drop-off and shared lessons), indirect fire with minimum range and splash, and the survival rule. The parity matches now play the faction pairing of their seed (`oraclePairing`: seeds 1 to 16 cover all 16 pairings), and a watched match plays it too, so seed 4 is USA against China. Before: `1 | elimination | 12006 | 1639972452`. Now, both rows equal:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 1 | elimination | 7501 | 2388238927 |
| Oracle | 1 | elimination | 7501 | 2388238927 |

- Oracle files: `node tools/port/write-raw-data.mjs`, `write-oracles.mjs`, `write-play-oracles.mjs`, `write-run-oracles.mjs`. `engine-match-hashes.jsonl` SHA-256 now starts with `063cf95d0227` (was `96dc69fff34f`); `engine-hashes.jsonl` is unchanged (`cda4701011d1`): the scenario's four test units have no faction, splash or indirect fire. Pins updated with a comment: `tools/port/write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `RunRunnerTest.cs` (25 interval hashes, was 40), `RunAppTest.cs`, `docs/handoff.md`.
- Port tests (local build with the editor's compiler and runtime): purity (the known "Math." in `Run/Hud.cs` only), json, unit, scenario, match (all 20 parity matches, so every faction pairing, equal the oracle) and play pass; run 730 passed, 240 failed: the stale checks of before (RunHud 122, was 120: two more checks inside the stale layout test changed with the match numbers; RunHudText 105, RunApp 7, RunBars 3, RunOverlay 3).
- AI against AI (`test/pairings-*.test.ts`, spike-crossing): 16 pairings x 10 seeds, all by elimination. Wins by faction over the 160 matches: China 55, Soviet 43, USA 39, Iraq 23 (first guesses; the balance pass is slice 11).
- Models: Codex models for every faction's Headquarters, infantry and vehicle building, harvester, infantry, tank, and the Iraq Air Defence Truck; the Recon Car keeps the older car model. Plain boxes (`UnitVisual.placeholder`): Repair Truck, Missile Car, Guided Howitzer, Drone Launcher, AA Missile Carrier, Salvo Track, AA Gun Track, Fighting Track, Fast Attack Car, Wheel Gun.
- Pictures: `play/closeup.png` (tick about 900) shows the China side of the watched match: its Headquarters, Infantry Hall and Vehicle Works, a Line Tank and its Ore Loaders, all in red. `play/watch-end.png`: "RED WINS" at 4:04, China's units left in the middle, the USA base gone. `play/setup-screen.png` (not checked by the round): the new faction rows.

### Slice 3 vehicle models, 2026-12-12 21:55 UTC

- Commit: from `unity` at 5d8722e; the round ran on the uncommitted model change (the commit after it). Not committed: `unity/ProjectSettings/EditorBuildSettings.asset`.
- Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 22 of 24 (2 skipped), playtests 7 of 8 (1 skipped); models 44 of 44, **no plain box left**.
- Change: Codex models for the 10 slice-3 units that were boxes (Repair Truck, Missile Car, Guided Howitzer, Drone Launcher, AA Missile Carrier, Salvo Track, AA Gun Track, Fighting Track, Fast Attack Car, Wheel Gun): `docs/art/codex-slice3-vehicles/README.md`. `BOX_TYPE_IDS` and `PLACEHOLDER_TYPE_IDS` are empty now.
- The oracle row is unchanged:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 1 | elimination | 7501 | 2388238927 |
| Oracle | 1 | elimination | 7501 | 2388238927 |

### Slice 4 round, 2026-12-12 UTC (power grid and defences, in the worktree of the slice 4 session)

- Branch `claude/slice-4-power-4fbfb1`, from `unity` at f3cd3fe (oracle b0c9bd7, port e2566c2, defence picture and this entry in the commit after it). Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 22 of 24 (2 skipped), playtests 7 of 8 (1 skipped); models 51 of 51 (the 7 new types are plain boxes). Not committed: `unity/ProjectSettings/EditorBuildSettings.asset`.
- **The oracle row changed on purpose.** Milestone 1, slice 4 (`docs/design/milestone-1.md`, sections 3.1, 3.8 rules 4 and 8, 2.2 to 2.5 and 4.2): supply and demand per player, the clamped penalty (production and construction at 100, 75 or 60 percent by a build progress counter), the switch-offs while short (powered defences; the minimap and the superweapon countdown are read from it), the USA grace timer, the China surplus bonus, no Soviet power layer, Iraq Generator Trucks that supply only when parked; a power structure and a defence per faction (the Soviet Gun Emplacement unpowered, the Iraq Gun Post a drop-off); defences see exactly their range. The computer player keeps its ready supply at its demand plus one consumer before it builds anything else, rebuilds a lost power source by the same rule, builds two defences once it has attacked, and walks to an unknown enemy start in groups of 4. Before: `1 | elimination | 7501 | 2388238927`. Now, both rows equal:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 0 | elimination | 16130 | 2079118892 |
| Oracle | 0 | elimination | 16130 | 2079118892 |

- Oracle files: `node tools/port/write-raw-data.mjs`, `write-oracles.mjs`, `write-play-oracles.mjs` (the HUD sample has a power line), `write-run-oracles.mjs`. `engine-match-hashes.jsonl` SHA-256 now starts with `a6dd9af3f327` (was `063cf95d0227`); `engine-hashes.jsonl` is unchanged (`cda4701011d1`): the scenario has no power. Seed 1 of the match oracle: 7313 ticks, hash 4203687550 (was 6910, 1950229328). Pins updated with a comment: `tools/port/write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `RunRunnerTest.cs` (53 interval hashes, was 25), `RunAppTest.cs`, `ShellTests.cs`, `docs/handoff.md`.
- Port tests (local build with the editor's compiler and runtime): purity (the known "Math." in `Run/Hud.cs` only), json, unit, scenario, match (all 20 parity matches equal the oracle) and play pass; run 738 passed, 239 failed: the same stale checks as before this slice (240 at the base commit), plus 7 new power checks that pass (`RunHudTest.CheckPower`).
- AI against AI (`test/pairings-*.test.ts`, spike-crossing): 16 pairings x 10 seeds, all by elimination; median 6.3 minutes (3.8 to 17.6). Wins outside the mirrors (60 matches per faction): Soviet 48, USA 31, China 27, Iraq 14 (first guesses; the balance pass is slice 11). A raid on power shows in the log of `test/ai-power.test.ts` (seed 1, USA against USA: player 0 loses a Fuel Cell Array and its Headquarters, and goes short 20 s later, when its grace runs out).
- Pictures: `play/scripted-tick-000900.png` shows the power bar left of the credits ("POWER 30 / 10", mint) and the Fuel Cell Array and Missile Battery buttons (box icons). `play/defence.png` (8:10): the first defence of the watched match that turned its turret toward a target, at the closest zoom: China's Cannon Towers, red plain boxes (no turret node until their models come), under the USA's final attack. A second round with this picture passed the same way (11 pictures).

### Slice 5 round, 2026-12-12 UTC (capture points, in the worktree of the slice 5 session)

- Branch `claude/slice-5-capture-0b043c`, from `unity` at aaaa057 (oracle d77f01f, port 9a73425, the map copy, the `.meta` files and this entry in the commit after it). Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 22 of 24 (2 skipped), playtests 7 of 8 (1 skipped); models 51 of 51. The round ran with the two StreamingAssets map files not yet committed (they are in the commit after it). Not committed: `unity/ProjectSettings/EditorBuildSettings.asset`.
- **The oracle row changed on purpose.** Milestone 1, slice 5 (`docs/design/milestone-1.md`, section 3.7 and rule 6 of 3.8): capture points as map objects (Pump Station, Radar Mast), the capture order for infantry (10 s neutral, 20 s enemy; paused by enemy infantry within 3 tiles; reset when the captor moves, takes damage or gets another order), 300 credits to a point's first captor, Pump income of 20 every 2 s (30 with the USA Contracts bonus), the Radar Mast's 14-tile reveal, no structure on a point. `make-map` places per player a Pump Station near the base and per half a Pump Station and a Radar Mast in the middle, plus oil seeps; spike-crossing regenerated with the same arguments. The computer player sends one infantry unit to each point it does not own within 25 tiles of its home, and to each point it once owned. Before: `0 | elimination | 16130 | 2079118892`. Now, both rows equal:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 0 | elimination | 12830 | 318444209 |
| Oracle | 0 | elimination | 12830 | 318444209 |

- A first round failed in the playtests: Unity played the old row, because `unity/Assets/StreamingAssets/Maps/spike-crossing/` still had the map without points (`tools/unity/sync-assets.mjs` stops early: "UNIT_MODEL_IDS names 5 model(s), not 8", a fault from before this slice). The two map files were copied by hand, and `test/capture.test.ts` now fails when the copy differs from `maps/`.
- Oracle files: `node tools/port/write-raw-data.mjs`, `write-oracles.mjs`, `write-play-oracles.mjs` (snapshots have a points line; the scripted session sends capture intents; a controller section "capture"), `write-run-oracles.mjs`. `engine-match-hashes.jsonl` SHA-256 now starts with `fb52e32e9d53` (was `a6dd9af3f327`); `engine-hashes.jsonl` is unchanged (`cda4701011d1`): a world without points hashes as before. Seed 1 of the match oracle: 8110 ticks, hash 2551064392 (was 7313, 4203687550). Pins updated with a comment: `tools/port/write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `RunRunnerTest.cs` (42 interval hashes, was 53), `RunAppTest.cs`, `ShellTests.cs`, `docs/handoff.md`.
- Port tests (local build with the editor's compiler and runtime): purity (the known "Math." in `Run/Hud.cs` only), json, unit, scenario, match (all 20 parity matches equal the oracle) and play pass; run 745 passed, 239 failed: the same stale checks as before this slice, plus 7 new checks that pass (`RunPointsTest`).
- AI against AI (16 pairings x 10 seeds, spike-crossing): all 160 by elimination; median 6.3 minutes (3.9 to 15.5). Wins outside the mirrors (60 matches per faction): Soviet 43, China 36, USA 33, Iraq 8 (was 48, 27, 31, 14). Every match has exactly two captures: each side takes the pump by its base (first capture at a median of 46 s); no side takes a middle point, since rule 6 sends units only to near or once-owned points. Iraq is weaker still; the balance pass is slice 11.
- Pictures: `play/capture.png`: the first point with a ring at least a quarter full, at the closest zoom: USA's base pump (placeholder boxes) with a rifleman on it and the blue ring. `play/point-owned.png`: the same pump owned, its band blue.

### Slice 6 round, 2026-12-13 UTC (tech buildings and upgrades, in the worktree of the slice 6 session)

- Branch `claude/slice-6-tech-13bf29`, from `unity` at 6f8bf65, with `unity` merged in at 268e4e1 (the slice 4-5 Codex models): oracle 89d3bbf, port 821a408, fixes 80f75ad, merge aec98af; this entry in the commit after it. Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 22 of 24 (2 skipped), playtests 7 of 8 (1 skipped); models 59 of 59 (the eight new structures use their existing Codex models: `units.json` maps them). Not committed: `unity/ProjectSettings/EditorBuildSettings.asset`.
- **The oracle row changed on purpose.** Milestone 1, slice 6 (`docs/design/milestone-1.md`, sections 3.3, 3.10, 2.5 and rule 3 of 3.8): a tech building per faction (Research Lab, Planning Bureau, Engineering Bureau, Staff College) that researches the 13 upgrades of section 3.3 through its production queue (paid at order, one level, one bonus channel: max HP, damage and speed in percent, range, sight and power flat; Refining Line on deliveries, Field Kits on the repair cap); long-range units need it; income buildings: Oil Well only over an oil seep (USA, Q23), Coal Mine (+20 power), Crypto Farm (+2 per minute, cap 30), Trade Bazaar (and 15% of each enemy unit's cost). The computer player ends its build order with the tech building, researches in data order and builds its income buildings after the build order (USA: Oil Wells on the seeps nearest its base). Before: `0 | elimination | 12830 | 318444209`. Now, both rows equal:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 1 | elimination | 10168 | 1454028605 |
| Oracle | 1 | elimination | 10168 | 1454028605 |

- An earlier round failed in `open`: the Library moved from the barriers worktree kept build paths of that worktree in `Library/Bee`; it was cleared and the editor compiled once. A second round failed one playtest (`Controller.Train` refused a research code; fixed in 80f75ad).
- Oracle files: `node tools/port/write-raw-data.mjs`, `write-oracles.mjs`, `write-play-oracles.mjs` (snapshots have upgrades and maxHp lines), `write-run-oracles.mjs`. `engine-match-hashes.jsonl` SHA-256 now starts with `9e25bdde2d04` (was `fb52e32e9d53`); `engine-hashes.jsonl` is unchanged (`cda4701011d1`). Seed 1 of the match oracle: 8143 ticks, hash 4169932486 (was 8110, 2551064392). Pins updated with a comment: `tools/port/write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `RunRunnerTest.cs` (33 interval hashes, was 42), `RunAppTest.cs`, `ShellTests.cs`, `docs/handoff.md`.
- Port tests (local build with the editor's compiler and runtime): purity (the known "Math." in `Run/Hud.cs` only), json, unit, scenario, match (all 20 parity matches equal the oracle) and play pass; run 746 passed, 238 failed: the same stale checks as before this slice (239 at the base commit; one more passes).
- AI against AI (16 pairings x 10 seeds, spike-crossing): all 160 by elimination; median 6.5 minutes (4.1 to 16.0). Wins outside the mirrors (60 matches per faction): Soviet 41, China 30, Iraq 26, USA 23 (was 43, 36, 8, 33). Research, of 80 sides per faction: every upgrade in all 80, but USA Long-Range Optics (last in its order) in 76. Every side builds its income building. The balance pass is slice 11.
- Pictures: `play/research.png` (watched match, 1:09): the first tech building a quarter into an upgrade, with the cyan research bar over it. `play/research-buttons.png`: the scripted match after its script, a Research Lab put in by the test and selected, the pointer on Smart Grid: the four research buttons and the tooltip "Fuel Cell Array +10 power". `play/research-progress.png`: the same lab later, the research already done ("Researched").

### Command bar and rally points round, 2026-12-13 UTC (in the worktree of the command-bar session)

- Branch `claude/commandbar-rally-f6fa0c`, from `unity` at 5ac062a (`unity` has not moved since): the change 3e7ca25, the fixes and the play-mode pictures in the commit after it, with this entry. Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 22 of 24 (2 skipped), playtests 7 of 8 (1 skipped); models 59 of 59. Not committed: `unity/ProjectSettings/EditorBuildSettings.asset`.
- **The oracle row is unchanged**, both rows equal `1 | elimination | 10168 | 1454028605`. The rally point is a new sim command (`rally`, hash code 6, after `capture`) and a per-structure field that is hashed only when set; the computer player sends none, so `engine-match-hashes.jsonl` keeps SHA-256 `9e25bdde2d04` and `engine-hashes.jsonl` keeps `cda4701011d1`.
- What changed: the command bar follows the selection (build buttons only with nothing or the headquarters selected, the headquarters being the structure that trains the harvester; units show their orders; another structure its products or research); H also selects the headquarters. A right-click on the ground with a production structure selected sets its rally point; a unit it trains gets a move order there, a harvester still harvests, the point goes with the structure; an entity hit sets none, and with units selected a right-click still moves, attacks or captures. Rts.Run draws a dotted line, a ring and a flag for the selected structure (the browser build draws none). The scripted person presses Escape before the build button, since its harvesters no longer show it.
- A first round failed one playtest: the scripted person found no build button with its harvesters selected (fixed as above), and `SessionModule.ValidateIntent` lacked the rally case.
- Oracle files: `write-oracles.mjs` (no change), `write-play-oracles.mjs` (snapshots have a rally line; the scripted session sets a rally point on its barracks; HUD cases `headquarters` and `shown`; the controller's orders section sends rallies), `write-run-oracles.mjs` (no change).
- Port tests (local build with the editor's compiler and runtime): purity (the known "Math." in `Run/Hud.cs` only), json, unit, scenario, match (23 of 23) and play (157 of 157) pass; run 747 passed, 238 failed: the same stale checks as before (746 and 238 at slice 6), plus the new check that H selects the headquarters.
- Pictures: `play/commandbar-production.png` (the person's Training Ground selected: only its three infantry buttons), `play/commandbar-hq.png` (the Headquarters: the harvester and the structures), `play/rally.png` (the Training Ground's rally point: the dotted line, the ring, the flag, and the rifleman trained after it standing there).

### Slice 7 round, 2026-12-13 UTC (veterancy, in the worktree of the slice 7 session)

- Branch `claude/slice-7-veterancy-7aa4f0`, from `unity` at 99f3e64: oracle 75efee8, port 9abe4f9, fixes 4425bc8 and 200ea70; `unity` merged in at 5ac062a after the round (8a1c9ed, one file of `Run/`, no rule change); this entry in the commit after it. Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 22 of 24 (2 skipped), playtests 7 of 8 (1 skipped); models 59 of 59. Not committed: `unity/ProjectSettings/EditorBuildSettings.asset`.
- **Round after the second merge of `unity`** (at 3eda413: cancel and refund, rally points, the command bar, picking and the hover ring, leaf-card trees, map choice; merge dab9560, conflicts kept both sides). Result: pass, every step; tests 22 of 24 (2 skipped), playtests 9 of 10 (1 skipped), 27 pictures; models 59 of 59. Both rows still `1 | elimination | 8987 | 1934906261`: the computer player sends no rally or cancel, so `engine-match-hashes.jsonl` keeps `c226bdbbace6`. All oracle files regenerated (`write-raw-data`, `write-oracles`, `write-play-oracles`, `write-run-oracles`; `--check` reports "same"). Node tests: 1041, 1038 pass, 3 skipped. Port tests: json, unit, scenario, match (23), play (149) pass; run 752 passed, 238 failed (747 at `unity` plus the 5 rank-mark checks); purity has the known `Run/Hud.cs` line plus two from `unity` (`Run/Overlay.cs`, `Run/Picker.cs`). The first round after the merge took `veteran-panel.png` with the Research Lab still on the card: the HUD refreshes every 100 ms and the test waited 3 frames of 25 ms after the click; it now waits 10 and fails when the click did not select the promoted unit.
- **The oracle row changed on purpose.** Milestone 1, slice 7 (`docs/design/milestone-1.md`, section 3.4, unit veterancy): levels Seasoned, Proven and Ace at 1x, 3x and 6x the unit's own cost in XP; each level +15% max HP and +12% damage in the bonus channel of section 3.3, per unit; a promotion keeps the health ratio and heals 25% of the new max HP per level gained; kill XP = victim cost x (100 + 50 x victim level) / 100; Soviet hardening (XP = damage survived x cost / (2 x max HP)); Iraq shared lessons share the level-weighted kill XP. Before: `1 | elimination | 10168 | 1454028605`. Now, both rows equal:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 1 | elimination | 8987 | 1934906261 |
| Oracle | 1 | elimination | 8987 | 1934906261 |

- Two earlier rounds failed or looked wrong: the first failed one playtest (the scripted person keeps no armed unit after its script; the test now puts in three units of the person's faction, 4425bc8); in its `veteran.png` the promotion glow was a large filled square over the stripes (now a thin frame that shrinks, 4425bc8). The second passed; its card still showed unlit chevrons (lit by level in 200ea70).
- Oracle files: `node tools/port/write-raw-data.mjs` (faction key `hardeningPercent`), `write-oracles.mjs`, `write-play-oracles.mjs` (snapshots have a level line; the single summary has level and level name), `write-run-oracles.mjs` (two panel cases with a level). `engine-match-hashes.jsonl` SHA-256 now starts with `c226bdbbace6` (was `9e25bdde2d04`); `engine-hashes.jsonl` is unchanged (`cda4701011d1`). Seed 1 of the match oracle: 8004 ticks, hash 409514139 (was 8143, 4169932486). Pins updated with a comment: `tools/port/write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `RunRunnerTest.cs` (29 interval hashes, was 33), `RunAppTest.cs`, `ShellTests.cs`, `docs/handoff.md`.
- Port tests (local build with the editor's compiler and runtime): purity (the known "Math." in `Run/Hud.cs` only), json, unit, scenario, match (all 20 parity matches equal the oracle) and play pass; run 751 passed, 238 failed: the same stale checks as before this slice, plus 5 new checks that pass (`RunBarsTest`, rank marks).
- AI against AI (16 pairings x 10 seeds, spike-crossing): all 160 by elimination; median 5.9 minutes (3.8 to 10.7). Wins outside the mirrors (60 matches per faction): Soviet 48, China 27, Iraq 26, USA 19 (was 41, 30, 26, 23). Units by the highest level they reached, all 160 matches: Seasoned 2517, Proven 1562, Ace 1504 (USA 552/335/270, China 697/471/490, Soviet 593/402/394, Iraq 675/354/350). Many Aces come from structure kills: a structure gives its full cost, which is many times the cost of a cheap unit. No match broke; the balance pass is slice 11.
- Pictures: `play/veteran.png` (watched match, 1:40): the first unit at level 2, its two gold stripes left of its bar in a shrinking gold promotion frame. `play/veteran-panel.png`: the scripted match after its script, three USA units put in by the test at Proven, Seasoned and Ace (two, one and three stripes), the Proven rifleman selected: the card reads "Proven" with two lit chevrons and 130 / 130 health (100 + 30%).

### Slice 10 round, 2026-12-13 UTC (superweapons and the Iraq Forward Post, in the worktree of the slice 10 session)

- Branch `claude/slice-10-superweapons-276e11`, from `unity` at 5ac062a (`unity` did not move during the work): oracle c0c6bf9, port 55ce353, effect timing f6f143c; this entry in the commit after it. Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 22 of 24 (2 skipped), playtests 7 of 8 (1 skipped); models 64 of 64 (the five new structures use their existing Codex models: `units.json` maps them).
- **The oracle row changed on purpose.** Milestone 1, slice 10 (`docs/design/milestone-1.md`, sections 3.6, 2.5, 3.9 and rule 7 of 3.8): the four superweapons (Glide Strike Silo, Swarm Launcher, Siege Cannon, Reserve Depot), at most one per player, after the tech building; first charge 320 s from completion, 280 s after each use, paused while the owner is Short or in Blackout; public footprint and countdowns; a 3 s public marker before each effect; the match option `superweapons`; the Iraq Forward Post (a cheap drop-off that extends the build range and does not count for survival). The computer player builds its superweapon after its income buildings, powers it first and fires it only at known targets; Iraq builds a Forward Post after its Motor Pool. Before: `1 | elimination | 10168 | 1454028605`. Now, both rows equal:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 1 | elimination | 11276 | 2042258761 |
| Oracle | 1 | elimination | 11276 | 2042258761 |

- Oracle files: `node tools/port/write-raw-data.mjs`, `write-oracles.mjs`, `write-play-oracles.mjs` (snapshots have superweapons and strikes lines; replays read fire commands), `write-run-oracles.mjs`. `engine-match-hashes.jsonl` SHA-256 now starts with `3d521a3a34fb` (was `9e25bdde2d04`); `engine-hashes.jsonl` is unchanged (`cda4701011d1`). Seed 1 of the match oracle: 11185 ticks, hash 1673947765 (was 8143, 4169932486). Pins updated: `write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `RunRunnerTest.cs` (37 interval hashes), `RunAppTest.cs`, `ShellTests.cs`, `docs/handoff.md`.
- Port tests (local build with the editor's compiler and runtime): unit, scenario, match (all 20 parity matches equal the oracle) and play pass; run 746 passed, 238 failed and purity the known "Math." in `Run/Hud.cs`: exactly the counts of the base commit 5ac062a.
- AI against AI (16 pairings x 10 seeds, spike-crossing): all 160 by elimination; median 6.3 minutes (4.2 to 17.9). Wins outside the mirrors (60 matches per faction): USA 37, China 32, Soviet 32, Iraq 19 (was 23, 30, 41, 26). Superweapons placed (rebuilds counted; 70 sides per faction): USA 47, China 80, Soviet 87, Iraq 81; fired: USA 1, China 4, Soviet 10, Iraq 12. Most matches end before a superweapon has charged (about 1.5 min of building plus 5.3 min of charge after the tech building). The balance pass is slice 11.
- Pictures (the scripted match after its script; two silos and the target tank are put in by the test): `play/superweapon-countdowns.png`: both sides' countdown chips under the clock (the person's paused by its low power) and the warning "Enemy Glide Strike Silo: 60 seconds". `play/superweapon-marker.png`: the public marker (red rings with the shrinking countdown ring) on the target. `play/superweapon-impact.png`: the glide warhead landing in front of the person's base: flash, debris and the dust cloud.
- Known: a strike that lands in the viewer's fog shows no blast (FxView hides effects in the fog; the marker still shows).
- **Round after merging `unity`** (at 336b122: slice 7 veterancy, cancel and refund, rally points, the context command bar, picking, leaf-card trees, map choice; merge 30964cf). The fire command now has hash code 8 (cancel 6, rally 7). Reserve Depot units arrive Seasoned through `gainXp` (level 1, at the full +15% max HP); the skipped slice 7 test now runs. The superweapon and Forward Post buttons are headquarters buttons like the other structures; the superweapons switch is beside the map keys on the setup screen. Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 22 of 24 (2 skipped), playtests 9 of 10 (1 skipped), 30 pictures; models 64 of 64. Before (slice 7 on `unity`): `1 | elimination | 8987 | 1934906261`. Now, both rows equal:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 1 | elimination | 10900 | 1107208871 |
| Oracle | 1 | elimination | 10900 | 1107208871 |

- After the merge: all oracle files regenerated (`write-raw-data`, `write-oracles`, `write-play-oracles`, `write-run-oracles`; `--check` reports "same"). `engine-match-hashes.jsonl` SHA-256 now starts with `c693e6d3c58c` (was `c226bdbbace6`); `engine-hashes.jsonl` unchanged (`cda4701011d1`). Seed 1 of the match oracle: 10394 ticks, hash 4246523106 (was 8004, 409514139). Pins updated: `write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `RunRunnerTest.cs` (36 interval hashes), `RunAppTest.cs`, `ShellTests.cs`, `docs/handoff.md`. Node tests: 1053, 1050 pass, 3 skipped. Port tests: json, unit, scenario, match (23), play (162) pass; run 752 passed, 238 failed and purity the three known `Math.` lines (`Run/Hud.cs`, `Run/Overlay.cs`, `Run/Picker.cs`): the counts of `unity`.
- AI against AI after the merge (16 pairings x 10 seeds, spike-crossing): all 160 by elimination; median 5.6 minutes (4.1 to 14.3). Wins outside the mirrors (60 per faction): Soviet 39, USA 36, China 27, Iraq 18 (slice 7 alone: 48, 19, 27, 26). Superweapons placed (rebuilds counted): USA 45, China 80, Soviet 84, Iraq 80; fired: USA 1, China 0, Soviet 6, Iraq 2. Destroyed within reach during the shots: Soviet shells 5 Fuel Cell Arrays, 2 Gun Emplacements, 1 Headquarters, 1 Glide Strike Silo, 1 Siege Cannon; the USA strike nothing; Iraq reserves bring units. Matches are shorter with veterancy, so fewer superweapons charge. The balance pass is slice 11.

### Slice 8 round, 2026-12-13 UTC (aircraft and anti-air, in the worktree of the slice 8 session)

- Branch `claude/slice-8-aircraft-7e3447`, from `unity` at 5ac062a (oracle 7faa464, port 6a15d20, game-time poses feb72b9; this entry in the commit after it). Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 22 of 24 (2 skipped), playtests 7 of 8 (1 skipped); models 74 of 74 (the 15 new types use their existing Codex models: `units.json` maps them; no placeholder box). Not committed: `unity/ProjectSettings/EditorBuildSettings.asset`.
- **The oracle row changed on purpose.** Milestone 1, slice 8 (`docs/design/milestone-1.md`, sections 3.5, 2.2 to 2.6, 4.1 and 4.2): the air layer (aircraft fly straight over blocked tiles, only aircraft push aircraft), helicopters, jets with clips that fly home to their own pad and rearm there (10 s for a full clip), the "pads full" train check, docked jets that cannot be hit and die with their building, jets that find another air building when theirs is lost, the Drone Bomber run (an attack-move: 4 bombs 1.5 tiles apart), air-to-air fighters, and the four air buildings (Flight Line 3 pads, Drone Hangar 5, Rotor Pad none, Jet Apron 4). The computer player ends its build order with the air building and trains aircraft and anti-air. Before: `1 | elimination | 10168 | 1454028605`. Now, both rows equal:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 1 | elimination | 15420 | 738378162 |
| Oracle | 1 | elimination | 15420 | 738378162 |

- Oracle files: `node tools/port/write-raw-data.mjs`, `write-oracles.mjs`, `write-play-oracles.mjs` (snapshots have air and freePads lines), `write-run-oracles.mjs` (the feed part mirrors `Rts.Run.AirPose`). `engine-match-hashes.jsonl` SHA-256 now starts with `e6d78dad6418` (was `9e25bdde2d04`); `engine-hashes.jsonl` is unchanged (`cda4701011d1`): a world without aircraft hashes as before. Seed 1 of the match oracle: 26813 ticks, hash 1579655554 (was 8143, 4169932486). Pins updated with a comment: `tools/port/write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `RunRunnerTest.cs` (51 interval hashes, was 33), `RunAppTest.cs`, `ShellTests.cs`, `docs/handoff.md`.
- Port tests (local build with the editor's compiler and runtime): purity (the known "Math." in `Run/Hud.cs` only), json, unit, scenario, match (23 checks, all parity matches equal the oracle) and play pass; run 746 passed, 238 failed: the same stale checks as at the base commit.
- AI against AI (`tools/air-stats.mjs`, 16 pairings x 10 seeds, spike-crossing): all 160 by elimination; median 6.8 minutes (4.7 to 29.4). Wins outside the mirrors (60 matches per faction): Soviet 41, USA 32, Iraq 32, China 15 (was 41, 23, 26, 30). Aircraft built / lost over the 80 sides of each faction: USA 510 / 340, China 524 / 434, Soviet 518 / 293, Iraq 1082 / 667 (Scout Helicopters, 650 credits, are most of Iraq's). The balance pass is slice 11.
- Pictures: `play/air-flight.png`: a USA Attack Helicopter at its flight height, banked in a turn, under fire from a China AA Missile Carrier. `play/air-antiair.png`: the same fight a frame later (the first ground anti-air unit firing at an aircraft). `play/air-pads.png`: China's Drone Hangar with a Drone Bomber and an Escort Drone parked on its pad slots under the gantry, a Strike Drone flying past.
- The base-ring helipads (`PropsView.SHOW_HELIPADS`) stay off: helicopters hover in the field and need no pad, and jets park only on their own building's pads, so nothing would land on them.
- **Round after merging `unity`** (at 2504a89: slice 7 veterancy, slice 10 superweapons and the Iraq Forward Post, cancel and refund, rally points, the context command bar, picking, leaf-card trees, map choice; merge 247cace; this entry in the commit after it). Conflicts kept both sides: the air types come before the superweapons and the Forward Post in each faction; Iraq's build order is Infantry Camp, Motor Pool, Forward Post, Staff College, Jet Apron; air buildings are Headquarters build buttons (hotkey Q; the superweapon moves to W); the step runs the air after combat, then the superweapons. New with the merge: a helicopter trained with a rally point flies straight to it (no flow field, the point kept even on a blocked tile); a new jet stays on its pad. The AI test's first-attack limit is now 4800 ticks (seed 1 attacks at 3600 with the air building and the superweapon in its plan). Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 22 of 24 (2 skipped), playtests 9 of 10 (1 skipped); models 79 of 79. **The oracle row changed on purpose** (the merged rules; the watched match runs longer and USA wins):

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 0 | elimination | 29718 | 1625167083 |
| Oracle | 0 | elimination | 29718 | 1625167083 |

- After the merge: all oracle files regenerated (`write-raw-data`, `write-oracles`, `write-play-oracles`, `write-run-oracles`; `--check` reports "same"). `engine-match-hashes.jsonl` SHA-256 now starts with `6587090e92ae` (was `c693e6d3c58c`); `engine-hashes.jsonl` unchanged (`cda4701011d1`). Seed 1: 9274 ticks, 4112498973. Node tests 1064: 1061 pass, 0 fail, 3 skipped; check-assets and check-sim-purity OK. Port tests: json, unit, scenario, match (23 of 23) and play (288 of 288) pass; run 752 passed, 238 failed (the same stale checks as on `unity`); purity fails only on the "Math." already on `unity` (`Run/Hud.cs`, `Run/Overlay.cs`, `Run/Picker.cs`).
- AI against AI after the merge (16 pairings x 10 seeds, spike-crossing): all 160 by elimination; median 6.1 minutes (4.1 to 26.5). Wins outside the mirrors (60 per faction): USA 57, Soviet 27, Iraq 24, China 12: USA now dominates (it was 32 with slice 8 alone, 36 with slice 10 alone). Aircraft built / lost: USA 536 / 223, China 441 / 347, Soviet 325 / 197, Iraq 728 / 492.
- Pictures after the merge: `play/air-flight.png` (a helicopter banked over a China defence, jets in flight), `play/air-pads.png` (China's Drone Hangar, drones docked on its pad slots, during a base fight), `play/air-antiair.png` (USA Missile Teams firing at a China Strike Drone).

### Unit orders round, 2026-12-13 UTC (attack target, shift waypoints, hold, guard, patrol, force-fire, in the worktree of the order-set session)

- Branch `claude/order-set-d8f674`, after merging `unity` at 8156df8 (slice 8 aircraft, sound pass). New sim commands 9 to 14: attack, hold, guard, patrol, attackGround, waypoint (`src/sim/orders.ts`, `Rts.Sim.OrdersModule`). Their state is hashed only when set, so the AI-only oracles do not move. Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 30 of 32 (2 skipped), playtests 9 of 10 (1 skipped); models 79 of 79. **The oracle row is unchanged** (the AI gives none of the new orders):

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 0 | elimination | 29718 | 1625167083 |
| Oracle | 0 | elimination | 29718 | 1625167083 |

- Oracle files regenerated; `engine-*.jsonl`, `unit/cases.txt` and `trace/*` equal `unity`'s; the play files gain a "path" line per snapshot and the scripted person's new orders (tick 1800 on). `--check` reports "same". Node tests 1081: 1078 pass, 0 fail, 3 skipped; check-assets and check-sim-purity OK. Port tests: json, unit, scenario, match (23 of 23) and play (289 of 289) pass; run 752 passed, 238 failed and purity 3 "Math." failures: the same checks that fail on `unity`.
- Pictures: `play/orders-path.png` (three selected units with a move, two shift-queued moves and a queued attack: dotted lines and rings per step), `play/orders-attack-cursor.png` (the attack cursor on an enemy rifleman put in by the test; a right click then orders the attack of that one).
- **Round after merging `unity` at d046f6b** (the sim worker thread, pooled snapshots, the split HUD, play feel; merge a02cc5f). Snapshot.path takes a pooled buffer. Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 39 of 41 (2 skipped), playtests 10 of 12 (2 skipped), models 79 of 79; the order pictures again. **The oracle row is unchanged**: Unity and Oracle `0 | elimination | 29718 | 1625167083`. Oracle files regenerated, `--check` "same". Node tests 1081: 1078 pass, 0 fail, 3 skipped; check-assets and check-sim-purity OK. Port tests: json, unit, scenario, match (23 of 23) and play (289 of 289) pass; run 238 and purity 3 failures, exactly the failing checks of `unity` at d046f6b.
- **Sound rework round, after merging `unity` at 48fb78b** (camera zoom; merge 17d1d23). View and audio only: selection and order cues per sound class with rate limits and one cue per box, 58 new CC0/CC-BY clips (docs/audio/sound-shortlist.md). Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 49 of 51 (2 skipped, explicit), playtests 10 of 12 (2 skipped, explicit), models 79 of 79. **The oracle row is unchanged**: Unity and Oracle `0 | elimination | 29718 | 1625167083`. check-assets OK (218 ledger entries).

### Balance pass, 2026-12-13 UTC (milestone-1 slice 11, in the worktree of the balance-pass session)

- Branch `claude/balance-pass-f64bbb`, from c00d38d. Tool: `node tools/balance-matrix.mjs [seeds] [--from=N] [--pair=a,b] [--kills] [--superweapons=off] [--minutes=60]` (new; replaces `tools/air-stats.mjs` for this work): AI against AI on spike-crossing over the 16 pairings in worker threads; win % per non-mirror pairing (both orders), length median and quartiles, units trained and lost, and the credits each type destroyed (a load hook in the tool's own process reads the killer the sim names; the sim files are not changed). 320 matches take 40 s to 5 min. A match still running at 60 minutes counts as a draw. Reuse it for the slice 9 re-balance.
- **Diagnosis before tuning** (320 matches, seeds 1 to 20): USA won 107 of its 120 non-mirror matches. Ablations: superweapons off, USA 59 (the cause); no USA aircraft, USA 79; Missile Team ground only, USA 94; grace timer of 1 tick, identical results; Contracts 0%, USA 104. The USA computer player built no Glide Strike Silo in 160 sides: after the build order it builds its income buildings, then saves for the superweapon, and it never saved for 2 Oil Wells at 2,700 (0.3 per side), so the superweapon saving never started. The other three spent 4,500 on their superweapon around minute 4 and lost the fight that ended the match. Second: the Attack Helicopter destroyed the most credits of any type (11,300 per side). Matches were short because one attack of 8 to 14 units broke a base.

| Pairing (both orders, 40 matches) | Before | After, seeds 1 to 20 | After, seeds 21 to 40 | After, both (80) |
|---|---|---|---|---|
| China against USA | 18% | 48% | 53% | 50% |
| Soviet against USA | 8% | 55% | 58% | 56% |
| Iraq against USA | 8% | 53% (2 draws) | **30%** | 41% |
| China against Soviet | 20% | 38% | 38% | 38% |
| China against Iraq | 30% | 40% | 50% | 45% |
| Iraq against Soviet | 45% | 40% | 43% | 41% |
| Wins outside the mirrors, of 120: USA, China, Soviet, Iraq | 107, 27, 57, 49 | 56, 50, 71, 61 | 62, 56, 71, 49 | |
| Median length (quartiles; range) | 6.2 min (5.2 / 8.1; 3.9 to 26.5) | 12.8 min (9.9 / 19.0; 6.7 to 60) | 12.3 min (9.7 / 17.0; 6.6 to 60) | |

- Seeds 1 to 20 meet the 35 to 65% rule for every pairing. On seeds 21 to 40 Iraq against USA misses by 5 points; at 40 matches a pairing moves about 8 points from noise alone, and over the 80 matches it is 41%. The median length doubled but stays under the 20 to 25 minute target: one attack that breaks through still ends most matches. Longer matches need AI habits (rebuilding, defending with production, later first attacks), not numbers.
- **Changed numbers** (data only, `src/data/factions/*.ts`; reason after each):
  - Every structure of the four factions: max HP x 5, so a base outlasts one attack (the strongest length lever: x2 gave 8.5 min, x3 10.4, x4 11.7, x6 14.3 with USA ahead again and more draws). USA Headquarters 3,000 → 15,000, Fuel Cell Array 600 → 3,000, Training Ground 1,200 → 6,000, Vehicle Plant 1,800 → 9,000, Flight Line 1,600 → 8,000, Research Lab 1,400 → 7,000, Missile Battery 1,000 → 5,000, Oil Well 500 → 2,500, Glide Strike Silo 2,500 → 12,500; China Headquarters 3,200 → 16,000, Grid Station 1,000 → 5,000, Infantry Hall 1,100 → 5,500, Vehicle Works 1,800 → 9,000, Drone Hangar 1,200 → 6,000, Planning Bureau 1,400 → 7,000, Cannon Tower 1,200 → 6,000, Coal Mine 1,200 → 6,000, Swarm Launcher 2,500 → 12,500; Soviet Headquarters 3,800 → 19,000, Muster Hall 1,400 → 7,000, Tank Works 2,200 → 11,000, Rotor Pad 1,300 → 6,500, Engineering Bureau 1,800 → 9,000, Crypto Farm 1,200 → 6,000, Gun Emplacement 1,600 → 8,000, Siege Cannon 3,000 → 15,000; Iraq Headquarters 3,000 → 15,000, Forward Post 700 → 3,500, Infantry Camp 1,000 → 5,000, Motor Pool 1,600 → 8,000, Jet Apron 1,300 → 6,500, Staff College 1,300 → 6,500, Gun Post 1,000 → 5,000, Trade Bazaar 900 → 4,500, Reserve Depot 2,500 → 12,500.
  - Glide Strike Silo damage 1,400 → 7,000 and Siege Cannon shell 500 → 2,500: the same structures fall as before (a Headquarters survives the Glide strike). The Swarm Launcher hits units only: unchanged.
  - USA Oil Well cost 2,700 → 1,600 and pay 20 → 10 credits every 2 s (15 with Contracts): the computer player can now build its 2 Oil Wells and then its superweapon (the main cause above); the pay keeps the payback at 3.6 minutes like the other income buildings (at 15 the two wells out-earned every other faction).
  - USA Attack Helicopter HP 360 → 330, rocket 30 → 26; Strike Jet missile 160 → 130: they destroyed 1.9 and 2.8 times their cost.
  - China Ore Loader load 150 → 200 and HP 260 → 320; Line Tank cost 700 → 650 and HP 380 → 420; Rocket Trooper cost 220 → 200; AI army mix Rifle Trooper 4 → 3, Line Tank 4 → 5: China was last in every sample (its income was the lowest).
  - Iraq recovery refund 25% → 15%, Trade Bazaar bounty 15% → 10%, Ore Runner load 200 → 170: Iraq trained about 25% more credits per side than the others; the refund alone moved China against Iraq from 36% to 51% over 120 matches.
- **Bugs found and fixed** (rule code, with the developer's go through the CTO):
  - The computer player searched only the enemy start. With a last building out of sight of it (iraq against china, seed 6: an Infantry Camp at tile 6, 6), the winner sat at the unit cap for 2 hours. Now, once it sees the start holding nothing, the army goes on through waypoints 8 tiles apart on square rings around the start, nearest ring first, skipping those it sees now; a waypoint it cannot reach is given up after the attack stall time. The list turns with the far half of the map. `src/ai/brain.ts` and `Rts.Ai.BrainModule`; new test in `test/ai.test.ts` (it fails without the fix).
  - The Siege Cannon's seeded shell offsets did not turn with the far half of the map, so a lethal shell broke the half-turn symmetry test in Soviet mirrors (seeds 2 and 6) once those lasted long enough to fire. The offset now turns when the target is on the far half, as the bomb run already did. `src/sim/superweapons.ts` and `Rts.Sim.SuperweaponsModule`.
- **One known stall:** USA against Iraq, seed 6: both sides have spent the map, USA has no army left, and the Iraq computer player sends single soldiers into two Missile Batteries for the 2 hours of a match (defences at their first-guess HP do not change it). It needs an AI habit (gather before attacking again). `test/helpers/pairings.ts` names it in KNOWN_STALLS; any other stall fails.
- Tests: the stall limit of the pairing, symmetry and vision tests is 90 minutes (was 30; iraq against iraq, seed 4, ends after 70 minutes). Number pins updated with a comment in `test/` (structures, defences, harvesters, mechanisms, income, superweapons, air, HUD). `tools/port/run-oracles/runner.mjs` allows 20,000 frames (was 5,000) for the longer watched match.
- **The oracle row changed on purpose** (the new numbers; the watched match of seed 4 runs longer, USA still wins). Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 49 of 51 (2 skipped, explicit), playtests 10 of 12 (2 skipped, explicit), models 79 of 79, 34 pictures. Before: `0 | elimination | 29718 | 1625167083`. Now, both rows equal:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 0 | elimination | 48959 | 4218450281 |
| Oracle | 0 | elimination | 48959 | 4218450281 |

- Oracle files: `write-raw-data`, `write-oracles`, `write-play-oracles`, `write-run-oracles`; `--check` reports "same". `engine-match-hashes.jsonl` SHA-256 now starts with `5bf497712dab` (was `6587090e92ae`); `engine-hashes.jsonl` unchanged (`cda4701011d1`). Seed 1 of the match oracle: 31527 ticks, hash 2875057366 (was 9274, 4112498973). Pins updated with a comment: `tools/port/write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `RunRunnerTest.cs` (163 interval hashes, was 99), `RunAppTest.cs`, `RunFeedTest.cs` (two hand-made structure checks assumed 1,200 HP), `ShellTests.cs`, `docs/handoff.md`.
- Node tests 1082: 1079 pass, 0 fail, 3 skipped; check-assets OK (218 ledger entries); check-sim-purity OK. Port tests (local build with the editor's Roslyn and .NET 6 runtime): json, unit, scenario, match (23 of 23) and play (417 of 417) pass; run 752 passed, 238 failed and purity 3 "Math." failures: the same checks that fail at c00d38d. Not committed: `unity/ProjectSettings/EditorBuildSettings.asset`.

### AI habits, 2026-12-14 UTC (milestone-1 section 3.8, rules 10 to 13, in the worktree of the ai-habits session)

- Branch `claude/ai-habits-2f3839`, from f210c02. The computer player gets four habits: regroup before attacking, defend the base, rebuild, and a later, stronger first attack. Code: `src/ai/brain.ts`, tuning values in the new `src/ai/habits.ts` (one table for every faction); port `Rts.Ai.BrainModule` and the new `Rts.Ai.HabitsModule`. Tests: `test/ai-habits.test.ts`, one per habit; each fails with the brain of f210c02 (checked by swapping the old `brain.ts` in).
- **Regroup (rule 10).** An attack knows its members (entity index and serial). New units, and units back from defending, gather at the staging point and join the attack in groups of at least 6 (`regroupSize`) and at least as many as the enemy combat units it knows of. An army that stopped growing, or that is superior, attacks only with at least 6. This ends the known stall (usa against iraq, seed 6).
- **Defend (rule 11).** A threat is an enemy ground combat unit seen within 12 tiles of an own structure's edge, or within 6 tiles of an own harvester on the own half of the map. Without an attack the whole army answers, as before. During an attack, the members within 20 tiles of the threat turn back and every unit outside the attack goes to it; a raid of at least half the attack's size calls the whole attack back. Aircraft are no threat: an army sent after one it cannot hit waited under it for good.
- **Rebuild (rule 12).** Lost key structures come back in this order: headquarters, a power structure while power is short, production and tech structures of the build order, income buildings. The army keeps back their cost for 2 minutes at most (`rebuildSaveTicks`): a player whose income cannot pay soon starved its army for 20 minutes. Only the first superweapon is saved for: the USA computer player kept 4,500 back to rebuild a lost Glide Strike Silo again and again.
- **Later, stronger first attack (rule 13).** Not before minute 5 (`firstAttackTick`), with 12 to 18 units (was 8 to 14, at any time); the superiority rule waits for the first attack.
- **Endgame and other fixes found by the matrix.** Once the map is mined out, failed attacks no longer raise the attack size above 12, and 5 minutes later the army goes all in (any unit attacks, new units join at once). Army growth counts every own unit but the harvesters (rearming aircraft looked like growth, so an army with aircraft never counted as stalled). A broke player with an income building saves for its pick instead of buying only its cheapest unit (ground troops that cannot fight aircraft). Attacks aim first at structures that count for survival.
- **Changed numbers** (data, `src/data/factions/*.ts`; the habits push the fights later, where the balance pass's China buffs and Iraq and USA nerfs went too far; partial reverts): China Line Tank 420 → 400 HP, cost 650 → 700; China Ore Loader load 200 → 170; Iraq recovery refund 15% → 25%, Trade Bazaar bounty 10% → 15%, Ore Runner load 170 → 200; USA Attack Helicopter 330 → 360 HP, rocket 26 → 28; Soviet Assault Helicopter rocket 45 → 40.
- **Matrix** (`node tools/balance-matrix.mjs 20 --minutes=90`, and `--from=21`). Before: the balance pass (60-minute limit).

| Pairing (both orders, 40 matches) | Before, seeds 1 to 20 | Before, 21 to 40 | After, seeds 1 to 20 | After, 21 to 40 | After, both (80) |
|---|---|---|---|---|---|
| China against USA | 48% | 53% | 60% (1 draw) | **73%** (1 draw) | 66% |
| Soviet against USA | 55% | 58% | 45% | 53% | 49% |
| Iraq against USA | 53% (2 draws) | 30% | 50% | 43% (1 draw) | 46% |
| China against Soviet | 38% | 38% | **30%** | 40% | 35% |
| China against Iraq | 40% | 50% | 58% | 48% | 53% |
| Iraq against Soviet | 40% | 43% | 38% (1 draw) | 43% | 40% |
| Wins outside the mirrors, of 120: USA, China, Soviet, Iraq | 56, 50, 71, 61 | 62, 56, 71, 49 | 57, 59, 70, 52 | 51, 64, 68, 55 | |
| Median length (quartiles; range) | 12.8 min (9.9 / 19.0; 6.7 to 60) | 12.3 min (9.7 / 17.0; 6.6 to 60) | 18.4 min (14.4 / 25.9; 8.3 to 90) | 18.3 min (13.9 / 27.7; 8.5 to 90) | |

- Seeds 1 to 20: China against Soviet misses the 35 to 65% band by 5 points, accepted under the rule. Seeds 21 to 40: China against USA misses by 8; over the 80 matches it is 66% (a 1-point miss) and China against Soviet 35%. The median moved from 12.8 to 18.4 minutes, toward the 20 to 25 target; 48 of 320 matches end between 20 and 25 minutes, and 29 (seeds 1 to 20) and 38 (21 to 40) run past 40.
- **Known stalls (accepted by the CTO):** 7 of 640 matches still run at 90 minutes. Each is a mined-out endgame where both bases hold (structures at 5 times their first-guess HP, defences) and the only income is the capture-point trickle. Five AI-only endgame rules were tried (size caps, all in, mass up, spending rules); each only moved which seeds stall. Inside the pairing tests' seeds: usa against usa 6, usa against china 5, iraq against soviet 9, in `KNOWN_STALLS` (`test/helpers/pairings.ts`); outside them: usa against usa 13 and 36, usa against iraq 36, china against usa 40. Slice 9's player powers are the lever to break them; check them again after it merges. No sim or data lever was added here.
- Tests: the old pins of `test/ai.test.ts` follow rule 13 (first attack at tick 9000 for seeds 1 to 3; the hidden-building test has 7 tanks, as one scouts and a stalled army needs 6; the superiority test before the first attack is gone, rule 13's test checks the opposite); the vision test accepts the known stalls of a usa-against-usa match; number pins updated with a comment (match data, air, factions, income).
- **The oracle row changed on purpose** (the habits and the numbers; the watched match of seed 4 is shorter, USA still wins). Command: `node tools/unity/run.mjs`. Result: pass, every step; tests 49 of 51 (2 skipped, explicit), playtests 10 of 12 (2 skipped, explicit), models 79 of 79, 34 pictures. Before: `0 | elimination | 48959 | 4218450281`. Now, both rows equal:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 0 | elimination | 39395 | 1746421247 |
| Oracle | 0 | elimination | 39395 | 1746421247 |

- Oracle files: `write-raw-data`, `write-oracles`, `write-play-oracles`, `write-run-oracles`; `--check` reports "same". `engine-match-hashes.jsonl` SHA-256 now starts with `800290506529` (was `5bf497712dab`); `engine-hashes.jsonl` unchanged (`cda4701011d1`). Seed 1 of the match oracle: 16228 ticks, hash 3418881841 (was 31527, 2875057366). Pins updated with a comment: `tools/port/write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `RunRunnerTest.cs` (131 interval hashes, was 163), `RunAppTest.cs`, `ShellTests.cs`, `docs/handoff.md`.
- Node tests 1085: 1082 pass, 0 fail, 3 skipped. Port tests (local build with the .NET 8 SDK that ships with the 6000.6 editor, offline): json, unit, scenario, match (23 of 23) and play (353 of 353) pass; run 752 passed, 238 failed and purity 3 "Math." failures (`Run/Hud.cs`, `Overlay.cs`, `Picker.cs`): the same counts as at f210c02. check-assets OK (218 ledger entries); check-sim-purity OK (src/sim and src/ai). Not committed: `unity/ProjectSettings/EditorBuildSettings.asset`.

### Slice 9 round, 2026-12-14 UTC (player rank and rank powers, in the worktree of the slice 9 session)

- Branch `claude/slice-9-powers-361566`, from `unity` at f210c02; the Unity layer from the leaf session's branch `claude/slice-9-power-hud-d3cac3` (ad4acbc, merged at 9921fcb); `unity` merged in at f0e0648 (bffc606: the AI habits), then the powers re-tuned on the merged code. Command: `node tools/unity/run.mjs` (then `--steps open,playtests` after a fix to the power picture test). Result: pass, every step; tests 49 of 51 (2 skipped, explicit), playtests 10 of 12 (2 skipped, explicit), models 81 of 81, 36 pictures. Not committed: `unity/ProjectSettings/EditorBuildSettings.asset`.
- **The rules** (`docs/design/milestone-1.md`, section 3.4; `src/sim/powers.ts`, `Rts.Sim.PowersModule`): merit (the cost of every enemy entity the player's forces destroy; nothing for one under construction; a strike's kills count for its caster); ranks 2, 3 and 4 at 2,000, 6,000 and 12,000 merit, one command point each; a point buys a power of the player's faction, ready at once; player cooldowns; new commands `buyPower` (hash code 15) and `cast` (16). Ten kinds of power in data: credits, strike, boost (speed, reach, production, harvest, raid, survey), spawn, scout, air cover, jam, promote, smoke, heal. The targeting rule: an aimed power needs a tile the player sees now or a remembered enemy structure (tiles, so it holds on both halves of the map). Smoke hides its tiles from the caster's enemies in vision and blocks targeting from outside; a jammed entity aims but does not fire; summoned aircraft (the Survey Kite, the Cover Drone: two new helicopter types that no structure trains) leave without giving anything. The powers' state is hashed only in a world with powers.
- **Names**: the clash check renamed four first-guess names (Precision Strike, Overwatch, Forced March: StarCraft II, Dawn of War III, Total War: Warhammer; Recon Drone is close to a Generals drone power) to Marked Strike, Sentry Posture, Road March and Survey Kite.
- **The computer player** (`src/ai/powers.ts`, `Rts.Ai.PowersModule`, one hook in the brain): buys its faction's order as points come and casts what is ready and worth it. Aimed powers search a grid of 3-tile cells over the enemies it knows (units seen now, structures seen or remembered); the cells are laid from the near corner on the near half and from the far corner on the far half (half-turn symmetry), and a candidate is kept only when `castRefusal` passes. `test/powers-ai.test.ts` checks every aimed cast against the player's own vision in four matches.
- **Balance** (`node tools/balance-matrix.mjs`, after merging the AI habits; the merged base is the "After" columns of the AI habits entry):

| Pairing (both orders, 40 matches) | Base, seeds 1 to 20 | Base, 21 to 40 | Slice 9, seeds 1 to 20 | Slice 9, 21 to 40 | Slice 9, both (80) |
|---|---|---|---|---|---|
| China against USA | 60% | 73% | 48% (2 draws) | **73%** (1 draw) | 60% |
| Soviet against USA | 45% | 53% | 38% (1 draw) | 45% (2 draws) | 41% |
| Iraq against USA | 50% | 43% | 45% | 35% (2 draws) | 40% |
| China against Soviet | 30% | 40% | **28%** (2 draws) | 43% | 35% |
| China against Iraq | 58% | 48% | 60% | 60% | 60% |
| Iraq against Soviet | 38% | 43% | 50% | 48% | 49% |
| Wins outside the mirrors, of 120: USA, China, Soviet, Iraq | 57, 59, 70, 52 | 51, 64, 68, 55 | 65, 54, 62, 54 | 54, 70, 62, 49 | |
| Median length (quartiles; range) | 18.4 min | 18.3 min | 18.1 min (14.5 / 25.6; 8.2 to 60) | 17.7 min (13.9 / 24.5; 8.4 to 60) | |

- Two pairings miss 35 to 65% by more than 5 points, each where the merged base already missed: China against USA on seeds 21 to 40 (73%, the base 73%; with China's powers off it is 70%, with USA's off 83%) and China against Soviet on seeds 1 to 20 (28%, the base 30%). Over the 80 matches every pairing is between 35% and 60%.
- **Changed power numbers** (data only): Supply Contract +1,500 every 210 s to +600 every 300 s; Marked Strike 600 every 200 s to 450 every 300 s; Sentry Posture 20 s to 15 s; Rush Order double to 1.5 times; Signal Jam 8 tiles for 12 s every 230 s to 6 tiles for 8 s every 300 s; Air Cover 4 drones for 30 s every 330 s to 2 for 20 s every 420 s; Road March +40% to +10%; Smoke Screen 6 tiles for 20 s every 230 s to 4 tiles for 12 s every 300 s; Armoured Reserve 2 tanks every 330 s to 1 every 480 s; Raid Doctrine rank 4, +40% for 25 s every 300 s to rank 2, +100% for 30 s every 150 s; Field Workshop rank 3, 50% within 5 tiles every 220 s to 100% within 6 tiles every 120 s; Double Shift rank 2, double speed for 45 s to rank 4, triple for 60 s. Ablations showed which power moved which pairing (for example Air Cover was worth 40 points of China against Iraq). The USA computer player buys the Survey Kite, not Supply Contract, first: an early Supply Contract cost Iraq 12 points against USA.
- **Stalls**: the seven mined-out endgames the AI habits left (usa against usa, seeds 6, 13 and 36; usa against china, 5; iraq against soviet, 9; usa against iraq, 36; china against usa, 40) end by elimination now. One new one of the same kind: china against usa, seed 9 (both sides broke from minute 80, both bases held by defences): `KNOWN_STALLS`. Before the merge a different stall showed (iraq against soviet, seed 1: an Iraq Scout Helicopter over a Soviet army without anti-air kept it defending); it ends with the AI habits.
- **The oracle row changed on purpose** (rank powers; the watched match of seed 4 is shorter now and China wins). Before: `0 | elimination | 39395 | 1746421247`. Now, both rows equal:

| | Winner | Reason | Ticks | Final hash |
|---|---|---|---|---|
| Unity | 1 | elimination | 18467 | 1939320688 |
| Oracle | 1 | elimination | 18467 | 1939320688 |

- Oracle files: `write-raw-data`, `write-oracles`, `write-play-oracles` (snapshots have ranks, powers, boosts and zones lines; the HUD sample has rank, powers and markers lines), `write-run-oracles`; `--check` reports "same". The match oracle and its twins (`bench/engine-match-hashes.mjs`, `tools/port/dump-state.mjs`, `MatchTest.cs`, `OracleTests.cs`) now run up to 108,000 ticks (was 54,000): before the merge the watched match of seed 4 ran 92,980 ticks. `engine-match-hashes.jsonl` SHA-256 now starts with `fc278a706561` (was `800290506529`); `engine-hashes.jsonl` unchanged (`cda4701011d1`). Seed 1: 77693 ticks, hash 2210768952. Pins updated with a comment: `write-oracles.mjs`, `tools/unity/test/e2e.mjs`, `RunRunnerTest.cs` (61 interval hashes), `RunAppTest.cs`, `ShellTests.cs`, `docs/handoff.md`.
- Node tests 1109: after the fixes the three failures of the full run pass (the snapshot buffer count, 36; the new stall; the AI habits' rule 10 sample moved from seed 6, whose iraq-first match now ends after one wave of 54 units, to seed 1). check-sim-purity OK (35 files in src/sim, 8 in src/ai); check-assets OK (218 ledger entries). Port tests (local build with the editor's Roslyn and .NET 6 runtime): json, unit (4255), scenario, match (23 of 23: every parity match equals the oracle) and play (214) pass; run 752 passed, 238 failed and purity 3 "Math." failures: the same checks that fail on `unity`.
- **Unity layer** (leaf session): `Run/HudPowers.cs` (rank panel under the top bar: rank of 4, merit bar to the next rank, unspent points; a strip of running boosts; four power buttons with state, cooldown sweep, tooltip and F5 to F8), `Run/PowerMarks.cs` (the power mode's circle at the pointer and the public markers: a strike's countdown rings, jam, smoke and heal areas), `Game/PowerViews.cs` (blast and shell impacts, jam sparks, smoke cloud, heal pulses and motes, arrival flashes), cursor and mode hint, the notice "Target a point you see or a remembered enemy structure". `units.json`: the Survey Kite uses the China Spotter Drone model (there is no USA drone model), the Cover Drone the China Strike Drone model. Controls: F5 to F8 in `docs/unity/README.md`.
- Pictures (the scripted match after its script; the test gives the person rank 3, buys Supply Contract and Marked Strike and uses the first): `play/powers-rank-panel.png` (rank 3 of 4, Supply Contract cooling down, Marked Strike ready), `play/powers-targeting.png` (Marked Strike's circle and cursor over an enemy tank put in by the test), `play/powers-effect.png` (the strike landing). The first round failed only this test: it aimed the Survey Kite, which leaves no marker; it now picks a power that does.
- Known, not from this slice: the Glide Strike Silo card still says "1,400 Blast" (the balance pass made it 7,000).
