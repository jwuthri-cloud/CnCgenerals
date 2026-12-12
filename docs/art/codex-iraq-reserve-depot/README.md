# Iraq Reserve Depot (fortified reserve vehicle depot), made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-11. Part of the Iraq building set (`docs/art/briefs/iraq-buildings-plan.md`). Brief:
`docs/art/briefs/iraq-reserve-depot.md`, written from the Iraq Headquarters brief. Made the same way as the Iraq Headquarters
(`docs/art/codex-iraq-hq/README.md`).

## How it was made

- Codex CLI 0.177.1 (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh.
- Command, run from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-game.png -i ref-hq.png \
    - < docs/art/briefs/iraq-reserve-depot.md
  ```

  `ref-game.png` is a screenshot of the Unity build; `ref-hq.png` is `docs/art/codex-iraq-hq/views/front34.png`.
- Codex wrote `build_reserve_depot.py` (only `bpy`, `mathutils` and the Python standard library; it writes only in its
  own folder; any `subprocess` call only starts Blender again on the same script to check the export), ran Blender
  5.3.1 headless, re-imported its GLB and wrote `NOTES.md`. Copies are in `codex/`.

## Cost

| | |
|---|---|
| Runs | 1 |
| Wall time | 22 minutes |
| Tokens | 5.21 M input (5.15 M of them cached), 35.6 k output (6.4 k reasoning) |

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 12,000–20,000, all nodes | 19,645 (finished depot 12,188; Scaffold 3,442; Rubble 4,015) |
| Footprint | 4.0 × 4.0 exact | 4.000 × 4.000 |
| Height | the berms about 0.3–0.4, the sheds 1.0–1.6, the mast up to 2.8. | 2.785 |
| Front | glTF +Z | +Z: the open ends of the three sheds, six steel ramps, and the unloading pad |
| Nodes | as in the brief | Base, DropOff, Net, Nets, Rubble, Scaffold |
| Materials | ≤ 6, one `TeamColor` | Ground, Canvas, Metal, Paint, TeamColor, Net |
| File | under 5 MB | 3.06 MB |

`TeamColor` is on three saddle panels across the shed roofs and two small recognition cloths, about 9 % of the footprint in plan (Codex's measure). States: show everything except `Scaffold` and `Rubble` for the finished building; `Scaffold` alone
while it is built; `Rubble` alone when it is destroyed. glTF has no "hidden" flag, so the game must hide them.
`DropOff` is an empty at the centre of the unloading pad at the front-right corner. `Nets` holds the three front net curtains, with one pivot at glTF (-0.090, 1.148, 1.088) on the top front edge of the sheds; scale it in local Y to roll the curtains up. The static `Net` holds the roofs and sides.

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view, of the finished building (`render_views.py`
  hides `Scaffold` and `Rubble`).
- `side-by-side/`: the building (4.0 tiles) next to the Iraq Headquarters (4.0) at game size.
- `codex/preview.png`: Codex's own render; `codex/preview-states.png`: `Scaffold` and `Rubble`.

## Verdict

Three long arched sheds side by side under camouflage nets on steel frames, with the dim shapes of tanks inside, steel ramps out at the front, earth berms topped with sandbags around the back and sides, and a tall guyed lattice mast with antenna arms and a dish (2.79 high) at the back-left corner. It is the most striking silhouette of the set: the biggest mass, the highest mast, heavy berms. Still a field depot: no concrete, no sci-fi. The right-hand ramp runs to the edge of the unloading pad. Scaffold (frames half up, net rolls) and Rubble (collapsed frames, burnt tank hulks, the mast down) read clearly.

## In the game

Listed in `unity/Assets/Rts/Models/models.json` as `iraq-reserve-depot-codex` (`lengthTiles` 4.0, `yawDegrees` 0,
`teamMaterials` ["TeamColor"]) and in the ledger with licence `own`. It is not mapped to a structure: the CTO does the
game hookup (and hides `Scaffold` and `Rubble`).

`node tools/unity/run.mjs` on Unity 6000.3.24f1 (no `--push`), run once for the four wave 3 buildings: all 7 steps pass (tests 23 of 25
passed, 2 skipped, 0 failed; playtests 3 of 3), Unity and Oracle rows `1 | elimination | 6314 | 2581276989`.
`node tools/check-assets.mjs`: OK.
