# China Headquarters

A three-bay northlight machine hall with an east-side ore receiver, a rail-mounted double-girder crane and a south-facing vehicle shutter. The power bank and exhaust stand on the rear service strip. The first row of roof sheets and the bridge web plates take the team tint.

## Verified export

Blender 5.3.1 re-imported the binary glTF into an empty scene. Counts below use the imported mesh loop triangles. All three building states are included and visible in the GLB. Hide Scaffold and Rubble for the completed building.

- 19,875 triangles. File size 2,386,396 bytes (2.28 MiB).
- Combined Blender-space bounds (-2.000, -2.000, 0.000) to (2.000, 2.000, 2.388). Dimensions (4.000, 4.000, 2.388) tiles.
- Destroyed-state maximum height 0.339 tiles.
- Ground-centred root at (0, 0, 0). The vehicle shutter faces Blender −Y, exported glTF +Z. glTF is Y-up.
- Materials are Concrete, Dark, Glass, Paint, Roof, Steel, TeamColor.
- TeamColor covers 9.0% of the completed building footprint, sampled top-down on a 160 × 160 grid.
- One packed 2048 × 2048 sRGB base-colour JPEG, quality 88. All seven materials sample the same unique UV atlas. Buffer view 4 contains JPEG bytes and the image has no URI. Roughness uses material constants.
- Geometry, materials and embedded atlas only. The camera, illumination and desert plane are render staging.

## Objects

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| ChinaHQ | — | 0 | — |
| Conveyor | ChinaHQ | 192 | Dark, Steel |
| Crane | ChinaHQ | 2,660 | Dark, Steel, TeamColor |
| Door | ChinaHQ | 432 | Dark, Paint, Steel |
| Fan_1 | ChinaHQ | 58 | Steel |
| Fan_2 | ChinaHQ | 58 | Steel |
| Fan_3 | ChinaHQ | 58 | Steel |
| Hall | ChinaHQ | 3,348 | Concrete, Dark, Glass, Paint, Roof, Steel |
| Hall_Power | ChinaHQ | 2,446 | Concrete, Dark, Paint, Steel |
| Hall_Receiving | ChinaHQ | 1,065 | Concrete, Dark, Glass, Paint, Roof, Steel |
| Hall_Roof | ChinaHQ | 2,586 | Dark, Glass, Roof, Steel, TeamColor |
| Hall_Runways | ChinaHQ | 1,224 | Concrete, Steel |
| Hoist | Crane | 844 | Dark, Steel, TeamColor |
| Rubble | ChinaHQ | 2,460 | Concrete, Paint, Roof, Steel, TeamColor |
| Scaffold | ChinaHQ | 2,444 | Concrete, Paint, Steel |

## Moving origins

Coordinates are in Blender world space, in tiles. The Hoist origin is reported after applying its parent transform.

| Object | Origin | Motion |
|---|---|---|
| Door | (-0.130, -1.543, 0.930) | vertical lift, +Z |
| Crane | (0.000, 0.120, 1.055) | runway travel, Y |
| Hoist | (0.560, 0.120, 2.229) | bridge traverse, X |
| Conveyor | (1.726, 0.981, 0.215) | along the belt toward (−0.433, −1.165, +0.596) |
| Fan_1 | (-1.180, 0.900, 1.570) | spin, Z |
| Fan_2 | (-0.237, -0.720, 1.570) | spin, Z |
| Fan_3 | (0.707, 0.920, 1.570) | spin, Z |

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build_hq.py`

The script creates the mesh and atlas, exports hq.glb, renders both previews and launches a separate factory-startup Blender process for this inspection. The alternate-state preview uses the same 50° elevation and bearing, with construction at left and destruction at right.

All requested deliverables were produced.
