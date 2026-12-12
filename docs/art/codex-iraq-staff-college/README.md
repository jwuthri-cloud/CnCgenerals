# Iraq Staff College (command and signals tech camp), made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-11. Part of the Iraq building set (`docs/art/briefs/iraq-buildings-plan.md`). Brief:
`docs/art/briefs/iraq-staff-college.md`, written from the Iraq Headquarters brief. Made the same way as the Iraq Headquarters
(`docs/art/codex-iraq-hq/README.md`).

## How it was made

- Codex CLI 0.177.1 (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh.
- Command, run from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-game.png -i ref-hq.png \
    - < docs/art/briefs/iraq-staff-college.md
  ```

  `ref-game.png` is a screenshot of the Unity build; `ref-hq.png` is `docs/art/codex-iraq-hq/views/front34.png`.
- Codex wrote `build_staff_college.py` (only `bpy`, `mathutils` and the Python standard library; it writes only in its
  own folder; any `subprocess` call only starts Blender again on the same script to check the export), ran Blender
  5.3.1 headless, re-imported its GLB and wrote `NOTES.md`. Copies are in `codex/`.

## Cost

| | |
|---|---|
| Runs | 1 |
| Wall time | 21 minutes |
| Tokens | 4.61 M input (4.54 M of them cached), 38.2 k output (7.0 k reasoning) |

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 8,000–16,000, all nodes | 15,919 (finished camp 9,709; Scaffold 3,161; Rubble 3,049) |
| Footprint | 3.0 × 3.0 exact | 3.000 × 3.000 |
| Height | the sandbags about 0.3, the tents, trailers and nets 0.8–1.4, the mast up to 2.4. | 2.378 |
| Front | glTF +Z | +Z: the entrance gap and the unloading pad |
| Nodes | as in the brief | Base, Dish, DropOff, Net, Rubble, Scaffold |
| Materials | ≤ 6, one `TeamColor` | Canvas, Dark, Ground, Paint, TeamColor, Net |
| File | under 5 MB | 2.21 MB |

`TeamColor` is on tent panels and a plain cloth on the net, about 9–10 % of the site in plan (Codex's measure). States: show everything except `Scaffold` and `Rubble` for the finished building; `Scaffold` alone
while it is built; `Rubble` alone when it is destroyed. glTF has no "hidden" flag, so the game must hide them.
`DropOff` is an empty at the centre of the unloading pad at the front-right corner. `Dish` (the dish and its mount on the trailer) turns about its vertical axis; its origin is at glTF (-0.805, 0.378, 0.919), on the trailer bearing.

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view, of the finished building (`render_views.py`
  hides `Scaffold` and `Rubble`).
- `side-by-side/`: the building (3.0 tiles) next to the Iraq Headquarters (4.0) at game size.
- `codex/preview.png`: Codex's own render; `codex/preview-states.png`: `Scaffold` and `Rubble`.

## Verdict

A large map tent with one side rolled up over a map table, two olive and sand command tents, an office trailer, a satellite dish on a two-axle trailer, a generator, and a tall guyed lattice mast with antenna arms (2.38 high), under camouflage nets, inside sandbags with mud-brick sections. Smaller than the HQ, with the mast and dish making it the signals building of the set. The map on the table has faint coloured lines (no text). Scaffold and Rubble (the mast down, the dish off its trailer) read clearly.

## In the game

Listed in `unity/Assets/Rts/Models/models.json` as `iraq-staff-college-codex` (`lengthTiles` 3.0, `yawDegrees` 0,
`teamMaterials` ["TeamColor"]) and in the ledger with licence `own`. It is not mapped to a structure: the CTO does the
game hookup (and hides `Scaffold` and `Rubble`).

`node tools/unity/run.mjs` on Unity 6000.3.24f1 (no `--push`), run once for the four wave 3 buildings: all 7 steps pass (tests 23 of 25
passed, 2 skipped, 0 failed; playtests 3 of 3), Unity and Oracle rows `1 | elimination | 6314 | 2581276989`.
`node tools/check-assets.mjs`: OK.
