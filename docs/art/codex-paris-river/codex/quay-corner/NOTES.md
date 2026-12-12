# Paris quay corner

One-tile outside bend in the Seine river kit. Water faces glTF +Z and +X. The −X and −Z ends are flat joining sections. The root sits at the centre of the tile at street height.

## Verified export

A fresh Blender 5.3.1 process imported `quay-corner.glb`. The re-imported triangle counts match the indexed primitives in the binary.

| Object | Parent | Materials | Triangles |
| --- | --- | --- | ---: |
| `Paris_QuayCorner` | None | None | 0 |
| `Paris_QuayCorner_Stone` | `Paris_QuayCorner` | Stone, Paving | 208 |
| `Paris_QuayCorner_Iron` | `Paris_QuayCorner` | Iron | 408 |
| **Total** | | | **616** |

- File size is **192,656 bytes**.
- glTF X spans -0.50 to +0.50, Y spans -5.60 to +0.30 and Z spans -0.50 to +0.50. The footprint is 1.00 × 1.00 tiles and the height is 5.90 tiles.
- All three materials share one UV atlas and one 1024 × 1024 base-colour JPEG, baked at a nominal 168 pixels per tile and encoded at quality 88. The image is embedded in `bufferView` 4 with no `uri`. The bake succeeded.
- The preview was rendered from the re-imported GLB with a 50° orthographic camera. The green-grey water at −5.25, asphalt at 0, camera and overcast lighting exist only in the preview.

## Construction and limits

The wall, parapet and paving share a solid exterior. The paving slab is 0.09 thick and runs to X +0.26 under the east parapet. Its exposed surface ends at X +0.18, where the parapet starts. The chipped coping, rounded cordon and mooring ring are modelled. The courses, long alternating quoins, scars, soot, moss and tide marks are baked in colour.

The section and course offsets follow the supplied dimensions. No neighbouring straight-wall asset was supplied for a direct side-by-side seam check.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_quay_corner.py` in this folder. The script launches a second factory-startup process to verify the GLB and make the preview. To repeat just the import, checks and render, append `-- --verify`.
