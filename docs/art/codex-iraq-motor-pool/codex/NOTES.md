# Iraq Motor Pool

`motor-pool.glb` weighs **2,413,048 bytes** and contains **15,830 triangles** across all three states. These measurements come from a fresh Blender 5.3.1 import.

| Object | Parent | Triangles |
| --- | --- | ---: |
| Base | IraqMotorPool | 6,772 |
| Crane | IraqMotorPool | 590 |
| DropOff | IraqMotorPool | 0 |
| IraqMotorPool | — | 0 |
| Net | IraqMotorPool | 2,318 |
| Rubble | IraqMotorPool | 3,142 |
| Scaffold | IraqMotorPool | 3,008 |

Show Base, Net and Crane together. During construction show only Scaffold. After destruction show only Rubble. All three versions occupy the same space. A viewer that displays all nodes at once will show overlapping geometry.

## Dimensions in tiles

The table uses Blender coordinates with Z up. The exit faces Blender −Y, exported as glTF +Z. The root is at ground centre.

| State | Minimum XYZ | Maximum XYZ | Size XYZ |
| --- | --- | --- | --- |
| All nodes | -1.5000, -1.5000, 0.0000 | 1.5000, 1.5000, 1.4501 | 3.0000, 3.0000, 1.4501 |
| Finished | -1.5000, -1.5000, 0.0000 | 1.5000, 1.5000, 1.4501 | 3.0000, 3.0000, 1.4501 |
| Scaffold | -1.5000, -1.5000, 0.0000 | 1.5000, 1.5000, 1.2003 | 3.0000, 3.0000, 1.2003 |
| Rubble | -1.5000, -1.5000, 0.0000 | 1.5000, 1.5000, 0.3850 | 3.0000, 3.0000, 0.3850 |

The glTF DropOff origin is (0.966, 0, 0.996). The glTF Crane origin is (0.974, 0.354, -0.363). Rotate Crane around local Y in glTF.

## Surfaces and verification

Materials are Canvas, Ground, Net, Paint, TeamColor. TeamColor uses weathered grey fabric on the roof and side valances. The recognition cloth covers 10.1% of the net in plan.

One UV channel uses a 2048 × 2048 JPEG colour atlas baked procedurally at quality 88. Repeated details share UV islands. The net uses a repeating 512 × 512 RGBA PNG with alpha masking. Both images have a bufferView and neither has a URI. No lighting, cameras or animation are exported.

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build_motor_pool.py`

To repeat the independent import checks and regenerate these notes, append `-- --check` to that command.

The model is a low-poly game asset. The pit is recessed into the raised service banks and stops at ground level. Small fasteners, grille slots and tread details are baked into the atlas. The preview desert outside the square is render scenery only.
