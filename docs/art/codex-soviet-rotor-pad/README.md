# Soviet Rotor Pad, made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-11. From the brief `docs/art/briefs/soviet-rotor-pad.md` (written from the Soviet HQ brief; the plan of the
Soviet buildings is `docs/art/briefs/soviet-buildings-plan.md`).

## How it was made

- Codex CLI (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort `xhigh`, `-s workspace-write`,
  run from an empty folder outside git. Reference pictures: the in-game desert look, the Soviet HQ and the Soviet tank.
- One run. Codex wrote `build.py` (only `bpy` and the Python standard library; it writes only in its own folder),
  ran headless Blender 5.3.1, re-imported the GLB in a fresh Blender to check it and wrote `NOTES.md`. Copies are
  in `codex/`. The script was read before it was used.

## Result (checked with `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Footprint | 3 x 3 exact | 3.000 x 3.000, 1.815 high (the chimney) |
| Triangles (all nodes) | see the brief | 15,746 (Building 9,744, Door 1,288 (two leaves), Windsock 342, Scaffold 2,124, Rubble 2,248) |
| Materials | at most 6, one `TeamColor` at 8-12 % | Concrete, Steel, Dark, Earth, Glass, TeamColor |
| File | under 5 MB | 2.04 MB, one 2048 JPEG base colour |
| Front | glTF +Z | +Z |

A raised concrete helipad at the front with battered sides, steps and a ring of flush lamps (no markings), a half-round earth-covered concrete hangar at the rear with two hinged steel doors facing the pad, a fuel tank on a cradle with a pump and a hose reel, a windsock on a thin mast, and a generator block with a banded chimney at the right rear. `TeamColor` (9.6 % of the top view) is on the pad edge shoes, the arch hoops, the tank straps, the hinge plates and the chimney bands.

Moving parts and markers: `Door` (an empty on the hinge line with the two leaves `Door.Left` and `Door.Right` as children, each with its origin on its hinge), `Windsock` (origin on the mast's vertical axis) and `Pad1` (an empty at the helipad centre on the pad surface, facing the front). `Smoke` is an empty at the top of the chimney. `Scaffold` and `Rubble` are
children of the root, on the same origin and inside the building's box.

## Pictures

- `views/`: front three-quarter, side, top and the 50 degree game view (Scaffold and Rubble hidden).
- `side-by-side/`: this building at 3 tiles next to the Soviet HQ at 4 tiles.
- `codex/preview.jpg` and `codex/preview-states.jpg` (finished, Scaffold, Rubble): Codex's renders.

## In the game

Recorded in `unity/Assets/Rts/Models/models.json` as `soviet-rotor-pad-codex` (`lengthTiles` 3, `teamMaterials`
`["TeamColor"]`) and in the ledger with licence `own`. It is **not mapped** in `units.json`: the hookup is the
CTO's. Not done: the game draws every node (it must hide `Scaffold` and `Rubble`), and it does not drive the moving
parts or the `Smoke` effect yet.
