# Iraq Infantry Camp (infantry barracks camp), made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-11. Part of the Iraq building set (`docs/art/briefs/iraq-buildings-plan.md`). Brief:
`docs/art/briefs/iraq-infantry-camp.md`, written from the Iraq Headquarters brief. Made the same way as the Iraq Headquarters
(`docs/art/codex-iraq-hq/README.md`).

## How it was made

- Codex CLI 0.177.1 (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh.
- Command, run from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-game.png -i ref-hq.png \
    - < docs/art/briefs/iraq-infantry-camp.md
  ```

  `ref-game.png` is a screenshot of the Unity build; `ref-hq.png` is `docs/art/codex-iraq-hq/views/front34.png`.
- Codex wrote `build_infantry_camp.py` (only `bpy`, `mathutils` and the Python standard library; it writes only in its
  own folder; any `subprocess` call only starts Blender again on the same script to check the export), ran Blender
  5.3.1 headless, re-imported its GLB and wrote `NOTES.md`. Copies are in `codex/`.

## Cost

| | |
|---|---|
| Runs | 1 |
| Wall time | 22 minutes |
| Tokens | 4.09 M input (4.02 M of them cached), 32.0 k output (6.0 k reasoning) |

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 8,000–16,000, all nodes | 15,140 (finished camp 8,316; Scaffold 3,098; Rubble 3,726) |
| Footprint | 3.0 × 3.0 exact | 3.000 × 3.000 |
| Height | the sandbag wall about 0.3, the tents 0.7–1.2, the nets up to 1.2. | 1.136 |
| Front | glTF +Z | +Z: the personnel gap in the wall, the training yard and the unloading pad |
| Nodes | as in the brief | Base, DropOff, Net, Rubble, Scaffold |
| Materials | ≤ 6, one `TeamColor` | Canvas, Ground, Paint, TeamColor, Net |
| File | under 5 MB | 2.53 MB |

`TeamColor` is on the front roof bays of the ridge tents and one awning panel, about 11 % of the top area (Codex's measure). States: show everything except `Scaffold` and `Rubble` for the finished building; `Scaffold` alone
while it is built; `Rubble` alone when it is destroyed. glTF has no "hidden" flag, so the game must hide them.
`DropOff` is an empty at the centre of the unloading pad at the front-right corner. No moving parts.

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view, of the finished building (`render_views.py`
  hides `Scaffold` and `Rubble`).
- `side-by-side/`: the building (3.0 tiles) next to the Iraq Headquarters (4.0) at game size.
- `codex/preview.png`: Codex's own render; `codex/preview-states.png`: `Scaffold` and `Rubble`.

## Verdict

Three large ridge tents in a row under camouflage nets on poles, an olive mess tent with an awning over field tables, a water bowser trailer, a training yard with wooden target frames and a log obstacle, a sandbag wall with mud-brick sections and a 0.6-tile personnel gap at the front. Lower than the HQ (1.14) and clearly the barracks of the same camp. Scaffold (tent frames, bundles, crates) and Rubble (collapsed tents, the nets in heaps, the bowser on its side) read clearly.

## In the game

Listed in `unity/Assets/Rts/Models/models.json` as `iraq-infantry-camp-codex` (`lengthTiles` 3.0, `yawDegrees` 0,
`teamMaterials` ["TeamColor"]) and in the ledger with licence `own`. It is not mapped to a structure: the CTO does the
game hookup (and hides `Scaffold` and `Rubble`).

`node tools/unity/run.mjs` on Unity 6000.3.24f1 (no `--push`), run once for the four wave 2 buildings: all 7 steps pass (tests 23 of 25
passed, 2 skipped, 0 failed; playtests 3 of 3), Unity and Oracle rows `1 | elimination | 6314 | 2581276989`.
`node tools/check-assets.mjs`: OK.
