# Iraq Gun Post

Verified after importing the GLB into an empty Blender scene. Built with Blender 5.3.1. The GLB is **2,298,756 bytes** (2.299 MB) with **11,883 triangles** across all states. The finished state uses 8,122 triangles.

## Scene

| Object | Parent | Triangles | World pivot in Blender tiles |
| --- | --- | ---: | --- |
| IraqGunPost | — | 0 | (0.0000, 0.0000, 0.0000) |
| Base | IraqGunPost | 4,949 | (0.0000, 0.0000, 0.0000) |
| Net | IraqGunPost | 872 | (0.0000, 0.0000, 0.0000) |
| Turret | IraqGunPost | 1,750 | (-0.0870, 0.0240, 0.0810) |
| Gun | Turret | 551 | (-0.0870, -0.0420, 0.4820) |
| Scaffold | IraqGunPost | 1,735 | (0.0000, 0.0000, 0.0000) |
| Rubble | IraqGunPost | 2,026 | (0.0000, 0.0000, 0.0000) |
| DropOff | IraqGunPost | 0 | (0.7060, -0.7060, 0.0000) |

One Blender unit is one tile. The root is at ground centre. Front is Blender −Y, exported as glTF +Z. DropOff lies at glTF (0.706, 0, 0.706), the centre of the unloading pad. Turret yaws around the vertical axis. Gun pitches around its local X axis.

| State | Minimum XYZ | Maximum XYZ | Size XYZ in Blender tiles |
| --- | --- | --- | --- |
| All nodes | (-1.0000, -1.0000, 0.0000) | (1.0000, 1.0000, 0.7590) | (2.0000, 2.0000, 0.7590) |
| Finished | (-1.0000, -1.0000, 0.0000) | (1.0000, 1.0000, 0.7590) | (2.0000, 2.0000, 0.7590) |
| Scaffold | (-1.0000, -1.0000, 0.0000) | (1.0000, 1.0000, 0.6719) | (2.0000, 2.0000, 0.6719) |
| Rubble | (-1.0000, -1.0000, 0.0000) | (1.0000, 1.0000, 0.3499) | (2.0000, 2.0000, 0.3499) |

## Display

Use Base, Net, Turret and Gun for the complete post. During construction, show only Scaffold. For the destroyed state, show only Rubble. Keep the root and DropOff empties. All three states overlap in the file. The game controls visibility. In preview-states.png the construction view is on the left and the wreck on the right. Both previews use the same 50° camera angle. The lighting and surrounding desert are preview scenery only.

## Surfaces

The six materials are Canvas, Ground, Metal, Net, Paint, TeamColor. The 2048 × 2048 JPEG colour atlas was baked procedurally at quality 88. The 512 × 512 RGBA PNG carries the desert scrim and its cutouts, with alpha mask threshold 0.48. Both images are packed in buffer views without URIs. TeamColor uses worn neutral grey cloth for the net panel and trail roll. A top-down ray sample estimates 11.0% coverage on the structure, excluding bare ground and counting the net as a full surface.

## Limits and reproduction

Repeated parts and states reuse UV islands. The baked dirt and wear stay fixed when parts rotate. Team tint, state switching and motion are left to the game. The model contains no animation, cameras or lights. No texture fallback was needed.

Rebuild in this folder and run the independent import check in a second process.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_gun_post.py
/opt/homebrew/bin/blender -b --factory-startup --python build_gun_post.py -- --check
```
