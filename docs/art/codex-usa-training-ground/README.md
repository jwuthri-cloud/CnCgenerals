# USA Training Ground, made by Codex

The infantry building: a fenced compound with two prefab barracks modules, an open-sided awning, an obstacle course (low walls, climbing frame, balance beam), a firing-range berm with targets along one edge, a two-leaf personnel gate at the front (+Z) and one guyed antenna mast.

OpenAI Codex (GPT-6.3 Astra) made it with Blender 5.3.1 running headless, from the brief
`docs/art/briefs/usa-training-ground.md` (written from the approved USA Headquarters brief; plan:
`docs/art/briefs/usa-buildings-plan.md`). It is in the ledger and in `models.json`; no structure uses it yet.

## Run

- `codex exec` (Codex CLI 0.176 from the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh, sandbox
  `workspace-write` in an empty folder (`results/codex/usa-training-ground/run1/`, not in git). Reference pictures: an
  in-game close-up of the current look and the approved USA HQ.
- run1: 23 minutes, 4.74 M input tokens (4.69 M cached), 35.1 k output tokens.
- The script (`codex/build_training-ground.py`) was read before use: `bpy`, `bmesh`/`mathutils`, `numpy` and the standard
  library only; no subprocess, no network; it writes only in its own folder.

## Result

| Check (`tools/art/inspect-glb.mjs`) | Value |
|---|---|
| Triangles | 14,941 (Scaffold and Rubble included) |
| Size, tiles (x, y, z) | 3.000 × 2.185 × 3.000 |
| Nodes | `TrainingGround/Base`, `TrainingGround/Door`, `TrainingGround/Door.R`, `TrainingGround/Masts`, `TrainingGround/Rubble`, `TrainingGround/Scaffold`, `TrainingGround` |
| Materials | `Paint`, `Dark`, `Glass`, `Metal`, `TeamColor`, `Olive` |
| File | 4.0 MB |

Codex's own numbers (TeamColor share, pivots, Scaffold and Rubble heights) are in `codex/NOTES.md`.
`Scaffold` and `Rubble` sit on the same footprint: the game must hide them by name.

## Review

Accepted on the first run. Next to the HQ at game size it reads as the same base: same tan modules, gravel barriers and lattice mast, and it is lower than the HQ.

Weak points: the packed-earth yard is busy at 190 px; the awning (TeamColor) reads grey before tinting.

Pictures: `views/` (alone, Scaffold and Rubble hidden), `side-by-side/` (with the HQ at game size), and
Codex's `codex/preview.png` and `codex/preview-states.png`.
