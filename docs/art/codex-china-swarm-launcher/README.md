# China Swarm Launcher, made by Codex (GPT-6.3 Astra) in Blender

From the brief `docs/art/briefs/china-swarm-launcher.md` (shared rules in `docs/art/briefs/china-buildings-plan.md`). One of the
China buildings made in the style of the China Headquarters (`docs/art/codex-china-hq/`).

## How it was made

- Codex CLI (the copy inside the ChatGPT app) on `gpt-6.3-astra`, reasoning effort `xhigh`, from an empty folder outside
  git that also held the HQ script and preview as a style reference:
  `codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" -s workspace-write -C swarm-launcher --skip-git-repo-check --json - < docs/art/briefs/china-swarm-launcher.md`
- One run, finished with its own checks passing. No hand fix.
- `codex/build.py` uses only `bpy`, `mathutils` and the Python standard library; its one `subprocess` call starts
  Blender again on the same script to check the export; it writes only in its own folder. Read before use.
- `codex/NOTES.md` is Codex's report, with the pivots of the moving parts. Rebuild: `blender -b --factory-startup --python build.py`.

## Result (`node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 12,000–20,000 | 19,932 (Scaffold and Rubble included) |
| Footprint | exactly 4 × 4 | 4.000 × 4.000 |
| Height | see brief | 2.380 |
| Front | glTF +Z | as the HQ |
| Nodes | root, Hall, moving parts, Scaffold, Rubble | Crane, Hall, Hatches, Rubble, Scaffold, ChinaSwarmLauncher |
| Materials | ≤ 6, one `TeamColor` 8–12 % of the top | Steel, TeamColor, Dark, Paint, Concrete, Roof; TeamColor 9.7 % (Codex's ray count) |
| Texture | one 2048 JPEG in a `bufferView`, no `uri` | one JPEG (1053 kB), no `uri` |
| File | under 5 MB | 2.45 MB |

`Scaffold` and `Rubble` are exported visible: the game must hide them for the finished building.

## Pictures

- `views/`: front three-quarter, side, top and the 50° game view, at 4 tiles (`Scaffold` and `Rubble` left out).
- `side-by-side/`: the China HQ (4 tiles) next to this building (4 tiles).
- `codex/preview.png`, `codex/preview-states.png`: Codex's own renders (states: `Scaffold` left, `Rubble` right).

## Verdict

It reads as the superweapon: a concrete launch deck with blast walls, a large armoured launcher block topped by a 6 × 6 grid of identical square hatches, a heavy reload gantry crane over it, open reload racks with rows of small munition tubes, a cart of folded-wing munitions, a corrugated control shed with a three-bay repeating roof, a radar array on a lattice mast and a transformer. The hatch grid and the tube racks carry the swarm idea. Weak point: from the 50° view its silhouette is bold but blocky; the gantry and radar give it its height (2.38).

## In the game

`models.json` has the entry `china-swarm-launcher-codex` with `lengthTiles` 4; no structure uses it yet (`units.json` is not changed).
