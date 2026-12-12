# Soviet Siege Cannon, made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-11. From the brief `docs/art/briefs/soviet-siege-cannon.md` (written from the Soviet HQ brief; the plan of the
Soviet buildings is `docs/art/briefs/soviet-buildings-plan.md`).

## How it was made

- Codex CLI (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort `xhigh`, `-s workspace-write`,
  run from an empty folder outside git. Reference pictures: the in-game desert look, the Soviet HQ and the Soviet tank.
- Two runs. The first barrel was short and stubby, like a scaled-up tank gun (`codex/first-run-preview.jpg`); a second Codex run in the same folder lengthened and slimmed the barrel, moved the turntable back to keep it inside 4 x 4, and made the chimney smaller. Codex wrote `build.py` (only `bpy` and the Python standard library; it writes only in its own folder),
  ran headless Blender 5.3.1, re-imported the GLB in a fresh Blender to check it and wrote `NOTES.md`. Copies are
  in `codex/`. The script was read before it was used.

## Result (checked with `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Footprint | 4 x 4 exact | 4.000 x 4.000, 2.979 high (the muzzle at rest) |
| Triangles (all nodes) | see the brief | 19,911 (Building 9,030, Turret 2,734, Gun 2,674, Hoist 132, Scaffold 2,504, Rubble 2,837) |
| Materials | at most 6, one `TeamColor` at 8-12 % | Concrete, Steel, Dark, Earth, Glass, TeamColor |
| File | under 5 MB | 2.12 MB, one 2048 JPEG base colour |
| Front | glTF +Z | +Z |

One giant artillery gun in a round concrete pit with a thick rim, earth berms and sandbags: a long, slim barrel with a banded breech section and a large muzzle brake, raised 35 degrees to the front, on a heavy turntable with recoil cylinders and armour plates; an ammunition hoist with shells beside the breech; an earth-covered magazine bunker at the right rear; and a smaller generator with a banded chimney at the left rear. `TeamColor` (9.6 % of the top view) is on the cradle armour, the bands near the breech and the chimney bands.

Moving parts and markers: `Turret` (the turntable, cradle and armour; origin on the vertical axis; `models.json` names it as the turret), `Gun` (the barrel and breech, a child of `Turret`; origin on the trunnion axis; rest pose 35 degrees up, to the front) and `Hoist` (the shell cradle; origin at the bottom of its travel). `Smoke` is an empty at the top of the chimney. `Scaffold` and `Rubble` are
children of the root, on the same origin and inside the building's box.

## Pictures

- `views/`: front three-quarter, side, top and the 50 degree game view (Scaffold and Rubble hidden).
- `side-by-side/`: this building at 4 tiles next to the Soviet HQ at 4 tiles.
- `codex/preview.jpg` and `codex/preview-states.jpg` (finished, Scaffold, Rubble): Codex's renders.

## In the game

Recorded in `unity/Assets/Rts/Models/models.json` as `soviet-siege-cannon-codex` (`lengthTiles` 4, `teamMaterials`
`["TeamColor"]`) and in the ledger with licence `own`. It is **not mapped** in `units.json`: the hookup is the
CTO's. Not done: the game draws every node (it must hide `Scaffold` and `Rubble`), and it does not drive the moving
parts or the `Smoke` effect yet.
