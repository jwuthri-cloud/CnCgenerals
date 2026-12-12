# Paris quay wall with steps

`quay-wall-steps.glb` is **252,308 bytes**. The GLB index count and the fresh Blender 5.3.1 import both give **1,120 triangles**.

| Object | Parent | Triangles | Materials |
| --- | --- | ---: | --- |
| `Paris_QuayWallSteps` | None | 0 | Empty |
| `Paris_QuayWallSteps_Stone` | `Paris_QuayWallSteps` | 698 | Stone, Paving |
| `Paris_QuayWallSteps_Iron` | `Paris_QuayWallSteps` | 422 | Iron |

## Placement

- glTF bounds in tiles are X -1.00 to 1.00, Y -5.60 to 0.30, Z -0.50 to 0.50. The footprint is 2.00 × 1.00.
- Blender bounds are X −1.00 to 1.00, Y −0.50 to 0.50 and Z −5.60 to 0.30. The empty and both child meshes have identity transforms. The root is at the street-height centre.
- The river faces glTF +Z. The opening is 0.367 tile wide. Two threshold drops reach the first of three 12-rise flights. They alternate between the outer and inner lanes in a 0.36-deep recess. Both turns have stone landings. The bottom landing is at −5.00, above the water at −5.25.
- Each end retains the standard quarter-tile section. The joint pattern repeats at whole tiles. Local staining fades before the cuts.

## Texture and checks

All three materials use one packed 1024 × 1024 sRGB JPEG at quality 88. Its image entry has a bufferView and no uri. Each mesh uses one UV layer. The surface bake uses about 175 texels per tile, with shared coordinates for matching stonework and repeated small parts. Wear, soot, courses, mortar, lower-wall damp and moss are baked into the base colour.

The fresh import was checked before adding the preview camera, overcast lighting, street and water. The GLB contains only the root and two meshes.

## Limitations

The exact visual match to neighbouring kit textures could not be tested without a separate plain quay asset. The end profiles and course spacing follow the supplied dimensions. The bake succeeded without a flat-colour fallback.

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build_quay_wall_steps.py`
