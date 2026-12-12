# USA Oil Well, made by Codex

The income building: a modern pumpjack (A-frame samson post, walking beam running left to right, curved horsehead with bridle, pitman arms, crank with counterweights, gearbox and motor) on a concrete pad over the well, a wellhead, small tanks, a pipe to a fenced manifold with gauges, a telemetry box with a whip antenna, a few gravel baskets and a floodlight pole. Oil stains are baked into the pad.

OpenAI Codex (GPT-6.3 Astra) made it with Blender 5.3.1 running headless, from the brief
`docs/art/briefs/usa-oil-well.md` (written from the approved USA Headquarters brief; plan:
`docs/art/briefs/usa-buildings-plan.md`). It is in the ledger and in `models.json`; no structure uses it yet.

## Run

- `codex exec` (Codex CLI 0.176 from the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh, sandbox
  `workspace-write` in an empty folder (`results/codex/usa-oil-well/run1/`, not in git). Reference pictures: an
  in-game close-up of the current look and the approved USA HQ.
- run1: 17 minutes, 3.75 M input tokens (3.67 M cached), 32.2 k output tokens.
- The script (`codex/build_oil-well.py`) was read before use: `bpy`, `bmesh`/`mathutils`, `numpy` and the standard
  library only; no subprocess, no network; it writes only in its own folder.

## Result

| Check (`tools/art/inspect-glb.mjs`) | Value |
|---|---|
| Triangles | 11,776 (Scaffold and Rubble included) |
| Size, tiles (x, y, z) | 2.000 × 1.566 × 2.000 |
| Nodes | `OilWell/Base`, `OilWell/Beam`, `OilWell/Crank`, `OilWell/Masts`, `OilWell/Rubble`, `OilWell/Scaffold`, `OilWell` |
| Materials | `Paint`, `Dark`, `Metal`, `Olive`, `Glass`, `TeamColor` |
| File | 3.8 MB |

Codex's own numbers (TeamColor share, pivots, Scaffold and Rubble heights) are in `codex/NOTES.md`.
`Scaffold` and `Rubble` sit on the same footprint: the game must hide them by name.

## Review

Accepted on the first run. The pumpjack silhouette reads at once and it is the smallest, most open USA building; same tan and gravel baskets as the HQ.

Weak points: the samson post and beam are thicker than a real pumpjack's, so it looks sturdier than its 500 HP; the oil stains are faint at 125 px.

Pictures: `views/` (alone, Scaffold and Rubble hidden), `side-by-side/` (with the HQ at game size), and
Codex's `codex/preview.png` and `codex/preview-states.png`.
