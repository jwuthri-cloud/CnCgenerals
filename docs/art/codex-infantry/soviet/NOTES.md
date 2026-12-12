# Soviet Motor Rifleman

An original olive-drab infantry unit with a raised armored visor, a three-pouch carrier, a rolled sleeping mat and a full-stock rifle. The preview shows frame 0 of idle from 50° above. The inset shows the same pose at 60 pixels tall.

## Export

| Measurement | Re-imported asset |
|---|---|
| Triangles | 5,940 |
| Idle height | 1.36000 tiles |
| Ground contact | 0.00000 tiles |
| Minimum, Blender XYZ | (-0.29832, -0.76603, 0.00000) |
| Maximum, Blender XYZ | (0.29832, 0.25818, 1.36000) |
| GLB size | 636,204 bytes |
| Meshes / skins / bones | 1 / 1 / 17 |
| Visible TeamColor in the preview view | 14.2% of the silhouette |

The chest faces Blender −Y and glTF +Z. The origin is on the ground between the boots. The shoulder shells and helmet band share the neutral grey team material. It multiplies the baked surface wear by a linearized #9A9A9A base-color factor.

## Hierarchy and surfaces

`Soldier` (empty) → `Rig` (armature) → `Motor Rifleman` (skinned mesh). The rifle vertices are rigidly weighted to `hand.R`.

**Bones** — `hips`, `spine`, `chest`, `neck`, `head`, `upper_arm.L`, `forearm.L`, `hand.L`, `upper_arm.R`, `forearm.R`, `hand.R`, `thigh.L`, `shin.L`, `foot.L`, `thigh.R`, `shin.R`, `foot.R`.

**Materials** — `Uniform`, `Gear`, `Skin`, `Dark`, `TeamColor`. All five use one embedded 1024 × 1024 JPEG and one UV set. The script bakes cloth grain, stitching, paint wear, dust and the spiral at each end of the rolled mat directly into each surface’s UV island. Pouches, closures, knee overlays, chin straps and armor edges are modeled.

## Animation

| Action | Frame range at 24 fps | Duration | Motion |
|---|---|---|---|
| `idle` | 0–48 | 48 frames / 2.00 s | Low ready, breathing and weight shift |
| `walk` | 0–24 | 24 frames / 1.00 s | Two steps in place with alternating knee lift |
| `fire` | 0–12 | 12 frames / 0.50 s | Shoulder aim, early recoil and return to aim |

Frame 0 and the closing sample match. Frame counts are elapsed intervals, with an additional closing sample at each loop boundary. All animation targets are bones. At every sampled walk frame, the planted sole meets the ground within 0.0002 tiles. The GLB contains the soldier alone.

## Rebuild and verification

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` in this directory. The script exports the GLB, renders the preview, then launches a fresh background Blender process to re-import and measure the export. To repeat just the checks, append `-- --verify`.

The requested base-color bake is included. Roughness uses per-material constants between 0.78 and 0.88.
