# USA Rifleman

Original desert infantry for a near-future real-time strategy game. The high-cut shell carries stowed goggles and an exposed front mount. A short carbine, three front pouches and a small assault pack complete the loadout.

## Verified export

| Property | Imported result |
| --- | --- |
| File | `soldier.glb` · 712,704 bytes |
| Triangles | 5,904 across five material primitives |
| Standing height | 1.300000 tiles, first pose of `idle` |
| Idle bounds in Blender XYZ | Min (-0.253490, -0.443484, 0.000000), max (0.200106, 0.176582, 1.300000) |
| Hierarchy | `Soldier` (ground-level empty) → `Rig` (armature) → `Rifleman` (skinned mesh) |
| Orientation | Blender −Y forward, glTF +Z forward and +Y up |
| Texture | One shared 1024 × 1024 baked base-colour JPEG, embedded in the GLB. One UV set. |
| Materials | `Uniform`, `Gear`, `Skin`, `Dark`, `TeamColor` |
| Team colour | Wide helmet band and two carrier shoulder panels. 12.0% of the projected silhouette in the preview view. |

The neutral team tint is #9A9A9A. Its fabric shading and wear are stored in the atlas so changing the tint preserves them.

The 17 deform bones are `hips`, `spine`, `chest`, `neck`, `head`, `upper_arm.L`, `forearm.L`, `hand.L`, `upper_arm.R`, `forearm.R`, `hand.R`, `thigh.L`, `shin.L`, `foot.L`, `thigh.R`, `shin.R`, `foot.R`. The carbine is weighted to `hand.R`. Both glove poses follow the weapon through the three clips.

## Animation

| Rig action | Duration at 24 fps | Sample range | Motion |
| --- | ---: | ---: | --- |
| `idle` | 48 frames · 2.0 s | 0–48 | Low ready, soft breathing and lateral weight shift |
| `walk` | 24 frames · 1.0 s | 0–24 | One left and one right step in place |
| `fire` | 12 frames · 0.5 s | 0–12 | Shoulder-level aim, quick kick and recovery |

Each duration is measured in frame intervals. The terminal sample duplicates the first pose to close the loop. The exported animation channels target bones only.

## Build and inspection

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` from this folder. The script creates the mesh, bakes its atlas, animates and exports the GLB, then renders the 50° orthographic study with a 60-pixel companion. A fresh Blender process imports the binary, checks the results and regenerates these notes. To repeat just the import audit, append `-- --verify` to the command.

All requested deliverables were produced. Roughness is a uniform scalar per material.
