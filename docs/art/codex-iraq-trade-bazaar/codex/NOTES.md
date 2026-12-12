# Iraq Trade Bazaar

The finished camp uses `Base` and `Net`. For setup, show only `Scaffold`. For destruction, show only `Rubble`. The alternate meshes occupy the same site, so a general glTF viewer with every node enabled will show them superimposed.

## Verified GLB

Blender 5.3.1 re-imported the binary in a fresh process. The file is **2,589,068 bytes** (2.589 MB). All geometry uses one Blender unit per tile.

| Node | Parent | Triangles |
|---|---|---:|
| IraqTradeBazaar | none | 0 |
| Base | IraqTradeBazaar | 7,700 |
| Net | IraqTradeBazaar | 2,488 |
| DropOff | IraqTradeBazaar | 0 |
| Scaffold | IraqTradeBazaar | 2,231 |
| Rubble | IraqTradeBazaar | 2,637 |
| **Total** | | **15,056** |

The playable pair totals 10,188 triangles. The root is an empty at ground centre (0, 0, 0). The front faces Blender −Y and glTF +Z. The empty `DropOff` is at Blender (0.904, -0.871, 0), or glTF (0.904, 0, 0.871), at ground height in the middle of the unloading pad.

| State | Width × depth × height in tiles | Blender bounds (min to max) |
|---|---|---|
| All nodes | 3 × 3 × 1.2450 | (-1.5, -1.5, 0.0) to (1.5, 1.5, 1.245) |
| Finished | 3 × 3 × 1.2450 | (-1.5, -1.5, 0.0) to (1.5, 1.5, 1.245) |
| Setup | 3 × 3 × 0.7441 | (-1.5, -1.5, 0.0) to (1.5, 1.5, 0.744119) |
| Destroyed | 3 × 3 × 0.3835 | (-1.5, -1.5, 0.0) to (1.5, 1.5, 0.383545) |

## Surfaces

`Canvas` and `TeamColor` share one 2048 × 2048 JPEG atlas baked in Python at quality 88. Matching cargo, panels and alternate states reuse UV islands. `Net` uses a 512 × 512 PNG with alpha masking. Both images have a bufferView and neither has a URI. All three materials have matte roughness. No cameras, lights or animation are included in the GLB.

The mid-grey awning and truck fabric covers approximately 9.1% of the finished plan at a 300 × 300 overhead sample resolution, including visibility through the open net. The previews show the untinted fabric. The game supplies the team tint and switches states. No texture fallback was needed.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_trade_bazaar.py` in this folder. The script generates the atlas and meshes, exports the binary, renders both PNGs with the same 50° camera and launches the re-import check. The extra desert terrain and sun appear only in the previews. The left view in `preview-states.png` shows setup and the right view shows destruction.
