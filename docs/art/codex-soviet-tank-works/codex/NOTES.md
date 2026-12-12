# Soviet Tank Works

The armoured exit faces **+Z in glTF** and **−Y in Blender**. One unit is one game tile. The root pivot sits at ground level at the centre of the footprint.

## Export

| Measurement | Result |
| --- | --- |
| File | `tank-works.glb` · 2,132,896 bytes |
| Finished state | 10,078 triangles |
| All three states | 15,874 triangles |
| Finished bounds, Blender XYZ | (−1.500, −1.500, 0) to (1.500, 1.500, 2.465) |
| All nodes, Blender XYZ | (−1.500, −1.500, 0) to (1.500, 1.500, 2.465) |
| Finished and all nodes, glTF XYZ | (−1.500, 0, −1.500) to (1.500, 2.465, 1.500) |
| Hall | 1.535 to the concrete roof and 1.739 to the tops of the skylight covers |
| Footprint | 3.000 × 3.000 tiles |

## Nodes and pivots

All transforms are relative to the parent. The root and `Building` have identity transforms.

| Object | Parent | Triangles | glTF XYZ | Blender XYZ |
| --- | --- | ---: | --- | --- |
| `SovietTankWorks` | — | 0 | (0, 0, 0) | (0, 0, 0) |
| `Building` | `SovietTankWorks` | 8,414 | (0, 0, 0) | (0, 0, 0) |
| `Door` | `Building` | 472 | (−0.460, 0.058, 1.005) | (−0.460, −1.005, 0.058) |
| `Crane` | `Building` | 1,192 | (1.005, 0.118, 0.190) | (1.005, −0.190, 0.118) |
| `Smoke` | `Building` | 0 | (−0.945, 2.465, −0.865) | (−0.945, 0.865, 2.465) |
| `Scaffold` | `SovietTankWorks` | 3,238 | (0, 0, 0) | (0, 0, 0) |
| `Rubble` | `SovietTankWorks` | 2,558 | (0, 0, 0) | (0, 0, 0) |

## In game

- Show one root child at a time. The finished state uses `Building` and its children. Hide that entire branch for construction or destruction. All three branches are present and visible on import.
- `Door` starts closed, with its pivot at the bottom centre. Slide it **up** by 0.660 along glTF +Y into the pocket behind the front lintel. The guides leave 1.418 tiles of horizontal clearance.
- `Crane` includes the bridge, legs, trolley, cables and hook. Its pivot lies between the tracks at rail height. Move it along glTF Z. The tested absolute Z range is −0.940 to +0.940.
- `Smoke` is an empty centred on the open flue at the upper rim. The game supplies the effect.

## Surfaces

The six materials are `Concrete`, `Steel`, `Dark`, `Earth`, `Glass` and `TeamColor`. They use one UV set and share two embedded JPEGs at quality 85. The 2048 × 2048 sRGB atlas includes weathering and local contact shading. The 1024 × 1024 linear texture stores roughness in green and metallic in blue.

`TeamColor` covers 10.325% of the visible plan area of the finished building, measured from first hits in a 640 × 640 orthographic grid with empty ground excluded. The tintable surfaces include the skylight caps, service hatches, door edge plates, crane girder and generator bands. The exported finish is weathered neutral grey.

## Rebuild and check

Run each command in this folder. The second starts a fresh Blender process and checks the GLB structure, imported meshes, transforms, texture dimensions, coverage and moving-part clearances.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python-exit-code 1 --python build.py -- verify
```

The two PNGs use a 50° downward orthographic view. The states appear from left to right in finished, construction and destroyed order. The desert plane, camera and lighting exist only in the previews.

## Limits

The game controls visibility, motion, smoke and team tint. In a fresh Blender 5.3.1 import, all 67 door positions and 189 crane positions cleared the fixed mesh at 0.01-tile increments. The tank and headquarters were provided as images, so scale and styling were matched visually. In-engine fit with the actual vehicle and headquarters meshes remains untested.
