# China Vehicle Works

Two equal gables cover the assembly hall. A single door slides behind the workshop front on the left. The gantry spans the concrete apron and the conveyor feeds the covered side intake on the right.

## Verified export

Blender 5.3.1 re-imported `vehicle-works.glb` in a fresh factory scene. The triangle counts below come from the imported meshes.

- 15,946 triangles overall, 12,226 with both alternate states hidden.
- File size 2,074,700 bytes (1.98 MiB).
- Combined bounds in Blender are (-1.5000, -1.5000, 0.0000) to (1.5000, 1.5000, 2.0715) tiles. Dimensions are (3.0000, 3.0000, 2.0715).
- The finished building and each alternate state occupy 3 × 3 tiles. Scaffold is 1.509 high and Rubble is 0.444 high.
- The root is at ground centre (0, 0, 0). The exit faces Blender −Y and glTF +Z. glTF uses Y up.
- Materials are Concrete, Dark, Paint, Roof, Steel, TeamColor. The Dark material includes the dusty panes and lamps.
- TeamColor covers 9.14% of the finished footprint in a 240 × 240 vertical ray test. It covers a row of roof sheets on both gables, the bridge web panels, a trolley cover and the side-feed hood.
- One shared 2048 × 2048 sRGB base-colour JPEG at quality 88. The image is embedded in buffer view 4 with no URI. Each primitive uses the same UV atlas. Roughness is constant per material.
- No animation, lights or cameras are included. All objects are exported visible. Hide Scaffold and Rubble for play. Display either alternate object alone for that state.

## Imported objects

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| ChinaVehicleWorks | — | 0 | — |
| Conveyor | ChinaVehicleWorks | 548 | Dark, Steel |
| Crane | ChinaVehicleWorks | 3,052 | Dark, Steel, TeamColor |
| Door | ChinaVehicleWorks | 312 | Dark, Paint, Steel |
| Hall | ChinaVehicleWorks | 2,124 | Concrete, Dark, Paint, Roof, Steel |
| Hall_Apron | ChinaVehicleWorks | 1,580 | Concrete, Dark, Paint, Steel |
| Hall_Feed | ChinaVehicleWorks | 1,036 | Concrete, Dark, Paint, Steel, TeamColor |
| Hall_Roof | ChinaVehicleWorks | 2,070 | Dark, Roof, Steel, TeamColor |
| Hall_Services | ChinaVehicleWorks | 1,504 | Concrete, Dark, Paint, Steel |
| Rubble | ChinaVehicleWorks | 1,952 | Concrete, Paint, Roof, Steel |
| Scaffold | ChinaVehicleWorks | 1,768 | Concrete, Paint, Steel |

## Moving parts

Pivots are in tiles relative to the root. Motion directions in the final column use Blender axes. The door origin is at its bottom centre, the gantry origin is on the ground between the rails and the belt origin is on the lower roller.

| Object | Blender XYZ | glTF XYZ | Motion |
|---|---|---|---|
| Door | (0.3180, -0.3960, 0.0440) | (0.3180, 0.0440, 0.3960) | Slides left along −X into the west pocket |
| Crane | (0.0000, -0.8220, 0.0000) | (0.0000, 0.0000, 0.8220) | Travels on fixed ground rails along Y |
| Conveyor | (1.1130, -1.3180, 0.1670) | (1.1130, 0.1670, 1.3180) | Runs up the incline toward (1.1130, 0.5150, 0.7560) |

From the exported pose, translate the door by −1.089 along X to open it. The gantry can move 0.210 tiles toward the apron edge (Blender −Y, glTF +Z). The verifier samples 25 positions for each movement, ignoring wheel contact with the fixed rails. It checks the conveyor in its resting pose.

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build.py`

The script builds from an empty scene, bakes and embeds the shared texture, exports the GLB, launches a second Blender for verification and renders the previews at 50° elevation. The construction state is on the left and the destroyed state is on the right.

## Limitations

No required features were omitted. Roughness uses material values, so there is no separate roughness image.
