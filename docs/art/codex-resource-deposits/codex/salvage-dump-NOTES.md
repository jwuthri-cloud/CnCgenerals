# Salvage Dump

One original city salvage node for the Paris map. `salvage_dump.glb` contains **31,627 triangles** and occupies **4,724,820 bytes** (4.725 MB).

## Switching stages

The sole root is the empty `SalvageDump`. Its four children are empties at the ground origin. Each contains one complete mesh. Show exactly one child at a time. All four overlap on import, with identity transforms and no visibility controls or animations.

| Stage | Mesh | Triangles | Width × depth × height in tiles | Centre peak |
|---|---|---:|---:|---:|
| `Full` | `Full_Surface` | 11,695 | 2.926 × 2.906 × 0.764 | 0.764 |
| `TwoThirds` | `TwoThirds_Surface` | 9,357 | 2.926 × 2.906 × 0.423 | 0.423 |
| `OneThird` | `OneThird_Surface` | 6,317 | 2.926 × 2.906 × 0.198 | 0.197 |
| `Empty` | `Empty_Surface` | 4,258 | 2.926 × 2.906 × 0.198 | 0.016 |

The glTF bounds in tiles are X [-1.4654, 1.4609], Y [0.0000, 0.7640] and Z [-1.4485, 1.4575]. Positive Y is up. The centre peak measures the inner 0.6 tiles. The retained skip sets the overall height after the last load. The paving is about 0.015 tiles thick.

## Surfaces

| Material | Roughness | Metallic |
|---|---:|---:|
| `Debris` | 0.890 | 0.00 |
| `Scrap` | 0.817 | 0.39 |
| `Paving` | 0.925 | 0.00 |

One shared 2048 × 2048 base-colour JPEG at quality 88 occupies 1,650,719 bytes in buffer view 5. It has no URI. The software bake includes the paving, oil, tyre marks, scratches, dust, soot, stone, zinc, iron, rust and wood. Faces reuse atlas regions for the same stock. Each state has its own contact shading in `COLOR_0`, multiplied into the atlas. Preserve vertex colours in the game material. Roughness is constant per material. No emission or external assets.

## Reproduction and checks

Run these commands from this folder in order. The second invocation checks the binary in a fresh Blender session.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_salvage_dump.py
/opt/homebrew/bin/blender -b --factory-startup --python build_salvage_dump.py -- --inspect
```

The script checks the GLB hierarchy, transforms, image storage, material channels, file size and triangle counts against the re-imported meshes. The 50° preview uses the imported meshes under a noon sun. The surround, lighting, camera, spacing and 2.1 × 0.95 × 0.85 truck envelope exist only for the render.

## Scope

The optional roughness image is omitted. The model was checked in Blender. Truck movement, stage switching and final map lighting have not been tested in the game.
