# Iraq Jet Apron (dispersed jet apron), made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-11. Part of the Iraq building set (`docs/art/briefs/iraq-buildings-plan.md`). Brief:
`docs/art/briefs/iraq-jet-apron.md`, written from the Iraq Headquarters brief. Made the same way as the Iraq Headquarters
(`docs/art/codex-iraq-hq/README.md`).

## How it was made

- Codex CLI 0.177.1 (the copy inside the ChatGPT app), model `gpt-6.3-astra`, reasoning effort xhigh.
- Command, run from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-game.png -i ref-hq.png \
    - < docs/art/briefs/iraq-jet-apron.md
  ```

  `ref-game.png` is a screenshot of the Unity build; `ref-hq.png` is `docs/art/codex-iraq-hq/views/front34.png`.
- Codex wrote `build_jet_apron.py` (only `bpy`, `mathutils` and the Python standard library; it writes only in its
  own folder; any `subprocess` call only starts Blender again on the same script to check the export), ran Blender
  5.3.1 headless, re-imported its GLB and wrote `NOTES.md`. Copies are in `codex/`.

## Cost

| | |
|---|---|
| Runs | 1 |
| Wall time | 17 minutes |
| Tokens | 3.32 M input (3.24 M of them cached), 30.3 k output (5.3 k reasoning) |

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 12,000–20,000, all nodes | 19,680 (finished apron 12,240; Scaffold 3,709; Rubble 3,731) |
| Footprint | 4.0 × 4.0 exact | 4.000 × 4.000 |
| Height | the blast walls about 0.3, the net frames and the tent hangar up to 1.6, the mast up to 2.2. | 2.056 |
| Front | glTF +Z | +Z: the open fronts of the four pads and the unloading pad |
| Nodes | as in the brief | Base, DropOff, Net, Pad1, Pad2, Pad3, Pad4, Rubble, Scaffold |
| Materials | ≤ 6, one `TeamColor` | Canvas, Ground, Metal, Paint, TeamColor, Net |
| File | under 5 MB | 2.48 MB |

`TeamColor` is on the roof of the tent hangar and a recognition cloth on the back-left net, about 8 % of the footprint in plan (Codex's measure). States: show everything except `Scaffold` and `Rubble` for the finished building; `Scaffold` alone
while it is built; `Rubble` alone when it is destroyed. glTF has no "hidden" flag, so the game must hide them.
`DropOff` is an empty at the centre of the unloading pad at the front-right corner. No moving parts. The jet pads are unrotated empties at ground height, facing the front, at glTF `Pad1` (-1.245, 0, 0.80), `Pad2` (0.225, 0, 0.80), `Pad3` (-1.245, 0, -0.78), `Pad4` (0.225, 0, -0.78); `DropOff` is at (1.48, 0, 1.47).

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view, of the finished building (`render_views.py`
  hides `Scaffold` and `Rubble`).
- `side-by-side/`: the building (4.0 tiles) next to the Iraq Headquarters (4.0) at game size.
- `codex/preview.png`: Codex's own render; `codex/preview-states.png`: `Scaffold` and `Rubble`.

## Verdict

Four square pads of perforated steel matting on packed earth in a 2 × 2 grid, each with a sandbag blast wall on three sides and a camouflage net drawn over its back half, open to the front. On the right: an arched tent hangar, a box-body control truck with a telescopic mast (2.06 high), two fuel bladders inside a sandbag berm, and the rimmed unloading pad at the front-right. As wide as the HQ but flatter; the pads stay clear for the jets. Scaffold (matting in stacks, frames half up) and Rubble (buckled matting, a burnt truck) read clearly.

## In the game

Listed in `unity/Assets/Rts/Models/models.json` as `iraq-jet-apron-codex` (`lengthTiles` 4.0, `yawDegrees` 0,
`teamMaterials` ["TeamColor"]) and in the ledger with licence `own`. It is not mapped to a structure: the CTO does the
game hookup (and hides `Scaffold` and `Rubble`).

`node tools/unity/run.mjs` on Unity 6000.3.24f1 (no `--push`), run once for the four wave 3 buildings: all 7 steps pass (tests 23 of 25
passed, 2 skipped, 0 failed; playtests 3 of 3), Unity and Oracle rows `1 | elimination | 6314 | 2581276989`.
`node tools/check-assets.mjs`: OK.
