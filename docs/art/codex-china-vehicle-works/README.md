# China Vehicle Works, made by Codex (GPT-6.3 Astra) in Blender

From the brief `docs/art/briefs/china-vehicle-works.md` (shared rules in `docs/art/briefs/china-buildings-plan.md`). One of the
China buildings made in the style of the China Headquarters (`docs/art/codex-china-hq/`).

## How it was made

- Codex CLI (the copy inside the ChatGPT app) on `gpt-6.3-astra`, reasoning effort `xhigh`, from an empty folder outside
  git that also held the HQ script and preview as a style reference:
  `codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" -s workspace-write -C vehicle-works --skip-git-repo-check --json - < docs/art/briefs/china-vehicle-works.md`
- One run, finished with its own checks passing. No hand fix.
- `codex/build.py` uses only `bpy`, `mathutils` and the Python standard library; its one `subprocess` call starts
  Blender again on the same script to check the export; it writes only in its own folder. Read before use.
- `codex/NOTES.md` is Codex's report, with the pivots of the moving parts. Rebuild: `blender -b --factory-startup --python build.py`.

## Result (`node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 8,000–16,000 | 15,946 (Scaffold and Rubble included) |
| Footprint | exactly 3 × 3 | 3.000 × 3.000 |
| Height | see brief | 2.072 |
| Front | glTF +Z | as the HQ |
| Nodes | root, Hall, moving parts, Scaffold, Rubble | Conveyor, Crane, Door, Hall, Hall_Apron, Hall_Feed, Hall_Roof, Hall_Services, Rubble, Scaffold, ChinaVehicleWorks |
| Materials | ≤ 6, one `TeamColor` 8–12 % of the top | Dark, Steel, TeamColor, Paint, Concrete, Roof; TeamColor 9.14 % (Codex's ray count) |
| Texture | one 2048 JPEG in a `bufferView`, no `uri` | one JPEG (962 kB), no `uri` |
| File | under 5 MB | 2.07 MB |

`Scaffold` and `Rubble` are exported visible: the game must hide them for the finished building.

## Pictures

- `views/`: front three-quarter, side, top and the 50° game view, at 3 tiles (`Scaffold` and `Rubble` left out).
- `side-by-side/`: the China HQ (4 tiles) next to this building (3 tiles).
- `codex/preview.png`, `codex/preview-states.png`: Codex's own renders (states: `Scaffold` left, `Rubble` right).

## Verdict

It reads as a tank factory: a tall corrugated hall with two identical gabled roof bays, a big sliding door at the front, a portal gantry crane on ground rails spanning the stained apron (high enough for vehicles to pass under), an inclined conveyor carrying hull plates into the side wall, and a rusty chimney at a back corner. Roof fans, a stair to the roof, parts racks and drums. It is lower than the HQ and plainly of the same family. Weak point: the gantry hides part of the door from the front view.

## In the game

`models.json` has the entry `china-vehicle-works-codex` with `lengthTiles` 3; no structure uses it yet (`units.json` is not changed).
