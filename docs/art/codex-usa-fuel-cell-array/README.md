# USA Fuel Cell Array, made by Codex

The power plant: two ribbed fuel-cell modules with four roof fans in guards, two horizontal hydrogen tanks on saddles, cable trays to an olive transformer behind a mesh fence at the front (+Z), and one tall whip antenna.

OpenAI Codex (GPT-6.3 Astra) made it with Blender 5.3.1 running headless, from the brief
`docs/art/briefs/usa-fuel-cell-array.md` (written from the approved USA Headquarters brief; plan:
`docs/art/briefs/usa-buildings-plan.md`). It is in the ledger and in `models.json`; no structure uses it yet.

## Run

- `codex exec` (Codex CLI 0.176 from the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh, sandbox
  `workspace-write` in an empty folder (`results/codex/usa-fuel-cell-array/run1/`, not in git). Reference pictures: an
  in-game close-up of the current look and the approved USA HQ.
- run1: 21 minutes, 3.70 M input tokens (3.64 M cached), 30.5 k output tokens.
- The script (`codex/build_fuel-cell-array.py`) was read before use: `bpy`, `bmesh`/`mathutils`, `numpy` and the standard
  library only; no subprocess, no network; it writes only in its own folder.

## Result

| Check (`tools/art/inspect-glb.mjs`) | Value |
|---|---|
| Triangles | 11,966 (Scaffold and Rubble included) |
| Size, tiles (x, y, z) | 2.000 × 1.929 × 2.000 |
| Nodes | `FuelCellArray/Base`, `Fans/Fan1`, `Fans/Fan2`, `Fans/Fan3`, `Fans/Fan4`, `FuelCellArray/Fans`, `FuelCellArray/Masts`, `FuelCellArray/Rubble`, `FuelCellArray/Scaffold`, `FuelCellArray` |
| Materials | `Paint`, `Olive`, `Dark`, `Metal`, `TeamColor` |
| File | 3.8 MB |

Codex's own numbers (TeamColor share, pivots, Scaffold and Rubble heights) are in `codex/NOTES.md`.
`Scaffold` and `Rubble` sit on the same footprint: the game must hide them by name.

## Review

Accepted on the first run. The four fans and the tanks read clearly from above; it is small and low next to the HQ, as the plan asks.

Weak points: the whip antenna is thin and nearly vanishes at 125 px; the radar dome tell is absent (the plan only asks for the whip).

Pictures: `views/` (alone, Scaffold and Rubble hidden), `side-by-side/` (with the HQ at game size), and
Codex's `codex/preview.png` and `codex/preview-states.png`.
