# Paris · Short stone bridge

`bridge-arches-short.glb` is 468,016 bytes and contains **4,092 triangles**. The primitive index counts agree with a fresh Blender 5.3.1 import.

| Object | Parent | Materials | Triangles |
| --- | --- | --- | ---: |
| `Paris_BridgeArchesShort` | None | Empty | 0 |
| `Paris_BridgeArchesShort_Iron` | `Paris_BridgeArchesShort` | Iron | 408 |
| `Paris_BridgeArchesShort_Stone` | `Paris_BridgeArchesShort` | Stone, Paving | 3,684 |

## Placement

The root pivot is the road centre at (0, 0, 0). One unit equals one tile. Mesh transforms are identity. The footprint measures 6.000 × 7.000 tiles.

| Coordinates | X | Y | Z |
| --- | --- | --- | --- |
| glTF | -3.000 to 3.000 | -6.000 to 1.072 | -3.500 to 3.500 |
| Blender | -3.000 to 3.000 | -3.500 to 3.500 | -6.000 to 1.072 |

The waterline is −5.25. The abutments reach −5.60 and the central pier reaches −6.00. The 4-tile carriageway is level at 0.00. The flagstone walks are at +0.05. The quay copings meet the water edges at ±2.50.

## Surface and verification

All three materials sample one 1024 × 1024 JPEG baked by the script at quality 88. The GLB has one embedded image with a bufferView and no uri. Each mesh uses one UV set. Repeated stonework shares atlas regions. The street, water, camera and overcast lighting are preview scenery only.

## Design choices and limits

The narrow arch openings have rounded crowns and elongated haunches to achieve a rise of two tiles. The two faces of the pier carry the projecting stone refuges. Joint relief, water staining, soot and small impact pits are painted into the colour map. The gap in the coping is modeled. No separate bump, displacement or light maps are used.

## Rebuild

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_bridge_arches_short.py
```

The script also starts an empty Blender process to check the new GLB and refresh these measurements. Append `-- --verify` to run the check alone.
