# Soviet Rocket Gunner

The gunner shares the Motor Rifleman’s olive fatigues, face, raised visor, carrier and 17-bone rig. Trimmed shoulder shells leave room for the long, dark olive launcher. Two matching dark-tipped spares sit in separate sleeves on the pack.

`preview.png` shows frame 0 of `idle` from 50° above, with the same view at 60 pixels tall in the inset.

## Measurements from the re-imported GLB

| Property | Value |
|---|---|
| Triangles | 5,986 |
| Boot sole to helmet crown | 1.30000 tiles |
| Idle width including all equipment | 0.49314 tiles |
| Full launcher length including the point | 1.21124 tiles |
| Minimum, Blender XYZ | (-0.24657, -0.83864, 0.00000) |
| Maximum, Blender XYZ | (0.24657, 0.37365, 1.30000) |
| GLB size | 654,208 bytes |
| Meshes / skins / bones | 1 / 1 / 17 |
| Visible TeamColor in the preview | 13.16% |
| Visible TeamColor across 24 headings at 50° elevation | 12.6–17.4% |

One Blender unit equals one tile. The origin is at ground level between the boots. Forward is Blender −Y and glTF +Z. The bounds include all the gear and the launcher.

## Hierarchy and materials

`Soldier` (empty) → `Rig` (armature) → `Rocket Gunner` (skinned mesh). The launcher uses `hand.R` weights. Both hands follow the prop through baked bone transforms. The pack and the spares follow `chest`.

**Bones** — `hips`, `spine`, `chest`, `neck`, `head`, `upper_arm.L`, `forearm.L`, `hand.L`, `upper_arm.R`, `forearm.R`, `hand.R`, `thigh.L`, `shin.L`, `foot.L`, `thigh.R`, `shin.R`, `foot.R`.

**Materials** — `Uniform`, `Gear`, `Skin`, `Dark`, `TeamColor`.

The shoulder plates and the continuous helmet band, including its exposed section across the raised brow, use `TeamColor`. Its base colour factor is #9A9A9A converted to linear RGB. Replacing this factor retains the baked wear.

One embedded 1024 × 1024 JPEG and one UV set cover the whole soldier. The script bakes the cloth weave, seams, pocket folds, rubbed paint and desert dust directly into the atlas. Matte roughness ranges from 0.78 to 0.88.

## Loops at 24 fps

| Rig action | Sample range | Elapsed frames | Duration | Motion |
|---|---|---|---|---|
| `idle` | 0–48 | 48 | 2.00 s | Slow breathing, tube tilted slightly down on the right shoulder |
| `walk` | 0–24 | 24 | 1.00 s | One in-place stride with alternating foot lifts and shoulder movement |
| `fire` | 0–12 | 12 | 0.50 s | Level aim, sharp upward kick and shoulder recoil, return to level |

Each range includes a closing sample equal to frame 0. All animation channels target bones. The root stays fixed. The verification checks both ends of every channel, the level pose and kick in `fire`, and ground contact at every `walk` sample.

## Rebuild and verification

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` in this folder. The script builds the mesh and animations, exports the GLB, renders the preview and starts a fresh Blender process to verify the GLB and write this report. Append `-- --verify` to repeat the import checks alone.

## Limitations

No required deliverables were omitted. The base colour bake succeeded. Roughness uses per-material values, so there is no separate roughness map. Visual checks used Blender, including game-size views. The asset has not been tested inside the target game.
