# Soviet Rotor Pad

Verified by importing `rotor-pad.glb` in a fresh Blender 5.3.1 process. The file contains **15,746 triangles** across all states and weighs **2,041,212 bytes** (2.041 MB).

The finished building uses 11,374 triangles. Its bounds and the combined bounds are identical. In Blender, the minimum is (−1.5, −1.5, 0) and the maximum is (1.5, 1.5, 1.815). One unit equals one tile. The pad surface is 0.39 high. The stack lip is 1.815 high.

## Scene graph

All positions in this table are **world coordinates**. Blender uses Z up with the front along −Y. The exported GLB uses Y up with the front along +Z. Every node has identity rotation and unit scale at rest.

| Node | Parent | Triangles | Blender origin | glTF origin |
| --- | --- | ---: | --- | --- |
| `SovietRotorPad` | — | 0 | (0, 0, 0) | (0, 0, 0) |
| `Building` | `SovietRotorPad` | 9,744 | (0, 0, 0) | (0, 0, 0) |
| `Door` | `Building` | 0 | (-1.091, 0.452, 0.4) | (-1.091, 0.4, -0.452) |
| `Door.Left` | `Door` | 644 | (-1.091, 0.452, 0.4) | (-1.091, 0.4, -0.452) |
| `Door.Right` | `Door` | 644 | (0.591, 0.452, 0.4) | (0.591, 0.4, -0.452) |
| `Windsock` | `Building` | 342 | (-1, 1.285, 1.626) | (-1, 1.626, -1.285) |
| `Pad1` | `Building` | 0 | (-0.25, -0.3, 0.39) | (-0.25, 0.39, 0.3) |
| `Smoke` | `Building` | 0 | (1.115, 1.097, 1.815) | (1.115, 1.815, -1.097) |
| `Scaffold` | `SovietRotorPad` | 2,124 | (0, 0, 0) | (0, 0, 0) |
| `Rubble` | `SovietRotorPad` | 2,248 | (0, 0, 0) | (0, 0, 0) |

Show one root child at a time. Use `Building` with its descendants for normal play. Replace that subtree with `Scaffold` during construction or `Rubble` after destruction. The file includes all three states at the same location. A viewer that displays every node will show overlapping geometry.

The closed leaves rotate independently around their vertical hinges. `Door` groups them at the left hinge. To open, rotate `Door.Left` toward −90° and `Door.Right` toward +90° about their local up axes. The build checks clearance of the door skins and fittings in 2° steps, excluding the hinge pins that touch the mounts. `Windsock` pivots on the mast axis at the swivel. `Pad1` is on the landing surface and `Smoke` is at the centre of the open rim.

## Materials and UVs

The six materials are `Concrete`, `Steel`, `Dark`, `Earth`, `Glass` and `TeamColor`. The tintable neutral steel covers **9.56%** of the finished top silhouette, measured with a 420 × 420 vertical ray grid. Only the first surface hit counts. It includes the apron shoes, arch hoops, tank straps, hinge plates and stack bands.

All states use one UV set and two embedded JPEGs at quality 85. The 2048 × 2048 sRGB base colour includes cast joints, cracks, dust, stains, tyre wear, corrosion, soot and short-range occlusion. The 1024 × 1024 linear texture packs roughness in green and metalness in blue. The procedural baker allocates independent charts with extra resolution on the landing surface and door skins.

## Rebuild and checks

Run `/opt/homebrew/bin/blender -b --factory-startup --python build.py` from this folder. The script builds and exports the asset, starts a fresh Blender process for import checks and renders both previews from the imported model. To run the import checks alone, append `-- --verify` to the command.

The preview sun, camera and desert floor are render-only. The asset has no animation, visibility logic or smoke effect. State selection, motion, tint and particles belong to the game. Both texture bakes succeeded. No requested deliverable was omitted.
