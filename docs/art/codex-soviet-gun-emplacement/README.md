# Soviet Gun Emplacement, made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-11. From the brief `docs/art/briefs/soviet-gun-emplacement.md` (written from the Soviet HQ brief; the plan of the
Soviet buildings is `docs/art/briefs/soviet-buildings-plan.md`).

## How it was made

- Codex CLI (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort `xhigh`, `-s workspace-write`,
  run from an empty folder outside git. Reference pictures: the in-game desert look, the Soviet HQ and the Soviet tank.
- Two runs. The first gun read as a boxy tank turret with a stub barrel (`codex/first-run-preview.jpg`); a second Codex run in the same folder changed the script to a long barrel, a low sloped shield and a smaller chimney. Codex wrote `build.py` (only `bpy` and the Python standard library; it writes only in its own folder),
  ran headless Blender 5.3.1, re-imported the GLB in a fresh Blender to check it and wrote `NOTES.md`. Copies are
  in `codex/`. The script was read before it was used.

## Result (checked with `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Footprint | 2 x 2 exact | 2.000 x 2.000, 0.895 high |
| Triangles (all nodes) | see the brief | 11,926 (Building 4,558, Turret 1,388, Gun 1,192, Scaffold 1,944, Rubble 2,844) |
| Materials | at most 6, one `TeamColor` at 8-12 % | Concrete, Steel, Dark, Earth, Glass, TeamColor |
| File | under 5 MB | 1.71 MB, one 2048 JPEG base colour |
| Front | glTF +Z | +Z |

A round concrete casemate dug into an earth berm with a ring of sandbags, a long cannon with a muzzle brake behind a low wedge of sloped armour plates, ammunition boxes in the pit, and a small generator block with a short banded chimney behind the gun. `TeamColor` (8.9 % of the top view) is on the lower shield plates, the generator deck and the chimney bands.

Moving parts and markers: `Turret` (the turntable and the sloped shield; origin on the vertical axis; `models.json` names it as the turret) and `Gun` (the barrel, a child of `Turret`; origin on the trunnion axis). `Smoke` is an empty at the top of the chimney. `Scaffold` and `Rubble` are
children of the root, on the same origin and inside the building's box.

## Pictures

- `views/`: front three-quarter, side, top and the 50 degree game view (Scaffold and Rubble hidden).
- `side-by-side/`: this building at 2 tiles next to the Soviet HQ at 4 tiles.
- `codex/preview.jpg` and `codex/preview-states.jpg` (finished, Scaffold, Rubble): Codex's renders.

## In the game

Recorded in `unity/Assets/Rts/Models/models.json` as `soviet-gun-emplacement-codex` (`lengthTiles` 2, `teamMaterials`
`["TeamColor"]`) and in the ledger with licence `own`. It is **not mapped** in `units.json`: the hookup is the
CTO's. Not done: the game draws every node (it must hide `Scaffold` and `Rubble`), and it does not drive the moving
parts or the `Smoke` effect yet.
