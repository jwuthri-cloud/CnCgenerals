# Glide body

`build_glide_body.py` creates an original, unmarked RTS projectile with a blunt
nose tip, a flat charcoal underside, a widening pale upper shell and two swept,
outward-canted fins. A scorched rim frames a shallow, dark recess at the rear.
The nose band and tapered streaks are coloured mesh faces.

The model is 1 tile long and about 0.29 tiles wide including the fins. Its
origin is midway along the flight axis. The nose points toward Blender −Y
and glTF +Z. The export uses glTF +Y up.

## Exported geometry

The single root empty `GlideBody` has one mesh child, `Body`. The hull and
both fins are closed shells in that mesh. The fin roots overlap the hull.

| Part | Expected triangles |
| --- | ---: |
| Hull, including the nose and rear recess | 1,188 |
| Left fin | 156 |
| Right fin | 156 |
| **Total** | **1,500** |

| Material | sRGB | Roughness | Placement |
| --- | --- | ---: | --- |
| `Paint` | `#C9C5BA` | 0.64 | Upper shell and fin sides |
| `Dark` | `#282D32` | 0.72 | Nose, underside, fin leading edges and rear recess |
| `Scorch` | `#49372D` | 0.79 | Nose band, rear streaks, rim, fin tips and trailing edges |

All three materials are nonmetallic and use flat base colours without textures.

## Running in Blender 5.3.1

Run from the script folder after review.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_glide_body.py
```

The script starts with an empty scene and writes `glide-body.glb` beside
itself. It reads the GLB header and JSON to check the hierarchy, material
names, Z bounds and triangle count. It then creates temporary preview
objects and renders `preview.png` in Eevee. The 1024 × 512 image shows
the 50° view above the side view, both at the same scale with the nose
pointing left. Running again replaces both output files.
