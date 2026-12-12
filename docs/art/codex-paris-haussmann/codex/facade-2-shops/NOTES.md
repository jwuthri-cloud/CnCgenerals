# Paris facade with two shops

`facade-2-shops.glb` is **409,932 bytes**. Blender 5.3.1 measured **2,844 triangles** in a fresh process after import. Counts match the binary index buffers.

## Hierarchy

| Object | Parent | Triangles |
| --- | --- | ---: |
| `Paris_Facade2Shops` | — | 0 |
| `Walls` | `Paris_Facade2Shops` | 1,516 |
| `Roof` | `Paris_Facade2Shops` | 940 |
| `Ironwork` | `Paris_Facade2Shops` | 48 |
| `Shops` | `Paris_Facade2Shops` | 235 |
| `Debris` | `Paris_Facade2Shops` | 105 |
| **Total** | | **2,844** |

## Placement and tiling

- World bounds in Blender tiles are X [-1, 1] · Y [-1, 1] · Z [0, 2.8]. The root empty has an identity transform at the centre of the footprint at street level. Blender −Y faces the street and maps to glTF +Z.
- Both party walls match. The roof passes through (depth, height) pairs (0.08, 1.90), (0.20, 2.36), (0.38, 2.50) and (2.00, 2.50). The full-width cornice reaches depth 0 at height 1.90. The zinc roll and folded seams sit on the slopes.
- Slab tops meet both edges at 0.80 and 1.44. Their top rails reach 0.89 and 1.53. The checks compare the profiles at x = −1 and x = +1 and test the corners of all 16 window recesses and four dormer panes.
- A grid of rays from all six directions checked for exposed gaps in the exterior. The model is an exterior shell with attached detail meshes.

## Finish

`Stone`, `Zinc`, `Iron`, `Dark` and `Trim` share one UV set and one 1024 × 1024 base-colour JPEG exported at quality 88. The embedded image occupies 203,240 bytes in bufferView 4 and has no URI. Metallic is 0 and roughness ranges from 0.87 to 0.91. There are no other maps.

The green and oxblood shops have unlettered fascias and torn canvas. The right shop has the dented shutter. Broken glass is painted over dark, closed panes. The iron scrollwork is painted on opaque panels.

## Build and limitations

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_facade_2_shops.py` in this folder. The script builds the model, exports it, then launches a clean Blender process for checks and rendering.

The preview shows the reimported GLB at 50° elevation and 23° from the street normal. Only the preview scene contains asphalt, lights and a camera.

The dormer glass is at depth 0.104 to clear the slope at the specified sill height. The thin rear coping is flush with the back wall to preserve the footprint and the 2.50 roof plane. No requested deliverables were omitted.
