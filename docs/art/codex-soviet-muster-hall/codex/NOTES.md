# Soviet Muster Hall

The GLB contains **15,617 triangles** and weighs **2,134,424 bytes** (2.13 MB). The closed, finished state uses 10,414 triangles.

## Imported hierarchy

Coordinates in this table are Blender world coordinates in tiles, with Z up. The three states share the ground-centre pivot. The front faces Blender −Y and glTF +Z.

| Node | Parent | Triangles | Origin (X, Y, Z) |
| --- | --- | ---: | --- |
| `SovietMusterHall` | — | 0 | (0.0000, 0.0000, 0.0000) |
| `Building` | `SovietMusterHall` | 9,866 | (0.0000, 0.0000, 0.0000) |
| `Door` | `Building` | 548 | (-0.7190, -0.9630, 0.0410) |
| `Smoke` | `Building` | 0 | (0.9660, 0.9910, 1.7480) |
| `Scaffold` | `SovietMusterHall` | 2,064 | (0.0000, 0.0000, 0.0000) |
| `Rubble` | `SovietMusterHall` | 3,139 | (0.0000, 0.0000, 0.0000) |

`Door` is a closed single leaf. Its local origin lies on the left end of the slide line at the sill. The intended opening motion retracts it vertically into a slot below the sill along Blender −Z (glTF −Y). `Smoke` is an empty centred on the upper lip of the open exhaust. Their respective glTF coordinates are (-0.7190, 0.0410, 0.9630) and (0.9660, 1.7480, -0.9910).

For a finished hall, show `Building` and its children. During construction or after destruction, hide that subtree and show only the corresponding sibling. The GLB includes all states at the origin. An ordinary viewer may display all three together.

## Bounds after re-import

The finished model and the complete file both measure 3.000 × 3.000 × 1.748 tiles in Blender. The corresponding glTF size is 3.000 × 1.748 × 3.000. The roof is 1.080 tiles above the ground.

| State | Minimum (X, Y, Z) | Maximum (X, Y, Z) |
| --- | --- | --- |
| Finished | (-1.5000, -1.5000, 0.0000) | (1.5000, 1.5000, 1.7480) |
| Scaffold | (-1.4956, -1.5000, 0.0000) | (1.4795, 1.4695, 1.1730) |
| Rubble | (-1.4374, -1.4935, 0.0000) | (1.4894, 1.4695, 0.9682) |
| All nodes | (-1.5000, -1.5000, 0.0000) | (1.5000, 1.5000, 1.7480) |

## Surfaces

The six materials are `Concrete`, `Steel`, `Dark`, `Earth`, `Glass`, `TeamColor`. All meshes use one atlas layout. The file embeds a 2048 × 2048 sRGB base-colour JPEG and a 1024 × 1024 linear roughness JPEG with roughness in green. The script bakes procedural weathering and short-range ambient occlusion directly into the atlas, with independent occlusion for each state.

`TeamColor` covers **10.28%** of the visible finished model in plan view (22,557 of 219,499 surface hits on a 480 × 480 ray grid). Its weathered grey panels and stack bands are ready for a multiplicative tint.

## Rebuild and verification

Run `/opt/homebrew/bin/blender -b --factory-startup --python build.py` in this folder. The script starts a fresh Blender process to re-import the GLB, measure it, verify the hierarchy and textures, write this report, and render the actual exported meshes. To repeat just the audit, append ` -- --verify`.

The previews use an orthographic camera looking down 50° from the front right. The sandy ground, lighting and separation of the states are preview-only. The asset has no authored animation. Door motion, state switching, smoke and army tint are left to the game. No requested deliverable was omitted.
