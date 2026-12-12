# China Coal Mine

The twin gabled bays on the west side house the winding gear. Two sheaves lift the skips in the rear headframe. A rising conveyor feeds the drive-through bunker at the front. The forward roof sheets and the fascia panels on the headframe and bunker take the team tint.

## Verified export

Blender 5.3.1 imported `coal-mine.glb` into a fresh factory scene. Triangle counts use the imported mesh triangles.

- 15,499 triangles across all three states. The completed mine uses 11,813.
- 2,208,884 bytes (2.11 MiB).
- Combined Blender bounds in tiles run from (-1.500, -1.500, 0.000) to (1.500, 1.500, 2.364).
- Dimensions in Blender XYZ are (3.000, 3.000, 2.364) complete, (3.000, 3.000, 1.481) under construction and (3.000, 3.000, 0.344) destroyed.
- All states share a ground-centred origin at (0, 0, 0). The front faces Blender −Y and glTF +Z. glTF is Y-up. One unit equals one tile.
- Materials are Concrete, Dark, Paint, Roof, Steel, TeamColor. The windows use a dusty blue-green patch of Dark.
- TeamColor covers 9.12% of the completed footprint in a top-down 300 × 300 ray test.
- The six materials share one UV layout and a baked 2048 × 2048 sRGB JPEG at quality 88. Image bufferView 4 has no URI. Each material sets roughness directly.
- The GLB contains no cameras, lights or animations. The desert ground appears only in the previews.

## Objects and states

The file exports all three states visible. Hide Scaffold and Rubble for the completed mine. Each alternate state includes its own slab, so display just Scaffold or just Rubble for those states.

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| ChinaCoalMine | — | 0 | — |
| Conveyor | ChinaCoalMine | 260 | Dark |
| Hall | ChinaCoalMine | 2,843 | Concrete, Dark, Paint, Steel |
| Hall_Headframe | ChinaCoalMine | 2,698 | Concrete, Dark, Paint, Roof, Steel, TeamColor |
| Hall_Loading | ChinaCoalMine | 1,170 | Concrete, Dark, Paint, Steel, TeamColor |
| Hall_Trestle | ChinaCoalMine | 992 | Concrete, Steel |
| Hall_Winding | ChinaCoalMine | 2,898 | Concrete, Dark, Paint, Roof, Steel, TeamColor |
| Rubble | ChinaCoalMine | 1,904 | Concrete, Dark, Paint, Roof, Steel, TeamColor |
| Scaffold | ChinaCoalMine | 1,782 | Concrete, Dark, Paint, Steel |
| Wheel_1 | Wheels | 476 | Dark, Steel |
| Wheel_2 | Wheels | 476 | Dark, Steel |
| Wheels | ChinaCoalMine | 0 | — |

## Moving parts

All positions below are relative to the root, including the parent offset for each wheel. The belt origin is the lower end of the upper strand.

| Object | Blender XYZ | glTF XYZ | Motion |
|---|---|---|---|
| Wheels | (0.806, 0.910, 2.112) | (0.806, 2.112, -0.910) | Axle centre, stationary parent |
| Wheel_1 | (0.806, 0.644, 2.112) | (0.806, 2.112, -0.644) | Rotate about Blender Y / glTF −Z |
| Wheel_2 | (0.806, 1.176, 2.112) | (0.806, 2.112, -1.176) | Rotate about Blender Y / glTF −Z |
| Conveyor | (0.830, 0.599, 0.844) | (0.830, 0.844, -0.599) | Upper belt travels toward glTF (0.900, 1.514, 0.937) |

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build.py`

The script builds the geometry, bakes the atlas, exports, runs the checks in a new Blender process and renders both previews. Both cameras use 50° elevation and the same bearing. Construction appears on the left and destruction on the right in the state preview.

No known omissions. Roughness uses material values in place of the optional map.
