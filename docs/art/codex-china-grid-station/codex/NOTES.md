# China Grid Station

Three steel portals carry the phase buses above two oil-filled transformers. Two diagonal towers tie the yard to the overhead line. The front switch house has two folded roof bays. The west bay and the top and end plates of each portal take the team tint.

## Verified model

Blender 5.3.1 imported `grid-station.glb` in a fresh factory session. The imported mesh count matches the triangle indices in the binary file.

- 15,940 triangles across all states. The completed station uses 12,620.
- 2,216,672 bytes (2.11 MiB).
- Combined Blender XYZ dimensions are (3.0000, 3.0000, 2.1535) tiles. Bounds run from (-1.5000, -1.5000, 0.0000) to (1.5000, 1.5000, 2.1535). The pylons are the highest points.
- Rubble is 0.444 tiles high.
- The root is at ground centre (0, 0, 0). One unit is one tile. The front faces Blender −Y and glTF +Z. The exported up axis is +Y.
- TeamColor covers 10.53% of the visible footprint, measured with 300 × 300 vertical rays on the completed station.
- All six materials share one 2048 × 2048 sRGB base-colour JPEG baked at quality 88. The image is embedded in buffer view 4 with no URI. Each primitive uses one UV set.
- No cameras, lights or animation are exported. Both alternate states are visible in the GLB. Hide Scaffold and Rubble for normal play, or display either one alone.

## Imported hierarchy

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| ChinaGridStation | — | 0 | — |
| Fan_1 | Fans | 80 | Steel |
| Fan_2 | Fans | 80 | Steel |
| Fan_3 | Fans | 80 | Steel |
| Fan_4 | Fans | 80 | Steel |
| Fan_5 | Fans | 80 | Steel |
| Fans | ChinaGridStation | 0 | — |
| Hall | ChinaGridStation | 1,330 | Concrete, Paint, Steel |
| Hall_Cooler | ChinaGridStation | 1,120 | Concrete, Dark, Paint, Steel |
| Hall_Gantries | ChinaGridStation | 2,994 | Concrete, Paint, Steel, TeamColor |
| Hall_Lines | ChinaGridStation | 1,044 | Dark, Steel |
| Hall_Pylons | ChinaGridStation | 1,692 | Concrete, Paint, Steel |
| Hall_SwitchHouse | ChinaGridStation | 1,388 | Concrete, Dark, Paint, Roof, Steel, TeamColor |
| Hall_Transformers | ChinaGridStation | 2,652 | Concrete, Dark, Paint, Steel |
| Rubble | ChinaGridStation | 1,716 | Concrete, Dark, Paint, Roof, Steel |
| Scaffold | ChinaGridStation | 1,604 | Concrete, Paint, Steel |

## Moving parts

Every rotor spins around its local vertical axis, Blender Z or glTF Y. Origins are measured in tiles. The shrouds and guards belong to Hall_Cooler. No intersections were found between the rotors and cooler at 10° intervals through a full turn.

| Rotor | Blender XYZ | glTF XYZ |
|---|---|---|
| Fan_1 | (1.1840, -1.0900, 0.4220) | (1.1840, 0.4220, 1.0900) |
| Fan_2 | (1.1840, -0.6620, 0.4220) | (1.1840, 0.4220, 0.6620) |
| Fan_3 | (1.1840, -0.2340, 0.4220) | (1.1840, 0.4220, 0.2340) |
| Fan_4 | (1.1840, 0.1940, 0.4220) | (1.1840, 0.4220, -0.1940) |
| Fan_5 | (1.1840, 0.6220, 0.4220) | (1.1840, 0.4220, -0.6220) |

## Rebuild and scope

`/opt/homebrew/bin/blender -b --factory-startup --python build.py`

The script constructs the meshes, bakes the atlas, exports the GLB, launches the import check and renders both previews. The 50° desert view shows the front and right side. In the state preview the scaffold is on the left and the debris is on the right.

All required parts and the base-colour bake are included. Roughness uses material constants. The small green-blue windows share Dark to stay within six materials.
