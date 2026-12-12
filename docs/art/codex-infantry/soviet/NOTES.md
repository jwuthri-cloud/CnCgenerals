# Soviet Motor Rifleman

An original olive-drab infantry unit with a raised armored visor, a three-pouch carrier, a rolled sleeping mat and a full-stock rifle. The preview shows frame 0 of idle from 50° above. The inset shows the same pose at 60 pixels tall.

## Revision 2

At frame 0 of `idle`, the soldier stands 1.30 tiles tall, down from 1.36. The smaller shoulder plates follow the sleeves and the vest tapers into narrower armholes. The pack sits lower, with both ends of the shortened bedroll inside the shoulders. The helmet band wraps over the raised brow so the team color stays visible above the dark visor.

The fresh Blender import measures 0.46075 tiles across the arms, below the 0.50 tile limit. Both lateral extremes lie on the arms, so removing the rifle leaves the idle width unchanged. The complete mesh reaches a maximum width of 0.48481 tiles across all sampled frames of the three clips.

The bounds below include the complete mesh at frame 0 of `idle`. The team color percentages measure visible plate and band pixels as a share of the full silhouette, including the rifle.

## Export

| Measurement | Re-imported asset |
|---|---|
| Triangles | 5,939 |
| Idle height | 1.30000 tiles |
| Idle body width | 0.46075 tiles |
| Ground contact | 0.00000 tiles |
| Minimum, Blender XYZ | (-0.23762, -0.73224, 0.00000) |
| Maximum, Blender XYZ | (0.22313, 0.20205, 1.30000) |
| Minimum, glTF XYZ | (-0.23762, 0.00000, -0.20205) |
| Maximum, glTF XYZ | (0.22313, 1.30000, 0.73224) |
| GLB size | 636,844 bytes |
| Meshes / skins / bones | 1 / 1 / 17 |
| TeamColor from the front, 50° down | 16.8% |
| TeamColor in the preview, 37° off front and 50° down | 14.9% |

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
