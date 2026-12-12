# USA Flight Line, made by Codex

The air base: a concrete apron with three jet pads of darker concrete with tie-down points (no paint markings) in a row at the front (+Z), an open steel-truss hangar with a fabric roof at the back, and a control tower module with a radar dome and a whip antenna. Empties Pad1 to Pad3 mark the pad centres at apron height, numbered from the left as seen from the front.

OpenAI Codex (GPT-6.3 Astra) made it with Blender 5.3.1 running headless, from the brief
`docs/art/briefs/usa-flight-line.md` (written from the approved USA Headquarters brief; plan:
`docs/art/briefs/usa-buildings-plan.md`). It is in the ledger and in `models.json`; no structure uses it yet.

## Run

- `codex exec` (Codex CLI 0.176 from the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh, sandbox
  `workspace-write` in an empty folder (`results/codex/usa-flight-line/run1/`, not in git). Reference pictures: an
  in-game close-up of the current look and the approved USA HQ.
- run1: 20 minutes, 3.89 M input tokens (3.84 M cached), 33.6 k output tokens.
- The script (`codex/build_flight-line.py`) was read before use: `bpy`, `bmesh`/`mathutils`, `numpy` and the standard
  library only; no subprocess, no network; it writes only in its own folder.

## Result

| Check (`tools/art/inspect-glb.mjs`) | Value |
|---|---|
| Triangles | 19,122 (Scaffold and Rubble included) |
| Size, tiles (x, y, z) | 4.000 × 2.382 × 4.000 |
| Nodes | `FlightLine/Base`, `FlightLine/Pad1`, `FlightLine/Pad2`, `FlightLine/Pad3`, `FlightLine/Radar`, `FlightLine/Rubble`, `FlightLine/Scaffold`, `FlightLine` |
| Materials | `Paint`, `Dark`, `Metal`, `TeamColor`, `Glass`, `Olive` |
| File | 4.4 MB |

Codex's own numbers (TeamColor share, pivots, Scaffold and Rubble heights) are in `codex/NOTES.md`.
`Scaffold` and `Rubble` sit on the same footprint: the game must hide them by name.

## Review

Accepted on the first run. Low and flat next to the HQ apart from the tower; the tower's radar dome repeats the HQ's tell.

Weak points: the hangar sits at the back-left corner rather than along the whole back edge; the tower dome is as white as the HQ's.

Pictures: `views/` (alone, Scaffold and Rubble hidden), `side-by-side/` (with the HQ at game size), and
Codex's `codex/preview.png` and `codex/preview-states.png`.
