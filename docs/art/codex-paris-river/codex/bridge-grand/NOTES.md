# Paris grand steel arch

Verified by importing the GLB into a clean Blender scene. Geometry counts agree with the GLB index accessors.

| Object | Parent | Triangles | Materials |
| --- | --- | ---: | --- |
| `Paris_BridgeGrand` | None | 0 | Empty |
| `Paris_BridgeGrand_Stone` | `Paris_BridgeGrand` | 1,418 | Stone, Paving |
| `Paris_BridgeGrand_Iron` | `Paris_BridgeGrand` | 8,518 | Iron, Dark, Gilt |
| **Total** | | **9,936** | **5 materials** |

- **bridge-grand.glb** weighs 857,404 bytes. All five materials use the same packed 1024 × 1024 base-colour JPEG (190,646 bytes, quality 88). The image has a bufferView and no URI.
- **Geometry** measures 8.00 × 18.00 tiles in plan. In glTF, X runs from −4 to +4, Y from −6 to +3.60 and Z from −9 to +9. In Blender, X runs from −4 to +4, Y from −9 to +9 and Z from −6 to +3.60. The pivot is the deck centre at (0, 0, 0).
- **Construction** uses one open span of five box ribs. The two outside ribs have projecting flanges and circular spandrel bracing. The wall faces stop at −5.60. Submerged bearing foundations reach −6.00 without introducing a river pier. The road remains level at 0.
- **Wear** includes a scorched pylon with a lost finial, impact scars, one broken three-light lamp and a gap in the +X railing. There is no debris on the road.
- **Texture** was baked procedurally in UV space, including the ashlar, tide marks, moss, road repairs and dark wear. The road and walks have unique UVs. Repeated courses, metal sections and trim reuse atlas areas. Small fittings have extra resolution for legibility. No flat-colour fallback was needed.
- **Preview** uses an orthographic view from +X toward the front at 49° elevation. Its water, street surfaces, camera and soft lighting are excluded from the model.
- **Integration** follows the supplied quay section. No adjacent kit meshes were available for a side-by-side seam check.

## Rebuild

Run both commands in this directory, the second in a fresh process for the re-import check.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_bridge_grand.py
/opt/homebrew/bin/blender -b --factory-startup --python build_bridge_grand.py -- --check
```
