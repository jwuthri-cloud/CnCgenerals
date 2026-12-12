# Paris quay wall

One tile, with the water on glTF +Z (Blender −Y). The pivot is at (0, 0, 0), the tile centre at pavement height. One unit equals one game tile.

## Verified GLB

| Object | Parent | Materials | Triangles |
| --- | --- | --- | ---: |
| `Paris_QuayWall` (empty) | None | — | 0 |
| `Paris_QuayWall_Stone` | `Paris_QuayWall` | Stone, Paving | 186 |
| `Paris_QuayWall_Iron` | `Paris_QuayWall` | Iron | 232 |
| **Total** | | | **418** |

The file is **217,336 bytes**. Counts from the glTF triangle indices agree with a clean Blender import. All transforms are identity and the two flat cuts have identical profiles.

| glTF axis | Minimum | Maximum | Span |
| --- | ---: | ---: | ---: |
| X | -0.50 | 0.50 | 1.00 |
| Y (height) | -5.60 | 0.30 | 5.90 |
| Z (river) | -0.50 | 0.50 | 1.00 |

All three materials share one 1024 × 1024 sRGB JPEG (186,832 bytes, quality 88), embedded via `bufferView` with no `uri`. One UV set uses 240 texels per tile on the planar runs. The buried back and the two end cuts reuse the same masonry charts. The script bakes colour directly in UV space, including the bonds, worn edges, soot, flood stains, moss and rivet heads. Both coping chips are modelled.

The preview uses the imported GLB, with an orthographic camera 50° down and 25° off the river normal. The water at −5.25, street at 0, camera and lighting are preview-only.

No known omissions or flat-colour fallback.

## Rebuild and check

Run these in the asset folder with Blender 5.3.1. The second command inspects the saved GLB in a new process without rebuilding it.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_quay_wall.py
/opt/homebrew/bin/blender -b --factory-startup --python build_quay_wall.py -- --check
```
