# China Drone Bomber

`drone-bomber.glb` is a static game asset. Blender 5.3.1 re-imported the file and checked its geometry against the indexed triangles in the GLB.

## Dimensions and hierarchy

- **8,412 triangles** in total and **696,324 bytes** (0.696 MB).
- The wingspan is **2.000 tiles**, the nose-to-tail length is **1.450** and the landed height is **0.450**. Set `lengthTiles` to 2.0.
- Blender XYZ bounds run from (-1.00000, -0.54000, 0) to (1.00000, 0.91000, 0.45000). One Blender unit equals one tile.

| Node | Type | Parent | Triangles | Blender origin XYZ | glTF origin XYZ |
|---|---|---|---:|---|---|
| `ChinaDroneBomber` | empty | — | 0 | (0, 0, 0) | (0, 0, 0) |
| `Body` | mesh | ChinaDroneBomber | 6,888 | (0, 0, 0) | (0, 0, 0) |
| `Gear` | mesh | Body | 1,524 | (0, 0.15500, 0.15600) | (0, 0.15600, -0.15500) |
| `Exhaust` | empty | Body | 0 | (0.34000, 0.27200, 0.35100) | (0.34000, 0.35100, -0.27200) |
| `Exhaust2` | empty | Body | 0 | (-0.34000, 0.27200, 0.35100) | (-0.34000, 0.35100, -0.27200) |

All transforms have zero rotation and unit scale. The nose faces Blender −Y and glTF +Z. The ground pivot lies under the middle of the central body. All three tires touch Blender Z = 0.

Hide `Gear` as one unit during flight. Its origin is on the transverse line through the main gear mounts. It includes the legs, wheels, trim and open gear doors. The pair of long, closed belly doors is fixed to `Body`. The two unrotated exhaust empties sit at the nozzle exits, left (+X) then right (−X) as viewed facing forward. Both marker positions were checked against the circular rims of the imported mesh. Aft is glTF −Z. No animation, lights or cameras are included.

## Surfaces

- Materials are `Paint`, `TeamColor`, `Dark`, `Metal`, `Glass`. The tinted areas are the outer wing panels and the connecting horizontal tailplane.
- **TeamColor covers 10.18%** of the visible top silhouette. The olive and brown paint masks cover approximately **39.4%**. A depth buffer samples the imported meshes at 1,000 pixels per tile, counting only the uppermost surface and excluding ground and shadows.
- One UV set and one embedded 2048 × 2048 base-colour JPEG at quality 88. The image occupies 385,594 bytes in bufferView 4 and has no URI. All five materials share it.
- The bake includes the angular camouflage, panel seams, dark edge wear, intake shading, exhaust deposits, faint vent streaks and underside dust. Roughness and metalness are material constants.

## Reproduction

Run the first command to build from an empty scene, bake, export, re-import, validate and render. The second command independently checks the saved asset in a fresh Blender process.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python-exit-code 1 --python build.py -- --verify
```

Both orthographic previews use the imported game asset with a temporary sunlit desert floor. The front three-quarter camera looks down 50°. The second camera looks straight down.

## Limitations

The overhead views largely conceal the chin sensor, wheels and closed underside doors. The optional roughness texture is omitted. The colour bake succeeded and no required part was skipped.
