# Iraq Trade Bazaar (army-run market camp), made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-11. Part of the Iraq building set (`docs/art/briefs/iraq-buildings-plan.md`). Brief:
`docs/art/briefs/iraq-trade-bazaar.md`, written from the Iraq Headquarters brief. Made the same way as the Iraq Headquarters
(`docs/art/codex-iraq-hq/README.md`).

## How it was made

- Codex CLI 0.177.1 (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh.
- Command, run from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-game.png -i ref-hq.png \
    - < docs/art/briefs/iraq-trade-bazaar.md
  ```

  `ref-game.png` is a screenshot of the Unity build; `ref-hq.png` is `docs/art/codex-iraq-hq/views/front34.png`.
- Codex wrote `build_trade_bazaar.py` (only `bpy`, `mathutils` and the Python standard library; it writes only in its
  own folder; any `subprocess` call only starts Blender again on the same script to check the export), ran Blender
  5.3.1 headless, re-imported its GLB and wrote `NOTES.md`. Copies are in `codex/`.

## Cost

| | |
|---|---|
| Runs | 1 |
| Wall time | 20 minutes |
| Tokens | 4.09 M input (4.03 M of them cached), 34.2 k output (6.4 k reasoning) |

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 8,000–16,000, all nodes | 15,056 (finished market 10,188; Scaffold 2,231; Rubble 2,637) |
| Footprint | 3.0 × 3.0 exact | 3.000 × 3.000 |
| Height | the sandbags about 0.3, the stalls and containers 0.6–1.0, the awnings and nets up to 1.3. | 1.245 |
| Front | glTF +Z | +Z: the main lane into the market and the unloading pad |
| Nodes | as in the brief | Base, DropOff, Net, Rubble, Scaffold |
| Materials | ≤ 6, one `TeamColor` | Canvas, TeamColor, Net |
| File | under 5 MB | 2.59 MB |

`TeamColor` is on awning panels of the stalls and the canvas on the flatbed truck, about 9 % of the finished plan (Codex's measure). States: show everything except `Scaffold` and `Rubble` for the finished building; `Scaffold` alone
while it is built; `Rubble` alone when it is destroyed. glTF has no "hidden" flag, so the game must hide them.
`DropOff` is an empty at the centre of the unloading pad at the front-right corner. No moving parts. It uses only 3 materials: `Canvas` (the shared atlas), `TeamColor` and `Net`.

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view, of the finished building (`render_views.py`
  hides `Scaffold` and `Rubble`).
- `side-by-side/`: the building (3.0 tiles) next to the Iraq Headquarters (4.0) at game size.
- `codex/preview.png`: Codex's own render; `codex/preview-states.png`: `Scaffold` and `Rubble`.

## Verdict

Rows of stalls under canvas awnings in khaki, sand and olive along a central lane, crates, sacks, baskets and rolled goods, two ribbed shipping containers with open doors, a flatbed army truck with a canvas cover, camouflage nets on poles over the back, and sandbag positions at the corners. Dense but the lane reads from above. Army-run, not a civilian street: no signs, no text, no flags. Lower than the HQ (1.25). Scaffold (bare stall frames, goods in piles) and Rubble (collapsed stalls, a burnt container and truck) read clearly.

## In the game

Listed in `unity/Assets/Rts/Models/models.json` as `iraq-trade-bazaar-codex` (`lengthTiles` 3.0, `yawDegrees` 0,
`teamMaterials` ["TeamColor"]) and in the ledger with licence `own`. It is not mapped to a structure: the CTO does the
game hookup (and hides `Scaffold` and `Rubble`).

`node tools/unity/run.mjs` on Unity 6000.3.24f1 (no `--push`), run once for the four wave 3 buildings: all 7 steps pass (tests 23 of 25
passed, 2 skipped, 0 failed; playtests 3 of 3), Unity and Oracle rows `1 | elimination | 6314 | 2581276989`.
`node tools/check-assets.mjs`: OK.
