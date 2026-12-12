# Soviet Ore Carrier, made by Codex (GPT-6.2 Astra) in Blender

Date: 2026-12-11. One model, the Soviet harvester, from the brief `docs/art/briefs/soviet-harvester.md`. The method
is the one of the Soviet tank (`docs/art/codex-soviet-tank/README.md`) and the harvester pilot
(`docs/art/pilot-codex-harvester/README.md`).

## How it was made

- Codex CLI 0.176.0-alpha.10 (the copy inside the ChatGPT app), model `gpt-6.2-astra`, reasoning effort `xhigh`,
  `-s workspace-write`, run from an empty folder outside git. Two reference pictures: an in-game close-up of the
  current desert look and Codex's render of the Soviet tank, so the two match.
- Run 1 stopped after 3 minutes on the ChatGPT usage limit, after it had written a draft script.
- Run 2 (about 14 minutes) got the same brief plus a note to read and reuse that draft. It wrote
  `build_harvester.py` (only `bpy` and the Python standard library; its one subprocess starts Blender again to
  re-import and check the GLB; it writes only in its own folder), ran headless Blender 5.3.1, and wrote `NOTES.md`.
  Copies are in `codex/`.
- Run 2 tokens: 2.39 M input (2.35 M of them cached), 36.8 k output (14.3 k reasoning).

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 10,000–18,000 | 17,838 |
| Size (glTF x, y, z) | ~1.35 × 1.15–1.3 × 2.6 | 1.358 × 1.254 × 2.600 |
| Front | glTF +Z | +Z (collector at +Z) |
| Pivot | ground centre | z −1.3…1.3, y 0…1.254 |
| Nodes | Harvester, Body, wheels or tracks, Bin, Bin/Load, Scoop | Harvester, Body, Wheels (tracks), Bin, Bin/Load, Scoop |
| Materials | Paint, Metal, Dark, Glass, Ore, TeamColor | the same |
| Textures | one set, JPEG | one 2048² base colour and one 1024² roughness-metalness map, both JPEG |
| File | under 3 MB | 2.24 MB |

Tracked, six road wheels a side, armoured cab with slit windows, an armoured hopper of raw ore with muted
blue-green crystals, and a toothed collector at the front. `Bin` hinges at its rear edge and carries `Load`;
`Scoop` hinges at the front of the hull. `TeamColor` covers the cab plating, the hopper shoulders and the side
inserts (17.8 % of the top view). The reader drops the metallic-roughness texture (a warning; the Unity build reads
it through glTFast).

## Pictures

- `views/`: front three-quarter, side, top and the 50° game view.
- `side-by-side/`: the Ore Carrier at 2.6 tiles next to the USA Codex harvester of the pilot
  (`harvester-codex`, commit `efec4ab`, 2.2 tiles).
- `codex/preview.jpg`: Codex's own render.

## In the game

Recorded in `unity/Assets/Rts/Models/models.json` as `soviet-harvester-codex` (`lengthTiles` 2.6,
`teamMaterials` `["TeamColor"]`) and in the ledger with licence `own`. It is **not mapped** in `units.json`: the
`harvester` type stays on the current truck.

Not done: the game does not drive the `Bin` tip, the `Load` visibility or the `Scoop`; the contact shading is baked
with the bin down.

In-game check (not committed as a mapping): with `harvester` pointed at the Ore Carrier for one round of the steps
open, setup, models, shot, match and playtests (all pass), the model row shows it textured, with the army colour on
the `TeamColor` panels and the collector toward the front: `in-game/model-row-harvester.jpg` (crop of the model
row, next to the Humvee and the Abrams). The full round on this commit, with the mapping back to the truck: pass,
tests 23 of 25 (2 skipped), playtests 3 of 3, oracle row `1 | elimination | 6314 | 2581276989` equal.
