# Iraqi main battle tank · 2041

An original medium chassis with a cast turret, standoff composite kit and a slatted rear cage. The model uses one tile per Blender unit.

## Verified export

A fresh Blender 5.3.1 process imported `tank.glb` and measured the mesh geometry in world space.

| Measurement | Value |
| --- | --- |
| Triangles | 19,852 |
| Binary glTF size | 1,854,732 bytes (1.855 MB) |
| Overall length, width and height | 3.0000 × 1.3200 × 0.7918 tiles |
| Blender bounding box, min to max | (-0.6600, -1.8740, 0.0000) to (0.6600, 1.1260, 0.7918) |
| Main hull shell length | 2.101 tiles |
| Width across track shoes | 1.176 tiles |
| Height to cast turret roof | approximately 0.618 tiles |
| TeamColor share of visible plan area | 15.9% |
| Root origin, Blender XYZ | (0.0000, 0.0000, 0.0000) |
| Turret ring origin, Blender XYZ | (0.0000, -0.1650, 0.3800) |
| Gun trunnion, Blender XYZ, world space | (0.0000, -0.5680, 0.4930) |

| Node | Parent | Triangles |
| --- | --- | ---: |
| IraqTank | — | 0 |
| Hull | IraqTank | 6,066 |
| Tracks | IraqTank | 5,856 |
| Turret | IraqTank | 6,740 |
| Gun | Turret | 1,190 |

The bore faces glTF +Z. The turret rotates around local glTF Y. The gun elevates around local X. Both moving mesh nodes retain their own pivots. The hull and running gear are centered about the root.

## Surface finish and preview

Material slots across the asset are `Paint`, `TeamColor`, `Metal`, `Dark`, `Canvas`, `Glass`. All six sample the same embedded 2048 × 2048 sRGB JPEG base-colour atlas on one UV set. Surface variation, dust, contact grime and panel wear are baked. The panel hardware, rail gaps, treads and deck louvres also have geometry. Roughness and metalness are per-material constants. No separate roughness map is included.

`TeamColor` has a neutral mid-grey finish in the GLB. For the preview, its linear RGB is multiplied by the ratio between the newer sand kit colour and the neutral grey. This displays the Iraqi livery while preserving the texture. The ground, sunlight and orthographic camera are render staging. The camera looks down at 50° from the front right.

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build_tank.py`

The script builds and bakes the asset, writes the GLB, starts a separate Blender process for the import checks, and renders the PNG. Run with `-- --verify-only` to repeat only the import checks.
