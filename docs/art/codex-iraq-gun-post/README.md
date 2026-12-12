# Iraq Gun Post (field gun emplacement), made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-11. Part of the Iraq building set (`docs/art/briefs/iraq-buildings-plan.md`). Brief:
`docs/art/briefs/iraq-gun-post.md`, written from the Iraq Headquarters brief. Made the same way as the Iraq Headquarters
(`docs/art/codex-iraq-hq/README.md`).

## How it was made

- Codex CLI 0.177.1 (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh.
- Command, run from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-game.png -i ref-hq.png \
    - < docs/art/briefs/iraq-gun-post.md
  ```

  `ref-game.png` is a screenshot of the Unity build; `ref-hq.png` is `docs/art/codex-iraq-hq/views/front34.png`.
- Codex wrote `build_gun_post.py` (only `bpy`, `mathutils` and the Python standard library; it writes only in its
  own folder; any `subprocess` call only starts Blender again on the same script to check the export), ran Blender
  5.3.1 headless, re-imported its GLB and wrote `NOTES.md`. Copies are in `codex/`.

## Cost

| | |
|---|---|
| Runs | 1 |
| Wall time | 21 minutes |
| Tokens | 3.91 M input (3.85 M of them cached), 32.1 k output (7.1 k reasoning) |

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 6,000–12,000, all nodes | 11,883 (finished post 8,122; Scaffold 1,735; Rubble 2,026) |
| Footprint | 2.0 × 2.0 exact | 2.000 × 2.000 |
| Height | the parapet about 0.35, the gun shield and net about 0.6–1.0; the barrel stays below 1.0. | 0.759 |
| Front | glTF +Z | +Z: the barrel at rest and the unloading pad |
| Nodes | as in the brief | Base, DropOff, Net, Rubble, Scaffold, Gun, Turret |
| Materials | ≤ 6, one `TeamColor` | Ground, Canvas, Metal, Paint, Net, TeamColor |
| File | under 5 MB | 2.30 MB |

`TeamColor` is on a plain recognition cloth on the net and a canvas roll on the gun trails, about 11 % of the structure seen from above (Codex's measure). States: show everything except `Scaffold` and `Rubble` for the finished building; `Scaffold` alone
while it is built; `Rubble` alone when it is destroyed. glTF has no "hidden" flag, so the game must hide them.
`DropOff` is an empty at the centre of the unloading pad at the front-right corner. `Turret` (turntable, carriage, wheels, shield) yaws about its vertical axis; `Gun` (barrel, recoil cylinder, muzzle brake) is a child of `Turret` and pitches about the trunnion axis. In models.json the turret is named, like the tanks.

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view, of the finished building (`render_views.py`
  hides `Scaffold` and `Rubble`).
- `side-by-side/`: the building (2.0 tiles) next to the Iraq Headquarters (4.0) at game size.
- `codex/preview.png`: Codex's own render; `codex/preview-states.png`: `Scaffold` and `Rubble`.

## Verdict

A round sandbagged gun pit on an earth berm with a towed field gun (split trails, two wheels, a twin-plate shield, a long barrel with a muzzle brake) on a steel turntable, ammunition crates and shells against the parapet, and a camouflage net over the back half only. The barrel and the sandbag ring are the two shapes that read from far away. Low (0.76). The gun shield plates are a little blocky. Scaffold (half-dug pit, the gun limbered) and Rubble (breached ring, the gun knocked off its turntable) read clearly.

## In the game

Listed in `unity/Assets/Rts/Models/models.json` as `iraq-gun-post-codex` (`lengthTiles` 2.0, `yawDegrees` 0,
`teamMaterials` ["TeamColor"]) and in the ledger with licence `own`. It is not mapped to a structure: the CTO does the
game hookup (and hides `Scaffold` and `Rubble`).

`node tools/unity/run.mjs` on Unity 6000.3.24f1 (no `--push`), run once for the four wave 2 buildings: all 7 steps pass (tests 23 of 25
passed, 2 skipped, 0 failed; playtests 3 of 3), Unity and Oracle rows `1 | elimination | 6314 | 2581276989`.
`node tools/check-assets.mjs`: OK.
