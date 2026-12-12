# USA Flight Line

The fresh Blender 5.3.1 import of `flight-line.glb` contains **19,122 triangles** across all four meshes. The standing model uses 11,910. The file is **4,374,860 bytes** (4.375 MB).

## Placement

One unit equals one tile. The footprint measures 4 × 4 tiles. Height is 2.382 including the whip, with the dome at 2.299 and hangar at 1.344. The flat slab starts at zero and the pad sockets sit at 0.04.

- glTF bounds run from (−2, 0, −2) to (2, 2.382, 2). The front faces +Z and up is +Y.
- Blender bounds run from (-2, -2, 0) to (2, 2, 2.382). The front faces −Y and up is +Z.
- `Radar` turns around its local glTF Y axis through (1.302, 1.944, -1.226), corresponding to Blender Z through (1.302, 1.226, 1.944). No animation clips are included.
- Pad sockets are unrotated and numbered from the viewer’s left looking in from the apron.

## Hierarchy and material assignments

Positions use glTF coordinates. The root sits at ground centre. Materials are shared by the mesh nodes listed below.

| Node | Parent | Kind | Local pivot (X, Y, Z) | Triangles | Materials |
| --- | --- | --- | --- | ---: | --- |
| `FlightLine` | — | empty | (0, 0, 0) | 0 | — |
| `Base` | FlightLine | mesh | (0, 0, 0) | 11,635 | Dark, Glass, Metal, Olive, Paint, TeamColor |
| `Radar` | FlightLine | mesh | (1.302, 1.944, -1.226) | 275 | Paint |
| `Scaffold` | FlightLine | mesh | (0, 0, 0) | 3,510 | Dark, Metal, Olive, Paint |
| `Rubble` | FlightLine | mesh | (0, 0, 0) | 3,702 | Dark, Glass, Metal, Paint |
| `Pad1` | FlightLine | empty | (-1.22, 0.04, 0.9) | 0 | — |
| `Pad2` | FlightLine | empty | (0, 0.04, 0.9) | 0 | — |
| `Pad3` | FlightLine | empty | (1.22, 0.04, 0.9) | 0 | — |

## State switching

Show `Base` and `Radar` for the standing building. Show only `Scaffold` during construction (1.41 tiles high) or only `Rubble` after destruction (0.466 tiles high). Each alternate mesh includes its own slab. The GLB contains all states so a generic viewer may display them together until the game applies visibility. The states preview shows construction on the left and destruction on the right.

## Textures and verification

All materials use one UV channel and the same embedded texture set. The script bakes surface colour at 2048 × 2048 (JPEG), roughness in the green channel at 1024 × 1024 (JPEG), and tangent-space normals at 1024 × 1024 (PNG). Matching components reuse UV regions. The grey #9A9A9A roof bays and entry canopy carry the team tint. A top-down depth test measured 8.65% visible team colour on the standing model.

Rebuild with `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_flight-line.py`. The script starts a second factory session, re-imports the GLB, checks geometry, hierarchy, pivots, materials and images, then renders the imported meshes at 50° elevation. Sand, camera and lighting exist only during rendering.

No requested deliverables were omitted. No flat-colour fallback was needed.
