# China Grid Station, made by Codex (GPT-6.3 Astra) in Blender

From the brief `docs/art/briefs/china-grid-station.md` (shared rules in `docs/art/briefs/china-buildings-plan.md`). One of the
China buildings made in the style of the China Headquarters (`docs/art/codex-china-hq/`).

## How it was made

- Codex CLI (the copy inside the ChatGPT app) on `gpt-6.3-astra`, reasoning effort `xhigh`, from an empty folder outside
  git that also held the HQ script and preview as a style reference:
  `codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" -s workspace-write -C grid-station --skip-git-repo-check --json - < docs/art/briefs/china-grid-station.md`
- One run, finished with its own checks passing. No hand fix.
- `codex/build.py` uses only `bpy`, `mathutils` and the Python standard library; its one `subprocess` call starts
  Blender again on the same script to check the export; it writes only in its own folder. Read before use.
- `codex/NOTES.md` is Codex's report, with the pivots of the moving parts. Rebuild: `blender -b --factory-startup --python build.py`.

## Result (`node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 8,000–16,000 | 15,940 (Scaffold and Rubble included) |
| Footprint | exactly 3 × 3 | 3.000 × 3.000 |
| Height | see brief | 2.154 |
| Front | glTF +Z | as the HQ |
| Nodes | root, Hall, moving parts, Scaffold, Rubble | Fan_1, Fan_2, Fan_3, Fan_4, Fan_5, Fans, Hall, Hall_Cooler, Hall_Gantries, Hall_Lines, Hall_Pylons, Hall_SwitchHouse, Hall_Transformers, Rubble, Scaffold, ChinaGridStation |
| Materials | ≤ 6, one `TeamColor` 8–12 % of the top | Steel, Concrete, Paint, Dark, TeamColor, Roof; TeamColor 10.53 % (Codex's ray count) |
| Texture | one 2048 JPEG in a `bufferView`, no `uri` | one JPEG (1075 kB), no `uri` |
| File | under 5 MB | 2.22 MB |

`Scaffold` and `Rubble` are exported visible: the game must hide them for the finished building.

## Pictures

- `views/`: front three-quarter, side, top and the 50° game view, at 3 tiles (`Scaffold` and `Rubble` left out).
- `side-by-side/`: the China HQ (4 tiles) next to this building (3 tiles).
- `codex/preview.png`, `codex/preview-states.png`: Codex's own renders (states: `Scaffold` left, `Rubble` right).

## Verdict

It reads as a big high-voltage substation: two heavy transformers with radiators and bushing rows, three identical lattice portal gantries with busbars and insulators, a bank of five identical cooling fans along one side, two lattice pylons at opposite corners with sagging cables, and a small switch house with a two-bay repeating roof, inside a fenced yard. The repeating gantries and fans carry the China tell. Weak point: the cables are thin and may shimmer at game distance.

## In the game

`models.json` has the entry `china-grid-station-codex` with `lengthTiles` 3; no structure uses it yet (`units.json` is not changed).
