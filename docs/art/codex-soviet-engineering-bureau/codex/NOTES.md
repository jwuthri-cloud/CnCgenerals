# Soviet Engineering Bureau

Original RTS research building for a 3 × 3 tile site. Verified by importing the exported GLB into a fresh Blender 5.3.1 process. Both previews are rendered from that import.

## Geometry and hierarchy

**15,808 triangles** across all three states. The finished state uses 9,652 triangles. The GLB is 2,285,432 bytes (2.285 MB).

| Node | Parent | Triangles | Role |
|---|---|---:|---|
| `SovietEngineeringBureau` | — | 0 | Ground-centred root |
| `Building` | `SovietEngineeringBureau` | 7,528 | Finished structure and fixed machinery |
| `Dish` | `Building` | 2,124 | Reflector, feed, yoke and azimuth table |
| `Smoke` | `Building` | 0 | Chimney outlet marker |
| `Scaffold` | `SovietEngineeringBureau` | 2,808 | Partially cast shell, formwork and access decks |
| `Rubble` | `SovietEngineeringBureau` | 3,348 | Broken slabs, reinforcement, tower and fallen chimney |

The finished building and the complete file have identical bounds. One Blender unit equals one tile.

| Coordinates | Minimum | Maximum |
|---|---|---|
| Blender, front −Y | (−1.5, −1.5, 0) | (1.5, 1.5, 2.392128) |
| glTF, front +Z | (−1.5, 0, −1.5) | (1.5, 2.392128, 1.5) |

The root, `Building`, `Scaffold` and `Rubble` have their origins at (0, 0, 0). The two child origins below are relative to `Building` and equal their world coordinates in the exported pose.

| Origin | Blender XYZ | glTF XYZ |
|---|---|---|
| `Dish` | (0.394, -0.066, 1.506) | (0.394, 1.506, 0.066) |
| `Smoke` | (-1.082, -0.235, 1.963) | (-1.082, 1.963, 0.235) |

Rotate `Dish` around local glTF +Y. The marker `Smoke` coincides with the centre of the inner top rim. For a finished building show the `Building` subtree only. Each alternate state replaces that entire subtree. All three are present together on raw import.

## Surfaces

The six materials are `Concrete`, `Steel`, `Dark`, `Earth`, `Glass` and `TeamColor`. They share one UV layout, a 2048 × 2048 base-colour bake and a 1024 × 1024 packed roughness map. Both images are embedded JPEGs at quality 87. Roughness uses green and metallic uses blue. The neutral grey team panels occupy **9.66%** of the visible overhead surface. A 640 × 640 grid of vertical rays measured 36,360 first hits on `TeamColor` among 376,542 hits on the finished model, excluding background.

## Rebuild and scope

Run `/opt/homebrew/bin/blender -b --factory-startup --python build.py` in this folder. The script creates the meshes from an empty scene, bakes the maps directly in UV space, exports, runs the fresh import check, and renders the finished, construction and destroyed states. The two previews use a 50° downward orthographic view. The desert plane, camera and lighting exist only in the preview scene.

All requested parts are included. The texture bake succeeded. State visibility, team tint, dish motion and smoke particles are left to the game. No animations, lights or cameras are embedded.
