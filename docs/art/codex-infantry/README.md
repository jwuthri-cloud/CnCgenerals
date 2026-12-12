# Basic infantry of the four armies, made by Codex (GPT-6.2 Astra) in Blender

Date: 2026-12-11. Four animated soldiers, one per army, from the briefs `docs/art/briefs/{usa,china,soviet,iraq}-infantry.md`.
The main goal: a player tells the army apart at the RTS camera (50° down, a soldier 30 to 60 pixels tall), first by
silhouette, then by colour, even with the army colour on.

## What the game needs (read before the briefs)

- `units.json` has one rifle soldier type, `infantry_rifle` (it drew `soldier-slagperch`, 1.3 tiles high).
- The Unity build plays three looping clips, `idle`, `walk` and `fire`, with one legacy Animation component
  (`ModelPipeline.cs`, `EntityViews.cs`); the clips must animate from one node. The size is measured in the first
  frame of `idle`; `heightTiles` scales the model. The front is glTF +Z with `yawDegrees` 0.
- So each soldier is a skinned mesh on a 17-bone armature `Rig` under the root `Soldier`, with the three clips:
  `idle` 48 frames (2 s), `walk` 24 frames (1 s, in place), `fire` 12 frames (0.5 s), 24 fps, all seamless loops.

## How they were made

Four Codex runs in parallel, the same command as the tanks (Codex CLI 0.176.0-alpha.10 from the ChatGPT app,
reasoning effort xhigh, an empty folder outside git, one reference picture of the game):

```
codex exec --ignore-user-config -m gpt-6.2-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
  -s workspace-write -C run1 --skip-git-repo-check --json -i ref-game.jpg - < docs/art/briefs/usa-infantry.md
```

All four finished in one run each, about 20–24 minutes of wall time together. A review of the first line-up
(`line-up/v1/`) found the USA and Iraq soldiers too close (both tan, same height and outline), so the Iraq brief was
changed (dark beret, wide scarf over both shoulders, warm brown-and-sand pattern, leaner, no pack) and a second Iraq
run (`run2`, 2.11 M input tokens, 28.2 k output, about 14 minutes) revised its own first script with the first
line-up attached. The files in `iraq/` are from that run. Each script (`<army>/build_soldier.py`)
uses only `bpy`, `mathutils` and the Python standard library and writes only in its own folder; three of them
patch the GLB bytes after export, and two start Blender again on the same script to check the export.

| Army | Tokens in (cached) | Tokens out |
|---|---|---|
| USA | 3.89 M (3.81 M) | 49.0 k |
| China | 4.50 M (4.45 M) | 49.4 k |
| Soviet | 3.68 M (3.63 M) | 47.3 k |
| Iraq | 2.78 M (2.74 M) | 38.3 k |

## Result (re-imported in a fresh Blender 5.3.1, first frame of `idle`)

| Model id | Unit | Triangles | Height (tiles) | Width × depth (tiles) | GLB | Team colour on |
|---|---|---|---|---|---|---|
| `usa-infantry-codex` | Rifleman | 5,904 | 1.30 | 0.45 × 0.62 | 0.71 MB | helmet cover, plate-carrier shoulder panels |
| `china-infantry-codex` | Rifle Trooper | 5,906 | 1.24 | 0.39 × 0.64 | 0.57 MB | armbands, helmet band |
| `soviet-infantry-codex` | Motor Rifleman | 5,940 | 1.36 | 0.60 × 1.02 | 0.64 MB | shoulder armour plates, helmet band |
| `iraq-infantry-codex` | Patrol Soldier | 5,780 | 1.26 | 0.39 × 0.61 | 0.86 MB | the wide scarf over the shoulders |

All four: front glTF +Z (the rifle muzzle leads in `fire`, at shoulder height), feet at height 0, materials
`Uniform`, `Gear`, `Skin`, `Dark`, `TeamColor` on one 1024² JPEG atlas, clips `idle` / `walk` / `fire` whose
last frame equals the first. `tools/art/inspect-glb.mjs` reports 0 triangles for them: the browser reader's
`flattenStatic` skips skinned meshes. The browser build does not draw them; only the Unity build does.

`infantry_rifle` now uses `usa-infantry-codex` (as `vehicle_tank` uses the USA tank). The other three are in
`models.json` with no unit yet, as there are no per-army unit types.

## Pictures

- `line-up/v1/`: the first line-up, with the first Iraq soldier (tan, boonie hat).
- `line-up/`: the four side by side (left to right in `rts50.png`: Iraq, Soviet, China, USA), from
  `tools/art/render_views.py` (front34, side, top, rts50).
- `line-up/rts-zoom.png`: the four at the RTS angle, about twice game size; the back row has the neutral grey
  `TeamColor`, the front row a red army colour tinted as `UnitVisual.SetTeamColor` does.
- `line-up/rts-game-size.png`: the same at game size (about 40 pixels per tile).
  Both from `tools/art/render_lineup_rts.py`.
- `<army>/preview.png`: Codex's own preview, with a small copy at about 60 pixels.

## Verdict

They read apart at game size, also with the army colour on: the USA soldier by the pale high-cut helmet and the
coyote kit, the China soldier by the slim grey-green figure and the short bullpup, the Soviet soldier by the bulk,
the big helmet, the pack and the shoulder plates, the Iraq soldier by the dark beret, the wide pale scarf over the
shoulders and the warm brown camouflage. The Iraq soldier is a regular soldier in uniform with an uncovered face; no markings on any of them.

Weak points:
- With the army colour on, the USA helmet and the Iraq scarf both take it; the dark beret and the brown body still
  set the Iraq soldier apart.
- China's helmet band is thin; its army colour reads mainly from the armbands.
- The clips are not checked in a match yet (the Unity round checks the import, not the look of the animation).
