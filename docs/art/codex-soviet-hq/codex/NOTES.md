# Soviet headquarters

One tile equals one Blender unit. All six meshes are included in the binary. Display the Building subtree for the finished state, Scaffold for construction, or Rubble for destruction.

## Export verification

A separate factory-startup Blender 5.3.1 process re-imported hq.glb. The file contains **19,736 triangles** and occupies **1,946,716 bytes** (1.86 MiB).

| State or mesh | Minimum XYZ, Blender | Maximum XYZ, Blender |
| --- | --- | --- |
| All exported geometry | (-2.000, -2.000, 0.000) | (2.000, 2.000, 2.262) |
| Finished Building subtree | (-2.000, -2.000, 0.000) | (2.000, 2.000, 2.262) |
| Building mesh alone | (-2.000, -2.000, 0.000) | (2.000, 2.000, 2.262) |
| Scaffold | (-1.920, -2.000, 0.000) | (1.999, 1.830, 1.209) |
| Rubble | (-1.960, -1.979, 0.000) | (1.930, 1.860, 0.879) |

The full footprint measures 4.000 × 4.000 tiles. The stack rim reaches 2.262 tiles. The root pivot and the two replacement-state origins are at ground centre. The closed vehicle door faces Blender −Y and glTF +Z.

## Nodes and materials

| Node | Parent | Triangles | Assigned materials |
| --- | --- | ---: | --- |
| SovietHQ | Scene | 0 | Empty |
| Building | SovietHQ | 10,368 | Concrete, Dark, Earth, Glass, Steel, TeamColor |
| Door | Building | 756 | Dark, Steel |
| Fan | Building | 220 | Dark, Steel, TeamColor |
| Radar | Building | 748 | Dark, Steel, TeamColor |
| Scaffold | SovietHQ | 3,176 | Concrete, Dark, Earth, Steel |
| Rubble | SovietHQ | 4,468 | Concrete, Dark, Earth, Steel, TeamColor |

## Moving pivots

| Node | Blender XYZ | glTF XYZ | Motion |
| --- | --- | --- | --- |
| Door | (-1.398, -1.509, 0.090) | (-1.398, 0.090, 1.509) | Retract vertically into the floor pocket (Blender −Z / glTF −Y) |
| Fan | (1.180, 1.150, 2.170) | (1.180, 2.170, -1.150) | Rotate about Blender Z / glTF Y |
| Radar | (-0.870, 0.270, 1.600) | (-0.870, 1.600, -0.270) | Rotate about Blender Z / glTF Y |

## Surface finish

One embedded 2048 × 2048 JPEG base-colour atlas, exported at quality 85. Each mesh occupies a separate region of UV0. Concrete form lines, fine aggregate, cracks, runoff, paint variation, oxidation, dust and short-range contact shading are baked. Roughness and metallic values are per-material constants.

TeamColor covers **13.52%** of the visible top projection of the finished asset. The measurement casts a 320 × 320 grid of vertical rays and divides first hits on TeamColor by all first hits on the model. The cupola cap, portal head plates and generator fittings carry the neutral-grey tint surface.

All three previews use the same orthographic camera at 50° below horizontal and the same noon sun. The desert ground, camera and lighting are preview-scene objects.

## Rebuild

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_hq.py
```

The script renders the three state previews and runs the re-import audit automatically. Pass `-- --audit` to run the audit by itself.
