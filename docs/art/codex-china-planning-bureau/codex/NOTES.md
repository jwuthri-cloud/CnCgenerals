# China Planning Bureau

The front entrance sits under a canopy on the five-fan computing shed. An inclined conveyor connects it to the middle storey of the rear office. The adjoining twin-gable shop has a common valley drain. The maintenance gantry, pedestal, rooftop aerials, power equipment and parked cart are fixed to Hall.

## Verified export

Blender 5.3.1 re-imported planning-bureau.glb in a separate factory-startup session. Imported triangle counts agree with the binary index counts.

- 15,754 triangles across all states, 11,820 in the completed building.
- File size 2,179,692 bytes (2.08 MiB).
- Blender bounds (-1.500, -1.500, 0.000) to (1.500, 1.500, 2.282). Dimensions (3.000, 3.000, 2.282) tiles.
- Rubble reaches 0.450 tiles.
- The foundation spans 3 × 3 tiles, with the root at its bottom centre. The front faces Blender −Y, exported as glTF +Z with +Y up.
- TeamColor covers 8.9% of the visible footprint on a 300 × 300 overhead ray grid. It covers one annex roof bay, the canopy and the gantry plates.
- One 2048 × 2048 sRGB JPEG, baked at quality 88, supplies the shared base colour through TEXCOORD_0. Buffer view 4 holds the JPEG with no URI. The windows share Dark with a separate green-blue pigment.
- All six materials have constant roughness. No optional roughness map was used.
- The GLB has no camera, lights or animation. The desert is render staging only.

## Objects and materials

All three states are visible in the GLB. Hide Scaffold and Rubble for the finished facility. The alternate preview shows Scaffold alone on the left and Rubble alone on the right. Both views look down 50° from the front right.

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| ChinaPlanningBureau | — | 0 | — |
| Dish | ChinaPlanningBureau | 1,276 | Dark, Paint, Steel |
| Fan_1 | Fans | 120 | Steel |
| Fan_2 | Fans | 120 | Steel |
| Fan_3 | Fans | 120 | Steel |
| Fan_4 | Fans | 120 | Steel |
| Fan_5 | Fans | 120 | Steel |
| Fans | ChinaPlanningBureau | 0 | — |
| Hall | ChinaPlanningBureau | 9,944 | Concrete, Dark, Paint, Roof, Steel, TeamColor |
| Rubble | ChinaPlanningBureau | 1,974 | Concrete, Dark, Paint, Roof, Steel |
| Scaffold | ChinaPlanningBureau | 1,960 | Concrete, Paint, Steel |

## Pivots

Coordinates are in tiles. Dish turns at the top of the pedestal and each fan spins about its hub. All use the vertical axis, Blender Z or glTF Y. A full rotation sampled every 5° cleared the fixed geometry at all six pivots.

| Part | Blender XYZ | glTF XYZ |
|---|---|---|
| Dish | (-0.961, 0.700, 1.589) | (-0.961, 1.589, -0.700) |
| Fan_1 | (-1.085, -0.866, 0.691) | (-1.085, 0.691, 0.866) |
| Fan_2 | (-0.639, -0.866, 0.691) | (-0.639, 0.691, 0.866) |
| Fan_3 | (-0.193, -0.866, 0.691) | (-0.193, 0.691, 0.866) |
| Fan_4 | (0.253, -0.866, 0.691) | (0.253, 0.691, 0.866) |
| Fan_5 | (0.699, -0.866, 0.691) | (0.699, 0.691, 0.866) |

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build.py`

The script builds from an empty scene, bakes, exports and launches the fresh import check before rendering. To repeat just the inspection, append `-- --verify` to the command.

All required model checks passed. No requested features were omitted.
