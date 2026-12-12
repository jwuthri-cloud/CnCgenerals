# USA Glide Strike Silo, made by Codex

The superweapon: a raised hardened silo collar with sloped sides and a flush armoured hatch in two halves that slide left and right, a missile (booster and wedge glide vehicle) hidden inside the collar, an erector frame on hinges beside the silo, support modules with a radar dome, two guyed antenna masts and gravel barrier walls with an entry at the front (+Z).

OpenAI Codex (GPT-6.3 Astra) made it with Blender 5.3.1 running headless, from the brief
`docs/art/briefs/usa-glide-strike-silo.md` (written from the approved USA Headquarters brief; plan:
`docs/art/briefs/usa-buildings-plan.md`). It is in the ledger and in `models.json`; no structure uses it yet.

## Run

- `codex exec` (Codex CLI 0.176 from the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh, sandbox
  `workspace-write` in an empty folder (`results/codex/usa-glide-strike-silo/run1/`, not in git). Reference pictures: an
  in-game close-up of the current look and the approved USA HQ.
- run1: 21 minutes, 4.97 M input tokens (4.92 M cached), 37.3 k output tokens.
- The script (`codex/build_glide-strike-silo.py`) was read before use: `bpy`, `bmesh`/`mathutils`, `numpy` and the standard
  library only; no subprocess, no network; it writes only in its own folder.

## Result

| Check (`tools/art/inspect-glb.mjs`) | Value |
|---|---|
| Triangles | 17,982 (Scaffold and Rubble included) |
| Size, tiles (x, y, z) | 4.000 × 2.986 × 4.000 |
| Nodes | `GlideStrikeSilo/Base`, `GlideStrikeSilo/HatchL`, `GlideStrikeSilo/HatchR`, `GlideStrikeSilo/Masts`, `GlideStrikeSilo/Missile`, `GlideStrikeSilo/Radar`, `GlideStrikeSilo/Rubble`, `GlideStrikeSilo/Scaffold`, `GlideStrikeSilo` |
| Materials | `Paint`, `Dark`, `Metal`, `TeamColor`, `Glass`, `Olive` |
| File | 4.3 MB |

Codex's own numbers (TeamColor share, pivots, Scaffold and Rubble heights) are in `codex/NOTES.md`.
`Scaffold` and `Rubble` sit on the same footprint: the game must hide them by name.

## Review

Accepted on the first run. The heaviest, most imposing USA silhouette (mass, erector frame, two masts), clearly the same army as the HQ.

Weak points: the missile is short (it must fit inside the about 1.2-high collar so the base stays flat at height 0); the hatch's sliding rails are subtle from above.

Pictures: `views/` (alone, Scaffold and Rubble hidden), `side-by-side/` (with the HQ at game size), and
Codex's `codex/preview.png` and `codex/preview-states.png`.
