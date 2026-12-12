# China Coal Mine, made by Codex (GPT-6.3 Astra) in Blender

From the brief `docs/art/briefs/china-coal-mine.md` (shared rules in `docs/art/briefs/china-buildings-plan.md`). One of the
China buildings made in the style of the China Headquarters (`docs/art/codex-china-hq/`).

## How it was made

- Codex CLI (the copy inside the ChatGPT app) on `gpt-6.3-astra`, reasoning effort `xhigh`, from an empty folder outside
  git that also held the HQ script and preview as a style reference:
  `codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" -s workspace-write -C coal-mine --skip-git-repo-check --json - < docs/art/briefs/china-coal-mine.md`
- One run, finished with its own checks passing. No hand fix.
- `codex/build.py` uses only `bpy`, `mathutils` and the Python standard library; its one `subprocess` call starts
  Blender again on the same script to check the export; it writes only in its own folder. Read before use.
- `codex/NOTES.md` is Codex's report, with the pivots of the moving parts. Rebuild: `blender -b --factory-startup --python build.py`.

## Result (`node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 8,000–16,000 | 15,499 (Scaffold and Rubble included) |
| Footprint | exactly 3 × 3 | 3.000 × 3.000 |
| Height | see brief | 2.364 |
| Front | glTF +Z | as the HQ |
| Nodes | root, Hall, moving parts, Scaffold, Rubble | Conveyor, Hall, Hall_Headframe, Hall_Loading, Hall_Trestle, Hall_Winding, Rubble, Scaffold, Wheel_1, Wheel_2, Wheels, ChinaCoalMine |
| Materials | ≤ 6, one `TeamColor` 8–12 % of the top | Dark, Concrete, Paint, Steel, Roof, TeamColor; TeamColor 9.12 % (Codex's ray count) |
| Texture | one 2048 JPEG in a `bufferView`, no `uri` | one JPEG (1057 kB), no `uri` |
| File | under 5 MB | 2.21 MB |

`Scaffold` and `Rubble` are exported visible: the game must hide them for the finished building.

## Pictures

- `views/`: front three-quarter, side, top and the 50° game view, at 3 tiles (`Scaffold` and `Rubble` left out).
- `side-by-side/`: the China HQ (4 tiles) next to this building (3 tiles).
- `codex/preview.png`, `codex/preview-states.png`: Codex's own renders (states: `Scaffold` left, `Rubble` right).

## Verdict

It reads as a working coal mine: a braced steel lattice headframe with two spoked sheave wheels on top (the tallest part) and hoist ropes to a corrugated winding house with a repeating roof and a short stack, a conveyor full of coal running down to a hopper on legs, a black coal heap, mine carts on a rail spur, timber stacks, drums, and coal dust darkening the ground. Weak point: the coal heap is faceted at close range; at game distance it reads as a heap.

## In the game

`models.json` has the entry `china-coal-mine-codex` with `lengthTiles` 3; no structure uses it yet (`units.json` is not changed).
