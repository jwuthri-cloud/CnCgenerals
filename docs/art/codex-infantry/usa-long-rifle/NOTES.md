# USA Long Rifle

This soldier shares the USA Rifleman’s fatigues, face and skeleton. A soft field hat and short strips of sand-coloured cloth break up the shoulder line. A light web harness carries three pouches and leaves the back open. The long tan rifle has a dark scope and suppressor, a stepped stock and a folded bipod.

## Verified export

| Property | Imported result |
| --- | --- |
| File | `soldier.glb` · 740,512 bytes |
| Triangles | 5,926 across five material primitives |
| Standing height | 1.300000 tiles, first pose of `idle` |
| Body width in idle | 0.4552 tiles without the rifle |
| Rifle length | 0.9508 tiles along its axis |
| Idle bounds in Blender XYZ | Min (-0.234952, -0.825223, 0.000000), max (0.377201, 0.130274, 1.300000) |
| Hierarchy | `Soldier` (ground-level empty) → `Rig` (armature) → `Long Rifle` (skinned mesh) |
| Orientation | Blender −Y forward, glTF +Z forward and +Y up |
| Texture | One shared 1024 × 1024 baked base-colour JPEG, embedded in the GLB. One UV set. |
| Materials | `Uniform`, `Gear`, `Skin`, `Dark`, `TeamColor` |
| Team colour | Crown, top of brim and two sleeve patches. 13.4% of the visible area in the preview and 13.1–17.8% across 24 headings at 50° elevation. |

The game can replace the neutral `#9A9A9A` tint on `TeamColor`. The shared atlas retains the fabric shading and wear.

The 17 deform bones are `hips`, `spine`, `chest`, `neck`, `head`, `upper_arm.L`, `forearm.L`, `hand.L`, `upper_arm.R`, `forearm.R`, `hand.R`, `thigh.L`, `shin.L`, `foot.L`, `thigh.R`, `shin.R`, `foot.R`. The rifle is weighted to `hand.R`. Both gloves move with it throughout all three clips.

## Animation

| Rig action | Duration at 24 fps | Sample range | Motion |
| --- | ---: | ---: | --- |
| `idle` | 48 frames · 2.0 s | 0–48 | Low ready, soft breathing and lateral weight shift |
| `walk` | 24 frames · 1.0 s | 0–24 | One left and one right step in place |
| `fire` | 12 frames · 0.5 s | 0–12 | Shoulder-level aim, quick kick and recovery |

Each clip repeats its initial pose at the end. The duration counts frame intervals. Only the bones animate. The import check verifies the loop endpoints, ground contact throughout the walk and level aim at the start of `fire`.

## Build and inspection

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` from this folder. The script creates the mesh, bakes its atlas, animates and exports the GLB, then renders the 50° orthographic study with a 60-pixel companion. A fresh Blender process imports the binary, checks the results and regenerates these notes. To repeat just the import audit, append `-- --verify` to the command.

## Limitations

All four deliverables were produced. Roughness uses a constant per material from 0.76 to 0.87. The veil follows the shoulder and chest bones without cloth simulation.
