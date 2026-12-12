# China Swarm Launcher

The completed facility has a 6 × 6 field of steel covers, a travelling portal crane, three exposed reload banks and a three-bay control shed. The front roof bay and the bridge plates carry most of the team tint.

## Verified export

Blender 5.3.1 imported `swarm-launcher.glb` into a fresh factory session. The table counts imported triangles, including both alternate states.

- 19,932 triangles in total, 15,020 for the completed facility.
- File size 2,445,496 bytes (2.33 MiB).
- Blender bounds (-2.000, -2.000, 0.000) to (2.000, 2.000, 2.380), giving (4.000, 4.000, 2.380) tiles.
- Rubble reaches 0.405 tiles. Scaffold reaches 1.814 tiles.
- The root is at ground centre (0, 0, 0). The front faces Blender −Y and glTF +Z. The GLB is Y-up.
- Materials are Concrete, Dark, Paint, Roof, Steel, TeamColor. The small windows share the Dark material and get their blue-green colour from the atlas.
- TeamColor covers 9.7% of the finished footprint, sampled with an 800 × 800 grid of top-down rays.
- One shared UV layout and a packed 2048 × 2048 sRGB base-colour JPEG at quality 88. The image uses bufferView 4 and has no URI.
- Roughness uses per-material constants. There are no lights, cameras or animations in the export.

## Scene graph

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| ChinaSwarmLauncher | — | 0 | — |
| Crane | ChinaSwarmLauncher | 2,614 | Dark, Paint, Steel, TeamColor |
| Hall | ChinaSwarmLauncher | 10,606 | Concrete, Dark, Paint, Roof, Steel, TeamColor |
| Hatches | ChinaSwarmLauncher | 1,800 | Paint, Steel |
| Rubble | ChinaSwarmLauncher | 2,450 | Concrete, Paint, Roof, Steel, TeamColor |
| Scaffold | ChinaSwarmLauncher | 2,462 | Concrete, Paint, Steel |

All five meshes are exported visible. For the finished building hide `Scaffold` and `Rubble`. To show construction or destruction alone, display only the corresponding mesh.

## Moving origins

| Object | Blender XYZ in tiles | glTF XYZ in tiles | Motion |
|---|---|---|---|
| Hatches | (0.065, -0.170, 0.716) | (0.065, 0.716, 0.170) | Lift together along Blender +Z |
| Crane | (0.065, 0.455, 0.090) | (0.065, 0.090, -0.455) | Travel along Blender Y on the fixed rails |

The lid origin is at the centre of the block’s upper plate. The fixed collars and runway rails stay with Hall. The crane origin is on the deck beneath the bridge, halfway between the rails.

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build.py`

The script builds from an empty scene, bakes the atlas, exports the GLB and launches a second Blender process for verification. Both previews use the same 50° camera elevation. Construction is on the left of the states preview and destruction is on the right.

## Limitations

All required parts are included. The optional roughness map was omitted.
