# USA Missile Battery, made by Codex

The defence: a box launcher of four long canisters in an open steel cradle on a low, heavy turntable, inside an octagonal ring of gravel-filled barriers, with a phased-array radar panel on a short lattice mast, a generator box and spare canisters. At rest the launcher points to the front (+Z), raised about 20 degrees.

OpenAI Codex (GPT-6.3 Astra) made it with Blender 5.3.1 running headless, from the brief
`docs/art/briefs/usa-missile-battery.md` (written from the approved USA Headquarters brief; plan:
`docs/art/briefs/usa-buildings-plan.md`). It is in the ledger and in `models.json`; no structure uses it yet.

## Run

- `codex exec` (Codex CLI 0.176 from the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh, sandbox
  `workspace-write` in an empty folder (`results/codex/usa-missile-battery/run2/`, not in git). Reference pictures: an
  in-game close-up of the current look and the approved USA HQ.
- run2: 18 minutes, 5.41 M input tokens (5.32 M cached), 27.5 k output tokens.
- The script (`codex/build_missile-battery.py`) was read before use: `bpy`, `bmesh`/`mathutils`, `numpy` and the standard
  library only; no subprocess, no network; it writes only in its own folder.

## Result

| Check (`tools/art/inspect-glb.mjs`) | Value |
|---|---|
| Triangles | 11,576 (Scaffold and Rubble included) |
| Size, tiles (x, y, z) | 2.000 × 1.712 × 2.000 |
| Nodes | `MissileBattery/Base`, `MissileBattery/Masts`, `MissileBattery/Rubble`, `MissileBattery/Scaffold`, `Turret/Gun`, `MissileBattery/Turret`, `MissileBattery` |
| Materials | `Paint`, `Olive`, `Dark`, `Metal`, `TeamColor` |
| File | 4.2 MB |

Codex's own numbers (TeamColor share, pivots, Scaffold and Rubble heights) are in `codex/NOTES.md`.
`Scaffold` and `Rubble` sit on the same footprint: the game must hide them by name.

## Review

Accepted on the second run. The first run (in `results/codex/usa-missile-battery/run1`, not kept) read as a toy: a fat cube launcher with padded caps that filled the ring. Run 2 got the first script, its picture and review notes (long slim canisters, flat caps, launcher half the ring wide, less rounding, duller radar face) and fixed all of them. Next to the HQ it reads as the same army.

Weak points: the canister caps are still large squares at 125 px; the launcher's elevation pivot is Codex's (see `codex/NOTES.md`).

Pictures: `views/` (alone, Scaffold and Rubble hidden), `side-by-side/` (with the HQ at game size), and
Codex's `codex/preview.png` and `codex/preview-states.png`.
