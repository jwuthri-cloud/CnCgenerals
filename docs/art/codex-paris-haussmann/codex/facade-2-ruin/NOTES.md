# Paris · facade-2-ruin

Checked in a clean Blender 5.3.1 process by importing `facade-2-ruin.glb`.

| GLB object | Parent | Triangles |
| --- | --- | ---: |
| `Paris_Facade2Ruin` | none | 0 |
| `Debris` | Paris_Facade2Ruin | 1,810 |
| `Walls` | Paris_Facade2Ruin | 1,184 |
| **Total** | | **2,994** |

* The binary is 503,828 bytes (492.0 KiB).
* The root is an empty at (0, 0, 0) with identity rotation and unit scale. Blender −Y faces the street, which is +Z in the Y-up GLB.
* Measured world bounds in Blender tiles are X [-1.0000, 1.0000], Y [-1.0000, 1.0000], Z [0.0000, 0.9870].
* Materials are `Dark`, `Iron`, `Stone`, `Trim`, `Zinc`. All share the same painted 1024 × 1024 sRGB JPEG at quality 88. Roughness is 0.90 and metallic is 0.
* The only image uses bufferView 4 with no URI. The file contains no lights, cameras or animation.
* Every directed triangle edge in each mesh has a matching return edge after joining identical positions across UV and normal seams.

## Tiling and limits

The street wall is at y = −0.92. The four arches are centred at x = −0.75, −0.25, +0.25 and +0.75. All four scree fans reach the street at y = −1 and z = 0.
At x = ±1 the party walls reach 0.987 and 0.962 tiles respectively. Both ends keep the string course at z = 0.44–0.47, projecting to y = −0.95. The highest debris vertex is 0.625 tiles.

The intact roof, main cornice and high balcony sections cannot continue across a collapsed plot under the 1.00 tile limit. These edges are deliberately broken. Loose zinc, a cornice fragment and a folded railing lie within the plot. Fine joints, glass fractures, iron scrolls and small stone chips are painted. The asphalt and lighting appear only in the preview.

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build_facade_2_ruin.py`
