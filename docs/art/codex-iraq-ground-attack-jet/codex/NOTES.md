# Iraq Ground Attack Jet

This original game mesh faces Blender −Y and glTF +Z. One Blender unit equals one tile. The root is at ground level beneath the mid-fuselage.

## Verified binary

The GLB contains **7,214 triangles** and occupies **917,672 bytes**. The re-imported aircraft measures **1.900 long × 1.450 wide × 0.500 high** in tiles. Its Blender XYZ bounds run from (-0.725, -0.950, 0.000) to (0.725, 0.950, 0.500). The bottoms of the tyres touch Z = 0. The value of `lengthTiles` is 1.9.

| Object | Parent | Origin in Blender XYZ | Triangles |
| --- | --- | --- | ---: |
| `IraqGroundAttackJet` | — | (0.000, 0.000, 0.000) | 0 |
| `Body` | IraqGroundAttackJet | (0.000, 0.000, 0.000) | 5,790 |
| `Gear` | Body | (0.000, 0.115, 0.158) | 1,424 |
| `Exhaust` | Body | (-0.079, 0.950, 0.212) | 0 |
| `Exhaust2` | Body | (0.079, 0.950, 0.212) | 0 |

All rotations are zero. Gear has a common pivot at the main strut attachments and includes the wheels, legs and open doors. Hide the complete Gear node for flight. Exhaust and Exhaust2 sit on the left and right exit planes. Their glTF XYZ positions are (−0.079, 0.212, −0.950) and (0.079, 0.212, −0.950). The engine effect can extend along glTF −Z.

## Finish and coverage

The materials are `Paint`, `TeamColor`, `Dark`, `Metal` and `Glass`. A single 2048 × 2048 sRGB JPEG contains the baked surface colour and weathering on one shared UV layout. All five materials reference the same glTF texture. The image uses bufferView 4 with no URI. Each material supplies constant roughness. The canopy uses translucent smoked glass.

The grey tips, fin and spine band cover **9.48%** of the top view. This is the fraction of aircraft pixels with TeamColor nearest the camera in a 1,250 × 1,600 orthographic depth test of the re-imported geometry. Ground and shadows are excluded. A separate check of the soft paint mask put light brown on about 33% of the visible two-tone paint.

## Rebuild and checks

Run these commands in this directory with Blender 5.3.1.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python build.py -- --check
```

The second command repeats the GLB and scene checks without rendering. The two previews use the imported file, with a procedural sand plane, sky, sun and orthographic camera added after import. The binary excludes the preview scene and contains no animation.

## Scope

Flight checks at about 60 and 120 pixels used the exported model with Gear hidden. The gear switches visibility as one unit. There is no animated retraction. Fine seams, fasteners, grime and soot are baked into the colour image. The optional roughness map was omitted.
