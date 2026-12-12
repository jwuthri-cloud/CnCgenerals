# Iraq Launcher Crew

The Launcher Crew shares the Patrol Soldier’s beret, face, checked scarf, fatigues, boots and light rig. The sand-olive tube has a charcoal flare over the right shoulder. Two spares sit in a canvas carrier at the left hip. A compact carbine hangs diagonally down the back.

## Export measurements

| Property | Verified value |
| --- | --- |
| Geometry | 5,910 triangles in one skinned mesh |
| Standing height | 1.30000 tiles, measured at frame 0 of `idle` |
| Bounding box, Blender XYZ | (-0.24017, -0.50976, 0.00000) to (0.23442, 0.39905, 1.30000) tiles |
| Overall width | 0.4746 tiles including all kit and both hands |
| Launcher length | 0.900 tiles along its long axis |
| Facing | Blender −Y, exported as glTF +Z |
| GLB size | 900,112 bytes (879.0 KiB) |
| Colour atlas | One baked 1024 × 1024 JPEG, embedded and shared by all five materials through one UV set |
| Scarf coverage | 14.7% of the visible figure at 50° elevation and 44° from the front |

## Rig and materials

`Soldier` (ground-level empty) → `Rig` (armature) → `Launcher Crew` (mesh). The launcher follows `hand.R`, the carbine follows `chest` and the carrier follows `hips`.

**17 bones** — `hips`, `spine`, `chest`, `neck`, `head`, `upper_arm.L`, `forearm.L`, `hand.L`, `upper_arm.R`, `forearm.R`, `hand.R`, `thigh.L`, `shin.L`, `foot.L`, `thigh.R`, `shin.R`, `foot.R`.

**Materials** — `Uniform`, `Gear`, `Skin`, `Dark` and `TeamColor`. The scarf uses a neutral #9A9A9A tint multiplied by the woven atlas colour. The beret and boots use `Dark`.

## Animation

| Clip on Rig | Cycle at 24 fps | Keyframe range | Motion |
| --- | ---: | --- | --- |
| `idle` | 48 frames / 2.0 s | 0–48 | Shoulder carry, breathing and weight shift |
| `walk` | 24 frames / 1.0 s | 0–24 | One left and one right step in place |
| `fire` | 12 frames / 0.5 s | 0–12 | Level aim, recoil and return |

The closing sample repeats the opening pose. The file audit checks the time and both endpoints of every exported bone channel. The root stays fixed across all three clips. At every sampled frame the lowest sole is within 0.0001 tiles of the ground.

## Game-scale check

`preview.png` shows the first idle pose under a warm sun. At 100% image zoom the soldier is 60 pixels tall in the upper inset and 40 pixels tall in the lower inset. Both use the neutral grey scarf. The dark crown spans 5.8 pixels at the smaller scale.

Across 24 equally spaced headings at 50° elevation the scarf averages 15.1% of the visible silhouette. The range is 12.5% to 17.4%. The shoulder prop hides part of the scarf when viewed from the soldier’s right.

## Scope of verification

The build used the supplied Patrol Soldier as its base and set the height to the requested 1.30 tiles. The texture bake succeeded. A triangle intersection check found no scarf clipping through the sleeves at the sampled frames. The scale checks use Blender’s orthographic camera. The game runtime and the other armies’ models were unavailable for an in-engine comparison.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` from this directory. It bakes the atlas, exports the GLB, renders the preview, and launches a fresh Blender process to re-import the file and write these measurements. To repeat just the inspection, append `-- --audit`.
