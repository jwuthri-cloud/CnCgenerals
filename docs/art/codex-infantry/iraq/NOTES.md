# Iraq Patrol Soldier

The dark wool beret falls over the right temple. A checked shemagh covers both shoulders and ends in an offset point on the chest and back. Below it, three canvas magazine pouches and a hip canteen sit over warm brown desert fatigues. All player tint is confined to the scarf and its hems and fringe.

## Export measurements

| Property | Verified value |
| --- | --- |
| Geometry | 5,780 triangles in one skinned mesh |
| Standing height | 1.26000 tiles, measured at frame 0 of `idle` |
| Bounding box, Blender XYZ | (-0.21889, -0.50304, 0.00000) to (0.17520, 0.10870, 1.26000) tiles |
| Rifle length | 0.538 tiles along its long axis |
| Facing | Blender −Y, exported as glTF +Z |
| GLB size | 864,040 bytes (843.8 KiB) |
| Colour atlas | One baked 1024 × 1024 JPEG, embedded and shared by all five materials through one UV set |
| Scarf coverage | 16.3% of the visible figure at 50° elevation and 42° from the front |

## Rig and materials

`Soldier` (ground-level empty) → `Rig` (armature) → `Patrol Soldier` (mesh). The fixed-stock rifle shares the mesh and follows `hand.R`.

**17 bones** — `hips`, `spine`, `chest`, `neck`, `head`, `upper_arm.L`, `forearm.L`, `hand.L`, `upper_arm.R`, `forearm.R`, `hand.R`, `thigh.L`, `shin.L`, `foot.L`, `thigh.R`, `shin.R`, `foot.R`.

**Materials** — `Uniform`, `Gear`, `Skin`, `Dark` and `TeamColor`. The scarf uses a neutral #9A9A9A tint multiplied by the woven atlas colour. The beret and boots use `Dark`.

## Animation

| Clip on Rig | Cycle at 24 fps | Keyframe range | Motion |
| --- | ---: | --- | --- |
| `idle` | 48 frames / 2.0 s | 0–48 | Low ready, breathing and weight shift |
| `walk` | 24 frames / 1.0 s | 0–24 | One left and one right step in place |
| `fire` | 12 frames / 0.5 s | 0–12 | Level aim, recoil and return |

The closing sample repeats the opening pose. The file audit checks the time and both endpoints of every exported bone channel. The root stays fixed across all three clips.

## Game-scale check

`preview.png` shows the first idle pose under a warm sun. At 100% image zoom the soldier is 60 pixels tall in the upper inset and 40 pixels tall in the lower inset. Both use the neutral grey scarf. The dark crown spans 6.6 pixels at the smaller scale.

The USA comparison uses the supplied lineup. The other armies’ meshes and the game runtime were unavailable for a matched in-engine comparison or exact rifle-length measurements.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` from this directory. It bakes the atlas, exports the GLB, renders the preview, and launches a fresh Blender process to re-import the file and write these measurements. To repeat just the inspection, append `-- --audit`.
