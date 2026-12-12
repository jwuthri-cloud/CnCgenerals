# Iraq main battle tank, made by Codex (GPT-6.2 Astra) in Blender

Date: 2026-12-11. One model, from the brief `docs/art/briefs/iraq-tank.md`, made the same way as the USA harvester
pilot (`docs/art/pilot-codex-harvester/README.md`).

## How it was made

- Codex CLI 0.176.0-alpha.10 (the copy inside the ChatGPT app), model `gpt-6.2-astra`, reasoning effort xhigh.
- Command, run from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.2-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run3 --skip-git-repo-check --json -i ref-game.png - < docs/art/briefs/iraq-tank.md
  ```

  `ref-game.png` is a screenshot of the Unity build after the brightening pass (desert ground, noon sun).
- Two earlier runs stopped after a few minutes on the subscription's usage limit (shared with the other tank runs).
  The third run, after the reset, finished. No change to the brief.
- Codex wrote `build_tank.py` (only `bpy`, `mathutils` and the Python standard library; its one `subprocess` call
  starts Blender again on the same script to check the export), ran Blender 5.3.1 headless, re-imported its GLB and
  wrote `NOTES.md`. Copies are in `codex/`.

## Cost

| | |
|---|---|
| Runs | 1 that finished (plus 2 stopped by the usage limit) |
| Wall time | 16 minutes |
| Tokens | 2.71 M input (2.68 M of them cached), 39.6 k output (11.2 k reasoning) |

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 10,000–20,000 | 19,852 |
| Size (glTF x, y, z) | 1.2 × ~0.8 × 3.0 | 1.320 × 0.792 × 3.000 |
| Front | glTF +Z | +Z (gun overhang to z 1.874) |
| Pivot | ground centre | y 0…0.792; hull and tracks centred, the gun overhangs the front |
| Nodes | IraqTank, Hull, Tracks, Turret, Gun | IraqTank, Hull, Tracks, Turret, Turret/Gun |
| Materials | ≤ 6, one `TeamColor` | Paint, TeamColor, Metal, Dark, Glass, Canvas |
| Textures | one set, JPEG | one 2048² JPEG base-colour atlas (827 KB); no roughness map (per-material values) |
| File | under 4 MB | 1.85 MB |

`TeamColor` is on the turret cheek and side panels and the side skirt panels, 15.9 % of the visible top area
(Codex's measure), mid-grey in the file. The reader drops the sampler settings (a warning, not an error).

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view (2.2 tiles long).
- `side-by-side/`: the Iraq tank (2.2 tiles) next to the Abrams the game draws for the tank today
  (`abrams-gsr19891`, 2.3 tiles).
- `codex/preview.png`: Codex's own render, with `TeamColor` shown in a sand tint.

## Verdict

It reads as its own tank: a low cast dome boxed in by bolted add-on panels, a long gun with a thermal sleeve, a remote
weapon station, a slat cage around the rear third, and bags, a net roll and jerry cans in the bustle and on the rear.
The paint is a matte, low-saturation sand that sits in the game's desert. No markings, no text. It looks like a
regular army vehicle. The weathering is light (clean panels, faint dust at the bottom); a darker grime pass would
help it sit in the ground. At 2.2 tiles it looks smaller than the Abrams at 2.3, as a medium tank should.

## In the game

Listed in `unity/Assets/Rts/Models/models.json` as `iraq-tank-codex` (`lengthTiles` 2.2, `turret` "Turret",
`teamMaterials` ["TeamColor"]) and in the ledger with licence `own`. No unit uses it yet: there is no Iraq unit in
`units.json`, so the model pipeline does not build a prefab for it and `ModelTests` has no row for it.

`node tools/unity/run.mjs` on Unity 6000.3.24f1 (no `--push`): all 7 steps pass (tests 23 of 25 passed, 2 skipped,
0 failed; playtests 3 of 3), oracle row `1 | elimination | 6314 | 2581276989` on both sides. `node tools/check-assets.mjs`:
OK. The game draws no Iraq unit, so there is no in-game picture yet.
