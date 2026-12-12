# China Cannon Tower

The tower stands on a square concrete apron. A caged ladder reaches the front of the platform. Three ribbed magazine bays run under a fixed rear davit. The walkway covers, one magazine roof slope and the jib plates carry the team tint.

## Verified GLB

A fresh Blender 5.3.1 process imported `cannon-tower.glb`. The mesh triangle counts match the GLB indices. The file contains all three states, with no cameras, lights or animation.

- 11,754 triangles in 5 meshes. The file is 1,789,792 bytes (1.71 MiB).
- Blender bounds run from (-1, -1, 0) to (1, 1, 1.496). The model measures (2, 2, 1.496) tiles in Blender XYZ order.
- The rubble reaches 0.3605 tiles above ground.
- The moving meshes remain at least 0.017 tiles inside the horizontal boundary throughout a full rotation.
- The root lies at (0, 0, 0). Front is Blender −Y and glTF +Z. The GLB is Y-up.
- Materials are Concrete, Dark, Paint, Roof, Steel, TeamColor. Small dusty vision panes use Dark with blue-green pigment.
- TeamColor covers 10.12% of the full overhead footprint. The measurement uses the first visible surface at each sample on a 384 × 384 grid, excluding Scaffold and Rubble.
- The six materials share one UV atlas and one packed 2048 × 2048 sRGB JPEG, quality 88. The JPEG is embedded in bufferView 4 with no URI. Roughness uses material constants.

## Imported hierarchy

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| ChinaCannonTower | — | 0 | — |
| Gun | Turret | 648 | Dark, Paint, Steel |
| Hall | ChinaCannonTower | 7,020 | Concrete, Dark, Paint, Roof, Steel, TeamColor |
| Rubble | ChinaCannonTower | 1,462 | Concrete, Paint, Roof, Steel, TeamColor |
| Scaffold | ChinaCannonTower | 1,400 | Concrete, Paint, Steel |
| Turret | ChinaCannonTower | 1,224 | Dark, Paint, Steel |

All five meshes are visible at export. Hide Scaffold and Rubble for the finished view. For either alternate state, show only its named mesh. The state preview shows Scaffold on the left and Rubble on the right.

## Pivots

Coordinates are in tiles, in the exported rest pose.

| Object | Blender world | glTF world | glTF parent space | Motion |
|---|---|---|---|---|
| Turret | (-0.064, -0.012, 1.065) | (-0.064, 1.065, 0.012) | (-0.064, 1.065, 0.012) | Yaw around Blender Z and glTF Y |
| Gun | (-0.064, -0.252, 1.218) | (-0.064, 1.218, 0.252) | (0, 0.153, 0.24) | Pitch around local X |

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build.py`

The script creates the model from an empty scene, bakes the atlas, exports the GLB, verifies it in a separate Blender process and renders both previews at 50° elevation. Append `-- --verify` to repeat only the inspection.

## Scope

All required model features are present. The davit is fixed. Only the housing and cannon have separate moving pivots. Desert ground, gravel, lighting and camera appear only in the previews.
