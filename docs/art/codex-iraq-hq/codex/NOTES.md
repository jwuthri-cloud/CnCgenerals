# Iraq Headquarters

Original deployable command camp. One Blender unit equals one tile. The front vehicle gate faces Blender −Y, exported as glTF +Z. The root sits at the centre of the pad at ground level.

## Fresh-import measurements

| Node | Parent | Triangles |
|---|---|---:|
| IraqHQ | — | 0 |
| Base | IraqHQ | 8,666 |
| Net | IraqHQ | 1,988 |
| RadioTruck | IraqHQ | 2,928 |
| Antenna | RadioTruck | 296 |
| Dish | RadioTruck | 316 |
| Barrier | IraqHQ | 112 |
| Scaffold | IraqHQ | 2,928 |
| Rubble | IraqHQ | 2,287 |

**Total triangles** 19,521 across all three states. The completed camp uses 14,306.

**GLB size** 2,184,840 bytes (2.08 MiB).

| Bounds in Blender coordinates | Minimum (X, Y, Z) | Maximum (X, Y, Z) | Size in tiles |
|---|---|---|---|
| All nodes | (-2.0000, -2.0000, 0.0000) | (2.0000, 2.0000, 2.3009) | (4.0000, 4.0000, 2.3009) |
| Completed camp | (-2.0000, -2.0000, 0.0000) | (2.0000, 2.0000, 2.3009) | (4.0000, 4.0000, 2.3009) |
| Scaffold | (-2.0000, -2.0000, 0.0000) | (2.0000, 2.0000, 1.3900) | (4.0000, 4.0000, 1.3900) |
| Rubble | (-2.0000, -2.0000, 0.0000) | (2.0000, 2.0000, 0.4294) | (4.0000, 4.0000, 0.4294) |

## Finish and rig

Materials are `Canvas`, `Ground`, `Paint`, `Net`, `Metal`, `Dark`, `TeamColor`. All use one UV layer. The 2048 × 2048 JPEG is procedurally baked by the script. It contains packed soil and tyre impressions, spilled oil, cloth hems and runoff, sun fade, worn paint, brick, dusty rubber and metal. The 512 × 512 RGBA PNG contains the knotted net and its cut scrim. Roughness is constant per material.

The eight-mast scrim spans 6.61 square tiles in plan (41% of the pad), including the openings in its fabric. Mid-grey TeamColor occupies roof bays and three recognition cloths. A top-down sample of the finished asset, accounting for the net mask, put TeamColor at about 10% of visible surfaces above 0.4 tile. The roof-mounted Antenna pivots at its socket, Dish turns about its pedestal and Barrier lifts about its hinge (local glTF Z).

Show Base, Net, RadioTruck, Antenna, Dish and Barrier for the completed building. Show Scaffold alone for construction or Rubble alone for destruction. All three states share a ground-centred footprint. The preview scene, lights and camera are created after export.

## Packed images

| Image | MIME type | Buffer view | URI |
|---|---|---:|---|
| Field surfaces | image/jpeg | 4 | absent |
| Knotted scrim | image/png | 45 | absent |

Rebuild with `/opt/homebrew/bin/blender -b --factory-startup --python build_hq.py`. The build verifies the exported GLB in a second factory-startup Blender process. No flat-colour fallback was needed.
