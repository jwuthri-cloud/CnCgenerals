# Iraq Forward Post

`forward-post.glb` is a Y-up binary glTF. One Blender unit equals one game tile. The origin is at ground centre. Blender −Y maps to glTF +Z, with the unloading apron on +X.

## Runtime states

The three states share a footprint. A viewer that enables all meshes will show them superimposed. Display only the meshes listed for the active state.

| State | Visible meshes | Triangles | Height in tiles |
| --- | --- | ---: | ---: |
| Deployed | `Base`, `Net`, `Mast` | 8,425 | 1.7600 |
| Under construction | `Scaffold` | 1,432 | 0.8912 |
| Destroyed | `Rubble` | 1,920 | 0.2627 |

`DropOff` is an empty at (0.570, 0, 0.654) in glTF, or (0.570, -0.654, 0) in Blender. The low rim surrounds a 0.554 × 0.536 tile bed. The front is open for approach. The static `Mast` can be hidden independently.

## Fresh Blender 5.3.1 import

The GLB is **2,026,580 bytes** (2.03 MB) with **11,777 triangles** across all states. Both the full scene and deployed camp span 2.000 × 2.000 tiles. Bounds below use Blender XYZ coordinates.

| Mesh set | Minimum | Maximum |
| --- | --- | --- |
| All nodes | (−1, −1, 0) | (1, 1, 1.7600) |
| Deployed | (−1, −1, 0) | (1, 1, 1.7600) |

| Node | Parent | Triangles |
| --- | --- | ---: |
| `IraqForwardPost` | — | 0 |
| `Base` | `IraqForwardPost` | 6,625 |
| `Net` | `IraqForwardPost` | 1,316 |
| `Mast` | `IraqForwardPost` | 484 |
| `Scaffold` | `IraqForwardPost` | 1,432 |
| `Rubble` | `IraqForwardPost` | 1,920 |
| `DropOff` | `IraqForwardPost` | 0 |

## Surface and lighting

Materials are `Canvas`, `Ground`, `Metal`, `Net`, `Paint`, `TeamColor`. `TeamColor` covers the forward right roof section and the plain recognition cloth on the net. The two neutral grey panels project onto 8.3% of the footprint from above, before occlusion.

The script bakes colour directly in UV space with reusable islands for repeated parts. One 2048 × 2048 JPEG at quality 88 carries the fabric, bags, painted steel, soil, wear and stains. The separate 512 × 512 net PNG carries the cutout alpha and scrim colours. The net uses glTF MASK. Each image has a bufferView and neither has a URI. All meshes use a single UV channel. There are no cameras, lights or animations in the GLB.

`preview.png` shows the deployed camp. `preview-states.png` shows setup on the left and destruction on the right. Both use the same 50° aerial angle and hard sunlight. The surrounding desert is render scenery only.

## Rebuild

Run in this folder with the supplied Blender installation.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_forward_post.py
```

The script generates the geometry and both textures locally, renders the previews and starts a fresh Blender process to import and check the GLB. No add-ons or external artwork are required beyond Blender's bundled glTF tools.

All requested parts were built. No flat-colour fallback was used. The checks cover the exported file and Blender re-import. In-engine team tint and state switching have not been tested.
