# Iraq Headquarters (deployable command camp), made by Codex (GPT-6.2 Astra) in Blender

Date: 2026-12-11. One of the four Headquarters that pilot the new building style. Brief:
`docs/art/briefs/iraq-hq.md`. Made the same way as the Iraq tank (`docs/art/codex-iraq-tank/README.md`).

## How it was made

- Codex CLI 0.176.0-alpha.10 (the copy inside the ChatGPT app), model `gpt-6.2-astra`, reasoning effort xhigh.
- Command, run from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.2-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run1 --skip-git-repo-check --json -i ref-game.png -i ref-tank.png \
    - < docs/art/briefs/iraq-hq.md
  ```

  `ref-game.png` is a screenshot of the Unity build; `ref-tank.png` is `docs/art/codex-iraq-tank/views/front34.png`.
- Codex wrote `build_hq.py` (only `bpy`, `mathutils` and the Python standard library; it writes only in its own
  folder; its one `subprocess` call starts Blender again on the same script to check the export), ran Blender 5.3.1
  headless, re-imported its GLB and wrote `NOTES.md`. Copies are in `codex/`.

## Cost

| | |
|---|---|
| Runs | 1 |
| Wall time | 18 minutes |
| Tokens | 3.32 M input (3.26 M of them cached), 40.2 k output (12.4 k reasoning) |

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 12,000–20,000, all nodes | 19,521 (finished camp 14,306; Scaffold 2,928; Rubble 2,287) |
| Footprint | 4.0 × 4.0 exact | 4.000 × 4.000 |
| Height | ~2.3 at the antenna tip | 2.301 (tents and net about 1.0–1.6) |
| Front | glTF +Z | +Z: the vehicle gap, the barrier and the unloading grate |
| Pivot | ground centre | centred, y from 0 |
| Nodes | IraqHQ; Base, Net, RadioTruck (Antenna, Dish), Barrier, Scaffold, Rubble | as asked |
| Materials | ≤ 7, one `TeamColor` | Paint, Metal, Canvas, Ground, Dark, TeamColor, Net |
| Textures | one set; a small alpha map for the net | one 2048² JPEG atlas (813 KB) and one 512² PNG for the net (275 KB); no roughness map |
| File | under 4 MB | 2.18 MB |

`TeamColor` is on tent roof bays and three plain cloth recognition panels, about 10 % of the visible top area
(Codex's measure). The reader drops `KHR_materials_specular` and the sampler settings (warnings, not errors).

Moving parts: `Antenna` pivots at its socket, `Dish` turns about its pedestal, `Barrier` lifts about its hinge.
States: show `Base`, `Net`, `RadioTruck` and `Barrier` for the finished building; `Scaffold` alone while it is
built; `Rubble` alone when it is destroyed. All three fill the same 4 × 4 footprint. glTF has no "hidden" flag, so
the file shows all three at once; the game must hide `Scaffold` and `Rubble` (or the others) itself.

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view, of the finished camp only (rendered from a copy
  of the file without `Scaffold` and `Rubble`).
- `side-by-side/`: the HQ (4.0 tiles) with the Iraq tank (2.2) and the Ore Runner (2.1) for scale.
- `codex/preview.png`: Codex's own render of the finished camp; `codex/preview-states.png`: `Scaffold` and `Rubble`.

## Verdict

It reads as a field command camp, not a building: one big sagging camouflage net on eight poles over two ridge
tents and a box-body radio truck with a tall whip antenna and a dish, a generator trailer, sandbag and mud-brick
walls, and an open front with a barrier pole and a grated ore pit on steel plates. The outline is low and flat and
looks as if it could be packed onto the trucks. The net reads as a net (cut-out scrim, with a dappled shadow).
No flags, no emblems, no text; a regular army camp. The scaffold state (tent frames, bundles, crates) and the rubble
state (collapsed canvas, the net in a heap, a burnt truck hulk) read clearly. Weathering is moderate: dusty ground
and canvas, but the vehicles are fairly clean.

## In the game

Listed in `unity/Assets/Rts/Models/models.json` as `iraq-hq-codex` (`lengthTiles` 4.0, `yawDegrees` 0,
`teamMaterials` ["TeamColor"]) and in the ledger with licence `own`. It is not mapped to a structure: the hookup
(and hiding `Scaffold` and `Rubble`) comes after the pilot is approved.

`node tools/unity/run.mjs` on Unity 6000.3.24f1 (no `--push`): all 7 steps pass (tests 23 of 25 passed, 2 skipped,
0 failed; playtests 3 of 3), oracle row `1 | elimination | 6314 | 2581276989` on both sides. `node tools/check-assets.mjs`:
OK. The game draws no Iraq structure, so there is no in-game picture yet.
