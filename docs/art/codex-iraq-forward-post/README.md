# Iraq Forward Post (sandbagged outpost and drop-off), made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-11. Part of the Iraq building set (`docs/art/briefs/iraq-buildings-plan.md`). Brief:
`docs/art/briefs/iraq-forward-post.md`, written from the Iraq Headquarters brief. Made the same way as the Iraq Headquarters
(`docs/art/codex-iraq-hq/README.md`).

## How it was made

- Codex CLI 0.177.1 (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh.
- Command, run from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-game.png -i ref-hq.png \
    - < docs/art/briefs/iraq-forward-post.md
  ```

  `ref-game.png` is a screenshot of the Unity build; `ref-hq.png` is `docs/art/codex-iraq-hq/views/front34.png`.
- Codex wrote `build_forward_post.py` (only `bpy`, `mathutils` and the Python standard library; it writes only in its
  own folder; any `subprocess` call only starts Blender again on the same script to check the export), ran Blender
  5.3.1 headless, re-imported its GLB and wrote `NOTES.md`. Copies are in `codex/`.

## Cost

| | |
|---|---|
| Runs | 1 |
| Wall time | 21 minutes |
| Tokens | 3.93 M input (3.88 M of them cached), 30.1 k output (5.4 k reasoning) |

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 6,000–12,000, all nodes | 11,777 (finished post 8,425; Scaffold 1,432; Rubble 1,920) |
| Footprint | 2.0 × 2.0 exact | 2.000 × 2.000 |
| Height | the sandbags about 0.25, the tent and net about 0.6–1.0, the radio mast up to 1.8. | 1.760 |
| Front | glTF +Z | +Z: the opening in the sandbags and the unloading pad |
| Nodes | as in the brief | Base, DropOff, Mast, Net, Rubble, Scaffold |
| Materials | ≤ 6, one `TeamColor` | Canvas, Ground, Paint, Metal, TeamColor, Net |
| File | under 5 MB | 2.03 MB |

`TeamColor` is on one roof section of the tent and a plain recognition cloth on the net, about 8 % of the top area (Codex's measure). States: show everything except `Scaffold` and `Rubble` for the finished building; `Scaffold` alone
while it is built; `Rubble` alone when it is destroyed. glTF has no "hidden" flag, so the game must hide them.
`DropOff` is an empty at the centre of the unloading pad at the front-right corner. No moving parts; `Mast` is separate only so the game can hide it at low detail.

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view, of the finished building (`render_views.py`
  hides `Scaffold` and `Rubble`).
- `side-by-side/`: the building (2.0 tiles) next to the Iraq Headquarters (4.0) at game size.
- `codex/preview.png`: Codex's own render; `codex/preview-states.png`: `Scaffold` and `Rubble`.

## Verdict

A small sandbagged outpost: one ridge tent under a sagging camouflage net on four poles, a guyed radio mast with an antenna head (1.76 high), a stack of olive and sand fuel drums, crates and a field table, and a rimmed unloading pad at the front-right. It is much smaller and lower than the HQ and reads as the same camp. No flags, emblems or text. Scaffold (sandbags half stacked, a tent bundle, poles) and Rubble (scattered bags, the tent flat, the mast down) read clearly.

## In the game

Listed in `unity/Assets/Rts/Models/models.json` as `iraq-forward-post-codex` (`lengthTiles` 2.0, `yawDegrees` 0,
`teamMaterials` ["TeamColor"]) and in the ledger with licence `own`. It is not mapped to a structure: the CTO does the
game hookup (and hides `Scaffold` and `Rubble`).

`node tools/unity/run.mjs` on Unity 6000.3.24f1 (no `--push`), run once for the four wave 2 buildings: all 7 steps pass (tests 23 of 25
passed, 2 skipped, 0 failed; playtests 3 of 3), Unity and Oracle rows `1 | elimination | 6314 | 2581276989`.
`node tools/check-assets.mjs`: OK.
