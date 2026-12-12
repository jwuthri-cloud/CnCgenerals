# Iraq Recovery Crew

The crewman carries a forged combination wrench in his right hand and a red-brown steel toolbox in his left. Smoke-tinted safety goggles sit on the dark beret. The scarf, field uniform, face and skeleton come from the supplied Patrol Soldier. The body is fitted to the requested 1.30 tiles. There is no backpack.

## Export measurements

| Property | Verified value |
| --- | --- |
| Geometry | 5,938 triangles in one skinned mesh |
| Standing height | 1.30000 tiles, measured at frame 0 of `idle` |
| Bounding box, Blender XYZ | (-0.34589, -0.49919, 0.00000) to (0.27917, 0.14069, 1.30000) tiles |
| Body width | 0.4585 tiles including gloved hands, excluding the two tools |
| Width including toolbox, excluding wrench | 0.4959 tiles |
| Wrench | 0.403 tiles along the shaft |
| Steel toolbox | 0.303 × 0.130 × 0.146 tiles over the case and fittings, 0.209 tiles tall with handle |
| Facing | Blender −Y, exported as glTF +Z |
| GLB size | 989,012 bytes (965.8 KiB) |
| Colour atlas | One baked 1024 × 1024 JPEG, embedded and shared by all five materials through one UV set |
| Scarf coverage | 13.8% of the visible figure at 50° elevation and 33° from the front |

## Rig and materials

`Soldier` (ground-level empty) → `Rig` (armature) → `Recovery Crew` (mesh). The wrench follows `hand.R`, the toolbox follows `hand.L`, and the slung carbine and strap follow `chest`. All three are part of the same skin.

**17 bones** — `hips`, `spine`, `chest`, `neck`, `head`, `upper_arm.L`, `forearm.L`, `hand.L`, `upper_arm.R`, `forearm.R`, `hand.R`, `thigh.L`, `shin.L`, `foot.L`, `thigh.R`, `shin.R`, `foot.R`.

**Materials** — `Uniform`, `Gear`, `Skin`, `Dark` and `TeamColor`. Only the scarf uses `TeamColor`. Its neutral #9A9A9A tint multiplies the woven atlas colour. The beret, boots, goggles, gloves and carbine use `Dark`.

## Animation

| Clip on Rig | Cycle at 24 fps | Keyframe range | Motion |
| --- | ---: | --- | --- |
| `idle` | 48 frames / 2.0 s | 0–48 | Standing carry with breathing and a weight shift |
| `walk` | 24 frames / 1.0 s | 0–24 | One left and one right step in place |
| `fire` | 12 frames / 0.5 s | 0–12 | Forward lean with two 57° wrench turns |

The closing sample repeats the opening pose. The audit checks the duration and endpoints of every exported bone channel. The root stays fixed across all three clips. At each sample the tools clear the rest of the figure outside the gloved hands, and the lower boot stays within 0.001 tiles of the ground.

The wrench turns about (0.02368, -0.39320, 1.03682) in Blender XYZ, or (0.02368, 1.03682, 0.39320) in glTF XYZ. The contact point moves less than 0.00001 tiles across the repair samples.

## Game-scale check

`preview.png` shows the first idle pose under a warm sun. At 100% image zoom the soldier is 60 pixels tall in the upper inset and 40 pixels tall in the lower inset. Both use the neutral grey scarf. The dark crown spans 7.1 pixels at the smaller scale.

## Limits

The preview and motion checks run in Blender. In-engine playback, team tint replacement and side-by-side comparison with the complete army lineup were unavailable. The atlas contains the fabric and wear detail. Roughness is constant per material.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` from this directory. It bakes the atlas, exports the GLB, renders the preview, and launches a fresh Blender process to re-import the file and write these measurements. To repeat just the inspection, append `-- --audit`.
