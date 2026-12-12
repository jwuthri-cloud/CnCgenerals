# USA Research Lab, made by Codex

The tech building: clean two-storey prefab lab modules joined by a bridge, an airlock entry at the front (+Z), a steel lattice with one large and several smaller dish antennas, a small radar dome, and fenced server cooling units.

OpenAI Codex (GPT-6.3 Astra) made it with Blender 5.3.1 running headless, from the brief
`docs/art/briefs/usa-research-lab.md` (written from the approved USA Headquarters brief; plan:
`docs/art/briefs/usa-buildings-plan.md`). It is in the ledger and in `models.json`; no structure uses it yet.

## Run

- `codex exec` (Codex CLI 0.176 from the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh, sandbox
  `workspace-write` in an empty folder (`results/codex/usa-research-lab/run1/`, not in git). Reference pictures: an
  in-game close-up of the current look and the approved USA HQ.
- run1: 21 minutes, 5.24 M input tokens (5.18 M cached), 37.2 k output tokens.
- The script (`codex/build_research-lab.py`) was read before use: `bpy`, `bmesh`/`mathutils`, `numpy` and the standard
  library only; no subprocess, no network; it writes only in its own folder.

## Result

| Check (`tools/art/inspect-glb.mjs`) | Value |
|---|---|
| Triangles | 15,032 (Scaffold and Rubble included) |
| Size, tiles (x, y, z) | 2.998 × 2.596 × 3.000 |
| Nodes | `ResearchLab/Base`, `ResearchLab/Dish`, `ResearchLab/Masts`, `ResearchLab/Rubble`, `ResearchLab/Scaffold`, `ResearchLab` |
| Materials | `Paint`, `Dark`, `Glass`, `TeamColor`, `Metal`, `Olive` |
| File | 4.4 MB |

Codex's own numbers (TeamColor share, pivots, Scaffold and Rubble heights) are in `codex/NOTES.md`.
`Scaffold` and `Rubble` sit on the same footprint: the game must hide them by name.

## Review

Accepted on the first run. The most high-tech USA building and still military: same tan modules, gravel baskets and railings as the HQ, no glow or sci-fi shapes.

Weak points: the main dish is very white and draws the eye; the lattice reads busy at 190 px.

Pictures: `views/` (alone, Scaffold and Rubble hidden), `side-by-side/` (with the HQ at game size), and
Codex's `codex/preview.png` and `codex/preview-states.png`.
