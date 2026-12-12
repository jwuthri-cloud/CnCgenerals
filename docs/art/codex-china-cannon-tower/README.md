# China Cannon Tower, made by Codex (GPT-6.3 Astra) in Blender

From the brief `docs/art/briefs/china-cannon-tower.md` (shared rules in `docs/art/briefs/china-buildings-plan.md`). One of the
China buildings made in the style of the China Headquarters (`docs/art/codex-china-hq/`).

## How it was made

- Codex CLI (the copy inside the ChatGPT app) on `gpt-6.3-astra`, reasoning effort `xhigh`, from an empty folder outside
  git that also held the HQ script and preview as a style reference:
  `codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" -s workspace-write -C cannon-tower --skip-git-repo-check --json - < docs/art/briefs/china-cannon-tower.md`
- One run, finished with its own checks passing. No hand fix.
- `codex/build.py` uses only `bpy`, `mathutils` and the Python standard library; its one `subprocess` call starts
  Blender again on the same script to check the export; it writes only in its own folder. Read before use.
- `codex/NOTES.md` is Codex's report, with the pivots of the moving parts. Rebuild: `blender -b --factory-startup --python build.py`.

## Result (`node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 6,000–12,000 | 11,754 (Scaffold and Rubble included) |
| Footprint | exactly 2 × 2 | 2.000 × 2.000 |
| Height | see brief | 1.496 |
| Front | glTF +Z | as the HQ |
| Nodes | root, Hall, moving parts, Scaffold, Rubble | Hall, Rubble, Scaffold, Gun, Turret, ChinaCannonTower |
| Materials | ≤ 6, one `TeamColor` 8–12 % of the top | Concrete, Steel, Paint, Dark, TeamColor, Roof; TeamColor 10.12 % (Codex's ray count) |
| Texture | one 2048 JPEG in a `bufferView`, no `uri` | one JPEG (952 kB), no `uri` |
| File | under 5 MB | 1.79 MB |

`Scaffold` and `Rubble` are exported visible: the game must hide them for the finished building.

## Pictures

- `views/`: front three-quarter, side, top and the 50° game view, at 2 tiles (`Scaffold` and `Rubble` left out).
- `side-by-side/`: the China HQ (4 tiles) next to this building (2 tiles).
- `codex/preview.png`, `codex/preview-states.png`: Codex's own renders (states: `Scaffold` left, `Rubble` right).

## Verdict

It reads as a squat gun tower: a concrete-and-steel block with a corrugated base, a parapet with a ribbed top, an enclosed slab-sided turret with camouflage, a hatch and one long cannon with a muzzle brake, an ammunition davit crane at a back corner over a small corrugated shed with a ribbed repeating roof, a ladder with a cage, sandbags and crates. It belongs with the tank and the HQ. Weak point: the cannon is moderately long, as it must stay inside the 2 × 2 footprint.

## In the game

`models.json` has the entry `china-cannon-tower-codex` with `lengthTiles` 2; no structure uses it yet (`units.json` is not changed).
