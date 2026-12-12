# Iraq Jet Apron

Original mobile field camp for the 2041 setting. Built and re-imported with Blender 5.3.1.

**19,680 triangles** across all states. The finished building uses 12,240. The GLB is 2,476,792 bytes (2.477 MB).

## Geometry and visibility

The root empty `IraqJetApron` sits at the centre of the ground plane. All nine other nodes are direct children. Show only the pair `Base` and `Net`, only `Scaffold`, or only `Rubble`. A generic viewer may initially show all overlapping states.

| Mesh | Triangles | Height of highest point (tiles) |
| --- | ---: | ---: |
| `Base` | 9,912 | 2.0560 |
| `Net` | 2,328 | 0.8266 |
| `Scaffold` | 3,709 | 0.7030 |
| `Rubble` | 3,731 | 0.3318 |

One Blender unit equals one tile. The taxi entries face Blender −Y and glTF +Z. Bounds below use Blender X, Y, Z after a fresh import.

| Set | Minimum | Maximum | Dimensions |
| --- | --- | --- | --- |
| All states | (-2.0, -2.0, 0.0) | (2.0, 2.0, 2.056) | 4.0 × 4.0 × 2.056 |
| Finished | (-2.0, -2.0, 0.0) | (2.0, 2.0, 2.056) | 4.0 × 4.0 × 2.056 |

## Attachment points

All five sockets are unrotated empties at ground level. Aircraft are supplied by the game.

| Node | glTF X | glTF Y | glTF Z |
| --- | ---: | ---: | ---: |
| `Pad1` | -1.245 | 0 | 0.8 |
| `Pad2` | 0.225 | 0 | 0.8 |
| `Pad3` | -1.245 | 0 | -0.78 |
| `Pad4` | 0.225 | 0 | -0.78 |
| `DropOff` | 1.48 | 0 | 1.47 |

## Finish and export

Materials are `Ground`, `Metal`, `Canvas`, `Paint`, `TeamColor`, `Net`.
The neutral `TeamColor` cloth covers about 8.1% of the footprint in plan, across the hangar roof and the recognition panel on the rear-left net.

A single UV channel uses a shared 2048 × 2048 JPEG atlas baked by the script at quality 88. Repeated elements reuse islands. Steel perforations, oil, gravel, tyre wear and panel seams are texture detail. The 512 × 512 RGBA PNG supplies only the net with alpha masking. Both images have embedded buffer views and no URI.

The desert surround, sun and orthographic camera are preview-only. Both previews use a 50° downward view. In the states preview the construction model is on the left and the wreck is on the right.

## Rebuild and verify

Run in this folder with `/opt/homebrew/bin/blender -b --factory-startup --python build_jet_apron.py`. The script launches a fresh background Blender for the import checks. To repeat just those checks, append ` -- --verify`.

The import checks passed for bounds, hierarchy, socket transforms, mesh counts, material names, packed images and file size. No flat-colour fallback was used. In-game placement and team tinting have not been tested in the engine.
