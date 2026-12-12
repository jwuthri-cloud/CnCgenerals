# China AA Missile Carrier

`build_aa_missile_carrier.py` builds one original 6×6 game vehicle. It has a
faceted boat nose, an offset driver's station, three evenly spaced axles,
two raised banks of four capped tubes and a dark rectangular radar panel.
All details are fixed exterior geometry. The model has no animation or markings.

## Review and run

The script has been reviewed by inspection only. The counts below are calculated
from the mesh sections. The script measures the actual export when run.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_aa_missile_carrier.py
```

Run from this directory. The script starts with an empty factory scene and
writes both outputs beside itself.

- `aa-missile-carrier.glb` contains the vehicle alone, with Y up and the nose
  pointing along +Z. The script reads back the GLB hierarchy, material assignments,
  primitive counts, image data and transformed vertex positions. It raises on
  a failed model check, including dimensions outside 0.01 tile or a file of
  3,000,000 bytes or more.
- `preview.png` is a 1024 × 512 Eevee sheet under warm sunlight. The left
  view looks down 50° from the front quarter. The right view looks broadside
  from 3° above horizontal to keep the ground visible. The script reuses the
  preview path for each 512 × 512 render before saving the combined sheet.
  It adds the sand, lights and camera only after checking the GLB.

## Geometry and pivots

One Blender unit equals one tile. The design measures **2.00 long × 0.85 wide
× 0.85 high**. The expected glTF bounds are X from −0.425 to +0.425, Y from
0 to 0.85 and Z from −1 to +1. The tyres touch the ground at Y = 0 in glTF.

| Node | Contents | Blender pivot (X, Y, Z) | Expected triangles |
| --- | --- | --- | ---: |
| `ChinaAaMissileCarrier` | Root empty at the footprint centre | (0, 0, 0) | 0 |
| `Hull` | Armour, axles, driver's station, deck and fixed fittings | (0, 0, 0) | 2,644 |
| `Wheels` | All six tyres, tread blocks, rims and hubs in one mesh | (0, 0, 0) | 5,616 |
| `Turret` | Ring, turret housing, both tube banks, mast and panel | (0, 0.058, 0.438) | 3,916 |
| **Total** | | | **12,176** |

All three meshes are direct children of the root. Blender −Y maps to glTF +Z.
The turret turns around Blender Z at the centre of the ring. Its glTF pivot
is (0, 0.438, −0.058) with Y as the vertical axis.

## Materials

| Name | Use |
| --- | --- |
| `Paint` | Matte sand-grey armour with angular dark olive and brown camouflage |
| `Dark` | Charcoal tyres, tube caps, recesses and radar face |
| `Metal` | Dull worn steel rims, guards, cable and hardware |
| `Canvas` | Khaki stowage covers, bands and grille slats |
| `Glass` | Dark, low-gloss periscopes and lamp lenses |
| `TeamColor` | Untinted sRGB #808080 on the roof, turret sides and upper hull side plates |

Smart UV Project lays out the painted faces together. A Python raster pass
samples the same pattern across all three meshes, darkens sharp edges and
adds dust toward the ground. A narrow strip in the same UV layout supplies
the charcoal dust gradient. The textured GLB embeds one 1024 × 1024 JPEG.
`TeamColor` stays independent of the image for game tinting.

If baking or embedding the texture fails, the script prints the exception,
removes the texture links and UV maps, and exports the six flat colours.
That fallback omits the camouflage, dust and edge wear. The geometry,
hierarchy, size and material checks still run before the preview.
