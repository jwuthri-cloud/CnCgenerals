# China Infantry Hall, made by Codex (GPT-6.3 Astra) in Blender

From the brief `docs/art/briefs/china-infantry-hall.md` (shared rules in `docs/art/briefs/china-buildings-plan.md`). One of the
China buildings made in the style of the China Headquarters (`docs/art/codex-china-hq/`).

## How it was made

- Codex CLI (the copy inside the ChatGPT app) on `gpt-6.3-astra`, reasoning effort `xhigh`, from an empty folder outside
  git that also held the HQ script and preview as a style reference:
  `codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" -s workspace-write -C infantry-hall --skip-git-repo-check --json - < docs/art/briefs/china-infantry-hall.md`
- One run, finished with its own checks passing. No hand fix.
- `codex/build.py` uses only `bpy`, `mathutils` and the Python standard library; its one `subprocess` call starts
  Blender again on the same script to check the export; it writes only in its own folder. Read before use.
- `codex/NOTES.md` is Codex's report, with the pivots of the moving parts. Rebuild: `blender -b --factory-startup --python build.py`.

## Result (`node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 8,000–16,000 | 14,698 (Scaffold and Rubble included) |
| Footprint | exactly 3 × 3 | 3.000 × 3.000 |
| Height | see brief | 1.737 |
| Front | glTF +Z | as the HQ |
| Nodes | root, Hall, moving parts, Scaffold, Rubble | Door, Hall, Hall_Cistern, Hall_Gallery, Hall_Gantry, Hall_Roof, Hall_Yard, Rubble, Scaffold, ChinaInfantryHall |
| Materials | ≤ 6, one `TeamColor` 8–12 % of the top | Steel, Paint, Concrete, Glass, Roof, TeamColor; TeamColor 10.10 % (Codex's ray count) |
| Texture | one 2048 JPEG in a `bufferView`, no `uri` | one JPEG (969 kB), no `uri` |
| File | under 5 MB | 2.03 MB |

`Scaffold` and `Rubble` are exported visible: the game must hide them for the finished building.

## Pictures

- `views/`: front three-quarter, side, top and the 50° game view, at 3 tiles (`Scaffold` and `Rubble` left out).
- `side-by-side/`: the China HQ (4 tiles) next to this building (3 tiles).
- `codex/preview.png`, `codex/preview-states.png`: Codex's own renders (states: `Scaffold` left, `Rubble` right).

## Verdict

It reads as a China barracks: a long corrugated shed with four identical sawtooth roof teeth and dark clerestory glass, a covered gallery along its front reached by an outside stair, a drill yard with plain lane lines, a sandbagged front wall with a sliding mesh personnel gate in the middle, and a braced portal gantry with a hoist over a supply stack at the front-left corner (the tallest part). Water tank, roof ventilators, benches and drums. No text or emblem. Weak points: the gate is small at game distance, and the roofs are still a little light in the neutral review light.

## In the game

`models.json` has the entry `china-infantry-hall-codex` with `lengthTiles` 3; no structure uses it yet (`units.json` is not changed).
