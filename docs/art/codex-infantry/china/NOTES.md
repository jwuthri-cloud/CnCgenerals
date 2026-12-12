# China Rifle Trooper

Original grey-green digital field uniform, low ear-covering helmet, four-cell web chest rig and a short bullpup. Both sleeve bands and the narrow helmet band use `TeamColor`.

## Verified GLB

| Property | Re-imported value |
|---|---|
| Triangles | 5,906 |
| Height in the first idle pose | 1.240000 tiles |
| Blender-space minimum XYZ | (-0.211228, -0.509658, -0.000000) |
| Blender-space maximum XYZ | (0.174949, 0.126028, 1.240000) |
| File size | 565,020 bytes |
| Visible team-colour area | 12.1% of the first idle silhouette from the preview camera, depth-tested at 320 pixels tall |
| Object hierarchy | `Soldier` (empty) → `Rig` (armature) → `Rifle Trooper` (skinned mesh) |
| Materials | `Uniform`, `Gear`, `Skin`, `Dark`, `TeamColor` |
| Texture | One UV set and one embedded 1024 × 1024 JPEG base-colour atlas |
| Orientation | Blender −Y forward, +Z up. glTF +Z forward, +Y up. |

The 17 bones are `hips`, `spine`, `chest`, `neck`, `head`, `thigh.R`, `shin.R`, `foot.R`, `upper_arm.R`, `forearm.R`, `hand.R`, `thigh.L`, `shin.L`, `foot.L`, `upper_arm.L`, `forearm.L`, `hand.L`. The rifle is fully weighted to `hand.R`.

## Motion

| Rig action | Frame range at 24 fps | Cycle length |
|---|---|---|
| `idle` | 0–48 | 48 frames / 2 seconds |
| `walk` | 0–24 | 24 frames / 1 second |
| `fire` | 0–12 | 12 frames / 0.5 seconds |

Frame zero starts each cycle. The closing sample repeats frame zero at the exact loop time. All channels target bones. The root stays at the ground origin. The walk uses alternating foot plants and the fire clip starts in a level aim.

## Surface and preview

The script bakes colour directly into dimensioned UV islands with edge padding. The atlas includes the pixel print, cloth seams, lockstitches, pocket hems, shoulder fading, dust and finish wear. Roughness is constant per material, from 0.77 to 0.88. The sleeve bands and helmet tape use the sRGB #9A9A9A base-colour factor. Replacing this factor retains the fabric wear in the shared atlas.

`preview.png` shows the first idle pose from 50° elevation. The figure at right uses the same evaluated mesh at a projected height of 60 pixels. The sun, sand and comparison figure belong to the preview scene.

## Reproduction

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` in this folder. To repeat the independent import checks and regenerate these measurements, run the same command with `-- --verify` appended.

All requested assets were generated. The optional roughness texture was omitted.
