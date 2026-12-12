# China harvester ("Ore Loader"), made by Codex (GPT-6.2 Astra) in Blender

Date: 2026-12-11. One model, the China harvester ("Ore Loader": small load, cheap, quick to fill), from the brief
`docs/art/briefs/china-harvester.md`. It is made the same way as the China line tank
(`docs/art/codex-china-tank/README.md`) and matches its style.

## How it was made

- Codex CLI 0.176.0-alpha.10, the copy inside the ChatGPT app, on `gpt-6.2-astra`, reasoning effort `xhigh`,
  from an empty folder outside git:

  ```
  codex exec --ignore-user-config -m gpt-6.2-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" \
    -s workspace-write -C run2 --skip-git-repo-check --json - < docs/art/briefs/china-harvester.md
  ```

- The first run stopped on the subscription usage limit after 3 minutes, with no model. The second run (16 minutes)
  finished on its own, with its own checks passing. No hand fix was needed.
- Codex wrote `codex/build_harvester.py` (1,098 lines, only `bpy`, `mathutils` and the Python standard library; the
  only `subprocess` call starts Blender again on the same script to check the export). It writes only into its own
  folder. `codex/NOTES.md` is its report and `codex/preview.png` its own render (hard noon sun, desert ground).
- Rebuild: `blender -b --factory-startup --python build_harvester.py`, run from the folder of the script.

## Result (checked with the game's reader, `node tools/art/inspect-glb.mjs`)

| Check | Brief | Result |
|---|---|---|
| Triangles | 8,000–14,000 | 13,922 (Body 3,666, 4 wheels 1,516 each, Scoop 1,928, Bin 1,084, Load 1,180) |
| Size (glTF x, y, z) | 0.95 × ~0.8 × 1.8 | 0.950 × 0.801 × 1.803 |
| Front | glTF +Z | +Z: the scoop is at the +Z end |
| Pivot | ground centre | x ±0.475, z −0.903…0.900, bottom at y 0 |
| Nodes | OreLoader, Body, Wheels, Bin, Load (child of Bin), Scoop | OreLoader/Body, OreLoader/Wheel_FL/FR/RL/RR, OreLoader/Bin, Bin/Load, OreLoader/Scoop |
| Pivots | Bin on its back hinge, Scoop on the arm pivot | Bin hinge Blender (0, 0.783, 0.389); Scoop pivot (0, −0.044, 0.446); both turn about local X |
| Materials | ≤ 6, one `TeamColor` | Ore, Paint, TeamColor, Dark, Metal, Glass |
| Textures | one 2048 JPEG, in a `bufferView`, no `uri` | one 2048² JPEG base-colour atlas (799 kB) in buffer view 4, no `uri`; no roughness map |
| File | under 3 MB | 1.60 MB |

The reader drops the sampler settings and the clearcoat, transmission and IOR extensions on the crystal material
(warnings, not errors).

## Pictures

- `views/`: front three-quarter, side, top, and the 50° game view, at 1.8 tiles long.
- `side-by-side/`: the Ore Loader (1.8 tiles) next to the USA Codex harvester from `efec4ab`
  (`public/assets/models/harvester-codex/harvester.glb`, 2.2 tiles). Both face the same way.
- `codex/preview.png`: Codex's own render.

## Verdict

It reads as a compact, light wheeled loader: a short cab-forward body with a ribbed roof, a wide front scoop on two
arms, a small tipping hopper at the back with a heap of teal crystals, four big off-road wheels, an exhaust stack, an
air filter, steps and tool boxes. It is clearly smaller and lighter than the USA harvester, and the load is visibly
smaller. The paint is the line tank's pale sand-grey with brown and olive blotches, with dust in the hopper and on the
lower body. No hazard stripes, no emblem or text. It does not look like a toy.

Weak points: as on the tank, the base is pale under a neutral light, and the camouflage blotches are soft. The
`TeamColor` parts (roof stampings and hopper side covers, 11.5% of the top view) are plain grey until the game tints
them.

## In the game

Added as `china-harvester-codex` in `unity/Assets/Rts/Models/models.json` (`lengthTiles` 1.8, `yawDegrees` 0,
`teamMaterials` ["TeamColor"]) and in `public/assets/ledger.json` (licence `own`). It is not mapped in `units.json`:
the game has one shared harvester unit with no faction. Map it when the game has a China harvester unit.
