# Ore Deposit

Original desert ore workings for a tile-based RTS. Blender 5.3.1 built the model and a fresh Blender process re-imported it. All dimensions are in tiles.

## Integration

`OreDeposit` sits at the ground centre. Its four direct children are identity transforms. Each contains one self-contained mesh. Enable exactly one stage at runtime. All four are visible and coincident on export.

| Stage | Mesh | Triangles | glTF X × Y (up) × Z | Low approach area |
| --- | --- | ---: | --- | ---: |
| `Full` | `Full_Mine` | 11,762 | 2.897 × 0.869 × 2.959 | 76.9% |
| `TwoThirds` | `TwoThirds_Mine` | 9,214 | 2.897 × 0.597 × 2.966 | 83.4% |
| `OneThird` | `OneThird_Mine` | 7,504 | 2.897 × 0.352 × 2.911 | 92.4% |
| `Empty` | `Empty_Mine` | 8,722 | 2.916 × 0.352 × 2.868 | 98.6% |
| **Total** | **4 meshes** | **37,202** | **2.916 × 0.869 × 2.966** | — |

The GLB is **4,526,192 bytes** (4.526 MB). Its glTF bounds run from `(-1.4424, 0.0000, -1.4932)` to `(1.4731, 0.8690, 1.4731)`. Triangle counts from the glTF index accessors match the fresh import. The service hoist is the highest point in OneThird and Empty. The last column shows the share of the 0.6–1.3 tile approach ring at or below 0.2 tiles, sampled from above on a 0.02 tile grid.

## Surface and construction

- `Rock` covers the benches, fines and broken stone. `Ore` covers dark metallic lumps. `Ground` covers the apron. `Salvage` covers the conveyor, hoist, three drums and boards.
- One shared 2048 × 2048 JPEG base-colour atlas was baked in UV space at quality 88. The embedded image uses bufferView 5 with no URI. There is one UV channel. Repeated rock, debris and equipment details reuse atlas areas. Retain COLOR_0 for the dust and contact shading.
- Roughness and metallic values are constant per material. There is no emission, external texture, camera, light or animation in the GLB.
- The pit floor sits 0.015 above the terrain. The surrounding spoil gives it depth. The drill holes have recessed walls. Soot, tyre treads and bucket grooves are baked surface details. No texture fallback was needed.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_ore_deposit.py` from this directory. The script exports, starts a fresh headless Blender process for verification and renders the imported model. The stage offsets, desert surface, sun and 2.1 × 0.95 × 0.85 truck reference box exist only in the 50° preview.
