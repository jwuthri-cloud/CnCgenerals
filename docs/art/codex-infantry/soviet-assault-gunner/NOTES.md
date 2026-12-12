# Soviet Assault Gunner

A heavy infantry unit based on the Soviet Motor Rifleman. The closed face shield, raised collar, plated forearms and greaves distinguish the kit. Two capped canisters ride high on the pack. The short, broad launcher has a folding stock, a fluted drum with six round faces and a recessed muzzle.

## Re-imported model

| Measurement | Value |
|---|---|
| Triangles | 5,960 |
| Height from soles to helmet | 1.30000 tiles |
| Width at idle, including equipment | 0.49391 tiles |
| Maximum sampled width across all clips | 0.49642 tiles |
| Minimum at idle, Blender XYZ | (-0.24696, -0.70443, 0.00000) |
| Maximum at idle, Blender XYZ | (0.24696, 0.28062, 1.30000) |
| Launcher length / opening diameter | 0.6004 / 0.0900 tiles |
| GLB size | 636,504 bytes |
| Meshes / skins / bones | 1 / 1 / 17 |
| Visible TeamColor at 50° in the preview | 14.0% of the silhouette |

One Blender unit equals one tile. The root is on the ground between the feet. The soldier faces Blender −Y, exported as glTF +Z with +Y up. `preview.png` shows the first idle sample under a warm sun. The inset shows the same view at 60 pixels tall.

## Scene

`Soldier` (empty) → `Rig` (armature) → `Assault Gunner` (skinned mesh). The prop is weighted to `hand.R`. Both hands track the same transform throughout the clips.

**Bones** — `hips`, `spine`, `chest`, `neck`, `head`, `upper_arm.L`, `forearm.L`, `hand.L`, `upper_arm.R`, `forearm.R`, `hand.R`, `thigh.L`, `shin.L`, `foot.L`, `thigh.R`, `shin.R`, `foot.R`.

**Materials** — `Uniform`, `Gear`, `Skin`, `Dark`, `TeamColor`. All five share a single UV set and one embedded 1024 × 1024 base-color JPEG. The script bakes the olive fabric, seam lines, pocket folds, scuffs, dust and painted edges into the atlas. The shoulder plates and helmet band use the linear equivalent of #9A9A9A as their team tint, multiplied by the baked wear. Roughness ranges from 0.78 to 0.88.

## Animation

| Action | Samples at 24 fps | Elapsed frames | Duration | Motion |
|---|---|---|---|---|
| `idle` | 0–48 | 48 | 2.00 s | Low hip hold with heavy breathing |
| `walk` | 0–24 | 24 | 1.00 s | Heavy two-step stride in place |
| `fire` | 0–12 | 12 | 0.50 s | Forward hip hold at 10° elevation, recoil peaking at frame 2, then recovery |

Frame 0 and the extra closing sample match in every channel. All animation targets are bones. The planted sole stays within 0.0002 tiles of the ground on every sampled walk frame.

## Rebuild and verification

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` in this folder. The script exports the GLB, renders the preview, then starts a fresh background Blender process to inspect the file and regenerate these notes. Append `-- --verify` to run the checks alone.

## Limitations

The drum and stock are static parts of the prop. Roughness uses material constants. There is no separate roughness texture. The color bake succeeded.
