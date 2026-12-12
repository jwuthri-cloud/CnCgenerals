# USA Missile Team

The soldier keeps the USA Rifleman’s sand and coyote fatigues, high-cut helmet, raised goggles and slim carrier. A tan-olive tube with dark ribbed caps rests on the right shoulder. A boxy sight sits on its left side. Two fabric straps hold the compact carbine diagonally across the pack, muzzle down.

## Imported model

| Property | Measured result |
| --- | --- |
| File | `soldier.glb` · 728,304 bytes (711.2 KiB) |
| Geometry | 5,978 triangles in one skinned mesh with five material primitives |
| Object hierarchy | `Soldier` (empty at the origin) → `Rig` (armature) → `MissileTeam` (mesh) |
| Units and axes | One Blender unit per tile. Blender −Y forward, glTF +Z forward and +Y up |
| Height | 1.300000 tiles from boot soles to helmet at frame 0 of `idle` |
| Width | 0.453795 tiles including both props at frame 0 of `idle` |
| Idle bounds in Blender XYZ | Min (-0.257552, -0.590807, 0.000000), max (0.196243, 0.433272, 1.300000) |
| Launcher | 1.017 tiles from cap to cap, approximately 0.107 tile across the tube |
| Materials | `Uniform`, `Gear`, `Skin`, `Dark`, `TeamColor` |
| Texture | One embedded 1024 × 1024 base-colour JPEG and one UV set shared by all five materials |

`TeamColor` tints the helmet cover and shoulder panels. The panels extend over the tops of the sleeves to keep the team colour visible past the launcher. The neutral tint is `#9A9A9A`. The atlas retains seams and wear when the tint changes.

At 50° above ground, `TeamColor` covers 13.4% of the visible soldier in `preview.png`. It ranges from 12.1% to 16.1% across eight headings sampled 45° apart. The preview shows the first idle pose and the same pose at 60 pixels tall.

## Rig and motion

The 17 deform bones are `hips`, `spine`, `chest`, `neck`, `head`, `upper_arm.L`, `forearm.L`, `hand.L`, `upper_arm.R`, `forearm.R`, `hand.R`, `thigh.L`, `shin.L`, `foot.L`, `thigh.R`, `shin.R`, `foot.R`.

The launcher follows `hand.R` and the slung carbine follows `chest`. Both hands stay on their grips through all three actions. Only bones animate. The root stays fixed between the feet.

| Action on `Rig` | Frames at 24 fps | Duration | Samples | Motion |
| --- | ---: | ---: | ---: | --- |
| `idle` | 48 | 2.0 s | 0–48 | 5° upward rest pose, breathing and a small weight shift |
| `walk` | 24 | 1.0 s | 0–24 | One stride in place with alternating foot contact |
| `fire` | 12 | 0.5 s | 0–12 | 15° upward aim, quick shoulder and tube kick, return to aim |

Each final sample repeats frame 0 to close the loop. The frame counts give the number of intervals between samples.

## Rebuild and checks

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` in this folder with Blender 5.3.1. The script builds the scene, bakes the atlas, exports the GLB and renders the preview. A fresh Blender process imports the exported file and writes these measurements. Append `-- --verify` to run just the import checks.

The checks cover mesh bounds, triangle count, hierarchy, texture, materials, team coverage and animation channels. They compare the loop endpoints and test ground contact and hand alignment at every sampled frame. The preview lights, ground, camera and small copy stay outside the export.

## Limitations

All requested deliverables passed the Blender checks. Roughness uses per-material values from 0.76 to 0.87. The optional roughness map was omitted. The 60-pixel view is a Blender render. In-engine appearance has not been tested.
