# China Rocket Trooper

This variant uses the supplied rifle soldier’s grey-green digital uniform, face, low helmet and 17-bone rig. The right shoulder carries a grey-green launcher with dark collars and a square sight. The bullpup hangs beside two capped spares on a slim canvas carrier.

## Verified GLB

| Property | Re-imported value |
|---|---|
| Triangles | 5,985 |
| Height in the first idle pose | 1.300000 tiles |
| Full width, including carried equipment | 0.438617 tiles |
| Launcher length | 0.799719 tiles |
| Blender-space minimum XYZ | (-0.247776, -0.512633, 0.000000) |
| Blender-space maximum XYZ | (0.190841, 0.295586, 1.300000) |
| File size | 589,692 bytes |
| Visible team-colour area | 12.5% of the first idle silhouette from the preview camera, depth-tested at 320 pixels tall |
| Object hierarchy | `Soldier` (empty) → `Rig` (armature) → `Rocket Trooper` (skinned mesh) |
| Materials | `Uniform`, `Gear`, `Skin`, `Dark`, `TeamColor` |
| Texture | One UV set and one embedded 1024 × 1024 JPEG base-colour atlas |
| Orientation | Blender −Y forward, +Z up. glTF +Z forward, +Y up. |

The 17 bones are `hips`, `spine`, `chest`, `neck`, `head`, `thigh.R`, `shin.R`, `foot.R`, `upper_arm.R`, `forearm.R`, `hand.R`, `thigh.L`, `shin.L`, `foot.L`, `upper_arm.L`, `forearm.L`, `hand.L`. The launcher follows `hand.R`. The rifle, carrier and spares follow `chest`.

## Motion

| Rig action | Frame range at 24 fps | Cycle length |
|---|---|---|
| `idle` | 0–48 | 48 frames / 2 seconds |
| `walk` | 0–24 | 24 frames / 1 second |
| `fire` | 0–12 | 12 frames / 0.5 seconds |

Frame zero starts each cycle. The closing sample repeats frame zero at the exact loop time. All channels target bones. The root stays at the ground origin. The idle stance has a slight downward tilt and breathing motion. The walk alternates foot plants in place. The fire pose starts level, kicks back and up on frame 1, then returns to level. The re-import checks cover all sampled frames for ground contact and hand alignment.

## Surface and preview

The script bakes colour directly into dimensioned UV islands with edge padding. The atlas includes the pixel print, cloth seams, lockstitches, pocket hems, shoulder fading, dust and finish wear. Roughness is constant per material, from 0.77 to 0.88. The `TeamColor` bands remain on the helmet and upper sleeves. I widened them to compensate for occlusion by the launcher. Their base-colour factor is sRGB `#9A9A9A`. Replacing this factor retains the fabric wear in the shared atlas.

`preview.png` shows the first idle pose from 50° elevation, 39° off the front. The figure at right uses the same evaluated mesh at a projected height of 60 pixels. The sun, sand and comparison figure belong to the preview scene.

## Reproduction

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` in this folder. To repeat the independent import checks and regenerate these measurements, run the same command with `-- --verify` appended.

## Build choices and limits

I scaled the supplied 1.24-tile figure to the requested 1.30 tiles. I simplified the slung rifle, pocket bevels, sleeve rings and hidden surfaces to fit the triangle budget. The colour atlas baked successfully. I used material roughness values and omitted the optional roughness map. Team-colour coverage is view-dependent because the carried gear hides part of the sleeves from behind.
