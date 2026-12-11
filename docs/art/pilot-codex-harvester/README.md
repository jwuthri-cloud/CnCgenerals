# Pilot: a model made by Codex (GPT-6.2 Astra) in Blender

Date: 2026-12-10. One model, the USA harvester, from the brief `docs/art/briefs/usa-harvester.md`.

## How it was made

- Codex CLI 0.176.0-alpha.10, the copy inside the ChatGPT app (`/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex`).
  The npm copy, 0.161.0, does not know `gpt-6.2-astra`: the server answers "model not supported" and nothing runs.
- Command, run from an empty folder (`results/codex/usa-harvester/run1/`, not in git):

  ```
  codex exec --ignore-user-config -m gpt-6.2-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-a.png -i ref-b.png - < docs/art/briefs/usa-harvester.md
  ```

  `ref-a.png` and `ref-b.png` are renders of the rakshaan buildings (made with `tools/art/render_views.py`).
- Codex wrote `build_harvester.py` (913 lines, only `bpy` and the Python standard library), ran Blender 5.3.1 headless
  about 10 times, re-imported its own GLB to check it, and wrote `NOTES.md`. Copies are in `codex/`.
- One run was enough. No change to the brief was needed.

## Cost

| | |
|---|---|
| Runs | 1 (plus one attempt with the old CLI, refused before any work) |
| Wall time | 13 minutes |
| Tokens | 1.49 M input (1.46 M of them cached), 28.6 k output (8.4 k reasoning) |
| Money | Inside the ChatGPT subscription; no separate bill |

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 6,000–12,000 | 11,947 |
| Size (glTF x, y, z) | 1.5 × ~1.3 × 3.0 | 1.500 × 1.358 × 3.000 |
| Front | glTF +Z | +Z (cab and scoop at +Z) |
| Pivot | ground centre | bounds −0.75…0.75, 0…1.358, −1.5…1.5 |
| Nodes | Harvester, Body, Wheels, Bin, Load, Scoop | Harvester, Body, Scoop, Bin, Bin/Load, Wheel_L1–3, Wheel_R1–3 |
| Materials | ≤ 6, one `TeamColor` | Metal, Paint, Dark, Glass, Ore, TeamColor |
| Textures | ≤ 2 sets at 2k | one 2048² base-colour atlas + one 2048² roughness map, packed |
| File | one GLB | 8.6 MB (the PNG textures are most of it) |

The reader drops the metallic-roughness texture and a clearcoat extension (warnings, not errors); the game uses the
material factors.

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view.
- `side-by-side/`: the harvester (2.2 tiles long) next to the rakshaan vehicle factory (3 tiles) and the M939 truck it
  replaces (1.9 tiles).
- `codex/preview.png`: Codex's own render.

## Verdict

The harvester looks like it comes from the same factory as the rakshaan buildings: grey ribbed panels in orange
frames, yellow-and-black hazard strips, silver hardware, chunky proportions, and a silhouette that reads at 50°. It is
clearly better than the flat pickup and the green M939 it replaces. It is a bit cleaner and more "toy-like" than
rakshaan's hand-painted textures: the wear is a white speckle on the orange that looks noisy up close, and there is no
normal map. At game distance these do not show.

## Recommendation: scale up, with small changes

1. Keep this brief as the template; change only the "What it is" section and the size per model.
2. Add to the brief: textures as JPEG (or PNG at 1k for the roughness map) to bring the file under 3 MB; softer,
   darker edge wear instead of white speckle.
3. Do the faction palettes first (China and Soviet need their own colours and shapes), one hero model each, before a
   batch.
4. Run one model per Codex session, as here; check each with `inspect-glb.mjs` and `render_views.py`.

## In the game

Wired in as `harvester-codex` (`models.json`: `lengthTiles` 2.2, `teamMaterials` ["TeamColor"]; `units.json`: harvester).
`node tools/unity/run.mjs` on Unity 6000.3.24f1: all steps pass after the model table test row moved from the M939 to
this model (`ModelTests.cs`). Built size 2.200 × 0.996 × 1.100 tiles. Pictures: `in-game/closeup.png`,
`in-game/start.png`. The `TeamColor` panels take the army colour.

Not done: the game always shows `Load` (full bin); hiding it when the harvester is empty needs a code change.
