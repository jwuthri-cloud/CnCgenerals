# Paris · Five-arch river crossing

Verified against the binary and re-imported in a fresh Blender 5.3.1 process.

| Object | Parent | Materials | Triangles |
| --- | --- | --- | ---: |
| `Paris_BridgeArchesLong` (empty) | — | — | 0 |
| `Paris_BridgeArchesLong_Stone` | `Paris_BridgeArchesLong` | Stone, Paving | 6,644 |
| `Paris_BridgeArchesLong_Iron` | `Paris_BridgeArchesLong` | Iron | 736 |
| **Total** | | | **7,380** |

- `bridge-arches-long.glb` is **706,056 bytes**. The mesh counts use the GLB triangle indices.
- The deck centre is the origin. All transforms are identity. One unit is one tile.
- glTF bounds in X, Y, Z run from (-3.000, -6.000, -9.000) to (3.000, 1.448, 9.000). The footprint is 6.00 × 18.00 tiles and the total height is 7.448.
- Blender bounds in X, Y, Z run from (−3, −9, −6) to (3, 9, 1.448).
- All three materials use UVMap and one 212,103-byte embedded 1024 × 1024 sRGB JPEG. The image has bufferView 4 and no URI. The base colour was baked procedurally in UV space at quality 88. Repeated masonry and castings share areas of the atlas.
- The preview uses a 49° orthographic view from the positive X side with a small positive glTF Z offset. The water at −5.25, street surfaces at 0, bank faces, lighting and camera are preview scenery only.

## Design and limitations

The 16-tile opening leaves 2.48 tiles per arch between four 0.90-tile piers. A shallow central curve blends into steeper haunches to meet the crown at −0.55 and the springing at −3.40. The quay parapets continue along the outer land strips, leaving the four-tile road clear. The coping break and snapped balusters are on the positive X side. Lantern glass is unlit. This kit piece omits concealed contact faces where the pavement, rails and underlying masonry meet.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_bridge_arches_long.py` in this directory. The script creates the atlas, packs it, exports the model, then invokes a fresh headless Blender to verify the file and render the preview from the import.
