# Soviet Breakthrough Tank, made by Codex (GPT-6.2 Astra) in Blender

Date: 2026-12-11. One model, the Soviet heavy tank, from the brief `docs/art/briefs/soviet-tank.md`. The method is
the one of the harvester pilot (`docs/art/pilot-codex-harvester/README.md`).

## How it was made

- Codex CLI 0.176.0-alpha.10 (the copy inside the ChatGPT app), model `gpt-6.2-astra`, reasoning effort `xhigh`,
  `-s workspace-write`, run from an empty folder outside git. One reference picture: an in-game close-up of the
  current desert look.
- Run 1 stopped after 8 minutes on the ChatGPT usage limit (shared with other Codex runs), after it had written a
  draft script that it never ran to the end.
- Run 2 (11 minutes) got the same brief plus a note to read and reuse that draft. It wrote `build_tank.py`
  (only `bpy` and the Python standard library; its one subprocess starts Blender again to re-import and check the
  GLB), ran headless Blender 5.3.1 about 10 times, and wrote `NOTES.md`. Copies are in `codex/`.
- Run 2 tokens: 2.41 M input (2.34 M of them cached), 22.2 k output (11.2 k reasoning).

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 12,000–22,000 | 21,896 |
| Size (glTF x, y, z) | 1.3 × ~0.9 × 3.0 | 1.310 × 0.898 × 3.000 |
| Front | glTF +Z | +Z (gun at +Z) |
| Pivot | ground centre of hull and tracks | z −1.305…1.695: the hull is centred, the gun overhangs the front |
| Nodes | SovietTank, Hull, Tracks, Turret, Turret/Gun | the same |
| Materials | ≤ 6, one `TeamColor` | Paint, TeamColor, Metal, Dark, Wood, Glass |
| Textures | one set, JPEG | one 2048² base colour and one 1024² roughness-metalness map, both JPEG |
| File | under 4 MB | 1.91 MB |

`TeamColor` covers the turret shoulder plates, the rear stowage lid and the side-skirt panels (19 % of the top
view). The reader drops the metallic-roughness texture (a warning; the Unity build reads it through glTFast).

## Pictures

- `views/`: front three-quarter, side, top and the 50° game view.
- `side-by-side/`: the tank at 2.8 tiles next to the Abrams of the game (`abrams-gsr19891`, 2.3 tiles).
- `codex/preview.jpg`: Codex's own render on a desert ground.

## In the game

Recorded in `unity/Assets/Rts/Models/models.json` as `soviet-tank-codex` (`lengthTiles` 2.8, `turret` `Turret`,
`teamMaterials` `["TeamColor"]`) and in the ledger with licence `own`. It is **not mapped** in `units.json`: the
game has no Soviet unit yet, and the one tank type (`vehicle_tank`) is the USA Abrams.

Not done: the gun elevation (the `Gun` node) is not driven by the game; the contact shading is baked with the
turret facing forward.

In-game check (not committed as a mapping): with `vehicle_tank` pointed at the tank for one round of the steps open,
setup, models, shot, match and playtests (all pass), the model row shows it textured, with the army colour on the
`TeamColor` panels and the turret and gun along the front: `in-game/model-row-tank.jpg` (crop of the model row).
The full round on this commit, with the mapping back to the Abrams: pass, tests 23 of 25 (2 skipped), playtests
3 of 3, oracle row `1 | elimination | 6314 | 2581276989` equal.
