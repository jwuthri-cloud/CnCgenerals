# Iraq Infantry Camp

Blender 5.3.1 re-imported `infantry-camp.glb` in a fresh background process. The file is **2,526,744 bytes** (2.527 MB) and contains **15,140 triangles** across all states. The finished camp draws 8,316 triangles.

| Node | Parent | Triangles |
| --- | --- | ---: |
| IraqInfantryCamp | — | 0 |
| Base | IraqInfantryCamp | 7,419 |
| Net | IraqInfantryCamp | 897 |
| DropOff | IraqInfantryCamp | 0 |
| Scaffold | IraqInfantryCamp | 3,098 |
| Rubble | IraqInfantryCamp | 3,726 |

## Dimensions and placement

One Blender unit is one tile. Both the complete file and the finished camp span **3.000 × 3.000 × 1.136** tiles in Blender XYZ. Both bounds run from (−1.500, −1.500, 0) to (1.500, 1.500, 1.136). Scaffold reaches 1.026 tiles and Rubble reaches 0.395. Each has the same square footprint.

The root pivot is at (0, 0, 0). The entrance faces Blender −Y and glTF +Z. DropOff is at glTF (0.910, 0, 0.962), on the ground at the centre of the 0.800 × 0.800 unloading pad. The low approach edge faces the road. The personnel gap is about 0.60 tiles wide.

## Display states

Show Base and Net together when complete. Show Scaffold alone during construction or Rubble alone after destruction. The meshes overlap intentionally. The GLB stores all states, so a general viewer can show them simultaneously. The state preview shows construction on the left and destruction on the right.

## Materials and textures

The five materials are Canvas, Ground, Net, Paint, TeamColor. TeamColor uses neutral grey on the forward roof bays and one awning panel. These faces project to 0.995 square tiles (11.1% of the footprint before occlusion).

The procedural bake uses a single UV channel with shared islands for repeated parts. A 2048 × 2048 JPEG at quality 88 stores the base colour, seams, dust, streaking, tyre tracks and wear. A 512 × 512 RGBA PNG supplies the cutout net with glTF MASK alpha. Both images have embedded buffer views and neither has a URI. The file contains no cameras, lights or animations.

## Rebuild and limitations

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_infantry_camp.py` in this folder. The script builds the textures and geometry, exports, checks the result in another Blender process and renders both previews. No external assets or add-ons are needed.

The weathering is baked into base colour. The ground beyond the footprint and the noon lighting are preview-only. The game controls state visibility and team tint. Those behaviours have been checked through the asset data and previews only, without running the game.
