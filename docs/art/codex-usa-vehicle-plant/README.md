# USA Vehicle Plant, made by Codex

The vehicle building: an arched steel-frame hangar with a roll-up door at the front (+Z), a concrete work apron under a gantry crane whose bridge travels front to back, two side modules, a fuel tank and one lattice mast with a dish.

OpenAI Codex (GPT-6.3 Astra) made it with Blender 5.3.1 running headless, from the brief
`docs/art/briefs/usa-vehicle-plant.md` (written from the approved USA Headquarters brief; plan:
`docs/art/briefs/usa-buildings-plan.md`). It is in the ledger and in `models.json`; no structure uses it yet.

## Run

- `codex exec` (Codex CLI 0.176 from the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh, sandbox
  `workspace-write` in an empty folder (`results/codex/usa-vehicle-plant/run1/`, not in git). Reference pictures: an
  in-game close-up of the current look and the approved USA HQ.
- run1: 23 minutes, 5.88 M input tokens (5.82 M cached), 41.5 k output tokens.
- The script (`codex/build_vehicle-plant.py`) was read before use: `bpy`, `bmesh`/`mathutils`, `numpy` and the standard
  library only; no subprocess, no network; it writes only in its own folder.

## Result

| Check (`tools/art/inspect-glb.mjs`) | Value |
|---|---|
| Triangles | 14,552 (Scaffold and Rubble included) |
| Size, tiles (x, y, z) | 3.000 × 2.392 × 3.000 |
| Nodes | `VehiclePlant/Base`, `VehiclePlant/Crane`, `VehiclePlant/Door`, `VehiclePlant/Masts`, `VehiclePlant/Rubble`, `VehiclePlant/Scaffold`, `VehiclePlant` |
| Materials | `Paint`, `Olive`, `Dark`, `Metal`, `Glass`, `TeamColor` |
| File | 4.2 MB |

Codex's own numbers (TeamColor share, pivots, Scaffold and Rubble heights) are in `codex/NOTES.md`.
`Scaffold` and `Rubble` sit on the same footprint: the game must hide them by name.

## Review

Accepted on the first run. It reads as a USA vehicle hangar next to the HQ: same panels, rails, AC units and mast.

Weak points: the arched roof is a little clean and rounded; the door is under the gantry, so it is partly hidden from the front three-quarter view.

Pictures: `views/` (alone, Scaffold and Rubble hidden), `side-by-side/` (with the HQ at game size), and
Codex's `codex/preview.png` and `codex/preview-states.png`.
