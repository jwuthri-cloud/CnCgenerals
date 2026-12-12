# Soviet Siege Cannon

Blender 5.3.1 • glTF 2.0 • 2,115,600 bytes (2.12 MB)  
**19,911 triangles** across all states, including 14,570 in the finished building.

The finished model measures **4.000 × 4.000 × 2.97888 tiles** in Blender. One unit equals one tile. The all-state and finished bounds both run from (-2, -2, 0) to (2, 2, 2.978876). The root is at ground centre. Front is Blender −Y and glTF +Z.

## Silhouette at rest

The barrel extends **2.90 tiles** from the trunnion to the front face at **35°** elevation. The chase tapers to 0.18 tiles across before the 0.356-tile-wide slotted brake. The muzzle centre is at (0, -1.900541, 2.873372) in Blender. The forward edge reaches Y -1.97224, leaving 0.02776 tiles to the front boundary. The highest edge is 0.02112 tiles below the height limit.

The turntable and trunnion sit farther back in the pit. The heavy side plates frame the paired cylinders and rear counterweight. The smaller generator stack reaches Z 1.49 at the rear left. The check matched `Smoke` to the centre of the upper rim.

## Nodes and world-space origins

| Node | Parent | Triangles | Blender (X, Y, Z) | glTF (X, Y, Z) |
|---|---|---:|---|---|
| `SovietSiegeCannon` | — | 0 | (0, 0, 0) | (0, 0, 0) |
| `Building` | SovietSiegeCannon | 9,030 | (0, 0, 0) | (0, 0, 0) |
| `Turret` | Building | 2,734 | (0, 0.385, 0.355) | (0, 0.355, -0.385) |
| `Gun` | Turret | 2,674 | (0, 0.475, 1.21) | (0, 1.21, -0.475) |
| `Hoist` | Building | 132 | (1.137, 0.395, 0.133) | (1.137, 0.133, -0.395) |
| `Smoke` | Building | 0 | (-1.425, 1.618, 1.49) | (-1.425, 1.49, -1.618) |
| `Scaffold` | SovietSiegeCannon | 2,504 | (0, 0, 0) | (0, 0, 0) |
| `Rubble` | SovietSiegeCannon | 2,837 | (0, 0, 0) | (0, 0, 0) |

`Turret` turns about its vertical axis. `Gun` has a −35° local X rotation around the trunnion. `Hoist` sits partway up the frame with its pivot at the bottom of travel. `Smoke` is an empty.

## States

Show one root child and its descendants at a time. An unfiltered viewer overlays all three. `Scaffold` includes the relocated turntable foundation. In `Rubble`, the broken chase and brake lie across the collapsed front rim, separated from the jagged stump on the fallen mount.

| State | Minimum in Blender | Maximum in Blender |
|---|---|---|
| `Scaffold` | (-2, -2, 0) | (2, 1.959, 1.2455) |
| `Rubble` | (-1.868642, -1.881635, 0) | (1.921, 1.935074, 0.786428) |

## Surfaces

The six materials are `Concrete`, `Dark`, `Earth`, `Glass`, `Steel`, `TeamColor`. They share a single UV layout with embedded JPEG maps for base colour (2048 × 2048) and roughness (1024 × 1024, green channel). The bake includes surface wear, dust, streaks, concrete forms and light ambient occlusion.

`TeamColor` occupies **9.57%** of the visible finished model in a top-down orthographic projection. The estimate uses the first mesh hit in each cell of a 640 × 640 grid, excluding misses. The neutral panels are ready for runtime tinting.

## Reproduction and checks

Run these commands in this directory. The second starts a fresh Blender process, checks the GLB and rewrites these notes.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python build.py -- --check
```

Both previews use the same orthographic camera at 50° elevation and 68° from the front. The sun, desert plane and camera exist only for the renders.

The fresh Blender import passed the geometry, hierarchy, origin, texture, material and file size checks at rest. The game supplies state visibility, movement and smoke. In-game behaviour and clearance through animated poses remain untested.
