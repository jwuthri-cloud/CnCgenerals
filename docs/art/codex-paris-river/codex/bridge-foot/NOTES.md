# Paris steel-and-stone footbridge

An original single span with three curved plate girders, stone bearing shelves and two full-width abutments. The middle four tiles are clear and flush at height 0. Raised flagstone walks carry the railings and four unlit lanterns. A torn bay on the +X side aligns with a scorch on the paving and impacts on the girder.

## Export

Verified by importing the exported model in a fresh Blender process. Imported triangle counts agree with the GLB index buffers.

| Object | Type | Parent | Triangles | Materials |
| --- | --- | --- | ---: | --- |
| `Paris_BridgeFoot` | Empty | None | 0 | None |
| `Paris_BridgeFoot_Stone` | Mesh | `Paris_BridgeFoot` | 362 | Stone, Paving |
| `Paris_BridgeFoot_Iron` | Mesh | `Paris_BridgeFoot` | 2,122 | Iron |
| **Total** | | | **2,484** | |

- `bridge-foot.glb` is 333,060 bytes. Coordinates are glTF Y-up in game tiles.
- Bounds are X -3.000 to 3.000, Y -5.600 to 0.746, Z -4.500 to 4.500. The root pivot is (0, 0, 0), at deck centre.
- Iron, Paving, Stone share a single baked 1024 × 1024 base-colour JPEG at quality 88, embedded in a bufferView with no URI. Repeated parts reuse UV regions.
- No camera, lighting, animation or preview scenery is exported.

## Design decisions

- The bridge has no pier. The lowest points are the quay footings at −5.60. The kit's −6.00 depth applies to river piers.
- The abutment faces are 0.06 landward of Z ±2.50. The cordons reach the water edges. The clear crossing uses steel railings in place of a solid parapet across the approaches.
- Thin square steel bars keep the railings open with an opaque JPEG. Weathering, impacts and mortar are baked into the base colour.

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_bridge_foot.py` in this directory to rebuild the model, check the GLB and render the preview.
