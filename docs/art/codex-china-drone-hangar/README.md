# China Drone Hangar, made by Codex (GPT-6.3 Astra) in Blender

From the brief `docs/art/briefs/china-drone-hangar.md` (shared rules in `docs/art/briefs/china-buildings-plan.md`). One of the
China buildings made in the style of the China Headquarters (`docs/art/codex-china-hq/`).

## How it was made

- Codex CLI (the copy inside the ChatGPT app) on `gpt-6.3-astra`, reasoning effort `xhigh`, from an empty folder outside
  git that also held the HQ script and preview as a style reference:
  `codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" -s workspace-write -C drone-hangar --skip-git-repo-check --json - < docs/art/briefs/china-drone-hangar.md`
- One run, finished with its own checks passing. No hand fix.
- `codex/build.py` uses only `bpy`, `mathutils` and the Python standard library; its one `subprocess` call starts
  Blender again on the same script to check the export; it writes only in its own folder. Read before use.
- `codex/NOTES.md` is Codex's report, with the pivots of the moving parts. Rebuild: `blender -b --factory-startup --python build.py`.

## Result (`node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 8,000–16,000 | 15,587 (Scaffold and Rubble included) |
| Footprint | exactly 3 × 3 | 3.000 × 3.000 |
| Height | see brief | 1.792 |
| Front | glTF +Z | as the HQ |
| Nodes | root, Hall, moving parts, Scaffold, Rubble | Crane, Hall, Hall_Apron, Hall_Roof, Hall_Service, Pad1, Pad2, Pad3, Pad4, Pad5, Rubble, Scaffold, ChinaDroneHangar |
| Materials | ≤ 6, one `TeamColor` 8–12 % of the top | Steel, Paint, TeamColor, Concrete, Glass, Roof; TeamColor 9.0 % (Codex's ray count) |
| Texture | one 2048 JPEG in a `bufferView`, no `uri` | one JPEG (976 kB), no `uri` |
| File | under 5 MB | 2.08 MB |

`Scaffold` and `Rubble` are exported visible: the game must hide them for the finished building.

## Pictures

- `views/`: front three-quarter, side, top and the 50° game view, at 3 tiles (`Scaffold` and `Rubble` left out).
- `side-by-side/`: the China HQ (4 tiles) next to this building (3 tiles).
- `codex/preview.png`, `codex/preview-states.png`: Codex's own renders (states: `Scaffold` left, `Rubble` right).

## Verdict

It reads as a China drone base: a long corrugated hangar with four identical arched roof bays, skylight strips between them and a roll-up door, five inclined launch cradles in a row on the front apron, each with a blast deflector, and a portal gantry crane on ground rails that travels along the row (the tallest part). A control cabin, roof fans, drums and crates. The empties Pad1 to Pad5 sit on the cradles at ground height, Pad1 on the left seen from the front. Weak point: the cradles are empty until the game puts drones on them, so the apron looks plain.

## In the game

`models.json` has the entry `china-drone-hangar-codex` with `lengthTiles` 3; no structure uses it yet (`units.json` is not changed).
