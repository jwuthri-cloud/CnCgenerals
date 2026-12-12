# Paris · Concorde obelisk and fountains

Original static RTS landmark built in Blender 5.3.1. One unit equals one game tile.
The unrotated root sits at street level in the centre of the square. The fountain
axis runs along X and the main pedestal panel faces glTF +Z.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_concorde_obelisk.py` in this directory.
The script builds from an empty scene, bakes the base colour procedurally,
exports the model, starts a second factory-default Blender to test the saved
file, and renders `preview.png` and `preview-top.png`. The ground outside the
square, the sky, the daylight source and the camera appear only in the previews.

## Export check

Fresh Blender re-import of `concorde_obelisk.glb`

| Object | Type | Parent | Materials | Triangles |
|---|---|---|---|---:|
| `Base` | MESH | Paris_ConcordeObelisk | Granite, Stone, Bronze, Paving | 1829 |
| `Fountain_1` | MESH | Paris_ConcordeObelisk | Stone, Bronze | 2380 |
| `Fountain_2` | MESH | Paris_ConcordeObelisk | Stone, Bronze | 2386 |
| `Obelisk` | MESH | Paris_ConcordeObelisk | Granite, Stone, Gilt | 944 |
| `Paris_ConcordeObelisk` | EMPTY | — | — | 0 |

- **7,539 triangles** in Blender and 7,539 in the glTF index buffers. 94.2% of the 8,000 limit.
- **1,224,412 bytes** (1.224 MB).
- Dimensions in glTF order (X, height, Z) are **5.0000 × 6.0000 × 5.0000**.
- Bounds are X [-2.5000, 2.5000], Y [0.0000, 6.0000], Z [-2.5000, 2.5000].
- Materials are Bronze, Gilt, Granite, Paving, Stone.
- One UV set and one 2048 × 2048 base-colour JPEG, quality 88. Image uses bufferView 4 and has no URI.
- No animations, lights, cameras or external files in the GLB.

## Construction and limits

The paving, granite bands, plain framed panels, courses, patina, waterlines,
scorch marks and dark edge wear share a single colour atlas. Basin slabs,
the rim breach, fallen bowl, damaged shaft, impact pits, debris and bent
lamp are part of the static geometry. Fountain 1 is on the negative X side.
The orthographic previews use the packed colour image and soft daylight.
The steps have clearance inside the kerb. The broken rim faces the front
on the positive X side. The other fountain holds the fallen upper dish.
Fine relief and surface dirt are baked into colour only. There is no
separate normal map, water, lighting effect or simulated destruction.

