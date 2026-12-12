# Iraq Motor Pool (vehicle workshop camp), made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-11. Part of the Iraq building set (`docs/art/briefs/iraq-buildings-plan.md`). Brief:
`docs/art/briefs/iraq-motor-pool.md`, written from the Iraq Headquarters brief. Made the same way as the Iraq Headquarters
(`docs/art/codex-iraq-hq/README.md`).

## How it was made

- Codex CLI 0.177.1 (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh.
- Command, run from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-game.png -i ref-hq.png \
    - < docs/art/briefs/iraq-motor-pool.md
  ```

  `ref-game.png` is a screenshot of the Unity build; `ref-hq.png` is `docs/art/codex-iraq-hq/views/front34.png`.
- Codex wrote `build_motor_pool.py` (only `bpy`, `mathutils` and the Python standard library; it writes only in its
  own folder; any `subprocess` call only starts Blender again on the same script to check the export), ran Blender
  5.3.1 headless, re-imported its GLB and wrote `NOTES.md`. Copies are in `codex/`.

## Cost

| | |
|---|---|
| Runs | 1 |
| Wall time | 21 minutes |
| Tokens | 4.24 M input (4.16 M of them cached), 32.5 k output (5.2 k reasoning) |

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 8,000–16,000, all nodes | 15,830 (finished pool 9,680; Scaffold 3,008; Rubble 3,142) |
| Footprint | 3.0 × 3.0 exact | 3.000 × 3.000 |
| Height | the sandbags about 0.3, the shelter roof 1.0–1.4, the crane jib tip up to 1.6. | 1.450 |
| Front | glTF +Z | +Z: the vehicle exit under the shelter and the unloading pad |
| Nodes | as in the brief | Base, Crane, DropOff, Net, Rubble, Scaffold |
| Materials | ≤ 6, one `TeamColor` | Canvas, Ground, Paint, TeamColor, Net |
| File | under 5 MB | 2.41 MB |

`TeamColor` is on the roof and side valances of the shelter and a recognition cloth on the net, about 10 % of the net in plan (Codex's measure). States: show everything except `Scaffold` and `Rubble` for the finished building; `Scaffold` alone
while it is built; `Rubble` alone when it is destroyed. glTF has no "hidden" flag, so the game must hide them.
`DropOff` is an empty at the centre of the unloading pad at the front-right corner. `Crane` (the slewing base and jib on the crane truck) turns about its vertical axis; its origin is at glTF (0.974, 0.354, -0.363), on the truck bed.

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view, of the finished building (`render_views.py`
  hides `Scaffold` and `Rubble`).
- `side-by-side/`: the building (3.0 tiles) next to the Iraq Headquarters (4.0) at game size.
- `codex/preview.png`: Codex's own render; `codex/preview-states.png`: `Scaffold` and `Rubble`.

## Verdict

A wide open-sided steel shelter with a camouflage-net roof over two drive-up steel ramps and an inspection pit, a 6×6 crane truck with its jib raised, tool containers with a tyre rack, fuel drums, sandbag walls at the back and sides, and an open front for the vehicles. It reads as a field workshop of the same army and stays lower than the HQ (1.45). The crane truck cab has blue-tinted windows, the only cool colour in the set. Scaffold (frame half up, trusses and the rolled net on the ground) and Rubble (collapsed frame, burnt crane truck) read clearly.

## In the game

Listed in `unity/Assets/Rts/Models/models.json` as `iraq-motor-pool-codex` (`lengthTiles` 3.0, `yawDegrees` 0,
`teamMaterials` ["TeamColor"]) and in the ledger with licence `own`. It is not mapped to a structure: the CTO does the
game hookup (and hides `Scaffold` and `Rubble`).

`node tools/unity/run.mjs` on Unity 6000.3.24f1 (no `--push`), run once for the four wave 2 buildings: all 7 steps pass (tests 23 of 25
passed, 2 skipped, 0 failed; playtests 3 of 3), Unity and Oracle rows `1 | elimination | 6314 | 2581276989`.
`node tools/check-assets.mjs`: OK.
