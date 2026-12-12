# USA Training Ground

The finished compound uses a guyed radio mast at the back left, two staggered barracks and a range along the right edge. The personnel gate faces Blender −Y, which exports as glTF +Z. One Blender unit equals one game tile.

## Verified asset

| Measurement | Result |
| --- | --- |
| File | `training-ground.glb` · 4,016,580 bytes (4.017 MB) |
| Complete GLB | 14,941 triangles |
| Finished compound | 10,465 triangles |
| Footprint of each state | 3.000 × 3.000 tiles |
| Blender bounds, XYZ | (−1.500, −1.500, 0) to (+1.500, +1.500, 2.185) |
| glTF bounds, XYZ | (−1.500, 0, −1.500) to (+1.500, 2.185, +1.500) |
| Highest fixed part excluding mast | 1.2485 tiles |
| Construction height | 1.196 tiles |
| Rubble height | 0.38093 tiles |

A separate Blender 5.3.1 process imported the GLB from factory settings. Each mesh has one UV layer. All 14,941 triangles have positive area. The GLB contains the seven nodes below, six materials, and three embedded images. Cameras, lights, the surrounding sand and animations are absent from the export.

## Hierarchy and material assignments

| Node | Parent | Triangles | Materials used |
| --- | --- | ---: | --- |
| `TrainingGround` | None | 0 | Root empty at ground centre |
| `Base` | `TrainingGround` | 9,023 | `Paint`, `Dark`, `Glass`, `Metal`, `TeamColor`, `Olive` |
| `Door` | `TrainingGround` | 236 | `Metal`, `Paint`, `Dark` |
| `Door.R` | `TrainingGround` | 236 | `Metal`, `Paint`, `Dark` |
| `Masts` | `TrainingGround` | 970 | `Paint`, `Dark`, `Metal` |
| `Scaffold` | `TrainingGround` | 1,980 | `Paint`, `Metal`, `Olive` |
| `Rubble` | `TrainingGround` | 2,496 | `Paint`, `Dark`, `Metal` |

### Gate pivots

Coordinates are local to the root. Both leaves are closed at rest. Positive angles follow the right-hand rule about the vertical axis.

| Leaf seen from the front | Blender XYZ | glTF XYZ | Inward swing |
| --- | --- | --- | --- |
| Left, `Door` | (−0.275, −1.415, 0) | (−0.275, 0, +1.415) | +90° |
| Right, `Door.R` | (+0.275, −1.415, 0) | (+0.275, 0, +1.415) | −90° |

All other origins are at (0, 0, 0). The mast, whip and guys are one static mesh.

### State visibility

The game must select one state at a time. A generic viewer may draw all six meshes together. The completed state shows `Base`, `Door`, `Door.R` and `Masts`. Construction shows only `Scaffold`. Destruction shows only `Rubble`. Each alternate state includes its own flat ground sheet.

## Surface treatment

All six materials use one shared atlas on UV0. Repeated parts reuse patches. The script generates the surface maps procedurally with Blender's bundled NumPy. The base colour includes worn seams, mud, chips, streaks, gravel and fabric detail.

| Embedded map | Format | Use |
| --- | --- | --- |
| `TrainingGround_BaseColor` | 2048 × 2048 JPEG | sRGB albedo |
| `TrainingGround_Roughness` | 1024 × 1024 JPEG | Linear roughness in green, metallic in blue |
| `TrainingGround_Normal` | 1024 × 1024 PNG | Tangent-space surface relief |

The canopy and two roof strips use `TeamColor` with a neutral #9A9A9A base and weathering baked into the atlas. A 400 × 400 grid of downward rays on the re-imported completed model measured 8.669% visible team coverage. Tint the material while retaining its texture.

## Rebuild and review

Run from this folder with the bundled glTF exporter and Cycles.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_training-ground.py
```

Append `-- --check --verify-only` to check the existing export without writing files. A normal build re-imports the packed GLB before rendering. Both previews use the same 50° elevation and 29° front three-quarter azimuth. The state preview shows construction on the left and destruction on the right.

All requested deliverables were produced. The material bake succeeded. The 190-pixel review used a scaled render. In-engine lighting, tint and state switching remain untested.
