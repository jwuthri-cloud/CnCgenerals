# Arc de Triomphe

Original static landmark made with Blender 5.3.1. The street is at zero and one Blender unit equals one game tile. The front faces glTF +Z.

## Verified export

A fresh factory-startup Blender process re-imported `arc_de_triomphe.glb`. The imported triangle count agrees with the GLB index buffers.

- **13,018 triangles** (86.8% of the 15,000 limit)
- **1,815,744 bytes** (1.816 MB) for the complete GLB
- **5 × 3.6 × 5** in glTF order (x, height, z)
- Bounds of x from −2.5 to 2.5, height from 0 to 3.6, z from −2.5 to 2.5
- Arch width and depth at the cornice are 3.352 × 1.726. The highest fallen stone reaches 0.222 above the street.
- Root pivot at (0, 0, 0). No camera, light or animation in the GLB.

| Object | Parent | Material | Triangles |
| --- | --- | --- | ---: |
| Paris_ArcDeTriomphe | — | — | 0 |
| Arch | Paris_ArcDeTriomphe | Stone | 3,668 |
| Arch_Reliefs | Paris_ArcDeTriomphe | Stone | 4,712 |
| Base | Paris_ArcDeTriomphe | Paving | 2,484 |
| Base_Chains | Paris_ArcDeTriomphe | Iron | 864 |
| Base_FallenStone | Paris_ArcDeTriomphe | Stone | 1,290 |
| **Total** | | | **13,018** |

## Texture and simplifications

All three matte materials use the same embedded 2048 × 2048 base-colour JPEG (908,084 bytes, quality 88). The container has one image with a `bufferView` and no `uri`. The script bakes the colour directly into a measured UV atlas. Each mesh has one UV set. Repeated trim, shields and bollards reuse areas of the atlas.

The four large carvings are abstract faceted folds. The smaller reliefs, masonry, vault coffers, roof seams, cobbles and soot use painted depth in the colour map. Solid ribs cross the vaults. The chains are simplified to continuous sagging strands at game scale. The broken cornice and parapet are cut into the mesh. No flat-colour fallback was needed.

## Rebuild

Run from this folder with `/opt/homebrew/bin/blender -b --factory-startup --python build_arc_de_triomphe.py`. The script builds and checks the GLB before rendering both previews. The grey ground outside the 5 × 5 terrace is for the renders only.
