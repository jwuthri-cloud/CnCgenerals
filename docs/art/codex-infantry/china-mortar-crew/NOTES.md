# China Mortar Crew

One soldier based on the supplied China Rifle Trooper. The body, face, low helmet, grey-green digital print and web gear carry over. Scaling the source from 1.24 to 1.30 tiles brings it to the requested game height. The shoulder silhouette has a round rear plate, a short upward-sloping tube and a hanging sling. A bag on the left hip holds three olive props with sand bands.

## Verified GLB

| Property | Re-imported value |
|---|---|
| Triangles | 5,994 |
| File size | 604,972 bytes |
| Height in the first idle pose | 1.300000 tiles |
| Body width including the bag, excluding the shoulder prop and sling | 0.471747 tiles |
| Full XYZ size in Blender | (0.498832, 0.710261, 1.300000) tiles |
| Blender XYZ minimum | (-0.265172, -0.375436, 0.000000) |
| Blender XYZ maximum | (0.233660, 0.334825, 1.300000) |
| Visible team colour | 12.4% of the first idle silhouette, depth-tested from the preview camera |
| Objects | `Soldier` (empty) → `Rig` (armature) → `Mortar Crew` (skinned mesh) |
| Materials | `Uniform`, `Gear`, `Skin`, `Dark`, `TeamColor` |
| Texture | One UV set and one embedded 1024 × 1024 JPEG base-colour atlas |
| Axes | Blender −Y forward, +Z up. glTF +Z forward, +Y up. |

## Rig and motion

The 20 bones are `hips`, `spine`, `chest`, `neck`, `head`, `thigh.R`, `shin.R`, `foot.R`, `upper_arm.R`, `forearm.R`, `hand.R`, `thigh.L`, `shin.L`, `foot.L`, `upper_arm.L`, `forearm.L`, `hand.L`, `carry`, `sling`, `satchel`.

The original 17 body bones retain their names and hierarchy. Three accessory bones let the kit move with the pose. `carry` is a child of `hand.R`, `sling` follows `carry` and `satchel` follows `hips`.

| Rig action | Range at 24 fps | Duration | Motion |
|---|---|---|---|
| `idle` | 0–48 | 48 frames, 2 s | Upright shoulder carry with slow breathing |
| `walk` | 0–24 | 24 frames, 1 s | One full stride in place with sling and bag motion |
| `fire` | 0–12 | 12 frames, 0.5 s | Right knee and round plate planted, left hand lifts and returns, shoulders and prop jolt |

Each closing sample repeats frame zero. All channels target bones. The root stays at ground level between the feet. Verification checks the deformed mesh at every sampled frame for ground contact, body width and matching loop endpoints.

## Surface and preview

The script bakes the cloth print, seams, wear, dust and pocket details into a padded colour atlas. The helmet and upper sleeve bands are widened to keep the team colour visible around the shoulder prop. Replacing the sRGB #9A9A9A factor on `TeamColor` preserves the baked wear. Matte roughness ranges from 0.77 to 0.88.

`preview.png` shows frame zero of `idle` from 50° above and 49° off the front. The smaller figure uses the same evaluated mesh at a projected height of 60 pixels. Only the preview scene includes sand, gravel, lights, a camera and the size comparison.

## Limitations

The mortar is a sealed visual prop. The kneeling animation uses a stylized hand gesture and jolt. It omits the loading and drop sequence, so all three hip props stay in the bag. The optional roughness map is omitted. Each material has a constant roughness.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` in this folder. Append `-- --verify` to re-import the existing GLB and regenerate these measurements without rebuilding.
