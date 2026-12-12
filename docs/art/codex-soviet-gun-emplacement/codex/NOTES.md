# Soviet Gun Emplacement

The finished model has a long cannon between two sloped steel wings. The rear is open above the turntable. The generator has a short banded stack, and the destroyed state shows the barrel snapped in two across the collapsed shield.

Show `Building` and its children for the finished state. During construction or destruction, hide that branch and show only `Scaffold` or `Rubble` under the root. A generic glTF viewer may display all three at once.

## Export check

Blender 5.3.1 re-imported `gun-emplacement.glb` in a fresh scene. The file is 1,708,396 bytes (1.71 MB). There are **11,926 triangles** across all states and **7,138** in the finished state. One unit equals one game tile.

| Geometry | Blender minimum | Blender maximum | Dimensions |
| --- | --- | --- | --- |
| All nodes | (-1, -1, 0) | (1, 1, 0.895) | (2, 2, 0.895) |
| Finished | (-1, -1, 0) | (1, 1, 0.895) | (2, 2, 0.895) |
| Scaffold | (-1, -1, 0) | (1, 1, 0.7305) | (2, 2, 0.7305) |
| Rubble | (-1, -1, 0) | (1, 1, 0.53357) | (2, 2, 0.53357) |

The flat base is at height zero. Blender −Y becomes glTF +Z at the front. glTF uses Y up. The preview uses an orthographic camera looking down 50° from the front right. Its desert ground, camera and light are excluded from the export. There are no animation tracks.

## Hierarchy and world origins

| Node | Parent | Triangles | Blender XYZ | glTF XYZ |
| --- | --- | ---: | --- | --- |
| `SovietGunEmplacement` | — | 0 | (0, 0, 0) | (0, 0, 0) |
| `Building` | `SovietGunEmplacement` | 4,558 | (0, 0, 0) | (0, 0, 0) |
| `Turret` | `Building` | 1,388 | (0, 0.015, 0.248) | (0, 0.248, -0.015) |
| `Gun` | `Turret` | 1,192 | (0, 0.015, 0.68) | (0, 0.68, -0.015) |
| `Smoke` | `Building` | 0 | (0.47, 0.722, 0.706) | (0.47, 0.706, -0.722) |
| `Scaffold` | `SovietGunEmplacement` | 1,944 | (0, 0, 0) | (0, 0, 0) |
| `Rubble` | `SovietGunEmplacement` | 2,844 | (0, 0, 0) | (0, 0, 0) |

`Turret` turns about its vertical axis at the turntable. `Gun` pitches about local X through the trunnions. Its translation relative to `Turret` is (0, 0, 0.432) in Blender, (0, 0.432, 0) in glTF. The two axes share the same horizontal position.

## Silhouette and clearance

- The muzzle center is at (0, -0.929, 0.78756) in Blender, **0.944 tiles** ahead of the turning axis. The foremost lip reaches 0.94972 tiles. The barrel points toward Blender −Y at 6.5° above level.
- Two cross-sections of the thermal sleeve measure 0.0880 and 0.0851 tiles across, excluding the bands.
- The shield plates rise to 0.810 tiles and the observation hood reaches 0.895. The chimney ends at 0.706, 0.104 below the plates. The imported rim center matches the `Smoke` empty.
- The moving geometry stays within the square through a full turn. At rest pitch the audit sampled yaw every 5° and found no intersections with fixed geometry above the turntable seat.
- Both alternate states fit inside the finished bounds.

## Appearance

The six materials are `Concrete`, `Dark`, `Earth`, `Glass`, `Steel`, `TeamColor`. `TeamColor` covers **8.92%** of the finished silhouette from directly above. This counts 49,485 first hits out of 554,795 hits on a 768 × 768 ray grid. The weathered mid-grey paint wraps the lower shield and covers the generator deck and stack bands.

All meshes share one UV layout and two embedded quality-85 JPEGs. The 2048 × 2048 color bake includes formwork seams, concrete cracks, runoff, worn paint, rust, dust, soot and contact shading. The 1024 × 1024 surface texture carries roughness in green and metallic in blue. Weathering is baked procedurally in world space using the mesh triangles and ray samples.

## Rebuild and verify

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python build.py -- --verify
```

The first command rebuilds the GLB and both PNGs. The second re-imports the GLB, checks the asset limits and regenerates this report. All requested files and states are included. Runtime tinting, visibility switching and smoke are left to the game.
