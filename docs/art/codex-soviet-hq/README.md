# Soviet Headquarters (command bunker), made by Codex (GPT-6.2 Astra) in Blender

Date: 2026-12-11. One building, the Soviet HQ, from the brief `docs/art/briefs/soviet-hq.md`. It is one of the four
Headquarters that pilot the style of the new buildings. The method is the one of the Soviet tank
(`docs/art/codex-soviet-tank/README.md`).

## How it was made

- Codex CLI 0.176.0-alpha.10 (the copy inside the ChatGPT app), model `gpt-6.2-astra`, reasoning effort `xhigh`,
  `-s workspace-write`, run from an empty folder outside git. Three reference pictures: an in-game close-up of
  the desert look, and Codex's renders of the Soviet tank and the Soviet Ore Carrier.
- One run, about 17 minutes. It wrote `build_hq.py` (only `bpy` and the Python standard library; its one
  subprocess starts Blender again to re-import and audit the GLB; it writes only in its own folder), ran headless
  Blender 5.3.1, and wrote `NOTES.md`. Copies are in `codex/`.
- Tokens: 3.89 M input (3.84 M of them cached), 36.5 k output (9.9 k reasoning).

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles (all nodes) | 12,000–20,000 | 19,736 (Building 10,368, Door 756, Fan 220, Radar 748, Scaffold 3,176, Rubble 4,468) |
| Footprint | 4 × 4 exact | 4.000 × 4.000, centred on the origin |
| Height | 1.5–2.5 | 2.262 (the stack rim) |
| Front | glTF +Z | +Z (the blast door and its apron) |
| Nodes | SovietHQ, Building, Door, Fan, Radar, Scaffold, Rubble | the same; Door, Fan and Radar are children of Building |
| Materials | ≤ 6, one `TeamColor` | Concrete, Steel, Dark, Earth, Glass, TeamColor |
| Textures | one set, JPEG | one 2048² base colour, JPEG; roughness is per material |
| File | under 4 MB | 1.86 MB |

A sloped concrete bunker with a roof command cupola (armoured glass band), a turning radar on the roof, a banded
generator stack at the rear corner with a fan in its mouth, a blast-door vehicle exit with a ribbed apron on the
front, and a ribbed unloading bay with a grate on the right side. `TeamColor` covers the cupola roof, the stack
bands and a side panel (13.5 % of the top view).

Moving parts: `Door` (origin on its slide line; it drops into a floor pocket), `Fan` and `Radar` (origins on their
spin axes). `Scaffold` (formwork and scaffolding) and `Rubble` (broken slabs, rebar, the toppled stack) are on the
same origin and inside the building's box, so they do not change the scale.

## Pictures

- `views/`: front three-quarter, side, top and the 50° game view, without `Scaffold` and `Rubble`
  (`tools/art/render_views.py` now leaves those two nodes out).
- `side-by-side/`: the HQ at 4 tiles next to the Soviet tank (`soviet-tank-codex`, 2.8 tiles).
- `codex/preview.jpg`, `codex/preview_scaffold.jpg`, `codex/preview_rubble.jpg`: Codex's renders of the three
  states.

## In the game

Recorded in `unity/Assets/Rts/Models/models.json` as `soviet-hq-codex` (no `lengthTiles`: a structure is scaled to
its footprint, 4 tiles for the headquarters; `teamMaterials` `["TeamColor"]`) and in the ledger with licence
`own`. It is **not mapped** in `units.json`.

In-game check (not committed as a mapping): with `headquarters` pointed at the HQ for one round of the steps open,
setup, models, shot, match and playtests (all pass), the model row shows it at 4.000 × 2.262 × 4.000 tiles,
textured, with the army colour on the `TeamColor` panels: `in-game/model-row-hq.jpg`.

Not done (for the hookup): the game draws every node, so `Scaffold` and `Rubble` are drawn too; they sit inside
the walls and do not show, but the hookup must hide them and show them for construction and destruction. The game
does not drive `Door`, `Fan` or `Radar` yet.

The full round on this commit, with nothing mapped: pass, tests 23 of 25 (2 skipped), playtests 3 of 3, oracle row
`1 | elimination | 6314 | 2581276989` equal. `node tools/check-assets.mjs`: OK.
